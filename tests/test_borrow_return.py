"""
Kiểm thử Mượn tại quầy (CO), Gia hạn (F3), Trả sách khác chi nhánh & Nhập bù offline (F4).
Truy vết yêu cầu: CO (CO-01..CO-14), F3 (LN-01..LN-07, DT2), F4 (RT-01..RT-15, TR-01..TR-06, DT6), F5, COR-1.
Nguồn: docs/Bốn cuốn sách(2).docx, docs/HANDOVER.md, docs/DESIGN.md.
"""
from datetime import date, datetime
from urllib.parse import unquote_plus

import pytest

from app.clock import set_mock_now
from app.models import AuditLog, Copy, Loan, Reservation, TransferRequest, User
from app.services.borrow_service import BorrowService
from app.services.exceptions import BusinessError
from app.services.reservation_service import ReservationService
from app.utils import add_months
from tests.conftest import login_as


def _get_user(db_session, code: str) -> User:
    return db_session.query(User).filter(User.user_code == code).first()


# --- Cho mượn tại quầy (Checkout) & Giới hạn 4 (SV) / 20 (GV) ---


def test_checkout_student_and_lecturer_due_dates(db_session):
    """TC-CO-01 | Req: CO (CO-01, CO-02), F3 | SV mượn hạn +1 tháng; GV mượn hạn +4 tháng (1 học kỳ)."""
    tt10 = _get_user(db_session, "TT10")
    set_mock_now(datetime(2026, 6, 1, 9, 0))

    r_sv = BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")
    assert r_sv["loan"].borrow_date == date(2026, 6, 1)
    assert r_sv["loan"].due_date == date(2026, 7, 1)  # T4 mở cửa
    assert r_sv["due_date_shifted"] is False

    r_gv = BorrowService.checkout(db_session, tt10, "GV01", "CN10-0002")
    assert r_gv["loan"].due_date == date(2026, 10, 1)  # +4 tháng


def test_checkout_due_date_shifts_when_landing_on_sunday_or_holiday(db_session):
    """TC-CO-02 | Req: CO (CO-10), F5 | Hạn trả rơi vào ngày đóng cửa (CN / 30/4 & 1/5) tự dời sang ngày mở cửa kế tiếp."""
    tt10 = _get_user(db_session, "TT10")
    # 2026-03-30 + 1 tháng = 2026-04-30 (lễ) -> 01/05 (lễ) -> 02/05 (T7 mở cửa)
    set_mock_now(datetime(2026, 3, 30, 9, 0))
    r_hol = BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")
    assert r_hol["loan"].due_date == date(2026, 5, 2)
    assert r_hol["due_date_shifted"] is True

    # Kiểm tra quy tắc cộng tháng lịch cuối tháng: 31/01 + 1 tháng = 28/02 (hoặc 29/02 năm nhuận)
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2024, 1, 31), 1) == date(2024, 2, 29)


def test_student_max_4_books_limit(db_session):
    """TC-F3-01 | Req: F3, CO (CO-03, DT1-R5, DT1-R6) | SV mượn cuốn thứ 4 thành công, cuốn thứ 5 bị chặn."""
    tt10 = _get_user(db_session, "TT10")
    for idx in range(1, 5):
        BorrowService.checkout(db_session, tt10, "SV01", f"CN10-{idx:04d}")

    with pytest.raises(BusinessError) as exc:
        BorrowService.checkout(db_session, tt10, "SV01", "CN10-0005")
    assert "4" in exc.value.message


def test_lecturer_max_20_books_limit(db_session):
    """TC-F3-02 | Req: F3, CO (CO-04) | GV mượn cuốn thứ 20 thành công, cuốn thứ 21 bị chặn."""
    tt10 = _get_user(db_session, "TT10")
    tt03 = _get_user(db_session, "TT03")
    # CN10 có 16 bản, CN03 có 16 bản -> đủ 21 bản để test đúng ngưỡng biên 20/21
    for idx in range(1, 17):
        BorrowService.checkout(db_session, tt10, "GV01", f"CN10-{idx:04d}")
    for idx in range(1, 5):
        BorrowService.checkout(db_session, tt03, "GV01", f"CN03-{idx:04d}")

    assert db_session.query(Loan).filter(Loan.status == "ON_LOAN").count() == 20

    with pytest.raises(BusinessError) as exc:
        BorrowService.checkout(db_session, tt03, "GV01", "CN03-0005")
    assert "20" in exc.value.message


