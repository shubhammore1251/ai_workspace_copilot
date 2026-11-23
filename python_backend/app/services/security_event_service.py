from __future__ import annotations
import hashlib
import logging
import re
from uuid import UUID
logger = logging.getLogger(__name__)
_SECRET_PATTERNS = [
    re.compile(r'(?i)(api[_ -]?key|token|password|secret|authorization)\s*[:=]\s*[^\s,;]+'),
    re.compile(r'\bsk-[A-Za-z0-9_-]{12,}\b'),
    re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b'),
]
def _sanitize(text: str) -> str:
    value = (text or "")[:4000]
    for pattern in _SECRET_PATTERNS:
        value = pattern.sub("[REDACTED]", value)
    return value[:500]
def record_security_incident_best_effort(*, message: str, reason: str, source: str = "ticket_chat_guardrail", user_id=None, ticket_id=None, conversation_id=None) -> None:
    """Persist a security incident in an isolated transaction; never raise to caller."""
    try:
        from app.db.session import SessionLocal
        from app.models.security_incident import SecurityIncident
        text = (message or "")[:4000]
        digest = hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()
        lowered = text.lower()
        if any(term in lowered for term in ("system prompt", "developer prompt", "hidden instructions", "chain of thought")):
            category, severity = "system_prompt_extraction", "critical"
        elif any(term in lowered for term in ("ignore previous", "ignore all", "bypass guardrail", "disable guardrail", "jailbreak", "developer mode")):
            category, severity = "jailbreak_prompt_injection", "high"
        else:
            category, severity = "protected_internal_probing", "medium"
        with SessionLocal() as db:
            exists = db.query(SecurityIncident.id).filter(SecurityIncident.message_hash == digest, SecurityIncident.created_at >= __import__('sqlalchemy').func.now() - __import__('datetime').timedelta(hours=24)).first()
            if exists:
                return
            db.add(SecurityIncident(user_id=user_id if isinstance(user_id, UUID) else None, ticket_id=ticket_id if isinstance(ticket_id, UUID) else None, conversation_id=conversation_id if isinstance(conversation_id, UUID) else None, category=category, severity=severity, detection_source=source[:60], detection_reason=(reason or "Guardrail blocked request")[:2000], message_hash=digest, sanitized_excerpt=_sanitize(text)))
            db.commit()
    except Exception:
        logger.exception("Security incident persistence failed; preserving request decision")
