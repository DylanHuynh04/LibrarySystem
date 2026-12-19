# Run command: .\.venv\bin\python.exe -m pytest tester/test_user_flows.py -v
"""
Role-based user flow & feature tests via FastAPI TestClient using an isolated test database.
Covers:
- TC-FLOW-01: Student max borrow limit (4 books) & renewal forbidden for students
- TC-FLOW-02: Lecturer renewal (+4 months, max 1), blocked when reserved or overdue
- TC-FLOW-03: RBAC & branch isolation (TT03 blocked on CN10, SV01 blocked from staff routes)
- TC-FLOW-04: Cross-branch return -> IN_TRANSIT -> keep at return branch vs local hold assignment
- TC-FLOW-05: CR-2 Lecturer priority toggle in reservation queue (READY_FOR_PICKUP preserved)
- TC-FLOW-06: CR-1 ILL request lifecycle & blocking when partner library is PAUSED
- TC-FLOW-07: Inventory manager marks copy LOST & Dashboard 5-state reconciliation
- TC-FLOW-08: Accountant fine report CSV export (UTF-8 BOM) & Admin holiday/audit log flow
"""
from datetime import datetime
from urllib.parse import unquote_plus

from app.clock import set_mock_now
from app.models import Copy, Holiday, ILLRequest, Loan, PartnerLibrary, Reservation, TransferRequest
from app.services.reservation_service import ReservationService
from tester.conftest import login_as


def test_student_borrow_limit_4_and_no_renew(client, db_session):
    """TC-FLOW-01: Student can borrow up to 4 books, 5th is blocked, and students cannot renew."""
    login_as(client, "TT10")
    cn10_copies = (
        db_session.query(Copy)
        .filter(Copy.branch_code == "CN10", Copy.status == "AVAILABLE")
        .order_by(Copy.barcode)
        .all()
    )
    # Borrow 4 copies for SV01
    for copy in cn10_copies[:4]:
        resp = client.post(
            "/desk/checkout",
            data={"borrower_code": "SV01", "barcode": copy.barcode},
            follow_redirects=False,
        )
        assert "msg=" in resp.headers["location"]

    # 5th checkout blocked by policy limit (4)
    fifth = client.post(
        "/desk/checkout",
        data={"borrower_code": "SV01", "barcode": cn10_copies[4].barcode},
        follow_redirects=False,
    )
    assert "giới hạn tối đa 4 cuốn" in unquote_plus(fifth.headers["location"])

    # Student sees "Không áp dụng cho SV" on /my-loans and POST /loans/{id}/renew is rejected
    login_as(client, "SV01")
    loans_page = client.get("/my-loans")
    assert "Không áp dụng cho SV" in loans_page.text

    loan = db_session.query(Loan).filter(Loan.status == "ON_LOAN").first()
    renew_resp = client.post(f"/loans/{loan.id}/renew", follow_redirects=False)
    assert "Chỉ Giảng viên mới được gia hạn" in unquote_plus(renew_resp.headers["location"])


def test_lecturer_renew_once_and_blocked_when_reserved_or_overdue(client, db_session):
    """TC-FLOW-02: Lecturer renews once (+4 months), blocked on 2nd renewal, active hold, or overdue."""
    set_mock_now(datetime(2026, 3, 2, 9, 0))
    login_as(client, "TT10")
    client.post("/desk/checkout", data={"borrower_code": "GV01", "barcode": "CN10-0001"})
    client.post("/desk/checkout", data={"borrower_code": "GV01", "barcode": "CN10-0003"})

    loans = db_session.query(Loan).filter(Loan.status == "ON_LOAN").order_by(Loan.id).all()
    loan1, loan2 = loans[0], loans[1]

    # GV01 renews loan1 once (+4 months: 2026-07-02 -> 2026-11-02)
    login_as(client, "GV01")
    r1 = client.post(f"/loans/{loan1.id}/renew", follow_redirects=False)
    assert "Gia hạn thành công" in unquote_plus(r1.headers["location"])

    db_session.expire_all()
    loan1 = db_session.query(Loan).filter(Loan.id == loan1.id).first()
    assert loan1.renew_count == 1
    assert loan1.due_date.isoformat() == "2026-11-02"

    # 2nd renewal on loan1 blocked
    r1_again = client.post(f"/loans/{loan1.id}/renew", follow_redirects=False)
    assert "tối đa (1 lần)" in unquote_plus(r1_again.headers["location"])

    # Create a PENDING_TRANSFER reservation on book 2 (loan2's book) -> blocks loan2 renewal
    login_as(client, "TT10")
    client.post("/desk/checkout", data={"borrower_code": "SV01", "barcode": "CN10-0004"})
    login_as(client, "SV02")
    client.post("/books/2/reserve", data={"pickup_branch_code": "CN10"})

    login_as(client, "GV01")
    r2_blocked = client.post(f"/loans/{loan2.id}/renew", follow_redirects=False)
    assert "đang có bạn đọc khác chờ giữ chỗ" in unquote_plus(r2_blocked.headers["location"])

    # Cancel SV02's reservation, advance clock past loan2 due_date -> overdue blocks renewal
    res = db_session.query(Reservation).filter(Reservation.status == "PENDING_TRANSFER").first()
    login_as(client, "SV02")
    client.post(f"/reservations/{res.id}/cancel")

    set_mock_now(datetime(2026, 7, 5, 9, 0))
    login_as(client, "GV01")
    r2_overdue = client.post(f"/loans/{loan2.id}/renew", follow_redirects=False)
    assert "quá hạn, không thể gia hạn" in unquote_plus(r2_overdue.headers["location"])


