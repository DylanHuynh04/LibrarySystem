"""
Kiểm thử Mượn, Trả, Gia hạn & Nhập bù biên bản mất mạng (F3, F4, F5, CO, COR-1).
Nguồn yêu cầu: docs/Bốn cuốn sách(2).docx, docs/DESIGN.md (F3, CO, F4, F5), README.md.
Bao phủ: giới hạn 4 (SV) / 20 (GV), SV không gia hạn, GV gia hạn 1 lần +4 tháng,
chặn gia hạn khi có người chờ/quá hạn, idempotency, dời ngày nghỉ,
nhập bù offline bắt buộc ngày hợp lệ + ghi chú, trả khác chi nhánh dùng lịch chi nhánh trả (COR-1).
"""
from datetime import date, datetime, timedelta

import pytest

from app.clock import set_mock_now
from app.models import Branch, Copy, Holiday, User
from app.services.borrow_service import BorrowService
from app.services.exceptions import BusinessError
from app.services.reservation_service import ReservationService
from tests.conftest import login_as


def test_tc_ln01_student_limit_four_and_calendar_month_due(db_session):
    """TC_LN01 | F3, CO | BVA: SV mượn tối đa 4 cuốn (cuốn thứ 5 bị chặn), hạn +1 tháng lịch."""
    set_mock_now(datetime(2026, 1, 31, 9, 0))
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()
    cn10_copies = (
        db_session.query(Copy)
        .filter(Copy.branch_code == "CN10", Copy.status == "AVAILABLE")
        .order_by(Copy.barcode)
        .all()
    )

    for i in range(4):
        res = BorrowService.checkout(db_session, tt10, "SV01", cn10_copies[i].barcode)
        # 31/01/2026 + 1 tháng lịch = 28/02/2026 (thứ Bảy, mở cửa)
        assert res["loan"].due_date == date(2026, 2, 28)

    with pytest.raises(BusinessError) as exc:
        BorrowService.checkout(db_session, tt10, "SV01", cn10_copies[4].barcode)
    assert "4 cuốn" in exc.value.message


def test_tc_ln02_lecturer_limit_twenty_and_four_month_due(db_session):
    """TC_LN02 | F3, CO | BVA: GV mượn tối đa 20 cuốn (cuốn thứ 21 bị chặn), hạn +4 tháng."""
    set_mock_now(datetime(2026, 3, 10, 9, 0))
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()
    tt03 = db_session.query(User).filter(User.user_code == "TT03").first()

    cn10_copies = db_session.query(Copy).filter(Copy.branch_code == "CN10").order_by(Copy.barcode).all()
    cn03_copies = db_session.query(Copy).filter(Copy.branch_code == "CN03").order_by(Copy.barcode).all()

    # Mượn 16 cuốn tại CN10 + 4 cuốn tại CN03 = 20 cuốn
    for c in cn10_copies[:16]:
        res = BorrowService.checkout(db_session, tt10, "GV01", c.barcode)
        assert res["loan"].due_date == date(2026, 7, 10)  # thứ Sáu
    for c in cn03_copies[:4]:
        BorrowService.checkout(db_session, tt03, "GV01", c.barcode)

    # Cuốn thứ 21 bị chặn
    with pytest.raises(BusinessError) as exc:
        BorrowService.checkout(db_session, tt03, "GV01", cn03_copies[4].barcode)
    assert "20 cuốn" in exc.value.message


def test_tc_co01_due_date_shifted_when_falling_on_closed_sunday_or_holiday(db_session):
    """TC_CO01 | CO, F5 | BVA: Hạn trả rơi vào Chủ nhật/ngày lễ tự động dời sang ngày mở cửa kế tiếp."""
    # 04/05/2026 + 1 tháng = 04/06/2026 (thứ Năm). Đặt 04/06 là ngày nghỉ -> dời sang 05/06
    set_mock_now(datetime(2026, 5, 4, 9, 0))
    db_session.add(Holiday(branch_code="CN10", holiday_date=date(2026, 6, 4), reason="Bảo trì"))
    db_session.commit()

    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()
    res = BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")
    assert res["due_date_shifted"] is True
    assert res["loan"].due_date == date(2026, 6, 5)


