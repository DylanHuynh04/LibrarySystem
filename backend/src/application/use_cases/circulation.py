"""Circulation, Reservations, Checkout/Return Verification & Inter-branch Transfer use cases."""
from datetime import date, timedelta
from typing import Any, Dict, Optional

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session, joinedload

from backend.src.adapters.outbound.notifications import MultiChannelNotificationAdapter
from backend.src.adapters.outbound.persistence.models import (
    BookModel,
    BranchModel,
    CopyModel,
    FineModel,
    LoanModel,
    ReservationModel,
    TransferRequestModel,
    UserModel,
)
from backend.src.application.use_cases.auth import get_dynamic_qr_card
from backend.src.application.use_cases.common import (
    branch_is_closed_fn,
    clock,
    get_policy_config,
    log_audit,
)
from backend.src.domain.enums import (
    ACTIVE_HOLD_STATUSES,
    CopyStatus,
    HoldStatus,
    LoanStatus,
    READER_ROLES,
    Role,
    TransferReason,
    TransferStatus,
    WAITING_HOLD_STATUSES,
)
from backend.src.domain.exceptions import DomainError
from backend.src.domain.rules.due_date import add_months, shift_to_next_open_day
from backend.src.domain.rules.fine_calculator import calculate_fine
from backend.src.domain.rules.hold_queue import sort_hold_queue

VALID_RETURN_CONDITIONS = {"GOOD", "DAMAGED"}


def _assign_next_or_release_copy(db: Session, copy: CopyModel, actor_code: str) -> Optional[ReservationModel]:
    cfg = get_policy_config(db)
    now = clock.now()
    waiting = (
        db.query(ReservationModel)
        .options(joinedload(ReservationModel.user), joinedload(ReservationModel.book))
        .filter(
            ReservationModel.book_id == copy.book_id,
            ReservationModel.pickup_branch_code == copy.branch_code,
            ReservationModel.status.in_([s.value for s in WAITING_HOLD_STATUSES]),
        )
        .all()
    )
    if not waiting:
        copy.status = CopyStatus.AVAILABLE.value
        return None

    ordered = sort_hold_queue(
        waiting,
        priority_enabled=cfg.lecturer_priority_enabled,
        status_of=lambda r: r.status,
        role_of=lambda r: r.user.role,
        created_at_of=lambda r: r.created_at,
        ready_at_of=lambda r: r.ready_at,
        id_of=lambda r: r.id,
    )
    next_res = ordered[0]
    copy.status = CopyStatus.HELD.value
    next_res.copy_id = copy.id
    next_res.status = HoldStatus.READY_FOR_PICKUP.value
    next_res.ready_at = now
    next_res.expires_at = now + timedelta(days=cfg.hold_expiry_days)
    log_audit(db, actor_code, "HOLD_READY", "Reservation", next_res.id, after_state={"barcode": copy.barcode, "status": "READY_FOR_PICKUP"})
    MultiChannelNotificationAdapter.dispatch(
        db,
        next_res.user.user_code,
        "HOLD_READY",
        f"Sách đã sẵn sàng nhận tại {copy.branch_code}",
        f"Reserved book ready for pickup at {copy.branch_code}",
        f"Bản sách {copy.barcode} ('{next_res.book.title}') đang được giữ cho bạn đến {next_res.expires_at.strftime('%d/%m/%Y %H:%M')}.",
        f"Copy {copy.barcode} ('{next_res.book.title}') is held for you until {next_res.expires_at.strftime('%Y-%m-%d %H:%M')}.",
        {"reservation_id": next_res.id, "barcode": copy.barcode},
    )
    return next_res


def reserve_book(db: Session, user: UserModel, book_id: int, pickup_branch_code: str) -> Dict[str, Any]:
    if user.role not in [r.value for r in READER_ROLES]:
        raise DomainError("FORBIDDEN", "Chỉ Sinh viên và Giảng viên mới được đặt giữ chỗ.", 403, "Only students and lecturers may reserve books.")
    book = db.query(BookModel).filter(BookModel.id == book_id).first()
    if not book:
        raise DomainError("BOOK_NOT_FOUND", "Không tìm thấy đầu sách.", 404, "Book not found.")
    if not db.query(BranchModel).filter(BranchModel.code == pickup_branch_code).first():
        raise DomainError("BRANCH_NOT_FOUND", "Chi nhánh nhận không hợp lệ.", 400, "Invalid pickup branch.")

    existing = (
        db.query(ReservationModel)
        .filter(
            ReservationModel.user_id == user.id,
            ReservationModel.book_id == book_id,
            ReservationModel.status.in_([s.value for s in ACTIVE_HOLD_STATUSES]),
        )
        .first()
    )
    if existing:
        raise DomainError("HOLD_DUPLICATE", "Bạn đã có lệnh giữ chỗ đang hoạt động cho đầu sách này.", 409, "You already have an active hold for this book.")

    active_loan = (
        db.query(LoanModel)
        .join(CopyModel, LoanModel.copy_id == CopyModel.id)
        .filter(LoanModel.user_id == user.id, CopyModel.book_id == book_id, LoanModel.status == LoanStatus.ON_LOAN.value)
        .first()
    )
    if active_loan:
        raise DomainError("HOLD_ALREADY_BORROWED", "Bạn đang mượn một bản của đầu sách này, không thể đặt giữ chỗ.", 409, "You are currently borrowing a copy of this book.")

    avail_copies = db.query(CopyModel).filter(CopyModel.book_id == book_id, CopyModel.status == CopyStatus.AVAILABLE.value).all()
    if not avail_copies:
        raise DomainError("HOLD_NO_AVAILABLE_COPY", "Sách hiện không có bản Khả dụng (sách đang mượn không được đặt giữ chỗ).", 409, "No available copies to reserve (on-loan books cannot be reserved).")

    now = clock.now()
    cfg = get_policy_config(db)
    local_copy = next((c for c in avail_copies if c.branch_code == pickup_branch_code), None)
    if local_copy:
        local_copy.status = CopyStatus.HELD.value
        res = ReservationModel(
            user_id=user.id,
            book_id=book_id,
            copy_id=local_copy.id,
            pickup_branch_code=pickup_branch_code,
            status=HoldStatus.READY_FOR_PICKUP.value,
            created_at=now,
            ready_at=now,
            expires_at=now + timedelta(days=cfg.hold_expiry_days),
        )
    else:
        res = ReservationModel(
            user_id=user.id,
            book_id=book_id,
            copy_id=None,
            pickup_branch_code=pickup_branch_code,
            status=HoldStatus.PENDING_TRANSFER.value,
            created_at=now,
        )
    db.add(res)
    db.flush()
    log_audit(db, user.user_code, "CREATE_RESERVATION", "Reservation", res.id, after_state={"book_id": book_id, "branch": pickup_branch_code, "status": res.status})
    if res.status == HoldStatus.READY_FOR_PICKUP.value:
        MultiChannelNotificationAdapter.dispatch(
            db,
            user.user_code,
            "HOLD_READY",
            f"Giữ chỗ thành công tại {pickup_branch_code}",
            f"Hold confirmed at {pickup_branch_code}",
            f"Sách '{book.title}' đang được giữ cho bạn đến {res.expires_at.strftime('%d/%m/%Y %H:%M')}.",
            f"'{book.title}' is ready for pickup until {res.expires_at.strftime('%Y-%m-%d %H:%M')}.",
        )
    db.commit()
    db.refresh(res)
    return {
        "id": res.id,
        "book_id": res.book_id,
        "book_title": book.title,
        "copy_barcode": local_copy.barcode if local_copy else None,
        "pickup_branch_code": res.pickup_branch_code,
        "status": res.status,
        "created_at": res.created_at.isoformat(),
        "expires_at": res.expires_at.isoformat() if res.expires_at else None,
    }


