"""
Service Đặt giữ chỗ & Hàng đợi (ReservationService - Tầng Business Logic).
Quy tắc nghiệp vụ (Mục 4 & CR-2):
- Sách đang được mượn (kể cả quá hạn) KHÔNG được đặt giữ. Chỉ đặt khi có ít nhất 1 bản AVAILABLE.
- Hàng đợi tính theo đầu sách, mặc định FIFO.
- Công tắc ưu tiên Giảng viên (CR-2, mặc định TẮT): khi bật, GV đứng trước SV,
  cùng nhóm vẫn giữ thứ tự FIFO; KHÔNG vượt qua người đã ở trạng thái READY_FOR_PICKUP.
- Thời hạn giữ sách khi sẵn sàng nhận: 3 ngày (đọc từ Policy), quá hạn chuyển người kế tiếp.
"""
from datetime import timedelta
from typing import List, Optional
from sqlalchemy.orm import Session, joinedload

from app.clock import get_now
from app.models import Book, Branch, Copy, Loan, Reservation, User
from app.services.audit_service import AuditService
from app.services.exceptions import BusinessError
from app.services.policy_service import PolicyService

# Các trạng thái giữ chỗ đang còn hiệu lực trong hàng đợi
ACTIVE_HOLD_STATUSES = ("PENDING", "PENDING_TRANSFER", "READY_FOR_PICKUP")


