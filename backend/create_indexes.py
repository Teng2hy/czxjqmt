"""
数据库索引优化脚本

为高频查询字段添加索引，提升查询性能
"""
import asyncio
import sys
from pathlib import Path

# 确保项目根目录在 path 中
sys.path.insert(0, str(Path(__file__).parent))

from app.db.session import async_engine
from sqlalchemy import text


INDEXES = [
    # --- orders 表（最高频查询） ---
    "CREATE INDEX IF NOT EXISTS idx_orders_account_id ON orders(account_id)",
    "CREATE INDEX IF NOT EXISTS idx_orders_strategy_id ON orders(strategy_id)",
    "CREATE INDEX IF NOT EXISTS idx_orders_symbol ON orders(symbol)",
    "CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status)",
    "CREATE INDEX IF NOT EXISTS idx_orders_created_at ON orders(created_at)",
    "CREATE INDEX IF NOT EXISTS idx_orders_is_paper ON orders(is_paper)",
    "CREATE INDEX IF NOT EXISTS idx_orders_account_status ON orders(account_id, status)",
    "CREATE INDEX IF NOT EXISTS idx_orders_account_created ON orders(account_id, created_at DESC)",

    # --- order_intents 表 ---
    "CREATE INDEX IF NOT EXISTS idx_order_intents_account_id ON order_intents(account_id)",
    "CREATE INDEX IF NOT EXISTS idx_order_intents_strategy_id ON order_intents(strategy_id)",
    "CREATE INDEX IF NOT EXISTS idx_order_intents_risk_status ON order_intents(risk_status)",

    # --- positions 表 ---
    "CREATE INDEX IF NOT EXISTS idx_positions_account_id ON positions(account_id)",
    "CREATE INDEX IF NOT EXISTS idx_positions_strategy_id ON positions(strategy_id)",
    "CREATE INDEX IF NOT EXISTS idx_positions_symbol ON positions(symbol)",
    "CREATE INDEX IF NOT EXISTS idx_positions_is_paper ON positions(is_paper)",

    # --- klines 表（大数据量） ---
    "CREATE INDEX IF NOT EXISTS idx_klines_exchange_symbol_tf ON klines(exchange_slug, symbol, timeframe)",
    "CREATE INDEX IF NOT EXISTS idx_klines_open_time ON klines(open_time)",
    "CREATE INDEX IF NOT EXISTS idx_klines_exchange_symbol_tf_time ON klines(exchange_slug, symbol, timeframe, open_time)",

    # --- strategies 表 ---
    "CREATE INDEX IF NOT EXISTS idx_strategies_type ON strategies(type)",
    "CREATE INDEX IF NOT EXISTS idx_strategies_status ON strategies(status)",
    "CREATE INDEX IF NOT EXISTS idx_strategies_is_active ON strategies(is_active)",
    "CREATE INDEX IF NOT EXISTS idx_strategies_account_id ON strategies(account_id)",

    # --- strategy_versions 表 ---
    "CREATE INDEX IF NOT EXISTS idx_strategy_versions_strategy_id ON strategy_versions(strategy_id)",
    "CREATE INDEX IF NOT EXISTS idx_strategy_versions_status ON strategy_versions(status)",

    # --- risk_events 表 ---
    "CREATE INDEX IF NOT EXISTS idx_risk_events_level ON risk_events(level)",
    "CREATE INDEX IF NOT EXISTS idx_risk_events_severity ON risk_events(severity)",
    "CREATE INDEX IF NOT EXISTS idx_risk_events_created_at ON risk_events(created_at)",

    # --- risk_rules 表 ---
    "CREATE INDEX IF NOT EXISTS idx_risk_rules_level ON risk_rules(level)",
    "CREATE INDEX IF NOT EXISTS idx_risk_rules_is_active ON risk_rules(is_active)",
    "CREATE INDEX IF NOT EXISTS idx_risk_rules_level_active ON risk_rules(level, is_active)",

    # --- audit_logs 表 ---
    "CREATE INDEX IF NOT EXISTS idx_audit_logs_action ON audit_logs(action)",
    "CREATE INDEX IF NOT EXISTS idx_audit_logs_resource_type ON audit_logs(resource_type)",
    "CREATE INDEX IF NOT EXISTS idx_audit_logs_created_at ON audit_logs(created_at)",
    "CREATE INDEX IF NOT EXISTS idx_audit_logs_resource ON audit_logs(resource_type, resource_id)",

    # --- accounts 表 ---
    "CREATE INDEX IF NOT EXISTS idx_accounts_exchange_id ON accounts(exchange_id)",
    "CREATE INDEX IF NOT EXISTS idx_accounts_is_active ON accounts(is_active)",
    "CREATE INDEX IF NOT EXISTS idx_accounts_mode ON accounts(mode)",

    # --- instrument_rules 表 ---
    "CREATE INDEX IF NOT EXISTS idx_instrument_rules_exchange ON instrument_rules(exchange_slug)",
    "CREATE INDEX IF NOT EXISTS idx_instrument_rules_symbol ON instrument_rules(symbol)",
    "CREATE INDEX IF NOT EXISTS idx_instrument_rules_exchange_symbol ON instrument_rules(exchange_slug, symbol, market_type)",

    # --- backtest_results 表 ---
    "CREATE INDEX IF NOT EXISTS idx_backtest_strategy_id ON backtest_results(strategy_id)",
    "CREATE INDEX IF NOT EXISTS idx_backtest_status ON backtest_results(status)",
    "CREATE INDEX IF NOT EXISTS idx_backtest_created_at ON backtest_results(created_at)",
]


async def create_indexes():
    """创建所有优化索引"""
    async with async_engine.begin() as conn:
        print(f"Creating {len(INDEXES)} indexes...")
        for i, idx_sql in enumerate(INDEXES, 1):
            try:
                await conn.execute(text(idx_sql))
                # Extract index name for logging
                name = idx_sql.split("idx_")[1].split(" ON ")[0] if "idx_" in idx_sql else f"index_{i}"
                print(f"  [{i}/{len(INDEXES)}] ✓ idx_{name}")
            except Exception as e:
                print(f"  [{i}/{len(INDEXES)}] ✗ {idx_sql[:80]}... → {e}")
        print("Index creation complete.")


if __name__ == "__main__":
    asyncio.run(create_indexes())
