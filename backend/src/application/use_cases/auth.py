"""Authentication, Registration & Dynamic QR Card use cases."""
import re
import secrets
from datetime import timedelta
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from backend.src.adapters.outbound.persistence.models import (
    NotificationPreferenceModel,
    RefreshTokenModel,
    UserModel,
)
from backend.src.application.use_cases.common import (
    auth_adapter,
    clock,
    log_audit,
    rate_limiter,
    serialize_user,
)
from backend.src.bootstrap.config import (
    LOGIN_LOCKOUT_SECONDS,
    LOGIN_MAX_ATTEMPTS,
    OIDC_ALLOWED_DOMAIN,
    SECRET_KEY,
)
from backend.src.domain.enums import Role
from backend.src.domain.exceptions import DomainError
from backend.src.domain.rules.security import generate_dynamic_qr_token, verify_dynamic_qr_token

_DUMMY_HASH = auth_adapter.hash_password("dummy-timing-guard-v2")
_USER_CODE_RE = re.compile(r"^[A-Z0-9]{3,20}$")
_SELF_REGISTER_ROLES = {Role.STUDENT.value, Role.LECTURER.value}


def register_user(
    db: Session,
    user_code: str,
    full_name: str,
    email: str,
    password: str,
    role: str = "STUDENT",
    phone: Optional[str] = None,
    client_ip: str = "unknown",
) -> Dict[str, Any]:
    code = (user_code or "").strip().upper()
    clean_name = (full_name or "").strip()
    clean_email = (email or "").strip().lower()
    clean_role = (role or "STUDENT").strip().upper()

    if not _USER_CODE_RE.match(code):
        raise DomainError(
            "INVALID_USER_CODE",
            "Mã tài khoản phải gồm 3-20 ký tự chữ in hoa hoặc số (VD: SV09, GV05).",
            400,
            "User code must be 3-20 uppercase letters or digits (e.g., SV09, GV05).",
        )
    if len(clean_name) < 2:
        raise DomainError(
            "INVALID_FULL_NAME",
            "Họ và tên phải có ít nhất 2 ký tự.",
            400,
            "Full name must be at least 2 characters.",
        )
    raw_domains = (OIDC_ALLOWED_DOMAIN or "ou.edu.vn,gmail.com").strip().lower()
    allowed_domains = [d.strip().lstrip("@") for d in raw_domains.split(",") if d.strip()]
    if not allowed_domains or allowed_domains == ["school.edu.vn"]:
        allowed_domains = ["ou.edu.vn", "gmail.com"]
    if "@" not in clean_email or not any(clean_email.endswith(f"@{d}") for d in allowed_domains):
        raise DomainError(
            "INVALID_UNIVERSITY_EMAIL",
            "Vui lòng sử dụng email liên kết với trường (@ou.edu.vn) hoặc Gmail bình thường (@gmail.com).",
            400,
            "Please use your university-linked email (@ou.edu.vn) or a regular Gmail address (@gmail.com).",
        )
    if clean_role not in _SELF_REGISTER_ROLES:
        raise DomainError(
            "FORBIDDEN_SELF_ROLE",
            "Tự đăng ký chỉ hỗ trợ vai trò Sinh viên (STUDENT) hoặc Giảng viên (LECTURER).",
            403,
            "Self-registration is restricted to STUDENT or LECTURER accounts.",
        )
    if not password or len(password) < 6:
        raise DomainError(
            "AUTH_PASSWORD_TOO_SHORT",
            "Mật khẩu phải có ít nhất 6 ký tự.",
            400,
            "Password must be at least 6 characters.",
        )
    if db.query(UserModel).filter(UserModel.user_code == code).first():
        raise DomainError(
            "USER_CODE_EXISTS",
            f"Mã tài khoản {code} đã tồn tại.",
            409,
            f"User code {code} already exists.",
        )
    if db.query(UserModel).filter(UserModel.email == clean_email).first():
        raise DomainError(
            "EMAIL_EXISTS",
            "Email trường này đã được liên kết với một tài khoản khác.",
            409,
            "This university email is already linked to another account.",
        )

    user = UserModel(
        user_code=code,
        full_name=clean_name,
        email=clean_email,
        phone=(phone or "").strip() or None,
        password_hash=auth_adapter.hash_password(password),
        role=clean_role,
        branch_code=None,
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
    access_token = auth_adapter.create_access_token(user.user_code, user.role, user.branch_code)
    raw_refresh, token_hash, ttl = auth_adapter.create_refresh_token(user.user_code)
    jti = raw_refresh.split(".", 1)[0]
    db.add(
        RefreshTokenModel(
            jti=jti,
            user_code=user.user_code,
            token_hash=token_hash,
            expires_at=clock.now() + timedelta(seconds=ttl),
            revoked=False,
        )
    )
    log_audit(
        db,
        user.user_code,
        "REGISTER_USER",
        "User",
        user.user_code,
        after_state={"role": user.role, "source": "university_email"},
        note=f"IP: {client_ip}",
    )
    db.commit()
    return {
        "access_token": access_token,
        "refresh_token": raw_refresh,
        "token_type": "bearer",
        "user": serialize_user(user),
    }


def login_user(db: Session, user_code: str, password: str, client_ip: str = "unknown") -> Dict[str, Any]:
    code = (user_code or "").strip().upper()
    if not code or not password:
        raise DomainError(
            "AUTH_MISSING_CREDENTIALS",
            "Vui lòng nhập đầy đủ mã đăng nhập và mật khẩu.",
            400,
            "Please enter both user code and password.",
        )

    lock_key = f"{code}:{client_ip}"
    if rate_limiter.is_locked(lock_key, LOGIN_MAX_ATTEMPTS, LOGIN_LOCKOUT_SECONDS):
        mins = max(1, LOGIN_LOCKOUT_SECONDS // 60)
        raise DomainError(
            "AUTH_LOCKED_OUT",
            f"Tài khoản tạm thời bị khóa {mins} phút do nhập sai nhiều lần.",
            429,
            f"Account temporarily locked for {mins} minutes due to repeated failed attempts.",
        )

    user = db.query(UserModel).filter(UserModel.user_code == code).first()
    stored_hash = user.password_hash if user else _DUMMY_HASH
    ok = auth_adapter.verify_password(password, stored_hash)

    if not user or not user.is_active or not ok:
        rate_limiter.record_failure(lock_key, LOGIN_LOCKOUT_SECONDS)
        log_audit(db, code, "LOGIN_FAILED", "User", code, note=f"IP: {client_ip}")
        db.commit()
        raise DomainError(
            "AUTH_INVALID_CREDENTIALS",
            "Mã đăng nhập hoặc mật khẩu không đúng.",
            401,
            "Invalid user code or password.",
        )

    rate_limiter.clear(lock_key)
    access_token = auth_adapter.create_access_token(user.user_code, user.role, user.branch_code)
    raw_refresh, token_hash, ttl = auth_adapter.create_refresh_token(user.user_code)
    jti = raw_refresh.split(".", 1)[0]
    db.add(
        RefreshTokenModel(
            jti=jti,
            user_code=user.user_code,
            token_hash=token_hash,
            expires_at=clock.now() + timedelta(seconds=ttl),
            revoked=False,
        )
    )
    log_audit(db, user.user_code, "LOGIN_SUCCESS", "User", user.user_code, note=f"IP: {client_ip}")
    db.commit()
    return {
        "access_token": access_token,
        "refresh_token": raw_refresh,
        "token_type": "bearer",
        "user": serialize_user(user),
    }


def refresh_session(db: Session, raw_refresh: str) -> Dict[str, Any]:
    if not raw_refresh or "." not in raw_refresh:
        raise DomainError("AUTH_INVALID_REFRESH", "Phiên làm mới không hợp lệ.", 401, "Invalid refresh token.")
    jti = raw_refresh.split(".", 1)[0]
    row = db.query(RefreshTokenModel).filter(RefreshTokenModel.jti == jti).first()
    if not row or row.revoked or row.expires_at < clock.now():
        raise DomainError("AUTH_REFRESH_EXPIRED", "Phiên đăng nhập đã hết hạn.", 401, "Refresh session expired.")
    if row.token_hash != auth_adapter.hash_refresh_token(raw_refresh):
        raise DomainError("AUTH_INVALID_REFRESH", "Phiên làm mới không hợp lệ.", 401, "Invalid refresh token.")

    user = db.query(UserModel).filter(UserModel.user_code == row.user_code, UserModel.is_active == True).first()
    if not user:
        raise DomainError("AUTH_USER_INACTIVE", "Tài khoản không khả dụng.", 401, "User account is inactive.")

    row.revoked = True
    new_raw, new_hash, ttl = auth_adapter.create_refresh_token(user.user_code)
    new_jti = new_raw.split(".", 1)[0]
    db.add(
        RefreshTokenModel(
            jti=new_jti,
            user_code=user.user_code,
            token_hash=new_hash,
            expires_at=clock.now() + timedelta(seconds=ttl),
            revoked=False,
        )
    )
    access_token = auth_adapter.create_access_token(user.user_code, user.role, user.branch_code)
    db.commit()
    return {"access_token": access_token, "refresh_token": new_raw, "user": serialize_user(user)}


def revoke_refresh_token(db: Session, raw_refresh: Optional[str], actor_code: Optional[str] = None) -> None:
    if raw_refresh and "." in raw_refresh:
        jti = raw_refresh.split(".", 1)[0]
        row = db.query(RefreshTokenModel).filter(RefreshTokenModel.jti == jti).first()
        if row:
            row.revoked = True
    if actor_code:
        log_audit(db, actor_code, "LOGOUT", "User", actor_code)
    db.commit()


def change_password(db: Session, user: UserModel, old_password: str, new_password: str) -> None:
    if not auth_adapter.verify_password(old_password or "", user.password_hash):
        raise DomainError("AUTH_OLD_PASSWORD_WRONG", "Mật khẩu hiện tại không đúng.", 400, "Current password is incorrect.")
    if not new_password or len(new_password) < 6:
        raise DomainError("AUTH_PASSWORD_TOO_SHORT", "Mật khẩu mới phải có ít nhất 6 ký tự.", 400, "New password must be at least 6 characters.")
    if new_password == old_password:
        raise DomainError("AUTH_PASSWORD_SAME", "Mật khẩu mới phải khác mật khẩu hiện tại.", 400, "New password must differ from current password.")
    user.password_hash = auth_adapter.hash_password(new_password)
    log_audit(db, user.user_code, "CHANGE_PASSWORD", "User", user.user_code)
    db.commit()


def get_dynamic_qr_card(user: UserModel) -> Dict[str, Any]:
    return generate_dynamic_qr_token(user.user_code, SECRET_KEY, window_seconds=60)


def verify_qr_card(token: str) -> Dict[str, Any]:
    user_code = verify_dynamic_qr_token(token, SECRET_KEY, window_seconds=60)
    if not user_code:
        raise DomainError("QR_TOKEN_EXPIRED", "Mã QR thẻ bạn đọc đã hết hạn hoặc không hợp lệ.", 400, "Dynamic reader QR token is expired or invalid.")
    return {"valid": True, "user_code": user_code}


def get_oidc_status() -> Dict[str, Any]:
    info = auth_adapter.build_oidc_authorize_url(
        state=secrets.token_urlsafe(16),
        nonce=secrets.token_urlsafe(16),
        code_challenge=secrets.token_urlsafe(32),
    )
    return {
        "configured": bool(info.get("configured")),
        "auth_mode": info.get("auth_mode"),
        "authorize_url": info.get("authorize_url"),
    }


def update_user_language(db: Session, user: UserModel, lang: str) -> Dict[str, Any]:
    user.preferred_language = "en" if lang.lower().startswith("en") else "vi"
    db.commit()
    return serialize_user(user)
