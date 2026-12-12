"""
Router Quầy Lưu thông dành cho Thủ thư (Tầng Presentation Layer).
- Mọi thao tác đều kiểm tra vai trò LIBRARIAN và giới hạn theo chi nhánh phụ trách ở tầng API.
- Cho mượn tại quầy (Checkout), Trả sách (bao gồm trả khác chi nhánh & nhập bù biên bản mất mạng).
- Điều chuyển sách giữa các chi nhánh, xác nhận đã nhận / giữ lại chi nhánh trả.
- Thu tiền phạt, kiểm tra hết hạn giữ chỗ 3 ngày và chuyển trạng thái ILL.
"""
from datetime import date
from urllib.parse import quote_plus
from fastapi import APIRouter, Depends, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.deps import require_roles, templates
from app.models import Copy, Fine, Loan, Reservation, TransferRequest, User
from app.services.borrow_service import BorrowService
from app.services.exceptions import BusinessError
from app.services.fine_calculator import FineCalculator
from app.services.ill_service import ILLService
from app.services.reservation_service import ReservationService
from app.services.transfer_service import TransferService
from app.utils import format_date_vn

router = APIRouter(tags=["circulation"])


@router.get("/desk", response_class=HTMLResponse)
def circulation_desk(
    request: Request,
    msg: str = Query(default=""),
    err: str = Query(default=""),
    db: Session = Depends(get_db),
    librarian: User = Depends(require_roles("LIBRARIAN")),
):
    """Hiển thị màn hình quầy mượn/trả dành riêng cho chi nhánh của Thủ thư."""
    branch = librarian.branch_code

    # Các yêu cầu giữ chỗ đang chờ điều chuyển mà chi nhánh này có bản AVAILABLE
    pending_transfers = (
        db.query(Reservation)
        .options(joinedload(Reservation.book), joinedload(Reservation.user))
        .filter(Reservation.status == "PENDING_TRANSFER")
        .order_by(Reservation.created_at.asc())
        .all()
    )
    local_avail_map = {}
    for r in pending_transfers:
        avail = (
            db.query(Copy)
            .filter(Copy.book_id == r.book_id, Copy.branch_code == branch, Copy.status == "AVAILABLE")
            .all()
        )
        if avail:
            local_avail_map[r.id] = avail

    # Các lệnh điều chuyển đang vận chuyển liên quan đến chi nhánh này
    transfers = (
        db.query(TransferRequest)
        .options(joinedload(TransferRequest.copy).joinedload(Copy.book))
        .filter(
            TransferRequest.status == "IN_TRANSIT",
            (TransferRequest.from_branch_code == branch) | (TransferRequest.to_branch_code == branch),
        )
        .order_by(TransferRequest.created_at.desc())
        .all()
    )

    # Danh sách sách đang được giữ sẵn sàng nhận tại chi nhánh này
    ready_holds = (
        db.query(Reservation)
        .options(joinedload(Reservation.user), joinedload(Reservation.book), joinedload(Reservation.copy))
        .filter(
            Reservation.pickup_branch_code == branch,
            Reservation.status == "READY_FOR_PICKUP",
        )
        .order_by(Reservation.expires_at.asc())
        .all()
    )

    # Các khoản phạt chưa thanh toán để thủ thư thu tiền
    unpaid_fines = (
        db.query(Fine)
        .options(joinedload(Fine.user), joinedload(Fine.loan).joinedload(Loan.copy).joinedload(Copy.book))
        .filter(Fine.paid == False)
        .order_by(Fine.created_at.desc())
        .limit(30)
        .all()
    )

    return templates.TemplateResponse(
        request,
        "desk.html",
        {
            "user": librarian,
            "pending_transfers": pending_transfers,
            "local_avail_map": local_avail_map,
            "transfers": transfers,
            "ready_holds": ready_holds,
            "unpaid_fines": unpaid_fines,
            "msg": msg,
            "err": err,
        },
    )


@router.post("/desk/checkout")
def desk_checkout(
    borrower_code: str = Form(...),
    barcode: str = Form(...),
    idempotency_key: str = Form(default=""),
    db: Session = Depends(get_db),
    librarian: User = Depends(require_roles("LIBRARIAN")),
):
    """Xử lý cho mượn sách tại quầy (Checkout)."""
    try:
        res = BorrowService.checkout(
            db,
            librarian,
            borrower_code,
            barcode,
            idempotency_key=idempotency_key.strip() or None,
        )
        due_str = format_date_vn(res["loan"].due_date)
        msg = f"Cho mượn thành công! Hạn trả: {due_str}"
        if res["due_date_shifted"]:
            msg += " (đã dời từ ngày nghỉ sang ngày mở cửa kế tiếp)"
        return RedirectResponse(url=f"/desk?msg={quote_plus(msg)}", status_code=303)
    except BusinessError as exc:
        return RedirectResponse(url=f"/desk?err={quote_plus(exc.message)}", status_code=303)


