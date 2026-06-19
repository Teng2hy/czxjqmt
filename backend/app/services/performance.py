"""Performance analytics service — attribution, risk metrics, trade statistics.

Provides:
  - Portfolio-level return/risk metrics
  - Per-strategy contribution analysis
  - Trade statistics breakdown
  - Equity curve and drawdown calculations
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone, timedelta
from typing import Any

from sqlalchemy import select, and_, func, extract
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.order import Order
from app.models.position import Position
from app.models.strategy import Strategy
from app.models.backtest import BacktestResult
from app.models.risk import RiskEvent

logger = logging.getLogger(__name__)


class PerformanceService:
    """Computes performance analytics from order/position/strategy data."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    # ------------------------------------------------------------------
    # Portfolio Performance
    # ------------------------------------------------------------------

    async def get_portfolio_performance(
        self,
        account_id: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> dict[str, Any]:
        """Compute portfolio-level performance metrics."""
        filters = [Order.status == "filled"]
        if account_id:
            filters.append(Order.account_id == account_id)
        if start_date:
            filters.append(Order.created_at >= start_date)
        if end_date:
            filters.append(Order.created_at < end_date)

        # --- Basic counts ---
        total_trades_result = await self._db.execute(
            select(func.count()).select_from(Order).where(and_(*filters))
        )
        total_trades = total_trades_result.scalar() or 0

        # --- Win/Loss calculation ---
        # A "win" = sell order where avg_fill_price > entry_price (simplified)
        winning_trades = 0
        losing_trades = 0
        total_profit = 0.0
        total_loss = 0.0
        gross_profit = 0.0
        gross_loss = 0.0
        trade_pnls: list[float] = []
        daily_pnl_map: dict[str, float] = {}

        filled_orders_result = await self._db.execute(
            select(Order).where(and_(*filters)).order_by(Order.created_at)
        )
        filled_orders = filled_orders_result.scalars().all()

        for order in filled_orders:
            qty = float(order.filled_quantity or 0)
            price = float(order.avg_fill_price or 0)
            fee = float(order.fee or 0)
            pnl = -fee  # Start with fee cost

            # For sells, calculate PnL against average entry
            if order.side == "sell" and qty > 0 and price > 0:
                # Find corresponding position entry price
                pos_result = await self._db.execute(
                    select(Position).where(
                        and_(
                            Position.account_id == order.account_id,
                            Position.symbol == order.symbol,
                        )
                    ).limit(1)
                )
                pos = pos_result.scalar_one_or_none()
                if pos and float(pos.entry_price) > 0:
                    entry = float(pos.entry_price)
                    trade_pnl = (price - entry) * qty - fee
                    pnl += trade_pnl
                    if trade_pnl > 0:
                        winning_trades += 1
                        gross_profit += trade_pnl
                    elif trade_pnl < 0:
                        losing_trades += 1
                        gross_loss += abs(trade_pnl)
                    trade_pnls.append(trade_pnl)

            # Daily PnL aggregation
            day_key = order.created_at.strftime("%Y-%m-%d") if order.created_at else "unknown"
            daily_pnl_map[day_key] = daily_pnl_map.get(day_key, 0) + pnl

        # --- Derived metrics ---
        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
        profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else float("inf") if gross_profit > 0 else 0
        avg_profit = gross_profit / winning_trades if winning_trades > 0 else 0
        avg_loss = gross_loss / losing_trades if losing_trades > 0 else 0
        pnl_ratio = (avg_profit / avg_loss) if avg_loss > 0 else float("inf") if avg_profit > 0 else 0

        # --- Drawdown calculation ---
        daily_pnls = [daily_pnl_map[k] for k in sorted(daily_pnl_map.keys())]
        equity_curve: list[float] = []
        peak = 0.0
        max_drawdown = 0.0
        max_drawdown_duration = 0
        current_equity = 0.0
        drawdown_start_idx = 0

        for pnl in daily_pnls:
            current_equity += pnl
            equity_curve.append(current_equity)
            if current_equity > peak:
                peak = current_equity
                drawdown_start_idx = len(equity_curve) - 1
            dd = (peak - current_equity) / peak * 100 if peak > 0 else 0
            if dd > max_drawdown:
                max_drawdown = dd
                max_drawdown_duration = len(equity_curve) - 1 - drawdown_start_idx

        # --- Consecutive wins/losses ---
        max_consecutive_wins = 0
        max_consecutive_losses = 0
        current_wins = 0
        current_losses = 0
        for pnl in trade_pnls:
            if pnl > 0:
                current_wins += 1
                current_losses = 0
                max_consecutive_wins = max(max_consecutive_wins, current_wins)
            elif pnl < 0:
                current_losses += 1
                current_wins = 0
                max_consecutive_losses = max(max_consecutive_losses, current_losses)
            else:
                current_wins = 0
                current_losses = 0

        # --- Volatility ---
        import statistics
        daily_returns = [pnl for pnl in daily_pnls]
        daily_volatility = statistics.stdev(daily_returns) if len(daily_returns) > 1 else 0
        annualized_volatility = daily_volatility * (365 ** 0.5)

        # --- Sharpe ratio (simplified, assuming 0 risk-free rate) ---
        avg_daily_return = statistics.mean(daily_returns) if daily_returns else 0
        sharpe_ratio = (avg_daily_return / daily_volatility * (365 ** 0.5)) if daily_volatility > 0 else 0

        # --- Sortino ratio ---
        downside_returns = [r for r in daily_returns if r < 0]
        downside_volatility = statistics.stdev(downside_returns) if len(downside_returns) > 1 else 0
        sortino_ratio = (avg_daily_return / downside_volatility * (365 ** 0.5)) if downside_volatility > 0 else 0

        # --- Calmar ratio ---
        annualized_return = avg_daily_return * 365
        calmar_ratio = (annualized_return / max_drawdown) if max_drawdown > 0 else 0

        # --- VaR (95%, simplified historical) ---
        sorted_returns = sorted(daily_returns)
        var_95 = sorted_returns[int(len(sorted_returns) * 0.05)] if len(sorted_returns) >= 20 else 0

        # --- Monthly returns ---
        monthly_returns: dict[str, float] = {}
        for day_key, pnl in daily_pnl_map.items():
            month_key = day_key[:7]  # YYYY-MM
            monthly_returns[month_key] = monthly_returns.get(month_key, 0) + pnl

        # --- By symbol statistics ---
        symbol_stats = await self._compute_symbol_stats(filled_orders)

        # --- By strategy statistics ---
        strategy_stats = await self._compute_strategy_stats(filled_orders)

        return {
            "total_trades": total_trades,
            "winning_trades": winning_trades,
            "losing_trades": losing_trades,
            "win_rate": round(win_rate, 2),
            "profit_factor": round(profit_factor, 4) if profit_factor != float("inf") else None,
            "avg_profit": round(avg_profit, 4),
            "avg_loss": round(avg_loss, 4),
            "pnl_ratio": round(pnl_ratio, 4) if pnl_ratio != float("inf") else None,
            "gross_profit": round(gross_profit, 4),
            "gross_loss": round(gross_loss, 4),
            "max_drawdown_pct": round(max_drawdown, 4),
            "max_drawdown_duration_days": max_drawdown_duration,
            "max_consecutive_wins": max_consecutive_wins,
            "max_consecutive_losses": max_consecutive_losses,
            "daily_volatility": round(daily_volatility, 6),
            "annualized_volatility": round(annualized_volatility, 6),
            "sharpe_ratio": round(sharpe_ratio, 4),
            "sortino_ratio": round(sortino_ratio, 4),
            "calmar_ratio": round(calmar_ratio, 4),
            "var_95": round(var_95, 4),
            "equity_curve": [{"date": k, "pnl": round(v, 4)} for k, v in sorted(daily_pnl_map.items())],
            "daily_pnl": [{"date": k, "pnl": round(v, 4)} for k, v in sorted(daily_pnl_map.items())],
            "monthly_returns": {k: round(v, 4) for k, v in sorted(monthly_returns.items())},
            "pnl_distribution": self._compute_pnl_distribution(trade_pnls),
            "by_symbol": symbol_stats,
            "by_strategy": strategy_stats,
        }

    # ------------------------------------------------------------------
    # Strategy Contribution
    # ------------------------------------------------------------------

    async def get_strategy_contribution(
        self,
        account_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Compute per-strategy contribution to overall performance."""
        strategies_result = await self._db.execute(
            select(Strategy).order_by(Strategy.created_at)
        )
        strategies = strategies_result.scalars().all()

        contributions = []
        for strategy in strategies:
            filters = [Order.status == "filled", Order.strategy_id == str(strategy.id)]
            if account_id:
                filters.append(Order.account_id == account_id)

            count_result = await self._db.execute(
                select(func.count()).select_from(Order).where(and_(*filters))
            )
            trade_count = count_result.scalar() or 0

            # PnL approximation from fees (simplified)
            fee_result = await self._db.execute(
                select(func.coalesce(func.sum(Order.fee), 0)).where(and_(*filters))
            )
            total_fees = float(fee_result.scalar() or 0)

            contributions.append({
                "strategy_id": str(strategy.id),
                "strategy_name": strategy.name,
                "strategy_type": strategy.type,
                "is_active": strategy.is_active,
                "status": strategy.status,
                "trade_count": trade_count,
                "total_fees": round(total_fees, 4),
                "contribution_pct": 0,  # Will be computed below
            })

        # Normalize contribution percentages
        total_trades = sum(c["trade_count"] for c in contributions)
        for c in contributions:
            c["contribution_pct"] = round(c["trade_count"] / total_trades * 100, 2) if total_trades > 0 else 0

        return sorted(contributions, key=lambda x: x["trade_count"], reverse=True)

    # ------------------------------------------------------------------
    # Fund Management
    # ------------------------------------------------------------------

    async def get_account_overview(self, account_id: str) -> dict[str, Any]:
        """Get account financial overview: total assets, PnL, etc."""
        from app.models.account import Account
        from app.models.exchange import Exchange

        account = await self._db.get(Account, account_id)
        if not account:
            return {"error": "Account not found"}

        exchange = await self._db.get(Exchange, account.exchange_id)

        # Balance from account
        balance_json = account.balance_json or {}
        total_balance = balance_json.get("total", 100000)
        available = balance_json.get("available", 100000)
        frozen = balance_json.get("frozen", 0)

        # Position market value
        pos_result = await self._db.execute(
            select(Position).where(
                and_(
                    Position.account_id == account_id,
                    Position.is_paper == False,
                )
            )
        )
        positions = pos_result.scalars().all()
        position_value = sum(float(p.quantity) * float(p.mark_price or p.entry_price) for p in positions)
        unrealized_pnl = sum(float(p.unrealized_pnl or 0) for p in positions)

        # Today's PnL
        today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        today_orders_result = await self._db.execute(
            select(func.coalesce(func.sum(Order.fee), 0)).where(
                and_(
                    Order.account_id == account_id,
                    Order.status == "filled",
                    Order.created_at >= today_start,
                )
            )
        )
        today_fees = float(today_orders_result.scalar() or 0)

        # Count positions
        open_position_count = len([p for p in positions if float(p.quantity) > 0])

        return {
            "account_id": str(account.id),
            "account_name": account.name,
            "exchange_name": exchange.name if exchange else "Unknown",
            "exchange_slug": exchange.slug if exchange else "unknown",
            "mode": account.mode,
            "is_active": account.is_active,
            "total_assets": round(total_balance, 2),
            "available_balance": round(available, 2),
            "frozen_balance": round(frozen, 2),
            "position_value": round(position_value, 2),
            "unrealized_pnl": round(unrealized_pnl, 4),
            "today_fees": round(today_fees, 4),
            "open_positions": open_position_count,
        }

    async def get_fund_flow(
        self,
        account_id: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        """Get fund flow records (orders as fund movements)."""
        filters = [Order.status == "filled"]
        if account_id:
            filters.append(Order.account_id == account_id)
        if start_date:
            filters.append(Order.created_at >= start_date)
        if end_date:
            filters.append(Order.created_at < end_date)

        offset = (page - 1) * page_size

        # Count
        count_result = await self._db.execute(
            select(func.count()).select_from(Order).where(and_(*filters))
        )
        total = count_result.scalar() or 0

        # Query
        result = await self._db.execute(
            select(Order).where(and_(*filters))
            .order_by(Order.created_at.desc())
            .offset(offset).limit(page_size)
        )
        orders = result.scalars().all()

        flow_records = []
        for order in orders:
            qty = float(order.filled_quantity or 0)
            price = float(order.avg_fill_price or 0)
            amount = qty * price
            fee = float(order.fee or 0)

            flow_type = "outflow" if order.side == "buy" else "inflow"

            flow_records.append({
                "id": str(order.id),
                "type": flow_type,
                "symbol": order.symbol,
                "side": order.side,
                "amount": round(amount, 4),
                "fee": round(fee, 4),
                "net_amount": round(amount - fee if order.side == "sell" else -(amount + fee), 4),
                "is_paper": order.is_paper,
                "created_at": order.created_at.isoformat() if order.created_at else None,
            })

        return {
            "data": flow_records,
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    async def get_position_detail(self, account_id: str) -> list[dict[str, Any]]:
        """Get detailed position information with PnL."""
        pos_result = await self._db.execute(
            select(Position).where(
                and_(
                    Position.account_id == account_id,
                )
            )
        )
        positions = pos_result.scalars().all()

        result = []
        for pos in positions:
            qty = float(pos.quantity)
            entry = float(pos.entry_price)
            mark = float(pos.mark_price or entry)
            leverage = pos.leverage
            unrealized = float(pos.unrealized_pnl or (mark - entry) * qty)

            # PnL percentage
            pnl_pct = ((mark - entry) / entry * 100) if entry > 0 else 0
            if leverage > 1:
                pnl_pct *= leverage

            result.append({
                "id": str(pos.id),
                "symbol": pos.symbol,
                "side": pos.side,
                "quantity": qty,
                "entry_price": entry,
                "mark_price": mark,
                "unrealized_pnl": round(unrealized, 4),
                "pnl_pct": round(pnl_pct, 2),
                "leverage": leverage,
                "position_value": round(qty * mark, 2),
                "is_paper": pos.is_paper,
                "opened_at": pos.opened_at.isoformat() if pos.opened_at else None,
                "updated_at": pos.updated_at.isoformat() if pos.updated_at else None,
            })

        return result

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _compute_symbol_stats(
        self, orders: list[Order]
    ) -> list[dict[str, Any]]:
        """Compute per-symbol trade statistics."""
        symbol_map: dict[str, dict[str, Any]] = {}

        for order in orders:
            sym = order.symbol
            if sym not in symbol_map:
                symbol_map[sym] = {
                    "symbol": sym, "trades": 0,
                    "buy_count": 0, "sell_count": 0,
                    "total_volume": 0.0, "total_fees": 0.0,
                }
            s = symbol_map[sym]
            s["trades"] += 1
            if order.side == "buy":
                s["buy_count"] += 1
            else:
                s["sell_count"] += 1
            qty = float(order.filled_quantity or 0)
            price = float(order.avg_fill_price or 0)
            s["total_volume"] += qty * price
            s["total_fees"] += float(order.fee or 0)

        return sorted(symbol_map.values(), key=lambda x: x["trades"], reverse=True)

    async def _compute_strategy_stats(
        self, orders: list[Order]
    ) -> list[dict[str, Any]]:
        """Compute per-strategy trade statistics."""
        strategy_map: dict[str, dict[str, Any]] = {}

        for order in orders:
            sid = str(order.strategy_id or "manual")
            if sid not in strategy_map:
                strategy_map[sid] = {
                    "strategy_id": sid, "trades": 0,
                    "total_volume": 0.0, "total_fees": 0.0,
                }
            s = strategy_map[sid]
            s["trades"] += 1
            qty = float(order.filled_quantity or 0)
            price = float(order.avg_fill_price or 0)
            s["total_volume"] += qty * price
            s["total_fees"] += float(order.fee or 0)

        # Enrich with strategy name
        for sid, stats in strategy_map.items():
            if sid != "manual":
                strategy = await self._db.get(Strategy, sid)
                stats["strategy_name"] = strategy.name if strategy else "Unknown"
            else:
                stats["strategy_name"] = "手动交易"

        return sorted(strategy_map.values(), key=lambda x: x["trades"], reverse=True)

    def _compute_pnl_distribution(self, trade_pnls: list[float]) -> list[dict[str, Any]]:
        """Compute PnL distribution histogram bins."""
        if not trade_pnls:
            return []

        min_pnl = min(trade_pnls)
        max_pnl = max(trade_pnls)
        bin_count = 10
        bin_width = (max_pnl - min_pnl) / bin_count if max_pnl != min_pnl else 1

        bins = []
        for i in range(bin_count):
            low = min_pnl + i * bin_width
            high = low + bin_width
            count = sum(1 for p in trade_pnls if low <= p < high)
            bins.append({
                "range": f"{round(low, 2)}~{round(high, 2)}",
                "low": round(low, 4),
                "high": round(high, 4),
                "count": count,
            })

        # Include the last edge
        if bins:
            bins[-1]["count"] += sum(1 for p in trade_pnls if p == max_pnl)

        return bins
