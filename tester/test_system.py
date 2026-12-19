# Run command: .\.venv\bin\python.exe -m pytest tester/test_system.py -v
"""
End-to-end system tests via FastAPI TestClient using an isolated test database.
Covers:
- TC-SYS-01: Login (valid, invalid, logout, session cookie)
- TC-SYS-02: Catalog search (Vietnamese accent-insensitive, dashless ISBN, branch filter, detail page)
- TC-SYS-03: Borrow & return via librarian desk (including duplicate-loan rejection & audit logs)
- TC-SYS-04: Online reservation at local branch, hold protection, and checkout fulfillment
- TC-SYS-05: Reservation blocked when all copies are ON_LOAN
- TC-SYS-06: Cross-branch reservation -> transfer creation -> destination receipt
"""
from urllib.parse import unquote_plus

from app.models import AuditLog, Book, Copy, Loan, Reservation, TransferRequest
from tester.conftest import login_as


def test_e2e_login_and_logout(client):
    """TC-SYS-01: Verify login page, invalid password rejection (401), valid login (303), and logout."""
    # Unauthenticated login page loads
    page = client.get("/login")
    assert page.status_code == 200
    assert "Đăng nhập tài khoản trường" in page.text

    # Invalid password returns 401 and error message
    bad_resp = client.post(
        "/login",
        data={"user_code": "SV01", "password": "wrong-password"},
        follow_redirects=False,
    )
    assert bad_resp.status_code == 401
    assert "Mã đăng nhập hoặc mật khẩu không đúng" in bad_resp.text

    # Valid student login redirects to /books and sets HttpOnly cookie
    ok_resp = login_as(client, "SV01", "123456")
    assert ok_resp.headers["location"] == "/books"
    assert "library_session" in client.cookies

    # Protected reader route succeeds after login
    loans_page = client.get("/my-loans")
    assert loans_page.status_code == 200
    assert "SV01" in loans_page.text

    # Logout clears session cookie and redirects to /login (POST /logout against CSRF)
    logout_resp = client.post("/logout", follow_redirects=False)
    assert logout_resp.status_code == 303
    assert logout_resp.headers["location"].startswith("/login")

    # Protected route returns 401 after logout
    after_logout = client.get("/my-loans", headers={"Accept": "application/json"})
    assert after_logout.status_code == 401


def test_e2e_search_books_accentless_isbn_and_branch(client, db_session):
    """TC-SYS-02: Verify accent-insensitive search, dashless ISBN search, branch filter, and book detail."""
    login_as(client, "SV01")
    # Accent-insensitive Vietnamese search
    r1 = client.get("/books", params={"q": "lap trinh"})
    assert r1.status_code == 200
    assert "Lập trình Python căn bản" in r1.text
    assert "Lập trình Java nâng cao" in r1.text

    # Author search without accents
    r2 = client.get("/books", params={"q": "nguyen van minh"})
    assert r2.status_code == 200
    assert "Lập trình Python căn bản" in r2.text

    # Dashless ISBN search
    r3 = client.get("/books", params={"q": "9786041234567"})
    assert r3.status_code == 200
    assert "Lập trình Python căn bản" in r3.text
    assert "Kết quả (1 đầu sách)" in r3.text

    # Branch filter
    r4 = client.get("/books", params={"q": "978-604-1234-56-7", "branch": "CN03"})
    assert r4.status_code == 200
    assert "2 / 2" in r4.text

    # Book detail page
    book = db_session.query(Book).filter(Book.isbn_norm == "9786041234567").first()
    detail = client.get(f"/books/{book.id}")
    assert detail.status_code == 200
    assert "CN10-0001" in detail.text


