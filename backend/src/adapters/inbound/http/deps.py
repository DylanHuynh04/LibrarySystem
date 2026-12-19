"""HTTP dependencies: Accept-Language parsing, JWT/Cookie auth extraction, RBAC guards."""
from typing import Optional

from fastapi import Cookie, Depends, Header, Request
from sqlalchemy.orm import Session

from backend.src.adapters.outbound.persistence.database import get_db
from backend.src.adapters.outbound.persistence.models import UserModel
from backend.src.application.services import auth_adapter
from backend.src.domain.exceptions import DomainError


def get_lang(accept_language: Optional[str] = Header(default="vi")) -> str:
    if accept_language and accept_language.lower().startswith("en"):
        return "en"
    return "vi"


def get_current_user(
    request: Request,
    authorization: Optional[str] = Header(default=None),
    access_cookie: Optional[str] = Cookie(default=None, alias="lib_v2_access"),
    db: Session = Depends(get_db),
) -> UserModel:
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    elif access_cookie:
        token = access_cookie
    if not token:
        raise DomainError("AUTH_REQUIRED", "Vui lòng đăng nhập để tiếp tục.", 401, "Authentication required.")
    payload = auth_adapter.verify_access_token(token)
    if not payload or not payload.get("sub"):
        raise DomainError("AUTH_TOKEN_INVALID", "Phiên đăng nhập không hợp lệ hoặc đã hết hạn.", 401, "Invalid or expired access token.")
    user = db.query(UserModel).filter(UserModel.user_code == payload["sub"], UserModel.is_active == True).first()
    if not user:
        raise DomainError("AUTH_USER_NOT_FOUND", "Tài khoản không tồn tại hoặc đã bị khóa.", 401, "Account not found or inactive.")
    return user


def require_roles(*roles: str):
    def _checker(user: UserModel = Depends(get_current_user)) -> UserModel:
        if user.role not in roles:
            raise DomainError("FORBIDDEN", "Bạn không có quyền thực hiện thao tác này.", 403, "You do not have permission for this action.")
        return user
    return _checker