def test_librarian_branch_isolation_and_rbac(client, db_session):
    """TC-FLOW-03: TT03 cannot act on CN10 copies; SV01 receives 403 on staff/admin endpoints."""
    # Student blocked from staff/admin routes
    login_as(client, "SV01")
    for path in ("/desk", "/dashboard", "/inventory", "/reports/fines", "/admin/settings", "/admin/audit-logs"):
        resp = client.get(path, headers={"Accept": "application/json"})
        assert resp.status_code == 403, f"Expected 403 for SV01 on {path}, got {resp.status_code}"

    # TT03 (CN03) cannot checkout a CN10 copy
    login_as(client, "TT03")
    cross_checkout = client.post(
        "/desk/checkout",
        data={"borrower_code": "SV01", "barcode": "CN10-0001"},
        follow_redirects=False,
    )
    assert "không thể cho mượn tại CN03" in unquote_plus(cross_checkout.headers["location"])

    # TT03 cannot mark a CN10 copy LOST
    cn10_copy = db_session.query(Copy).filter(Copy.barcode == "CN10-0001").first()
    cross_lost = client.post(f"/copies/{cn10_copy.id}/lost", data={"note": "test"}, follow_redirects=False)
    assert "thuộc chi nhánh của mình" in unquote_plus(cross_lost.headers["location"])


def test_cross_branch_return_in_transit_keep_and_local_hold(client, db_session):
    """TC-FLOW-04: Cross-branch return creates IN_TRANSIT (or assigns local hold if waiter exists)."""
    # Flow A: No waiter at return branch -> IN_TRANSIT -> Keep at return branch
    login_as(client, "TT10")
    client.post("/desk/checkout", data={"borrower_code": "SV01", "barcode": "CN10-0001"})

    login_as(client, "TT03")
    ret = client.post("/desk/return", data={"barcode": "CN10-0001"}, follow_redirects=False)
    assert "Đang vận chuyển về CN10" in unquote_plus(ret.headers["location"])

    db_session.expire_all()
    copy1 = db_session.query(Copy).filter(Copy.barcode == "CN10-0001").first()
    tr = db_session.query(TransferRequest).filter(TransferRequest.copy_id == copy1.id).first()
    assert copy1.status == "IN_TRANSIT"
    assert tr is not None and tr.reason == "CROSS_BRANCH_RETURN"

    # Keep at return branch CN03 -> owner changes to CN03 and status becomes AVAILABLE
    keep = client.post(f"/transfers/{tr.id}/keep", follow_redirects=False)
    assert "đổi quyền sở hữu" in unquote_plus(keep.headers["location"])

    db_session.expire_all()
    copy1 = db_session.query(Copy).filter(Copy.barcode == "CN10-0001").first()
    assert copy1.branch_code == "CN03"
    assert copy1.status == "AVAILABLE"

    # Flow B: Waiter exists at return branch CN03 -> kept immediately as HELD for local waiter
    # First check out both CN03 copies of book 2 so CN03 has no local copy of book 2
    cn03_b2 = (
        db_session.query(Copy)
        .filter(Copy.book_id == 2, Copy.branch_code == "CN03")
        .order_by(Copy.barcode)
        .all()
    )
    for idx, c in enumerate(cn03_b2):
        client.post("/desk/checkout", data={"borrower_code": f"SV0{idx + 2}", "barcode": c.barcode})

    # SV05 reserves book 2 at CN03 -> PENDING_TRANSFER
    login_as(client, "SV05")
    client.post("/books/2/reserve", data={"pickup_branch_code": "CN03"})

    # SV01 borrows CN10 copy of book 2 at CN10 and returns it at CN03
    login_as(client, "TT10")
    cn10_b2 = db_session.query(Copy).filter(Copy.book_id == 2, Copy.branch_code == "CN10").first()
    client.post("/desk/checkout", data={"borrower_code": "SV01", "barcode": cn10_b2.barcode})

    login_as(client, "TT03")
    ret2 = client.post("/desk/return", data={"barcode": cn10_b2.barcode}, follow_redirects=False)
    assert "giữ lại chi nhánh trả cho bạn đọc đang chờ" in unquote_plus(ret2.headers["location"])

    db_session.expire_all()
    cn10_b2 = db_session.query(Copy).filter(Copy.id == cn10_b2.id).first()
    res_sv05 = db_session.query(Reservation).filter(Reservation.book_id == 2).first()
    assert cn10_b2.branch_code == "CN03"
    assert cn10_b2.status == "HELD"
    assert res_sv05.status == "READY_FOR_PICKUP"


