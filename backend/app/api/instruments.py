"""API routes for instrument rules and precision control."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.services.symbol import SymbolMapper
from app.services.precision import PrecisionNormalizer
from app.schemas.instrument import (
    InstrumentRuleOut,
    SymbolMapRequest,
    SymbolMapResponse,
    PrecisionCheckRequest,
    PrecisionCheckResponse,
    SyncInstrumentRulesRequest,
    SyncInstrumentRulesResponse,
)
from app.schemas.common import ApiResponse

router = APIRouter(prefix="/instruments", tags=["instruments"])


@router.get("/rules", response_model=ApiResponse[list[InstrumentRuleOut]])
async def list_instrument_rules(
    exchange_slug: str | None = Query(None),
    symbol: str | None = Query(None),
    market_type: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """List instrument rules, optionally filtered."""
    from app.models.instrument import InstrumentRule
    from sqlalchemy import select

    stmt = select(InstrumentRule).where(InstrumentRule.is_active.is_(True))
    if exchange_slug:
        stmt = stmt.where(InstrumentRule.exchange_slug == exchange_slug)
    if symbol:
        stmt = stmt.where(InstrumentRule.symbol == symbol)
    if market_type:
        stmt = stmt.where(InstrumentRule.market_type == market_type)

    result = await db.execute(stmt.order_by(InstrumentRule.exchange_slug, InstrumentRule.symbol))
    rules = result.scalars().all()
    data = [InstrumentRuleOut(
        id=str(r.id),
        exchange_slug=r.exchange_slug,
        symbol=r.symbol,
        market_type=r.market_type,
        price_precision=r.price_precision,
        quantity_precision=r.quantity_precision,
        price_tick=float(r.price_tick),
        quantity_step=float(r.quantity_step),
        min_quantity=float(r.min_quantity),
        min_notional=float(r.min_notional),
        max_quantity=float(r.max_quantity),
        max_leverage=r.max_leverage,
        contract_size=float(r.contract_size),
        is_active=r.is_active,
        synced_at=r.synced_at.isoformat() if r.synced_at else None,
        created_at=r.created_at.isoformat() if r.created_at else None,
        updated_at=r.updated_at.isoformat() if r.updated_at else None,
    ) for r in rules]
    return ApiResponse(data=data)


@router.post("/map", response_model=ApiResponse[SymbolMapResponse])
async def map_symbol(req: SymbolMapRequest):
    """Map between standard and exchange-specific symbol formats."""
    mapper = SymbolMapper()
    standard = mapper.to_standard(req.symbol, req.exchange_slug, req.market_type)
    exchange = mapper.to_exchange(req.symbol, req.exchange_slug, req.market_type)
    return ApiResponse(data=SymbolMapResponse(
        standard_symbol=standard,
        exchange_symbol=exchange,
        market_type=req.market_type,
    ))


@router.post("/check-precision", response_model=ApiResponse[PrecisionCheckResponse])
async def check_precision(req: PrecisionCheckRequest, db: AsyncSession = Depends(get_db)):
    """Check and normalize price/quantity precision for an instrument."""
    normalizer = PrecisionNormalizer(db)
    result = await normalizer.check_and_normalize(
        exchange_slug=req.exchange_slug,
        symbol=req.symbol,
        market_type=req.market_type,
        price=req.price,
        quantity=req.quantity,
        side=req.side,
    )
    return ApiResponse(data=result)


@router.post("/sync-rules", response_model=ApiResponse[SyncInstrumentRulesResponse])
async def sync_instrument_rules(req: SyncInstrumentRulesRequest, db: AsyncSession = Depends(get_db)):
    """Sync instrument rules from exchange to database."""
    from app.services.market import MarketService
    service = MarketService(db)
    result = await service.sync_instrument_rules(req.exchange_slug, req.market_type)
    return ApiResponse(data=SyncInstrumentRulesResponse(
        exchange_slug=req.exchange_slug,
        market_type=req.market_type,
        rules_synced=result["synced"],
        rules_updated=result["updated"],
    ))
