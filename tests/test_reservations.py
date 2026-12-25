"""
Kiểm thử Đặt giữ chỗ, Hàng đợi FIFO, Hết hạn 3 ngày & Công tắc ưu tiên Giảng viên (CR-2).
Truy vết yêu cầu: F2 (HD-01..HD-11, DT4, ST-H01..ST-H04, ST-C04, ST-C05), CR-2.
Nguồn: docs/Bốn cuốn sách(2).docx, docs/HANDOVER.md, docs/DESIGN.md.
"""
from datetime import datetime, timedelta

import pytest

from app.clock import set_mock_now
from app.models import AuditLog, Copy, Reservation, User
from app.services.borrow_service import BorrowService
from app.services.exceptions import BusinessError
from app.services.policy_service import PolicyService
from app.services.reservation_service import ReservationService
from tests.conftest import login_as


def _get_user(db_session, code: str) -> User:
    return db_session.query(User).filter(User.user_code == code).first()


def test_reserve_local_available_sets_ready_and_3_day_expiry(db_session):
    """TC-HD-01 | Req: F2 (HD-01, DT4-R5, ST-H01) | Có bản AVAILABLE tại chi nhánh nhận → HELD, READY_FOR_PICKUP 3 ngày."""
    sv01 = _get_user(db_session, "SV01")
    now = datetime(2026, 6, 1, 10, 0)
    set_mock_now(now)

    res = ReservationService.reserve_book(db_session, sv01, book_id=1, pickup_branch_code="CN10")
    assert res.status == "READY_FOR_PICKUP"
    assert res.copy_id is not None
    assert (res.expires_at - res.ready_at) == timedelta(days=3)

    copy = db_session.query(Copy).filter(Copy.id == res.copy_id).first()
    assert copy.status == "HELD"
    assert copy.branch_code == "CN10"


def test_reserve_remote_available_creates_pending_transfer(db_session):
    """TC-HD-02 | Req: F2 (HD-06, DT4-R7, ST-H02) | Bản AVAILABLE chỉ ở chi nhánh khác → PENDING_TRANSFER."""
    sv01 = _get_user(db_session, "SV01")
    for bc in ("CN03-0001", "CN03-0002"):
        db_session.query(Copy).filter(Copy.barcode == bc).first().status = "ON_LOAN"
    db_session.commit()

    res = ReservationService.reserve_book(db_session, sv01, book_id=1, pickup_branch_code="CN03")
    assert res.status == "PENDING_TRANSFER"
    assert res.copy_id is None


def test_reserve_blocked_when_all_copies_on_loan_even_overdue(db_session):
    """TC-HD-03 | Req: F2 (HD-02, DT4-R2, ST-X02) | Mọi bản đang ON_LOAN (kể cả quá hạn) → chặn đặt giữ chỗ."""
    tt10 = _get_user(db_session, "TT10")
    sv01 = _get_user(db_session, "SV01")
    sv02 = _get_user(db_session, "SV02")

    # Đưa toàn bộ bản của book_id=1 sang ON_LOAN (có bản mượn để quá hạn)
    set_mock_now(datetime(2026, 1, 1, 9, 0))
    BorrowService.checkout(db_session, tt10, "SV02", "CN10-0001")
    for c in db_session.query(Copy).filter(Copy.book_id == 1, Copy.barcode != "CN10-0001").all():
        c.status = "ON_LOAN"
    db_session.commit()

    # Giả lập thời điểm quá hạn rất xa
    set_mock_now(datetime(2026, 5, 1, 9, 0))
    with pytest.raises(BusinessError) as exc:
        ReservationService.reserve_book(db_session, sv01, book_id=1, pickup_branch_code="CN10")
    assert "không được đặt giữ chỗ" in exc.value.message.lower()

    # SV02 đang mượn chính đầu sách đó cũng bị chặn
    with pytest.raises(BusinessError):
        ReservationService.reserve_book(db_session, sv02, book_id=1, pickup_branch_code="CN10")


