"""Inter-Library Loan (CR-1) use cases integrated with the simulated External Partner DB."""
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session, joinedload

from backend.src.adapters.outbound.notifications import MultiChannelNotificationAdapter
from backend.src.adapters.outbound.partner_db import (
    create_partner_order,
    list_partner_orders,
    search_partner_catalog,
    sync_partner_order_status,
)
from backend.src.adapters.outbound.persistence.models import (
    BranchModel,
    ILLRequestModel,
    PartnerLibraryModel,
    UserModel,
)
from backend.src.application.use_cases.common import clock, log_audit, partner_adapter
from backend.src.domain.enums import PartnerStatus, READER_ROLES, Role
from backend.src.domain.exceptions import DomainError
from backend.src.domain.rules.state_machines import can_transition_ill


def browse_partner_catalog(
    db: Session,
    q: str = "",
    partner_code: Optional[str] = None,
    category: Optional[str] = None,
) -> Dict[str, Any]:
    partners = {p.code: p for p in db.query(PartnerLibraryModel).all()}
    catalog = search_partner_catalog(q=q, partner_code=partner_code, category=category)
    enriched = []
    for item in catalog["items"]:
        p = partners.get(item["partner_code"])
        p_status = p.status if p else PartnerStatus.PAUSED.value
        circuit_open = partner_adapter.is_circuit_open(item["partner_code"], p_status)
        enriched.append(
            {
                **item,
                "partner_name": p.name if p else item["partner_code"],
                "partner_status": p_status,
                "circuit_open": circuit_open,
                "can_request": (not circuit_open) and item["available_copies"] > 0,
            }
        )
    return {
        "items": enriched,
        "total": len(enriched),
        "categories": catalog["categories"],
        "partners": [
            {
                "code": p.code,
                "name": p.name,
                "status": p.status,
                "circuit_open": partner_adapter.is_circuit_open(p.code, p.status),
            }
            for p in partners.values()
        ],
    }


def get_partner_orders(actor: UserModel) -> List[Dict[str, Any]]:
    if actor.role not in (Role.LIBRARIAN.value, Role.ADMIN.value, Role.INVENTORY.value):
        raise DomainError("FORBIDDEN", "Chỉ nhân sự thư viện mới được xem đơn hàng đối tác.", 403, "Staff access required.")
    return list_partner_orders()


def list_ill_requests(db: Session, user: UserModel) -> List[Dict[str, Any]]:
    q = db.query(ILLRequestModel).options(joinedload(ILLRequestModel.user), joinedload(ILLRequestModel.partner))
    if user.role in [r.value for r in READER_ROLES]:
        q = q.filter(ILLRequestModel.user_id == user.id)
    elif user.role == Role.LIBRARIAN.value and user.branch_code:
        q = q.filter(ILLRequestModel.branch_code == user.branch_code)
    rows = q.order_by(ILLRequestModel.created_at.desc()).all()
    return [
        {
            "id": r.id,
            "partner_code": r.partner_code,
            "partner_name": r.partner.name if r.partner else r.partner_code,
            "user_code": r.user.user_code,
            "branch_code": r.branch_code,
            "book_title": r.book_title,
            "book_author": r.book_author,
            "isbn": r.isbn,
            "status": r.status,
            "reject_reason": r.reject_reason,
            "created_at": r.created_at.isoformat(),
            "updated_at": r.updated_at.isoformat(),
        }
        for r in rows
    ]


