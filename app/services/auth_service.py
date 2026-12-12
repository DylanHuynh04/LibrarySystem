"""
Service Xác thực & Quản lý Phiên đăng nhập (AuthService - Chuẩn Production-Ready).
- Đăng nhập bằng mã SV/GV/Nhân sự duy nhất của trường.
- Chống tấn công dò thời gian (timing attack) khi kiểm tra mật khẩu.
- Chống brute-force: tạm khóa sau nhiều lần đăng nhập sai liên tiếp.
- Token phiên có chữ ký HMAC-SHA256 kèm thời gian hết hạn (exp).
- Hỗ trợ đổi mật khẩu và ghi nhận đầy đủ vào AuditLog.
"""
import base64
import hashlib
import hmac
import json
import time
from collections import defaultdict
from threading import Lock
from typing import Dict, List, Optional
from sqlalchemy.orm import Session

from app.config import LOGIN_LOCKOUT_SECONDS, LOGIN_MAX_ATTEMPTS, SECRET_KEY, SESSION_TTL_SECONDS
from app.models import User
from app.services.audit_service import AuditService
from app.services.exceptions import BusinessError
from app.utils import hash_password, verify_password

# Hash giả dùng để cân bằng thời gian xử lý khi mã người dùng không tồn tại (chống user enumeration)
_DUMMY_HASH = hash_password("dummy-timing-guard-password")

# Bộ đếm số lần đăng nhập thất bại theo (user_code, client_ip) an toàn đa luồng
_failed_attempts: Dict[str, List[float]] = defaultdict(list)
_attempt_lock = Lock()


class AuthService:
    """Quản lý đăng nhập tài khoản trường, chống brute-force, phiên hết hạn và đổi mật khẩu."""

    @staticmethod
    def _is_locked(key: str, now_ts: float) -> bool:
        """Kiểm tra khóa tạm thời do nhập sai mật khẩu quá số lần quy định."""
        with _attempt_lock:
            cutoff = now_ts - LOGIN_LOCKOUT_SECONDS
            recent = [t for t in _failed_attempts[key] if t > cutoff]
            _failed_attempts[key] = recent
            return len(recent) >= LOGIN_MAX_ATTEMPTS

    @staticmethod
    def _record_failure(key: str, now_ts: float) -> None:
        with _attempt_lock:
            cutoff = now_ts - LOGIN_LOCKOUT_SECONDS
            _failed_attempts[key] = [t for t in _failed_attempts[key] if t > cutoff]
            _failed_attempts[key].append(now_ts)

    @staticmethod
    def _clear_failures(key: str) -> None:
        with _attempt_lock:
            _failed_attempts.pop(key, None)

    @staticmethod
    def login(db: Session, user_code: str, password: str, client_ip: str = "unknown") -> User:
        """
        Xác thực mã tài khoản trường và mật khẩu:
        - Kiểm tra khóa tạm thời chống brute-force.
        - Kiểm tra mật khẩu hằng thời gian (constant-time).
        - Ghi AuditLog cho cả đăng nhập thành công và thất bại.
        """
        code = (user_code or "").strip().upper()
        if not code or not password:
            raise BusinessError("Vui lòng nhập đầy đủ mã đăng nhập và mật khẩu", 400)

        lock_key = f"{code}:{client_ip}"
        now_ts = time.time()
        if AuthService._is_locked(lock_key, now_ts):
            raise BusinessError(
                f"Tài khoản tạm thời bị khóa {LOGIN_LOCKOUT_SECONDS // 60} phút do nhập sai nhiều lần",
                429,
            )

        user = db.query(User).filter(User.user_code == code).first()
        stored_hash = user.password_hash if user else _DUMMY_HASH
        password_ok = verify_password(password, stored_hash)

        if not user or not user.is_active or not password_ok:
            AuthService._record_failure(lock_key, now_ts)
            AuditService.log(
                db,
                actor_code=code,
                action="LOGIN_FAILED",
                entity_type="User",
                entity_id=code,
                note=f"IP: {client_ip}",
            )
            db.commit()
            raise BusinessError("Mã đăng nhập hoặc mật khẩu không đúng", 401)

        AuthService._clear_failures(lock_key)
        AuditService.log(
            db,
            actor_code=user.user_code,
            action="LOGIN_SUCCESS",
            entity_type="User",
            entity_id=user.user_code,
            note=f"IP: {client_ip}",
        )
        db.commit()
        return user

    @staticmethod
    def change_password(db: Session, user: User, old_password: str, new_password: str) -> None:
        """Đổi mật khẩu người dùng sau khi xác minh mật khẩu cũ và độ dài tối thiểu."""
        if not verify_password(old_password or "", user.password_hash):
            raise BusinessError("Mật khẩu hiện tại không đúng", 400)
        if not new_password or len(new_password) < 6:
            raise BusinessError("Mật khẩu mới phải có ít nhất 6 ký tự", 400)
        if new_password == old_password:
            raise BusinessError("Mật khẩu mới phải khác mật khẩu hiện tại", 400)

        user.password_hash = hash_password(new_password)
        AuditService.log(
            db,
            actor_code=user.user_code,
            action="CHANGE_PASSWORD",
            entity_type="User",
            entity_id=user.user_code,
        )
        db.commit()

    @staticmethod
    def create_session_token(user_code: str) -> str:
        """Tạo token phiên đăng nhập có thời hạn (exp) và chữ ký HMAC-SHA256."""
        exp = int(time.time()) + SESSION_TTL_SECONDS
        payload_bytes = json.dumps({"sub": user_code, "exp": exp}, separators=(",", ":")).encode("utf-8")
        payload = base64.urlsafe_b64encode(payload_bytes).decode("utf-8")
        sig = hmac.new(SECRET_KEY.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
        return f"{payload}.{sig}"

    @staticmethod
    def verify_session_token(token: str) -> Optional[str]:
        """Kiểm tra chữ ký HMAC-SHA256 và thời hạn hết hạn (exp) của token."""
        if not token or "." not in token:
            return None
        payload, sig = token.rsplit(".", 1)
        expected = hmac.new(SECRET_KEY.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        try:
            data = json.loads(base64.urlsafe_b64decode(payload.encode("utf-8")).decode("utf-8"))
            if int(data.get("exp", 0)) < int(time.time()):
                return None
            return data.get("sub")
        except Exception:
            return None

    @staticmethod
    def get_user_by_token(db: Session, token: Optional[str]) -> Optional[User]:
        """Lấy đối tượng User đang hoạt động từ token cookie hợp lệ."""
        user_code = AuthService.verify_session_token(token or "")
        if not user_code:
            return None
        return db.query(User).filter(User.user_code == user_code, User.is_active == True).first()
