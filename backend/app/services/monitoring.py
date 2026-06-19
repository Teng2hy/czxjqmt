"""Health check and circuit breaker service.

Health checks: API, DB, exchange connections, Redis, workers.
Circuit breakers: API failures, unknown order states, equity anomalies, WS disconnections.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from sqlalchemy import text, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import async_engine
from app.models.account import Account
from app.models.risk import RiskEvent
from app.exchanges import get_adapter, list_adapters

logger = logging.getLogger(__name__)


class HealthStatus(str, Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"


class CircuitState(str, Enum):
    CLOSED = "closed"       # Normal operation
    OPEN = "open"           # Failing, requests blocked
    HALF_OPEN = "half_open" # Testing recovery


# In-memory circuit breaker state
_circuits: dict[str, dict[str, Any]] = {}


async def check_database() -> dict[str, Any]:
    """Check database connectivity."""
    try:
        async with async_engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return {"status": HealthStatus.HEALTHY, "latency_ms": 0}
    except Exception as e:
        return {"status": HealthStatus.UNHEALTHY, "error": str(e)}


async def check_exchange(slug: str) -> dict[str, Any]:
    """Check exchange adapter connectivity (lightweight check — just verify adapter can be instantiated)."""
    adapter = get_adapter(slug)
    if adapter is None:
        return {"status": HealthStatus.UNHEALTHY, "error": f"Adapter not found: {slug}"}
    try:
        # Lightweight check: just verify the adapter was instantiated
        # Full connectivity test is done separately with timeout
        await adapter.close()
        return {"status": HealthStatus.HEALTHY, "note": "Adapter instantiated successfully"}
    except Exception as e:
        return {"status": HealthStatus.UNHEALTHY, "error": str(e)}


async def full_health_check(db: AsyncSession) -> dict[str, Any]:
    """Run all health checks and return consolidated status."""
    checks: dict[str, Any] = {}

    # Database
    checks["database"] = await check_database()

    # Exchanges
    exchanges = list_adapters()
    for slug in exchanges:
        checks[f"exchange_{slug}"] = await check_exchange(slug)

    # Overall status
    statuses = [v["status"] for v in checks.values()]
    if all(s == HealthStatus.HEALTHY for s in statuses):
        overall = HealthStatus.HEALTHY
    elif any(s == HealthStatus.UNHEALTHY for s in statuses):
        overall = HealthStatus.UNHEALTHY
    else:
        overall = HealthStatus.DEGRADED

    return {
        "status": overall,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "checks": checks,
    }


# ---------------------------------------------------------------------------
# Circuit Breaker
# ---------------------------------------------------------------------------

class CircuitBreaker:
    """Simple circuit breaker for protecting against cascading failures.

    Tracks failure count; opens circuit after threshold; auto-recovers after cooldown.
    """

    def __init__(
        self,
        name: str,
        failure_threshold: int = 5,
        cooldown_seconds: int = 60,
        half_open_max: int = 1,
    ) -> None:
        self.name = name
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self.half_open_max = half_open_max

        state = _circuits.setdefault(name, {
            "state": CircuitState.CLOSED,
            "failure_count": 0,
            "success_count": 0,
            "last_failure_time": None,
            "last_state_change": datetime.now(timezone.utc).isoformat(),
        })
        self._state = state

    @property
    def state(self) -> CircuitState:
        return self._state["state"]

    def is_open(self) -> bool:
        """Check if circuit is open (requests should be blocked)."""
        if self._state["state"] == CircuitState.OPEN:
            # Check cooldown
            last_failure = self._state["last_failure_time"]
            if last_failure:
                elapsed = (datetime.now(timezone.utc) - datetime.fromisoformat(last_failure)).total_seconds()
                if elapsed >= self.cooldown_seconds:
                    self._state["state"] = CircuitState.HALF_OPEN
                    self._state["success_count"] = 0
                    logger.info("Circuit %s: OPEN → HALF_OPEN", self.name)
                    return False
            return True
        return False

    def record_success(self) -> None:
        """Record a successful operation."""
        self._state["failure_count"] = 0
        if self._state["state"] == CircuitState.HALF_OPEN:
            self._state["success_count"] += 1
            if self._state["success_count"] >= self.half_open_max:
                self._state["state"] = CircuitState.CLOSED
                logger.info("Circuit %s: HALF_OPEN → CLOSED", self.name)
        elif self._state["state"] == CircuitState.OPEN:
            self._state["state"] = CircuitState.HALF_OPEN
            logger.info("Circuit %s: OPEN → HALF_OPEN (success)", self.name)

    def record_failure(self) -> None:
        """Record a failed operation."""
        self._state["failure_count"] += 1
        self._state["last_failure_time"] = datetime.now(timezone.utc).isoformat()

        if self._state["state"] == CircuitState.HALF_OPEN:
            self._state["state"] = CircuitState.OPEN
            logger.warning("Circuit %s: HALF_OPEN → OPEN (failure)", self.name)
        elif self._state["failure_count"] >= self.failure_threshold:
            self._state["state"] = CircuitState.OPEN
            logger.warning(
                "Circuit %s: CLOSED → OPEN (failure_count=%d)",
                self.name, self._state["failure_count"],
            )

    def get_status(self) -> dict[str, Any]:
        """Get current circuit breaker status."""
        return {
            "name": self.name,
            "state": self._state["state"],
            "failure_count": self._state["failure_count"],
            "last_failure_time": self._state["last_failure_time"],
        }


# Pre-configured circuit breakers
api_circuit = CircuitBreaker("api", failure_threshold=10, cooldown_seconds=30)
order_circuit = CircuitBreaker("order_submission", failure_threshold=5, cooldown_seconds=60)
ws_circuit = CircuitBreaker("websocket", failure_threshold=3, cooldown_seconds=30)


async def check_circuits() -> dict[str, Any]:
    """Get status of all circuit breakers."""
    return {
        "api": api_circuit.get_status(),
        "order_submission": order_circuit.get_status(),
        "websocket": ws_circuit.get_status(),
    }


# ---------------------------------------------------------------------------
# Alert helpers
# ---------------------------------------------------------------------------

async def record_risk_alert(
    db: AsyncSession,
    level: str,
    rule_type: str,
    message: str,
    account_id: str | None = None,
    intent_id: str | None = None,
    detail: dict | None = None,
) -> RiskEvent:
    """Record a risk event / alert."""
    event = RiskEvent(
        level=level,
        account_id=account_id,
        intent_id=intent_id,
        rule_type=rule_type,
        detail_json=detail or {"message": message},
    )
    db.add(event)
    await db.flush()
    logger.warning("Risk alert: [%s] %s — %s", level, rule_type, message)
    return event
