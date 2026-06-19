"""Schemas for monitoring and health check."""
from __future__ import annotations

from pydantic import BaseModel, Field


class ComponentHealth(BaseModel):
    """Health status of a single component."""
    status: str  # "healthy" | "degraded" | "unhealthy"
    message: str | None = None
    latency_ms: float | None = None


class HealthCheckResponse(BaseModel):
    """Full health check response."""
    status: str  # "healthy" | "degraded" | "unhealthy"
    components: dict[str, ComponentHealth]
    timestamp: str


class CircuitBreakerStatus(BaseModel):
    """Circuit breaker status for a target."""
    target_type: str  # "account" | "exchange" | "strategy"
    target_id: str
    state: str  # "closed" | "open" | "half_open"
    failure_count: int
    last_failure: str | None = None
    last_failure_reason: str | None = None


class AlertEvent(BaseModel):
    """An alert event."""
    id: str
    level: str  # "warning" | "critical"
    source: str
    message: str
    target_type: str | None = None
    target_id: str | None = None
    created_at: str
    resolved: bool = False
