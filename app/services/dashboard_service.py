"""
Service Bảng điều khiển & Báo cáo (DashboardService - Tầng Business Logic).
- Tổng hợp số liệu kiểm kê theo 5 trạng thái bản sách (Tổng = AVAILABLE + HELD + ON_LOAN + IN_TRANSIT + LOST).
- Thống kê giữ chỗ chờ, sách trả hôm nay, khoản mượn quá hạn, sách đang vận chuyển.
- Tự động giới hạn phạm vi theo chi nhánh đối với Thủ thư; cho phép Admin/Kho/Kế toán lọc chi nhánh.
"""
from typing import Dict, Optional
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.clock import get_today
from app.models import Copy, Fine, Loan, Reservation, TransferRequest, User
from app.services.exceptions import BusinessError


class DashboardService:
    """Tổng hợp số liệu vận hành và báo cáo tài chính/vi phạm."""

    @staticmethod
    def get_summary(db: Session, actor: User, branch_filter: Optional[str] = None) -> Dict:
        """
        Trả về các chỉ số Dashboard theo vai trò:
        - Thủ thư: bắt buộc chỉ xem dữ liệu chi nhánh của mình.
        - Admin / Quản lý kho / Kế toán: xem toàn hệ thống hoặc lọc theo chi nhánh.
        """
        if actor.role == "LIBRARIAN":
            effective_branch = actor.branch_code
        elif actor.role in ("ADMIN", "INVENTORY", "ACCOUNTANT"):
            effective_branch = branch_filter or None
        else:
            raise BusinessError("Bạn không có quyền xem bảng điều khiển quản trị", 403)

        today = get_today()

        # Thống kê tồn kho theo đúng 5 trạng thái bản sách
        copy_q = db.query(Copy.status, func.count(Copy.id))
        if effective_branch:
            copy_q = copy_q.filter(Copy.branch_code == effective_branch)
        status_counts = {s: 0 for s in ("AVAILABLE", "HELD", "ON_LOAN", "IN_TRANSIT", "LOST")}
        for st, cnt in copy_q.group_by(Copy.status).all():
            status_counts[st] = cnt
        total_copies = sum(status_counts.values())

        # Số giữ chỗ đang chờ xử lý tại chi nhánh
        hold_q = db.query(Reservation).filter(
            Reservation.status.in_(("PENDING", "PENDING_TRANSFER", "READY_FOR_PICKUP"))
        )
        if effective_branch:
            hold_q = hold_q.filter(Reservation.pickup_branch_code == effective_branch)
        active_holds_count = hold_q.count()

        # Số sách đã trả trong ngày hôm nay
        ret_q = db.query(Loan).filter(Loan.status == "RETURNED", Loan.return_date == today)
        if effective_branch:
            ret_q = ret_q.filter(Loan.return_branch_code == effective_branch)
        returns_today_count = ret_q.count()

        # Số khoản mượn đang quá hạn
        overdue_q = db.query(Loan).filter(Loan.status == "ON_LOAN", Loan.due_date < today)
        if effective_branch:
            overdue_q = overdue_q.filter(Loan.borrow_branch_code == effective_branch)
        overdue_count = overdue_q.count()

        # Số lệnh điều chuyển đang trên đường vận chuyển
        tr_q = db.query(TransferRequest).filter(TransferRequest.status == "IN_TRANSIT")
        if effective_branch:
            tr_q = tr_q.filter(
                (TransferRequest.from_branch_code == effective_branch)
                | (TransferRequest.to_branch_code == effective_branch)
            )
        in_transit_transfers = tr_q.count()

        return {
            "effective_branch": effective_branch,
            "inventory": status_counts,
            "total_copies": total_copies,
            "active_holds_count": active_holds_count,
            "returns_today_count": returns_today_count,
            "overdue_count": overdue_count,
            "in_transit_transfers": in_transit_transfers,
        }

    @staticmethod
    def get_fine_report(db: Session, branch_filter: Optional[str] = None) -> Dict:
        """Lấy danh sách các khoản phạt và vi phạm kèm tổng tiền phát sinh và tổng tiền chưa thu."""
        q = (
            db.query(Fine)
            .options(joinedload(Fine.user), joinedload(Fine.loan).joinedload(Loan.copy).joinedload(Copy.book))
            .order_by(Fine.created_at.desc())
        )
        if branch_filter:
            q = q.join(Loan, Fine.loan_id == Loan.id).filter(Loan.return_branch_code == branch_filter)
        fines = q.all()
        total_amount = sum(f.amount_vnd for f in fines)
        total_unpaid = sum(f.amount_vnd for f in fines if not f.paid)
        return {
            "fines": fines,
            "total_amount": total_amount,
            "total_unpaid": total_unpaid,
        }