class ReservationService:
    """Quản lý đặt giữ chỗ trực tuyến, hàng đợi FIFO/ưu tiên GV và hết hạn giữ 3 ngày."""

    @staticmethod
    def get_user_reservations(db: Session, user_id: int) -> List[Reservation]:
        """Lấy danh sách các lệnh giữ chỗ của một bạn đọc."""
        return (
            db.query(Reservation)
            .options(joinedload(Reservation.book), joinedload(Reservation.copy))
            .filter(Reservation.user_id == user_id)
            .order_by(Reservation.created_at.desc())
            .all()
        )

    @staticmethod
    def get_ready_holds_for_branch(db: Session, branch_code: str) -> List[Reservation]:
        """Lấy danh sách giữ chỗ đang Sẵn sàng nhận tại một chi nhánh."""
        return (
            db.query(Reservation)
            .options(joinedload(Reservation.user), joinedload(Reservation.book), joinedload(Reservation.copy))
            .filter(
                Reservation.pickup_branch_code == branch_code,
                Reservation.status == "READY_FOR_PICKUP",
            )
            .order_by(Reservation.expires_at.asc())
            .all()
        )

    @staticmethod
    def get_pending_transfers_for_branch(db: Session, branch_code: str) -> tuple[List[Reservation], dict]:
        """
        Lấy các lệnh giữ chỗ đang chờ điều chuyển và map các bản sách AVAILABLE tại branch_code
        để Thủ thư tạo lệnh điều chuyển thủ công.
        """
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
                .filter(Copy.book_id == r.book_id, Copy.branch_code == branch_code, Copy.status == "AVAILABLE")
                .all()
            )
            if avail:
                local_avail_map[r.id] = avail
        return pending_transfers, local_avail_map

    @staticmethod
    def get_queue_for_book(db: Session, book_id: int) -> List[Reservation]:
        """
        Trả về hàng đợi giữ chỗ của một đầu sách:
        - Người đã READY_FOR_PICKUP luôn đứng đầu (không bị xáo trộn).
        - Nếu bật ưu tiên GV: Giảng viên xếp trước Sinh viên, cùng nhóm xếp FIFO theo thời gian đặt.
        - Nếu tắt ưu tiên GV: tất cả xếp FIFO theo thời gian đặt.
        """
        cfg = PolicyService.get_config(db)
        priority_on = cfg["lecturer_priority_enabled"]

        holds = (
            db.query(Reservation)
            .options(joinedload(Reservation.user))
            .filter(Reservation.book_id == book_id, Reservation.status.in_(ACTIVE_HOLD_STATUSES))
            .all()
        )

        def sort_key(r: Reservation):
            is_ready = 0 if r.status == "READY_FOR_PICKUP" else 1
            if is_ready == 0:
                return (0, 0, r.ready_at or r.created_at, r.id)
            role_rank = 0 if (priority_on and r.user.role == "LECTURER") else 1
            return (1, role_rank, r.created_at, r.id)

        return sorted(holds, key=sort_key)

    @staticmethod
    def reserve_book(db: Session, user: User, book_id: int, pickup_branch_code: str) -> Reservation:
        """
        Bạn đọc đặt giữ chỗ trực tuyến cho một đầu sách và chọn chi nhánh nhận.
        - Nếu có bản AVAILABLE ngay tại chi nhánh nhận -> giữ luôn (READY_FOR_PICKUP, hạn 3 ngày).
        - Nếu bản AVAILABLE ở chi nhánh khác -> PENDING_TRANSFER chờ thủ thư tạo lệnh điều chuyển.
        """
        if user.role not in ("STUDENT", "LECTURER"):
            raise BusinessError("Chỉ Sinh viên và Giảng viên mới được đặt giữ chỗ", 403)

        book = db.query(Book).filter(Book.id == book_id).first()
        if not book:
            raise BusinessError("Không tìm thấy đầu sách", 404)

        branch = db.query(Branch).filter(Branch.code == pickup_branch_code).first()
        if not branch:
            raise BusinessError("Chi nhánh nhận không hợp lệ", 400)

        # Chặn đặt trùng cùng một đầu sách
        existing_hold = (
            db.query(Reservation)
            .filter(
                Reservation.user_id == user.id,
                Reservation.book_id == book_id,
                Reservation.status.in_(ACTIVE_HOLD_STATUSES),
            )
            .first()
        )
        if existing_hold:
            raise BusinessError("Bạn đã có lệnh giữ chỗ đang hoạt động cho đầu sách này")

        # Chặn đặt giữ chỗ nếu bạn đọc đang mượn chính đầu sách này
        active_loan = (
            db.query(Loan)
            .join(Copy, Loan.copy_id == Copy.id)
            .filter(Loan.user_id == user.id, Copy.book_id == book_id, Loan.status == "ON_LOAN")
            .first()
        )
        if active_loan:
            raise BusinessError("Bạn đang mượn một bản của đầu sách này, không thể đặt giữ chỗ")

        # Quy tắc 4: chỉ cho đặt khi đầu sách có ít nhất 1 bản đang AVAILABLE
        available_copies = (
            db.query(Copy)
            .filter(Copy.book_id == book_id, Copy.status == "AVAILABLE")
            .all()
        )
        if not available_copies:
            raise BusinessError("Sách hiện không có bản Khả dụng (sách đang mượn không được đặt giữ chỗ)")

        now = get_now()
        cfg = PolicyService.get_config(db)

        # Ưu tiên lấy bản AVAILABLE ngay tại chi nhánh bạn đọc chọn nhận
        local_copy = next((c for c in available_copies if c.branch_code == pickup_branch_code), None)

        if local_copy:
            local_copy.status = "HELD"
            reservation = Reservation(
                user_id=user.id,
                book_id=book_id,
                copy_id=local_copy.id,
                pickup_branch_code=pickup_branch_code,
                status="READY_FOR_PICKUP",
                created_at=now,
                ready_at=now,
                expires_at=now + timedelta(days=cfg["hold_expiry_days"]),
            )
        else:
            # Sách khả dụng ở chi nhánh khác -> chờ thủ thư tạo lệnh điều chuyển thủ công
            reservation = Reservation(
                user_id=user.id,
                book_id=book_id,
                copy_id=None,
                pickup_branch_code=pickup_branch_code,
                status="PENDING_TRANSFER",
                created_at=now,
            )

        db.add(reservation)
        db.flush()
        AuditService.log(
            db,
            actor_code=user.user_code,
            action="CREATE_RESERVATION",
            entity_type="Reservation",
            entity_id=reservation.id,
            after_state={
                "book_id": book_id,
                "pickup_branch": pickup_branch_code,
                "status": reservation.status,
            },
        )
        db.commit()
        db.refresh(reservation)
        return reservation

    @staticmethod
    def cancel_reservation(db: Session, user: User, reservation_id: int) -> Reservation:
        """Hủy lệnh giữ chỗ đang hoạt động và giải phóng bản sách cho người kế tiếp nếu đang HELD."""
        res = db.query(Reservation).filter(Reservation.id == reservation_id).first()
        if not res:
            raise BusinessError("Không tìm thấy lệnh giữ chỗ", 404)
        if user.role in ("STUDENT", "LECTURER") and res.user_id != user.id:
            raise BusinessError("Bạn không có quyền hủy lệnh giữ chỗ của người khác", 403)
        if res.status not in ACTIVE_HOLD_STATUSES:
            raise BusinessError("Lệnh giữ chỗ này không thể hủy")

        before = {"status": res.status}
        res.status = "CANCELLED"

        if res.copy_id:
            copy = db.query(Copy).filter(Copy.id == res.copy_id).first()
            if copy and copy.status == "HELD":
                ReservationService.assign_next_or_release_copy(db, copy, user.user_code)

        AuditService.log(
            db,
            actor_code=user.user_code,
            action="CANCEL_RESERVATION",
            entity_type="Reservation",
            entity_id=res.id,
            before_state=before,
            after_state={"status": "CANCELLED"},
        )
        db.commit()
        db.refresh(res)
        return res

    @staticmethod
    def assign_next_or_release_copy(db: Session, copy: Copy, actor_code: str) -> Optional[Reservation]:
        """
        Khi một bản sách trở nên trống tại chi nhánh hiện tại của nó:
        - Nếu có người đang chờ nhận tại chính chi nhánh này -> gán ngay cho người đứng đầu hàng đợi (HELD).
        - Nếu không có -> chuyển bản sách về trạng thái AVAILABLE.
        """
        cfg = PolicyService.get_config(db)
        priority_on = cfg["lecturer_priority_enabled"]
        now = get_now()

        waiting = (
            db.query(Reservation)
            .options(joinedload(Reservation.user))
            .filter(
                Reservation.book_id == copy.book_id,
                Reservation.pickup_branch_code == copy.branch_code,
                Reservation.status.in_(("PENDING", "PENDING_TRANSFER")),
            )
            .all()
        )
        if not waiting:
            copy.status = "AVAILABLE"
            return None

        waiting.sort(
            key=lambda r: (0 if (priority_on and r.user.role == "LECTURER") else 1, r.created_at, r.id)
        )
        next_res = waiting[0]
        copy.status = "HELD"
        next_res.copy_id = copy.id
        next_res.status = "READY_FOR_PICKUP"
        next_res.ready_at = now
        next_res.expires_at = now + timedelta(days=cfg["hold_expiry_days"])

        AuditService.log(
            db,
            actor_code=actor_code,
            action="HOLD_READY",
            entity_type="Reservation",
            entity_id=next_res.id,
            after_state={"copy_barcode": copy.barcode, "status": "READY_FOR_PICKUP"},
        )
        return next_res

    @staticmethod
    def expire_holds(db: Session, actor_code: str = "SYSTEM") -> int:
        """
        Kiểm tra các lệnh giữ chỗ READY_FOR_PICKUP đã quá hạn 3 ngày (so với clock hệ thống).
        Chuyển trạng thái sang EXPIRED và nhường bản sách cho người kế tiếp hoặc trả về AVAILABLE.
        """
        now = get_now()
        expired_list = (
            db.query(Reservation)
            .filter(Reservation.status == "READY_FOR_PICKUP", Reservation.expires_at < now)
            .all()
        )
        count = 0
        for res in expired_list:
            res.status = "EXPIRED"
            if res.copy_id:
                copy = db.query(Copy).filter(Copy.id == res.copy_id).first()
                if copy and copy.status == "HELD":
                    ReservationService.assign_next_or_release_copy(db, copy, actor_code)
            AuditService.log(
                db,
                actor_code=actor_code,
                action="EXPIRE_RESERVATION",
                entity_type="Reservation",
                entity_id=res.id,
                before_state={"status": "READY_FOR_PICKUP"},
                after_state={"status": "EXPIRED"},
            )
            count += 1
        if count:
            db.commit()
        return count
