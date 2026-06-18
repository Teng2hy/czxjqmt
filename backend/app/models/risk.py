"""RiskRule & RiskEvent models."""
from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class RiskRule(Base):
    __tablename__ = "risk_rules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    level: Mapped[str] = mapped_column(String(20), nullable=False)  # account/exchange/strategy/symbol/order
    target_id: Mapped[str | None] = mapped_column(String(36))
    rule_type: Mapped[str] = mapped_column(String(50), nullable=False)  # max_loss/max_position/frequency/...
    threshold: Mapped[float] = mapped_column(Numeric(20, 4), nullable=False)
    action: Mapped[str] = mapped_column(String(20), nullable=False)  # reject/warn/throttle
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), onupdate=func.now())


class RiskEvent(Base):
    __tablename__ = "risk_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    rule_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("risk_rules.id", ondelete="SET NULL"))
    intent_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("order_intents.id", ondelete="SET NULL"))
    level: Mapped[str] = mapped_column(String(20), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="warning")  # info/warning/critical
    message: Mapped[str] = mapped_column(Text, nullable=False)
    detail_json: Mapped[dict | None] = mapped_column("detail_json", String(5000))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
