"""Notification API — multi-channel notifications management"""
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.services.notifications import get_notification_service, NotificationService
from app.schemas import ApiResponse

router = APIRouter(prefix="/notifications", tags=["notifications"])


class MarkReadRequest(BaseModel):
    notification_id: str | None = None


class UpdateRuleRequest(BaseModel):
    channels: list[str] | None = None
    level: str | None = None
    enabled: bool | None = None
    cooldown_seconds: int | None = None


@router.get("")
async def list_notifications(
    unread_only: bool = False,
    level: str | None = None,
    event_type: str | None = None,
    limit: int = 50,
    offset: int = 0,
    svc: NotificationService = Depends(get_notification_service),
):
    """Get in-app notifications."""
    result = svc.get_notifications(
        unread_only=unread_only,
        level=level,
        event_type=event_type,
        limit=limit,
        offset=offset,
    )
    return ApiResponse(data=result)


@router.post("/mark-read")
async def mark_read(
    body: MarkReadRequest | None = None,
    svc: NotificationService = Depends(get_notification_service),
):
    """Mark notifications as read."""
    notif_id = body.notification_id if body else None
    count = svc.mark_read(notif_id)
    return ApiResponse(data={"marked_count": count})


@router.post("/clear")
async def clear_all(
    svc: NotificationService = Depends(get_notification_service),
):
    """Clear all notifications."""
    count = svc.clear_all()
    return ApiResponse(data={"cleared_count": count})


@router.get("/rules")
async def get_rules(
    svc: NotificationService = Depends(get_notification_service),
):
    """Get notification rules."""
    return ApiResponse(data=svc.get_rules())


@router.patch("/rules/{event_type}")
async def update_rule(
    event_type: str,
    body: UpdateRuleRequest,
    svc: NotificationService = Depends(get_notification_service),
):
    """Update a notification rule."""
    updates = body.model_dump(exclude_none=True)
    ok = svc.update_rule(event_type, updates)
    if ok:
        return ApiResponse(data={"updated": True})
    return ApiResponse(error="Rule not found")


@router.get("/stats")
async def get_stats(
    svc: NotificationService = Depends(get_notification_service),
):
    """Get notification statistics."""
    return ApiResponse(data=svc.get_stats())


@router.post("/test")
async def send_test_notification(
    svc: NotificationService = Depends(get_notification_service),
):
    """Send a test notification."""
    notifs = svc.notify(
        event_type="system.error",
        title="测试通知",
        message="这是一条测试通知，验证通知通道是否正常工作。",
    )
    return ApiResponse(data={"sent": len(notifs)})
