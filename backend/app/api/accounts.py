"""Accounts CRUD API with encrypted API key management."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.security import encrypt, mask
from app.db import get_db
from app.models import Account, ApiKey, Exchange
from app.schemas import ApiResponse, AccountCreate, AccountOut, ApiKeyOut

router = APIRouter()
settings = get_settings()


@router.get("/accounts", response_model=ApiResponse[list[AccountOut]])
async def list_accounts(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Account).order_by(Account.created_at.desc())
    )
    accounts = result.scalars().all()
    out = []
    for a in accounts:
        ao = AccountOut.model_validate(a)
        # Get exchange name
        ex = await db.get(Exchange, a.exchange_id)
        if ex:
            ao.exchange_name = ex.name
            ao.exchange_slug = ex.slug
        # Get API key mask
        key_result = await db.execute(
            select(ApiKey).where(ApiKey.account_id == a.id)
        )
        api_key_rec = key_result.scalars().first()
        if api_key_rec:
            ao.api_key_mask = api_key_rec.key_mask
        out.append(ao)
    return ApiResponse(data=out)


@router.post("/accounts", response_model=ApiResponse[AccountOut], status_code=201)
async def create_account(body: AccountCreate, db: AsyncSession = Depends(get_db)):
    # Verify exchange exists
    exchange = await db.get(Exchange, body.exchange_id)
    if not exchange:
        raise HTTPException(status_code=400, detail="Exchange not found. Create the exchange first.")

    account = Account(
        name=body.name,
        exchange_id=body.exchange_id,
        mode=body.mode,
    )
    db.add(account)
    await db.flush()

    # Encrypt and store API key
    enc_key = encrypt(body.api_key, settings.encryption_key)
    enc_secret = encrypt(body.api_secret, settings.encryption_key)
    api_key = ApiKey(
        account_id=account.id,
        encrypted_key=enc_key,
        encrypted_secret=enc_secret,
        key_mask=mask(body.api_key),
    )
    db.add(api_key)
    await db.flush()
    await db.refresh(account)

    out = AccountOut.model_validate(account)
    out.exchange_name = exchange.name
    out.exchange_slug = exchange.slug
    out.api_key_mask = api_key.key_mask
    return ApiResponse(data=out)


@router.get("/accounts/{account_id}/keys", response_model=ApiResponse[list[ApiKeyOut]])
async def list_api_keys(account_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ApiKey).where(ApiKey.account_id == account_id))
    keys = result.scalars().all()
    return ApiResponse(data=[ApiKeyOut.model_validate(k) for k in keys])


@router.delete("/accounts/{account_id}", response_model=ApiResponse[bool])
async def delete_account(account_id: str, db: AsyncSession = Depends(get_db)):
    account = await db.get(Account, account_id)
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    await db.delete(account)
    return ApiResponse(data=True)
