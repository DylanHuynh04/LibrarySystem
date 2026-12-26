"""
Kiểm thử Trả khác chi nhánh, Điều chuyển, Mượn liên thư viện (ILL - CR-1), Kiểm kê & Dashboard (F4, F6, CR-1, COR-2, COR-3, COR-5).
Nguồn yêu cầu: docs/Bốn cuốn sách(2).docx, docs/DESIGN.md (F4, F6, CR-1), README.md.
"""
from datetime import datetime

import pytest

from app.clock import set_mock_now
from app.models import AuditLog, Copy, User
from app.services.borrow_service import BorrowService
from app.services.catalog_service import CatalogService
from app.services.dashboard_service import DashboardService
from app.services.exceptions import BusinessError
from app.services.ill_service import ILLService
from app.services.reservation_service import ReservationService
from app.services.transfer_service import TransferService


def test_tc_tr01_cross_branch_return_in_transit_and_confirm_received(db_session):
    """TC_TR01 | F4 | Integration: Mượn CN10, trả CN03 (không người chờ) -> IN_TRANSIT về CN10, xác nhận nhận -> AVAILABLE tại CN10."""
    set_mock_now(datetime(2026, 6, 10, 9, 0))
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()
    tt03 = db_session.query(User).filter(User.user_code == "TT03").first()

    BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")
    ret = BorrowService.return_book(db_session, tt03, "CN10-0001")

    assert ret["is_cross_branch"] is True
    assert ret["copy"].status == "IN_TRANSIT"
    assert ret["fine"] is None
    tr = ret["transfer_request"]
    assert tr is not None
    assert tr.from_branch_code == "CN03"
    assert tr.to_branch_code == "CN10"
    assert tr.reason == "CROSS_BRANCH_RETURN"

    # TT03 không được xác nhận "Đã nhận" thay CN10
    with pytest.raises(BusinessError) as exc:
        TransferService.confirm_received(db_session, tt03, tr.id)
    assert exc.value.status_code == 403

    # TT10 xác nhận đã nhận -> AVAILABLE tại CN10
    done = TransferService.confirm_received(db_session, tt10, tr.id)
    copy = db_session.query(Copy).filter(Copy.barcode == "CN10-0001").first()
    assert done.status == "RECEIVED"
    assert copy.branch_code == "CN10"
    assert copy.status == "AVAILABLE"


def test_tc_tr02_cross_branch_return_kept_immediately_for_local_waiter(db_session):
    """TC_TR02 | F4, F2 | Integration: Trả CN03 khi có người chờ tại CN03 -> giữ lại CN03 ngay (HELD / READY_FOR_PICKUP)."""
    set_mock_now(datetime(2026, 6, 10, 9, 0))
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()
    tt03 = db_session.query(User).filter(User.user_code == "TT03").first()
    sv02 = db_session.query(User).filter(User.user_code == "SV02").first()

    # SV01 mượn CN10-0001 (đầu sách 1); làm hết bản CN03 để SV02 chờ PENDING_TRANSFER tại CN03
    BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")
    for c in db_session.query(Copy).filter(Copy.book_id == 1, Copy.branch_code == "CN03").all():
        BorrowService.checkout(db_session, tt03, "SV03", c.barcode)
    hold = ReservationService.reserve_book(db_session, sv02, book_id=1, pickup_branch_code="CN03")
    assert hold.status == "PENDING_TRANSFER"

    # SV01 trả CN10-0001 tại CN03 -> giữ lại ngay cho SV02
    ret = BorrowService.return_book(db_session, tt03, "CN10-0001")
    assert ret["is_cross_branch"] is True
    assert ret["copy"].branch_code == "CN03"
    assert ret["copy"].status == "HELD"
    assert ret["assigned_reservation"].id == hold.id
    assert ret["assigned_reservation"].status == "READY_FOR_PICKUP"


def test_tc_tr03_keep_at_return_branch_checks_waiter_queue_cor2(db_session):
    """TC_TR03 | F4, COR-2 | Regression: Giữ sách tại chi nhánh trả phải ưu tiên hàng đợi chờ tại chi nhánh đó."""
    set_mock_now(datetime(2026, 6, 10, 9, 0))
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()
    tt03 = db_session.query(User).filter(User.user_code == "TT03").first()
    sv02 = db_session.query(User).filter(User.user_code == "SV02").first()

    # Mượn CN10-0001, trả CN03 khi chưa có ai chờ -> IN_TRANSIT
    BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")
    ret = BorrowService.return_book(db_session, tt03, "CN10-0001")
    tr = ret["transfer_request"]
    assert tr.status == "IN_TRANSIT"

    # Sau đó mới phát sinh người chờ tại CN03 (đầu sách 1 còn bản ở CNNB nên tạo được PENDING_TRANSFER)
    for c in db_session.query(Copy).filter(Copy.book_id == 1, Copy.branch_code == "CN03").all():
        BorrowService.checkout(db_session, tt03, "SV03", c.barcode)
    hold = ReservationService.reserve_book(db_session, sv02, book_id=1, pickup_branch_code="CN03")
    assert hold.status == "PENDING_TRANSFER"

    kept = TransferService.keep_at_return_branch(db_session, tt03, tr.id)
    copy = db_session.query(Copy).filter(Copy.barcode == "CN10-0001").first()
    db_session.refresh(hold)
    assert kept.status == "KEPT_AT_RETURN_BRANCH"
    assert copy.branch_code == "CN03"
    assert copy.status == "HELD"
    assert hold.status == "READY_FOR_PICKUP"
    assert hold.copy_id == copy.id


