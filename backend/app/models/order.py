"""OrderIntent & Order models."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, generate_uuid


class OrderIntent(Base):
    __tablename__ = "order_intents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    strategy_id: Mapped[str] = mapped_column(String(36), ForeignKey("strategies.id", ondelete="SET NULL"))
    account_id: Mapped[str] = mapped_column(String(36), ForeignKey("accounts.id", ondelete="SET NULL"))
    symbol: Mapped[str] = mapped_column(String(30), nullable=False)
    side: Mapped[str] = mapped_column(String(10), nullable=False)  # buy/sell
    order_type: Mapped[str] = mapped_column(String(20), nullable=False)  # market/limit
    quantity: Mapped[float] = mapped_column(Numeric(20, 8), nullable=False)
    price: Mapped[float | None] = mapped_column(Numeric(20, 8))
    risk_status: Mapped[str] = mapped_column(String(20), default="pending")  # pending/approved/rejected
    risk_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        # 复合索引：按账户+状态查询（最频繁的查询模式）
        # 按账户+创建时间倒序（订单列表）
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    intent_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("order_intents.id", ondelete="SET NULL"))
    strategy_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("strategies.id", ondelete="SET NULL"))
    account_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("accounts.id", ondelete="SET NULL"))
    exchange_order_id: Mapped[str | None] = mapped_column(String(100))
    symbol: Mapped[str] = mapped_column(String(30), nullable=False)
    side: Mapped[str] = mapped_column(String(10), nullable=False)
    order_type: Mapped[str] = mapped_column(String(20), nullable=False)
    quantity: Mapped[float] = mapped_column(Numeric(20, 8), nullable=False)
    price: Mapped[float | None] = mapped_column(Numeric(20, 8))
    filled_quantity: Mapped[float] = mapped_column(Numeric(20, 8), default=0)
    avg_fill_price: Mapped[float | None] = mapped_column(Numeric(20, 8))
    fee: Mapped[float | None] = mapped_column(Numeric(20, 8))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    # pending/submitted/partial/filled/canceled/rejected/error
    error_message: Mapped[str | None] = mapped_column(Text)
    is_paper: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), onupdate=func.now())
