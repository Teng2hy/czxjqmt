"""Alerting service — rule engine, alert management, and notification dispatch.

Supports multiple alert types and severity levels.
Alerts are stored in risk_events table with appropriate metadata.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.risk import RiskEvent

logger = logging.getLogger(__name__)


class AlertLevel(str, Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class AlertType(str, Enum):
    STRATEGY_ERROR = "strategy_error"
    RISK_TRIGGERED = "risk_triggered"
    SYSTEM_ERROR = "system_error"
    EQUITY_ANOMALY = "equity_anomaly"
    API_FAILURE = "api_failure"
    WS_DISCONNECT = "ws_disconnect"
    ORDER_ANOMALY = "order_anomaly"
    CIRCUIT_BREAKER = "circuit_breaker"
    EXCHANGE_UNAVAILABLE = "exchange_unavailable"
    DB_ERROR = "db_error"


@dataclass
class AlertRule:
    """An alert rule definition."""
    alert_type: AlertType
    level: AlertLevel
    message_template: str
    cooldown_seconds: int = 300  # 5 min default cooldown for same alert
    enabled: bool = True


@dataclass
class Alert:
    """An alert instance."""
    id: str = ""
    alert_type: AlertType = AlertType.SYSTEM_ERROR
    level: AlertLevel = AlertLevel.INFO
    message: str = ""
    detail: dict[str, Any] = field(default_factory=dict)
    created_at: float = 0


# --- Alert Rules Registry ---
DEFAULT_ALERT_RULES: dict[AlertType, AlertRule] = {
    AlertType.STRATEGY_ERROR: AlertRule(
        alert_type=AlertType.STRATEGY_ERROR,
        level=AlertLevel.WARNING,
        message_template="策略 {strategy_name} 发生错误: {error}",
        cooldown_seconds=300,
    ),
    AlertType.RISK_TRIGGERED: AlertRule(
        alert_type=AlertType.RISK_TRIGGERED,
        level=AlertLevel.WARNING,
        message_template="风控规则触发: {rule_type} - {detail}",
        cooldown_seconds=60,
    ),
    AlertType.SYSTEM_ERROR: AlertRule(
        alert_type=AlertType.SYSTEM_ERROR,
        level=AlertLevel.ERROR,
        message_template="系统错误: {error}",
        cooldown_seconds=300,
    ),
    AlertType.EQUITY_ANOMALY: AlertRule(
        alert_type=AlertType.EQUITY_ANOMALY,
        level=AlertLevel.CRITICAL,
        message_template="权益异常波动: 变动 {change_pct}%",
        cooldown_seconds=600,
    ),
    AlertType.API_FAILURE: AlertRule(
        alert_type=AlertType.API_FAILURE,
        level=AlertLevel.ERROR,
        message_template="交易所API调用失败: {exchange} - {error}",
        cooldown_seconds=120,
    ),
    AlertType.WS_DISCONNECT: AlertRule(
        alert_type=AlertType.WS_DISCONNECT,
        level=AlertLevel.WARNING,
        message_template="WebSocket连接断开: {exchange}",
        cooldown_seconds=60,
    ),
    AlertType.ORDER_ANOMALY: AlertRule(
        alert_type=AlertType.ORDER_ANOMALY,
        level=AlertLevel.ERROR,
        message_template="订单异常: {order_id} - {anomaly}",
        cooldown_seconds=120,
    ),
    AlertType.CIRCUIT_BREAKER: AlertRule(
        alert_type=AlertType.CIRCUIT_BREAKER,
        level=AlertLevel.CRITICAL,
        message_template="熔断器触发: {level} - {reason}",
        cooldown_seconds=300,
    ),
    AlertType.EXCHANGE_UNAVAILABLE: AlertRule(
        alert_type=AlertType.EXCHANGE_UNAVAILABLE,
        level=AlertLevel.ERROR,
        message_template="交易所不可用: {exchange}",
        cooldown_seconds=300,
    ),
    AlertType.DB_ERROR: AlertRule(
        alert_type=AlertType.DB_ERROR,
        level=AlertLevel.CRITICAL,
        message_template="数据库错误: {error}",
        cooldown_seconds=300,
    ),
}


class AlertingService:
    """Alert rule engine with cooldown, aggregation, and persistence."""

    def __init__(self) -> None:
        # Cooldown tracker: key = (alert_type, fingerprint), value = last_trigger_time
        self._cooldowns: dict[tuple[str, str], float] = {}
        # Recent alerts in memory (for frontend polling)
        self._recent_alerts: list[Alert] = []
        self._max_recent = 100
        # Alert counts by level for quick stats
        self._counts: dict[str, int] = {"info": 0, "warning": 0, "error": 0, "critical": 0}

    def _fingerprint(self, alert_type: AlertType, detail: dict[str, Any]) -> str:
        """Generate a fingerprint for cooldown grouping."""
        # Use alert_type + first 2 detail values as fingerprint
        vals = sorted(str(v) for v in list(detail.values())[:2])
        return f"{alert_type.value}:{':'.join(vals)}"

    def should_alert(self, alert_type: AlertType, detail: dict[str, Any] | None = None) -> bool:
        """Check if an alert should be fired (respects cooldown)."""
        rule = DEFAULT_ALERT_RULES.get(alert_type)
        if not rule or not rule.enabled:
            return False

        detail = detail or {}
        fp = self._fingerprint(alert_type, detail)
        key = (alert_type.value, fp)
        last = self._cooldowns.get(key, 0)
        now = time.time()

        if now - last < rule.cooldown_seconds:
            return False  # Still in cooldown

        self._cooldowns[key] = now
        return True

    async def fire(
        self,
        db: AsyncSession,
        alert_type: AlertType,
        detail: dict[str, Any] | None = None,
        level_override: AlertLevel | None = None,
    ) -> Alert | None:
        """Fire an alert if cooldown allows. Persists to DB."""
        rule = DEFAULT_ALERT_RULES.get(alert_type)
        if not rule or not rule.enabled:
            return None

        detail = detail or {}

        if not self.should_alert(alert_type, detail):
            return None

        level = level_override or rule.level
        message = rule.message_template.format(**{k: str(v) for k, v in detail.items()})

        # Persist to risk_events
        import uuid
        event = RiskEvent(
            id=str(uuid.uuid4()),
            level=alert_type.value,
            severity=level.value,
            message=message,
            detail_json=detail,
        )
        db.add(event)
        await db.flush()

        alert = Alert(
            id=str(event.id),
            alert_type=alert_type,
            level=level,
            message=message,
            detail=detail,
            created_at=time.time(),
        )

        # Update in-memory
        self._recent_alerts.insert(0, alert)
        if len(self._recent_alerts) > self._max_recent:
            self._recent_alerts = self._recent_alerts[:self._max_recent]
        self._counts[level.value] = self._counts.get(level.value, 0) + 1

        logger.warning("Alert fired: [%s] %s", level.value, message)
        return alert

    def get_recent_alerts(self, limit: int = 20, level: str | None = None) -> list[dict[str, Any]]:
        """Get recent alerts from memory."""
        alerts = self._recent_alerts
        if level:
            alerts = [a for a in alerts if a.level.value == level]
        return [
            {
                "id": a.id,
                "type": a.alert_type.value,
                "level": a.level.value,
                "message": a.message,
                "detail": a.detail,
                "created_at": a.created_at,
            }
            for a in alerts[:limit]
        ]

    def get_stats(self) -> dict[str, Any]:
        """Get alert statistics."""
        return {
            "counts": self._counts,
            "total": sum(self._counts.values()),
            "active_rules": sum(1 for r in DEFAULT_ALERT_RULES.values() if r.enabled),
        }

    def clear_alerts(self) -> None:
        """Clear all in-memory alerts."""
        self._recent_alerts.clear()
        self._counts = {"info": 0, "warning": 0, "error": 0, "critical": 0}


# Singleton
alerting_service = AlertingService()
