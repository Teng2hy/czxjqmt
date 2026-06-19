"""Order execution engine — state machine + submission.

Order lifecycle:
  pending → submitted → partial → filled
                     ↘ canceled
  pending → rejected
  submitted/partial → error

All state transitions are validated. Only forward transitions are allowed.
"""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Literal

# Valid order statuses
OrderStatus = Literal[
    "pending", "submitted", "partial", "filled", "canceled", "rejected", "error"
]

# Valid transitions: current_status → set of allowed next statuses
_VALID_TRANSITIONS: dict[str, set[str]] = {
    "pending": {"submitted", "rejected", "canceled"},
    "submitted": {"partial", "filled", "canceled", "error"},
    "partial": {"filled", "canceled", "error"},
    "filled": set(),      # terminal
    "canceled": set(),    # terminal
    "rejected": set(),    # terminal
    "error": set(),       # terminal
}


def can_transition(current: str, target: str) -> bool:
    """Check whether a transition from current to target status is valid."""
    return target in _VALID_TRANSITIONS.get(current, set())


def transition(current: str, target: str) -> str:
    """Attempt a state transition. Returns the new status or raises ValueError."""
    if not can_transition(current, target):
        raise ValueError(f"Invalid order state transition: {current} → {target}")
    return target


def is_terminal(status: str) -> bool:
    """Check if the status is terminal (no further transitions possible)."""
    return len(_VALID_TRANSITIONS.get(status, set())) == 0
