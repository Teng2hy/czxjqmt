"""API routes for health check, monitoring, circuit breaker, and system status."""
from __future__ import annotations

import platform
import sys
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Query, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db, async_engine
from app.services.monitoring import (
    full_health_check,
    check_database,
    check_circuits,
    CircuitBreaker,
    api_circuit,
    order_circuit,
    ws_circuit,
    record_risk_alert,
    HealthStatus,
)
from app.services.alerting import alerting_service
from app.models.risk import RiskEvent
from app.schemas.common import ApiResponse

router = APIRouter(prefix="/monitoring", tags=["monitoring"])


@router.get("/health")
async def health_check_endpoint(db: AsyncSession = Depends(get_db)):
    """Full system health check."""
    result = await full_health_check(db)
    return ApiResponse(data=result)


@router.get("/health/db")
async def db_health_check():
    """Database connectivity check only."""
    result = await check_database()
    return ApiResponse(data=result)


@router.get("/circuit-breakers")
async def list_circuit_breakers():
    """List all circuit breaker states."""
    result = await check_circuits()
    return ApiResponse(data=result)


@router.post("/circuit-breakers/{name}/reset")
async def reset_circuit_breaker(name: str):
    """Reset a circuit breaker to closed state."""
    circuits = {"api": api_circuit, "order_submission": order_circuit, "websocket": ws_circuit}
    breaker = circuits.get(name)
    if breaker is None:
        return ApiResponse(success=False, error=f"Circuit breaker not found: {name}")
    breaker._state["state"] = "closed"
    breaker._state["failure_count"] = 0
    return ApiResponse(data={"name": name, "state": "closed", "message": "Circuit breaker reset"})


@router.get("/alerts")
async def list_alerts(
    db: AsyncSession = Depends(get_db),
    level: str | None = Query(None),
    limit: int = Query(50, le=100),
    page: int = Query(1, ge=1),
):
    """List risk alert events from database."""
    from sqlalchemy import select, func
    from app.models.risk import RiskEvent as RiskEventModel

    query = select(RiskEventModel).order_by(RiskEventModel.created_at.desc())
    count_query = select(func.count()).select_from(RiskEventModel)

    if level:
        query = query.where(RiskEventModel.level == level)
        count_query = count_query.where(RiskEventModel.level == level)

    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    result = await db.execute(
        query.offset((page - 1) * limit).limit(limit)
    )
    events = result.scalars().all()

    return ApiResponse(data={
        "data": [
            {
                "id": str(e.id),
                "level": e.level,
                "severity": e.severity,
                "account_id": str(e.account_id) if e.account_id else None,
                "intent_id": str(e.intent_id) if e.intent_id else None,
                "rule_type": e.rule_type,
                "detail_json": e.detail_json,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in events
        ],
        "total": total,
        "page": page,
        "page_size": limit,
    })


@router.get("/system")
async def system_status(db: AsyncSession = Depends(get_db)):
    """Comprehensive system status including all components."""
    # Health checks
    health = await full_health_check(db)
    circuits = await check_circuits()
    alert_stats = alerting_service.get_stats()

    # System info
    system_info = {
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "cpu_count": __import__("os").cpu_count(),
        "uptime_seconds": round(time.time() - _START_TIME, 1),
    }

    # Database pool info
    pool_info = {}
    try:
        pool = async_engine.pool
        pool_info = {
            "size": pool.size(),
            "checked_in": pool.checkedin(),
            "checked_out": pool.checkedout(),
            "overflow": pool.overflow(),
        }
    except Exception:
        pool_info = {"error": "Unable to get pool info"}

    # Component statuses
    components = {
        "database": health.get("checks", {}).get("database", {}),
        "circuit_breakers": circuits,
        "alert_stats": alert_stats,
        "connection_pool": pool_info,
    }

    # Exchange statuses
    for key, val in health.get("checks", {}).items():
        if key.startswith("exchange_"):
            components[key] = val

    return ApiResponse(data={
        "overall_status": health.get("status", "unknown"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "system": system_info,
        "components": components,
        "alert_stats": alert_stats,
    })


# Track server start time
_START_TIME = time.time()
