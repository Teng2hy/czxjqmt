"""信号源与复制跟随数据模型"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import String, Float, Integer, Boolean, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class SignalSource(Base):
    """信号源 — 发布交易信号供跟随者复制"""
    __tablename__ = "signal_sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    strategy_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("strategies.id"), nullable=True)
    account_id: Mapped[str] = mapped_column(String(36), ForeignKey("accounts.id"), nullable=False)
    # public = 任何人可见, private = 仅邀请
    visibility: Mapped[str] = mapped_column(String(20), default="public")
    # 配置
    symbols_json: Mapped[dict | None] = mapped_column(Text, nullable=True)  # 允许的交易对列表
    auto_stop_loss: Mapped[bool] = mapped_column(Boolean, default=True)
    auto_take_profit: Mapped[bool] = mapped_column(Boolean, default=True)
    # 统计
    total_signals: Mapped[int] = mapped_column(Integer, default=0)
    win_signals: Mapped[int] = mapped_column(Integer, default=0)
    total_return_pct: Mapped[float] = mapped_column(Float, default=0.0)
    subscribers_count: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime | None] = mapped_column(onupdate=lambda: datetime.now(timezone.utc))


class SignalFollower(Base):
    """信号跟随者 — 订阅信号源并复制交易"""
    __tablename__ = "signal_followers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    source_id: Mapped[str] = mapped_column(String(36), ForeignKey("signal_sources.id"), nullable=False)
    account_id: Mapped[str] = mapped_column(String(36), ForeignKey("accounts.id"), nullable=False)
    # 跟随模式: fixed_lot / ratio / multiplier
    follow_mode: Mapped[str] = mapped_column(String(20), default="ratio")
    # fixed_lot=固定手数, ratio=资金比例(0-1), multiplier=倍乘
    follow_value: Mapped[float] = mapped_column(Float, default=0.1)
    # 跟随风控
    max_single_amount: Mapped[float] = mapped_column(Float, default=1000.0)
    max_daily_follows: Mapped[int] = mapped_column(Integer, default=20)
    # 滑点保护(超过此百分比不跟随)
    max_slippage_pct: Mapped[float] = mapped_column(Float, default=0.5)
    # 自动同步止损止盈
    sync_sl_tp: Mapped[bool] = mapped_column(Boolean, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # 统计
    total_followed: Mapped[int] = mapped_column(Integer, default=0)
    total_pnl: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime | None] = mapped_column(onupdate=lambda: datetime.now(timezone.utc))


class SignalLog(Base):
    """信号日志 — 记录每次信号和跟随结果"""
    __tablename__ = "signal_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    source_id: Mapped[str] = mapped_column(String(36), ForeignKey("signal_sources.id"), nullable=False)
    # 信号内容
    symbol: Mapped[str] = mapped_column(String(30), nullable=False)
    side: Mapped[str] = mapped_column(String(10), nullable=False)  # buy/sell
    order_type: Mapped[str] = mapped_column(String(10), default="market")
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    stop_loss: Mapped[float | None] = mapped_column(Float, nullable=True)
    take_profit: Mapped[float | None] = mapped_column(Float, nullable=True)
    # 结果
    source_order_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    follower_count: Mapped[int] = mapped_column(Integer, default=0)
    success_count: Mapped[int] = mapped_column(Integer, default=0)
    fail_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc))


class ApiKeyOpen(Base):
    """API开放平台密钥"""
    __tablename__ = "api_keys_open"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    # 密钥(AES-256-GCM加密)
    key_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    key_prefix: Mapped[str] = mapped_column(String(10), nullable=False)  # 前8位用于识别
    # 权限: read_only / trade / full
    permission: Mapped[str] = mapped_column(String(20), default="read_only")
    # IP白名单(逗号分隔)
    ip_whitelist: Mapped[str | None] = mapped_column(Text, nullable=True)
    # 频率限制(次/分钟)
    rate_limit: Mapped[int] = mapped_column(Integer, default=60)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_used_at: Mapped[datetime | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc))
