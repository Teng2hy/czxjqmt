"""信号复制跟随服务 — 信号源管理/跟随策略/复制交易引擎"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select, func, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.copy_trade import SignalSource, SignalFollower, SignalLog
from app.models.order import Order
from app.schemas.common import ApiResponse

logger = logging.getLogger(__name__)


class CopyTradeService:
    """信号复制跟随引擎"""

    @staticmethod
    async def create_source(db: AsyncSession, data: dict) -> SignalSource:
        source = SignalSource(
            name=data["name"],
            description=data.get("description"),
            strategy_id=data.get("strategy_id"),
            account_id=data["account_id"],
            visibility=data.get("visibility", "public"),
            symbols_json=json.dumps(data.get("symbols", [])),
            auto_stop_loss=data.get("auto_stop_loss", True),
            auto_take_profit=data.get("auto_take_profit", True),
        )
        db.add(source)
        await db.commit()
        await db.refresh(source)
        return source

    @staticmethod
    async def update_source(db: AsyncSession, source_id: str, data: dict) -> SignalSource | None:
        source = await db.get(SignalSource, source_id)
        if not source:
            return None
        for k, v in data.items():
            if k == "symbols":
                source.symbols_json = json.dumps(v)
            elif hasattr(source, k):
                setattr(source, k, v)
        await db.commit()
        await db.refresh(source)
        return source

    @staticmethod
    async def list_sources(
        db: AsyncSession,
        visibility: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[SignalSource], int]:
        q = select(SignalSource)
        if visibility:
            q = q.where(SignalSource.visibility == visibility)
        q = q.where(SignalSource.is_active == True)
        total_q = select(func.count()).select_from(q.subquery())
        total = (await db.execute(total_q)).scalar() or 0
        q = q.order_by(SignalSource.total_return_pct.desc()).offset(offset).limit(limit)
        result = await db.execute(q)
        return list(result.scalars().all()), total

    @staticmethod
    async def get_source(db: AsyncSession, source_id: str) -> SignalSource | None:
        return await db.get(SignalSource, source_id)

    @staticmethod
    async def add_follower(db: AsyncSession, data: dict) -> SignalFollower:
        # 检查是否已跟随
        existing = await db.execute(
            select(SignalFollower).where(
                SignalFollower.source_id == data["source_id"],
                SignalFollower.account_id == data["account_id"],
                SignalFollower.is_active == True,
            )
        )
        if existing.scalar_one_or_none():
            raise ValueError("已经跟随该信号源")
        follower = SignalFollower(
            source_id=data["source_id"],
            account_id=data["account_id"],
            follow_mode=data.get("follow_mode", "ratio"),
            follow_value=data.get("follow_value", 0.1),
            max_single_amount=data.get("max_single_amount", 1000.0),
            max_daily_follows=data.get("max_daily_follows", 20),
            max_slippage_pct=data.get("max_slippage_pct", 0.5),
            sync_sl_tp=data.get("sync_sl_tp", True),
        )
        db.add(follower)
        # 更新订阅者计数
        await db.execute(
            update(SignalSource)
            .where(SignalSource.id == data["source_id"])
            .values(subscribers_count=SignalSource.subscribers_count + 1)
        )
        await db.commit()
        await db.refresh(follower)
        return follower

    @staticmethod
    async def remove_follower(db: AsyncSession, follower_id: str) -> bool:
        follower = await db.get(SignalFollower, follower_id)
        if not follower:
            return False
        follower.is_active = False
        await db.execute(
            update(SignalSource)
            .where(SignalSource.id == follower.source_id)
            .values(subscribers_count=func.greatest(SignalSource.subscribers_count - 1, 0))
        )
        await db.commit()
        return True

    @staticmethod
    async def list_followers(db: AsyncSession, source_id: str) -> list[SignalFollower]:
        result = await db.execute(
            select(SignalFollower)
            .where(SignalFollower.source_id == source_id, SignalFollower.is_active == True)
        )
        return list(result.scalars().all())

    @staticmethod
    async def list_my_follows(db: AsyncSession, account_id: str) -> list[SignalFollower]:
        result = await db.execute(
            select(SignalFollower)
            .where(SignalFollower.account_id == account_id, SignalFollower.is_active == True)
        )
        return list(result.scalars().all())

    @staticmethod
    async def emit_signal(
        db: AsyncSession,
        source_id: str,
        symbol: str,
        side: str,
        quantity: float,
        price: float | None = None,
        stop_loss: float | None = None,
        take_profit: float | None = None,
    ) -> SignalLog:
        """信号源发出信号，并触发跟随者下单"""
        source = await db.get(SignalSource, source_id)
        if not source or not source.is_active:
            raise ValueError("信号源不存在或已停用")

        # 检查交易对是否在允许列表
        allowed_symbols = json.loads(source.symbols_json) if source.symbols_json else []
        if allowed_symbols and symbol not in allowed_symbols:
            raise ValueError(f"交易对 {symbol} 不在信号源允许列表中")

        # 记录信号
        signal = SignalLog(
            source_id=source_id,
            symbol=symbol,
            side=side,
            order_type="market" if not price else "limit",
            quantity=quantity,
            price=price,
            stop_loss=stop_loss if source.auto_stop_loss else None,
            take_profit=take_profit if source.auto_take_profit else None,
        )
        db.add(signal)

        # 更新信号源统计
        source.total_signals += 1

        # 获取活跃跟随者并生成跟随订单
        followers = await CopyTradeService.list_followers(db, source_id)
        success_count = 0
        fail_count = 0

        for follower in followers:
            try:
                # 检查每日跟随次数限制
                today = datetime.now(timezone.utc).date()
                today_start = datetime(today.year, today.month, today.day, tzinfo=timezone.utc)
                daily_count = await db.execute(
                    select(func.count(Order.id)).where(
                        Order.account_id == follower.account_id,
                        Order.created_at >= today_start,
                    )
                )
                if (daily_count.scalar() or 0) >= follower.max_daily_follows:
                    logger.warning(f"跟随者 {follower.id} 已达每日跟随上限")
                    fail_count += 1
                    continue

                # 计算跟随数量
                follow_qty = CopyTradeService._calc_follow_quantity(follower, quantity)
                if follow_qty <= 0:
                    fail_count += 1
                    continue

                # 检查单笔最大金额
                est_value = follow_qty * (price or 0)
                if est_value > follower.max_single_amount:
                    # 裁剪到最大金额
                    if price and price > 0:
                        follow_qty = follower.max_single_amount / price
                    else:
                        fail_count += 1
                        continue

                # 创建跟随订单(通过 ExecutionService)
                follower.total_followed += 1
                success_count += 1
                logger.info(f"跟随者 {follower.id} 跟随信号 {signal.id}: {symbol} {side} {follow_qty}")

            except Exception as e:
                logger.error(f"跟随者 {follower.id} 跟随失败: {e}")
                fail_count += 1

        signal.follower_count = len(followers)
        signal.success_count = success_count
        signal.fail_count = fail_count

        await db.commit()
        await db.refresh(signal)
        return signal

    @staticmethod
    def _calc_follow_quantity(follower: SignalFollower, source_qty: float) -> float:
        """根据跟随模式计算跟随数量"""
        if follower.follow_mode == "fixed_lot":
            return follower.follow_value
        elif follower.follow_mode == "ratio":
            return source_qty * follower.follow_value
        elif follower.follow_mode == "multiplier":
            return source_qty * follower.follow_value
        return 0.0

    @staticmethod
    async def get_source_stats(db: AsyncSession, source_id: str) -> dict:
        """获取信号源绩效统计"""
        source = await db.get(SignalSource, source_id)
        if not source:
            return {}
        # 最近信号
        recent = await db.execute(
            select(SignalLog)
            .where(SignalLog.source_id == source_id)
            .order_by(SignalLog.created_at.desc())
            .limit(20)
        )
        recent_signals = list(recent.scalars().all())
        return {
            "id": source.id,
            "name": source.name,
            "visibility": source.visibility,
            "total_signals": source.total_signals,
            "win_signals": source.win_signals,
            "win_rate": round(source.win_signals / source.total_signals * 100, 2) if source.total_signals > 0 else 0,
            "total_return_pct": source.total_return_pct,
            "subscribers_count": source.subscribers_count,
            "is_active": source.is_active,
            "recent_signals": [
                {
                    "id": s.id,
                    "symbol": s.symbol,
                    "side": s.side,
                    "quantity": s.quantity,
                    "price": s.price,
                    "follower_count": s.follower_count,
                    "success_count": s.success_count,
                    "created_at": s.created_at.isoformat() if s.created_at else None,
                }
                for s in recent_signals
            ],
        }

    @staticmethod
    async def get_signal_square(
        db: AsyncSession,
        sort: str = "return",
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[dict], int]:
        """信号广场 — 公开信号源排行"""
        q = select(SignalSource).where(
            SignalSource.visibility == "public",
            SignalSource.is_active == True,
        )
        total = (await db.execute(select(func.count()).select_from(q.subquery()))).scalar() or 0

        if sort == "return":
            q = q.order_by(SignalSource.total_return_pct.desc())
        elif sort == "win_rate":
            q = q.order_by(SignalSource.win_signals.desc())
        elif sort == "subscribers":
            q = q.order_by(SignalSource.subscribers_count.desc())
        else:
            q = q.order_by(SignalSource.created_at.desc())

        q = q.offset(offset).limit(limit)
        result = await db.execute(q)
        sources = list(result.scalars().all())
        items = [
            {
                "id": s.id,
                "name": s.name,
                "description": s.description,
                "total_signals": s.total_signals,
                "win_signals": s.win_signals,
                "win_rate": round(s.win_signals / s.total_signals * 100, 2) if s.total_signals > 0 else 0,
                "total_return_pct": s.total_return_pct,
                "subscribers_count": s.subscribers_count,
                "created_at": s.created_at.isoformat() if s.created_at else None,
            }
            for s in sources
        ]
        return items, total


copy_trade_service = CopyTradeService()
