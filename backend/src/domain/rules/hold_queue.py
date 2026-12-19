"""Pure FIFO / CR-2 Lecturer Priority hold queue ordering rule."""
from typing import Sequence, TypeVar

from backend.src.domain.enums import HoldStatus, Role

T = TypeVar("T")


def sort_hold_queue(
    items: Sequence[T],
    *,
    priority_enabled: bool,
    status_of,
    role_of,
    created_at_of,
    ready_at_of,
    id_of,
) -> list[T]:
    """
    Order reservations cleanly:
    - READY_FOR_PICKUP always stays at the front (never displaced by CR-2).
    - Waiting items: if priority_enabled, LECTURER ahead of STUDENT, FIFO within each group.
    """
    def _key(item: T):
        if status_of(item) == HoldStatus.READY_FOR_PICKUP.value:
            return (0, 0, ready_at_of(item) or created_at_of(item), id_of(item))
        rank = 0 if (priority_enabled and role_of(item) == Role.LECTURER.value) else 1
        return (1, rank, created_at_of(item), id_of(item))

    return sorted(items, key=_key)