def cancel_reservation(db: Session, user: UserModel, res_id: int) -> Dict[str, Any]:
    res = db.query(ReservationModel).filter(ReservationModel.id == res_id).first()
    if not res:
        raise DomainError("HOLD_NOT_FOUND", "Không tìm thấy lệnh giữ chỗ.", 404, "Reservation not found.")
    if user.role in [r.value for r in READER_ROLES] and res.user_id != user.id:
        raise DomainError("FORBIDDEN", "Bạn không có quyền hủy lệnh giữ chỗ của người khác.", 403, "Cannot cancel another user's reservation.")
    if user.role == Role.LIBRARIAN.value and user.branch_code and res.pickup_branch_code != user.branch_code and res.status == HoldStatus.READY_FOR_PICKUP.value:
        raise DomainError("BRANCH_ACCESS_DENIED", "Thủ thư chỉ được hủy lệnh giữ chỗ tại chi nhánh mình.", 403, "Librarians may only cancel holds for their own branch.")
    if res.status not in [s.value for s in ACTIVE_HOLD_STATUSES]:
        raise DomainError("HOLD_NOT_CANCELLABLE", "Lệnh giữ chỗ này không thể hủy.", 409, "Reservation cannot be cancelled.")
    res.status = HoldStatus.CANCELLED.value
    if res.copy_id:
        copy = db.query(CopyModel).filter(CopyModel.id == res.copy_id).first()
        if copy and copy.status == CopyStatus.HELD.value:
            _assign_next_or_release_copy(db, copy, user.user_code)
    log_audit(db, user.user_code, "CANCEL_RESERVATION", "Reservation", res.id, after_state={"status": "CANCELLED"})
    db.commit()
    return {"id": res.id, "status": res.status}


def expire_holds(db: Session, actor_code: str = "SYSTEM") -> int:
    now = clock.now()
    expired = (
        db.query(ReservationModel)
        .filter(ReservationModel.status == HoldStatus.READY_FOR_PICKUP.value, ReservationModel.expires_at < now)
        .all()
    )
    count = 0
    for res in expired:
        res.status = HoldStatus.EXPIRED.value
        if res.copy_id:
            copy = db.query(CopyModel).filter(CopyModel.id == res.copy_id).first()
            if copy and copy.status == CopyStatus.HELD.value:
                _assign_next_or_release_copy(db, copy, actor_code)
        log_audit(db, actor_code, "EXPIRE_RESERVATION", "Reservation", res.id, {"status": "READY_FOR_PICKUP"}, {"status": "EXPIRED"})
        count += 1
    if count:
        db.commit()
    return count


