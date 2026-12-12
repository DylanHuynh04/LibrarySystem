"""
Module chứa các Dependency của FastAPI cho:
- Cấu hình Jinja2Templates và các hàm tiện ích toàn cục trong template.
- Xác thực người dùng từ cookie phiên đăng nhập (get_current_user, require_user).
- Phân quyền theo vai trò ở tầng API (require_roles).
"""
from typing import Optional
from fastapi import Depends, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.clock import get_now, get_today
from app.database import get_db
from app.models import User
from app.services.auth_service import AuthService
from app.services.exceptions import BusinessError
from app.utils import format_date_vn, format_datetime_vn

# Khởi tạo bộ render giao diện Jinja2 và đăng ký các hàm hỗ trợ định dạng ngày giờ Việt Nam
templates = Jinja2Templates(directory="app/templates")
templates.env.globals["format_date_vn"] = format_date_vn
templates.env.globals["format_datetime_vn"] = format_datetime_vn
templates.env.globals["get_today"] = get_today
templates.env.globals["get_now"] = get_now

# Tên cookie lưu token phiên đăng nhập
SESSION_COOKIE_NAME = "library_session"


def get_current_user(request: Request, db: Session = Depends(get_db)) -> Optional[User]:
    """
    Đọc cookie phiên đăng nhập và trả về đối tượng User tương ứng (hoặc None nếu chưa đăng nhập).
    """
    token = request.cookies.get(SESSION_COOKIE_NAME)
    return AuthService.get_user_by_token(db, token)


def require_user(user: Optional[User] = Depends(get_current_user)) -> User:
    """
    Bắt buộc người dùng phải đăng nhập. Nếu chưa đăng nhập thì ném BusinessError 401.
    """
    if not user:
        raise BusinessError("Vui lòng đăng nhập bằng mã SV/GV để tiếp tục", 401)
    return user


def require_roles(*roles: str):
    """
    Hàm tạo dependency kiểm tra phân quyền theo vai trò ở tầng API.
    Ví dụ: Depends(require_roles("LIBRARIAN", "ADMIN")).
    """
    def _checker(user: User = Depends(require_user)) -> User:
        if user.role not in roles:
            raise BusinessError("Bạn không có quyền thực hiện thao tác này", 403)
        return user

    return _checker
