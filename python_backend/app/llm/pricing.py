from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.models.llm_model_pricing import LLMModelPricing

logger = logging.getLogger(__name__)
_CACHE_TTL_SECONDS = 300
_cache_lock = threading.Lock()
_pricing_cache: dict[tuple[str, str, str, str, str], tuple[float, dict | None]] = {}


@dataclass(frozen=True)
class PricingRate:
    id: object
    input_price: Decimal | None
    output_price: Decimal | None
    cached_input_price: Decimal | None
    pricing_unit: str


def clear_pricing_cache() -> None:
    """Clear in-process pricing cache (useful after administrative price changes)."""
    with _cache_lock:
        _pricing_cache.clear()


def get_pricing(
    db: Session,
    *,
    provider: str,
    model: str,
    modality: str = "text",
    processing_tier: str = "standard",
    context_tier: str = "short",
    at: datetime | None = None,
) -> PricingRate | None:
    historical_lookup = at is not None
    if at is None:
        at = datetime.now(timezone.utc)
    key = (
        provider.lower(), model, modality.lower(),
        processing_tier.lower(), context_tier.lower(),
    )
    now_mono = time.monotonic()
    if not historical_lookup:
        with _cache_lock:
            cached = _pricing_cache.get(key)
            if cached and cached[0] > now_mono:
                data = cached[1]
                if data is None:
                    return None
                return PricingRate(**data)

    stmt = (
        select(LLMModelPricing)
        .where(
            LLMModelPricing.provider == key[0],
            LLMModelPricing.model == model,
            LLMModelPricing.modality == key[2],
            LLMModelPricing.processing_tier == key[3],
            LLMModelPricing.context_tier == key[4],
            LLMModelPricing.is_active.is_(True),
            LLMModelPricing.effective_from <= at,
            or_(LLMModelPricing.effective_to.is_(None), LLMModelPricing.effective_to > at),
        )
        .order_by(LLMModelPricing.effective_from.desc())
        .limit(1)
    )
    row = db.scalar(stmt)
    data = None
    if row is not None:
        data = {
            "id": row.id,
            "input_price": row.input_price,
            "output_price": row.output_price,
            "cached_input_price": row.cached_input_price,
            "pricing_unit": row.pricing_unit,
        }
    if not historical_lookup:
        with _cache_lock:
            _pricing_cache[key] = (now_mono + _CACHE_TTL_SECONDS, data)
    return PricingRate(**data) if data else None


def calculate_cost_usd(
    *,
    pricing: PricingRate,
    input_tokens: int | None,
    output_tokens: int | None,
    cached_input_tokens: int | None = None,
) -> Decimal | None:
    """Calculate token-based USD cost. Non-token billing units need dedicated usage quantities."""
    if pricing.pricing_unit != "per_1m_tokens":
        return None
    if input_tokens is None and output_tokens is None:
        return None
    try:
        total_input = max(0, input_tokens or 0)
        total_output = max(0, output_tokens or 0)
        cached = min(total_input, max(0, cached_input_tokens or 0))
        uncached = total_input - cached

        cost = Decimal("0")
        if uncached:
            if pricing.input_price is None:
                return None
            cost += Decimal(uncached) * pricing.input_price / Decimal(1_000_000)
        if cached:
            cached_rate = pricing.cached_input_price
            if cached_rate is None:
                if pricing.input_price is None:
                    return None
                cached_rate = pricing.input_price
            cost += Decimal(cached) * cached_rate / Decimal(1_000_000)
        if total_output:
            if pricing.output_price is None:
                return None
            cost += Decimal(total_output) * pricing.output_price / Decimal(1_000_000)
        return cost
    except (InvalidOperation, TypeError, ValueError):
        logger.exception("Could not calculate LLM usage cost")
        return None