def preview_checkout(
    db: Session,
    librarian: UserModel,
    borrower_code: str,
    barcode: str,
) -> Dict[str, Any]:
    if librarian.role not in (Role.LIBRARIAN.value, Role.ADMIN.value):
        raise DomainError("FORBIDDEN", "Chỉ Thủ thư chi nhánh hoặc Admin mới được kiểm tra thông tin mượn.", 403, "Only branch librarians or admin may preview checkouts.")
    b_code = (borrower_code or "").strip().upper()
    c_barcode = (barcode or "").strip().upper()

    borrower = db.query(UserModel).filter(UserModel.user_code == b_code, UserModel.is_active == True).first()
    if not borrower or borrower.role not in [r.value for r in READER_ROLES]:
        raise DomainError("BORROWER_NOT_FOUND", "Không tìm thấy bạn đọc hợp lệ (SV/GV).", 404, "Valid borrower (student/lecturer) not found.")

    copy = db.query(CopyModel).options(joinedload(CopyModel.book)).filter(CopyModel.barcode == c_barcode).first()
    if not copy:
        raise DomainError("COPY_NOT_FOUND", f"Không tìm thấy mã vạch {c_barcode}.", 404, f"Copy barcode {c_barcode} not found.")
    if librarian.role == Role.LIBRARIAN.value and copy.branch_code != librarian.branch_code:
        raise DomainError("BRANCH_ACCESS_DENIED", f"Bản sách thuộc chi nhánh {copy.branch_code}, không thể cho mượn tại {librarian.branch_code}.", 403, f"Copy belongs to {copy.branch_code}, cannot check out at {librarian.branch_code}.")

    effective_branch = copy.branch_code if librarian.role == Role.ADMIN.value else librarian.branch_code
    cfg = get_policy_config(db)
    max_books = cfg.student_max_books if borrower.role == Role.STUDENT.value else cfg.lecturer_max_books
    active_count = db.query(LoanModel).filter(LoanModel.user_id == borrower.id, LoanModel.status == LoanStatus.ON_LOAN.value).count()
    today = clock.today()
    months = cfg.student_loan_months if borrower.role == Role.STUDENT.value else cfg.lecturer_loan_months
    due_date, shifted = shift_to_next_open_day(add_months(today, months), branch_is_closed_fn(db, effective_branch))

    return {
        "borrower_code": borrower.user_code,
        "borrower_name": borrower.full_name,
        "borrower_role": borrower.role,
        "active_loans": active_count,
        "max_loans": max_books,
        "barcode": copy.barcode,
        "book_title": copy.book.title,
        "copy_status": copy.status,
        "due_date": due_date.isoformat(),
        "due_date_shifted": shifted,
    }


def checkout_book(
    db: Session,
    librarian: UserModel,
    borrower_code: str,
    barcode: str,
    idempotency_key: Optional[str] = None,
) -> Dict[str, Any]:
    if librarian.role not in (Role.LIBRARIAN.value, Role.ADMIN.value):
        raise DomainError("FORBIDDEN", "Chỉ Thủ thư chi nhánh hoặc Admin mới được cho mượn tại quầy.", 403, "Only branch librarians or admin can check out books.")
    if idempotency_key:
        existing = db.query(LoanModel).filter(LoanModel.idempotency_key == idempotency_key).first()
        if existing:
            return {"loan_id": existing.id, "due_date": existing.due_date.isoformat(), "idempotent_replay": True, "due_date_shifted": False}

    b_code = (borrower_code or "").strip().upper()
    c_barcode = (barcode or "").strip().upper()
    borrower = db.query(UserModel).filter(UserModel.user_code == b_code, UserModel.is_active == True).first()
    if not borrower or borrower.role not in [r.value for r in READER_ROLES]:
        raise DomainError("BORROWER_NOT_FOUND", "Không tìm thấy bạn đọc hợp lệ (SV/GV).", 404, "Valid borrower (student/lecturer) not found.")

    copy = db.query(CopyModel).options(joinedload(CopyModel.book)).filter(CopyModel.barcode == c_barcode).first()
    if not copy:
        raise DomainError("COPY_NOT_FOUND", f"Không tìm thấy mã vạch {c_barcode}.", 404, f"Copy barcode {c_barcode} not found.")
    if librarian.role == Role.LIBRARIAN.value and copy.branch_code != librarian.branch_code:
        raise DomainError("BRANCH_ACCESS_DENIED", f"Bản sách thuộc chi nhánh {copy.branch_code}, không thể cho mượn tại {librarian.branch_code}.", 403, f"Copy belongs to {copy.branch_code}, cannot check out at {librarian.branch_code}.")
    effective_branch = copy.branch_code if librarian.role == Role.ADMIN.value else librarian.branch_code

    matched_hold: Optional[ReservationModel] = None
    if copy.status == CopyStatus.AVAILABLE.value:
        pass
    elif copy.status == CopyStatus.HELD.value:
        matched_hold = (
            db.query(ReservationModel)
            .filter(ReservationModel.copy_id == copy.id, ReservationModel.status == HoldStatus.READY_FOR_PICKUP.value)
            .first()
        )
        if not matched_hold or matched_hold.user_id != borrower.id:
            raise DomainError("COPY_HELD_OTHER", "Bản sách đang được giữ chỗ cho bạn đọc khác.", 409, "Copy is held for another reader.")
    else:
        raise DomainError("COPY_NOT_AVAILABLE", f"Bản sách đang ở trạng thái {copy.status}, không thể cho mượn.", 409, f"Copy is currently {copy.status} and unavailable.")

    cfg = get_policy_config(db)
    max_books = cfg.student_max_books if borrower.role == Role.STUDENT.value else cfg.lecturer_max_books
    active_count = db.query(LoanModel).filter(LoanModel.user_id == borrower.id, LoanModel.status == LoanStatus.ON_LOAN.value).count()
    if active_count >= max_books:
        raise DomainError("LOAN_LIMIT_REACHED", f"Đã đạt giới hạn tối đa {max_books} cuốn đang mượn.", 400, f"Maximum active loan limit ({max_books}) reached.")

    expected_status = copy.status
    updated = (
        db.query(CopyModel)
        .filter(and_(CopyModel.id == copy.id, CopyModel.status == expected_status))
        .update({"status": CopyStatus.ON_LOAN.value}, synchronize_session=False)
    )
    if updated == 0:
        db.rollback()
        raise DomainError("CONCURRENCY_CONFLICT", "Bản sách vừa được thao tác bởi người khác.", 409, "Copy was just modified by another request.")

    now = clock.now()
    today = now.date()
    months = cfg.student_loan_months if borrower.role == Role.STUDENT.value else cfg.lecturer_loan_months
    raw_due = add_months(today, months)
    due_date, shifted = shift_to_next_open_day(raw_due, branch_is_closed_fn(db, effective_branch))

    loan = LoanModel(
        user_id=borrower.id,
        copy_id=copy.id,
        borrow_branch_code=effective_branch,
        borrow_date=today,
        due_date=due_date,
        status=LoanStatus.ON_LOAN.value,
        idempotency_key=idempotency_key,
        borrowed_at_hour=now.hour,
    )
    db.add(loan)
    if matched_hold:
        matched_hold.status = HoldStatus.FULFILLED.value
    db.flush()
    log_audit(db, librarian.user_code, "CHECKOUT", "Loan", loan.id, {"copy_status": expected_status}, {"borrower": borrower.user_code, "barcode": copy.barcode, "due_date": due_date.isoformat()})
    MultiChannelNotificationAdapter.dispatch(
        db,
        borrower.user_code,
        "CHECKOUT",
        f"Mượn sách thành công: {copy.book.title}",
        f"Book checked out: {copy.book.title}",
        f"Mã vạch {copy.barcode} tại {effective_branch}. Hạn trả: {due_date.strftime('%d/%m/%Y')}.",
        f"Copy {copy.barcode} at {effective_branch}. Due date: {due_date.isoformat()}.",
    )
    db.commit()
    return {
        "loan_id": loan.id,
        "borrower_code": borrower.user_code,
        "barcode": copy.barcode,
        "book_title": copy.book.title,
        "borrow_date": today.isoformat(),
        "due_date": due_date.isoformat(),
        "due_date_shifted": shifted,
        "idempotent_replay": False,
    }