def test_checkout_invalid_codes_non_available_and_held_checks(db_session):
    """TC-CO-03 | Req: CO (CO-05..CO-09) | Chặn mã sai, sách không khả dụng, sách đang giữ cho người khác; đúng người nhận được."""
    tt10 = _get_user(db_session, "TT10")
    sv01 = _get_user(db_session, "SV01")

    with pytest.raises(BusinessError) as e_user:
        BorrowService.checkout(db_session, tt10, "KHONGTONTAI", "CN10-0001")
    assert e_user.value.status_code == 404

    with pytest.raises(BusinessError) as e_bc:
        BorrowService.checkout(db_session, tt10, "SV01", "XXXX-9999")
    assert e_bc.value.status_code == 404

    BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")
    with pytest.raises(BusinessError) as e_loan:
        BorrowService.checkout(db_session, tt10, "SV02", "CN10-0001")
    assert e_loan.value.status_code == 409

    # Sách HELD cho SV01 (book 2 tại CN10)
    res = ReservationService.reserve_book(db_session, sv01, book_id=2, pickup_branch_code="CN10")
    held_copy = db_session.query(Copy).filter(Copy.id == res.copy_id).first()

    with pytest.raises(BusinessError) as e_other:
        BorrowService.checkout(db_session, tt10, "SV02", held_copy.barcode)
    assert e_other.value.status_code == 409

    ok = BorrowService.checkout(db_session, tt10, "SV01", held_copy.barcode)
    assert ok["loan"].status == "ON_LOAN"
    db_session.expire_all()
    assert db_session.query(Reservation).filter(Reservation.id == res.id).first().status == "FULFILLED"


def test_checkout_idempotency_prevents_double_loan(db_session):
    """TC-CO-04 | Req: CO (CO-14, ARC-07) | Gửi lại cùng idempotency_key chỉ tạo đúng 1 khoản mượn."""
    tt10 = _get_user(db_session, "TT10")
    first = BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001", idempotency_key="idem-001")
    second = BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001", idempotency_key="idem-001")

    assert first["idempotent_replay"] is False
    assert second["idempotent_replay"] is True
    assert first["loan"].id == second["loan"].id


# --- Gia hạn (F3) ---


def test_student_cannot_renew_loan(client, db_session):
    """TC-F3-03 | Req: F3 (LN-03, DT2-R1, SC-03) | SV không gia hạn được qua Service lẫn API."""
    tt10 = _get_user(db_session, "TT10")
    sv01 = _get_user(db_session, "SV01")
    loan = BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")["loan"]

    with pytest.raises(BusinessError) as exc:
        BorrowService.renew_loan(db_session, sv01, loan.id)
    assert exc.value.status_code == 403

    login_as(client, "SV01")
    r = client.post(f"/loans/{loan.id}/renew", follow_redirects=False)
    assert r.status_code == 303
    assert "err=" in r.headers["location"]
    assert "Giảng viên" in unquote_plus(r.headers["location"])


def test_lecturer_renew_once_plus_4_months_and_block_second_or_overdue(db_session):
    """TC-F3-04 | Req: F3 (LN-04, LN-05, DT2-R4, DT2-R6) | GV gia hạn 1 lần +4 tháng; chặn lần 2 và chặn khi quá hạn."""
    tt10 = _get_user(db_session, "TT10")
    gv01 = _get_user(db_session, "GV01")
    gv02 = _get_user(db_session, "GV02")

    set_mock_now(datetime(2026, 6, 1, 9, 0))
    loan = BorrowService.checkout(db_session, tt10, "GV01", "CN10-0001")["loan"]
    old_due = loan.due_date  # 2026-10-01

    # Chặn gia hạn hộ người khác (IDOR)
    with pytest.raises(BusinessError) as e_idor:
        BorrowService.renew_loan(db_session, gv02, loan.id)
    assert e_idor.value.status_code == 403

    # Lần 1 thành công (+4 tháng)
    renewed = BorrowService.renew_loan(db_session, gv01, loan.id)["loan"]
    assert renewed.renew_count == 1
    assert renewed.due_date == date(2027, 2, 1)
    assert old_due == date(2026, 10, 1)

    # Lần 2 bị chặn
    with pytest.raises(BusinessError):
        BorrowService.renew_loan(db_session, gv01, loan.id)

    # Quá hạn bị chặn
    loan2 = BorrowService.checkout(db_session, tt10, "GV02", "CN10-0002")["loan"]
    set_mock_now(datetime(2026, 10, 5, 9, 0))
    with pytest.raises(BusinessError) as e_ov:
        BorrowService.renew_loan(db_session, gv02, loan2.id)
    assert "quá hạn" in e_ov.value.message.lower()


