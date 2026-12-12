"""
Service Xác thực & Phiên đăng nhập (AuthService - Tầng Business Logic).
- Giả lập đăng nhập bằng mã SV/GV/Nhân sự duy nhất của trường.
- Tạo và xác thực token phiên đăng nhập ký bằng HMAC-SHA256.
"""
import base64
import hashlib
import hmac
import json
from typing import Optional
from sqlalchemy.orm import Session

from app.config import SECRET_KEY
from app.models import User
from app.services.exceptions import BusinessError
from app.utils import verify_password


class AuthService:
    """Quản lý đăng nhập tài khoản trường và xác thực cookie phiên."""

    @staticmethod
    def login(db: Session, user_code: str, password: str) -> User:
        """
        Kiểm tra mã người dùng và mật khẩu.
        Trả về thông báo lỗi chung chung khi sai thông tin để tránh lộ tài khoản tồn tại.
        """
        code = (user_code or "").strip().upper()
        user = db.query(User).filter(User.user_code == code).first()
        if not user or not user.is_active or not verify_password(password or "", user.password_hash):
            raise BusinessError("Mã đăng nhập hoặc mật khẩu không đúng", 401)
        return user

    @staticmethod
    def create_session_token(user_code: str) -> str:
        """Tạo chuỗi token phiên đăng nhập có chữ ký HMAC-SHA256."""
        payload = base64.urlsafe_b64encode(json.dumps({"user_code": user_code}).encode("utf-8")).decode("utf-8")
        sig = hmac.new(SECRET_KEY.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
        return f"{payload}.{sig}"

    @staticmethod
    def verify_session_token(token: str) -> Optional[str]:
        """Kiểm tra chữ ký HMAC của token và giải mã lấy user_code."""
        if not token or "." not in token:
            return None
        payload, sig = token.rsplit(".", 1)
        expected = hmac.new(SECRET_KEY.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        try:
            data = json.loads(base64.urlsafe_b64decode(payload.encode("utf-8")).decode("utf-8"))
            return data.get("user_code")
        except Exception:
            return None

    @staticmethod
    def get_user_by_token(db: Session, token: Optional[str]) -> Optional[User]:
        """Lấy đối tượng User đang hoạt động từ token cookie."""
        user_code = AuthService.verify_session_token(token or "")
        if not user_code:
            return None
        return db.query(User).filter(User.user_code == user_code, User.is_active == True).first()
