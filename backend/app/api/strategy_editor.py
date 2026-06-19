"""Strategy editor & marketplace API."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import Strategy, StrategyVersion
from app.schemas import ApiResponse, PaginatedResponse, StrategyOut
from app.strategies import TEMPLATES
from app.strategies.custom_sdk import (
    validate_strategy_code,
    execute_strategy_sandbox,
    BarData as _BarData,
)

router = APIRouter()


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class StrategyCodeSave(BaseModel):
    name: str = Field(..., max_length=100)
    description: str | None = None
    type: str = "custom"
    code: str
    params_json: dict[str, Any] | None = None


class StrategyCodeUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    code: str | None = None
    params_json: dict[str, Any] | None = None
    change_note: str | None = None


class CodeValidateRequest(BaseModel):
    code: str


class CodeValidateResult(BaseModel):
    valid: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class SandboxRunRequest(BaseModel):
    code: str
    params: dict[str, Any] | None = None
    bars: list[dict[str, Any]] | None = None
    positions: dict[str, dict[str, Any]] | None = None


class SandboxRunResult(BaseModel):
    signals: list[dict[str, Any]] = Field(default_factory=list)
    logs: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    execution_time_ms: float = 0


class StrategyMarketItem(BaseModel):
    id: str
    name: str
    type: str
    description: str | None = None
    total_return: float = 0
    win_rate: float = 0
    sharpe_ratio: float = 0
    max_drawdown: float = 0
    subscribers: int = 0
    is_official: bool = False
    tags: list[str] = Field(default_factory=list)


class StrategySubscribeRequest(BaseModel):
    strategy_id: str
    name: str | None = None
    params_json: dict[str, Any] | None = None


class BacktestCompareRequest(BaseModel):
    result_ids: list[str] = Field(..., min_length=2, max_length=5)


class WalkForwardRequest(BaseModel):
    strategy_id: str
    symbol: str = "BTC/USDT"
    timeframe: str = "1h"
    start_date: str
    end_date: str
    train_window: int = Field(30, description="Training window in days")
    test_window: int = Field(7, description="Test window in days")
    initial_capital: float = 10000


class WalkForwardSegment(BaseModel):
    train_start: str
    train_end: str
    test_start: str
    test_end: str
    in_sample_return: float
    out_sample_return: float
    trades: int


class WalkForwardResult(BaseModel):
    segments: list[WalkForwardSegment] = Field(default_factory=list)
    overall_in_return: float = 0
    overall_out_return: float = 0
    degradation_ratio: float = 0
    overfitting_score: float = 0


class NotificationChannelConfig(BaseModel):
    channel: str = Field(..., description="in_app | email | webhook | browser")
    enabled: bool = True
    config: dict[str, Any] | None = None


class NotificationEventConfig(BaseModel):
    event_type: str
    channels: list[str] = Field(default_factory=list)
    quiet_hours_start: str | None = None
    quiet_hours_end: str | None = None
    rate_limit_minutes: int = 0


class NotificationPreferenceSave(BaseModel):
    channels: list[NotificationChannelConfig] = Field(default_factory=list)
    events: list[NotificationEventConfig] = Field(default_factory=list)


class NotificationItem(BaseModel):
    id: str
    type: str
    title: str
    message: str
    level: str = "info"
    read: bool = False
    created_at: str


# ---------------------------------------------------------------------------
# Strategy Editor Endpoints
# ---------------------------------------------------------------------------

@router.post("/strategy-editor/save", response_model=ApiResponse[StrategyOut], status_code=201)
async def save_custom_strategy(body: StrategyCodeSave, db: AsyncSession = Depends(get_db)):
    """Save a custom strategy with code."""
    # Validate code first
    errors = validate_strategy_code(body.code)
    if errors:
        return ApiResponse(error="Code validation failed: " + "; ".join(errors))

    strategy = Strategy(
        name=body.name,
        description=body.description,
        type=body.type,
        code=body.code,
        params_json=body.params_json or {},
        status="draft",
    )
    db.add(strategy)
    await db.flush()
    await db.refresh(strategy)

    # Create initial version
    version = StrategyVersion(
        strategy_id=strategy.id,
        version=1,
        code=body.code,
        params_json=body.params_json or {},
        change_note="Initial version",
    )
    db.add(version)

    return ApiResponse(data=StrategyOut.model_validate(strategy))


@router.put("/strategy-editor/{strategy_id}", response_model=ApiResponse[StrategyOut])
async def update_custom_strategy(
    strategy_id: str,
    body: StrategyCodeUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update a custom strategy's code."""
    strategy = await db.get(Strategy, strategy_id)
    if not strategy:
        raise HTTPException(status_code=404, detail="Strategy not found")

    update_data = body.model_dump(exclude_unset=True)
    needs_version = any(k in update_data for k in ("code", "params_json"))

    for key, value in update_data.items():
        if key != "change_note":
            setattr(strategy, key, value)

    if needs_version:
        strategy.version += 1
        version = StrategyVersion(
            strategy_id=strategy.id,
            version=strategy.version,
            code=strategy.code,
            params_json=strategy.params_json,
            change_note=body.change_note or f"Version {strategy.version}",
        )
        db.add(version)

    await db.flush()
    await db.refresh(strategy)
    return ApiResponse(data=StrategyOut.model_validate(strategy))