def test_lecturer_renew_blocked_when_reservation_waiting(db_session):
    """TC-F3-05 | Req: F3 (Tiêu chí chặn gia hạn khi có người chờ) | Chặn GV gia hạn khi đầu sách có người đang chờ."""
    tt10 = _get_user(db_session, "TT10")
    gv01 = _get_user(db_session, "GV01")
    sv02 = _get_user(db_session, "SV02")

    set_mock_now(datetime(2026, 6, 1, 9, 0))
    loan = BorrowService.checkout(db_session, tt10, "GV01", "CN10-0001")["loan"]  # book_id=1

    # Để SV02 tạo giữ chỗ PENDING_TRANSFER trên book_id=1 (không có bản AVAILABLE tại CN03, nhưng còn tại CNNB)
    for bc in ("CN03-0001", "CN03-0002"):
        db_session.query(Copy).filter(Copy.barcode == bc).first().status = "ON_LOAN"
    db_session.commit()
    res = ReservationService.reserve_book(db_session, sv02, book_id=1, pickup_branch_code="CN03")
    assert res.status == "PENDING_TRANSFER"

    with pytest.raises(BusinessError) as exc:
        BorrowService.renew_loan(db_session, gv01, loan.id)
    assert "chờ giữ chỗ" in exc.value.message.lower()

    # get_renewable_loan_ids cũng loại trừ khoản mượn này để ẩn nút trên UI
    assert loan.id not in BorrowService.get_renewable_loan_ids(db_session, gv01, [loan])


# --- Trả sách, Trả khác chi nhánh & Nhập bù offline (F4) ---


def test_return_same_branch_invalid_barcode_and_double_return(db_session):
    """TC-F4-01 | Req: F4 (RT-01, RT-08, RT-09, RT-11) | Trả đúng hạn; chặn mã sai, sách không đang mượn, trả 2 lần."""
    tt10 = _get_user(db_session, "TT10")

    with pytest.raises(BusinessError) as e_nf:
        BorrowService.return_book(db_session, tt10, "INVALID-999")
    assert e_nf.value.status_code == 404

    with pytest.raises(BusinessError) as e_avail:
        BorrowService.return_book(db_session, tt10, "CN10-0001")
    assert e_avail.value.status_code == 409

    BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")
    ret = BorrowService.return_book(db_session, tt10, "CN10-0001")
    assert ret["loan"].status == "RETURNED"
    assert ret["copy"].status == "AVAILABLE"
    assert ret["fine"] is None

    # Trả trùng lần 2 bị chặn
    with pytest.raises(BusinessError) as e_dup:
        BorrowService.return_book(db_session, tt10, "CN10-0001")
    assert e_dup.value.status_code == 409


def test_cross_branch_return_in_transit_and_no_extra_fee(db_session):
    """TC-F4-02 | Req: F4 (TR-01, TR-05, DT6-R3, DT6-R4) | Mượn CN10, trả CN03 không có người chờ → IN_TRANSIT về CN10, không phụ phí."""
    tt10 = _get_user(db_session, "TT10")
    tt03 = _get_user(db_session, "TT03")

    set_mock_now(datetime(2026, 6, 1, 9, 0))
    BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")

    set_mock_now(datetime(2026, 6, 10, 9, 0))
    ret = BorrowService.return_book(db_session, tt03, "CN10-0001")
    assert ret["is_cross_branch"] is True
    assert ret["loan"].status == "RETURNED"
    assert ret["copy"].status == "IN_TRANSIT"
    assert ret["fine"] is None
    tr = ret["transfer_request"]
    assert isinstance(tr, TransferRequest)
    assert tr.from_branch_code == "CN03"
    assert tr.to_branch_code == "CN10"
    assert tr.reason == "CROSS_BRANCH_RETURN"


