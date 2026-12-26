"""System Administration, Policy Configuration, Holidays & AuditLog use cases."""
from datetime import date
import re
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.src.adapters.outbound.persistence.models import (
    AuditLogModel,
    BranchModel,
    HolidayModel,
    NotificationPreferenceModel,
    PartnerLibraryModel,
    PolicyModel,
    UserModel,
)
from backend.src.application.use_cases.catalog import list_partners
from backend.src.application.use_cases.common import auth_adapter, clock, log_audit, serialize_user
from backend.src.bootstrap.config import AUTH_MODE
from backend.src.domain.enums import PartnerStatus, Role
from backend.src.domain.exceptions import DomainError

_ADMIN_USER_CODE_RE = re.compile(r"^[A-Z0-9]{3,20}$")


def get_admin_settings(db: Session, actor: UserModel) -> Dict[str, Any]:
    if actor.role != Role.ADMIN.value:
        raise DomainError("FORBIDDEN", "Chỉ Admin mới được truy cập cấu hình hệ thống.", 403, "Admin access required.")
    policies = db.query(PolicyModel).order_by(PolicyModel.id).all()
    holidays = db.query(HolidayModel).order_by(HolidayModel.holiday_date.asc()).all()
    partners = list_partners(db)
    users = db.query(UserModel).order_by(UserModel.role, UserModel.user_code).all()
    return {
        "auth_mode": AUTH_MODE,
        "policies": [
            {
                "key": p.key,
                "value": p.value,
                "description": p.description,
                "description_en": p.description_en or p.description,
                "updated_at": p.updated_at.isoformat(),
            }
            for p in policies
        ],
        "holidays": [
            {
                "id": h.id,
                "branch_code": h.branch_code,
                "holiday_date": h.holiday_date.isoformat(),
                "reason": h.reason,
            }
            for h in holidays
        ],
        "partners": partners,
        "users": [serialize_user(u, mask_pii=True) for u in users],
    }


def update_policy(db: Session, actor: UserModel, key: str, value: str) -> Dict[str, Any]:
    if actor.role != Role.ADMIN.value:
        raise DomainError("FORBIDDEN", "Chỉ Admin mới được sửa chính sách.", 403, "Admin access required.")
    pol = db.query(PolicyModel).filter(PolicyModel.key == key).first()
    if not pol:
        raise DomainError("POLICY_NOT_FOUND", f"Không tìm thấy khóa chính sách {key}.", 404, f"Policy key '{key}' not found.")
    clean = value.strip()
    if key == "lecturer_priority_enabled":
        if clean.lower() not in ("true", "false", "1", "0"):
            raise DomainError("INVALID_POLICY_VALUE", "Giá trị phải là true hoặc false.", 400, "Value must be true or false.")
        clean = "true" if clean.lower() in ("true", "1") else "false"
    else:
        if not clean.isdigit() or int(clean) < 0:
            raise DomainError("INVALID_POLICY_VALUE", "Giá trị phải là số nguyên không âm.", 400, "Value must be a non-negative integer.")
    before = {"value": pol.value}
    pol.value = clean
    pol.updated_at = clock.now()
    log_audit(db, actor.user_code, "UPDATE_POLICY", "Policy", key, before, {"value": clean})
    db.commit()
    return {"key": pol.key, "value": pol.value}


def add_holiday(db: Session, actor: UserModel, branch_code: str, holiday_date: date, reason: str) -> Dict[str, Any]:
    if actor.role != Role.ADMIN.value:
        raise DomainError("FORBIDDEN", "Chỉ Admin mới được thêm ngày nghỉ.", 403, "Admin access required.")
    if not db.query(BranchModel).filter(BranchModel.code == branch_code).first():
        raise DomainError("BRANCH_NOT_FOUND", "Chi nhánh không tồn tại.", 404, "Branch not found.")
    if db.query(HolidayModel).filter(HolidayModel.branch_code == branch_code, HolidayModel.holiday_date == holiday_date).first():
        raise DomainError("HOLIDAY_EXISTS", "Ngày nghỉ đã tồn tại cho chi nhánh.", 409, "Holiday already exists for this branch.")
    h = HolidayModel(branch_code=branch_code, holiday_date=holiday_date, reason=reason.strip())
    db.add(h)
    db.flush()
    log_audit(db, actor.user_code, "ADD_HOLIDAY", "Holiday", f"{branch_code}:{holiday_date.isoformat()}", after_state={"reason": h.reason})
    db.commit()
    return {"id": h.id, "branch_code": h.branch_code, "holiday_date": h.holiday_date.isoformat(), "reason": h.reason}


def delete_holiday(db: Session, actor: UserModel, holiday_id: int) -> None:
    if actor.role != Role.ADMIN.value:
        raise DomainError("FORBIDDEN", "Chỉ Admin mới được xóa ngày nghỉ.", 403, "Admin access required.")
    h = db.query(HolidayModel).filter(HolidayModel.id == holiday_id).first()
    if not h:
        raise DomainError("HOLIDAY_NOT_FOUND", "Không tìm thấy ngày nghỉ.", 404, "Holiday not found.")
    db.delete(h)
    log_audit(db, actor.user_code, "DELETE_HOLIDAY", "Holiday", holiday_id, before_state={"branch": h.branch_code, "date": h.holiday_date.isoformat()})
    db.commit()


