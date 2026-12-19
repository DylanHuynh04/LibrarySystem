"""Pure Lab 2 E-book licensing rules (24/7 real-time hours, no holidays, no fines)."""
from datetime import datetime, timedelta

from backend.src.domain.entities import PolicyConfig
from backend.src.domain.enums import Role


def get_ebook_loan_limits(user_role: str, cfg: PolicyConfig) -> tuple[int, int, int]:
    """Return (loan_days, max_concurrent_loans, max_renewals) for STUDENT or LECTURER."""
    if user_role == Role.LECTURER.value:
        return (
            cfg.ebook_lecturer_loan_days,
            cfg.ebook_lecturer_max_loans,
            cfg.ebook_lecturer_max_renewals,
        )
    return (
        cfg.ebook_student_loan_days,
        cfg.ebook_student_max_loans,
        cfg.ebook_student_max_renewals,
    )


def compute_ebook_due_at(start_at: datetime, user_role: str, cfg: PolicyConfig) -> datetime:
    days, _, _ = get_ebook_loan_limits(user_role, cfg)
    return start_at + timedelta(days=days)


def compute_ebook_hold_expires_at(ready_at: datetime, cfg: PolicyConfig) -> datetime:
    return ready_at + timedelta(hours=cfg.ebook_hold_hours)
