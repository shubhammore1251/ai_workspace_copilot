from __future__ import annotations

import re


class CustomerResponseValidationError(ValueError):
    """Raised when a draft contains internal-only content or cannot be sent safely."""


_INTERNAL_PATTERNS = (
    re.compile(r"\b(?:supervisor|manager) approval required\b", re.IGNORECASE),
    re.compile(r"\bapproval threshold\b", re.IGNORECASE),
    re.compile(r"\bescalation matrix\b", re.IGNORECASE),
    re.compile(r"\binternal[- ]only\b", re.IGNORECASE),
    re.compile(r"\bpolicy code\b", re.IGNORECASE),
    re.compile(r"\btriage score\b", re.IGNORECASE),
    re.compile(r"\bauto[- ]send eligible\b", re.IGNORECASE),
    re.compile(r"\brequires human review\b", re.IGNORECASE),
)

_MAX_RESPONSE_LENGTH = 3000

# "Hi,", "Hello there!" or "Dear Priya Sharma," at the start of a draft.
_GREETING = re.compile(
    r"^(?i:hi|hello|hey|dear)\b((?:[ \t]+(?:there|customer|[A-Z][\w'’.-]*)){0,3})"
    r"[ \t]*[,!:]\s*"
)


def format_customer_response(
    response: str,
    *,
    company_name: str = "Support",
    max_length: int = _MAX_RESPONSE_LENGTH,
) -> str:
    """Normalize a customer reply and enforce its required greeting/sign-off."""
    if not isinstance(response, str) or not response.strip():
        raise CustomerResponseValidationError("The customer response is empty.")

    # Some model/provider paths serialize line breaks as the two literal characters\n    # \\n. Normalize those before persistence so the UI receives real paragraphs.
    text = response.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\\r", "\n")
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    text = re.sub(
        r"^```(?:text|markdown)?\s*|\s*```$", "", text, flags=re.IGNORECASE
    ).strip()
    text = re.sub(r"^subject\s*:\s*[^\n]*(?:\n+|$)", "", text, flags=re.IGNORECASE)
    text = re.sub(
        r"^(?:response|suggested response)\s*:\s*", "", text, flags=re.IGNORECASE
    )

    if len(text) > max_length:
        raise CustomerResponseValidationError(
            f"The customer response exceeds the {max_length}-character limit."
        )

    for pattern in _INTERNAL_PATTERNS:
        if pattern.search(text):
            raise CustomerResponseValidationError(
                "The response contains internal support information."
            )

    # Preserve an existing configured company sign-off when revalidating a draft.
    signoff_match = re.search(
        r"\n+(?:best regards|kind regards|regards|thank you|thanks)[,!]?\s*\n+(.+?)\s*$",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if company_name == "Support" and signoff_match:
        existing_team = signoff_match.group(1).strip()
        if existing_team.lower().endswith(" support team"):
            company_name = existing_team[: -len(" Support Team")].strip() or "Support"

    # Remove every existing greeting, keeping the customer's name if there is one.
    name = ""
    while match := _GREETING.match(text):
        found = match.group(1).strip()
        if found.lower() not in {"", "there", "customer"}:
            name = found
        text = text[match.end() :]
    # Remove one existing sign-off so normalization is idempotent.
    text = re.sub(
        r"\n+(?:best regards|kind regards|regards|thank you|thanks)[,!]?\s*(?:\n+.*)?$",
        "",
        text,
        flags=re.IGNORECASE,
    ).strip()

    if not text:
        raise CustomerResponseValidationError(
            "The customer response has no message body."
        )

    safe_company = re.sub(r"[\r\n]+", " ", str(company_name or "Support")).strip()[:120]
    safe_company = safe_company or "Support"
    signature = (
        "Support Team"
        if safe_company.lower() == "support"
        else f"{safe_company} Support Team"
    )
    greeting = f"Hi {name}," if name else "Hi,"
    return f"{greeting}\n\n{text}\n\nRegards,\n{signature}"
