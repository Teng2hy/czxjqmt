"""Strategy version management schemas."""
from datetime import datetime
from pydantic import BaseModel, Field
from typing import Any


class StrategyVersionCreate(BaseModel):
    params_json: dict[str, Any] | None = None
    code: str | None = None
    version_tag: str | None = None
    change_note: str | None = None
    change_log: str | None = None


class StrategyVersionOut(BaseModel):
    id: str
    strategy_id: str
    version: int
    version_tag: str | None = None
    params_json: dict[str, Any] | None = None
    code: str | None = None
    change_note: str | None = None
    change_log: str | None = None
    status: str = "draft"
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


class StrategyVersionPublish(BaseModel):
    version: int | None = Field(None, description="Version number to publish, or latest draft if omitted")
    change_note: str | None = None


class StrategyVersionCompare(BaseModel):
    from_version: int
    to_version: int


class StrategyRunControl(BaseModel):
    run_mode: str = Field(..., description="backtest / paper / testnet / live")
    confirm: bool = Field(False, description="Required for live mode")