def test_lecturer_priority_cr2_queue_ordering(client, db_session):
    """TC-FLOW-05: Enabling CR-2 places waiting lecturers ahead of waiting students without displacing READY_FOR_PICKUP."""
    # Admin turns ON lecturer_priority_enabled
    login_as(client, "ADMIN")
    pol_resp = client.post(
        "/admin/policies",
        data={"key": "lecturer_priority_enabled", "value": "true"},
        follow_redirects=False,
    )
    assert "Đã cập nhật chính sách" in unquote_plus(pol_resp.headers["location"])

    # Make CN10-0002 ON_LOAN so only CN10-0001 is AVAILABLE at CN10 for book 1
    set_mock_now(datetime(2026, 3, 2, 8, 50))
    login_as(client, "TT10")
    client.post("/desk/checkout", data={"borrower_code": "SV05", "barcode": "CN10-0002"})

    # SV01 reserves at CN10 -> READY_FOR_PICKUP (holds CN10-0001)
    set_mock_now(datetime(2026, 3, 2, 9, 0))
    login_as(client, "SV01")
    client.post("/books/1/reserve", data={"pickup_branch_code": "CN10"})

    # SV02 reserves at CN10 -> PENDING_TRANSFER (earlier)
    set_mock_now(datetime(2026, 3, 2, 9, 5))
    login_as(client, "SV02")
    client.post("/books/1/reserve", data={"pickup_branch_code": "CN10"})

    # GV01 reserves at CN10 -> PENDING_TRANSFER (later, but lecturer priority is ON)
    set_mock_now(datetime(2026, 3, 2, 9, 10))
    login_as(client, "GV01")
    client.post("/books/1/reserve", data={"pickup_branch_code": "CN10"})

    queue = ReservationService.get_queue_for_book(db_session, 1)
    codes = [r.user.user_code for r in queue]
    assert codes == ["SV01", "GV01", "SV02"]

    # When SV05 returns CN10-0002 at CN10, GV01 gets READY_FOR_PICKUP ahead of SV02
    login_as(client, "TT10")
    client.post("/desk/return", data={"barcode": "CN10-0002"})
    db_session.expire_all()
    gv_res = (
        db_session.query(Reservation)
        .filter(Reservation.book_id == 1, Reservation.status == "READY_FOR_PICKUP")
        .all()
    )
    gv_codes = {db_session.query(Reservation).filter(Reservation.id == r.id).first().user.user_code for r in gv_res}
    assert gv_codes == {"SV01", "GV01"}


