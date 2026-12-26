"""
Kiểm thử Đặt giữ chỗ, Hàng đợi FIFO, Hết hạn 3 ngày & Ưu tiên Giảng viên (F2, CR-2).
Nguồn yêu cầu: docs/Bốn cuốn sách(2).docx, docs/DESIGN.md (F2, CR-2), README.md.
Bao phủ: giữ chỗ cục bộ/liên chi nhánh, chặn khi toàn bộ ON_LOAN (kể cả quá hạn),
FIFO mặc định, hết hạn 3 ngày qua app.clock.set_mock_now(), công tắc lecturer_priority_enabled,
hủy giữ chỗ và checkout bản HELD.
"""
from datetime import datetime, timedelta

import pytest

from app.clock import set_mock_now
from app.models import Copy, User
from app.services.borrow_service import BorrowService
from app.services.exceptions import BusinessError
from app.services.policy_service import PolicyService
from app.services.reservation_service import ReservationService


def test_tc_hd01_reserve_local_and_cross_branch_pending_transfer(db_session):
    """TC_HD01 | F2 | Functional: Còn bản tại CN10 -> READY_FOR_PICKUP 3 ngày; chỉ còn CN khác -> PENDING_TRANSFER."""
    set_mock_now(datetime(2026, 6, 10, 9, 0))
    sv01 = db_session.query(User).filter(User.user_code == "SV01").first()
    sv02 = db_session.query(User).filter(User.user_code == "SV02").first()
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()

    # Đầu sách 1 có 2 bản tại CN10 -> SV01 đặt giữ tại CN10 -> READY_FOR_PICKUP
    r1 = ReservationService.reserve_book(db_session, sv01, book_id=1, pickup_branch_code="CN10")
    assert r1.status == "READY_FOR_PICKUP"
    assert r1.expires_at == datetime(2026, 6, 13, 9, 0, tzinfo=r1.expires_at.tzinfo)
    held_copy = db_session.query(Copy).filter(Copy.id == r1.copy_id).first()
    assert held_copy.status == "HELD"

    # Cho mượn nốt bản còn lại ở CN10 -> SV02 đặt tại CN10 nhưng CN03/CNNB còn -> PENDING_TRANSFER
    other_cn10 = db_session.query(Copy).filter(Copy.book_id == 1, Copy.branch_code == "CN10", Copy.status == "AVAILABLE").first()
    BorrowService.checkout(db_session, tt10, "SV03", other_cn10.barcode)
    r2 = ReservationService.reserve_book(db_session, sv02, book_id=1, pickup_branch_code="CN10")
    assert r2.status == "PENDING_TRANSFER"
    assert r2.copy_id is None


def test_tc_hd02_reserve_blocked_when_all_copies_on_loan_even_overdue(db_session):
    """TC_HD02 | F2 | Negative: Chặn đặt giữ chỗ khi tất cả bản sách đang ON_LOAN (kể cả đã quá hạn)."""
    set_mock_now(datetime(2026, 5, 1, 9, 0))
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()
    tt03 = db_session.query(User).filter(User.user_code == "TT03").first()
    ttnb = db_session.query(User).filter(User.user_code == "TTNB").first()
    sv05 = db_session.query(User).filter(User.user_code == "SV05").first()

    # Cho mượn toàn bộ 6 bản của đầu sách 1
    for lib, code in ((tt10, "CN10"), (tt03, "CN03"), (ttnb, "CNNB")):
        copies = db_session.query(Copy).filter(Copy.book_id == 1, Copy.branch_code == code).all()
        for c in copies:
            BorrowService.checkout(db_session, lib, "GV01", c.barcode)

    # Tua qua hạn trả
    set_mock_now(datetime(2026, 12, 1, 9, 0))
    with pytest.raises(BusinessError) as exc:
        ReservationService.reserve_book(db_session, sv05, book_id=1, pickup_branch_code="CN10")
    assert "không có bản khả dụng" in exc.value.message.lower()


