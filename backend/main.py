"""XuanJing Quantitative Trading System — FastAPI backend entrypoint."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.api import api_router
from app.core.config import get_settings
from app.core.middleware import (
    CacheControlMiddleware,
    ErrorHandlerMiddleware,
    RequestLoggingMiddleware,
    SlowRequestMiddleware,
)
from app.core.security_middleware import (
    SecurityHeadersMiddleware,
    RequestSizeLimitMiddleware,
    SensitiveDataMiddleware,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("XuanJing Quant API starting...")
    # Initialize default risk rules on startup
    try:
        from app.db.session import get_db_context
        from app.risk import ensure_default_rules
        async with get_db_context() as db:
            await ensure_default_rules(db)
            await db.commit()
        logger.info("Default risk rules initialized")
    except Exception as e:
        logger.warning("Failed to initialize default risk rules: %s", e)
    yield
    logger.info("XuanJing Quant API shutting down...")


app = FastAPI(
    title="玄鲸量化交易系统 API",
    description="专业级多交易所加密货币自动量化交易平台",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — allow frontend access (restrict origins in production)
_allowed_origins = ["*"] if settings.debug else [
    "http://localhost:5000",
    "http://localhost:3000",
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Gzip compression for responses > 1KB
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Request logging and error handling
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestSizeLimitMiddleware)
app.add_middleware(SensitiveDataMiddleware)
app.add_middleware(SlowRequestMiddleware)
app.add_middleware(CacheControlMiddleware)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(ErrorHandlerMiddleware)

app.include_router(api_router)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "xuanjing-quant-api"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=settings.api_port,
        reload=settings.debug,
    )
