"""Alerting API routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.schemas import ApiResponse
from app.services.alerting import alerting_service, AlertLevel, AlertType

router = APIRouter(prefix="/alerting", tags=["alerting"])


@router.get("/alerts")
async def list_alerts(
    limit: int = Query(20, le=100),
    level: str | None = Query(None),
):
    """List recent in-memory alerts (fast, for real-time dashboard)."""
    alerts = alerting_service.get_recent_alerts(limit=limit, level=level)
    return ApiResponse(data=alerts)


@router.get("/stats")
async def alert_stats():
    """Get alert statistics."""
    return ApiResponse(data=alerting_service.get_stats())


@router.post("/test")
async def test_alert(
    alert_type: str = Query("system_error"),
    message: str = Query("Test alert"),
    db: AsyncSession = Depends(get_db),
):
    """Fire a test alert (for verification)."""
    try:
        at = AlertType(alert_type)
    except ValueError:
        at = AlertType.SYSTEM_ERROR
    alert = await alerting_service.fire(db, at, detail={"test": message})
    if alert:
        await db.commit()
        return ApiResponse(data={"id": alert.id, "message": alert.message})
    return ApiResponse(success=False, error="Alert cooldown active")


@router.delete("/clear")
async def clear_alerts():
    """Clear all in-memory alerts."""
    alerting_service.clear_alerts()
    return ApiResponse(data={"cleared": True})
