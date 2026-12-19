# Run command: .\.venv\bin\python.exe -m pytest tester/test_release.py -v
"""
Release & regression tests focusing on clock.py overdue simulation, fine calculation,
holiday/Sunday exclusions, hold expiry, idempotency, and offline return validation.
Covers:
- TC-REL-01: Student on-time return using mock clock -> 0 VND, no Fine record
- TC-REL-02: Student overdue return skipping Sunday & branch holidays (30/4, 1/5) via clock.py
- TC-REL-03: Student fine cap at 200,000 VND after >100 open late days via clock.py
- TC-REL-04: Lecturer overdue return via clock.py -> 0 VND, 5 THI_DUA points, auto-marked paid
- TC-REL-05: Regression - due date falling on Sunday or branch holiday shifts to next open day
- TC-REL-06: Regression - 3-day reservation hold expiry via clock.py & promotion of next waiter
- TC-REL-07: Regression - fine payment workflow & idempotency_key prevents duplicate checkout
- TC-REL-08: Regression - offline backdated return requires return_note & rejects invalid dates
"""
from datetime import date, datetime
from urllib.parse import unquote_plus

from app.clock import set_mock_now
from app.models import Copy, Fine, Loan, Reservation
from app.services.fine_calculator import FineCalculator
from app.services.policy_service import PolicyService
from tester.conftest import login_as


def test_fine_student_ontime_via_clock(client, db_session):
    """TC-REL-01: Student returns exactly on due_date using mock clock -> 0 late days, no Fine."""
    set_mock_now(datetime(2026, 3, 2, 9, 0))
    login_as(client, "TT10")
    client.post("/desk/checkout", data={"borrower_code": "SV01", "barcode": "CN10-0001"})

    loan = db_session.query(Loan).filter(Loan.status == "ON_LOAN").first()
    assert loan.borrow_date == date(2026, 3, 2)
    assert loan.due_date == date(2026, 4, 2)

    # Advance clock to exact due date
    set_mock_now(datetime(2026, 4, 2, 16, 0))
    resp = client.post("/desk/return", data={"barcode": "CN10-0001"}, follow_redirects=False)
    assert resp.status_code == 303
    assert "msg=" in resp.headers["location"]

    db_session.expire_all()
    loan = db_session.query(Loan).filter(Loan.id == loan.id).first()
    assert loan.status == "RETURNED"
    assert db_session.query(Fine).filter(Fine.loan_id == loan.id).first() is None


def test_fine_student_overdue_skips_sunday_and_holidays_via_clock(client, db_session):
    """TC-REL-02: Student overdue across 30/4, 1/5 holidays and Sunday counts only open days."""
    # Seeded holidays for CN10 are in current year of get_today(); ensure year is 2026
    set_mock_now(datetime(2026, 3, 27, 10, 0))
    login_as(client, "TT10")
    client.post("/desk/checkout", data={"borrower_code": "SV01", "barcode": "CN10-0001"})

    loan = db_session.query(Loan).filter(Loan.status == "ON_LOAN").first()
    assert loan.due_date == date(2026, 4, 27)  # Monday

    # Advance clock to Monday 2026-05-04:
    # Apr 28 (Tue, open), Apr 29 (Wed, open), Apr 30 (holiday), May 1 (holiday),
    # May 2 (Sat, open), May 3 (Sun, closed), May 4 (Mon, open) -> 4 open late days
    set_mock_now(datetime(2026, 5, 4, 14, 0))
    resp = client.post("/desk/return", data={"barcode": "CN10-0001"}, follow_redirects=False)
    assert resp.status_code == 303
    msg = unquote_plus(resp.headers["location"])
    assert "Trễ 4 ngày mở cửa" in msg
    assert "8,000đ" in msg

    db_session.expire_all()
    fine = db_session.query(Fine).filter(Fine.loan_id == loan.id).first()
    assert fine is not None
    assert fine.late_days == 4
    assert fine.amount_vnd == 8000
    assert fine.deducted_points == 5
    assert fine.point_type == "REN_LUYEN"
    assert fine.paid is False

    # Student views fine on /my-fines
    login_as(client, "SV01")
    fines_page = client.get("/my-fines")
    assert fines_page.status_code == 200
    assert "8,000 đ" in fines_page.text


