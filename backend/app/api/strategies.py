"""Strategies CRUD API."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import Strategy, StrategyVersion
from app.schemas import (
    ApiResponse, PaginatedResponse, StrategyCreate, StrategyOut,
    StrategyTemplateOut, StrategyUpdate, StrategyVersionOut,
)
from app.strategies import TEMPLATES

router = APIRouter()


@router.get("/strategies", response_model=ApiResponse[PaginatedResponse[StrategyOut]])
async def list_strategies(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    offset = (page - 1) * page_size
    total_q = await db.execute(select(func.count()).select_from(Strategy))
    total = total_q.scalar() or 0

    result = await db.execute(
        select(Strategy).order_by(Strategy.created_at.desc()).offset(offset).limit(page_size)
    )
    strategies = result.scalars().all()
    return ApiResponse(data=PaginatedResponse(
        data=[StrategyOut.model_validate(s) for s in strategies],
        total=total, page=page, page_size=page_size,
    ))


# IMPORTANT: /strategies/templates must be defined BEFORE /strategies/{strategy_id}
# to avoid the path parameter {strategy_id} matching "templates"
@router.get("/strategies/templates", response_model=ApiResponse[list[StrategyTemplateOut]])
async def list_templates():
    data = [
        StrategyTemplateOut(
            type=t.type,
            name=t.name,
            description=t.description,
            default_params=t.default_params,
            param_schema=t.param_schema,
        )
        for t in TEMPLATES.values()
    ]
    return ApiResponse(data=data)


@router.get("/strategies/{strategy_id}", response_model=ApiResponse[StrategyOut])
async def get_strategy(strategy_id: str, db: AsyncSession = Depends(get_db)):
    strategy = await db.get(Strategy, strategy_id)
    if not strategy:
        raise HTTPException(status_code=404, detail="Strategy not found")
    return ApiResponse(data=StrategyOut.model_validate(strategy))


@router.post("/strategies", response_model=ApiResponse[StrategyOut], status_code=201)
async def create_strategy(body: StrategyCreate, db: AsyncSession = Depends(get_db)):
    template = TEMPLATES.get(body.type)
    default_params = template.default_params.copy() if template else {}
    params = body.params_json or default_params

    strategy = Strategy(
        name=body.name,
        description=body.description,
        type=body.type,
        params_json=params,
        code=body.code,
        account_id=body.account_id,
    )
    db.add(strategy)
    await db.flush()
    await db.refresh(strategy)

    # Create initial version
    version = StrategyVersion(
        strategy_id=strategy.id,
        version=1,
        params_json=params,
        code=body.code,
        change_note="Initial version",
    )
    db.add(version)

    return ApiResponse(data=StrategyOut.model_validate(strategy))


@router.put("/strategies/{strategy_id}", response_model=ApiResponse[StrategyOut])
async def update_strategy(strategy_id: str, body: StrategyUpdate, db: AsyncSession = Depends(get_db)):
    strategy = await db.get(Strategy, strategy_id)
    if not strategy:
        raise HTTPException(status_code=404, detail="Strategy not found")

    update_data = body.model_dump(exclude_unset=True)
    needs_version = any(k in update_data for k in ("params_json", "code"))

    for key, value in update_data.items():
        setattr(strategy, key, value)

    if needs_version:
        strategy.version += 1
        version = StrategyVersion(
            strategy_id=strategy.id,
            version=strategy.version,
            params_json=strategy.params_json,
            code=strategy.code,
            change_note=f"Version {strategy.version}",
        )
        db.add(version)

    await db.flush()
    await db.refresh(strategy)
    return ApiResponse(data=StrategyOut.model_validate(strategy))


@router.delete("/strategies/{strategy_id}", response_model=ApiResponse[bool])
async def delete_strategy(strategy_id: str, db: AsyncSession = Depends(get_db)):
    strategy = await db.get(Strategy, strategy_id)
    if not strategy:
        raise HTTPException(status_code=404, detail="Strategy not found")
    await db.delete(strategy)
    return ApiResponse(data=True)


@router.get("/strategies/{strategy_id}/versions", response_model=ApiResponse[list[StrategyVersionOut]])
async def list_strategy_versions(strategy_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(StrategyVersion)
        .where(StrategyVersion.strategy_id == strategy_id)
        .order_by(StrategyVersion.version.desc())
    )
    versions = result.scalars().all()
    return ApiResponse(data=[StrategyVersionOut.model_validate(v) for v in versions])
