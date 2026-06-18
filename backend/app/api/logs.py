"""Audit logs API."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import AuditLog
from app.schemas import ApiResponse, PaginatedResponse
from pydantic import BaseModel

router = APIRouter()


class AuditLogOut(BaseModel):
    id: str
    action: str
    entity_type: str
    entity_id: str | None = None
    details: dict | None = None
    severity: str
    user_id: str | None = None
    ip_address: str | None = None
    created_at: str

    model_config = {"from_attributes": True}


@router.get("/logs", response_model=ApiResponse[PaginatedResponse])
async def list_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    action: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    offset = (page - 1) * page_size
    q = select(AuditLog)
    count_q = select(func.count()).select_from(AuditLog)

    if action:
        q = q.where(AuditLog.action == action)
        count_q = count_q.where(AuditLog.action == action)

    total_q = await db.execute(count_q)
    total = total_q.scalar() or 0

    result = await db.execute(q.order_by(AuditLog.created_at.desc()).offset(offset).limit(page_size))
    logs = result.scalars().all()

    # Convert to dict manually since AuditLogOut needs custom handling
    data = []
    for log in logs:
        data.append({
            "id": log.id,
            "action": log.action,
            "entity_type": log.entity_type,
            "entity_id": log.entity_id,
            "details": log.details,
            "severity": log.severity,
            "user_id": log.user_id,
            "ip_address": log.ip_address,
            "created_at": str(log.created_at),
        })

    return ApiResponse(data=PaginatedResponse(
        data=data, total=total, page=page, page_size=page_size,
    ))
