"""Seed verified OpenAI prices for models configured in this backend.

Run after the llm_model_pricing table has been synchronized:
    python -m scripts.seed_llm_pricing --dry-run
    python -m scripts.seed_llm_pricing

Rates are USD per 1 million tokens. The seed is intentionally limited to
models currently configured by this application. Re-running is idempotent.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.llm.pricing import calculate_cost_usd, get_pricing
from app.models.llm_model_pricing import LLMModelPricing
from app.models.llm_usage import LLMUsage

OPENAI_PRICING_URL = "https://developers.openai.com/api/docs/pricing"


@dataclass(frozen=True)
class PricingSeed:
    provider: str
    model: str
    modality: str
    input_price: Decimal | None
    output_price: Decimal | None
    cached_input_price: Decimal | None
    pricing_unit: str = "per_1m_tokens"
    processing_tier: str = "standard"
    context_tier: str = "short"
    source_notes: str = "OpenAI standard API pricing; USD per 1M tokens."


# Models referenced by app/core/config.py. gpt-5-nano is retained because it
# is the configured default even though OpenAI has announced its deprecation.
SEED_PRICING: tuple[PricingSeed, ...] = (
    PricingSeed(
        provider="openai", model="gpt-6-luna", modality="text",
        input_price=Decimal("0.10"), output_price=Decimal("0.50"),
        cached_input_price=Decimal("0.01"),
        source_notes="GPT-6 Luna standard short-context text pricing; cache writes not tracked.",
    ),
    PricingSeed(
        provider="openai", model="gpt-5-nano", modality="text",
        input_price=Decimal("0.05"), output_price=Decimal("0.40"),
        cached_input_price=Decimal("0.005"),
        source_notes="GPT-5 nano standard text token pricing; model is deprecated.",
    ),
    PricingSeed(
        provider="openai", model="gpt-4o-mini", modality="text",
        input_price=Decimal("0.15"), output_price=Decimal("0.60"),
        cached_input_price=Decimal("0.075"),
        source_notes="GPT-4o mini standard text token pricing.",
    ),
    PricingSeed(
        provider="openai", model="gpt-4o-mini", modality="image",
        input_price=Decimal("0.15"), output_price=Decimal("0.60"),
        cached_input_price=Decimal("0.075"),
        source_notes="GPT-4o mini image input is token-billed at model input rates; output is text.",
    ),
    PricingSeed(
        provider="openai", model="gpt-4o-mini-transcribe", modality="audio",
        input_price=Decimal("1.25"), output_price=Decimal("5.00"),
        cached_input_price=None,
        source_notes="GPT-4o mini transcribe audio token pricing.",
    ),
    PricingSeed(
        provider="openai", model="text-embedding-3-small", modality="embedding",
        input_price=Decimal("0.02"), output_price=Decimal("0"),
        cached_input_price=None,
        source_notes="Embedding input token price; embeddings have no output token charge.",
    ),
)


def _same_rates(row: LLMModelPricing, seed: PricingSeed) -> bool:
    return (
        row.input_price == seed.input_price
        and row.output_price == seed.output_price
        and row.cached_input_price == seed.cached_input_price
        and row.pricing_unit == seed.pricing_unit
        and row.currency == "USD"
    )


def seed_llm_pricing(db: Session, *, dry_run: bool = False) -> dict[str, int]:
    now = datetime.now(timezone.utc)
    counts = {"inserted": 0, "unchanged": 0, "superseded": 0}

    for seed in SEED_PRICING:
        stmt = (
            select(LLMModelPricing)
            .where(
                LLMModelPricing.provider == seed.provider,
                LLMModelPricing.model == seed.model,
                LLMModelPricing.modality == seed.modality,
                LLMModelPricing.processing_tier == seed.processing_tier,
                LLMModelPricing.context_tier == seed.context_tier,
                LLMModelPricing.is_active.is_(True),
                LLMModelPricing.effective_from <= now,
                (LLMModelPricing.effective_to.is_(None)
                 | (LLMModelPricing.effective_to > now)),
            )
            .order_by(LLMModelPricing.effective_from.desc())
        )
        existing_rows = list(db.scalars(stmt).all())
        current = existing_rows[0] if existing_rows else None

        if current is not None and _same_rates(current, seed):
            counts["unchanged"] += 1
            continue

        if not dry_run:
            for old_row in existing_rows:
                # Keep historical rows enabled; effective_to bounds their validity.
                old_row.effective_to = now
            db.add(
                LLMModelPricing(
                    provider=seed.provider,
                    model=seed.model,
                    modality=seed.modality,
                    processing_tier=seed.processing_tier,
                    context_tier=seed.context_tier,
                    pricing_unit=seed.pricing_unit,
                    input_price=seed.input_price,
                    output_price=seed.output_price,
                    cached_input_price=seed.cached_input_price,
                    currency="USD",
                    effective_from=now,
                    effective_to=None,
                    is_active=True,
                    source_url=OPENAI_PRICING_URL,
                    source_notes=seed.source_notes,
                    metadata_json={"seed": "scripts.seed_llm_pricing"},
                )
            )
        counts["inserted"] += 1
        counts["superseded"] += len(existing_rows)

    if dry_run:
        db.rollback()
    else:
        db.commit()
    return counts


def backfill_costs(db: Session) -> int:
    """Price earlier successful calls that were recorded without a matching rate.

    Uses the currently active rate and never changes a call that has a cost.
    """
    rows = db.scalars(
        select(LLMUsage).where(
            LLMUsage.status == "succeeded",
            LLMUsage.estimated_cost_usd.is_(None),
            LLMUsage.input_tokens.is_not(None),
        )
    ).all()
    updated = 0
    for row in rows:
        pricing = get_pricing(
            db,
            provider=row.provider,
            model=row.model,
            modality=row.modality,
            processing_tier=row.processing_tier,
            context_tier=row.context_tier,
        )
        if pricing is None:
            continue
        cost = calculate_cost_usd(
            pricing=pricing,
            input_tokens=row.input_tokens,
            output_tokens=row.output_tokens,
            cached_input_tokens=row.cached_input_tokens,
        )
        if cost is not None:
            row.pricing_id = pricing.id
            row.estimated_cost_usd = cost
            updated += 1
    db.commit()
    return updated


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed OpenAI model pricing")
    parser.add_argument("--dry-run", action="store_true", help="Preview without writing")
    parser.add_argument(
        "--backfill",
        action="store_true",
        help="Also price past calls that have no cost",
    )
    args = parser.parse_args()

    with SessionLocal() as db:
        counts = seed_llm_pricing(db, dry_run=args.dry_run)
        if args.backfill and not args.dry_run:
            print(f"Backfilled cost for {backfill_costs(db)} past calls.")

    mode = "Preview" if args.dry_run else "Applied"
    print(
        f"{mode}: {counts['inserted']} pricing rows to insert, "
        f"{counts['unchanged']} unchanged, "
        f"{counts['superseded']} existing rows to supersede."
    )


if __name__ == "__main__":
    main()