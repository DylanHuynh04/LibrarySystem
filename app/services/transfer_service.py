"""
Service Điều chuyển sách giữa các chi nhánh (TransferService - Tầng Business Logic).
- Tạo lệnh điều chuyển thủ công khi bạn đọc đặt giữ chỗ nhận ở chi nhánh khác với nơi sách đang nằm.
- Xác nhận "Đã nhận" tại chi nhánh đích (chuyển bản sách về chi nhánh đích và cập nhật HELD/AVAILABLE).
- Xác nhận "Giữ lại tại chi nhánh trả" khi trả khác chi nhánh (đổi chi nhánh sở hữu của bản sách).
"""
from datetime import timedelta
from typing import List
from sqlalchemy.orm import Session, joinedload

from app.clock import get_now
from app.models import Copy, Reservation, TransferRequest, User
from app.services.audit_service import AuditService
from app.services.exceptions import BusinessError
from app.services.policy_service import PolicyService
from app.services.reservation_service import ReservationService


class TransferService:
    """Quản lý điều chuyển bản sách giữa CN10, CN03 và CNNB."""

    @staticmethod
    def get_in_transit_for_branch(db: Session, branch_code: str) -> List[TransferRequest]:
        """Lấy các lệnh điều chuyển đang vận chuyển liên quan đến chi nhánh."""
        return (
            db.query(TransferRequest)
            .options(joinedload(TransferRequest.copy).joinedload(Copy.book))
            .filter(
                TransferRequest.status == "IN_TRANSIT",
                (TransferRequest.from_branch_code == branch_code)
                | (TransferRequest.to_branch_code == branch_code),
            )
            .order_by(TransferRequest.created_at.desc())
            .all()
        )

    @staticmethod
    def create_reservation_transfer(db: Session, librarian: User, reservation_id: int, copy_id: int) -> TransferRequest:
        """Thủ thư tại chi nhánh đang giữ bản sách tạo lệnh điều chuyển sang chi nhánh bạn đọc chọn nhận."""
        if librarian.role != "LIBRARIAN" or not librarian.branch_code:
            raise BusinessError("Chỉ Thủ thư mới được tạo lệnh điều chuyển", 403)

        res = db.query(Reservation).filter(Reservation.id == reservation_id).first()
        if not res or res.status not in ("PENDING", "PENDING_TRANSFER"):
            raise BusinessError("Lệnh giữ chỗ không ở trạng thái chờ điều chuyển")

        copy = db.query(Copy).filter(Copy.id == copy_id).first()
        if not copy or copy.book_id != res.book_id:
            raise BusinessError("Bản sách không khớp với đầu sách giữ chỗ")
        if copy.branch_code != librarian.branch_code:
            raise BusinessError("Thủ thư chỉ được xuất điều chuyển bản sách tại chi nhánh mình", 403)
        if copy.status != "AVAILABLE":
            raise BusinessError("Bản sách không ở trạng thái Khả dụng")
        if copy.branch_code == res.pickup_branch_code:
            raise BusinessError("Bản sách đã ở đúng chi nhánh nhận")

        copy.status = "IN_TRANSIT"
        res.copy_id = copy.id
        res.status = "PENDING_TRANSFER"

        transfer = TransferRequest(
            copy_id=copy.id,
            from_branch_code=copy.branch_code,
            to_branch_code=res.pickup_branch_code,
            reservation_id=res.id,
            reason="RESERVATION",
            status="IN_TRANSIT",
            created_by=librarian.user_code,
            created_at=get_now(),
        )
        db.add(transfer)
        db.flush()
        AuditService.log(
            db,
            actor_code=librarian.user_code,
            action="CREATE_TRANSFER",
            entity_type="TransferRequest",
            entity_id=transfer.id,
            after_state={
                "barcode": copy.barcode,
                "from": transfer.from_branch_code,
                "to": transfer.to_branch_code,
                "reservation_id": res.id,
            },
        )
        db.commit()
        db.refresh(transfer)
        return transfer

    @staticmethod
    def confirm_received(db: Session, librarian: User, transfer_id: int) -> TransferRequest:
        """Thủ thư tại chi nhánh đích xác nhận đã nhận bản sách đang vận chuyển."""
        if librarian.role != "LIBRARIAN" or not librarian.branch_code:
            raise BusinessError("Chỉ Thủ thư mới được xác nhận nhận sách", 403)

        transfer = (
            db.query(TransferRequest)
            .options(joinedload(TransferRequest.copy))
            .filter(TransferRequest.id == transfer_id)
            .first()
        )
        if not transfer:
            raise BusinessError("Không tìm thấy lệnh điều chuyển", 404)
        if transfer.status != "IN_TRANSIT":
            raise BusinessError("Lệnh điều chuyển này đã được xử lý")
        if transfer.to_branch_code != librarian.branch_code:
            raise BusinessError(
                f"Chỉ Thủ thư chi nhánh {transfer.to_branch_code} mới được xác nhận đã nhận",
                403,
            )

        now = get_now()
        copy = transfer.copy
        old_branch = copy.branch_code
        copy.branch_code = transfer.to_branch_code
        transfer.status = "RECEIVED"
        transfer.confirmed_by = librarian.user_code
        transfer.resolved_at = now

        # Nếu điều chuyển phục vụ lệnh giữ chỗ -> chuyển sang Sẵn sàng nhận (3 ngày)
        if transfer.reservation_id:
            res = db.query(Reservation).filter(Reservation.id == transfer.reservation_id).first()
            if res and res.status in ("PENDING", "PENDING_TRANSFER"):
                cfg = PolicyService.get_config(db)
                copy.status = "HELD"
                res.copy_id = copy.id
                res.status = "READY_FOR_PICKUP"
                res.ready_at = now
                res.expires_at = now + timedelta(days=cfg["hold_expiry_days"])
            else:
                ReservationService.assign_next_or_release_copy(db, copy, librarian.user_code)
        else:
            ReservationService.assign_next_or_release_copy(db, copy, librarian.user_code)

        AuditService.log(
            db,
            actor_code=librarian.user_code,
            action="CONFIRM_TRANSFER_RECEIVED",
            entity_type="TransferRequest",
            entity_id=transfer.id,
            before_state={"branch": old_branch, "status": "IN_TRANSIT"},
            after_state={"branch": copy.branch_code, "copy_status": copy.status},
        )
        db.commit()
        db.refresh(transfer)
        return transfer

    @staticmethod
    def keep_at_return_branch(db: Session, librarian: User, transfer_id: int) -> TransferRequest:
        """
        Dành cho trường hợp trả khác chi nhánh: xác nhận giữ sách lại chi nhánh vừa trả
        (đổi chi nhánh sở hữu sang from_branch_code và chuyển bản sách về AVAILABLE).
        """
        if librarian.role not in ("LIBRARIAN", "ADMIN"):
            raise BusinessError("Bạn không có quyền giữ sách tại chi nhánh trả", 403)

        transfer = (
            db.query(TransferRequest)
            .options(joinedload(TransferRequest.copy))
            .filter(TransferRequest.id == transfer_id)
            .first()
        )
        if not transfer:
            raise BusinessError("Không tìm thấy lệnh điều chuyển", 404)
        if transfer.status != "IN_TRANSIT" or transfer.reason != "CROSS_BRANCH_RETURN":
            raise BusinessError("Chỉ áp dụng cho sách trả khác chi nhánh đang vận chuyển")
        if librarian.role == "LIBRARIAN" and librarian.branch_code not in (
            transfer.from_branch_code,
            transfer.to_branch_code,
        ):
            raise BusinessError("Bạn không thuộc chi nhánh liên quan đến lệnh chuyển này", 403)

        copy = transfer.copy
        old_branch = copy.branch_code
        copy.branch_code = transfer.from_branch_code
        # COR-2: Kiểm tra hàng đợi giữ chỗ tại chi nhánh trả trước khi trả về AVAILABLE
        ReservationService.assign_next_or_release_copy(db, copy, librarian.user_code)
        transfer.status = "KEPT_AT_RETURN_BRANCH"
        transfer.confirmed_by = librarian.user_code
        transfer.resolved_at = get_now()

        AuditService.log(
            db,
            actor_code=librarian.user_code,
            action="KEEP_AT_RETURN_BRANCH",
            entity_type="TransferRequest",
            entity_id=transfer.id,
            before_state={"owner_branch": old_branch, "status": "IN_TRANSIT"},
            after_state={"owner_branch": copy.branch_code, "copy_status": copy.status},
        )
        db.commit()
        db.refresh(transfer)
        return transfer
