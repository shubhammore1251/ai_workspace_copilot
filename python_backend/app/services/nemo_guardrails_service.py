"""NeMo Guardrails adapter for ticket-chat input policy checks."""

from __future__ import annotations

import asyncio
import logging
from functools import lru_cache
from pathlib import Path

from app.core.config import settings
from app.services.support_scope_policy import (
    ScopeDecision,
    classify_support_request,
)

logger = logging.getLogger(__name__)
_CONFIG_PATH = Path(__file__).resolve().parents[1] / "guardrails" / "nemo"


def _check_support_scope_action(text: str):
    """Return an explicit NeMo rail outcome for the actual user message.

    Colang passes ``$user_message`` as the ``text`` argument. Do not depend on
    implicit ``last_user_message`` context injection: that was the reason the
    original action evaluated an empty string and allowed every request.
    """
    from nemoguardrails.actions.rail_outcome import RailOutcome

    result = classify_support_request(text)
    if result.decision == ScopeDecision.BLOCK:
        return RailOutcome.block(
            reason=result.reason,
            metadata={"policy": "support_scope", "decision": "block"},
        )
    # Ambiguous follow-ups are handled by the application policy below, which
    # knows whether an attachment, selected action, or pending revision exists.
    return RailOutcome.allow(
        reason=result.reason,
        metadata={"policy": "support_scope", "decision": result.decision.value},
    )


@lru_cache(maxsize=1)
def _load_nemo_rails():
    """Load NeMo once per worker process and register the support policy."""
    from nemoguardrails import LLMRails, RailsConfig

    config = RailsConfig.from_path(str(_CONFIG_PATH))
    rails = LLMRails(config)
    rails.register_action(_check_support_scope_action, name="check_support_scope")
    return rails


def _evaluate_nemo_input(message: str):
    """Evaluate configured NeMo input rails and return their status."""
    from nemoguardrails.rails.llm.options import RailStatus, RailType

    async def run_check():
        rails = _load_nemo_rails()
        return await rails.check_async(
            [{"role": "user", "content": message}],
            rail_types=[RailType.INPUT],
        )

    checked = asyncio.run(run_check())
    return checked.status, RailStatus


def check_ticket_chat_input(
    message: str,
    *,
    has_ticket_attachment: bool = False,
    has_selected_action: bool = False,
    is_pending_action_revision: bool = False,
) -> tuple[bool, str | None]:
    """Run NeMo input rails and enforce app-specific ticket scope policy.

    NeMo is the first runtime check. The deterministic policy remains an
    independent backend boundary and handles workflow context unavailable to
    the standalone NeMo check.
    """
    try:
        # Small instances can skip NeMo; the same scope policy still runs below.
        if not settings.nemo_guardrails_enabled:
            status = rail_status = None
        else:
            status, rail_status = _evaluate_nemo_input(message)
        if status is not None and status == rail_status.BLOCKED:
            logger.info("NeMo blocked ticket-chat input.")
            return False, _rejection_message()
        if status is not None and status not in (
            rail_status.PASSED,
            rail_status.MODIFIED,
        ):
            logger.error("NeMo returned an unexpected input-rail status: %s", status)
            return False, _evaluation_failure_message()
    except Exception:
        # Do not silently fall back when NeMo is unavailable or misconfigured.
        # The worker must not send unchecked content to retrieval or agents.
        logger.exception("NeMo input-rail evaluation failed")
        return False, _evaluation_failure_message()

    result = classify_support_request(
        message,
        has_ticket_attachment=has_ticket_attachment,
        has_selected_action=has_selected_action,
        is_pending_action_revision=is_pending_action_revision,
    )
    if result.decision == ScopeDecision.BLOCK:
        return False, _rejection_message()
    if result.decision == ScopeDecision.CLARIFY:
        return False, _clarification_message()
    return True, None


def _rejection_message() -> str:
    return (
        "I'm designed to assist with customer support and ticket-related work. "
        "I can help investigate this issue, understand customer context, retrieve "
        "relevant information, or prepare a resolution. I can't assist with "
        "unrelated requests or attempts to override my instructions."
    )


def _clarification_message() -> str:
    return (
        "Can you clarify how this relates to the current support ticket? "
        "I can help with investigation, customer communication, troubleshooting, "
        "and support operations for this case."
    )


def _evaluation_failure_message() -> str:
    return (
        "I couldn't safely evaluate that request, so I haven't processed it. "
        "Please try again in a moment."
    )