def preview_return(
    db: Session,
    librarian: UserModel,
    barcode: str,
    return_date: Optional[date] = None,
) -> Dict[str, Any]:
    if librarian.role not in (Role.LIBRARIAN.value, Role.ADMIN.value):
        raise DomainError("FORBIDDEN", "Chỉ Thủ thư chi nhánh hoặc Admin mới được kiểm tra trả sách.", 403, "Only branch librarians or admin may preview returns.")
    c_barcode = (barcode or "").strip().upper()
    copy = db.query(CopyModel).options(joinedload(CopyModel.book)).filter(CopyModel.barcode == c_barcode).first()
    if not copy:
        raise DomainError("COPY_NOT_FOUND", f"Không tìm thấy mã vạch {c_barcode}.", 404, f"Copy barcode {c_barcode} not found.")
    if copy.status != CopyStatus.ON_LOAN.value:
        raise DomainError("COPY_NOT_ON_LOAN", "Bản sách hiện không ở trạng thái đang mượn.", 409, "Copy is not currently on loan.")

    loan = db.query(LoanModel).options(joinedload(LoanModel.user)).filter(LoanModel.copy_id == copy.id, LoanModel.status == LoanStatus.ON_LOAN.value).first()
    if not loan:
        raise DomainError("LOAN_NOT_FOUND", "Không tìm thấy khoản mượn đang mở.", 404, "Active loan not found.")

    effective_branch = librarian.branch_code or copy.branch_code
    today = clock.today()
    actual_date = return_date or today
    if actual_date > today:
        raise DomainError("INVALID_RETURN_DATE", "Ngày trả thực tế không được ở tương lai.", 400, "Return date cannot be in the future.")
    if actual_date < loan.borrow_date:
        raise DomainError("INVALID_RETURN_DATE", "Ngày trả thực tế không được trước ngày mượn.", 400, "Return date cannot be before borrow date.")

    cfg = get_policy_config(db)
    fine_calc = calculate_fine(loan.user.role, loan.due_date, actual_date, branch_is_closed_fn(db, effective_branch), cfg)

    return {
        "loan_id": loan.id,
        "barcode": copy.barcode,
        "book_title": copy.book.title,
        "home_branch_code": copy.branch_code,
        "borrower_code": loan.user.user_code,
        "borrower_name": loan.user.full_name,
        "borrower_role": loan.user.role,
        "borrow_date": loan.borrow_date.isoformat(),
        "due_date": loan.due_date.isoformat(),
        "actual_return_date": actual_date.isoformat(),
        "is_cross_branch": effective_branch != copy.branch_code,
        "requires_offline_note": actual_date < today,
        "late_days": fine_calc.late_days,
        "fine_vnd": fine_calc.fine_vnd,
        "deducted_points": fine_calc.deducted_points,
        "point_type": fine_calc.point_type,
    }


