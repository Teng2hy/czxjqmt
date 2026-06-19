"""Async database session management."""
from __future__ import annotations

from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings

settings = get_settings()


def _build_engine_kwargs(url: str) -> dict:
    """Build engine kwargs, extracting ssl param from URL for asyncpg compat."""
    kwargs: dict = {
        "echo": settings.debug,
        "pool_size": 5,
        "max_overflow": 10,
        "pool_pre_ping": True,
    }
    # asyncpg needs ssl as connect_args, not as query param
    if "ssl=require" in url:
        url = url.replace("ssl=require", "")
        # Clean up trailing ? or & in URL
        url = url.rstrip("?&")
        url = url.replace("?&", "?")
        if url.endswith("?"):
            url = url[:-1]
        kwargs["connect_args"] = {"ssl": True}
    return url, kwargs


_db_url, _engine_kwargs = _build_engine_kwargs(settings.database_url)

async_engine = create_async_engine(_db_url, **_engine_kwargs)

AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that yields an async DB session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


from contextlib import asynccontextmanager as _acm


@_acm
async def get_db_context() -> AsyncGenerator[AsyncSession, None]:
    """Context manager for getting a DB session outside of FastAPI deps."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