def test_tc_co02_checkout_rejects_unavailable_invalid_and_replays_idempotency(db_session):
    """TC_CO02 | CO | Negative/Idempotency: Chặn bản đang mượn/mã sai/bạn đọc sai; chống bấm đúp."""
    set_mock_now(datetime(2026, 6, 10, 9, 0))
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()

    first = BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001", idempotency_key="idem-001")
    replay = BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001", idempotency_key="idem-001")
    assert replay["idempotent_replay"] is True
    assert replay["loan"].id == first["loan"].id

    # Quét lại cuốn đang mượn (không idempotency key) -> 409
    with pytest.raises(BusinessError) as exc_on_loan:
        BorrowService.checkout(db_session, tt10, "SV02", "CN10-0001")
    assert exc_on_loan.value.status_code == 409

    # Mã vạch không tồn tại -> 404
    with pytest.raises(BusinessError) as exc_bad_copy:
        BorrowService.checkout(db_session, tt10, "SV02", "CN10-DOESNOTEXIST")
    assert exc_bad_copy.value.status_code == 404

    # Tài khoản thủ thư không phải bạn đọc hợp lệ -> 404
    with pytest.raises(BusinessError) as exc_bad_user:
        BorrowService.checkout(db_session, tt10, "TT10", "CN10-0002")
    assert exc_bad_user.value.status_code == 404


def test_tc_ln03_student_cannot_renew_and_button_hidden_in_ui(db_session, client):
    """TC_LN03 | F3 | Security/UI: SV không được gia hạn (ẩn nút trên UI và chặn 403 ở API)."""
    set_mock_now(datetime(2026, 6, 10, 9, 0))
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()
    sv01 = db_session.query(User).filter(User.user_code == "SV01").first()
    loan = BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")["loan"]

    with pytest.raises(BusinessError) as exc:
        BorrowService.renew_loan(db_session, sv01, loan.id)
    assert exc.value.status_code == 403

    login_as(client, "SV01")
    page = client.get("/my-loans")
    assert page.status_code == 200
    assert f"/loans/{loan.id}/renew" not in page.text


def test_tc_ln04_lecturer_renew_once_blocks_second_and_overdue(db_session):
    """TC_LN04 | F3 | Functional/BVA: GV gia hạn 1 lần (+4 tháng); chặn gia hạn lần 2 và khi quá hạn."""
    set_mock_now(datetime(2026, 3, 2, 9, 0))
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()
    gv01 = db_session.query(User).filter(User.user_code == "GV01").first()

    loan1 = BorrowService.checkout(db_session, tt10, "GV01", "CN10-0001")["loan"]
    old_due = loan1.due_date
    renewed = BorrowService.renew_loan(db_session, gv01, loan1.id)["loan"]
    assert renewed.renew_count == 1
    assert renewed.due_date >= date(old_due.year, old_due.month + 4, old_due.day)

    # Lần 2 bị chặn
    with pytest.raises(BusinessError) as exc_max:
        BorrowService.renew_loan(db_session, gv01, loan1.id)
    assert "tối đa" in exc_max.value.message.lower()

    # Khoản mượn khác đã quá hạn -> chặn gia hạn
    loan2 = BorrowService.checkout(db_session, tt10, "GV01", "CN10-0003")["loan"]
    set_mock_now(datetime(2026, 8, 1, 9, 0))
    with pytest.raises(BusinessError) as exc_overdue:
        BorrowService.renew_loan(db_session, gv01, loan2.id)
    assert "quá hạn" in exc_overdue.value.message.lower()


def test_tc_ln05_lecturer_renew_blocked_when_waiting_reservation_exists(db_session):
    """TC_LN05 | F3, F2 | Integration: Chặn GV gia hạn khi đầu sách đang có bạn đọc chờ giữ chỗ."""
    set_mock_now(datetime(2026, 6, 1, 9, 0))
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()
    gv01 = db_session.query(User).filter(User.user_code == "GV01").first()
    sv01 = db_session.query(User).filter(User.user_code == "SV01").first()

    # GV01 mượn bản của đầu sách 1 tại CN10
    loan = BorrowService.checkout(db_session, tt10, "GV01", "CN10-0001")["loan"]

    # Làm hết bản AVAILABLE ở CN03 bằng cách cho mượn hết, chỉ để CN10-0002 AVAILABLE -> SV01 đặt nhận tại CN03 -> PENDING_TRANSFER
    tt03 = db_session.query(User).filter(User.user_code == "TT03").first()
    BorrowService.checkout(db_session, tt03, "SV02", "CN03-0001")
    BorrowService.checkout(db_session, tt03, "SV02", "CN03-0002")
    hold = ReservationService.reserve_book(db_session, sv01, book_id=1, pickup_branch_code="CN03")
    assert hold.status == "PENDING_TRANSFER"

    with pytest.raises(BusinessError) as exc:
        BorrowService.renew_loan(db_session, gv01, loan.id)
    assert "chờ giữ chỗ" in exc.value.message.lower()


