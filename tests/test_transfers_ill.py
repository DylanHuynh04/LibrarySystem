"""
Kiểm thử Điều chuyển sách giữa chi nhánh (F4/F2) & Mượn liên thư viện ĐH ABC (CR-1).
Truy vết yêu cầu: F4 (TR-01..TR-06, ST-C09..ST-C12, ST-S01, ST-S02), CR-1, COR-2, COR-5.
Nguồn: docs/Bốn cuốn sách(2).docx, docs/HANDOVER.md, docs/DESIGN.md.
"""
from datetime import datetime

import pytest

from app.clock import set_mock_now
from app.models import AuditLog, Copy, Reservation, TransferRequest, User
from app.services.borrow_service import BorrowService
from app.services.exceptions import BusinessError
from app.services.ill_service import ILLService
from app.services.reservation_service import ReservationService
from app.services.transfer_service import TransferService


def _get_user(db_session, code: str) -> User:
    return db_session.query(User).filter(User.user_code == code).first()


# --- Điều chuyển sách giữa chi nhánh ---


def test_reservation_transfer_create_and_receive_flow(db_session):
    """TC-TR-01 | Req: F2, F4 (HD-07, HD-08, ST-C11, ST-C12) | TT10 tạo lệnh điều chuyển CN10 → CN03; TT03 xác nhận nhận → HELD 3 ngày."""
    tt10 = _get_user(db_session, "TT10")
    tt03 = _get_user(db_session, "TT03")
    sv01 = _get_user(db_session, "SV01")

    for bc in ("CN03-0001", "CN03-0002"):
        db_session.query(Copy).filter(Copy.barcode == bc).first().status = "ON_LOAN"
    db_session.commit()

    set_mock_now(datetime(2026, 6, 1, 9, 0))
    res = ReservationService.reserve_book(db_session, sv01, book_id=1, pickup_branch_code="CN03")
    copy_cn10 = db_session.query(Copy).filter(Copy.barcode == "CN10-0001").first()

    # TT03 không được phép tự xuất sách của CN10
    with pytest.raises(BusinessError) as e_exp:
        TransferService.create_reservation_transfer(db_session, tt03, res.id, copy_cn10.id)
    assert e_exp.value.status_code == 403

    tr = TransferService.create_reservation_transfer(db_session, tt10, res.id, copy_cn10.id)
    assert tr.status == "IN_TRANSIT"
    assert tr.from_branch_code == "CN10" and tr.to_branch_code == "CN03"

    # TT10 không được xác nhận nhận ở chi nhánh đích CN03
    with pytest.raises(BusinessError) as e_rec:
        TransferService.confirm_received(db_session, tt10, tr.id)
    assert e_rec.value.status_code == 403

    TransferService.confirm_received(db_session, tt03, tr.id)
    db_session.expire_all()
    copy_after = db_session.query(Copy).filter(Copy.id == copy_cn10.id).first()
    res_after = db_session.query(Reservation).filter(Reservation.id == res.id).first()
    assert copy_after.branch_code == "CN03"
    assert copy_after.status == "HELD"
    assert res_after.status == "READY_FOR_PICKUP"
    assert res_after.expires_at is not None


def test_cross_branch_return_confirm_received_back_at_owner(db_session):
    """TC-TR-02 | Req: F4 (TR-02, ST-S01) | Chuỗi CN10 → mượn → trả CN03 → IN_TRANSIT → TT10 xác nhận nhận → AVAILABLE tại CN10."""
    tt10 = _get_user(db_session, "TT10")
    tt03 = _get_user(db_session, "TT03")

    BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")
    ret = BorrowService.return_book(db_session, tt03, "CN10-0001")
    tr = ret["transfer_request"]

    TransferService.confirm_received(db_session, tt10, tr.id)
    db_session.expire_all()
    copy = db_session.query(Copy).filter(Copy.barcode == "CN10-0001").first()
    tr_db = db_session.query(TransferRequest).filter(TransferRequest.id == tr.id).first()
    assert copy.branch_code == "CN10"
    assert copy.status == "AVAILABLE"
    assert tr_db.status == "RECEIVED"


