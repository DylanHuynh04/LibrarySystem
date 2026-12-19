"""Pure Request #2 fine calculation rule (zero framework dependencies)."""
from datetime import date
from typing import Callable, Set

from backend.src.domain.entities import FineCalculation, PolicyConfig
from backend.src.domain.enums import PointType, Role
from backend.src.domain.rules.due_date import count_open_days_between


def calculate_fine(
    user_role: str,
    due_date: date,
    return_date: date,
    closed_days: Set[date] | Callable[[date], bool],
    cfg: PolicyConfig,
) -> FineCalculation:
    point_type = PointType.REN_LUYEN.value if user_role == Role.STUDENT.value else PointType.THI_DUA.value
    if return_date <= due_date:
        return FineCalculation(0, 0, False, 0, point_type)

    is_closed = closed_days if callable(closed_days) else (lambda d: d in closed_days)
    late_days = count_open_days_between(due_date, return_date, is_closed)
    if late_days == 0:
        return FineCalculation(0, 0, False, 0, point_type)

    if user_role == Role.STUDENT.value:
        fine_vnd = min(cfg.student_fine_per_day * late_days, cfg.student_fine_cap)
        return FineCalculation(
            late_days=late_days,
            fine_vnd=fine_vnd,
            violation=True,
            deducted_points=cfg.student_deduct_points,
            point_type=PointType.REN_LUYEN.value,
        )

    return FineCalculation(
        late_days=late_days,
        fine_vnd=0,
        violation=True,
        deducted_points=cfg.lecturer_deduct_points,
        point_type=PointType.THI_DUA.value,
    )
