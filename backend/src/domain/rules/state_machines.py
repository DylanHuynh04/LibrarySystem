"""Pure Copy and ILL state machines enforcing valid lifecycle transitions."""
from typing import Dict, List

from backend.src.domain.enums import CopyStatus, ILLStatus

ALLOWED_COPY_TRANSITIONS: Dict[str, List[str]] = {
    CopyStatus.AVAILABLE.value: [
        CopyStatus.HELD.value,
        CopyStatus.ON_LOAN.value,
        CopyStatus.IN_TRANSIT.value,
        CopyStatus.LOST.value,
    ],
    CopyStatus.HELD.value: [CopyStatus.ON_LOAN.value, CopyStatus.AVAILABLE.value],
    CopyStatus.ON_LOAN.value: [
        CopyStatus.AVAILABLE.value,
        CopyStatus.HELD.value,
        CopyStatus.IN_TRANSIT.value,
    ],
    CopyStatus.IN_TRANSIT.value: [CopyStatus.AVAILABLE.value, CopyStatus.HELD.value],
    CopyStatus.LOST.value: [],
}

ILL_TRANSITIONS: Dict[str, List[str]] = {
    ILLStatus.SUBMITTED.value: [ILLStatus.APPROVED.value, ILLStatus.REJECTED.value],
    ILLStatus.APPROVED.value: [ILLStatus.IN_TRANSIT.value, ILLStatus.REJECTED.value],
    ILLStatus.IN_TRANSIT.value: [ILLStatus.RECEIVED_AT_BRANCH.value],
    ILLStatus.RECEIVED_AT_BRANCH.value: [ILLStatus.LOANED.value],
    ILLStatus.LOANED.value: [ILLStatus.RETURNED.value],
    ILLStatus.RETURNED.value: [ILLStatus.SENT_BACK.value],
    ILLStatus.SENT_BACK.value: [],
    ILLStatus.REJECTED.value: [],
}


def can_mark_lost(status: str) -> bool:
    return status == CopyStatus.AVAILABLE.value


def can_transition_ill(current: str, target: str) -> bool:
    return target in ILL_TRANSITIONS.get(current, [])