def test_tc_rt01_offline_backdated_return_validation_and_fine(db_session):
    """TC_RT01 | F4, F5 | Functional/Negative: Nhập bù mất mạng bắt buộc ngày hợp lệ và ghi chú số biên bản."""
    set_mock_now(datetime(2026, 6, 1, 9, 0))
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()
    loan = BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")["loan"]

    # Đến ngày 10/07/2026 mới nhập bù biên bản trả ngày 02/07/2026
    set_mock_now(datetime(2026, 7, 10, 9, 0))

    # Ngày tương lai bị chặn
    with pytest.raises(BusinessError) as exc_future:
        BorrowService.return_book(
            db_session, tt10, "CN10-0001", return_date=date(2026, 7, 11), return_note="BB-01"
        )
    assert "tương lai" in exc_future.value.message.lower()

    # Trước ngày mượn bị chặn
    with pytest.raises(BusinessError) as exc_before:
        BorrowService.return_book(
            db_session, tt10, "CN10-0001", return_date=date(2026, 5, 31), return_note="BB-02"
        )
    assert "trước ngày mượn" in exc_before.value.message.lower()

    # Thiếu ghi chú trả bù bị chặn
    with pytest.raises(BusinessError) as exc_note:
        BorrowService.return_book(
            db_session, tt10, "CN10-0001", return_date=date(2026, 7, 2), return_note="   "
        )
    assert "ghi chú" in exc_note.value.message.lower()

    # Hợp lệ: ngày trả 02/07 (hạn 01/07) -> chỉ trễ 1 ngày mở cửa (2.000đ) thay vì tính theo 10/07
    assert loan.due_date == date(2026, 7, 1)
    res = BorrowService.return_book(
        db_session, tt10, "CN10-0001", return_date=date(2026, 7, 2), return_note="BB-OFFLINE-001"
    )
    assert res["loan"].return_date == date(2026, 7, 2)
    assert res["loan"].return_note == "BB-OFFLINE-001"
    assert res["fine_result"]["late_days"] == 1
    assert res["fine_result"]["fine_vnd"] == 2000

    # Trả lặp bị chặn 409
    with pytest.raises(BusinessError) as exc_dup:
        BorrowService.return_book(db_session, tt10, "CN10-0001")
    assert exc_dup.value.status_code == 409


def test_tc_rt02_cross_branch_return_uses_return_branch_closed_weekday_cor1(db_session):
    """TC_RT02 | F4, F5, COR-1 | Regression: Trả khác chi nhánh phải dùng closed_weekday của chi nhánh trả (B)."""
    # Đặt chi nhánh trả CN03 nghỉ thứ Bảy (5); CN10 giữ nguyên nghỉ Chủ nhật (6)
    cn03 = db_session.query(Branch).filter(Branch.code == "CN03").first()
    cn03.closed_weekday = 5
    db_session.commit()

    set_mock_now(datetime(2026, 5, 12, 9, 0))
    tt10 = db_session.query(User).filter(User.user_code == "TT10").first()
    tt03 = db_session.query(User).filter(User.user_code == "TT03").first()
    loan = BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")["loan"]
    # Hạn: 12/06/2026 (thứ Sáu). Trả tại CN03 vào thứ Bảy 13/06/2026 (ngày đóng cửa của CN03) -> 0 ngày trễ!
    assert loan.due_date == date(2026, 6, 12)
    assert (loan.due_date + timedelta(days=1)).weekday() == 5

    # Mock hôm nay là 13/06/2026 để mô phỏng trả đúng ngày thứ Bảy
    set_mock_now(datetime(2026, 6, 13, 10, 0))
    res = BorrowService.return_book(db_session, tt03, "CN10-0001")
    assert res["fine_result"]["late_days"] == 0
    assert res["fine_result"]["fine_vnd"] == 0
    assert res["is_cross_branch"] is True
