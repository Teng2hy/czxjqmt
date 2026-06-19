"""Circuit breaker & live guard API."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.schemas import ApiResponse
from app.services.circuit_breaker import circuit_breaker, BreakerLevel, BreakerTrigger
from app.services.live_guard import live_guard

router = APIRouter()


# ── Circuit Breaker ──

class TriggerBreakerRequest(BaseModel):
    reason: str = ""
    level: str = "pause_new"  # alert/pause_new/pause_all/emergency_close


class ResolveBreakerRequest(BaseModel):
    confirmed_by: str = "operator"


@router.get("/circuit-breaker/status", response_model=ApiResponse[dict])
async def circuit_breaker_status():
    return ApiResponse(data=circuit_breaker.get_status())


@router.post("/circuit-breaker/trigger", response_model=ApiResponse[dict])
async def trigger_circuit_breaker(body: TriggerBreakerRequest):
    level = BreakerLevel(body.level)
    await circuit_breaker.manual_trigger(level=level, reason=body.reason)
    return ApiResponse(data=circuit_breaker.get_status())


@router.post("/circuit-breaker/resolve", response_model=ApiResponse[dict])
async def resolve_circuit_breaker(body: ResolveBreakerRequest, db: AsyncSession = Depends(get_db)):
    await circuit_breaker.recover(db=db, confirmed_by=body.confirmed_by)
    return ApiResponse(data=circuit_breaker.get_status())


@router.post("/circuit-breaker/reset", response_model=ApiResponse[dict])
async def reset_circuit_breaker():
    circuit_breaker.resume_all()
    return ApiResponse(data=circuit_breaker.get_status())


@router.get("/circuit-breaker/events", response_model=ApiResponse[list[dict]])
async def circuit_breaker_events(limit: int = 50):
    return ApiResponse(data=circuit_breaker.get_events(limit=limit))


# ── Live Guard ──

class EnableLiveRequest(BaseModel):
    account_id: str
    confirmed_by: str = "operator"
    confirmation_code: str = ""


class DisableLiveRequest(BaseModel):
    account_id: str
    cancel_open_orders: bool = False
    close_positions: bool = False


class EmergencyStopRequest(BaseModel):
    account_id: str | None = None
    cancel_open_orders: bool = True
    close_positions: bool = False
    confirmed_by: str = "operator"


@router.get("/live-guard/status", response_model=ApiResponse[dict])
async def live_guard_status():
    return ApiResponse(data={
        "enabled": True,
        "limits": live_guard.DEFAULT_LIMITS,
        "breaker_status": circuit_breaker.get_status(),
    })


@router.get("/live-guard/checklist/{account_id}", response_model=ApiResponse[dict])
async def live_guard_checklist(account_id: str, db: AsyncSession = Depends(get_db)):
    checklist = await live_guard.check_prerequisites(db, account_id)
    return ApiResponse(data=checklist)


@router.post("/live-guard/enable", response_model=ApiResponse[dict])
async def enable_live_trading(body: EnableLiveRequest, db: AsyncSession = Depends(get_db)):
    try:
        result = await live_guard.enable_live_trading(
            db, body.account_id,
            user_confirmed=bool(body.confirmation_code),
            confirmation_code=body.confirmation_code or None,
        )
        return ApiResponse(data=result)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/live-guard/disable", response_model=ApiResponse[dict])
async def disable_live_trading(body: DisableLiveRequest, db: AsyncSession = Depends(get_db)):
    account = await db.get(type=db.get.__annotations__["return"] if hasattr(db.get, "__annotations__") else None, ident=body.account_id)
    from app.models.account import Account
    account = await db.get(Account, body.account_id)
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    account.mode = "testnet"
    account.updated_at = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
    await db.flush()
    return ApiResponse(data={"success": True, "account_id": body.account_id, "mode": "testnet"})


@router.post("/live-guard/emergency-stop", response_model=ApiResponse[dict])
async def emergency_stop(body: EmergencyStopRequest, db: AsyncSession = Depends(get_db)):
    result = await live_guard.emergency_stop_all(
        db, body.account_id,
        cancel_orders=body.cancel_open_orders,
        close_positions=body.close_positions,
        user_confirmed=body.close_positions,  # require confirmation for closing positions
    )
    return ApiResponse(data=result)


@router.post("/live-guard/resume", response_model=ApiResponse[dict])
async def resume_trading():
    circuit_breaker.resume_all()
    return ApiResponse(data={"resumed": True, "breaker_status": circuit_breaker.get_status()})
