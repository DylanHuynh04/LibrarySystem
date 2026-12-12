"""
Router Bạn đọc (Tầng Presentation Layer - Sinh viên & Giảng viên).
- Tuân thủ nghiêm ngặt kiến trúc 3 tầng: chỉ gọi Service, không truy vấn CSDL trực tiếp.
"""
from urllib.parse import quote_plus
from fastapi import APIRouter, Depends, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.clock import get_today
from app.database import get_db
from app.deps import require_roles, require_user, templates
from app.models import User
from app.services.borrow_service import BorrowService
from app.services.catalog_service import CatalogService
from app.services.exceptions import BusinessError
from app.services.fine_calculator import FineCalculator
from app.services.ill_service import ILLService
from app.services.policy_service import PolicyService
from app.services.reservation_service import ReservationService

router = APIRouter(tags=["reader"])


@router.get("/my-loans", response_class=HTMLResponse)
def my_loans_page(
    request: Request,
    msg: str = Query(default=""),
    err: str = Query(default=""),
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    """Hiển thị sách đang mượn và danh sách giữ chỗ của chính bạn đọc đang đăng nhập."""
    loans = BorrowService.get_user_loans(db, user.id)
    reservations = ReservationService.get_user_reservations(db, user.id)
    cfg = PolicyService.get_config(db)
    renewable_ids = BorrowService.get_renewable_loan_ids(db, user, loans)

    return templates.TemplateResponse(
        request,
        "my_loans.html",
        {
            "user": user,
            "loans": loans,
            "reservations": reservations,
            "renewable_ids": renewable_ids,
            "max_renewals": cfg["lecturer_max_renewals"],
            "today": get_today(),
            "msg": msg,
            "err": err,
        },
    )


@router.post("/loans/{loan_id}/renew")
def renew_loan(
    loan_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    """Xử lý yêu cầu gia hạn khoản mượn (chỉ Giảng viên được phép)."""
    try:
        res = BorrowService.renew_loan(db, user, loan_id)
        note = "Gia hạn thành công thêm 1 học kỳ"
        if res["due_date_shifted"]:
            note += " (đã dời sang ngày mở cửa kế tiếp)"
        return RedirectResponse(url=f"/my-loans?msg={quote_plus(note)}", status_code=303)
    except BusinessError as exc:
        return RedirectResponse(url=f"/my-loans?err={quote_plus(exc.message)}", status_code=303)


@router.post("/books/{book_id}/reserve")
def reserve_book(
    book_id: int,
    pickup_branch_code: str = Form(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("STUDENT", "LECTURER")),
):
    """Xử lý đặt giữ chỗ trực tuyến khi đầu sách có bản Khả dụng."""
    try:
        res = ReservationService.reserve_book(db, user, book_id, pickup_branch_code)
        if res.status == "READY_FOR_PICKUP":
            msg = "Đặt giữ chỗ thành công! Sách đã Sẵn sàng nhận trong 3 ngày."
        else:
            msg = "Đặt giữ chỗ thành công! Yêu cầu đang chờ Thủ thư điều chuyển sách."
        return RedirectResponse(url=f"/books/{book_id}?msg={quote_plus(msg)}", status_code=303)
    except BusinessError as exc:
        return RedirectResponse(url=f"/books/{book_id}?err={quote_plus(exc.message)}", status_code=303)


@router.post("/reservations/{res_id}/cancel")
def cancel_reservation(
    res_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    """Hủy lệnh giữ chỗ của bạn đọc."""
    try:
        ReservationService.cancel_reservation(db, user, res_id)
        return RedirectResponse(url=f"/my-loans?msg={quote_plus('Đã hủy giữ chỗ')}", status_code=303)
    except BusinessError as exc:
        return RedirectResponse(url=f"/my-loans?err={quote_plus(exc.message)}", status_code=303)


@router.get("/my-fines", response_class=HTMLResponse)
def my_fines_page(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    """Hiển thị lịch sử khoản phạt tiền và điểm trừ rèn luyện/thi đua của người dùng."""
    fines = FineCalculator.get_user_fines(db, user.id)
    total_unpaid = sum(f.amount_vnd for f in fines if not f.paid)
    return templates.TemplateResponse(
        request,
        "my_fines.html",
        {"user": user, "fines": fines, "total_unpaid": total_unpaid},
    )


@router.get("/ill", response_class=HTMLResponse)
def ill_page(
    request: Request,
    msg: str = Query(default=""),
    err: str = Query(default=""),
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    """Trang Mượn liên thư viện (CR-1): bạn đọc gửi yêu cầu; Thủ thư/Admin duyệt chuyển trạng thái."""
    partners = CatalogService.list_partners(db)
    branches = CatalogService.list_branches(db)
    requests_list = ILLService.list_requests(db, user)
    return templates.TemplateResponse(
        request,
        "ill.html",
        {
            "user": user,
            "partners": partners,
            "branches": branches,
            "ill_requests": requests_list,
            "msg": msg,
            "err": err,
        },
    )


@router.post("/ill/request")
def create_ill_request(
    partner_code: str = Form(...),
    branch_code: str = Form(...),
    book_title: str = Form(...),
    book_author: str = Form(...),
    isbn: str = Form(default=""),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("STUDENT", "LECTURER")),
):
    """Gửi yêu cầu mượn sách từ thư viện đối tác ĐH ABC."""
    try:
        ILLService.create_request(db, user, partner_code, branch_code, book_title, book_author, isbn)
        return RedirectResponse(url=f"/ill?msg={quote_plus('Đã gửi yêu cầu mượn liên thư viện')}", status_code=303)
    except BusinessError as exc:
        return RedirectResponse(url=f"/ill?err={quote_plus(exc.message)}", status_code=303)
