"""Shared runtime dependencies, policy snapshot helpers, audit logging, and serializers."""
import json
from datetime import date
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from backend.src.adapters.outbound.ai import (
    LocalHybridSearchAdapter,
    PoLPReadOnlyAIAssistantAdapter,
)
from backend.src.adapters.outbound.auth import LocalAndOIDCAuthAdapter
from backend.src.adapters.outbound.cache import InMemoryRateLimiterAdapter
from backend.src.adapters.outbound.clock import default_clock
from backend.src.adapters.outbound.partner import ABCPartnerAdapter
from backend.src.adapters.outbound.persistence.models import (
    AuditLogModel,
    BranchModel,
    CopyModel,
    HolidayModel,
    PolicyModel,
    UserModel,
)
from backend.src.adapters.outbound.storage import LocalObjectStorageAdapter
from backend.src.domain.entities import PolicyConfig

# Shared composition-root adapter instances
auth_adapter = LocalAndOIDCAuthAdapter()
rate_limiter = InMemoryRateLimiterAdapter()
storage_adapter = LocalObjectStorageAdapter()
partner_adapter = ABCPartnerAdapter()
search_adapter = LocalHybridSearchAdapter()
llm_adapter = PoLPReadOnlyAIAssistantAdapter()
clock = default_clock

DEFAULT_POLICIES: Dict[str, tuple[str, str, str]] = {
    "student_loan_months": ("1", "Thời hạn mượn của Sinh viên (tháng)", "Student loan duration (months)"),
    "student_max_books": ("4", "Số sách giấy tối đa Sinh viên mượn cùng lúc", "Student max concurrent print loans"),
    "student_max_renewals": ("0", "Số lần gia hạn tối đa của Sinh viên", "Student max renewals"),
    "student_fine_per_day": ("2000", "Tiền phạt trễ hạn của Sinh viên (VND/ngày/cuốn)", "Student overdue fine (VND/open day/copy)"),
    "student_fine_cap": ("200000", "Mức trần tiền phạt của Sinh viên (VND/cuốn)", "Student fine cap (VND/copy)"),
    "student_deduct_points": ("5", "Số điểm rèn luyện trừ khi SV trả trễ", "Student conduct points deducted when overdue"),
    "lecturer_loan_months": ("4", "Thời hạn mượn của Giảng viên (tháng / 1 học kỳ)", "Lecturer loan duration (months / semester)"),
    "lecturer_max_books": ("20", "Số sách giấy tối đa Giảng viên mượn cùng lúc", "Lecturer max concurrent print loans"),
    "lecturer_max_renewals": ("1", "Số lần gia hạn tối đa của Giảng viên", "Lecturer max renewals"),
    "lecturer_fine_per_day": ("0", "Tiền phạt trễ hạn của Giảng viên (VND/ngày)", "Lecturer overdue fine (VND/day)"),
    "lecturer_fine_cap": ("0", "Mức trần tiền phạt của Giảng viên (VND)", "Lecturer fine cap (VND)"),
    "lecturer_deduct_points": ("5", "Số điểm thi đua trừ khi GV trả trễ", "Lecturer merit points deducted when overdue"),
    "hold_expiry_days": ("3", "Số ngày giữ sách khi sẵn sàng nhận", "Hold pickup expiry (days)"),
    "lecturer_priority_enabled": ("false", "CR-2: Bật/tắt ưu tiên Giảng viên trong hàng đợi giữ chỗ", "CR-2: Enable lecturer priority in hold queue"),
    "ebook_student_loan_days": ("7", "Lab 2: Thời hạn mượn e-book của SV (ngày, 24/7)", "Lab 2: Student e-book loan duration (days, 24/7)"),
    "ebook_student_max_loans": ("3", "Lab 2: Số e-book SV mượn đồng thời", "Lab 2: Student max concurrent e-books"),
    "ebook_student_max_renewals": ("1", "Lab 2: Số lần gia hạn e-book của SV", "Lab 2: Student max e-book renewals"),
    "ebook_lecturer_loan_days": ("14", "Lab 2: Thời hạn mượn e-book của GV (ngày, 24/7)", "Lab 2: Lecturer e-book loan duration (days, 24/7)"),
    "ebook_lecturer_max_loans": ("10", "Lab 2: Số e-book GV mượn đồng thời", "Lab 2: Lecturer max concurrent e-books"),
    "ebook_lecturer_max_renewals": ("2", "Lab 2: Số lần gia hạn e-book của GV", "Lab 2: Lecturer max e-book renewals"),
    "ebook_hold_hours": ("24", "Lab 2: Thời gian giữ license cho đầu hàng đợi e-book (giờ)", "Lab 2: E-book hold window (hours)"),
}


