"""Kline schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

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


class FetchKlinesRequest(BaseModel):
    """Request body for triggering kline download."""
    symbol: str
    timeframe: Optional[str] = "1h"
    exchange_slug: Optional[str] = "gate"
    market_type: Optional[str] = "spot"
    start_time: Optional[str] = None
    end_time: Optional[str] = None
