"""Exchanges CRUD API."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import Exchange
from app.schemas import ApiResponse, ExchangeCreate, ExchangeOut

router = APIRouter()


@router.get("/exchanges", response_model=ApiResponse[list[ExchangeOut]])
async def list_exchanges(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Exchange).order_by(Exchange.created_at.desc()))
    exchanges = result.scalars().all()
    return ApiResponse(data=[ExchangeOut.model_validate(e) for e in exchanges])


@router.post("/exchanges", response_model=ApiResponse[ExchangeOut], status_code=201)
async def create_exchange(body: ExchangeCreate, db: AsyncSession = Depends(get_db)):
    existing = await db.execute(select(Exchange).where(Exchange.slug == body.slug))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail=f"Exchange slug '{body.slug}' already exists")
    exchange = Exchange(name=body.name, slug=body.slug, config=body.config or {})
    db.add(exchange)
    await db.flush()
    await db.refresh(exchange)
    return ApiResponse(data=ExchangeOut.model_validate(exchange))


@router.delete("/exchanges/{exchange_id}", response_model=ApiResponse[bool])
async def delete_exchange(exchange_id: str, db: AsyncSession = Depends(get_db)):
    exchange = await db.get(Exchange, exchange_id)
    if not exchange:
        raise HTTPException(status_code=404, detail="Exchange not found")
    await db.delete(exchange)
    return ApiResponse(data=True)
