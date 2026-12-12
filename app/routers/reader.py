"""
Router Bạn đọc (Tầng Presentation Layer - Sinh viên & Giảng viên).
- Xem danh sách sách đang mượn (My Loans) và giữ chỗ của bản thân.
- Gia hạn sách (chỉ hiển thị và cho phép đối với Giảng viên).
- Đặt giữ chỗ và hủy giữ chỗ trực tuyến.
- Xem khoản phạt / vi phạm cá nhân.
- Gửi và theo dõi yêu cầu Mượn liên thư viện (CR-1).
"""
from urllib.parse import quote_plus
from fastapi import APIRouter, Depends, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session, joinedload

from app.clock import get_today
from app.database import get_db
from app.deps import require_roles, require_user, templates
from app.models import Branch, Copy, Fine, ILLRequest, Loan, PartnerLibrary, Reservation, User
from app.services.borrow_service import BorrowService
from app.services.exceptions import BusinessError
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
    loans = (
        db.query(Loan)
        .options(joinedload(Loan.copy).joinedload(Copy.book), joinedload(Loan.fine))
        .filter(Loan.user_id == user.id)
        .order_by(Loan.status.asc(), Loan.due_date.asc())
        .all()
    )
    reservations = (
        db.query(Reservation)
        .options(joinedload(Reservation.book), joinedload(Reservation.copy))
        .filter(Reservation.user_id == user.id)
        .order_by(Reservation.created_at.desc())
        .all()
    )
    cfg = PolicyService.get_config(db)
    today = get_today()

    # Xác định các khoản mượn đủ điều kiện gia hạn (chỉ dành cho Giảng viên)
    renewable_ids = set()
    if user.role == "LECTURER":
        for ln in loans:
            if ln.status == "ON_LOAN" and today <= ln.due_date and ln.renew_count < cfg["lecturer_max_renewals"]:
                waiting = (
                    db.query(Reservation)
                    .filter(
                        Reservation.book_id == ln.copy.book_id,
                        Reservation.status.in_(("PENDING", "PENDING_TRANSFER")),
                    )
                    .count()
                )
                if waiting == 0:
                    renewable_ids.add(ln.id)

    return templates.TemplateResponse(
        request,
        "my_loans.html",
        {
            "user": user,
            "loans": loans,
            "reservations": reservations,
            "renewable_ids": renewable_ids,
            "max_renewals": cfg["lecturer_max_renewals"],
            "today": today,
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
    fines = (
        db.query(Fine)
        .options(joinedload(Fine.loan).joinedload(Loan.copy).joinedload(Copy.book))
        .filter(Fine.user_id == user.id)
        .order_by(Fine.created_at.desc())
        .all()
    )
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
    partners = db.query(PartnerLibrary).order_by(PartnerLibrary.code).all()
    branches = db.query(Branch).order_by(Branch.code).all()
    q = db.query(ILLRequest).options(joinedload(ILLRequest.user), joinedload(ILLRequest.partner))
    if user.role in ("STUDENT", "LECTURER"):
        q = q.filter(ILLRequest.user_id == user.id)
    elif user.role == "LIBRARIAN" and user.branch_code:
        q = q.filter(ILLRequest.branch_code == user.branch_code)
    requests_list = q.order_by(ILLRequest.created_at.desc()).all()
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
