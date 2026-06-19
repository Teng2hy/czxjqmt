#!/usr/bin/env python3
"""Initialize database: create tables and seed default data."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

# Ensure backend is on path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.core.config import get_settings
from app.db.session import Base, async_engine
from app.models import *  # noqa: F401,F403


async def init_db() -> None:
    """Create all tables if they don't exist."""
    settings = get_settings()
    print(f"Connecting to: {settings.database_url_sync[:50]}...")

    async with async_engine.begin() as conn:
        # Import all models to register them
        from app.models.base import Base
        from app.models.exchange import Exchange
        from app.models.account import Account, ApiKey
        from app.models.kline import Kline
        from app.models.strategy import Strategy, StrategyVersion
        from app.models.order import OrderIntent, Order
        from app.models.position import Position
        from app.models.risk import RiskRule, RiskEvent
        from app.models.backtest import BacktestResult
        from app.models.audit import AuditLog
        from app.models.instrument import InstrumentRule

        await conn.run_sync(Base.metadata.create_all)
        print("Tables created successfully.")

    # Seed default data
    from app.db.session import get_db_context
    from app.risk import ensure_default_rules
    from app.models.exchange import Exchange
    from sqlalchemy import select

    async with get_db_context() as db:
        # Ensure default exchange
        result = await db.execute(select(Exchange).where(Exchange.slug == "gate"))
        gate = result.scalar_one_or_none()
        if not gate:
            gate = Exchange(name="Gate.io", slug="gate", is_active=True, config={})
            db.add(gate)
            await db.flush()
            print("Created default exchange: Gate.io")
        else:
            print("Default exchange already exists.")

        # Ensure default risk rules
        await ensure_default_rules(db)
        await db.commit()
        print("Default risk rules ensured.")

    await async_engine.dispose()
    print("Database initialization complete.")


if __name__ == "__main__":
    asyncio.run(init_db())