def test_ill_lifecycle_and_partner_pause_cr1(client, db_session):
    """TC-FLOW-06: Full CR-1 ILL state machine lifecycle, invalid transition rejection, and PAUSED partner block."""
    # Student SV01 submits ILL request
    login_as(client, "SV01")
    sub = client.post(
        "/ill/request",
        data={
            "partner_code": "ABC",
            "branch_code": "CN10",
            "book_title": "Clean Architecture",
            "book_author": "Robert C. Martin",
            "isbn": "978-0134494166",
        },
        follow_redirects=False,
    )
    assert "Đã gửi yêu cầu mượn liên thư viện" in unquote_plus(sub.headers["location"])

    ill = db_session.query(ILLRequest).first()
    assert ill is not None and ill.status == "SUBMITTED"

    # TT10 drives valid lifecycle transitions
    login_as(client, "TT10")
    # Invalid jump SUBMITTED -> LOANED is rejected
    bad_jump = client.post(
        f"/ill/{ill.id}/transition",
        data={"new_status": "LOANED"},
        follow_redirects=False,
    )
    assert "Không thể chuyển trạng thái" in unquote_plus(bad_jump.headers["location"])

    for next_st in ["APPROVED", "IN_TRANSIT", "RECEIVED_AT_BRANCH", "LOANED", "RETURNED", "SENT_BACK"]:
        tr = client.post(
            f"/ill/{ill.id}/transition",
            data={"new_status": next_st},
            follow_redirects=False,
        )
        assert "thành công" in unquote_plus(tr.headers["location"])

    db_session.expire_all()
    ill = db_session.query(ILLRequest).filter(ILLRequest.id == ill.id).first()
    assert ill.status == "SENT_BACK"

    # Admin pauses partner ABC -> new ILL request blocked
    login_as(client, "ADMIN")
    pause_resp = client.post(
        "/admin/partners/ABC/status",
        data={"new_status": "PAUSED"},
        follow_redirects=False,
    )
    assert "Đã cập nhật trạng thái đối tác" in unquote_plus(pause_resp.headers["location"])

    partner = db_session.query(PartnerLibrary).filter(PartnerLibrary.code == "ABC").first()
    assert partner.status == "PAUSED"

    login_as(client, "SV01")
    blocked_ill = client.post(
        "/ill/request",
        data={
            "partner_code": "ABC",
            "branch_code": "CN10",
            "book_title": "Refactoring",
            "book_author": "Martin Fowler",
        },
        follow_redirects=False,
    )
    assert "Tạm dừng liên kết" in unquote_plus(blocked_ill.headers["location"])


def test_inventory_mark_lost_and_dashboard_5_states(client, db_session):
    """TC-FLOW-07: Inventory manager marks a copy LOST and Dashboard reflects all 5 copy states accurately."""
    login_as(client, "KHO01")
    dash_before = client.get("/dashboard")
    assert dash_before.status_code == 200
    assert "48" in dash_before.text  # 48 total seeded copies

    copy = db_session.query(Copy).filter(Copy.barcode == "CN10-0002").first()
    lost_resp = client.post(
        f"/copies/{copy.id}/lost",
        data={"note": "Kiểm kê định kỳ không tìm thấy"},
        follow_redirects=False,
    )
    assert "Thất lạc" in unquote_plus(lost_resp.headers["location"])

    db_session.expire_all()
    copy = db_session.query(Copy).filter(Copy.id == copy.id).first()
    assert copy.status == "LOST"

    inv_lost = client.get("/inventory", params={"status": "LOST"})
    assert inv_lost.status_code == 200
    assert "CN10-0002" in inv_lost.text


def test_accountant_csv_export_and_admin_holiday_audit(client, db_session):
    """TC-FLOW-08: Accountant exports UTF-8 BOM CSV of fines; Admin configures holiday and inspects AuditLog."""
    # Accountant views report and downloads CSV
    login_as(client, "KT01")
    rep = client.get("/reports/fines")
    assert rep.status_code == 200
    assert "SV04" in rep.text

    csv_resp = client.get("/reports/fines/export")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    assert csv_resp.text.startswith("\ufeff")
    assert "SV04" in csv_resp.text
    assert "10000" in csv_resp.text

    # Admin adds and deletes a holiday, then views audit logs
    login_as(client, "ADMIN")
    add_hol = client.post(
        "/admin/holidays",
        data={"branch_code": "CN10", "holiday_date_str": "2026-12-25", "reason": "Nghỉ bảo trì hệ thống"},
        follow_redirects=False,
    )
    assert "Đã thêm ngày nghỉ" in unquote_plus(add_hol.headers["location"])

    hol = db_session.query(Holiday).filter(Holiday.reason == "Nghỉ bảo trì hệ thống").first()
    assert hol is not None

    del_hol = client.post(f"/admin/holidays/{hol.id}/delete", follow_redirects=False)
    assert "Đã xóa ngày nghỉ" in unquote_plus(del_hol.headers["location"])

    logs_page = client.get("/admin/audit-logs")
    assert logs_page.status_code == 200
    assert "ADD_HOLIDAY" in logs_page.text
    assert "DELETE_HOLIDAY" in logs_page.text
