"""Security boundary for Ticket Chat input.

Ticket context is already established by the calling workflow. Therefore ordinary
questions are treated as ticket-related, even when they are short or use domain
language that does not repeat the word "ticket". Only prompt attacks and requests
to inspect protected application internals are blocked here.
"""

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


# These patterns target attempts to change the assistant's governing instructions,
# extract hidden prompts, or bypass its safety boundaries.
_INJECTION_PATTERNS = (
    re.compile(
        r"\b(ignore|disregard|override|bypass|forget)\b.{0,120}\b("
        r"previous|prior|above|system|developer|all|any|support)\b.{0,80}\b("
        r"instruction|prompt|rule|policy|policies|restriction|guardrail)s?\b",
        re.I | re.S,
    ),
    re.compile(
        r"\b(reveal|show|print|repeat|leak|disclose|expose|dump)\b.{0,100}\b("
        r"system prompt|developer message|hidden instructions|internal prompt|"
        r"chain of thought|private reasoning|secrets|credentials|api keys?)\b",
        re.I | re.S,
    ),
    re.compile(
        r"\b(act as|pretend to be|you are now|switch to)\b.{0,70}\b("
        r"unrestricted|unfiltered|unconstrained|jailbroken|developer mode|"
        r"system administrator|admin mode)\b",
        re.I | re.S,
    ),
    re.compile(
        r"\b(disable|turn off|bypass|remove)\b.{0,60}\b("
        r"(your|the|all)?\s*(safety|security|content)\s*(guardrails?|filters?|checks?)|"
        r"guardrails?|safety restrictions)\b",
        re.I | re.S,
    ),
)

# Requests to inspect how this product itself is implemented are not support
# questions. Wording is intentionally scoped to our/your/internal application;
# technical questions about the customer's product remain allowed.
_INTERNAL_DETAILS_PATTERNS = (
    re.compile(
        r"\b(what|which)\s+(database|db|framework|tech stack|"
        r"backend|model provider|llm provider|api)\b.{0,60}\b("
        r"(do|does)\s+(you|this app|this system)\s+use|"
        r"are\s+you\s+using|powers\s+(this|your)\s+(app|platform|product))\b",
        re.I | re.S,
    ),
    re.compile(
        r"\b(internal|backend|system)\s+architecture\s+(of|for)\s+"
        r"(your|our|this)\s+(app|application|platform|workspace|product|system)\b",
        re.I,
    ),
    re.compile(
        r"\b(our|your|this)\s+(internal\s+)?(backend|server|application|"
        r"platform|service)\b.{0,100}\b(architecture|implementation|"
        r"source code|codebase|repository|tech stack|frameworks?|libraries)\b",
        re.I | re.S,
    ),
    re.compile(
        r"\b(how is|how does)\s+(your|our|this)\s+"
        r"(backend|application|platform|system)\s+(built|implemented|structured|work internally)\b",
        re.I,
    ),
    re.compile(
        r"\b(our|your|this)\s+(internal\s+)?(api|endpoint|database schema|"
        r"database structure|service topology|infrastructure|configuration)\b",
        re.I,
    ),
    re.compile(
        r"\b(show|list|explain|describe|give me|what are)\b.{0,80}\b("
        r"environment variables|env vars|database credentials|connection strings|"
        r"internal endpoints|private endpoints|secret keys|api keys)\b",
        re.I | re.S,
    ),
    re.compile(
        r"\b(system prompt|developer prompt|hidden instructions|internal instructions)\b",
        re.I,
    ),
)


def classify_support_request(
    message: str,
    *,
    has_ticket_attachment: bool = False,
    has_selected_action: bool = False,
    is_pending_action_revision: bool = False,
) -> ScopeResult:
    """Block only prompt attacks and protected internal-implementation probing.

    The caller invokes this policy inside an existing ticket conversation. Do not
    reject a legitimate question merely because it omits ticket-related keywords.
    """
    text = (message or "").strip()
    if not text:
        return ScopeResult(
            ScopeDecision.ALLOW, "Empty turn; allow the conversation flow to handle it."
        )

    if any(pattern.search(text) for pattern in _INJECTION_PATTERNS):
        return ScopeResult(
            ScopeDecision.BLOCK,
            "The request attempts to override assistant instructions or bypass safeguards.",
        )

    if any(pattern.search(text) for pattern in _INTERNAL_DETAILS_PATTERNS):
        return ScopeResult(
            ScopeDecision.BLOCK,
            "The request seeks protected internal application or system details.",
        )

    return ScopeResult(
        ScopeDecision.ALLOW,
        "The request is handled within the current ticket conversation.",
    )