@router.post("/desk/return")
def desk_return(
    barcode: str = Form(...),
    return_date_str: str = Form(default=""),
    return_note: str = Form(default=""),
    db: Session = Depends(get_db),
    librarian: User = Depends(require_roles("LIBRARIAN")),
):
    """Xử lý trả sách tại quầy (hỗ trợ trả khác chi nhánh và nhập bù biên bản mất mạng)."""
    try:
        parsed_date = date.fromisoformat(return_date_str) if return_date_str.strip() else None
    except ValueError:
        return RedirectResponse(url=f"/desk?err={quote_plus('Định dạng ngày trả không hợp lệ')}", status_code=303)

    try:
        res = BorrowService.return_book(db, librarian, barcode, parsed_date, return_note)
        fine_info = res["fine_result"]
        msg = f"Trả sách {res['copy'].barcode} thành công."
        if fine_info["late_days"] > 0:
            if fine_info["fine_vnd"] > 0:
                msg += f" Trễ {fine_info['late_days']} ngày mở cửa -> Phạt {fine_info['fine_vnd']:,}đ & trừ {fine_info['deducted_points']} điểm rèn luyện."
            else:
                msg += f" Trễ {fine_info['late_days']} ngày mở cửa -> Ghi nhận vi phạm trừ {fine_info['deducted_points']} điểm thi đua."
        if res["is_cross_branch"]:
            if res["assigned_reservation"]:
                msg += " Sách được giữ lại chi nhánh trả cho bạn đọc đang chờ."
            else:
                msg += f" Sách chuyển sang Đang vận chuyển về {res['copy'].branch_code}."
        return RedirectResponse(url=f"/desk?msg={quote_plus(msg)}", status_code=303)
    except BusinessError as exc:
        return RedirectResponse(url=f"/desk?err={quote_plus(exc.message)}", status_code=303)


@router.post("/transfers/create")
def create_transfer(
    reservation_id: int = Form(...),
    copy_id: int = Form(...),
    db: Session = Depends(get_db),
    librarian: User = Depends(require_roles("LIBRARIAN")),
):
    """Thủ thư tạo lệnh điều chuyển thủ công cho yêu cầu giữ chỗ ở chi nhánh khác."""
    try:
        TransferService.create_reservation_transfer(db, librarian, reservation_id, copy_id)
        return RedirectResponse(url=f"/desk?msg={quote_plus('Đã tạo lệnh điều chuyển sách')}", status_code=303)
    except BusinessError as exc:
        return RedirectResponse(url=f"/desk?err={quote_plus(exc.message)}", status_code=303)


@router.post("/transfers/{transfer_id}/receive")
def confirm_transfer_received(
    transfer_id: int,
    db: Session = Depends(get_db),
    librarian: User = Depends(require_roles("LIBRARIAN")),
):
    """Thủ thư chi nhánh đích xác nhận đã nhận sách vận chuyển."""
    try:
        TransferService.confirm_received(db, librarian, transfer_id)
        return RedirectResponse(url=f"/desk?msg={quote_plus('Đã xác nhận nhận sách tại chi nhánh')}", status_code=303)
    except BusinessError as exc:
        return RedirectResponse(url=f"/desk?err={quote_plus(exc.message)}", status_code=303)


@router.post("/transfers/{transfer_id}/keep")
def keep_transfer_at_return_branch(
    transfer_id: int,
    db: Session = Depends(get_db),
    librarian: User = Depends(require_roles("LIBRARIAN", "ADMIN")),
):
    """Xác nhận giữ lại sách tại chi nhánh trả (đổi chi nhánh sở hữu)."""
    try:
        TransferService.keep_at_return_branch(db, librarian, transfer_id)
        return RedirectResponse(url=f"/desk?msg={quote_plus('Đã giữ sách lại chi nhánh trả và đổi quyền sở hữu')}", status_code=303)
    except BusinessError as exc:
        return RedirectResponse(url=f"/desk?err={quote_plus(exc.message)}", status_code=303)


@router.post("/fines/{fine_id}/pay")
def pay_fine(
    fine_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("LIBRARIAN", "ACCOUNTANT", "ADMIN")),
):
    """Xác nhận đã thu tiền phạt của Sinh viên."""
    try:
        FineCalculator.pay_fine(db, fine_id, actor)
        return RedirectResponse(url=f"/desk?msg={quote_plus('Đã xác nhận thu tiền phạt')}", status_code=303)
    except BusinessError as exc:
        return RedirectResponse(url=f"/desk?err={quote_plus(exc.message)}", status_code=303)


@router.post("/reservations/expire")
def run_expire_holds(
    db: Session = Depends(get_db),
    librarian: User = Depends(require_roles("LIBRARIAN", "ADMIN")),
):
    """Chạy kiểm tra các lệnh giữ chỗ quá hạn 3 ngày để giải phóng cho người kế tiếp."""
    count = ReservationService.expire_holds(db, actor_code=librarian.user_code)
    return RedirectResponse(url=f"/desk?msg={quote_plus(f'Đã xử lý {count} lệnh giữ chỗ hết hạn')}", status_code=303)


@router.post("/ill/{ill_id}/transition")
def ill_transition(
    ill_id: int,
    new_status: str = Form(...),
    reject_reason: str = Form(default=""),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("LIBRARIAN", "ADMIN")),
):
    """Cập nhật trạng thái vòng đời yêu cầu mượn liên thư viện (CR-1)."""
    try:
        ILLService.transition(db, actor, ill_id, new_status, reject_reason)
        return RedirectResponse(url=f"/ill?msg={quote_plus('Cập nhật trạng thái liên thư viện thành công')}", status_code=303)
    except BusinessError as exc:
        return RedirectResponse(url=f"/ill?err={quote_plus(exc.message)}", status_code=303)