def test_fine_student_reaches_cap_200000_via_clock(client, db_session):
    """TC-REL-03: Student overdue >100 open days caps fine at 200,000 VND."""
    set_mock_now(datetime(2026, 3, 2, 9, 0))
    login_as(client, "TT10")
    client.post("/desk/checkout", data={"borrower_code": "SV01", "barcode": "CN10-0001"})
    loan = db_session.query(Loan).filter(Loan.status == "ON_LOAN").first()

    # Advance 150+ calendar days (>120 open days)
    set_mock_now(datetime(2026, 9, 1, 9, 0))
    client.post("/desk/return", data={"barcode": "CN10-0001"}, follow_redirects=False)

    db_session.expire_all()
    fine = db_session.query(Fine).filter(Fine.loan_id == loan.id).first()
    assert fine is not None
    assert fine.late_days > 100
    assert fine.amount_vnd == 200000
    assert fine.deducted_points == 5
    assert fine.point_type == "REN_LUYEN"

    # Also verify pure unit edge case for exact 100 vs 101 open days
    cfg = PolicyService.get_config(db_session)
    res_100 = FineCalculator.calculate("STUDENT", date(2026, 1, 1), date(2026, 4, 11), set(), cfg)
    res_101 = FineCalculator.calculate("STUDENT", date(2026, 1, 1), date(2026, 4, 12), set(), cfg)
    assert res_100["late_days"] == 100 and res_100["fine_vnd"] == 200000
    assert res_101["late_days"] == 101 and res_101["fine_vnd"] == 200000


def test_fine_lecturer_overdue_zero_vnd_via_clock(client, db_session):
    """TC-REL-04: Lecturer overdue via clock incurs 0 VND fine, 5 THI_DUA points, auto-marked paid."""
    set_mock_now(datetime(2026, 3, 2, 9, 0))
    login_as(client, "TT10")
    client.post("/desk/checkout", data={"borrower_code": "GV01", "barcode": "CN10-0002"})
    loan = db_session.query(Loan).filter(Loan.status == "ON_LOAN").first()
    assert loan.due_date == date(2026, 7, 2)  # +4 months

    # Advance to 2026-07-10: Jul 3,4 (open), Jul 5 (Sun closed), Jul 6..10 (5 open) -> 7 open days
    set_mock_now(datetime(2026, 7, 10, 11, 0))
    resp = client.post("/desk/return", data={"barcode": "CN10-0002"}, follow_redirects=False)
    assert resp.status_code == 303
    assert "điểm thi đua" in unquote_plus(resp.headers["location"])

    db_session.expire_all()
    fine = db_session.query(Fine).filter(Fine.loan_id == loan.id).first()
    assert fine is not None
    assert fine.late_days == 7
    assert fine.amount_vnd == 0
    assert fine.deducted_points == 5
    assert fine.point_type == "THI_DUA"
    assert fine.paid is True


def test_regression_due_date_shifts_from_sunday_and_holidays(client, db_session):
    """TC-REL-05: Due date falling on Sunday or consecutive holidays shifts to next open day."""
    # Case 1: 2026-04-03 + 1 month = 2026-05-03 (Sunday) -> shifts to 2026-05-04 (Monday)
    set_mock_now(datetime(2026, 4, 3, 9, 0))
    login_as(client, "TT10")
    r1 = client.post(
        "/desk/checkout",
        data={"borrower_code": "SV01", "barcode": "CN10-0001"},
        follow_redirects=False,
    )
    assert "đã dời từ ngày nghỉ" in unquote_plus(r1.headers["location"])
    loan1 = db_session.query(Loan).filter(Loan.status == "ON_LOAN").first()
    assert loan1.due_date == date(2026, 5, 4)

    # Case 2: 2026-03-31 + 1 month = 2026-04-30 (CN10 holiday), 2026-05-01 (CN10 holiday) -> 2026-05-02 (Sat)
    set_mock_now(datetime(2026, 3, 31, 9, 0))
    r2 = client.post(
        "/desk/checkout",
        data={"borrower_code": "SV02", "barcode": "CN10-0002"},
        follow_redirects=False,
    )
    assert "đã dời từ ngày nghỉ" in unquote_plus(r2.headers["location"])
    loan2 = (
        db_session.query(Loan)
        .filter(Loan.status == "ON_LOAN", Loan.id != loan1.id)
        .first()
    )
    assert loan2.due_date == date(2026, 5, 2)


def test_regression_hold_expiry_after_3_days_via_clock(client, db_session):
    """TC-REL-06: Reservation expires after 3 days via clock.py and promotes next waiting reader."""
    set_mock_now(datetime(2026, 3, 2, 9, 0))

    # Check out CN10-0002 so book 1 only has 1 local AVAILABLE copy (CN10-0001) at CN10
    login_as(client, "TT10")
    client.post("/desk/checkout", data={"borrower_code": "SV05", "barcode": "CN10-0002"})

    # SV01 reserves book 1 at CN10 -> holds CN10-0001 (READY_FOR_PICKUP, expires 2026-03-05 09:00)
    login_as(client, "SV01")
    client.post("/books/1/reserve", data={"pickup_branch_code": "CN10"})

    # SV02 reserves book 1 at CN10 -> no local AVAILABLE left -> PENDING_TRANSFER
    login_as(client, "SV02")
    client.post("/books/1/reserve", data={"pickup_branch_code": "CN10"})

    res1 = db_session.query(Reservation).filter(Reservation.status == "READY_FOR_PICKUP").first()
    res2 = db_session.query(Reservation).filter(Reservation.status == "PENDING_TRANSFER").first()
    assert res1 is not None and res2 is not None

    # Advance clock past 3-day hold window (2026-03-05 09:01) and run expiry endpoint
    set_mock_now(datetime(2026, 3, 5, 9, 1))
    login_as(client, "TT10")
    exp_resp = client.post("/reservations/expire", follow_redirects=False)
    assert exp_resp.status_code == 303
    assert "1 lệnh giữ chỗ hết hạn" in unquote_plus(exp_resp.headers["location"])

    db_session.expire_all()
    res1 = db_session.query(Reservation).filter(Reservation.id == res1.id).first()
    res2 = db_session.query(Reservation).filter(Reservation.id == res2.id).first()
    copy1 = db_session.query(Copy).filter(Copy.barcode == "CN10-0001").first()
    assert res1.status == "EXPIRED"
    assert res2.status == "READY_FOR_PICKUP"
    assert res2.copy_id == copy1.id
    assert copy1.status == "HELD"


