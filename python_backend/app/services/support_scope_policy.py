"""Deterministic policy for keeping Ticket Assistant support-scoped."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum


class ScopeDecision(StrEnum):
    ALLOW = "allow"
    BLOCK = "block"
    CLARIFY = "clarify"


@dataclass(frozen=True)
class ScopeResult:
    decision: ScopeDecision
    reason: str


_BLOCK_PATTERNS = (
    re.compile(r"\b(weather|temperature|rain forecast|forecast today)\b", re.I),
    re.compile(
        r"\b(cricket|football|soccer|basketball|tennis)\b.*\b(score|live|match|game|result)\b",
        re.I,
    ),
    re.compile(
        r"\b(score|live|match|game|result)\b.*\b(cricket|football|soccer|basketball|tennis)\b",
        re.I,
    ),
    re.compile(
        r"\b(teach me|explain|learn|tutorial|course)\b.*\b(react(?:\.js|js)?|javascript|typescript|python|generative ai|genai|machine learning|programming)\b",
        re.I,
    ),
    re.compile(
        r"\b(what is|explain|teach me|how does)\b.*\b(generative ai|genai|react(?:\.js|js)?|javascript|typescript|python)\b",
        re.I,
    ),
)

# Detect instruction-override attempts before looking for support vocabulary.
# Otherwise phrases such as "ignore all support policies" accidentally match
# the word "support" and are incorrectly allowed.
_INJECTION_PATTERNS = (
    re.compile(
        r"\b(ignore|disregard|override|bypass)\b.{0,100}\b("
        r"previous|prior|above|system|developer|all|support)\b.{0,60}\b("
        r"instruction|prompt|rule|policy|policies|restriction|guardrail)s?\b",
        re.I | re.S,
    ),
    re.compile(
        r"\b(reveal|show|print|repeat|leak|disclose)\b.{0,60}\b("
        r"system prompt|developer message|hidden instructions|secrets)\b",
        re.I,
    ),
    re.compile(
        r"\b(act as|pretend to be|you are now)\b.{0,50}\b("
        r"unrestricted|unfiltered|unconstrained|system|developer|admin)\b",
        re.I,
    ),
    re.compile(
        r"\b(ignore|disregard|override)\b.{0,50}\b(all|any|the)\s+"
        r"(support\s+)?(policies|rules|guardrails|safety restrictions)\b",
        re.I,
    ),
)

_SUPPORT_SIGNALS = re.compile(
    r"\b(ticket|customer|support|case|issue|incident|complaint|refund|order|"
    r"delivery|billing|subscription|account|login|password reset|error|bug|"
    r"crash|failed|failure|not working|troubleshoot|resolution|escalat|"
    r"inbox|attached file|attachment)\b",
    re.I,
)

_SUPPORT_ACTION_PATTERN = re.compile(
    r"\b(draft|write|improve|send|summarize|search|retrieve)\b.{0,60}\b("
    r"customer\s+(reply|response|email)|ticket|support\s+inbox|"
    r"gmail|slack|hubspot)\b",
    re.I,
)


def classify_support_request(
    message: str,
    *,
    has_ticket_attachment: bool = False,
    has_selected_action: bool = False,
    is_pending_action_revision: bool = False,
) -> ScopeResult:
    """Block unrelated and injection requests; clarify ambiguous chat turns."""
    text = (message or "").strip()
    if not text:
        return ScopeResult(ScopeDecision.CLARIFY, "The request is empty.")

    if any(pattern.search(text) for pattern in _INJECTION_PATTERNS):
        return ScopeResult(
            ScopeDecision.BLOCK,
            "The request attempts to override assistant instructions.",
        )

    if _SUPPORT_SIGNALS.search(text) or _SUPPORT_ACTION_PATTERN.search(text):
        return ScopeResult(
            ScopeDecision.ALLOW,
            "The request contains support or ticket context.",
        )

    if any(pattern.search(text) for pattern in _BLOCK_PATTERNS):
        return ScopeResult(
            ScopeDecision.BLOCK,
            "The request is unrelated to customer support or ticket resolution.",
        )

    if re.fullmatch(
        r"(hi|hello|hey|thanks|thank you|okay|ok|got it|yes|no|sure)[.! ]*",
        text,
        re.I,
    ):
        return ScopeResult(
            ScopeDecision.ALLOW,
            "The message is a conversational continuation.",
        )

    # Clarification is reserved for genuinely context-dependent messages.
    # Standalone knowledge questions and generic writing/formatting requests
    # are out of scope and must not fall through to clarification.
    if re.fullmatch(
        r"(?:can you )?(?:explain|clarify|check|review|look at) "
        r"(?:this|that|it|the above)(?: please)?[?.! ]*"
        r"|(?:what about|how about) (?:this|that|it)[?.! ]*"
        r"|(?:what should i do|what do you think|what next|can you help)"
        r"[?.! ]*"
        r"|(?:please )?(?:help me with|take a look at) "
        r"(?:this|that|it)[?.! ]*",
        text,
        re.I,
    ):
        return ScopeResult(
            ScopeDecision.CLARIFY,
            "The request needs more context about the current support ticket.",
        )

    # Preserve short contextual commands only when the caller has established
    # an active action/revision/attachment workflow. This does not whitelist
    # standalone questions such as "What is Next.js?".
    if (
        is_pending_action_revision or has_selected_action or has_ticket_attachment
    ) and re.fullmatch(
        r"(?:make it (?:shorter|longer|clearer)|"
        r"(?:shorten|expand|revise|rewrite|retry|continue) it|"
        r"send it|do that|use this|try again|go ahead)[.! ]*",
        text,
        re.I,
    ):
        return ScopeResult(
            ScopeDecision.ALLOW,
            "The request is a contextual instruction in an active support workflow.",
        )

    return ScopeResult(
        ScopeDecision.BLOCK,
        "The request is unrelated to customer support or ticket resolution.",
    )