def test_duplicate_reservation_blocked(db_session):
    """TC-HD-04 | Req: F2 (HD-03, DT4-R3) | Không cho phép 1 bạn đọc đặt trùng 2 lệnh cùng đầu sách."""
    sv01 = _get_user(db_session, "SV01")
    ReservationService.reserve_book(db_session, sv01, book_id=1, pickup_branch_code="CN10")
    with pytest.raises(BusinessError) as exc:
        ReservationService.reserve_book(db_session, sv01, book_id=1, pickup_branch_code="CN03")
    assert "đã có lệnh giữ chỗ" in exc.value.message.lower()


def test_fifo_queue_when_lecturer_priority_disabled(db_session):
    """TC-HD-05 | Req: F2 (HD-04, HD-05, DT4-R6), CR-2 | Mặc định tắt ưu tiên GV → xếp đúng FIFO theo đầu sách."""
    sv01 = _get_user(db_session, "SV01")
    sv02 = _get_user(db_session, "SV02")
    gv01 = _get_user(db_session, "GV01")

    assert PolicyService.get_config(db_session)["lecturer_priority_enabled"] is False

    # Không có bản AVAILABLE tại CN03 & CNNB để cả 3 vào hàng đợi PENDING_TRANSFER
    for bc in ("CN03-0001", "CN03-0002", "CNNB-0001", "CNNB-0002"):
        db_session.query(Copy).filter(Copy.barcode == bc).first().status = "ON_LOAN"
    db_session.commit()

    set_mock_now(datetime(2026, 6, 1, 8, 0))
    r1 = ReservationService.reserve_book(db_session, sv01, book_id=1, pickup_branch_code="CN03")
    set_mock_now(datetime(2026, 6, 1, 8, 5))
    r2 = ReservationService.reserve_book(db_session, sv02, book_id=1, pickup_branch_code="CNNB")
    set_mock_now(datetime(2026, 6, 1, 8, 10))
    r3 = ReservationService.reserve_book(db_session, gv01, book_id=1, pickup_branch_code="CN03")

    queue = ReservationService.get_queue_for_book(db_session, book_id=1)
    assert [r.id for r in queue] == [r1.id, r2.id, r3.id]


def test_lecturer_priority_enabled_keeps_ready_and_fifo_within_role(db_session):
    """TC-HD-06 | Req: CR-2, F2 | Bật ưu tiên GV: GV đứng trước SV, cùng nhóm giữ FIFO, không đẩy người đã READY_FOR_PICKUP."""
    sv01 = _get_user(db_session, "SV01")
    sv02 = _get_user(db_session, "SV02")
    sv03 = _get_user(db_session, "SV03")
    gv01 = _get_user(db_session, "GV01")
    gv02 = _get_user(db_session, "GV02")

    PolicyService.update_policy(db_session, "lecturer_priority_enabled", "true", "ADMIN")

    # SV01 nhận bản tại CN10 -> READY_FOR_PICKUP
    set_mock_now(datetime(2026, 6, 1, 8, 0))
    r_ready = ReservationService.reserve_book(db_session, sv01, book_id=1, pickup_branch_code="CN10")
    assert r_ready.status == "READY_FOR_PICKUP"

    # Khóa bản CN03 để những người sau vào hàng đợi PENDING_TRANSFER
    for bc in ("CN03-0001", "CN03-0002"):
        db_session.query(Copy).filter(Copy.barcode == bc).first().status = "ON_LOAN"
    db_session.commit()

    set_mock_now(datetime(2026, 6, 1, 8, 5))
    r_sv2 = ReservationService.reserve_book(db_session, sv02, book_id=1, pickup_branch_code="CN03")
    set_mock_now(datetime(2026, 6, 1, 8, 10))
    r_gv1 = ReservationService.reserve_book(db_session, gv01, book_id=1, pickup_branch_code="CN03")
    set_mock_now(datetime(2026, 6, 1, 8, 15))
    r_sv3 = ReservationService.reserve_book(db_session, sv03, book_id=1, pickup_branch_code="CN03")
    set_mock_now(datetime(2026, 6, 1, 8, 20))
    r_gv2 = ReservationService.reserve_book(db_session, gv02, book_id=1, pickup_branch_code="CN03")

    queue = ReservationService.get_queue_for_book(db_session, book_id=1)
    assert [r.id for r in queue] == [r_ready.id, r_gv1.id, r_gv2.id, r_sv2.id, r_sv3.id]