def log_audit(
    db: Session,
    actor_code: str,
    action: str,
    entity_type: str,
    entity_id: Any,
    before_state: Optional[Dict[str, Any]] = None,
    after_state: Optional[Dict[str, Any]] = None,
    note: Optional[str] = None,
) -> None:
    db.add(
        AuditLogModel(
            actor_code=actor_code,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            before_state=json.dumps(before_state, ensure_ascii=False) if before_state is not None else None,
            after_state=json.dumps(after_state, ensure_ascii=False) if after_state is not None else None,
            note=note,
            created_at=clock.now(),
        )
    )


def get_policy_config(db: Session) -> PolicyConfig:
    rows = {p.key: p.value for p in db.query(PolicyModel).all()}

    def _int(key: str) -> int:
        return int(rows.get(key, DEFAULT_POLICIES[key][0]))

    def _bool(key: str) -> bool:
        return rows.get(key, DEFAULT_POLICIES[key][0]).strip().lower() in ("true", "1", "yes", "on")

    return PolicyConfig(
        student_loan_months=_int("student_loan_months"),
        student_max_books=_int("student_max_books"),
        student_max_renewals=_int("student_max_renewals"),
        student_fine_per_day=_int("student_fine_per_day"),
        student_fine_cap=_int("student_fine_cap"),
        student_deduct_points=_int("student_deduct_points"),
        lecturer_loan_months=_int("lecturer_loan_months"),
        lecturer_max_books=_int("lecturer_max_books"),
        lecturer_max_renewals=_int("lecturer_max_renewals"),
        lecturer_fine_per_day=_int("lecturer_fine_per_day"),
        lecturer_fine_cap=_int("lecturer_fine_cap"),
        lecturer_deduct_points=_int("lecturer_deduct_points"),
        hold_expiry_days=_int("hold_expiry_days"),
        lecturer_priority_enabled=_bool("lecturer_priority_enabled"),
        ebook_student_loan_days=_int("ebook_student_loan_days"),
        ebook_student_max_loans=_int("ebook_student_max_loans"),
        ebook_student_max_renewals=_int("ebook_student_max_renewals"),
        ebook_lecturer_loan_days=_int("ebook_lecturer_loan_days"),
        ebook_lecturer_max_loans=_int("ebook_lecturer_max_loans"),
        ebook_lecturer_max_renewals=_int("ebook_lecturer_max_renewals"),
        ebook_hold_hours=_int("ebook_hold_hours"),
    )


def branch_is_closed_fn(db: Session, branch_code: str):
    holidays = {
        r[0]
        for r in db.query(HolidayModel.holiday_date).filter(HolidayModel.branch_code == branch_code).all()
    }
    branch = db.query(BranchModel).filter(BranchModel.code == branch_code).first()
    closed_weekday = branch.closed_weekday if branch else None

    def _is_closed(d: date) -> bool:
        if d in holidays:
            return True
        if closed_weekday is not None and d.weekday() == closed_weekday:
            return True
        return False

    return _is_closed


def mask_email(email: Optional[str]) -> Optional[str]:
    if not email or "@" not in email:
        return None
    local, domain = email.split("@", 1)
    prefix = local[:2] if len(local) > 2 else local[:1]
    return f"{prefix}***@{domain}"


def mask_phone(phone: Optional[str]) -> Optional[str]:
    if not phone:
        return None
    digits = phone.strip()
    if len(digits) <= 4:
        return "****"
    return f"***{digits[-4:]}"


def serialize_user(user: UserModel, mask_pii: bool = False) -> Dict[str, Any]:
    return {
        "id": user.id,
        "user_code": user.user_code,
        "full_name": user.full_name,
        "email": mask_email(user.email) if mask_pii else user.email,
        "phone": mask_phone(user.phone) if mask_pii else user.phone,
        "role": user.role,
        "branch_code": user.branch_code,
        "preferred_language": user.preferred_language,
        "is_active": user.is_active,
    }


def serialize_copy(c: CopyModel) -> Dict[str, Any]:
    return {
        "id": c.id,
        "barcode": c.barcode,
        "book_id": c.book_id,
        "branch_code": c.branch_code,
        "status": c.status,
        "shelf_location": c.shelf_location,
        "book_title": c.book.title if c.book else None,
        "book_author": c.book.author if c.book else None,
        "isbn": c.book.isbn if c.book else None,
    }
