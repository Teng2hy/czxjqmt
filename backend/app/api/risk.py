"""Risk rules & events API."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import RiskEvent, RiskRule
from app.schemas import (
    ApiResponse, PaginatedResponse, RiskEventOut, RiskRuleCreate, RiskRuleOut,
)

router = APIRouter()


# ── Rules ──

@router.get("/risk/rules", response_model=ApiResponse[list[RiskRuleOut]])
async def list_risk_rules(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(RiskRule).order_by(RiskRule.created_at.desc()))
    rules = result.scalars().all()
    return ApiResponse(data=[RiskRuleOut.model_validate(r) for r in rules])


@router.post("/risk/rules", response_model=ApiResponse[RiskRuleOut], status_code=201)
async def create_risk_rule(body: RiskRuleCreate, db: AsyncSession = Depends(get_db)):
    rule = RiskRule(
        level=body.level,
        target_id=body.target_id,
        rule_type=body.rule_type,
        threshold=body.threshold,
        action=body.action,
    )
    db.add(rule)
    await db.flush()
    await db.refresh(rule)
    return ApiResponse(data=RiskRuleOut.model_validate(rule))


@router.put("/risk/rules/{rule_id}", response_model=ApiResponse[RiskRuleOut])
async def update_risk_rule(rule_id: str, body: RiskRuleCreate, db: AsyncSession = Depends(get_db)):
    rule = await db.get(RiskRule, rule_id)
    if not rule:
        raise HTTPException(status_code=404, detail="Risk rule not found")
    rule.level = body.level
    rule.target_id = body.target_id
    rule.rule_type = body.rule_type
    rule.threshold = body.threshold
    rule.action = body.action
    await db.flush()
    await db.refresh(rule)
    return ApiResponse(data=RiskRuleOut.model_validate(rule))


@router.delete("/risk/rules/{rule_id}", response_model=ApiResponse[bool])
async def delete_risk_rule(rule_id: str, db: AsyncSession = Depends(get_db)):
    rule = await db.get(RiskRule, rule_id)
    if not rule:
        raise HTTPException(status_code=404, detail="Risk rule not found")
    await db.delete(rule)
    return ApiResponse(data=True)


@router.patch("/risk/rules/{rule_id}/toggle", response_model=ApiResponse[RiskRuleOut])
async def toggle_risk_rule(rule_id: str, db: AsyncSession = Depends(get_db)):
    """Toggle a risk rule on/off."""
    rule = await db.get(RiskRule, rule_id)
    if not rule:
        raise HTTPException(status_code=404, detail="Risk rule not found")
    rule.is_active = not rule.is_active
    await db.flush()
    await db.refresh(rule)
    return ApiResponse(data=RiskRuleOut.model_validate(rule))


@router.post("/risk/rules/ensure-defaults", response_model=ApiResponse[dict])
async def ensure_default_risk_rules(db: AsyncSession = Depends(get_db)):
    """Ensure all default risk rules exist in the database."""
    from app.risk import ensure_default_rules
    await ensure_default_rules(db)
    await db.commit()
    return ApiResponse(data={"message": "Default risk rules ensured"})


# ── Events ──

@router.get("/risk/events", response_model=ApiResponse[PaginatedResponse[RiskEventOut]])
async def list_risk_events(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    offset = (page - 1) * page_size
    total_q = await db.execute(select(func.count()).select_from(RiskEvent))
    total = total_q.scalar() or 0

    result = await db.execute(
        select(RiskEvent).order_by(RiskEvent.created_at.desc()).offset(offset).limit(page_size)
    )
    events = result.scalars().all()

    return ApiResponse(data=PaginatedResponse(
        data=[RiskEventOut.model_validate(e) for e in events],
        total=total, page=page, page_size=page_size,
    ))