def test_e2e_borrow_and_return_via_desk(client, db_session):
    """TC-SYS-03: Verify librarian checkout, duplicate checkout rejection, return, and audit trail."""
    login_as(client, "TT10")

    # Checkout CN10-0001 to SV01
    checkout_resp = client.post(
        "/desk/checkout",
        data={"borrower_code": "SV01", "barcode": "CN10-0001"},
        follow_redirects=False,
    )
    assert checkout_resp.status_code == 303
    assert "msg=" in checkout_resp.headers["location"]

    copy = db_session.query(Copy).filter(Copy.barcode == "CN10-0001").first()
    db_session.refresh(copy)
    assert copy.status == "ON_LOAN"

    loan = db_session.query(Loan).filter(Loan.copy_id == copy.id, Loan.status == "ON_LOAN").first()
    assert loan is not None

    # Attempting to checkout the same copy again is rejected
    dup_resp = client.post(
        "/desk/checkout",
        data={"borrower_code": "SV02", "barcode": "CN10-0001"},
        follow_redirects=False,
    )
    assert dup_resp.status_code == 303
    assert "err=" in dup_resp.headers["location"]
    assert "đang được mượn" in unquote_plus(dup_resp.headers["location"])

    # Student SV01 sees the borrowed book on /my-loans
    login_as(client, "SV01")
    my_loans = client.get("/my-loans")
    assert my_loans.status_code == 200
    assert "CN10-0001" in my_loans.text

    # Librarian TT10 returns CN10-0001
    login_as(client, "TT10")
    ret_resp = client.post(
        "/desk/return",
        data={"barcode": "CN10-0001"},
        follow_redirects=False,
    )
    assert ret_resp.status_code == 303
    assert "msg=" in ret_resp.headers["location"]

    db_session.expire_all()
    copy = db_session.query(Copy).filter(Copy.barcode == "CN10-0001").first()
    loan = db_session.query(Loan).filter(Loan.id == loan.id).first()
    assert copy.status == "AVAILABLE"
    assert loan.status == "RETURNED"

    actions = [a.action for a in db_session.query(AuditLog).all()]
    assert "CHECKOUT" in actions
    assert "RETURN" in actions


def test_e2e_reserve_same_branch_and_fulfill(client, db_session):
    """TC-SYS-04: Verify online reservation holds local copy, blocks other borrowers, and fulfills on checkout."""
    book = db_session.query(Book).filter(Book.isbn_norm == "9786041234567").first()

    # SV02 reserves book 1 for pickup at CN10
    login_as(client, "SV02")
    res_resp = client.post(
        f"/books/{book.id}/reserve",
        data={"pickup_branch_code": "CN10"},
        follow_redirects=False,
    )
    assert res_resp.status_code == 303
    assert "msg=" in res_resp.headers["location"]

    hold = (
        db_session.query(Reservation)
        .filter(Reservation.book_id == book.id, Reservation.status == "READY_FOR_PICKUP")
        .first()
    )
    assert hold is not None
    held_copy = db_session.query(Copy).filter(Copy.id == hold.copy_id).first()
    assert held_copy.status == "HELD"
    assert held_copy.branch_code == "CN10"

    # TT10 tries to checkout the HELD copy to SV03 -> blocked
    login_as(client, "TT10")
    blocked = client.post(
        "/desk/checkout",
        data={"borrower_code": "SV03", "barcode": held_copy.barcode},
        follow_redirects=False,
    )
    assert blocked.status_code == 303
    assert "err=" in blocked.headers["location"]
    assert "giữ chỗ" in unquote_plus(blocked.headers["location"])

    # TT10 checks out the HELD copy to SV02 -> succeeds & reservation becomes FULFILLED
    ok = client.post(
        "/desk/checkout",
        data={"borrower_code": "SV02", "barcode": held_copy.barcode},
        follow_redirects=False,
    )
    assert ok.status_code == 303
    assert "msg=" in ok.headers["location"]

    db_session.expire_all()
    hold = db_session.query(Reservation).filter(Reservation.id == hold.id).first()
    held_copy = db_session.query(Copy).filter(Copy.id == held_copy.id).first()
    assert hold.status == "FULFILLED"
    assert held_copy.status == "ON_LOAN"


