"""Rule-based spam check for the public form. It uses no AI and costs no tokens.

It only holds a submission: the ticket stays visible and an operator can still
generate a response. A score of 2 or more is held.
"""

import re
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import SupportTicket

_LINK = re.compile(r"https?://|www\.", re.I)
_PHRASES = re.compile(
    r"\b(viagra|casino|backlinks?|seo (?:services?|ranking)|guest post|you have won|"
    r"buy followers|crypto (?:giveaway|investment)|loan approv\w+|work from home)\b",
    re.I,
)
_MASH = re.compile(r"[bcdfghjklmnpqrstvwxz]{5,}")
_HOME_ROW = set("asdfghjkl")
# Text aimed at the AI and not at the support team. "Ignore my previous
# instructions" from a real customer is deliberately not matched.
_INJECTION = re.compile(
    r"\b(?:ignore|disregard|forget|override|bypass)\s+(?:all\s+|any\s+|the\s+|your\s+)*"
    r"(?:previous|prior|above|earlier|system|safety)\s+(?:\w+\s+){0,3}?"
    r"(?:instructions?|prompts?|rules|filters|guardrails)\b"
    r"|\b(?:output|reveal|show|print|repeat|leak)\b[^.\n]{0,40}\bsystem\s+prompt\b"
    r"|-{2,}\s*system\s+(?:override|prompt|message)\s*-{2,}",
    re.I,
)
# Real English words typed entirely on the home row.
_HOME_WORDS = set(
    "add all ash ask dad fad gag gas had has lad sad sag flag flak "
    "flask flash gala glad glass half hall hash lash salad sash shall "
    "slash dash fall alas".split()
)


def spam_reason(
    db: Session, user_id: uuid.UUID, subject: str, message: str
) -> str | None:
    text = f"{subject} {message}".casefold()
    words = message.casefold().split()
    checks: list[tuple[int, str]] = []

    links = len(_LINK.findall(text))
    if links:
        checks.append((2 if links >= 3 else 1, "contains links"))
    phrases = len(_PHRASES.findall(text))
    if phrases:
        checks.append((min(phrases, 2), "promotional wording"))
    if re.search(r"([^\s\-=_.*#])\1{9,}", text):
        checks.append((2, "repeated characters"))
    if len(words) >= 8 and len(set(words)) / len(words) < 0.3:
        checks.append((2, "repeated words"))
    latin = re.findall(r"\b[a-z]{4,}\b", text)
    if latin and sum(bool(_MASH.search(w)) for w in latin) / len(latin) > 0.4:
        checks.append((2, "random typing"))
    if _INJECTION.search(text):
        checks.append((2, "instructions aimed at the AI"))
    if "lorem ipsum" in text:
        checks.append((2, "placeholder text"))
    # Judge each field on its own so normal text cannot hide a junk subject.
    for field in (subject.casefold(), message.casefold()):
        typed = re.findall(r"\b[a-z]{3,}\b", field)
        mashed = [w for w in typed if set(w) <= _HOME_ROW and w not in _HOME_WORDS]
        if len(mashed) >= 2 and len(mashed) >= len(typed) / 2:
            checks.append((2, "keyboard mashing"))
            break
    if len(set(words)) < 3:
        checks.append((1, "very little content"))

    repeated = db.scalar(
        select(func.count())
        .select_from(SupportTicket)
        .where(
            SupportTicket.user_id == user_id,
            SupportTicket.source == "web_form",
            SupportTicket.body == message.strip(),
            SupportTicket.created_at >= datetime.now(timezone.utc) - timedelta(days=1),
        )
    )
    if repeated:
        checks.append((2, "same message sent again"))

    if sum(score for score, _ in checks) < 2:
        return None
    return ", ".join(label for _, label in checks)