def test_tc_hd03_duplicate_hold_and_already_borrowing_blocked(db_session):
    """TC_HD03 | F2 | Negative: Chặn đặt giữ chỗ trùng đầu sách và chặn khi bạn đọc đang mượn sách đó."""
    set_mock_now(datetime(2026, 6, 10, 9, 0))
    sv01 = db_session.query(User).filter(User.user_code == "SV01").first()
    sv02 = db_session.query(User).filter(User.user_code == "SV02").first()
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()

    ReservationService.reserve_book(db_session, sv01, book_id=1, pickup_branch_code="CN10")
    with pytest.raises(BusinessError):
        ReservationService.reserve_book(db_session, sv01, book_id=1, pickup_branch_code="CN03")

    BorrowService.checkout(db_session, tt10, "SV02", "CN10-0002")
    with pytest.raises(BusinessError):
        ReservationService.reserve_book(db_session, sv02, book_id=1, pickup_branch_code="CN10")


def test_tc_hd04_fifo_queue_and_lecturer_priority_toggle_cr2(db_session):
    """TC_HD04 | F2, CR-2 | Functional: Mặc định FIFO; bật lecturer_priority_enabled GV đứng trước SV nhưng không đẩy READY_FOR_PICKUP."""
    # Đặt mốc thời gian trước khi checkout để tránh lệch ngày mượn > ngày trả
    set_mock_now(datetime(2026, 6, 1, 9, 0))
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()
    sv01 = db_session.query(User).filter(User.user_code == "SV01").first()
    sv02 = db_session.query(User).filter(User.user_code == "SV02").first()
    gv01 = db_session.query(User).filter(User.user_code == "GV01").first()
    gv02 = db_session.query(User).filter(User.user_code == "GV02").first()

    # Giữ 1 bản CN10 cho SV01 -> READY_FOR_PICKUP (không bao giờ bị GV đẩy)
    r_sv1 = ReservationService.reserve_book(db_session, sv01, book_id=1, pickup_branch_code="CN10")
    assert r_sv1.status == "READY_FOR_PICKUP"

    # Cho mượn bản thứ 2 của CN10 để các lệnh sau ở CN10 vào PENDING_TRANSFER
    cn10_other = db_session.query(Copy).filter(Copy.book_id == 1, Copy.branch_code == "CN10", Copy.status == "AVAILABLE").first()
    BorrowService.checkout(db_session, tt10, "SV03", cn10_other.barcode)

    # SV02 đặt trước, GV01 đặt sau, GV02 đặt cuối
    set_mock_now(datetime(2026, 6, 1, 9, 10))
    r_sv2 = ReservationService.reserve_book(db_session, sv02, book_id=1, pickup_branch_code="CN10")
    set_mock_now(datetime(2026, 6, 1, 9, 20))
    r_gv1 = ReservationService.reserve_book(db_session, gv01, book_id=1, pickup_branch_code="CN10")
    set_mock_now(datetime(2026, 6, 1, 9, 30))
    r_gv2 = ReservationService.reserve_book(db_session, gv02, book_id=1, pickup_branch_code="CN10")

    # CR-2 mặc định TẮT -> FIFO: SV01 (ready), SV02, GV01, GV02
    assert PolicyService.get_config(db_session)["lecturer_priority_enabled"] is False
    q_fifo = ReservationService.get_queue_for_book(db_session, book_id=1)
    assert [r.id for r in q_fifo] == [r_sv1.id, r_sv2.id, r_gv1.id, r_gv2.id]

    # Bật CR-2 -> SV01 (READY) vẫn đứng đầu; nhóm chờ: GV01, GV02 (FIFO), SV02
    PolicyService.update_policy(db_session, "lecturer_priority_enabled", "true", "ADMIN")
    q_prio = ReservationService.get_queue_for_book(db_session, book_id=1)
    assert [r.id for r in q_prio] == [r_sv1.id, r_gv1.id, r_gv2.id, r_sv2.id]

    # Khi bản cn10_other được trả -> gán cho GV01 (ưu tiên), không phải SV02
    set_mock_now(datetime(2026, 6, 2, 9, 0))
    ret = BorrowService.return_book(db_session, tt10, cn10_other.barcode)
    assert ret["assigned_reservation"].id == r_gv1.id
    assert ret["assigned_reservation"].status == "READY_FOR_PICKUP"


