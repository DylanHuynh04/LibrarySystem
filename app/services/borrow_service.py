"""
Service Mượn, Trả và Gia hạn sách (BorrowService - Tầng Business Logic).
- Checkout tại quầy: kiểm tra bạn đọc, chi nhánh thủ thư, trạng thái bản sách, hạn mức (4/20),
  chống bấm đúp (idempotency) và khóa nguyên tử tránh 2 thủ thư quét trùng 1 cuốn.
- Trả sách: tính ngày trễ bỏ qua ngày nghỉ/lễ, phạt SV (2.000đ/ngày, trần 200.000đ + 5đ rèn luyện),
  ghi vi phạm GV (0đ + 5đ thi đua), hỗ trợ trả khác chi nhánh (IN_TRANSIT hoặc giữ cho người chờ),
  và hỗ trợ nhập bù biên bản mất mạng (ngày thực tế + bắt buộc ghi chú).
- Gia hạn: chỉ áp dụng cho Giảng viên (1 lần +4 tháng, chưa quá hạn, không có người chờ).
"""
from datetime import date
from typing import Dict, List, Optional, Set
from sqlalchemy import and_
from sqlalchemy.orm import Session, joinedload

from app.clock import get_now, get_today
from app.models import Branch, Copy, Fine, Loan, Reservation, TransferRequest, User
from app.services.audit_service import AuditService
from app.services.calendar_service import CalendarService
from app.services.exceptions import BusinessError
from app.services.fine_calculator import FineCalculator
from app.services.policy_service import PolicyService
from app.services.reservation_service import ReservationService
from app.utils import add_months, format_date_vn