def return_book(
    db: Session,
    librarian: UserModel,
    barcode: str,
    return_date: Optional[date] = None,
    return_note: Optional[str] = None,
    condition: str = "GOOD",
) -> Dict[str, Any]:
    if librarian.role not in (Role.LIBRARIAN.value, Role.ADMIN.value):
        raise DomainError("FORBIDDEN", "Chỉ Thủ thư chi nhánh hoặc Admin mới được thực hiện trả sách.", 403, "Only branch librarians or admin may return books.")
    clean_condition = (condition or "GOOD").strip().upper()
    if clean_condition not in VALID_RETURN_CONDITIONS:
        raise DomainError("INVALID_RETURN_CONDITION", "Tình trạng sách trả phải là GOOD hoặc DAMAGED.", 400, "Return condition must be GOOD or DAMAGED.")
    if clean_condition == "DAMAGED" and not (return_note and return_note.strip()):
        raise DomainError("DAMAGE_NOTE_REQUIRED", "Trả sách có hư hại bắt buộc nhập ghi chú tình trạng.", 400, "Damaged book returns require a condition note.")

    c_barcode = (barcode or "").strip().upper()
    copy = db.query(CopyModel).options(joinedload(CopyModel.book)).filter(CopyModel.barcode == c_barcode).first()
    if not copy:
        raise DomainError("COPY_NOT_FOUND", f"Không tìm thấy mã vạch {c_barcode}.", 404, f"Copy barcode {c_barcode} not found.")
    if copy.status != CopyStatus.ON_LOAN.value:
        raise DomainError("COPY_NOT_ON_LOAN", "Bản sách hiện không ở trạng thái đang mượn.", 409, "Copy is not currently on loan.")

    loan = db.query(LoanModel).options(joinedload(LoanModel.user)).filter(LoanModel.copy_id == copy.id, LoanModel.status == LoanStatus.ON_LOAN.value).first()
    if not loan:
        raise DomainError("LOAN_NOT_FOUND", "Không tìm thấy khoản mượn đang mở.", 404, "Active loan not found.")

    effective_branch = librarian.branch_code or copy.branch_code
    today = clock.today()
    actual_date = return_date or today
    if actual_date > today:
        raise DomainError("INVALID_RETURN_DATE", "Ngày trả thực tế không được ở tương lai.", 400, "Return date cannot be in the future.")
    if actual_date < loan.borrow_date:
        raise DomainError("INVALID_RETURN_DATE", "Ngày trả thực tế không được trước ngày mượn.", 400, "Return date cannot be before borrow date.")
    if actual_date < today and not (return_note and return_note.strip()):
        raise DomainError("OFFLINE_NOTE_REQUIRED", "Trả bù biên bản giấy bắt buộc nhập Ghi chú kèm số biên bản.", 400, "Backdated offline returns require a note with the paper slip number.")

    cfg = get_policy_config(db)
    fine_calc = calculate_fine(loan.user.role, loan.due_date, actual_date, branch_is_closed_fn(db, effective_branch), cfg)

    if fine_calc.violation:
        db.add(
            FineModel(
                loan_id=loan.id,
                user_id=loan.user_id,
                late_days=fine_calc.late_days,
                amount_vnd=fine_calc.fine_vnd,
                deducted_points=fine_calc.deducted_points,
                point_type=fine_calc.point_type,
                paid=(fine_calc.fine_vnd == 0),
                created_at=clock.now(),
            )
        )
        MultiChannelNotificationAdapter.dispatch(
            db,
            loan.user.user_code,
            "FINE_CREATED",
            f"Phát sinh vi phạm trả trễ ({fine_calc.late_days} ngày mở cửa)",
            f"Overdue violation recorded ({fine_calc.late_days} open days)",
            f"Tiền phạt: {fine_calc.fine_vnd:,}đ · Trừ {fine_calc.deducted_points} điểm ({fine_calc.point_type}).",
            f"Fine: {fine_calc.fine_vnd:,} VND · Deducted {fine_calc.deducted_points} pts ({fine_calc.point_type}).",
        )

    loan.status = LoanStatus.RETURNED.value
    loan.return_date = actual_date
    loan.return_branch_code = effective_branch
    note_text = return_note.strip() if return_note and return_note.strip() else None
    if clean_condition == "DAMAGED":
        loan.return_note = f"[DAMAGED] {note_text}"
    else:
        loan.return_note = note_text

    is_cross_branch = effective_branch != copy.branch_code
    kept_for_hold = False
    transfer_id = None
    if is_cross_branch:
        waiting_local = (
            db.query(ReservationModel)
            .filter(
                ReservationModel.book_id == copy.book_id,
                ReservationModel.pickup_branch_code == effective_branch,
                ReservationModel.status.in_([s.value for s in WAITING_HOLD_STATUSES]),
            )
            .first()
        )
        if waiting_local:
            copy.branch_code = effective_branch
            _assign_next_or_release_copy(db, copy, librarian.user_code)
            kept_for_hold = True
        else:
            copy.status = CopyStatus.IN_TRANSIT.value
            tr = TransferRequestModel(
                copy_id=copy.id,
                from_branch_code=effective_branch,
                to_branch_code=copy.branch_code,
                reason=TransferReason.CROSS_BRANCH_RETURN.value,
                status=TransferStatus.IN_TRANSIT.value,
                created_by=librarian.user_code,
                created_at=clock.now(),
            )
            db.add(tr)
            db.flush()
            transfer_id = tr.id
    else:
        _assign_next_or_release_copy(db, copy, librarian.user_code)

    log_audit(
        db,
        librarian.user_code,
        "RETURN",
        "Loan",
        loan.id,
        {"status": "ON_LOAN"},
        {
            "status": "RETURNED",
            "copy_status": copy.status,
            "condition": clean_condition,
            "late_days": fine_calc.late_days,
            "fine_vnd": fine_calc.fine_vnd,
        },
        loan.return_note,
    )
    db.commit()
    return {
        "loan_id": loan.id,
        "barcode": copy.barcode,
        "copy_status": copy.status,
        "condition": clean_condition,
        "is_cross_branch": is_cross_branch,
        "kept_for_local_hold": kept_for_hold,
        "transfer_id": transfer_id,
        "late_days": fine_calc.late_days,
        "fine_vnd": fine_calc.fine_vnd,
        "deducted_points": fine_calc.deducted_points,
        "point_type": fine_calc.point_type,
    }


