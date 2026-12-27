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
