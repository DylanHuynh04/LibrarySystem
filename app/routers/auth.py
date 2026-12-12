"""
Router Xác thực (Tầng Presentation Layer).
- Hiển thị trang đăng nhập bằng mã SV/GV/Nhân sự trường.
- Xử lý đăng nhập, cấp cookie HttpOnly và đăng xuất (xóa cookie).
"""
from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import SESSION_COOKIE_NAME, get_current_user, templates
from app.models import User
from app.services.auth_service import AuthService
from app.services.exceptions import BusinessError

router = APIRouter(tags=["auth"])


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, user: User | None = Depends(get_current_user)):
    """Hiển thị biểu mẫu đăng nhập; nếu đã đăng nhập thì chuyển hướng sang trang tìm sách."""
    if user:
        return RedirectResponse(url="/books", status_code=303)
    return templates.TemplateResponse(request, "login.html", {"user": None, "error": None})


@router.post("/login", response_class=HTMLResponse)
def login_submit(
    request: Request,
    user_code: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    """Xác thực mã tài khoản trường và thiết lập cookie phiên đăng nhập."""
    try:
        user = AuthService.login(db, user_code, password)
    except BusinessError as exc:
        return templates.TemplateResponse(
            request,
            "login.html",
            {"user": None, "error": exc.message},
            status_code=exc.status_code,
        )

    token = AuthService.create_session_token(user.user_code)
    # Nhân sự (Thủ thư, Kho, Kế toán, Admin) chuyển thẳng vào Dashboard; Bạn đọc vào trang tìm sách
    target = "/dashboard" if user.role in ("LIBRARIAN", "INVENTORY", "ACCOUNTANT", "ADMIN") else "/books"
    response = RedirectResponse(url=target, status_code=303)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
    )
    return response


@router.post("/logout")
@router.get("/logout")
def logout():
    """Đăng xuất: xóa cookie phiên và chuyển hướng về trang đăng nhập."""
    response = RedirectResponse(url="/login", status_code=303)
    response.delete_cookie(SESSION_COOKIE_NAME)
    return response
