"""Kline schemas."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class KlineOut(BaseModel):
    id: int
    exchange_slug: str
    symbol: str
    timeframe: str
    open_time: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float

    model_config = {"from_attributes": True}
