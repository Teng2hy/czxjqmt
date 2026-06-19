"""跨交易所套利基础服务"""
from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from app.exchanges import get_adapter

logger = logging.getLogger(__name__)

# 内存缓存 — 价差历史
_spread_history: list[dict] = []
_arbitrage_opportunities: list[dict] = []
_last_check: float = 0


async def compare_tickers(symbols: list[str], exchanges: list[str]) -> dict[str, list[dict]]:
    """多交易所行情对比"""
    results: dict[str, list[dict]] = {}
    for symbol in symbols:
        results[symbol] = []
        for ex_slug in exchanges:
            try:
                adapter = get_adapter(ex_slug)
                ticker = await adapter.fetch_ticker(symbol)
                results[symbol].append({
                    "exchange": ex_slug,
                    "last": ticker.get("last"),
                    "bid": ticker.get("bid"),
                    "ask": ticker.get("ask"),
                    "volume": ticker.get("volume"),
                    "timestamp": ticker.get("timestamp"),
                })
            except Exception as e:
                logger.warning(f"获取 {ex_slug} {symbol} 行情失败: {e}")
                results[symbol].append({"exchange": ex_slug, "error": str(e)})
    return results


def compute_spreads(comparison: dict[str, list[dict]]) -> list[dict]:
    """计算价差"""
    spreads = []
    for symbol, tickers in comparison.items():
        valid = [t for t in tickers if "last" in t and t.get("last")]
        if len(valid) < 2:
            continue
        # Sort by last price
        valid.sort(key=lambda t: t["last"])
        cheapest = valid[0]
        most_expensive = valid[-1]
        spread_pct = (most_expensive["last"] - cheapest["last"]) / cheapest["last"] * 100 if cheapest["last"] else 0
        spread_info = {
            "symbol": symbol,
            "buy_exchange": cheapest["exchange"],
            "buy_price": cheapest["last"],
            "sell_exchange": most_expensive["exchange"],
            "sell_price": most_expensive["last"],
            "spread_pct": round(spread_pct, 4),
            "timestamp": int(time.time() * 1000),
        }
        spreads.append(spread_info)

        # 记录到历史
        _spread_history.append(spread_info)
        # 只保留最近1000条
        if len(_spread_history) > 1000:
            _spread_history.pop(0)

    # 按价差降序
    spreads.sort(key=lambda x: x["spread_pct"], reverse=True)
    return spreads


def find_arbitrage_opportunities(spreads: list[dict], min_spread_pct: float = 0.1) -> list[dict]:
    """发现套利机会（价差 > 阈值）"""
    global _arbitrage_opportunities
    opportunities = [s for s in spreads if s["spread_pct"] >= min_spread_pct]
    _arbitrage_opportunities = opportunities[-100:]  # 保留最近100条
    return opportunities


def get_spread_history(symbol: str | None = None, limit: int = 100) -> list[dict]:
    """获取价差历史"""
    data = _spread_history
    if symbol:
        data = [d for d in data if d["symbol"] == symbol]
    return data[-limit:]


def get_arbitrage_stats() -> dict:
    """套利统计"""
    if not _spread_history:
        return {"total_checks": 0, "opportunities_found": 0}
    spreads = [d["spread_pct"] for d in _spread_history]
    return {
        "total_checks": len(_spread_history),
        "opportunities_found": len(_arbitrage_opportunities),
        "avg_spread_pct": round(sum(spreads) / len(spreads), 4) if spreads else 0,
        "max_spread_pct": round(max(spreads), 4) if spreads else 0,
        "min_spread_pct": round(min(spreads), 4) if spreads else 0,
    }


arbitrage_service = type("ArbitrageService", (), {
    "compare_tickers": staticmethod(lambda *a, **kw: compare_tickers(*a, **kw)),
    "compute_spreads": staticmethod(lambda *a, **kw: compute_spreads(*a, **kw)),
    "find_opportunities": staticmethod(lambda *a, **kw: find_arbitrage_opportunities(*a, **kw)),
    "get_spread_history": staticmethod(lambda *a, **kw: get_spread_history(*a, **kw)),
    "get_stats": staticmethod(lambda: get_arbitrage_stats()),
})()
