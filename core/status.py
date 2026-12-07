"""Shipment status lifecycle rules and stack-based status history."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Set


class ShipmentStatus:
    """Allowed shipment status constants."""

    PLACED = "Placed"
    QUEUED = "Queued"
    PICKED = "Picked"
    PACKED = "Packed"
    SHIPPED = "Shipped"
    IN_TRANSIT = "In Transit"
    DELIVERED = "Delivered"
    DELAYED = "Delayed"
    CANCELLED = "Cancelled"

    ALL: tuple[str, ...] = (
        PLACED,
        QUEUED,
        PICKED,
        PACKED,
        SHIPPED,
        IN_TRANSIT,
        DELIVERED,
        DELAYED,
        CANCELLED,
    )

    TERMINAL: frozenset[str] = frozenset({DELIVERED, CANCELLED})


ALLOWED_TRANSITIONS: Dict[str, Set[str]] = {
    ShipmentStatus.PLACED: {ShipmentStatus.QUEUED, ShipmentStatus.CANCELLED},
    ShipmentStatus.QUEUED: {ShipmentStatus.PICKED, ShipmentStatus.DELAYED, ShipmentStatus.CANCELLED},
    ShipmentStatus.PICKED: {ShipmentStatus.PACKED, ShipmentStatus.DELAYED, ShipmentStatus.CANCELLED},
    ShipmentStatus.PACKED: {ShipmentStatus.SHIPPED, ShipmentStatus.DELAYED, ShipmentStatus.CANCELLED},
    ShipmentStatus.SHIPPED: {
        ShipmentStatus.IN_TRANSIT,
        ShipmentStatus.DELAYED,
        ShipmentStatus.DELIVERED,
    },
    ShipmentStatus.IN_TRANSIT: {ShipmentStatus.DELIVERED, ShipmentStatus.DELAYED},
    ShipmentStatus.DELAYED: {
        ShipmentStatus.QUEUED,
        ShipmentStatus.PICKED,
        ShipmentStatus.PACKED,
        ShipmentStatus.SHIPPED,
        ShipmentStatus.IN_TRANSIT,
        ShipmentStatus.DELIVERED,
        ShipmentStatus.CANCELLED,
    },
    ShipmentStatus.DELIVERED: set(),
    ShipmentStatus.CANCELLED: set(),
}


class InvalidStatusTransitionError(ValueError):
    """Raised when attempting an illegal shipment status transition."""

    def __init__(self, current_status: str, next_status: str, reason: str = "") -> None:
        self.current_status = current_status
        self.next_status = next_status
        allowed = sorted(ALLOWED_TRANSITIONS.get(current_status, set()))
        detail = reason or (
            f"Allowed next statuses from '{current_status}': {', '.join(allowed) if allowed else 'None (terminal state)'}."
        )
        super().__init__(f"Cannot transition shipment from '{current_status}' to '{next_status}'. {detail}")


def validate_status_transition(current_status: str, next_status: str) -> None:
    """Validate whether transitioning from current_status to next_status is permitted."""
    if next_status not in ShipmentStatus.ALL:
        raise InvalidStatusTransitionError(
            current_status,
            next_status,
            f"'{next_status}' is not a recognized shipment status.",
        )
    if current_status == next_status:
        raise InvalidStatusTransitionError(
            current_status,
            next_status,
            "Shipment is already in that status.",
        )
    allowed = ALLOWED_TRANSITIONS.get(current_status)
    if allowed is None or next_status not in allowed:
        raise InvalidStatusTransitionError(current_status, next_status)


@dataclass(frozen=True)
class StatusEntry:
    """Single status transition record stored in a shipment's history stack."""

    status: str
    changed_at: datetime
    note: str = ""
    location: str = ""


class StatusHistoryStack:
    """LIFO stack (backed by Python list) storing a shipment's status history."""

    def __init__(self, initial_entries: Optional[List[StatusEntry]] = None) -> None:
        self._stack: List[StatusEntry] = list(initial_entries) if initial_entries else []

    def push(self, entry: StatusEntry) -> None:
        """Push a new status entry onto the top of the stack."""
        self._stack.append(entry)

    def peek(self) -> Optional[StatusEntry]:
        """Return the latest status entry without removing it."""
        return self._stack[-1] if self._stack else None

    def pop(self) -> StatusEntry:
        """Pop and return the most recent status entry."""
        if not self._stack:
            raise IndexError("Cannot pop from an empty StatusHistoryStack.")
        return self._stack.pop()

    def to_list(self) -> List[StatusEntry]:
        """Return entries from oldest to newest (bottom to top)."""
        return list(self._stack)

    def reversed_list(self) -> List[StatusEntry]:
        """Return entries from newest to oldest (top to bottom)."""
        return list(reversed(self._stack))

    def __len__(self) -> int:
        return len(self._stack)