def test_cross_branch_return_kept_for_waiting_reservation_at_return_branch(db_session):
    """TC-F4-03 | Req: F4 (TR-04, DT6-R5, ST-C08) | Trả tại CN03 có người chờ tại CN03 → giữ lại CN03, gán HELD cho người chờ."""
    tt10 = _get_user(db_session, "TT10")
    tt03 = _get_user(db_session, "TT03")
    sv05 = _get_user(db_session, "SV05")

    BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")  # book_id=1
    for bc in ("CN03-0001", "CN03-0002"):
        db_session.query(Copy).filter(Copy.barcode == bc).first().status = "ON_LOAN"
    db_session.commit()

    waiting = ReservationService.reserve_book(db_session, sv05, book_id=1, pickup_branch_code="CN03")
    assert waiting.status == "PENDING_TRANSFER"

    ret = BorrowService.return_book(db_session, tt03, "CN10-0001")
    assert ret["is_cross_branch"] is True
    assert ret["transfer_request"] is None
    assert ret["assigned_reservation"].id == waiting.id
    assert ret["copy"].branch_code == "CN03"
    assert ret["copy"].status == "HELD"
    db_session.expire_all()
    assert db_session.query(Reservation).filter(Reservation.id == waiting.id).first().status == "READY_FOR_PICKUP"


def test_offline_return_requires_valid_date_and_note(db_session):
    """TC-F4-04 | Req: F4 (RT-14, RT-15, IT-13) | Nhập bù biên bản mất mạng bắt buộc ghi chú & ngày hợp lệ; tính phạt theo ngày biên bản."""
    tt10 = _get_user(db_session, "TT10")

    set_mock_now(datetime(2026, 6, 1, 9, 0))
    BorrowService.checkout(db_session, tt10, "SV01", "CN10-0001")  # due 2026-07-01 (T4)

    set_mock_now(datetime(2026, 7, 10, 9, 0))

    # Ngày tương lai bị từ chối
    with pytest.raises(BusinessError):
        BorrowService.return_book(db_session, tt10, "CN10-0001", return_date=date(2026, 7, 11), return_note="BB-01")

    # Ngày trước ngày mượn bị từ chối
    with pytest.raises(BusinessError):
        BorrowService.return_book(db_session, tt10, "CN10-0001", return_date=date(2026, 5, 31), return_note="BB-01")

    # Ngày quá khứ thiếu ghi chú bị từ chối
    with pytest.raises(BusinessError) as e_note:
        BorrowService.return_book(db_session, tt10, "CN10-0001", return_date=date(2026, 7, 2), return_note="   ")
    assert "ghi chú" in e_note.value.message.lower()

    # Hợp lệ: trả theo biên bản ngày 02/07/2026 (trễ đúng 1 ngày so với hạn 01/07, không tính theo 10/07)
    ret = BorrowService.return_book(
        db_session,
        tt10,
        "CN10-0001",
        return_date=date(2026, 7, 2),
        return_note="Biên bản mất mạng số BB-2026-07",
    )
    assert ret["loan"].return_date == date(2026, 7, 2)
    assert ret["loan"].return_note == "Biên bản mất mạng số BB-2026-07"
    assert ret["fine_result"]["late_days"] == 1
    assert ret["fine_result"]["fine_vnd"] == 2000
    assert db_session.query(AuditLog).filter(AuditLog.action == "RETURN", AuditLog.note == "Biên bản mất mạng số BB-2026-07").first() is not None


def test_desk_return_endpoint_handles_bad_date_format(client):
    """TC-F4-05 | Req: F4 (RT-15) | POST /desk/return với định dạng ngày sai báo lỗi thân thiện, không 500."""
    login_as(client, "TT10")
    r = client.post(
        "/desk/return",
        data={"barcode": "CN10-0001", "return_date_str": "not-a-date", "return_note": ""},
        follow_redirects=False,
    )
    assert r.status_code == 303
    assert "err=" in r.headers["location"]
    assert "Định dạng ngày trả không hợp lệ" in unquote_plus(r.headers["location"])