class BorrowService:
    """Xử lý nghiệp vụ cho mượn tại quầy, trả sách, gia hạn và tra cứu khoản mượn."""

    @staticmethod
    def get_user_loans(db: Session, user_id: int) -> List[Loan]:
        """Lấy danh sách các khoản mượn của riêng một bạn đọc (My Loans)."""
        return (
            db.query(Loan)
            .options(joinedload(Loan.copy).joinedload(Copy.book), joinedload(Loan.fine))
            .filter(Loan.user_id == user_id)
            .order_by(Loan.status.asc(), Loan.due_date.asc())
            .all()
        )

    @staticmethod
    def get_renewable_loan_ids(db: Session, user: User, loans: List[Loan]) -> Set[int]:
        """Xác định tập hợp ID các khoản mượn mà Giảng viên được phép gia hạn."""
        if user.role != "LECTURER":
            return set()
        cfg = PolicyService.get_config(db)
        today = get_today()
        renewable_ids: Set[int] = set()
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
        return renewable_ids

    @staticmethod
    def checkout(
        db: Session,
        librarian: User,
        borrower_code: str,
        barcode: str,
        idempotency_key: Optional[str] = None,
    ) -> Dict:
        """
        Cho mượn sách tại quầy.
        Thứ tự kiểm tra: quyền thủ thư -> idempotency -> bạn đọc hợp lệ -> bản sách tồn tại
        -> đúng chi nhánh thủ thư -> trạng thái AVAILABLE hoặc HELD cho chính bạn đọc -> hạn mức mượn.
        """
        if librarian.role != "LIBRARIAN" or not librarian.branch_code:
            raise BusinessError("Chỉ Thủ thư chi nhánh mới được thực hiện cho mượn tại quầy", 403)

        # Chống bấm đúp khi mạng chậm
        if idempotency_key:
            existing = db.query(Loan).filter(Loan.idempotency_key == idempotency_key).first()
            if existing:
                return {"loan": existing, "due_date_shifted": False, "idempotent_replay": True}

        b_code = (borrower_code or "").strip().upper()
        c_barcode = (barcode or "").strip().upper()

        borrower = db.query(User).filter(User.user_code == b_code, User.is_active == True).first()
        if not borrower or borrower.role not in ("STUDENT", "LECTURER"):
            raise BusinessError("Không tìm thấy bạn đọc hợp lệ (Sinh viên / Giảng viên)", 404)

        copy = db.query(Copy).options(joinedload(Copy.book)).filter(Copy.barcode == c_barcode).first()
        if not copy:
            raise BusinessError(f"Không tìm thấy mã vạch sách: {c_barcode}", 404)

        # Kiểm tra phân quyền chi nhánh ở tầng nghiệp vụ/API
        if copy.branch_code != librarian.branch_code:
            raise BusinessError(
                f"Bản sách {c_barcode} thuộc chi nhánh {copy.branch_code}, "
                f"không thể cho mượn tại {librarian.branch_code}",
                403,
            )

        # Kiểm tra trạng thái bản sách và quyền nhận sách giữ chỗ
        matched_hold: Optional[Reservation] = None
        if copy.status == "AVAILABLE":
            pass
        elif copy.status == "HELD":
            matched_hold = (
                db.query(Reservation)
                .filter(
                    Reservation.copy_id == copy.id,
                    Reservation.status == "READY_FOR_PICKUP",
                )
                .first()
            )
            if not matched_hold or matched_hold.user_id != borrower.id:
                raise BusinessError("Bản sách đang được giữ chỗ cho bạn đọc khác", 409)
        elif copy.status == "ON_LOAN":
            raise BusinessError("Bản sách hiện đang được mượn", 409)
        elif copy.status == "IN_TRANSIT":
            raise BusinessError("Bản sách hiện đang vận chuyển giữa các chi nhánh", 409)
        else:
            raise BusinessError("Bản sách hiện không ở trạng thái khả dụng", 409)

        # Kiểm tra số sách tối đa đang mượn theo bảng Policy
        cfg = PolicyService.get_config(db)
        max_books = cfg["student_max_books"] if borrower.role == "STUDENT" else cfg["lecturer_max_books"]
        active_loans_count = (
            db.query(Loan).filter(Loan.user_id == borrower.id, Loan.status == "ON_LOAN").count()
        )
        if active_loans_count >= max_books:
            role_label = "Sinh viên" if borrower.role == "STUDENT" else "Giảng viên"
            raise BusinessError(f"{role_label} đã đạt giới hạn tối đa {max_books} cuốn đang mượn")

        # Cập nhật nguyên tử trạng thái bản sách để chặn 2 thủ thư cùng quét 1 cuốn đồng thời
        expected_status = copy.status
        updated_rows = (
            db.query(Copy)
            .filter(and_(Copy.id == copy.id, Copy.status == expected_status))
            .update({"status": "ON_LOAN"}, synchronize_session=False)
        )
        if updated_rows == 0:
            db.rollback()
            raise BusinessError("Bản sách vừa được thao tác bởi người khác, vui lòng kiểm tra lại", 409)

        today = get_today()
        months = cfg["student_loan_months"] if borrower.role == "STUDENT" else cfg["lecturer_loan_months"]
        raw_due = add_months(today, months)
        # Nếu hạn trả rơi vào ngày đóng cửa thì dời sang ngày mở cửa kế tiếp
        due_date, shifted = CalendarService.next_open_day(db, librarian.branch_code, raw_due)

        loan = Loan(
            user_id=borrower.id,
            copy_id=copy.id,
            borrow_branch_code=librarian.branch_code,
            borrow_date=today,
            due_date=due_date,
            status="ON_LOAN",
            idempotency_key=idempotency_key,
        )
        db.add(loan)

        if matched_hold:
            matched_hold.status = "FULFILLED"

        db.flush()
        AuditService.log(
            db,
            actor_code=librarian.user_code,
            action="CHECKOUT",
            entity_type="Loan",
            entity_id=loan.id,
            before_state={"copy_status": expected_status},
            after_state={
                "borrower": borrower.user_code,
                "barcode": copy.barcode,
                "due_date": due_date.isoformat(),
                "copy_status": "ON_LOAN",
            },
            note=f"Hạn trả dời từ {format_date_vn(raw_due)} do ngày nghỉ" if shifted else None,
        )
        db.commit()
        db.refresh(loan)
        return {"loan": loan, "due_date_shifted": shifted, "idempotent_replay": False}

    @staticmethod
    def return_book(
        db: Session,
        librarian: User,
        barcode: str,
        return_date: Optional[date] = None,
        return_note: Optional[str] = None,
    ) -> Dict:
        """
        Ghi nhận trả sách tại quầy (hỗ trợ trả khác chi nhánh và nhập bù biên bản mất mạng).
        - Nếu nhập ngày trả thủ công < hôm nay: bắt buộc nhập return_note (kèm số biên bản).
        - Không cho phép ngày trả ở tương lai hoặc trước ngày mượn.
        """
        if librarian.role != "LIBRARIAN" or not librarian.branch_code:
            raise BusinessError("Chỉ Thủ thư chi nhánh mới được thực hiện trả sách", 403)

        c_barcode = (barcode or "").strip().upper()
        copy = db.query(Copy).options(joinedload(Copy.book)).filter(Copy.barcode == c_barcode).first()
        if not copy:
            raise BusinessError(f"Không tìm thấy mã vạch sách: {c_barcode}", 404)
        if copy.status != "ON_LOAN":
            raise BusinessError("Bản sách hiện không ở trạng thái đang mượn", 409)

        loan = (
            db.query(Loan)
            .options(joinedload(Loan.user))
            .filter(Loan.copy_id == copy.id, Loan.status == "ON_LOAN")
            .first()
        )
        if not loan:
            raise BusinessError("Không tìm thấy khoản mượn đang mở cho bản sách này", 404)

        today = get_today()
        actual_return_date = return_date or today

        # Kiểm tra hợp lệ ngày trả trên biên bản giấy khi nhập bù lúc mất mạng
        if actual_return_date > today:
            raise BusinessError("Ngày trả thực tế không được ở tương lai")
        if actual_return_date < loan.borrow_date:
            raise BusinessError("Ngày trả thực tế không được trước ngày mượn")
        if actual_return_date < today and not (return_note and return_note.strip()):
            raise BusinessError("Trả bù theo biên bản giấy bắt buộc phải nhập Ghi chú trả sách (kèm số biên bản)")

        # Tính số ngày trễ và tiền phạt / điểm trừ theo lịch mở cửa của chi nhánh trả (COR-1)
        cfg = PolicyService.get_config(db)
        closed_dates = CalendarService.get_closed_dates(db, librarian.branch_code)
        return_branch = db.query(Branch).filter(Branch.code == librarian.branch_code).first()
        branch_closed_weekday = return_branch.closed_weekday if return_branch else None

        def is_closed_fn(d: date) -> bool:
            return CalendarService.is_closed_day(
                db, librarian.branch_code, d, closed_dates, branch_closed_weekday
            )

        fine_result = FineCalculator.calculate(
            user_role=loan.user.role,
            due_date=loan.due_date,
            return_date=actual_return_date,
            closed_days=is_closed_fn,
            cfg=cfg,
        )

        fine_record: Optional[Fine] = None
        if fine_result["violation"]:
            fine_record = Fine(
                loan_id=loan.id,
                user_id=loan.user_id,
                late_days=fine_result["late_days"],
                amount_vnd=fine_result["fine_vnd"],
                deducted_points=fine_result["deducted_points"],
                point_type=fine_result["point_type"],
                paid=(fine_result["fine_vnd"] == 0),
                created_at=get_now(),
            )
            db.add(fine_record)

        loan.status = "RETURNED"
        loan.return_date = actual_return_date
        loan.return_branch_code = librarian.branch_code
        loan.return_note = return_note.strip() if return_note else None

        # Xử lý trả khác chi nhánh (mượn A trả B) vs cùng chi nhánh
        assigned_res: Optional[Reservation] = None
        transfer_req: Optional[TransferRequest] = None
        is_cross_branch = librarian.branch_code != copy.branch_code

        if is_cross_branch:
            # Nếu có bạn đọc đang chờ nhận chính đầu sách này tại chi nhánh trả -> giữ lại cho người đó
            waiting_local = (
                db.query(Reservation)
                .filter(
                    Reservation.book_id == copy.book_id,
                    Reservation.pickup_branch_code == librarian.branch_code,
                    Reservation.status.in_(("PENDING", "PENDING_TRANSFER")),
                )
                .first()
            )
            if waiting_local:
                old_branch = copy.branch_code
                copy.branch_code = librarian.branch_code
                assigned_res = ReservationService.assign_next_or_release_copy(db, copy, librarian.user_code)
                AuditService.log(
                    db,
                    actor_code=librarian.user_code,
                    action="KEEP_FOR_LOCAL_HOLD",
                    entity_type="Copy",
                    entity_id=copy.barcode,
                    before_state={"branch_code": old_branch},
                    after_state={"branch_code": copy.branch_code, "status": copy.status},
                    note="Giữ lại chi nhánh trả vì có người đang chờ giữ chỗ",
                )
            else:
                # Chuyển trạng thái sang IN_TRANSIT về chi nhánh sở hữu gốc
                copy.status = "IN_TRANSIT"
                transfer_req = TransferRequest(
                    copy_id=copy.id,
                    from_branch_code=librarian.branch_code,
                    to_branch_code=copy.branch_code,
                    reason="CROSS_BRANCH_RETURN",
                    status="IN_TRANSIT",
                    created_by=librarian.user_code,
                    created_at=get_now(),
                )
                db.add(transfer_req)
        else:
            assigned_res = ReservationService.assign_next_or_release_copy(db, copy, librarian.user_code)

        db.flush()
        AuditService.log(
            db,
            actor_code=librarian.user_code,
            action="RETURN",
            entity_type="Loan",
            entity_id=loan.id,
            before_state={"loan_status": "ON_LOAN", "copy_status": "ON_LOAN"},
            after_state={
                "loan_status": "RETURNED",
                "copy_status": copy.status,
                "return_branch": librarian.branch_code,
                "late_days": fine_result["late_days"],
                "fine_vnd": fine_result["fine_vnd"],
            },
            note=loan.return_note,
        )
        db.commit()
        db.refresh(loan)
        return {
            "loan": loan,
            "copy": copy,
            "fine": fine_record,
            "fine_result": fine_result,
            "is_cross_branch": is_cross_branch,
            "assigned_reservation": assigned_res,
            "transfer_request": transfer_req,
        }

    @staticmethod
    def renew_loan(db: Session, user: User, loan_id: int) -> Dict:
        """
        Gia hạn khoản mượn thêm 1 học kỳ (4 tháng).
        Chỉ Giảng viên được phép gia hạn tối đa 1 lần, khi chưa quá hạn và không có người chờ giữ chỗ.
        """
        if user.role != "LECTURER":
            raise BusinessError("Chỉ Giảng viên mới được gia hạn sách", 403)

        loan = db.query(Loan).options(joinedload(Loan.copy)).filter(Loan.id == loan_id).first()
        if not loan:
            raise BusinessError("Không tìm thấy khoản mượn", 404)
        if loan.user_id != user.id:
            raise BusinessError("Bạn không có quyền gia hạn khoản mượn của người khác", 403)
        if loan.status != "ON_LOAN":
            raise BusinessError("Khoản mượn đã được trả, không thể gia hạn")

        today = get_today()
        if today > loan.due_date:
            raise BusinessError("Sách đã quá hạn, không thể gia hạn")

        cfg = PolicyService.get_config(db)
        if loan.renew_count >= cfg["lecturer_max_renewals"]:
            raise BusinessError(f"Đã đạt số lần gia hạn tối đa ({cfg['lecturer_max_renewals']} lần)")

        # Chặn gia hạn nếu đầu sách đang có người chờ giữ chỗ
        waiting_count = (
            db.query(Reservation)
            .filter(
                Reservation.book_id == loan.copy.book_id,
                Reservation.status.in_(("PENDING", "PENDING_TRANSFER")),
            )
            .count()
        )
        if waiting_count > 0:
            raise BusinessError("Không thể gia hạn vì đang có bạn đọc khác chờ giữ chỗ đầu sách này")

        old_due = loan.due_date
        raw_new_due = add_months(loan.due_date, cfg["lecturer_loan_months"])
        new_due, shifted = CalendarService.next_open_day(db, loan.borrow_branch_code, raw_new_due)

        loan.due_date = new_due
        loan.renew_count += 1

        AuditService.log(
            db,
            actor_code=user.user_code,
            action="RENEW_LOAN",
            entity_type="Loan",
            entity_id=loan.id,
            before_state={"due_date": old_due.isoformat(), "renew_count": loan.renew_count - 1},
            after_state={"due_date": new_due.isoformat(), "renew_count": loan.renew_count},
        )
        db.commit()
        db.refresh(loan)
        return {"loan": loan, "due_date_shifted": shifted}
