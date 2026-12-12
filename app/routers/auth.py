"""
Router Xác thực & Bảo mật tài khoản (Chuẩn Production-Ready).
- GET/POST /login: đăng nhập bằng mã SV/GV/Nhân sự, hỗ trợ ?next= an toàn (chống Open Redirect).
- POST /logout: đăng xuất an toàn (chống CSRF), ghi AuditLog và xóa cookie.
- GET/POST /change-password: đổi mật khẩu tài khoản đang đăng nhập.
"""
from urllib.parse import quote_plus
from fastapi import APIRouter, Depends, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.config import COOKIE_SECURE, IS_PRODUCTION, SESSION_TTL_SECONDS
from app.database import get_db
from app.deps import SESSION_COOKIE_NAME, get_current_user, require_user, templates
from app.models import User
from app.services.audit_service import AuditService
from app.services.auth_service import AuthService
from app.services.exceptions import BusinessError

router = APIRouter(tags=["auth"])


def _safe_next_url(next_url: str, fallback: str) -> str:
    """Chỉ cho phép chuyển hướng nội bộ (bắt đầu bằng '/' và không phải '//') để chống Open Redirect."""
    clean = (next_url or "").strip()
    if clean.startswith("/") and not clean.startswith("//"):
        return clean
    return fallback


def _get_client_ip(request: Request) -> str:
    """Lấy IP thực của client (hỗ trợ proxy X-Forwarded-For)."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.get("/login", response_class=HTMLResponse)
def login_page(
    request: Request,
    next: str = Query(default=""),
    msg: str = Query(default=""),
    user: User | None = Depends(get_current_user),
):
    """Hiển thị trang đăng nhập; nếu đã có phiên hợp lệ thì chuyển thẳng vào hệ thống."""
    if user:
        default_target = "/dashboard" if user.role in ("LIBRARIAN", "INVENTORY", "ACCOUNTANT", "ADMIN") else "/books"
        return RedirectResponse(url=_safe_next_url(next, default_target), status_code=303)
    return templates.TemplateResponse(
        request,
        "login.html",
        {"user": None, "error": None, "msg": msg, "next": next},
    )


@router.post("/login", response_class=HTMLResponse)
def login_submit(
    request: Request,
    user_code: str = Form(...),
    password: str = Form(...),
    next: str = Form(default=""),
    db: Session = Depends(get_db),
):
    """Xác thực tài khoản, chống brute-force và cấp cookie phiên HttpOnly + SameSite=Lax + Max-Age."""
    client_ip = _get_client_ip(request)
    try:
        user = AuthService.login(db, user_code, password, client_ip=client_ip)
    except BusinessError as exc:
        return templates.TemplateResponse(
            request,
            "login.html",
            {"user": None, "error": exc.message, "msg": "", "next": next},
            status_code=exc.status_code,
        )

    token = AuthService.create_session_token(user.user_code)
    default_target = "/dashboard" if user.role in ("LIBRARIAN", "INVENTORY", "ACCOUNTANT", "ADMIN") else "/books"
    target = _safe_next_url(next, default_target)

    response = RedirectResponse(url=target, status_code=303)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
    )
    return response


@router.post("/logout")
def logout(
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user),
):
    """Đăng xuất an toàn bằng POST (chống CSRF), ghi AuditLog và xóa cookie phiên."""
    if user:
        AuditService.log(db, actor_code=user.user_code, action="LOGOUT", entity_type="User", entity_id=user.user_code)
        db.commit()
    response = RedirectResponse(url="/login?msg=" + quote_plus("Đã đăng xuất an toàn"), status_code=303)
    response.delete_cookie(SESSION_COOKIE_NAME)
    return response


@router.get("/change-password", response_class=HTMLResponse)
def change_password_page(
    request: Request,
    msg: str = Query(default=""),
    err: str = Query(default=""),
    user: User = Depends(require_user),
):
    """Hiển thị biểu mẫu đổi mật khẩu cho người dùng đã đăng nhập."""
    return templates.TemplateResponse(
        request,
        "change_password.html",
        {"user": user, "msg": msg, "err": err},
    )


@router.post("/change-password")
def change_password_submit(
    old_password: str = Form(...),
    new_password: str = Form(...),
    confirm_password: str = Form(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    """Xử lý đổi mật khẩu và ghi AuditLog."""
    if new_password != confirm_password:
        return RedirectResponse(
            url=f"/change-password?err={quote_plus('Mật khẩu mới và xác nhận không khớp')}",
            status_code=303,
        )
    try:
        AuthService.change_password(db, user, old_password, new_password)
        return RedirectResponse(
            url=f"/change-password?msg={quote_plus('Đổi mật khẩu thành công')}",
            status_code=303,
        )
    except BusinessError as exc:
        return RedirectResponse(url=f"/change-password?err={quote_plus(exc.message)}", status_code=303)


@router.get("/help", response_class=HTMLResponse)
def help_guide_page(
    request: Request,
    user: User | None = Depends(get_current_user),
):
    """Trang Hướng dẫn đăng nhập & Hỗ trợ người dùng (truy cập công khai)."""
    return templates.TemplateResponse(
        request,
        "help.html",
        {"user": user, "is_production": IS_PRODUCTION},
    )
