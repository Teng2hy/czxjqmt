"""InstrumentRules model — precision and limit rules per trading pair."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Integer, Numeric, String, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import generate_uuid, Base


class InstrumentRule(Base):
    __tablename__ = "instrument_rules"

    id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), primary_key=True, default=generate_uuid
    )
    exchange_slug: Mapped[str] = mapped_column(String(50), nullable=False)
    symbol: Mapped[str] = mapped_column(String(50), nullable=False)
    market_type: Mapped[str] = mapped_column(String(20), nullable=False, default="spot")
    price_precision: Mapped[int] = mapped_column(Integer, nullable=False, default=8)
    quantity_precision: Mapped[int] = mapped_column(Integer, nullable=False, default=8)
    price_tick: Mapped[float] = mapped_column(Numeric, nullable=False, default=0.00000001)
    quantity_step: Mapped[float] = mapped_column(Numeric, nullable=False, default=0.00000001)
    min_quantity: Mapped[float] = mapped_column(Numeric, nullable=False, default=0)
    min_notional: Mapped[float] = mapped_column(Numeric, nullable=False, default=0)
    max_quantity: Mapped[float] = mapped_column(Numeric, nullable=False, default=999999999)
    max_leverage: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    contract_size: Mapped[float] = mapped_column(Numeric, nullable=False, default=1)
    raw_info: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default=text("'{}'"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), onupdate=lambda: datetime.now(timezone.utc)
    )
