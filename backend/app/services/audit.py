"""Audit log service for order lifecycle events and system actions."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.audit import AuditLog

logger = logging.getLogger(__name__)


class AuditService:
    """Service for recording and querying audit logs."""

    @staticmethod
    async def log(
        db: AsyncSession,
        *,
        action: str,
        actor: str | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        detail: dict[str, Any] | None = None,
        ip_address: str | None = None,
    ) -> AuditLog:
        """Record an audit log entry.

        Args:
            action: Action name (e.g., 'order.submitted', 'order.cancelled')
            actor: Who performed the action (e.g., 'system', 'strategy:grid_1')
            resource_type: Type of resource (e.g., 'order', 'position')
            resource_id: ID of the affected resource
            detail: Additional details as dict
            ip_address: Request IP if applicable
        """
        entry = AuditLog(
            action=action,
            actor=actor,
            resource_type=resource_type,
            resource_id=resource_id,
            detail_json=detail,
            ip_address=ip_address,
        )
        db.add(entry)
        # Don't commit - let the caller control transaction
        await db.flush()
        logger.info(
            "Audit: action=%s actor=%s resource=%s/%s",
            action, actor, resource_type, resource_id,
        )
        return entry

    @staticmethod
    async def log_order_event(
        db: AsyncSession,
        *,
        order_id: str,
        event: str,
        from_state: str | None = None,
        to_state: str | None = None,
        detail: dict[str, Any] | None = None,
        actor: str | None = None,
    ) -> AuditLog:
        """Convenience method for order lifecycle events.

        Events: order.intent, order.risk_checked, order.precision_adjusted,
                order.submitted, order.partial, order.filled,
                order.cancelled, order.rejected, order.synced
        """
        detail_payload = {
            **(detail or {}),
            "from_state": from_state,
            "to_state": to_state,
        }
        return await AuditService.log(
            db,
            action=f"order.{event}",
            actor=actor or "system",
            resource_type="order",
            resource_id=order_id,
            detail=detail_payload,
        )

    @staticmethod
    async def query(
        db: AsyncSession,
        *,
        resource_type: str | None = None,
        resource_id: str | None = None,
        action_prefix: str | None = None,
        actor: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[AuditLog], int]:
        """Query audit logs with filters.

        Returns:
            Tuple of (results, total_count)
        """
        base_query = select(AuditLog)
        count_query = select(func.count()).select_from(AuditLog)

        conditions = []
        if resource_type:
            conditions.append(AuditLog.resource_type == resource_type)
        if resource_id:
            conditions.append(AuditLog.resource_id == resource_id)
        if action_prefix:
            conditions.append(AuditLog.action.startswith(action_prefix))
        if actor:
            conditions.append(AuditLog.actor == actor)

        for cond in conditions:
            base_query = base_query.where(cond)
            count_query = count_query.where(cond)

        total_result = await db.execute(count_query)
        total = total_result.scalar() or 0

        result = await db.execute(
            base_query.order_by(desc(AuditLog.created_at))
            .limit(limit).offset(offset)
        )
        rows = result.scalars().all()

        return list(rows), total

    @staticmethod
    def to_dict(entry: AuditLog) -> dict[str, Any]:
        """Convert audit log entry to dict for API response."""
        return {
            "id": entry.id,
            "action": entry.action,
            "actor": entry.actor,
            "resource_type": entry.resource_type,
            "resource_id": entry.resource_id,
            "detail": entry.detail_json,
            "ip_address": entry.ip_address,
            "created_at": entry.created_at.isoformat() if entry.created_at else None,
        }