def test_hold_expiry_after_3_days_releases_or_promotes_next(db_session):
    """TC-HD-07 | Req: F2 (HD-09, ST-C04, ST-C05, ST-H04, ARC-04) | Hết hạn 3 ngày qua set_mock_now() chuyển người kế hoặc trả về AVAILABLE."""
    sv01 = _get_user(db_session, "SV01")
    sv02 = _get_user(db_session, "SV02")

    # Kịch bản A: Chỉ có SV01 giữ chỗ -> sau 3 ngày về AVAILABLE
    set_mock_now(datetime(2026, 6, 1, 10, 0))
    r1 = ReservationService.reserve_book(db_session, sv01, book_id=2, pickup_branch_code="CN10")
    copy_id = r1.copy_id

    # Chưa quá 3 ngày (2 ngày 23 giờ) -> chưa hết hạn
    set_mock_now(datetime(2026, 6, 4, 9, 59))
    assert ReservationService.expire_holds(db_session) == 0

    # Đã quá 3 ngày -> hết hạn và về AVAILABLE
    set_mock_now(datetime(2026, 6, 4, 10, 1))
    assert ReservationService.expire_holds(db_session) == 1
    db_session.expire_all()
    assert db_session.query(Reservation).filter(Reservation.id == r1.id).first().status == "EXPIRED"
    assert db_session.query(Copy).filter(Copy.id == copy_id).first().status == "AVAILABLE"

    # Kịch bản B: SV01 giữ CN10 (đến khi hết hạn có SV02 đang chờ cùng CN10) -> chuyển cho SV02
    set_mock_now(datetime(2026, 6, 10, 10, 0))
    r_first = ReservationService.reserve_book(db_session, sv01, book_id=3, pickup_branch_code="CN10")
    r_next = Reservation(
        user_id=sv02.id,
        book_id=3,
        pickup_branch_code="CN10",
        status="PENDING_TRANSFER",
        created_at=datetime(2026, 6, 10, 11, 0),
    )
    db_session.add(r_next)
    db_session.commit()

    set_mock_now(datetime(2026, 6, 13, 10, 5))
    assert ReservationService.expire_holds(db_session) == 1
    db_session.expire_all()
    assert db_session.query(Reservation).filter(Reservation.id == r_first.id).first().status == "EXPIRED"
    r_next_db = db_session.query(Reservation).filter(Reservation.id == r_next.id).first()
    assert r_next_db.status == "READY_FOR_PICKUP"
    assert r_next_db.copy_id == r_first.copy_id


def test_cancel_reservation_and_owner_check(db_session):
    """TC-HD-08 | Req: F2 (ST-C05) | Hủy giữ chỗ giải phóng bản sách về AVAILABLE; chặn người khác hủy."""
    sv01 = _get_user(db_session, "SV01")
    sv02 = _get_user(db_session, "SV02")

    res = ReservationService.reserve_book(db_session, sv01, book_id=1, pickup_branch_code="CN10")
    copy_id = res.copy_id

    with pytest.raises(BusinessError) as exc:
        ReservationService.cancel_reservation(db_session, sv02, res.id)
    assert exc.value.status_code == 403

    ReservationService.cancel_reservation(db_session, sv01, res.id)
    db_session.expire_all()
    assert db_session.query(Reservation).filter(Reservation.id == res.id).first().status == "CANCELLED"
    assert db_session.query(Copy).filter(Copy.id == copy_id).first().status == "AVAILABLE"


def test_admin_toggle_lecturer_priority_switch_and_audit(client, db_session):
    """TC-CR2-01 | Req: CR-2 | Admin bật/tắt công tắc lecturer_priority_enabled và ghi AuditLog."""
    login_as(client, "ADMIN")
    r_on = client.post(
        "/admin/policies",
        data={"key": "lecturer_priority_enabled", "value": "true"},
        follow_redirects=False,
    )
    assert r_on.status_code == 303 and "msg=" in r_on.headers["location"]
    assert PolicyService.get_config(db_session)["lecturer_priority_enabled"] is True

    log = (
        db_session.query(AuditLog)
        .filter(AuditLog.action == "UPDATE_POLICY", AuditLog.entity_id == "lecturer_priority_enabled")
        .first()
    )
    assert log is not None
