from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from app.llm.pricing import calculate_cost_usd, get_pricing

logger = logging.getLogger(__name__)


def _uuid_or_none(value: Any) -> uuid.UUID | None:
    if value is None or value == "":
        return None
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return None


@dataclass(frozen=True)
class UsageContext:
    workflow: str
    agent_name: str
    operation: str
    user_id: uuid.UUID | str | None = None
    ticket_id: uuid.UUID | str | None = None
    conversation_id: uuid.UUID | str | None = None
    execution_id: uuid.UUID | str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


def record_usage(
    *,
    context: UsageContext,
    provider: str,
    model: str,
    input_tokens: int | None = None,
    output_tokens: int | None = None,
    total_tokens: int | None = None,
    latency_ms: int | None = None,
    status: str = "succeeded",
    error_type: str | None = None,
    metadata: dict[str, Any] | None = None,
    modality: str = "text",
    processing_tier: str = "standard",
    context_tier: str = "short",
    cached_input_tokens: int | None = None,
) -> None:
    """Persist one provider invocation in an independent short-lived DB session.

    Usage logging must never turn a successful model call into a failed workflow.
    """
    try:
        from app.db.session import SessionLocal
        from app.models.llm_usage import LLMUsage

        if total_tokens is None and input_tokens is not None and output_tokens is not None:
            total_tokens = input_tokens + output_tokens
        combined_metadata = {**context.metadata, **(metadata or {})}
        resolved_modality = str(combined_metadata.get("modality", modality)).lower()
        record = LLMUsage(
            user_id=_uuid_or_none(context.user_id),
            ticket_id=_uuid_or_none(context.ticket_id),
            conversation_id=_uuid_or_none(context.conversation_id),
            execution_id=_uuid_or_none(context.execution_id),
            modality=resolved_modality[:30],
            processing_tier=processing_tier[:30],
            context_tier=context_tier[:30],
            cached_input_tokens=cached_input_tokens,
            workflow=context.workflow[:80],
            agent_name=context.agent_name[:100],
            operation=context.operation[:80],
            provider=provider[:40],
            model=model[:160],
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            estimated_cost_usd=None,
            latency_ms=max(0, latency_ms) if latency_ms is not None else None,
            status=status[:20],
            error_type=error_type[:120] if error_type else None,
            metadata_json=combined_metadata,
        )
        with SessionLocal() as db:
            if status == "succeeded" and (input_tokens is not None or output_tokens is not None):
                pricing = get_pricing(
                    db,
                    provider=provider,
                    model=model,
                    modality=resolved_modality,
                    processing_tier=processing_tier,
                    context_tier=context_tier,
                )
                if pricing is not None:
                    record.pricing_id = pricing.id
                    record.estimated_cost_usd = calculate_cost_usd(
                        pricing=pricing,
                        input_tokens=input_tokens,
                        output_tokens=output_tokens,
                        cached_input_tokens=cached_input_tokens,
                    )
            db.add(record)
            db.commit()
    except Exception:
        logger.exception("Could not persist LLM usage; continuing without blocking workflow")


def extract_token_usage(
    response: Any,
) -> tuple[int | None, int | None, int | None, int | None]:
    """Extract token usage, including cached input, from LangChain/OpenAI shapes."""
    input_tokens = output_tokens = total_tokens = cached_input_tokens = None

    usage_metadata = getattr(response, "usage_metadata", None)
    if isinstance(usage_metadata, dict):
        input_tokens = usage_metadata.get("input_tokens")
        output_tokens = usage_metadata.get("output_tokens")
        total_tokens = usage_metadata.get("total_tokens")
        input_details = usage_metadata.get("input_token_details") or {}
        if isinstance(input_details, dict):
            cached_input_tokens = input_details.get(
                "cache_read", input_details.get("cached_tokens")
            )

    response_metadata = getattr(response, "response_metadata", None)
    llm_output = getattr(response, "llm_output", None)
    usage_sources = []
    if isinstance(response_metadata, dict):
        usage_sources.extend([
            response_metadata.get("token_usage"),
            response_metadata.get("usage"),
        ])
    if isinstance(llm_output, dict):
        usage_sources.append(llm_output.get("token_usage"))

    for token_usage in usage_sources:
        if not isinstance(token_usage, dict):
            continue
        input_tokens = input_tokens if input_tokens is not None else token_usage.get(
            "prompt_tokens", token_usage.get("input_tokens")
        )
        output_tokens = output_tokens if output_tokens is not None else token_usage.get(
            "completion_tokens", token_usage.get("output_tokens")
        )
        total_tokens = total_tokens if total_tokens is not None else token_usage.get(
            "total_tokens"
        )
        prompt_details = token_usage.get("prompt_tokens_details") or {}
        input_details = token_usage.get("input_tokens_details") or {}
        for details in (prompt_details, input_details):
            if cached_input_tokens is None and isinstance(details, dict):
                cached_input_tokens = details.get(
                    "cached_tokens", details.get("cache_read")
                )

    values = (input_tokens, output_tokens, total_tokens, cached_input_tokens)
    try:
        parsed = tuple(int(value) if value is not None else None for value in values)
    except (TypeError, ValueError):
        return None, None, None, None
    input_tokens, output_tokens, total_tokens, cached_input_tokens = parsed
    if total_tokens is None and input_tokens is not None and output_tokens is not None:
        total_tokens = input_tokens + output_tokens
    if cached_input_tokens is not None:
        cached_input_tokens = max(0, cached_input_tokens)
        if input_tokens is not None:
            cached_input_tokens = min(input_tokens, cached_input_tokens)
    return input_tokens, output_tokens, total_tokens, cached_input_tokens