def test_tc_tr04_reservation_transfer_create_and_receive(db_session):
    """TC_TR04 | F2, F4 | Integration: Điều chuyển thủ công phục vụ giữ chỗ liên chi nhánh -> READY_FOR_PICKUP."""
    set_mock_now(datetime(2026, 6, 10, 9, 0))
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()
    tt03 = db_session.query(User).filter(User.user_code == "TT03").first()
    sv01 = db_session.query(User).filter(User.user_code == "SV01").first()

    # Mượn hết bản ở CN03 rồi SV01 đặt giữ đầu sách 1 nhận tại CN03
    for c in db_session.query(Copy).filter(Copy.book_id == 1, Copy.branch_code == "CN03").all():
        BorrowService.checkout(db_session, tt03, "SV02", c.barcode)
    hold = ReservationService.reserve_book(db_session, sv01, book_id=1, pickup_branch_code="CN03")
    assert hold.status == "PENDING_TRANSFER"

    cn10_copy = db_session.query(Copy).filter(Copy.barcode == "CN10-0001").first()
    tr = TransferService.create_reservation_transfer(db_session, tt10, hold.id, cn10_copy.id)
    assert tr.status == "IN_TRANSIT"
    assert cn10_copy.status == "IN_TRANSIT"

    TransferService.confirm_received(db_session, tt03, tr.id)
    db_session.refresh(cn10_copy)
    db_session.refresh(hold)
    assert cn10_copy.branch_code == "CN03"
    assert cn10_copy.status == "HELD"
    assert hold.status == "READY_FOR_PICKUP"


def test_tc_ill01_full_lifecycle_reject_pause_and_branch_validation_cor5(db_session):
    """TC_ILL01 | CR-1, COR-5 | Integration: Vòng đời ILL đầy đủ, chặn chuyển sai/thiếu lý do từ chối/đối tác PAUSED/sai chi nhánh."""
    sv01 = db_session.query(User).filter(User.user_code == "SV01").first()
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()
    admin = db_session.query(User).filter(User.user_code == "ADMIN").first()

    # COR-5: Chi nhánh không tồn tại bị chặn 404
    with pytest.raises(BusinessError) as exc_br:
        ILLService.create_request(db_session, sv01, "ABC", "CN99", "Sách lạ", "Tác giả")
    assert exc_br.value.status_code == 404

    req = ILLService.create_request(db_session, sv01, "ABC", "CN10", "Design Patterns", "GoF", "978-0201633610")
    assert req.status == "SUBMITTED"

    # Không thể nhảy cóc sang LOANED
    with pytest.raises(BusinessError):
        ILLService.transition(db_session, tt10, req.id, "LOANED")

    for next_st in ("APPROVED", "IN_TRANSIT", "RECEIVED_AT_BRANCH", "LOANED", "RETURNED", "SENT_BACK"):
        req = ILLService.transition(db_session, tt10, req.id, next_st)
        assert req.status == next_st

    # REJECTED bắt buộc nhập lý do
    req2 = ILLService.create_request(db_session, sv01, "ABC", "CN10", "Clean Code", "Robert Martin")
    with pytest.raises(BusinessError):
        ILLService.transition(db_session, tt10, req2.id, "REJECTED", reject_reason="  ")
    req2 = ILLService.transition(db_session, tt10, req2.id, "REJECTED", reject_reason="Đối tác hết bản")
    assert req2.status == "REJECTED"
    assert req2.reject_reason == "Đối tác hết bản"

    # Đối tác PAUSED chặn yêu cầu mới
    ILLService.toggle_partner_status(db_session, admin, "ABC", "PAUSED")
    with pytest.raises(BusinessError) as exc_paused:
        ILLService.create_request(db_session, sv01, "ABC", "CN10", "Refactoring", "Martin Fowler")
    assert "tạm dừng" in exc_paused.value.message.lower()


def test_tc_dsh01_mark_lost_cor3_dashboard_five_states_and_audit_log(db_session):
    """TC_DSH01 | F6, AUD, COR-3 | Integration: Báo mất chỉ khi AVAILABLE; tổng 5 trạng thái = tổng bản; ghi AuditLog."""
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()
    admin = db_session.query(User).filter(User.user_code == "ADMIN").first()

    # COR-3: không thể báo mất bản đang ON_LOAN
    BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")
    c_loan = db_session.query(Copy).filter(Copy.barcode == "CN10-0001").first()
    with pytest.raises(BusinessError) as exc_lost:
        CatalogService.mark_copy_lost(db_session, c_loan.id, tt10, "Không hợp lệ")
    assert exc_lost.value.status_code == 409

    # Báo mất hợp lệ 1 bản AVAILABLE
    c_avail = db_session.query(Copy).filter(Copy.barcode == "CN10-0002").first()
    CatalogService.mark_copy_lost(db_session, c_avail.id, tt10, "Thất lạc kiểm kê")

    # Dashboard toàn trường: tổng 5 trạng thái = 48
    summary_all = DashboardService.get_summary(db_session, admin)
    assert sum(summary_all["inventory"].values()) == summary_all["total_copies"] == 48
    assert summary_all["inventory"]["ON_LOAN"] == 1
    assert summary_all["inventory"]["LOST"] == 1

    # Thủ thư CN10 bị khóa phạm vi chi nhánh (chỉ 16 bản)
    summary_cn10 = DashboardService.get_summary(db_session, tt10, branch_filter="CN03")
    assert summary_cn10["effective_branch"] == "CN10"
    assert summary_cn10["total_copies"] == 16

    # AuditLog có ghi nhận CHECKOUT & MARK_LOST
    actions = {log.action for log in db_session.query(AuditLog).all()}
    assert "CHECKOUT" in actions
    assert "MARK_LOST" in actions
