"""Create new tables for Phase 11"""
import asyncio
from app.db import async_engine
from sqlalchemy import text

async def create_tables():
    async with async_engine.begin() as conn:
        # Signal sources
        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS signal_sources (
                id VARCHAR PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                description TEXT,
                is_public BOOLEAN DEFAULT true,
                account_id VARCHAR REFERENCES accounts(id),
                strategy_id VARCHAR REFERENCES strategies(id),
                symbols JSONB DEFAULT '[]',
                direction VARCHAR(10) DEFAULT 'both',
                stop_loss_pct FLOAT,
                take_profit_pct FLOAT,
                subscriber_count INTEGER DEFAULT 0,
                total_signals INTEGER DEFAULT 0,
                win_rate FLOAT DEFAULT 0,
                total_return FLOAT DEFAULT 0,
                is_active BOOLEAN DEFAULT true,
                created_at TIMESTAMPTZ DEFAULT NOW(),
                updated_at TIMESTAMPTZ
            )
        """))
        print("signal_sources created")

        # Signal follows
        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS signal_follows (
                id VARCHAR PRIMARY KEY,
                source_id VARCHAR REFERENCES signal_sources(id) NOT NULL,
                follower_account_id VARCHAR REFERENCES accounts(id) NOT NULL,
                follow_mode VARCHAR(20) DEFAULT 'fixed',
                follow_value FLOAT DEFAULT 1,
                max_amount FLOAT DEFAULT 1000,
                max_daily_trades INTEGER DEFAULT 20,
                slippage_protection FLOAT DEFAULT 0.005,
                sync_sl_tp BOOLEAN DEFAULT true,
                is_active BOOLEAN DEFAULT true,
                created_at TIMESTAMPTZ DEFAULT NOW(),
                updated_at TIMESTAMPTZ
            )
        """))
        print("signal_follows created")

        # Open API keys
        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS open_api_keys (
                id VARCHAR PRIMARY KEY,
                key_name VARCHAR(100) NOT NULL,
                api_key VARCHAR(64) NOT NULL UNIQUE,
                api_secret_hash VARCHAR(128) NOT NULL,
                permissions JSONB DEFAULT '["read"]',
                ip_whitelist JSONB DEFAULT '[]',
                rate_limit INTEGER DEFAULT 60,
                is_active BOOLEAN DEFAULT true,
                last_used_at TIMESTAMPTZ,
                created_at TIMESTAMPTZ DEFAULT NOW()
            )
        """))
        print("open_api_keys created")
        print("All tables created successfully!")

if __name__ == "__main__":
    asyncio.run(create_tables())
