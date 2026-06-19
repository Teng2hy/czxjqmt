"""Audit logs API."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.services.audit import AuditService
from app.schemas import ApiResponse, PaginatedResponse

router = APIRouter()


@router.get("/logs", response_model=ApiResponse[PaginatedResponse])
async def list_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    action: str | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    actor: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    offset = (page - 1) * page_size

    # Use action as action_prefix for prefix matching
    action_prefix = action if action else None

    rows, total = await AuditService.query(
        db,
        resource_type=resource_type,
        resource_id=resource_id,
        action_prefix=action_prefix,
        actor=actor,
        limit=page_size,
        offset=offset,
    )

    data = [AuditService.to_dict(row) for row in rows]

    return ApiResponse(data=PaginatedResponse(
        data=data, total=total, page=page, page_size=page_size,
    ))


@router.get("/logs/order/{order_id}", response_model=ApiResponse[list])
async def get_order_audit_trail(
    order_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get the complete audit trail for a specific order."""
    rows, _ = await AuditService.query(
        db,
        resource_type="order",
        resource_id=order_id,
        limit=100,
    )
    data = [AuditService.to_dict(row) for row in rows]
    return ApiResponse(data=data)
