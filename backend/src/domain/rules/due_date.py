"""Pure date arithmetic and due-date adjustment rules (Request #2)."""
import calendar
from datetime import date, timedelta
from typing import Callable


def add_months(start_date: date, months: int) -> date:
    month_index = start_date.month - 1 + months
    year = start_date.year + month_index // 12
    month = month_index % 12 + 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(start_date.day, last_day))


def shift_to_next_open_day(target_date: date, is_closed: Callable[[date], bool]) -> tuple[date, bool]:
    current = target_date
    shifted = False
    for _ in range(366):
        if not is_closed(current):
            return current, shifted
        current += timedelta(days=1)
        shifted = True
    return current, shifted


def count_open_days_between(
    due_date: date,
    return_date: date,
    is_closed: Callable[[date], bool],
) -> int:
    if return_date <= due_date:
        return 0
    open_days = 0
    current = due_date + timedelta(days=1)
    while current <= return_date:
        if not is_closed(current):
            open_days += 1
        current += timedelta(days=1)
    return open_days