def create_ill_request(
    db: Session,
    user: UserModel,
    partner_code: str,
    branch_code: str,
    book_title: str,
    book_author: str,
    isbn: str = "",
) -> Dict[str, Any]:
    if user.role not in [r.value for r in READER_ROLES]:
        raise DomainError("FORBIDDEN", "Chỉ Sinh viên và Giảng viên mới được gửi yêu cầu ILL.", 403, "Only readers may submit ILL requests.")
    p_code = (partner_code or "ABC").strip().upper()
    partner = db.query(PartnerLibraryModel).filter(PartnerLibraryModel.code == p_code).first()
    if not partner:
        raise DomainError("PARTNER_NOT_FOUND", "Không tìm thấy thư viện đối tác.", 404, "Partner library not found.")
    if partner.status != PartnerStatus.ACTIVE.value:
        raise DomainError("PARTNER_PAUSED", "Thư viện đối tác đang Tạm dừng liên kết.", 400, "Partner library is currently paused.")
    if partner_adapter.is_circuit_open(p_code, partner.status):
        raise DomainError("PARTNER_CIRCUIT_OPEN", "Kết nối tới thư viện đối tác đang tạm gián đoạn.", 503, "Partner library connection temporarily unavailable.")
    if not db.query(BranchModel).filter(BranchModel.code == branch_code).first():
        raise DomainError("BRANCH_NOT_FOUND", f"Chi nhánh nhận '{branch_code}' không tồn tại.", 404, f"Branch '{branch_code}' not found.")
    if not book_title.strip() or not book_author.strip():
        raise DomainError("INVALID_ILL_REQUEST", "Vui lòng nhập đầy đủ tên sách và tác giả.", 400, "Book title and author are required.")

    now = clock.now()
    req = ILLRequestModel(
        partner_code=p_code,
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

    partner_order = create_partner_order(
        partner_code=p_code,
        external_ref=f"ILL-{req.id}",
        requester_code=user.user_code,
        pickup_branch_code=branch_code,
        book_title=req.book_title,
        book_author=req.book_author,
        isbn=req.isbn or "",
    )

    log_audit(
        db,
        user.user_code,
        "ILL_SUBMIT",
        "ILLRequest",
        req.id,
        after_state={"title": req.book_title, "partner": p_code, "stock_reserved": partner_order["stock_reserved"]},
    )
    db.commit()
    return {
        "id": req.id,
        "status": req.status,
        "partner_code": p_code,
        "partner_order_id": partner_order["partner_order_id"],
        "stock_reserved": partner_order["stock_reserved"],
    }


def transition_ill_request(
    db: Session,
    actor: UserModel,
    ill_id: int,
    new_status: str,
    reject_reason: str = "",
) -> Dict[str, Any]:
    if actor.role not in (Role.LIBRARIAN.value, Role.ADMIN.value):
        raise DomainError("FORBIDDEN", "Chỉ Thủ thư hoặc Admin mới được cập nhật trạng thái ILL.", 403, "Forbidden.")
    req = db.query(ILLRequestModel).options(joinedload(ILLRequestModel.user)).filter(ILLRequestModel.id == ill_id).first()
    if not req:
        raise DomainError("ILL_NOT_FOUND", "Không tìm thấy yêu cầu ILL.", 404, "ILL request not found.")
    if actor.role == Role.LIBRARIAN.value and req.branch_code != actor.branch_code:
        raise DomainError("BRANCH_ACCESS_DENIED", "Thủ thư chỉ được xử lý yêu cầu thuộc chi nhánh mình.", 403, "Branch access denied.")
    if not can_transition_ill(req.status, new_status):
        raise DomainError("ILL_INVALID_TRANSITION", f"Không thể chuyển từ '{req.status}' sang '{new_status}'.", 400, f"Invalid transition from '{req.status}' to '{new_status}'.")
    if new_status == "REJECTED" and not reject_reason.strip():
        raise DomainError("ILL_REJECT_REASON_REQUIRED", "Từ chối yêu cầu ILL bắt buộc nhập lý do.", 400, "Rejection reason is required.")
    before = {"status": req.status}
    req.status = new_status
    if new_status == "REJECTED":
        req.reject_reason = reject_reason.strip()
    req.updated_at = clock.now()

    sync_partner_order_status(f"ILL-{req.id}", new_status, note=req.reject_reason or f"Updated by {actor.user_code}")

    log_audit(db, actor.user_code, "ILL_TRANSITION", "ILLRequest", req.id, before, {"status": new_status}, req.reject_reason)
    MultiChannelNotificationAdapter.dispatch(
        db,
        req.user.user_code,
        "ILL_STATUS_CHANGED",
        f"Cập nhật ILL #{req.id}: {new_status}",
        f"ILL #{req.id} status: {new_status}",
        f"Sách '{req.book_title}' đã chuyển sang trạng thái {new_status}.",
        f"Book '{req.book_title}' moved to status {new_status}.",
    )
    db.commit()
    return {"id": req.id, "status": req.status}
