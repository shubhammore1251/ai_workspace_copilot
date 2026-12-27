"""Embeddable ticket form bound to one user's integration client ID.

The client ID only identifies where tickets go. The client secret is never
used or exposed here. Revoking the credential disables the form.
"""

import html
import re
import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.limiter import limiter
from app.db.session import get_db
from app.models.integration_credential import IntegrationCredential
from app.models.workspace import Workspace
from app.services.external_ticket_ingestion import persist_external_ticket
from app.services.spam_filter import spam_reason
from app.services.spam_model import looks_like_junk

router = APIRouter(prefix="/public/forms", tags=["Public ticket form"])


# Control and bidirectional-override characters have no place in a support request.
_UNSAFE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u202a-\u202e\u2066-\u2069]")


def _limit_size(request: Request) -> None:
    length = request.headers.get("content-length", "")
    if not length.isdigit() or int(length) > 32_000:
        raise HTTPException(413, "The submission is too large.")


class FormSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    email: str = Field(max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    subject: str = Field(min_length=3, max_length=300)
    message: str = Field(min_length=5, max_length=5000)
    website: str = Field(default="", max_length=200)  # honeypot: humans never see it

    @field_validator("email", "subject", "message", mode="before")
    @classmethod
    def clean(cls, value):
        return _UNSAFE.sub("", value) if isinstance(value, str) else value

    @field_validator("subject")
    @classmethod
    def single_line(cls, value: str) -> str:
        return " ".join(value.split())


def _owner(db: Session, client_id: str) -> uuid.UUID:
    user_id = db.scalar(
        select(IntegrationCredential.user_id).where(
            IntegrationCredential.client_id == client_id,
            IntegrationCredential.status == "active",
            IntegrationCredential.revoked_at.is_(None),
        )
    )
    if user_id is None:
        raise HTTPException(404, "This form is not available.")
    return user_id


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>Contact {workspace}</title>
<style nonce="{nonce}">
:root{--bg:#fff;--fg:#191827;--mut:#777587;--line:#eae9f0;--pri:#5340fe;--field:#faf9fe}
@media(prefers-color-scheme:dark){:root{--bg:#191827;--fg:#f5f4fa;--mut:#aaa7bd;--line:#302e40;--pri:#7968ff;--field:#11101a}}
*{box-sizing:border-box}body{margin:0;padding:12px;background:transparent;color:var(--fg);font:14px/1.5 Geist,system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:520px;margin:auto;background:var(--bg);border:1px solid var(--line);border-radius:18px;overflow:hidden;box-shadow:0 12px 32px rgba(25,24,39,.08)}
header{display:flex;gap:12px;align-items:center;padding:20px 22px;border-bottom:1px solid var(--line)}
h1{font-size:17px;margin:0;overflow-wrap:anywhere}header p,small,footer{margin:0;color:var(--mut);font-size:12px}
form{display:grid;gap:14px;padding:20px 22px}label{display:grid;gap:6px;font-weight:600;font-size:13px}
input,textarea{width:100%;font:inherit;font-weight:400;color:var(--fg);background:var(--field);border:1px solid var(--line);border-radius:12px;padding:11px 13px}
textarea{resize:vertical;min-height:120px}input:focus,textarea:focus{outline:0;border-color:var(--pri);box-shadow:0 0 0 3px rgba(83,64,254,.18)}
button{font:600 14px inherit;font-family:inherit;color:#fff;background:var(--pri);border:0;border-radius:12px;padding:12px;cursor:pointer}
button:hover{filter:brightness(1.08)}button:disabled{opacity:.6;cursor:wait}button:focus-visible{outline:3px solid var(--fg);outline-offset:2px}
small{justify-self:end;font-weight:400}#s{margin:0;text-align:center;color:#d9363e}#s:empty{display:none}
#done{padding:44px 22px;text-align:center}#done b{display:grid;place-items:center;width:48px;height:48px;margin:0 auto 12px;border-radius:50%;background:var(--pri);color:#fff;font-size:22px}
footer{padding:12px;text-align:center;border-top:1px solid var(--line)}.hp{position:absolute;left:-9999px}[hidden]{display:none!important}
</style></head><body><main>
<header><svg viewBox="0 0 64 64" width="40" height="40" fill="none" aria-hidden="true"><rect width="64" height="64" rx="14" fill="#5340FE"/><path d="M16 33a16 16 0 0 1 32 0v12a4 4 0 0 1-4 4h-4V35h8M16 35h8v14h-4a4 4 0 0 1-4-4V33Z M28 49h8" stroke="white" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
<div><h1>{workspace}</h1><p>Tell us what happened and our team will follow up.</p></div></header>
<form id="f" method="post">
<label>Your email<input name="email" type="email" autocomplete="email" placeholder="you@company.com" required maxlength="320"></label>
<label>Subject<input name="subject" placeholder="Short summary of the issue" required minlength="3" maxlength="300"></label>
<label>How can we help?<textarea name="message" placeholder="Include any details that would help us" required minlength="5" maxlength="5000"></textarea><small id="n">0 / 5000</small></label>
<input class="hp" name="website" tabindex="-1" autocomplete="off" aria-hidden="true">
<button>Send request</button><p id="s" role="alert"></p>
<small>Please don't include passwords or card numbers.</small></form>
<div id="done" role="status" hidden><b>&#10003;</b><h1>Request received</h1><p>Thanks. We'll reply to your email.</p><button id="again" type="button">Send another</button></div>
<footer>Powered by Support Copilot</footer></main>
<script nonce="{nonce}">
const $=i=>document.getElementById(i),f=$("f"),b=f.querySelector("button");
f.message.addEventListener("input",()=>$("n").textContent=f.message.value.length+" / 5000");
$("again").addEventListener("click",()=>{$("done").hidden=true;f.hidden=false});
f.addEventListener("submit",async e=>{e.preventDefault();b.disabled=true;b.textContent="Sending…";$("s").textContent="";
try{const r=await fetch(location.pathname,{method:"POST",credentials:"omit",headers:{"Content-Type":"application/json"},
body:JSON.stringify(Object.fromEntries(new FormData(f)))});if(!r.ok)throw r.status;
f.reset();$("n").textContent="0 / 5000";f.hidden=true;$("done").hidden=false}
catch(x){$("s").textContent=x===429?"Too many requests. Please try again in a few minutes.":x===422?"Please check the details and try again.":"Could not send. Please try again later."}
b.disabled=false;b.textContent="Send request"});
</script></body></html>"""


@router.get("/{client_id}", response_class=HTMLResponse)
def show_form(client_id: str, db: Session = Depends(get_db)):
    user_id = _owner(db, client_id)
    workspace = db.scalar(
        select(Workspace.name)
        .where(Workspace.owner_user_id == user_id)
        .order_by(Workspace.created_at)
        .limit(1)
    )
    nonce = secrets.token_urlsafe(16)
    return HTMLResponse(
        # The name is user input: escape it, and substitute it last.
        PAGE.replace("{nonce}", nonce).replace(
            "{workspace}", html.escape(workspace or "Contact support")
        ),
        headers={
            "Content-Security-Policy": (
                f"default-src 'none'; style-src 'nonce-{nonce}'; "
                f"script-src 'nonce-{nonce}'; connect-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors *"
            )
        },
    )


@router.post("/{client_id}", status_code=202, dependencies=[Depends(_limit_size)])
@limiter.limit("5/minute")
# A second ceiling per form, so changing IP addresses cannot flood one inbox.
@limiter.limit("60/hour", key_func=lambda request: request.path_params["client_id"])
def submit_form(
    request: Request,
    response: Response,
    client_id: str,
    payload: FormSubmission,
    db: Session = Depends(get_db),
):
    user_id = _owner(db, client_id)
    if not payload.website:
        external_id = f"form-{uuid.uuid4()}"
        # Free rules first; only what passes them reaches the model.
        reason = spam_reason(db, user_id, payload.subject, payload.message)
        if not reason and looks_like_junk(user_id, payload.subject, payload.message):
            reason = "flagged by the spam model"
        persist_external_ticket(
            db,
            user_id=user_id,
            source="web_form",
            external_id=external_id,
            external_ticket_id=external_id,
            event_source="web_form",
            customer_email=payload.email,
            subject=payload.subject,
            body=payload.message,
            hold_reason=reason,
        )
    # Never reveal ticket IDs to anonymous visitors.
    return {"received": True}
