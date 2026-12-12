"""
Router Danh mục & Chi nhánh (Tầng Presentation Layer).
- Bắt buộc đăng nhập để truy cập hệ thống (require_user).
- Tuân thủ nghiêm ngặt kiến trúc 3 tầng: chỉ gọi Service, không truy vấn CSDL trực tiếp.
"""
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_user, templates
from app.models import User
from app.services.catalog_service import CatalogService
from app.services.policy_service import PolicyService
from app.services.reservation_service import ReservationService

router = APIRouter(tags=["catalog"])


@router.get("/")
def home():
    """Trang gốc: chuyển hướng sang trang tìm kiếm sách (sẽ tự động yêu cầu đăng nhập nếu chưa có phiên)."""
    return RedirectResponse(url="/books", status_code=302)


@router.get("/books", response_class=HTMLResponse)
def search_books_page(
    request: Request,
    q: str = Query(default=""),
    branch: str = Query(default=""),
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    """Hiển thị giao diện tìm kiếm sách và số bản còn/tổng theo từng chi nhánh."""
    branches = CatalogService.list_branches(db)
    results = CatalogService.search_books(db, query=q, branch_code=branch or None)
    return templates.TemplateResponse(
        request,
        "books.html",
        {
            "user": user,
            "query": q,
            "selected_branch": branch,
            "branches": branches,
            "results": results,
        },
    )


@router.get("/books/{book_id}", response_class=HTMLResponse)
def book_detail_page(
    request: Request,
    book_id: int,
    msg: str = Query(default=""),
    err: str = Query(default=""),
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    """Hiển thị chi tiết đầu sách, các bản sách vật lý, nút đặt giữ chỗ và hàng đợi."""
    detail = CatalogService.get_book_detail(db, book_id)
    branches = CatalogService.list_branches(db)
    queue = ReservationService.get_queue_for_book(db, book_id)
    cfg = PolicyService.get_config(db)
    return templates.TemplateResponse(
        request,
        "book_detail.html",
        {
            "user": user,
            "book": detail["book"],
            "copies": detail["copies"],
            "available_count": detail["available_count"],
            "total_count": detail["total_count"],
            "branches": branches,
            "queue": queue,
            "lecturer_priority_enabled": cfg["lecturer_priority_enabled"],
            "msg": msg,
            "err": err,
        },
    )


@router.get("/branches", response_class=HTMLResponse)
def branches_page(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    """Hiển thị thông tin 3 chi nhánh + ĐH ABC, bản đồ tương tác Leaflet và nút Chỉ đường Google Maps."""
    branches = CatalogService.list_branches(db)
    partners = CatalogService.list_partners(db)
    return templates.TemplateResponse(
        request,
        "branches.html",
        {
            "user": user,
            "branches": branches,
            "partners": partners,
        },
    )
