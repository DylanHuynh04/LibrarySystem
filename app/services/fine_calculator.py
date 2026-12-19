"""
Service Tính tiền phạt & Ghi nhận vi phạm (FineCalculator - Tầng Business Logic).
- Tách biệt hoàn toàn khỏi giao diện (UI) để dễ dàng kiểm thử đơn vị độc lập.
- Sinh viên: phạt = min(2.000 * số_ngày_mở_cửa_trễ, 200.000)đ và trừ 5 điểm rèn luyện (REN_LUYEN).
- Giảng viên: 0đ tiền phạt, ghi nhận vi phạm trừ 5 điểm thi đua (THI_DUA).
"""
from datetime import date, timedelta
from typing import Any, Callable, Dict, List, Set
from sqlalchemy.orm import Session, joinedload

from app.clock import get_now
from app.models import Copy, Fine, Loan, User
from app.services.audit_service import AuditService
from app.services.exceptions import BusinessError


class FineCalculator:
    """Tính toán tiền phạt quá hạn, truy vấn khoản phạt và xử lý thanh toán."""

    @staticmethod
    def get_user_fines(db: Session, user_id: int) -> List[Fine]:
        """Lấy danh sách khoản phạt và vi phạm của một bạn đọc."""
        return (
            db.query(Fine)
            .options(joinedload(Fine.loan).joinedload(Loan.copy).joinedload(Copy.book))
            .filter(Fine.user_id == user_id)
            .order_by(Fine.created_at.desc())
            .all()
        )

    @staticmethod
    def get_unpaid_fines(db: Session, limit: int = 30, branch_code: str | None = None) -> List[Fine]:
        """Lấy danh sách các khoản phạt tiền chưa thanh toán (COR-4: lọc theo chi nhánh khi truyền branch_code)."""
        q = (
            db.query(Fine)
            .options(joinedload(Fine.user), joinedload(Fine.loan).joinedload(Loan.copy).joinedload(Copy.book))
            .filter(Fine.paid == False)
        )
        if branch_code:
            q = q.join(Loan, Fine.loan_id == Loan.id).filter(Loan.return_branch_code == branch_code)
        return q.order_by(Fine.created_at.desc()).limit(limit).all()

    @staticmethod
    def calculate(
        user_role: str,
        due_date: date,
        return_date: date,
        closed_days: Set[date] | Callable[[date], bool],
        cfg: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Hàm thuần tính phạt trả trễ (không phụ thuộc CSDL hay giao diện).
        Tham số:
        - user_role: 'STUDENT' hoặc 'LECTURER'
        - due_date: Hạn trả sách
        - return_date: Ngày trả thực tế
        - closed_days: Tập hợp ngày nghỉ hoặc hàm kiểm tra is_closed(d)
        - cfg: Từ điển cấu hình đọc từ bảng Policy
        Trả về dict: {late_days, fine_vnd, violation, deducted_points, point_type}.
        """
        if return_date <= due_date:
            return {
                "late_days": 0,
                "fine_vnd": 0,
                "violation": False,
                "deducted_points": 0,
                "point_type": "REN_LUYEN" if user_role == "STUDENT" else "THI_DUA",
            }

        is_closed = closed_days if callable(closed_days) else (lambda d: d in closed_days)

        # Đếm số ngày mở cửa trong khoảng (due_date, return_date]
        late_days = 0
        current = due_date + timedelta(days=1)
        while current <= return_date:
            if not is_closed(current):
                late_days += 1
            current += timedelta(days=1)

        if late_days == 0:
            return {
                "late_days": 0,
                "fine_vnd": 0,
                "violation": False,
                "deducted_points": 0,
                "point_type": "REN_LUYEN" if user_role == "STUDENT" else "THI_DUA",
            }

        if user_role == "STUDENT":
            per_day = int(cfg["student_fine_per_day"])
            cap = int(cfg["student_fine_cap"])
            fine_vnd = min(per_day * late_days, cap)
            return {
                "late_days": late_days,
                "fine_vnd": fine_vnd,
                "violation": True,
                "deducted_points": int(cfg["student_deduct_points"]),
                "point_type": "REN_LUYEN",
            }

        # Giảng viên: không phạt tiền (0đ), ghi nhận vi phạm trừ điểm thi đua
        return {
            "late_days": late_days,
            "fine_vnd": 0,
            "violation": True,
            "deducted_points": int(cfg["lecturer_deduct_points"]),
            "point_type": "THI_DUA",
        }

    @staticmethod
    def pay_fine(db: Session, fine_id: int, actor: User) -> Fine:
        """Ghi nhận đã thanh toán tiền phạt tại quầy và lưu AuditLog."""
        if actor.role not in ("LIBRARIAN", "ACCOUNTANT", "ADMIN"):
            raise BusinessError("Bạn không có quyền thu tiền phạt", 403)

        fine = db.query(Fine).options(joinedload(Fine.loan)).filter(Fine.id == fine_id).first()
        if not fine:
            raise BusinessError("Không tìm thấy khoản phạt", 404)
        # COR-4: Thủ thư chỉ được thu khoản phạt phát sinh tại chi nhánh mình
        if (
            actor.role == "LIBRARIAN"
            and fine.loan
            and fine.loan.return_branch_code
            and fine.loan.return_branch_code != actor.branch_code
        ):
            raise BusinessError(
                f"Thủ thư chỉ được thu khoản phạt tại chi nhánh {actor.branch_code}",
                403,
            )
        if fine.paid:
            raise BusinessError("Khoản phạt này đã được thanh toán trước đó")

        before = {"paid": False}
        fine.paid = True
        fine.paid_at = get_now()
        fine.paid_by = actor.user_code
        AuditService.log(
            db,
            actor_code=actor.user_code,
            action="PAY_FINE",
            entity_type="Fine",
            entity_id=fine.id,
            before_state=before,
            after_state={"paid": True, "amount_vnd": fine.amount_vnd, "paid_by": actor.user_code},
        )
        db.commit()
        db.refresh(fine)
        return fine