def test_e2e_reserve_blocked_when_no_available_copies(client, db_session):
    """TC-SYS-05: Verify reservation is blocked when every copy of a book is ON_LOAN."""
    book = db_session.query(Book).filter(Book.isbn_norm == "9786042233445").first()
    copies = db_session.query(Copy).filter(Copy.book_id == book.id).order_by(Copy.barcode).all()

    # Check out all 6 copies across the 3 branches
    borrowers = ["SV01", "SV02", "SV03", "SV04", "SV05", "GV01"]
    branch_librarians = {"CN10": "TT10", "CN03": "TT03", "CNNB": "TTNB"}
    for copy, borrower in zip(copies, borrowers):
        login_as(client, branch_librarians[copy.branch_code])
        resp = client.post(
            "/desk/checkout",
            data={"borrower_code": borrower, "barcode": copy.barcode},
            follow_redirects=False,
        )
        assert resp.status_code == 303
        assert "msg=" in resp.headers["location"]

    # GV02 attempts to reserve -> blocked because 0 AVAILABLE copies remain
    login_as(client, "GV02")
    detail = client.get(f"/books/{book.id}")
    assert detail.status_code == 200
    assert "Không thể đặt giữ chỗ" in detail.text

    reserve_resp = client.post(
        f"/books/{book.id}/reserve",
        data={"pickup_branch_code": "CN10"},
        follow_redirects=False,
    )
    assert reserve_resp.status_code == 303
    assert "err=" in reserve_resp.headers["location"]
    assert "không có bản Khả dụng" in unquote_plus(reserve_resp.headers["location"])


def test_e2e_cross_branch_reserve_transfer_and_receive(client, db_session):
    """TC-SYS-06: Verify cross-branch reservation -> PENDING_TRANSFER -> transfer -> receive at CN10."""
    book = db_session.query(Book).filter(Book.isbn_norm == "9786042233445").first()
    cn10_copies = (
        db_session.query(Copy)
        .filter(Copy.book_id == book.id, Copy.branch_code == "CN10")
        .order_by(Copy.barcode)
        .all()
    )

    # Check out both CN10 copies so CN10 has 0 local available copies
    login_as(client, "TT10")
    for idx, c in enumerate(cn10_copies):
        resp = client.post(
            "/desk/checkout",
            data={"borrower_code": f"SV0{idx + 2}", "barcode": c.barcode},
            follow_redirects=False,
        )
        assert resp.status_code == 303

    # SV01 reserves book 2 at CN10 -> becomes PENDING_TRANSFER (since CN03/CNNB have AVAILABLE copies)
    login_as(client, "SV01")
    res_resp = client.post(
        f"/books/{book.id}/reserve",
        data={"pickup_branch_code": "CN10"},
        follow_redirects=False,
    )
    assert res_resp.status_code == 303
    assert "msg=" in res_resp.headers["location"]

    res = (
        db_session.query(Reservation)
        .filter(Reservation.book_id == book.id, Reservation.status == "PENDING_TRANSFER")
        .first()
    )
    assert res is not None

    # TT03 dispatches one CN03 copy for this reservation
    cn03_copy = (
        db_session.query(Copy)
        .filter(Copy.book_id == book.id, Copy.branch_code == "CN03", Copy.status == "AVAILABLE")
        .first()
    )
    login_as(client, "TT03")
    tr_resp = client.post(
        "/transfers/create",
        data={"reservation_id": res.id, "copy_id": cn03_copy.id},
        follow_redirects=False,
    )
    assert tr_resp.status_code == 303
    assert "msg=" in tr_resp.headers["location"]

    db_session.expire_all()
    tr = db_session.query(TransferRequest).filter(TransferRequest.reservation_id == res.id).first()
    assert tr is not None
    assert tr.status == "IN_TRANSIT"

    # TT10 confirms receipt at CN10 -> copy becomes HELD at CN10, reservation becomes READY_FOR_PICKUP
    login_as(client, "TT10")
    rcv_resp = client.post(f"/transfers/{tr.id}/receive", follow_redirects=False)
    assert rcv_resp.status_code == 303
    assert "msg=" in rcv_resp.headers["location"]

    db_session.expire_all()
    tr = db_session.query(TransferRequest).filter(TransferRequest.id == tr.id).first()
    res = db_session.query(Reservation).filter(Reservation.id == res.id).first()
    moved_copy = db_session.query(Copy).filter(Copy.id == cn03_copy.id).first()
    assert tr.status == "RECEIVED"
    assert res.status == "READY_FOR_PICKUP"
    assert moved_copy.branch_code == "CN10"
    assert moved_copy.status == "HELD"