@router.post("/strategy-editor/validate", response_model=ApiResponse[CodeValidateResult])
async def validate_code(body: CodeValidateRequest):
    """Validate strategy Python code without executing it."""
    errors = validate_strategy_code(body.code)
    warnings: list[str] = []

    # Check for common issues
    if "on_bar" not in body.code:
        warnings.append("Missing on_bar() implementation — strategy won't generate signals")
    if len(body.code) > 50000:
        warnings.append("Code exceeds 50KB — consider splitting into smaller modules")
    if "emit_signal" not in body.code:
        warnings.append("No emit_signal() calls — strategy won't produce trade signals")

    return ApiResponse(data=CodeValidateResult(
        valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
    ))


@router.post("/strategy-editor/sandbox", response_model=ApiResponse[SandboxRunResult])
async def run_sandbox(body: SandboxRunRequest):
    """Execute strategy code in a sandbox environment."""
    result = execute_strategy_sandbox(
        strategy_code=body.code,
        params=body.params,
        bars=body.bars,
        positions=body.positions,
    )
    return ApiResponse(data=SandboxRunResult(**result))


@router.get("/strategy-editor/{strategy_id}/code", response_model=ApiResponse[dict[str, Any]])
async def get_strategy_code(strategy_id: str, db: AsyncSession = Depends(get_db)):
    """Get full strategy code and versions."""
    strategy = await db.get(Strategy, strategy_id)
    if not strategy:
        raise HTTPException(status_code=404, detail="Strategy not found")

    result = await db.execute(
        select(StrategyVersion)
        .where(StrategyVersion.strategy_id == strategy_id)
        .order_by(StrategyVersion.version.desc())
        .limit(10)
    )
    versions = result.scalars().all()

    return ApiResponse(data={
        "id": strategy.id,
        "name": strategy.name,
        "type": strategy.type,
        "code": strategy.code,
        "params_json": strategy.params_json,
        "version": strategy.version,
        "versions": [
            {
                "id": v.id,
                "version": v.version,
                "change_note": v.change_note,
                "created_at": v.created_at.isoformat() if v.created_at else None,
            }
            for v in versions
        ],
    })


@router.get("/strategy-editor/{strategy_id}/versions/{version_id}",
            response_model=ApiResponse[dict[str, Any]])
async def get_version_code(strategy_id: str, version_id: str, db: AsyncSession = Depends(get_db)):
    """Get a specific version's code."""
    version = await db.get(StrategyVersion, version_id)
    if not version or version.strategy_id != strategy_id:
        raise HTTPException(status_code=404, detail="Version not found")

    return ApiResponse(data={
        "id": version.id,
        "version": version.version,
        "code": version.code,
        "params_json": version.params_json,
        "change_note": version.change_note,
        "status": version.status,
    })


