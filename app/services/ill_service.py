"""
Service Mượn liên thư viện (ILLService - CR-1 - Tầng Business Logic).
- Vòng đời chặt chẽ: SUBMITTED -> APPROVED -> IN_TRANSIT -> RECEIVED_AT_BRANCH
  -> LOANED -> RETURNED -> SENT_BACK (hoặc REJECTED kèm lý do bắt buộc).
- Chặn tạo yêu cầu mới nếu thư viện đối tác (ĐH ABC) đang ở trạng thái PAUSED (Tạm dừng).
- Mọi lần chuyển trạng thái đều ghi AuditLog.
"""
from typing import Dict, List
from sqlalchemy.orm import Session, joinedload

from app.clock import get_now
from app.models import Branch, ILLRequest, PartnerLibrary, User
from app.services.audit_service import AuditService
from app.services.exceptions import BusinessError


# Bảng chuyển trạng thái hợp lệ cho máy trạng thái ILL
ILL_TRANSITIONS: Dict[str, List[str]] = {
    "SUBMITTED": ["APPROVED", "REJECTED"],
    "APPROVED": ["IN_TRANSIT", "REJECTED"],
    "IN_TRANSIT": ["RECEIVED_AT_BRANCH"],
    "RECEIVED_AT_BRANCH": ["LOANED"],
    "LOANED": ["RETURNED"],
    "RETURNED": ["SENT_BACK"],
    "SENT_BACK": [],
    "REJECTED": [],
}


class ILLService:
    """Quản lý yêu cầu mượn liên thư viện với đối tác ĐH ABC."""

    @staticmethod
    def list_requests(db: Session, user: User) -> List[ILLRequest]:
        """Lấy danh sách yêu cầu liên thư viện theo đúng phạm vi vai trò người dùng."""
        q = db.query(ILLRequest).options(joinedload(ILLRequest.user), joinedload(ILLRequest.partner))
        if user.role in ("STUDENT", "LECTURER"):
            q = q.filter(ILLRequest.user_id == user.id)
        elif user.role == "LIBRARIAN" and user.branch_code:
            q = q.filter(ILLRequest.branch_code == user.branch_code)
        return q.order_by(ILLRequest.created_at.desc()).all()

    @staticmethod
    def create_request(
        db: Session,
        user: User,
        partner_code: str,
        branch_code: str,
        book_title: str,
        book_author: str,
        isbn: str = "",
    ) -> ILLRequest:
        """Tạo yêu cầu mượn liên thư viện mới (chỉ cho phép khi đối tác đang ACTIVE)."""
        if user.role not in ("STUDENT", "LECTURER"):
            raise BusinessError("Chỉ Sinh viên và Giảng viên mới được gửi yêu cầu mượn liên thư viện", 403)

        partner = db.query(PartnerLibrary).filter(PartnerLibrary.code == partner_code).first()
        if not partner:
            raise BusinessError("Không tìm thấy thư viện đối tác", 404)
        if partner.status != "ACTIVE":
            raise BusinessError("Thư viện đối tác hiện đang Tạm dừng liên kết, không thể tạo yêu cầu mới")

        # COR-5: Kiểm tra chi nhánh nhận tồn tại trước khi tạo ILLRequest
        branch = db.query(Branch).filter(Branch.code == branch_code).first()
        if not branch:
            raise BusinessError(f"Chi nhánh nhận '{branch_code}' không tồn tại", 404)

        now = get_now()
        req = ILLRequest(
            partner_code=partner_code,
            user_id=user.id,
            branch_code=branch_code,
            book_title=book_title.strip(),
            book_author=book_author.strip(),
            isbn=isbn.strip() or None,
            status="SUBMITTED",
            created_at=now,
            updated_at=now,
        )
        db.add(req)
        db.flush()
        AuditService.log(
            db,
            actor_code=user.user_code,
            action="ILL_SUBMIT",
            entity_type="ILLRequest",
            entity_id=req.id,
            after_state={"partner": partner_code, "title": req.book_title, "status": "SUBMITTED"},
        )
        db.commit()
        db.refresh(req)
        return req

    @staticmethod
    def transition(
        db: Session,
        actor: User,
        ill_id: int,
        new_status: str,
        reject_reason: str = "",
    ) -> ILLRequest:
        """Chuyển trạng thái yêu cầu ILL theo đúng vòng đời hợp lệ và ghi AuditLog."""
        if actor.role not in ("LIBRARIAN", "ADMIN"):
            raise BusinessError("Chỉ Thủ thư hoặc Admin mới được cập nhật trạng thái liên thư viện", 403)

        req = db.query(ILLRequest).filter(ILLRequest.id == ill_id).first()
        if not req:
            raise BusinessError("Không tìm thấy yêu cầu liên thư viện", 404)
        if actor.role == "LIBRARIAN" and req.branch_code != actor.branch_code:
            raise BusinessError("Thủ thư chỉ được xử lý yêu cầu thuộc chi nhánh mình", 403)

        allowed = ILL_TRANSITIONS.get(req.status, [])
        if new_status not in allowed:
            raise BusinessError(f"Không thể chuyển trạng thái từ '{req.status}' sang '{new_status}'")

        if new_status == "REJECTED" and not (reject_reason and reject_reason.strip()):
            raise BusinessError("Từ chối yêu cầu liên thư viện bắt buộc phải nhập lý do")

        before = {"status": req.status}
        req.status = new_status
        if new_status == "REJECTED":
            req.reject_reason = reject_reason.strip()
        req.updated_at = get_now()

        AuditService.log(
            db,
            actor_code=actor.user_code,
            action="ILL_TRANSITION",
            entity_type="ILLRequest",
            entity_id=req.id,
            before_state=before,
            after_state={"status": new_status},
            note=req.reject_reason,
        )
        db.commit()
        db.refresh(req)
        return req

    @staticmethod
    def toggle_partner_status(db: Session, actor: User, partner_code: str, new_status: str) -> PartnerLibrary:
        """Admin bật/tắt trạng thái liên kết (ACTIVE / PAUSED) của thư viện đối tác."""
        if actor.role != "ADMIN":
            raise BusinessError("Chỉ Admin mới được thay đổi trạng thái thư viện đối tác", 403)
        if new_status not in ("ACTIVE", "PAUSED"):
            raise BusinessError("Trạng thái đối tác không hợp lệ")

        partner = db.query(PartnerLibrary).filter(PartnerLibrary.code == partner_code).first()
        if not partner:
            raise BusinessError("Không tìm thấy thư viện đối tác", 404)

        before = {"status": partner.status}
        partner.status = new_status
        AuditService.log(
            db,
            actor_code=actor.user_code,
            action="PARTNER_STATUS_CHANGE",
            entity_type="PartnerLibrary",
            entity_id=partner.code,
            before_state=before,
            after_state={"status": new_status},
        )
        db.commit()
        db.refresh(partner)
        return partner
