"""Circuit breaker system — 4-level protection with persistent state.

Levels:
  1. ALERT   — Log + frontend warning, trading continues
  2. PAUSE_NEW — Stop new positions, keep existing stops/limits
  3. PAUSE_ALL — Stop all trading (optional: cancel stop-loss/take-profit)
  4. EMERGENCY_CLOSE — Close all positions (disabled by default)
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog
from app.models.risk import RiskEvent

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class BreakerLevel(str, Enum):
    ALERT = "alert"
    PAUSE_NEW = "pause_new"
    PAUSE_ALL = "pause_all"
    EMERGENCY_CLOSE = "emergency_close"


class BreakerTrigger(str, Enum):
    API_FAILURE = "api_failure"
    WS_DISCONNECT = "ws_disconnect"
    ORDER_UNKNOWN = "order_unknown"
    STATE_MISMATCH = "state_mismatch"
    EQUITY_ANOMALY = "equity_anomaly"
    STRATEGY_ERROR = "strategy_error"
    EXCHANGE_REJECTION = "exchange_rejection"
    TIME_DRIFT = "time_drift"
    DB_FAILURE = "db_failure"
    REDIS_FAILURE = "redis_failure"
    MANUAL = "manual"


# ---------------------------------------------------------------------------
# Breaker rule
# ---------------------------------------------------------------------------

class BreakerRule:
    """Configuration for a circuit breaker trigger."""
    __slots__ = ("trigger", "level", "threshold", "cooldown_seconds", "enabled")

    def __init__(
        self,
        trigger: BreakerTrigger,
        level: BreakerLevel,
        threshold: int,
        cooldown_seconds: int = 60,
        enabled: bool = True,
    ) -> None:
        self.trigger = trigger
        self.level = level
        self.threshold = threshold
        self.cooldown_seconds = cooldown_seconds
        self.enabled = enabled


# ---------------------------------------------------------------------------
# Default breaker rules
# ---------------------------------------------------------------------------

DEFAULT_BREAKER_RULES: list[BreakerRule] = [
    BreakerRule(BreakerTrigger.API_FAILURE, BreakerLevel.ALERT, threshold=3),
    BreakerRule(BreakerTrigger.API_FAILURE, BreakerLevel.PAUSE_NEW, threshold=5),
    BreakerRule(BreakerTrigger.API_FAILURE, BreakerLevel.PAUSE_ALL, threshold=10),
    BreakerRule(BreakerTrigger.WS_DISCONNECT, BreakerLevel.ALERT, threshold=10),
    BreakerRule(BreakerTrigger.WS_DISCONNECT, BreakerLevel.PAUSE_NEW, threshold=30),
    BreakerRule(BreakerTrigger.ORDER_UNKNOWN, BreakerLevel.PAUSE_NEW, threshold=1),
    BreakerRule(BreakerTrigger.STATE_MISMATCH, BreakerLevel.ALERT, threshold=1),
    BreakerRule(BreakerTrigger.STATE_MISMATCH, BreakerLevel.PAUSE_NEW, threshold=3),
    BreakerRule(BreakerTrigger.EQUITY_ANOMALY, BreakerLevel.PAUSE_ALL, threshold=1),
    BreakerRule(BreakerTrigger.STRATEGY_ERROR, BreakerLevel.ALERT, threshold=3),
    BreakerRule(BreakerTrigger.STRATEGY_ERROR, BreakerLevel.PAUSE_NEW, threshold=5),
    BreakerRule(BreakerTrigger.EXCHANGE_REJECTION, BreakerLevel.ALERT, threshold=3),
    BreakerRule(BreakerTrigger.EXCHANGE_REJECTION, BreakerLevel.PAUSE_NEW, threshold=5),
    BreakerRule(BreakerTrigger.TIME_DRIFT, BreakerLevel.ALERT, threshold=5),
    BreakerRule(BreakerTrigger.DB_FAILURE, BreakerLevel.PAUSE_ALL, threshold=1),
    BreakerRule(BreakerTrigger.REDIS_FAILURE, BreakerLevel.ALERT, threshold=1),
    BreakerRule(BreakerTrigger.REDIS_FAILURE, BreakerLevel.PAUSE_NEW, threshold=3),
]


def _level_severity(level: BreakerLevel) -> int:
    """Numeric severity for comparison."""
    mapping = {
        BreakerLevel.ALERT: 1,
        BreakerLevel.PAUSE_NEW: 2,
        BreakerLevel.PAUSE_ALL: 3,
        BreakerLevel.EMERGENCY_CLOSE: 4,
    }
    return mapping.get(level, 0)


# ---------------------------------------------------------------------------
# In-memory breaker state
# ---------------------------------------------------------------------------

class TriggerState:
    """Tracks counts and timing for a single trigger."""
    __slots__ = ("count", "last_triggered_at", "last_reset_at")

    def __init__(self) -> None:
        self.count: int = 0
        self.last_triggered_at: datetime | None = None
        self.last_reset_at: datetime = datetime.now(timezone.utc)

    def increment(self) -> int:
        self.count += 1
        self.last_triggered_at = datetime.now(timezone.utc)
        return self.count

    def reset(self) -> None:
        self.count = 0
        self.last_reset_at = datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# Core CircuitBreakerSystem
# ---------------------------------------------------------------------------

class CircuitBreakerSystem:
    """Multi-level circuit breaker with persistent audit trail."""

    def __init__(self) -> None:
        self._current_level: BreakerLevel = BreakerLevel.ALERT
        self._is_paused: bool = False
        self._pause_reason: str = ""
        self._pending_manual_recovery: bool = False
        self._trigger_states: dict[str, TriggerState] = {}
        self._breaker_rules: list[BreakerRule] = list(DEFAULT_BREAKER_RULES)
        self._events: list[dict[str, Any]] = []

    @property
    def current_level(self) -> BreakerLevel:
        return self._current_level

    @property
    def is_paused(self) -> bool:
        return self._is_paused

    @property
    def pause_reason(self) -> str:
        return self._pause_reason

    @property
    def pending_recovery(self) -> bool:
        return self._pending_manual_recovery

    def _get_trigger_state(self, trigger: BreakerTrigger) -> TriggerState:
        key = trigger.value
        if key not in self._trigger_states:
            self._trigger_states[key] = TriggerState()
        return self._trigger_states[key]

    def can_open_new_position(self) -> bool:
        """Check if new positions are allowed."""
        if self._is_paused:
            return False
        if self._current_level in (BreakerLevel.PAUSE_NEW, BreakerLevel.PAUSE_ALL, BreakerLevel.EMERGENCY_CLOSE):
            return False
        return True

    def can_trade(self) -> bool:
        """Check if any trading is allowed."""
        if self._is_paused:
            return False
        if self._current_level in (BreakerLevel.PAUSE_ALL, BreakerLevel.EMERGENCY_CLOSE):
            return False
        return True

    async def record_trigger(
        self,
        trigger: BreakerTrigger,
        db: AsyncSession | None = None,
        detail: dict[str, Any] | None = None,
    ) -> BreakerLevel:
        """Record a trigger event and evaluate if breaker level should increase."""
        state = self._get_trigger_state(trigger)
        count = state.increment()

        new_level = self._current_level
        for rule in self._breaker_rules:
            if rule.trigger != trigger or not rule.enabled:
                continue
            if count >= rule.threshold:
                if _level_severity(rule.level) > _level_severity(new_level):
                    new_level = rule.level

        if _level_severity(new_level) > _level_severity(self._current_level):
            old_level = self._current_level
            self._current_level = new_level
            self._pause_reason = f"{trigger.value}: count={count}"

            logger.warning(
                "Circuit breaker level changed: %s -> %s (trigger=%s, count=%d)",
                old_level.value, new_level.value, trigger.value, count,
            )

            self._events.append({
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "event": "level_changed",
                "from_level": old_level.value,
                "to_level": new_level.value,
                "trigger": trigger.value,
                "count": count,
                "detail": detail,
            })

            if db is not None:
                await self._record_breaker_audit(
                    db, trigger, old_level, new_level, count, detail
                )

        return self._current_level

    async def manual_trigger(
        self,
        level: BreakerLevel,
        reason: str,
        db: AsyncSession | None = None,
    ) -> None:
        """Manually set breaker level."""
        old_level = self._current_level
        self._current_level = level
        self._pause_reason = reason
        self._pending_manual_recovery = True

        logger.warning(
            "Manual circuit breaker: %s -> %s (reason=%s)",
            old_level.value, level.value, reason,
        )

        self._events.append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": "manual_trigger",
            "from_level": old_level.value,
            "to_level": level.value,
            "reason": reason,
        })

        if db is not None:
            await self._record_breaker_audit(
                db, BreakerTrigger.MANUAL, old_level, level, 0,
                {"reason": reason},
            )

    async def recover(
        self,
        db: AsyncSession | None = None,
        confirmed_by: str | None = None,
    ) -> None:
        """Recover from circuit breaker — requires manual confirmation."""
        old_level = self._current_level
        self._current_level = BreakerLevel.ALERT
        self._is_paused = False
        self._pause_reason = ""
        self._pending_manual_recovery = False

        for state in self._trigger_states.values():
            state.reset()

        logger.info(
            "Circuit breaker recovered: %s -> ALERT (confirmed_by=%s)",
            old_level.value, confirmed_by,
        )

        self._events.append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": "recovered",
            "from_level": old_level.value,
            "confirmed_by": confirmed_by,
        })

        if db is not None:
            log = AuditLog(
                action="circuit_breaker.recovered",
                resource_type="circuit_breaker",
                resource_id="system",
                detail_json={
                    "from_level": old_level.value,
                    "confirmed_by": confirmed_by,
                },
            )
            db.add(log)

    def pause_all(self, reason: str = "manual") -> None:
        """One-click pause all trading."""
        self._is_paused = True
        self._pause_reason = reason
        logger.warning("Trading paused: %s", reason)
        self._events.append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": "paused",
            "reason": reason,
        })

    def resume_all(self) -> None:
        """Resume all trading."""
        self._is_paused = False
        self._pause_reason = ""
        logger.info("Trading resumed")
        self._events.append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": "resumed",
        })

    def get_status(self) -> dict[str, Any]:
        """Get full breaker status."""
        triggers = {}
        for key, state in self._trigger_states.items():
            triggers[key] = {
                "count": state.count,
                "last_triggered_at": state.last_triggered_at.isoformat() if state.last_triggered_at else None,
            }
        return {
            "current_level": self._current_level.value,
            "is_paused": self._is_paused,
            "pause_reason": self._pause_reason,
            "pending_recovery": self._pending_manual_recovery,
            "can_open_new_position": self.can_open_new_position(),
            "can_trade": self.can_trade(),
            "triggers": triggers,
            "rules": [
                {
                    "trigger": r.trigger.value,
                    "level": r.level.value,
                    "threshold": r.threshold,
                    "enabled": r.enabled,
                }
                for r in self._breaker_rules
            ],
        }

    def get_events(self, limit: int = 50) -> list[dict[str, Any]]:
        """Get recent circuit breaker events."""
        return self._events[-limit:]

    async def _record_breaker_audit(
        self,
        db: AsyncSession,
        trigger: BreakerTrigger,
        old_level: BreakerLevel,
        new_level: BreakerLevel,
        count: int,
        detail: dict[str, Any] | None = None,
    ) -> None:
        """Record circuit breaker event to audit log and risk events."""
        log = AuditLog(
            action=f"circuit_breaker.{new_level.value}",
            resource_type="circuit_breaker",
            resource_id="system",
            detail_json={
                "trigger": trigger.value,
                "from_level": old_level.value,
                "to_level": new_level.value,
                "count": count,
                **(detail or {}),
            },
        )
        db.add(log)

        event = RiskEvent(
            level="system",
            severity="critical" if _level_severity(new_level) >= 3 else "warning",
            message=f"Circuit breaker: {trigger.value} -> {new_level.value} (count={count})",
            detail_json={
                "trigger": trigger.value,
                "from_level": old_level.value,
                "to_level": new_level.value,
                "count": count,
            },
        )
        db.add(event)
        await db.flush()


# ---------------------------------------------------------------------------
# Singleton instance
# ---------------------------------------------------------------------------

circuit_breaker = CircuitBreakerSystem()