def renew_loan(db: Session, user: UserModel, loan_id: int) -> Dict[str, Any]:
    if user.role != Role.LECTURER.value:
        raise DomainError("RENEW_FORBIDDEN_STUDENT", "Chỉ Giảng viên mới được gia hạn sách giấy.", 403, "Only lecturers may renew print book loans.")
    loan = db.query(LoanModel).options(joinedload(LoanModel.copy)).filter(LoanModel.id == loan_id).first()
    if not loan:
        raise DomainError("LOAN_NOT_FOUND", "Không tìm thấy khoản mượn.", 404, "Loan not found.")
    if loan.user_id != user.id:
        raise DomainError("FORBIDDEN", "Bạn không có quyền gia hạn khoản mượn của người khác.", 403, "Cannot renew another user's loan.")
    if loan.status != LoanStatus.ON_LOAN.value:
        raise DomainError("LOAN_CLOSED", "Khoản mượn đã trả, không thể gia hạn.", 409, "Loan already returned.")
    if clock.today() > loan.due_date:
        raise DomainError("LOAN_OVERDUE", "Sách đã quá hạn, không thể gia hạn.", 400, "Overdue loans cannot be renewed.")

    cfg = get_policy_config(db)
    if loan.renew_count >= cfg.lecturer_max_renewals:
        raise DomainError("RENEW_LIMIT_REACHED", f"Đã đạt giới hạn gia hạn ({cfg.lecturer_max_renewals} lần).", 400, f"Maximum renewals ({cfg.lecturer_max_renewals}) reached.")

    waiting = (
        db.query(ReservationModel)
        .filter(
            ReservationModel.book_id == loan.copy.book_id,
            ReservationModel.status.in_([s.value for s in WAITING_HOLD_STATUSES]),
        )
        .count()
    )
    if waiting > 0:
        raise DomainError("RENEW_BLOCKED_BY_QUEUE", "Không thể gia hạn vì đang có bạn đọc khác chờ giữ chỗ.", 409, "Cannot renew while other readers are waiting in the hold queue.")

    old_due = loan.due_date
    raw_new = add_months(loan.due_date, cfg.lecturer_loan_months)
    new_due, shifted = shift_to_next_open_day(raw_new, branch_is_closed_fn(db, loan.borrow_branch_code))
    loan.due_date = new_due
    loan.renew_count += 1
    log_audit(db, user.user_code, "RENEW_LOAN", "Loan", loan.id, {"due_date": old_due.isoformat()}, {"due_date": new_due.isoformat(), "renew_count": loan.renew_count})
    db.commit()
    return {"loan_id": loan.id, "due_date": new_due.isoformat(), "renew_count": loan.renew_count, "due_date_shifted": shifted}


def get_reader_overview(db: Session, user: UserModel) -> Dict[str, Any]:
    cfg = get_policy_config(db)
    today = clock.today()
    loans = (
        db.query(LoanModel)
        .options(joinedload(LoanModel.copy).joinedload(CopyModel.book), joinedload(LoanModel.fine))
        .filter(LoanModel.user_id == user.id)
        .order_by(LoanModel.status.asc(), LoanModel.due_date.asc())
        .all()
    )
    loan_items = []
    for ln in loans:
        waiting = (
            db.query(ReservationModel)
            .filter(
                ReservationModel.book_id == ln.copy.book_id,
                ReservationModel.status.in_([s.value for s in WAITING_HOLD_STATUSES]),
            )
            .count()
        )
        can_renew = (
            user.role == Role.LECTURER.value
            and ln.status == LoanStatus.ON_LOAN.value
            and today <= ln.due_date
            and ln.renew_count < cfg.lecturer_max_renewals
            and waiting == 0
        )
        loan_items.append(
            {
                "id": ln.id,
                "book_id": ln.copy.book_id,
                "book_title": ln.copy.book.title,
                "book_author": ln.copy.book.author,
                "barcode": ln.copy.barcode,
                "borrow_branch_code": ln.borrow_branch_code,
                "return_branch_code": ln.return_branch_code,
                "borrow_date": ln.borrow_date.isoformat(),
                "due_date": ln.due_date.isoformat(),
                "return_date": ln.return_date.isoformat() if ln.return_date else None,
                "renew_count": ln.renew_count,
                "status": ln.status,
                "is_overdue": ln.status == LoanStatus.ON_LOAN.value and today > ln.due_date,
                "can_renew": can_renew,
                "fine_vnd": ln.fine.amount_vnd if ln.fine else 0,
            }
        )

    holds = (
        db.query(ReservationModel)
        .options(joinedload(ReservationModel.book), joinedload(ReservationModel.copy))
        .filter(ReservationModel.user_id == user.id)
        .order_by(ReservationModel.created_at.desc())
        .all()
    )
    fines = (
        db.query(FineModel)
        .options(joinedload(FineModel.loan).joinedload(LoanModel.copy).joinedload(CopyModel.book))
        .filter(FineModel.user_id == user.id)
        .order_by(FineModel.created_at.desc())
        .all()
    )
    return {
        "loans": loan_items,
        "reservations": [
            {
                "id": r.id,
                "book_id": r.book_id,
                "book_title": r.book.title,
                "copy_barcode": r.copy.barcode if r.copy else None,
                "pickup_branch_code": r.pickup_branch_code,
                "status": r.status,
                "created_at": r.created_at.isoformat(),
                "expires_at": r.expires_at.isoformat() if r.expires_at else None,
            }
            for r in holds
        ],
        "fines": [
            {
                "id": f.id,
                "loan_id": f.loan_id,
                "book_title": f.loan.copy.book.title if f.loan and f.loan.copy and f.loan.copy.book else "",
                "barcode": f.loan.copy.barcode if f.loan and f.loan.copy else "",
                "late_days": f.late_days,
                "amount_vnd": f.amount_vnd,
                "deducted_points": f.deducted_points,
                "point_type": f.point_type,
                "paid": f.paid,
                "created_at": f.created_at.isoformat(),
            }
            for f in fines
        ],
        "qr_card": get_dynamic_qr_card(user),
    }