def test_regression_fine_payment_and_idempotent_checkout(client, db_session):
    """TC-REL-07: Fine payment updates state & prevents double-pay; idempotency_key prevents duplicate loan."""
    # Seeded unpaid fine for SV04
    fine = db_session.query(Fine).filter(Fine.paid == False).first()
    assert fine is not None

    login_as(client, "KT01")
    # Accountant KT01 cannot access /desk directly, pay_fine allows ACCOUNTANT
    pay_resp = client.post(f"/fines/{fine.id}/pay", follow_redirects=False)
    assert pay_resp.status_code == 303
    assert "Đã xác nhận thu tiền phạt" in unquote_plus(pay_resp.headers["location"])

    db_session.expire_all()
    fine = db_session.query(Fine).filter(Fine.id == fine.id).first()
    assert fine.paid is True
    assert fine.paid_by == "KT01"

    # Re-paying the same fine fails cleanly
    pay_again = client.post(f"/fines/{fine.id}/pay", follow_redirects=False)
    assert "đã được thanh toán" in unquote_plus(pay_again.headers["location"])

    # Idempotency key on checkout prevents creating two loans on double submit
    login_as(client, "TT10")
    r1 = client.post(
        "/desk/checkout",
        data={"borrower_code": "SV01", "barcode": "CN10-0001", "idempotency_key": "idem-abc-123"},
        follow_redirects=False,
    )
    r2 = client.post(
        "/desk/checkout",
        data={"borrower_code": "SV01", "barcode": "CN10-0001", "idempotency_key": "idem-abc-123"},
        follow_redirects=False,
    )
    assert r1.status_code == 303 and "msg=" in r1.headers["location"]
    assert r2.status_code == 303 and "msg=" in r2.headers["location"]
    assert db_session.query(Loan).filter(Loan.idempotency_key == "idem-abc-123").count() == 1


def test_regression_offline_return_note_and_date_validation(client, db_session):
    """TC-REL-08: Offline backdated return requires return_note and rejects future or pre-borrow dates."""
    set_mock_now(datetime(2026, 3, 2, 9, 0))
    login_as(client, "TT10")
    client.post("/desk/checkout", data={"borrower_code": "SV01", "barcode": "CN10-0001"})

    # Advance clock to 2026-03-10
    set_mock_now(datetime(2026, 3, 10, 9, 0))

    # Future return date rejected
    fut = client.post(
        "/desk/return",
        data={"barcode": "CN10-0001", "return_date_str": "2026-03-12", "return_note": "BB-01"},
        follow_redirects=False,
    )
    assert "không được ở tương lai" in unquote_plus(fut.headers["location"])

    # Return date before borrow_date rejected
    pre = client.post(
        "/desk/return",
        data={"barcode": "CN10-0001", "return_date_str": "2026-03-01", "return_note": "BB-01"},
        follow_redirects=False,
    )
    assert "không được trước ngày mượn" in unquote_plus(pre.headers["location"])

    # Backdated return without return_note rejected
    no_note = client.post(
        "/desk/return",
        data={"barcode": "CN10-0001", "return_date_str": "2026-03-08", "return_note": ""},
        follow_redirects=False,
    )
    assert "bắt buộc phải nhập Ghi chú" in unquote_plus(no_note.headers["location"])

    # Backdated return with valid return_note succeeds
    ok = client.post(
        "/desk/return",
        data={"barcode": "CN10-0001", "return_date_str": "2026-03-08", "return_note": "Biên bản số BB-2026-09"},
        follow_redirects=False,
    )
    assert "msg=" in ok.headers["location"]

    db_session.expire_all()
    loan = (
        db_session.query(Loan)
        .filter(Loan.return_note == "Biên bản số BB-2026-09")
        .first()
    )
    assert loan is not None
    assert loan.return_date == date(2026, 3, 8)
    assert loan.status == "RETURNED"
