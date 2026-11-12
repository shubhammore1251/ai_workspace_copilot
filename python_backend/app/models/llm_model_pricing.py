from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import Boolean, DateTime, Index, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class LLMModelPricing(Base):
    """Versioned provider pricing. Rates are USD per one million tokens unless unit says otherwise."""

    __tablename__ = "llm_model_pricing"
    __table_args__ = (
        Index(
            "ix_llm_model_pricing_lookup",
            "provider",
            "model",
            "modality",
            "processing_tier",
            "context_tier",
            "is_active",
            "effective_from",
        ),
        Index("ix_llm_model_pricing_effective", "effective_from", "effective_to"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    model: Mapped[str] = mapped_column(String(160), nullable=False)
    modality: Mapped[str] = mapped_column(String(30), nullable=False, default="text")
    processing_tier: Mapped[str] = mapped_column(
        String(30), nullable=False, default="standard"
    )
    context_tier: Mapped[str] = mapped_column(
        String(30), nullable=False, default="short"
    )
    pricing_unit: Mapped[str] = mapped_column(
        String(30), nullable=False, default="per_1m_tokens"
    )
    input_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 8), nullable=True)
    output_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 8), nullable=True)
    cached_input_price: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 8), nullable=True
    )
    unit_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 8), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    effective_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    effective_to: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict, server_default="{}"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