def toggle_partner_status(db: Session, actor: UserModel, partner_code: str, new_status: str) -> Dict[str, Any]:
    if actor.role != Role.ADMIN.value:
        raise DomainError("FORBIDDEN", "Chỉ Admin mới được đổi trạng thái đối tác.", 403, "Admin access required.")
    if new_status not in (PartnerStatus.ACTIVE.value, PartnerStatus.PAUSED.value):
        raise DomainError("INVALID_STATUS", "Trạng thái không hợp lệ.", 400, "Invalid partner status.")
    p = db.query(PartnerLibraryModel).filter(PartnerLibraryModel.code == partner_code).first()
    if not p:
        raise DomainError("PARTNER_NOT_FOUND", "Không tìm thấy đối tác.", 404, "Partner not found.")
    before = {"status": p.status}
    p.status = new_status
    log_audit(db, actor.user_code, "PARTNER_STATUS_CHANGE", "PartnerLibrary", p.code, before, {"status": new_status})
    db.commit()
    return {"code": p.code, "status": p.status}


def create_user_by_admin(
    db: Session,
    actor: UserModel,
    user_code: str,
    full_name: str,
    email: str,
    password: str,
    role: str,
    branch_code: Optional[str] = None,
    phone: Optional[str] = None,
) -> Dict[str, Any]:
    if actor.role != Role.ADMIN.value:
        raise DomainError("FORBIDDEN", "Chỉ Admin mới được tạo tài khoản hệ thống.", 403, "Admin access required.")
    code = (user_code or "").strip().upper()
    clean_name = (full_name or "").strip()
    clean_email = (email or "").strip().lower()
    clean_role = (role or "").strip().upper()
    clean_branch = (branch_code or "").strip().upper() or None

    if not _ADMIN_USER_CODE_RE.match(code):
        raise DomainError("INVALID_USER_CODE", "Mã tài khoản phải gồm 3-20 ký tự chữ in hoa hoặc số.", 400, "User code must be 3-20 uppercase letters or digits.")
    if len(clean_name) < 2:
        raise DomainError("INVALID_FULL_NAME", "Họ và tên phải có ít nhất 2 ký tự.", 400, "Full name must be at least 2 characters.")
    if "@" not in clean_email:
        raise DomainError("INVALID_EMAIL", "Địa chỉ email không hợp lệ.", 400, "Invalid email address.")
    valid_roles = {r.value for r in Role}
    if clean_role not in valid_roles:
        raise DomainError("INVALID_ROLE", "Vai trò không hợp lệ.", 400, "Invalid role.")
    if clean_role == Role.LIBRARIAN.value:
        if not clean_branch or not db.query(BranchModel).filter(BranchModel.code == clean_branch).first():
            raise DomainError("BRANCH_REQUIRED", "Tài khoản Thủ thư bắt buộc gán chi nhánh hợp lệ.", 400, "Librarian accounts require a valid branch.")
    else:
        clean_branch = None
    if not password or len(password) < 6:
        raise DomainError("AUTH_PASSWORD_TOO_SHORT", "Mật khẩu phải có ít nhất 6 ký tự.", 400, "Password must be at least 6 characters.")
    if db.query(UserModel).filter(UserModel.user_code == code).first():
        raise DomainError("USER_CODE_EXISTS", f"Mã tài khoản {code} đã tồn tại.", 409, f"User code {code} already exists.")
    if db.query(UserModel).filter(UserModel.email == clean_email).first():
        raise DomainError("EMAIL_EXISTS", "Email này đã tồn tại trong hệ thống.", 409, "Email already exists.")

    user = UserModel(
        user_code=code,
        full_name=clean_name,
        email=clean_email,
        phone=(phone or "").strip() or None,
        password_hash=auth_adapter.hash_password(password),
        role=clean_role,
        branch_code=clean_branch,
        is_active=True,
    )
    db.add(user)
    db.flush()
    db.add(
        NotificationPreferenceModel(
            user_code=code,
            in_app_enabled=True,
            email_enabled=True,
            sms_enabled=False,
            remind_due_days_before=3,
        )
    )
    log_audit(
        db,
        actor.user_code,
        "ADMIN_CREATE_USER",
        "User",
        user.user_code,
        after_state={"role": user.role, "branch_code": user.branch_code},
    )
    db.commit()
    db.refresh(user)
    return serialize_user(user, mask_pii=True)


def list_audit_logs(db: Session, actor: UserModel, action: str = "", actor_code: str = "", limit: int = 100) -> List[Dict[str, Any]]:
    if actor.role != Role.ADMIN.value:
        raise DomainError("FORBIDDEN", "Chỉ Admin mới được xem AuditLog.", 403, "Admin access required.")
    q = db.query(AuditLogModel).order_by(AuditLogModel.created_at.desc())
    if action:
        q = q.filter(AuditLogModel.action == action)
    if actor_code:
        q = q.filter(AuditLogModel.actor_code == actor_code.strip().upper())
    rows = q.limit(limit).all()
    return [
        {
            "id": r.id,
            "actor_code": r.actor_code,
            "action": r.action,
            "entity_type": r.entity_type,
            "entity_id": r.entity_id,
            "before_state": r.before_state,
            "after_state": r.after_state,
            "note": r.note,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]