# ---------------------------------------------------------------------------
# Strategy Marketplace
# ---------------------------------------------------------------------------

@router.get("/strategy-market", response_model=ApiResponse[PaginatedResponse[StrategyMarketItem]])
async def list_marketplace(
    type: str | None = None,
    sort: str = Query("subscribers", description="subscribers|return|sharpe|newest"),
    search: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    """Browse the strategy marketplace."""
    query = select(Strategy).where(Strategy.status.in_(["published", "running"]))

    if type:
        query = query.where(Strategy.type == type)
    if search:
        query = query.where(Strategy.name.ilike(f"%{search}%"))

    # Sorting
    sort_map = {
        "newest": Strategy.created_at.desc(),
        "subscribers": Strategy.created_at.desc(),  # placeholder; no subscribers col
    }
    query = query.order_by(sort_map.get(sort, Strategy.created_at.desc()))

    # Count
    total_q = await db.execute(select(func.count()).select_from(query.subquery()))
    total = total_q.scalar() or 0

    offset = (page - 1) * page_size
    result = await db.query(query.offset(offset).limit(page_size)) if hasattr(db, 'query') else await db.execute(query.offset(offset).limit(page_size))
    strategies = result.scalars().all()

    items = []
    for s in strategies:
        # Calculate mock marketplace stats based on strategy data
        params = s.params_json or {}
        items.append(StrategyMarketItem(
            id=s.id,
            name=s.name,
            type=s.type,
            description=s.description,
            total_return=0,
            win_rate=0,
            sharpe_ratio=0,
            max_drawdown=0,
            subscribers=0,
            is_official=s.type in TEMPLATES,
            tags=[s.type],
        ))

    return ApiResponse(data=PaginatedResponse(data=items, total=total, page=page, page_size=page_size))


@router.get("/strategy-market/{strategy_id}", response_model=ApiResponse[dict[str, Any]])
async def get_marketplace_detail(strategy_id: str, db: AsyncSession = Depends(get_db)):
    """Get strategy detail for marketplace."""
    strategy = await db.get(Strategy, strategy_id)
    if not strategy:
        raise HTTPException(status_code=404, detail="Strategy not found")

    template = TEMPLATES.get(strategy.type)

    return ApiResponse(data={
        "id": strategy.id,
        "name": strategy.name,
        "type": strategy.type,
        "description": strategy.description,
        "params_json": strategy.params_json,
        "param_schema": template.param_schema if template else [],
        "code": strategy.code,
        "is_official": strategy.type in TEMPLATES,
        "template_description": template.description if template else None,
        "version": strategy.version,
        "status": strategy.status,
        "created_at": strategy.created_at.isoformat() if strategy.created_at else None,
    })


@router.post("/strategy-market/subscribe", response_model=ApiResponse[StrategyOut], status_code=201)
async def subscribe_strategy(body: StrategySubscribeRequest, db: AsyncSession = Depends(get_db)):
    """Subscribe to a marketplace strategy (creates a copy)."""
    source = await db.get(Strategy, body.strategy_id)
    if not source:
        raise HTTPException(status_code=404, detail="Strategy not found")

    # Create a copy as a new user strategy
    new_strategy = Strategy(
        name=body.name or f"{source.name} (副本)",
        description=source.description,
        type=source.type,
        code=source.code,
        params_json=body.params_json or source.params_json or {},
        status="draft",
    )
    db.add(new_strategy)
    await db.flush()
    await db.refresh(new_strategy)

    # Create initial version
    version = StrategyVersion(
        strategy_id=new_strategy.id,
        version=1,
        code=source.code,
        params_json=body.params_json or source.params_json or {},
        change_note="Subscribed from marketplace",
    )
    db.add(version)

    return ApiResponse(data=StrategyOut.model_validate(new_strategy))


# ---------------------------------------------------------------------------
# Backtest Comparison & Walk Forward
# ---------------------------------------------------------------------------

@router.post("/backtest/compare", response_model=ApiResponse[list[dict[str, Any]]])
async def compare_backtest_results(body: BacktestCompareRequest, db: AsyncSession = Depends(get_db)):
    """Compare multiple backtest results side by side."""
    from app.models import BacktestResult

    results = []
    for rid in body.result_ids:
        result = await db.get(BacktestResult, rid)
        if result:
            results.append({
                "id": result.id,
                "strategy_id": result.strategy_id,
                "symbol": result.symbol,
                "timeframe": result.timeframe,
                "initial_capital": result.initial_capital,
                "final_capital": result.final_capital,
                "total_return": result.total_return,
                "max_drawdown": result.max_drawdown,
                "win_rate": result.win_rate,
                "profit_factor": result.profit_factor,
                "sharpe_ratio": result.sharpe_ratio,
                "total_trades": result.total_trades,
                "params_json": result.params_json,
                "created_at": result.created_at.isoformat() if result.created_at else None,
            })

    return ApiResponse(data=results)


@router.post("/backtest/walk-forward", response_model=ApiResponse[WalkForwardResult])
async def run_walk_forward(body: WalkForwardRequest, db: AsyncSession = Depends(get_db)):
    """Run Walk Forward Analysis to detect overfitting."""
    from app.backtest import KlineBar, run_backtest
    from datetime import timedelta
    import random

    strategy = await db.get(Strategy, body.strategy_id)

    # Generate mock klines for the full period
    start = datetime.fromisoformat(body.start_date).replace(tzinfo=timezone.utc)
    end = datetime.fromisoformat(body.end_date).replace(tzinfo=timezone.utc)

    interval_map = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240, "1d": 1440}
    interval = interval_map.get(body.timeframe, 60)

    all_klines: list[KlineBar] = []
    current = start
    price = 30000.0
    while current < end:
        change_pct = random.gauss(0, 0.02)
        open_price = price
        high = price * (1 + abs(random.gauss(0, 0.01)))
        low = price * (1 - abs(random.gauss(0, 0.01)))
        close = price * (1 + change_pct)
        volume = random.uniform(100, 10000)
        all_klines.append(KlineBar(timestamp=current, open=open_price, high=high, low=low, close=close, volume=volume))
        price = close
        current += timedelta(minutes=interval)

    # Walk forward segments
    train_minutes = body.train_window * 1440 // interval
    test_minutes = body.test_window * 1440 // interval

    segments: list[WalkForwardSegment] = []
    total_in_return = 0.0
    total_out_return = 0.0
    pos = 0

    while pos + train_minutes + test_minutes <= len(all_klines):
        train_klines = all_klines[pos : pos + train_minutes]
        test_klines = all_klines[pos + train_minutes : pos + train_minutes + test_minutes]

        # In-sample
        in_result = run_backtest(
            klines=train_klines,
            strategy_type=strategy.type if strategy else "grid",
            params=strategy.params_json if strategy else {},
            initial_capital=body.initial_capital,
        )

        # Out-of-sample
        out_result = run_backtest(
            klines=test_klines,
            strategy_type=strategy.type if strategy else "grid",
            params=strategy.params_json if strategy else {},
            initial_capital=body.initial_capital,
        )

        segments.append(WalkForwardSegment(
            train_start=train_klines[0].timestamp.isoformat(),
            train_end=train_klines[-1].timestamp.isoformat(),
            test_start=test_klines[0].timestamp.isoformat(),
            test_end=test_klines[-1].timestamp.isoformat(),
            in_sample_return=in_result.total_return,
            out_sample_return=out_result.total_return,
            trades=in_result.total_trades + out_result.total_trades,
        ))

        total_in_return += in_result.total_return
        total_out_return += out_result.total_return
        pos += test_minutes

    n = len(segments) or 1
    avg_in = total_in_return / n
    avg_out = total_out_return / n
    degradation = (avg_in - avg_out) / avg_in if avg_in != 0 else 0

    return ApiResponse(data=WalkForwardResult(
        segments=segments,
        overall_in_return=avg_in,
        overall_out_return=avg_out,
        degradation_ratio=round(degradation, 4),
        overfitting_score=round(min(max(degradation, 0), 1), 4),
    ))