def test_tc_hd05_hold_expires_after_three_days_and_promotes_next(db_session):
    """TC_HD05 | F2 | Time/BVA: Giữ chỗ hết hạn sau 3 ngày (qua set_mock_now) -> nhường người kế tiếp hoặc AVAILABLE."""
    start = datetime(2026, 6, 10, 9, 0)
    set_mock_now(start)
    sv01 = db_session.query(User).filter(User.user_code == "SV01").first()
    sv02 = db_session.query(User).filter(User.user_code == "SV02").first()
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()

    r1 = ReservationService.reserve_book(db_session, sv01, book_id=1, pickup_branch_code="CN10")
    cn10_other = db_session.query(Copy).filter(Copy.book_id == 1, Copy.branch_code == "CN10", Copy.status == "AVAILABLE").first()
    BorrowService.checkout(db_session, tt10, "SV03", cn10_other.barcode)
    r2 = ReservationService.reserve_book(db_session, sv02, book_id=1, pickup_branch_code="CN10")
    assert r2.status == "PENDING_TRANSFER"

    # Đúng 3 ngày (chưa quá hạn) -> chưa hết hạn
    set_mock_now(start + timedelta(days=3))
    assert ReservationService.expire_holds(db_session) == 0

    # Quá 3 ngày 1 phút -> r1 EXPIRED, sách chuyển ngay sang READY_FOR_PICKUP cho r2
    set_mock_now(start + timedelta(days=3, minutes=1))
    assert ReservationService.expire_holds(db_session) == 1
    db_session.refresh(r1)
    db_session.refresh(r2)
    assert r1.status == "EXPIRED"
    assert r2.status == "READY_FOR_PICKUP"
    assert r2.copy_id == r1.copy_id

    # Quá thêm 3 ngày nữa (không còn người chờ) -> r2 EXPIRED, bản sách về AVAILABLE
    set_mock_now(start + timedelta(days=6, minutes=2))
    assert ReservationService.expire_holds(db_session) == 1
    db_session.refresh(r2)
    copy = db_session.query(Copy).filter(Copy.id == r2.copy_id).first()
    assert r2.status == "EXPIRED"
    assert copy.status == "AVAILABLE"


def test_tc_hd06_cancel_and_checkout_held_copy_rules(db_session):
    """TC_HD06 | F2, CO | Functional: Chỉ chủ giữ chỗ mới checkout được bản HELD; hủy giải phóng bản sách."""
    set_mock_now(datetime(2026, 6, 10, 9, 0))
    sv01 = db_session.query(User).filter(User.user_code == "SV01").first()
    sv02 = db_session.query(User).filter(User.user_code == "SV02").first()
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()

    r1 = ReservationService.reserve_book(db_session, sv01, book_id=1, pickup_branch_code="CN10")
    copy = db_session.query(Copy).filter(Copy.id == r1.copy_id).first()

    # SV02 không thể mượn bản đang HELD cho SV01
    with pytest.raises(BusinessError) as exc:
        BorrowService.checkout(db_session, tt10, "SV02", copy.barcode)
    assert exc.value.status_code == 409

    # SV02 không thể hủy giữ chỗ của SV01
    with pytest.raises(BusinessError) as exc_cancel:
        ReservationService.cancel_reservation(db_session, sv02, r1.id)
    assert exc_cancel.value.status_code == 403

    # SV01 nhận đúng bản sách giữ -> FULFILLED
    BorrowService.checkout(db_session, tt10, "SV01", copy.barcode)
    db_session.refresh(r1)
    assert r1.status == "FULFILLED"

    # Tạo giữ chỗ khác rồi hủy -> bản sách về AVAILABLE
    r2 = ReservationService.reserve_book(db_session, sv02, book_id=2, pickup_branch_code="CN10")
    held2 = db_session.query(Copy).filter(Copy.id == r2.copy_id).first()
    ReservationService.cancel_reservation(db_session, sv02, r2.id)
    db_session.refresh(r2)
    db_session.refresh(held2)
    assert r2.status == "CANCELLED"
    assert held2.status == "AVAILABLE"
