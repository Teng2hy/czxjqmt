"""Order state machine — validates legal state transitions."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class StateTransition:
    from_state: str
    to_state: str


# Legal transitions
LEGAL_TRANSITIONS: list[StateTransition] = [
    StateTransition("pending", "submitted"),
    StateTransition("pending", "canceled"),
    StateTransition("pending", "rejected"),
    StateTransition("submitted", "partial"),
    StateTransition("submitted", "filled"),
    StateTransition("submitted", "canceled"),
    StateTransition("submitted", "error"),
    StateTransition("partial", "filled"),
    StateTransition("partial", "canceled"),
    StateTransition("partial", "error"),
]

TRANSITION_MAP: dict[str, set[str]] = {}
for t in LEGAL_TRANSITIONS:
    TRANSITION_MAP.setdefault(t.from_state, set()).add(t.to_state)


def can_transition(from_state: str, to_state: str) -> bool:
    """Check if a state transition is legal."""
    allowed = TRANSITION_MAP.get(from_state, set())
    return to_state in allowed


def validate_transition(from_state: str, to_state: str) -> None:
    """Validate a transition, raise ValueError if illegal."""
    if not can_transition(from_state, to_state):
        raise ValueError(f"Illegal order state transition: {from_state} → {to_state}")


def get_allowed_transitions(from_state: str) -> list[str]:
    """Get all states reachable from the given state."""
    return sorted(TRANSITION_MAP.get(from_state, set()))