def test_keep_at_return_branch_with_and_without_waiting_hold_cor2(db_session):
    """TC-TR-03 | Req: F4 (TR-03, ST-S02, COR-2) | Giữ lại tại chi nhánh trả: không người chờ → AVAILABLE; có người chờ → HELD."""
    tt10 = _get_user(db_session, "TT10")
    tt03 = _get_user(db_session, "TT03")
    ttnb = _get_user(db_session, "TTNB")
    sv02 = _get_user(db_session, "SV02")

    # Kịch bản A: Không có người chờ -> AVAILABLE tại CN03; TTNB bị chặn 403
    BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")
    tr1 = BorrowService.return_book(db_session, tt03, "CN10-0001")["transfer_request"]

    with pytest.raises(BusinessError) as e_br:
        TransferService.keep_at_return_branch(db_session, ttnb, tr1.id)
    assert e_br.value.status_code == 403

    TransferService.keep_at_return_branch(db_session, tt03, tr1.id)
    db_session.expire_all()
    c1 = db_session.query(Copy).filter(Copy.barcode == "CN10-0001").first()
    assert c1.branch_code == "CN03"
    assert c1.status == "AVAILABLE"

    # Kịch bản B (COR-2): Có người chờ tại CN03 -> HELD & READY_FOR_PICKUP cho SV02
    BorrowService.checkout(db_session, tt10, "SV01", "CN10-0002")
    tr2 = BorrowService.return_book(db_session, tt03, "CN10-0002")["transfer_request"]
    res = Reservation(
        user_id=sv02.id,
        book_id=1,
        pickup_branch_code="CN03",
        status="PENDING_TRANSFER",
        created_at=datetime(2026, 6, 1, 9, 0),
    )
    db_session.add(res)
    db_session.commit()

    TransferService.keep_at_return_branch(db_session, tt03, tr2.id)
    db_session.expire_all()
    c2 = db_session.query(Copy).filter(Copy.barcode == "CN10-0002").first()
    res_db = db_session.query(Reservation).filter(Reservation.id == res.id).first()
    assert c2.branch_code == "CN03"
    assert c2.status == "HELD"
    assert res_db.status == "READY_FOR_PICKUP"


# --- Mượn liên thư viện ĐH ABC (CR-1) ---


def test_ill_full_lifecycle_and_audit_log(db_session):
    """TC-ILL-01 | Req: CR-1 (IT-09) | Vòng đời đầy đủ SUBMITTED → ... → SENT_BACK kèm AuditLog."""
    sv01 = _get_user(db_session, "SV01")
    tt10 = _get_user(db_session, "TT10")

    req = ILLService.create_request(
        db_session, sv01, "ABC", "CN10", "Clean Architecture", "Robert C. Martin", "978-0134494166"
    )
    assert req.status == "SUBMITTED"

    steps = ["APPROVED", "IN_TRANSIT", "RECEIVED_AT_BRANCH", "LOANED", "RETURNED", "SENT_BACK"]
    for st in steps:
        req = ILLService.transition(db_session, tt10, req.id, st)
        assert req.status == st

    # Từ trạng thái cuối SENT_BACK không chuyển được nữa
    with pytest.raises(BusinessError):
        ILLService.transition(db_session, tt10, req.id, "APPROVED")

    logs = db_session.query(AuditLog).filter(AuditLog.entity_type == "ILLRequest", AuditLog.entity_id == str(req.id)).all()
    assert len(logs) == 7  # 1 submit + 6 transitions


def test_ill_reject_requires_reason_and_invalid_jump_blocked(db_session):
    """TC-ILL-02 | Req: CR-1 | Từ chối bắt buộc có lý do; chặn nhảy cóc trạng thái."""
    sv01 = _get_user(db_session, "SV01")
    tt10 = _get_user(db_session, "TT10")

    req = ILLService.create_request(db_session, sv01, "ABC", "CN10", "DDD", "Eric Evans")

    # Nhảy thẳng SUBMITTED -> LOANED bị chặn
    with pytest.raises(BusinessError):
        ILLService.transition(db_session, tt10, req.id, "LOANED")

    # REJECTED thiếu lý do bị chặn
    with pytest.raises(BusinessError):
        ILLService.transition(db_session, tt10, req.id, "REJECTED", "")

    rej = ILLService.transition(db_session, tt10, req.id, "REJECTED", "Đối tác hết bản sao")
    assert rej.status == "REJECTED"
    assert rej.reject_reason == "Đối tác hết bản sao"


def test_ill_paused_partner_and_branch_role_permissions_cor5(db_session):
    """TC-ILL-03 | Req: CR-1 (COR-5) | Chặn tạo ILL khi ĐH ABC PAUSED; kiểm tra branch tồn tại; phân quyền chi nhánh."""
    admin = _get_user(db_session, "ADMIN")
    sv01 = _get_user(db_session, "SV01")
    tt03 = _get_user(db_session, "TT03")

    # COR-5: chi nhánh không tồn tại trả BusinessError 404 (không gây IntegrityError)
    with pytest.raises(BusinessError) as e_br:
        ILLService.create_request(db_session, sv01, "ABC", "CN99", "Clean Code", "Robert Martin")
    assert e_br.value.status_code == 404

    req = ILLService.create_request(db_session, sv01, "ABC", "CN10", "Refactoring", "Martin Fowler")

    # TT03 không được duyệt ILL của CN10
    with pytest.raises(BusinessError) as e_perm:
        ILLService.transition(db_session, tt03, req.id, "APPROVED")
    assert e_perm.value.status_code == 403

    # SV01 không được đổi trạng thái đối tác
    with pytest.raises(BusinessError) as e_role:
        ILLService.toggle_partner_status(db_session, sv01, "ABC", "PAUSED")
    assert e_role.value.status_code == 403

    # Admin tạm dừng ĐH ABC -> chặn tạo yêu cầu ILL mới
    ILLService.toggle_partner_status(db_session, admin, "ABC", "PAUSED")
    with pytest.raises(BusinessError) as e_paused:
        ILLService.create_request(db_session, sv01, "ABC", "CN10", "Sách mới", "Tác giả")
    assert "Tạm dừng" in e_paused.value.message