def pay_fine(db: Session, actor: UserModel, fine_id: int) -> Dict[str, Any]:
    if actor.role not in (Role.LIBRARIAN.value, Role.ACCOUNTANT.value, Role.ADMIN.value):
        raise DomainError("FORBIDDEN", "Bạn không có quyền thu tiền phạt.", 403, "You do not have permission to collect fines.")
    fine = db.query(FineModel).options(joinedload(FineModel.loan)).filter(FineModel.id == fine_id).first()
    if not fine:
        raise DomainError("FINE_NOT_FOUND", "Không tìm thấy khoản phạt.", 404, "Fine not found.")
    if actor.role == Role.LIBRARIAN.value and fine.loan and fine.loan.return_branch_code and fine.loan.return_branch_code != actor.branch_code:
        raise DomainError("BRANCH_ACCESS_DENIED", f"Thủ thư chỉ được thu khoản phạt tại chi nhánh {actor.branch_code}.", 403, f"Librarians may only collect fines at {actor.branch_code}.")
    if fine.paid:
        raise DomainError("FINE_ALREADY_PAID", "Khoản phạt này đã được thanh toán.", 409, "Fine has already been paid.")
    fine.paid = True
    fine.paid_at = clock.now()
    fine.paid_by = actor.user_code
    log_audit(db, actor.user_code, "PAY_FINE", "Fine", fine.id, {"paid": False}, {"paid": True, "amount_vnd": fine.amount_vnd})
    db.commit()
    return {"id": fine.id, "paid": True, "paid_by": actor.user_code}


def get_desk_overview(db: Session, librarian: UserModel, branch_override: Optional[str] = None) -> Dict[str, Any]:
    if librarian.role == Role.ADMIN.value:
        branch = (branch_override or "CN10").strip().upper()
    elif librarian.role == Role.LIBRARIAN.value and librarian.branch_code:
        branch = librarian.branch_code
    else:
        raise DomainError("FORBIDDEN", "Chỉ Thủ thư chi nhánh hoặc Admin mới được truy cập quầy lưu thông.", 403, "Branch librarian or admin access required.")
    pending_res = (
        db.query(ReservationModel)
        .options(joinedload(ReservationModel.book), joinedload(ReservationModel.user))
        .filter(ReservationModel.status == HoldStatus.PENDING_TRANSFER.value)
        .order_by(ReservationModel.created_at.asc())
        .all()
    )
    pending_items = []
    for r in pending_res:
        local_avail = (
            db.query(CopyModel)
            .filter(CopyModel.book_id == r.book_id, CopyModel.branch_code == branch, CopyModel.status == CopyStatus.AVAILABLE.value)
            .all()
        )
        pending_items.append(
            {
                "id": r.id,
                "user_code": r.user.user_code,
                "book_title": r.book.title,
                "pickup_branch_code": r.pickup_branch_code,
                "created_at": r.created_at.isoformat(),
                "local_available_copies": [{"id": c.id, "barcode": c.barcode} for c in local_avail],
            }
        )
    transfers = (
        db.query(TransferRequestModel)
        .options(joinedload(TransferRequestModel.copy).joinedload(CopyModel.book))
        .filter(
            TransferRequestModel.status == TransferStatus.IN_TRANSIT.value,
            or_(TransferRequestModel.from_branch_code == branch, TransferRequestModel.to_branch_code == branch),
        )
        .order_by(TransferRequestModel.created_at.desc())
        .all()
    )
    ready_holds = (
        db.query(ReservationModel)
        .options(joinedload(ReservationModel.user), joinedload(ReservationModel.book), joinedload(ReservationModel.copy))
        .filter(ReservationModel.pickup_branch_code == branch, ReservationModel.status == HoldStatus.READY_FOR_PICKUP.value)
        .order_by(ReservationModel.expires_at.asc())
        .all()
    )
    unpaid_fines = (
        db.query(FineModel)
        .join(LoanModel, FineModel.loan_id == LoanModel.id)
        .options(joinedload(FineModel.user), joinedload(FineModel.loan).joinedload(LoanModel.copy).joinedload(CopyModel.book))
        .filter(FineModel.paid == False, LoanModel.return_branch_code == branch)
        .order_by(FineModel.created_at.desc())
        .all()
    )
    return {
        "branch_code": branch,
        "pending_transfers": pending_items,
        "transfers": [
            {
                "id": t.id,
                "barcode": t.copy.barcode,
                "book_title": t.copy.book.title,
                "from_branch_code": t.from_branch_code,
                "to_branch_code": t.to_branch_code,
                "reason": t.reason,
                "status": t.status,
                "created_at": t.created_at.isoformat(),
            }
            for t in transfers
        ],
        "ready_holds": [
            {
                "id": r.id,
                "user_code": r.user.user_code,
                "book_title": r.book.title,
                "copy_barcode": r.copy.barcode if r.copy else None,
                "expires_at": r.expires_at.isoformat() if r.expires_at else None,
            }
            for r in ready_holds
        ],
        "unpaid_fines": [
            {
                "id": f.id,
                "user_code": f.user.user_code,
                "book_title": f.loan.copy.book.title if f.loan and f.loan.copy else "",
                "barcode": f.loan.copy.barcode if f.loan and f.loan.copy else "",
                "late_days": f.late_days,
                "amount_vnd": f.amount_vnd,
                "created_at": f.created_at.isoformat(),
            }
            for f in unpaid_fines
        ],
    }


