"""Strategy schemas."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class StrategyCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: str | None = None
    type: str = Field(..., pattern="^(grid|macd|bollinger|rsi|ma_cross|custom)$")
    params_json: dict | None = None
    code: str | None = None
    account_id: str | None = None


class StrategyUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    params_json: dict | None = None
    code: str | None = None
    status: str | None = Field(None, pattern="^(draft|active|paused|stopped)$")
    is_active: bool | None = None
    account_id: str | None = None


class StrategyOut(BaseModel):
    id: str
    name: str
    description: str | None = None
    type: str
    version: int
    params_json: dict | None = None
    code: str | None = None
    is_active: bool
    status: str
    account_id: str | None = None
    created_at: datetime
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class StrategyVersionOut(BaseModel):
    id: str
    strategy_id: str
    version: int
    params_json: dict | None = None
    code: str | None = None
    change_note: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class StrategyTemplateOut(BaseModel):
    type: str
    name: str
    description: str
    default_params: dict
    param_schema: list[dict]