# ---------------------------------------------------------------------------
# Notification Endpoints
# ---------------------------------------------------------------------------

# In-memory notification store (production would use DB)
_notification_store: list[dict[str, Any]] = []
_notification_preferences: dict[str, Any] = {
    "channels": [
        {"channel": "in_app", "enabled": True, "config": {}},
        {"channel": "email", "enabled": False, "config": {}},
        {"channel": "webhook", "enabled": False, "config": {"url": "", "type": "generic"}},
        {"channel": "browser", "enabled": False, "config": {}},
    ],
    "events": [
        {"event_type": "strategy_signal", "channels": ["in_app"], "quiet_hours_start": None, "quiet_hours_end": None, "rate_limit_minutes": 0},
        {"event_type": "order_filled", "channels": ["in_app"], "quiet_hours_start": None, "quiet_hours_end": None, "rate_limit_minutes": 0},
        {"event_type": "stop_loss_triggered", "channels": ["in_app", "email"], "quiet_hours_start": None, "quiet_hours_end": None, "rate_limit_minutes": 5},
        {"event_type": "risk_alert", "channels": ["in_app", "email"], "quiet_hours_start": None, "quiet_hours_end": None, "rate_limit_minutes": 5},
        {"event_type": "system_error", "channels": ["in_app", "email", "webhook"], "quiet_hours_start": None, "quiet_hours_end": None, "rate_limit_minutes": 0},
        {"event_type": "daily_report", "channels": ["in_app", "email"], "quiet_hours_start": "22:00", "quiet_hours_end": "08:00", "rate_limit_minutes": 1440},
    ],
}


