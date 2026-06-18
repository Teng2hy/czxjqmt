"""Exchange schemas."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class ExchangeCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    slug: str = Field(..., min_length=1, max_length=50)
    config: dict | None = None


class ExchangeOut(BaseModel):
    id: str
    name: str
    slug: str
    is_active: bool
    config: dict | None
    created_at: datetime
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}