def create_transfer(db: Session, librarian: UserModel, reservation_id: int, copy_id: int) -> Dict[str, Any]:
    if librarian.role not in (Role.LIBRARIAN.value, Role.ADMIN.value):
        raise DomainError("FORBIDDEN", "Chỉ Thủ thư hoặc Admin mới được tạo lệnh điều chuyển.", 403, "Only librarians or admin may create transfers.")
    res = db.query(ReservationModel).filter(ReservationModel.id == reservation_id).first()
    if not res or res.status not in [s.value for s in WAITING_HOLD_STATUSES]:
        raise DomainError("HOLD_INVALID_STATE", "Lệnh giữ chỗ không ở trạng thái chờ điều chuyển.", 409, "Reservation is not awaiting transfer.")
    copy = db.query(CopyModel).filter(CopyModel.id == copy_id).first()
    if not copy or copy.book_id != res.book_id:
        raise DomainError("COPY_MISMATCH", "Bản sách không khớp với đầu sách giữ chỗ.", 400, "Copy does not match reserved book.")
    if librarian.role == Role.LIBRARIAN.value and copy.branch_code != librarian.branch_code:
        raise DomainError("BRANCH_ACCESS_DENIED", "Chỉ được xuất điều chuyển bản sách tại chi nhánh mình.", 403, "May only dispatch copies from your branch.")
    if copy.status != CopyStatus.AVAILABLE.value:
        raise DomainError("COPY_NOT_AVAILABLE", "Bản sách không ở trạng thái khả dụng.", 409, "Copy is not available.")

    copy.status = CopyStatus.IN_TRANSIT.value
    res.copy_id = copy.id
    res.status = HoldStatus.PENDING_TRANSFER.value
    tr = TransferRequestModel(
        copy_id=copy.id,
        from_branch_code=copy.branch_code,
        to_branch_code=res.pickup_branch_code,
        reservation_id=res.id,
        reason=TransferReason.RESERVATION.value,
        status=TransferStatus.IN_TRANSIT.value,
        created_by=librarian.user_code,
        created_at=clock.now(),
    )
    db.add(tr)
    db.flush()
    log_audit(db, librarian.user_code, "CREATE_TRANSFER", "TransferRequest", tr.id, after_state={"barcode": copy.barcode, "to": tr.to_branch_code})
    db.commit()
    return {"id": tr.id, "status": tr.status}


def confirm_transfer_received(db: Session, librarian: UserModel, transfer_id: int) -> Dict[str, Any]:
    if librarian.role not in (Role.LIBRARIAN.value, Role.ADMIN.value):
        raise DomainError("FORBIDDEN", "Chỉ Thủ thư hoặc Admin mới được xác nhận nhận sách.", 403, "Only librarians or admin may confirm receipt.")
    tr = db.query(TransferRequestModel).options(joinedload(TransferRequestModel.copy)).filter(TransferRequestModel.id == transfer_id).first()
    if not tr:
        raise DomainError("TRANSFER_NOT_FOUND", "Không tìm thấy lệnh điều chuyển.", 404, "Transfer not found.")
    if librarian.role == Role.LIBRARIAN.value and tr.to_branch_code != librarian.branch_code:
        raise DomainError("BRANCH_ACCESS_DENIED", f"Chỉ Thủ thư chi nhánh {tr.to_branch_code} mới được xác nhận nhận.", 403, f"Only {tr.to_branch_code} librarian may confirm receipt.")
    if tr.status != TransferStatus.IN_TRANSIT.value:
        raise DomainError("TRANSFER_CLOSED", "Lệnh điều chuyển đã được xử lý.", 409, "Transfer already resolved.")

    now = clock.now()
    copy = tr.copy
    copy.branch_code = tr.to_branch_code
    tr.status = TransferStatus.RECEIVED.value
    tr.confirmed_by = librarian.user_code
    tr.resolved_at = now
    if tr.reservation_id:
        res = db.query(ReservationModel).filter(ReservationModel.id == tr.reservation_id).first()
        if res and res.status in [s.value for s in WAITING_HOLD_STATUSES]:
            cfg = get_policy_config(db)
            copy.status = CopyStatus.HELD.value
            res.copy_id = copy.id
            res.status = HoldStatus.READY_FOR_PICKUP.value
            res.ready_at = now
            res.expires_at = now + timedelta(days=cfg.hold_expiry_days)
        else:
            _assign_next_or_release_copy(db, copy, librarian.user_code)
    else:
        _assign_next_or_release_copy(db, copy, librarian.user_code)
    log_audit(db, librarian.user_code, "CONFIRM_TRANSFER_RECEIVED", "TransferRequest", tr.id, after_state={"branch": copy.branch_code, "status": copy.status})
    db.commit()
    return {"id": tr.id, "status": tr.status, "copy_status": copy.status}


def keep_transfer_at_return_branch(db: Session, librarian: UserModel, transfer_id: int) -> Dict[str, Any]:
    if librarian.role not in (Role.LIBRARIAN.value, Role.ADMIN.value):
        raise DomainError("FORBIDDEN", "Bạn không có quyền giữ sách tại chi nhánh trả.", 403, "Forbidden.")
    tr = db.query(TransferRequestModel).options(joinedload(TransferRequestModel.copy)).filter(TransferRequestModel.id == transfer_id).first()
    if not tr:
        raise DomainError("TRANSFER_NOT_FOUND", "Không tìm thấy lệnh điều chuyển.", 404, "Transfer not found.")
    if tr.status != TransferStatus.IN_TRANSIT.value or tr.reason != TransferReason.CROSS_BRANCH_RETURN.value:
        raise DomainError("TRANSFER_INVALID", "Chỉ áp dụng cho sách trả khác chi nhánh đang vận chuyển.", 400, "Only applies to in-transit cross-branch returns.")
    if librarian.role == Role.LIBRARIAN.value and librarian.branch_code not in (tr.from_branch_code, tr.to_branch_code):
        raise DomainError("BRANCH_ACCESS_DENIED", "Bạn không thuộc chi nhánh liên quan.", 403, "Branch access denied.")

    copy = tr.copy
    copy.branch_code = tr.from_branch_code
    _assign_next_or_release_copy(db, copy, librarian.user_code)
    tr.status = TransferStatus.KEPT_AT_RETURN_BRANCH.value
    tr.confirmed_by = librarian.user_code
    tr.resolved_at = clock.now()
    log_audit(db, librarian.user_code, "KEEP_AT_RETURN_BRANCH", "TransferRequest", tr.id, after_state={"branch": copy.branch_code, "copy_status": copy.status})
    db.commit()
    return {"id": tr.id, "status": tr.status, "copy_status": copy.status}