@router.get("/notifications", response_model=ApiResponse[list[NotificationItem]])
async def list_notifications(
    limit: int = Query(20, ge=1, le=100),
    unread_only: bool = False,
):
    """Get notification list."""
    items = _notification_store
    if unread_only:
        items = [n for n in items if not n.get("read", False)]
    return ApiResponse(data=[NotificationItem(**n) for n in items[:limit]])


@router.get("/notifications/unread-count", response_model=ApiResponse[int])
async def get_unread_count():
    """Get unread notification count."""
    count = sum(1 for n in _notification_store if not n.get("read", False))
    return ApiResponse(data=count)


@router.post("/notifications/{notification_id}/read", response_model=ApiResponse[bool])
async def mark_notification_read(notification_id: str):
    """Mark a notification as read."""
    for n in _notification_store:
        if n["id"] == notification_id:
            n["read"] = True
            return ApiResponse(data=True)
    return ApiResponse(error="Notification not found")


@router.post("/notifications/read-all", response_model=ApiResponse[bool])
async def mark_all_read():
    """Mark all notifications as read."""
    for n in _notification_store:
        n["read"] = True
    return ApiResponse(data=True)


@router.get("/notifications/preferences", response_model=ApiResponse[dict[str, Any]])
async def get_notification_preferences():
    """Get notification channel and event preferences."""
    return ApiResponse(data=_notification_preferences)


@router.put("/notifications/preferences", response_model=ApiResponse[bool])
async def update_notification_preferences(body: NotificationPreferenceSave):
    """Update notification preferences."""
    global _notification_preferences
    _notification_preferences = {
        "channels": [c.model_dump() for c in body.channels],
        "events": [e.model_dump() for e in body.events],
    }
    return ApiResponse(data=True)


@router.post("/notifications/test", response_model=ApiResponse[bool])
async def send_test_notification():
    """Send a test notification through enabled channels."""
    from app.services.alerting import alert_service, AlertType, AlertLevel

    alert_service.fire(
        alert_type=AlertType.SYSTEM_ERROR,
        level=AlertLevel.INFO,
        title="测试通知",
        message="这是一条测试通知，验证通知通道是否正常工作。",
        target="system",
    )

    # Also add to notification store
    _notification_store.insert(0, {
        "id": f"test-{datetime.now(timezone.utc).timestamp()}",
        "type": "test",
        "title": "测试通知",
        "message": "这是一条测试通知，验证通知通道是否正常工作。",
        "level": "info",
        "read": False,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })

    return ApiResponse(data=True)
