"""
Module chứa các Dependency của FastAPI (Chuẩn Production-Ready):
- Cấu hình Jinja2Templates và các hàm tiện ích toàn cục.
- Xác thực người dùng bắt buộc (require_user) và phân quyền vai trò (require_roles).
"""
from typing import Optional
from urllib.parse import quote
from fastapi import Depends, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.clock import get_now, get_today
from app.database import get_db
from app.models import User
from app.services.auth_service import AuthService
from app.services.exceptions import BusinessError
from app.utils import format_date_vn, format_datetime_vn

templates = Jinja2Templates(directory="app/templates")
templates.env.globals["format_date_vn"] = format_date_vn
templates.env.globals["format_datetime_vn"] = format_datetime_vn
templates.env.globals["get_today"] = get_today
templates.env.globals["get_now"] = get_now

SESSION_COOKIE_NAME = "library_session"


def get_current_user(request: Request, db: Session = Depends(get_db)) -> Optional[User]:
    """Đọc cookie phiên đăng nhập và trả về đối tượng User hợp lệ (hoặc None)."""
    token = request.cookies.get(SESSION_COOKIE_NAME)
    return AuthService.get_user_by_token(db, token)


def require_user(request: Request, user: Optional[User] = Depends(get_current_user)) -> User:
    """
    Bắt buộc đăng nhập cho mọi chức năng hệ thống.
    Nếu chưa đăng nhập, đính kèm đường dẫn hiện tại (?next=...) để quay lại sau khi đăng nhập.
    """
    if not user:
        next_path = request.url.path
        if request.url.query:
            next_path += f"?{request.url.query}"
        raise BusinessError(
            "Vui lòng đăng nhập bằng mã SV/GV để tiếp tục",
            status_code=401,
            redirect_url=f"/login?next={quote(next_path, safe='')}",
        )
    return user


def require_roles(*roles: str):
    """Dependency kiểm tra phân quyền theo vai trò ở tầng API."""
    def _checker(user: User = Depends(require_user)) -> User:
        if user.role not in roles:
            raise BusinessError("Bạn không có quyền thực hiện thao tác này", 403)
        return user

    return _checker
