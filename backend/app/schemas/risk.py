"""Risk schemas."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class RiskRuleCreate(BaseModel):
    level: str = Field(..., pattern="^(account|exchange|strategy|symbol|order)$")
    target_id: str | None = None
    rule_type: str = Field(..., min_length=1)
    threshold: float
    action: str = Field(..., pattern="^(reject|warn|throttle)$")


class RiskRuleOut(BaseModel):
    id: str
    level: str
    target_id: str | None = None
    rule_type: str
    threshold: float
    action: str
    is_active: bool
    created_at: datetime
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class RiskEventOut(BaseModel):
    id: str
    rule_id: str | None = None
    level: str
    severity: str
    message: str
    context: str | None = None
    resolved: bool
    created_at: datetime

    model_config = {"from_attributes": True}
