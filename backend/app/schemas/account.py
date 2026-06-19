"""Account & ApiKey schemas."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class AccountCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    exchange_id: str
    mode: str = Field(default="testnet", pattern="^(testnet|live)$")
    api_key: str = Field(..., min_length=8)
    api_secret: str = Field(..., min_length=8)


class AccountOut(BaseModel):
    id: str
    name: str
    exchange_id: str
    mode: str
    is_active: bool
    balance_json: dict | None = None
    api_key_mask: str | None = None
    created_at: datetime
    updated_at: datetime | None = None
    exchange_name: str | None = None
    exchange_slug: str | None = None

    model_config = {"from_attributes": True}


class ApiKeyOut(BaseModel):
    id: str
    account_id: str
    key_mask: str
    is_valid: bool
    created_at: datetime

    model_config = {"from_attributes": True}
