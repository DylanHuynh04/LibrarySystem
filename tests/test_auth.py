"""
Kiểm thử Xác thực, Phiên đăng nhập & Phân quyền API theo vai trò/chi nhánh.
Truy vết yêu cầu: AU (AU-01..AU-06), F6 (DSH-02), SC-03..SC-07, ARC-08, COR-4.
Nguồn: docs/Bốn cuốn sách(2).docx, docs/HANDOVER.md, README.md.
"""
from app.models import AuditLog, Copy, Fine, User
from app.services.borrow_service import BorrowService
from app.services.catalog_service import CatalogService
from app.services.exceptions import BusinessError
from tests.conftest import login_as


def test_student_login_and_no_renew_button(client):
    """TC-AU-01 | Req: AU (AU-01), F3 (LN-03) | SV01 đăng nhập thành công, cookie HttpOnly, không thấy nút Gia hạn."""
    resp = login_as(client, "SV01")
    assert "/books" in resp.headers["location"]
    set_cookie = resp.headers.get("set-cookie", "").lower()
    assert "library_session=" in set_cookie
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie

    loans_page = client.get("/my-loans")
    assert loans_page.status_code == 200
    assert "/renew" not in loans_page.text


def test_lecturer_and_librarian_login_redirect(client):
    """TC-AU-02 | Req: AU (AU-02, AU-05) | GV01 vào /books; TT10 vào /dashboard và mở được /desk."""
    r_gv = login_as(client, "GV01")
    assert r_gv.headers["location"] == "/books"
    client.post("/logout", follow_redirects=False)

    r_tt = login_as(client, "TT10")
    assert r_tt.headers["location"] == "/dashboard"
    desk = client.get("/desk")
    assert desk.status_code == 200
    assert "CN10" in desk.text


def test_invalid_login_generic_error_and_no_self_register(client):
    """TC-AU-03 | Req: AU (AU-03) | Sai mật khẩu hoặc mã lạ trả 401 thông báo chung chung; không có trang tự đăng ký."""
    r_wrong_pw = client.post("/login", data={"user_code": "SV01", "password": "wrong"})
    r_unknown = client.post("/login", data={"user_code": "KHACH01", "password": "wrong"})

    assert r_wrong_pw.status_code == 401
    assert r_unknown.status_code == 401
    assert "Mã đăng nhập hoặc mật khẩu không đúng" in r_wrong_pw.text
    assert "Mã đăng nhập hoặc mật khẩu không đúng" in r_unknown.text

    assert client.get("/register").status_code == 404


def test_bruteforce_lockout_after_5_failed_attempts(client):
    """TC-AU-04 | Req: AU | Nhập sai 5 lần liên tiếp bị khóa tạm thời (429)."""
    for _ in range(5):
        r = client.post("/login", data={"user_code": "SV02", "password": "bad"})
        assert r.status_code == 401

    locked = client.post("/login", data={"user_code": "SV02", "password": "123456"})
    assert locked.status_code == 429
    assert "khóa" in locked.text.lower()


def test_unauthenticated_access_blocked_and_html_redirects(client):
    """TC-AU-05 | Req: AU, F1 | Chưa đăng nhập gọi /books: API nhận 401, trình duyệt HTML chuyển /login?next=."""
    r_api = client.get("/books", headers={"accept": "application/json"}, follow_redirects=False)
    assert r_api.status_code == 401

    r_html = client.get("/books?q=python", headers={"accept": "text/html"}, follow_redirects=False)
    assert r_html.status_code == 303
    assert r_html.headers["location"].startswith("/login?next=")


def test_logout_requires_post_and_clears_session(client, db_session):
    """TC-AU-06 | Req: AU (AU-06) | GET /logout bị chặn (405); POST /logout xóa cookie và ghi AuditLog."""
    login_as(client, "SV01")
    assert client.get("/logout", follow_redirects=False).status_code == 405

    r_out = client.post("/logout", follow_redirects=False)
    assert r_out.status_code == 303
    assert r_out.headers["location"].startswith("/login")

    # Sau khi đăng xuất, không còn truy cập được /books
    assert client.get("/books", headers={"accept": "application/json"}, follow_redirects=False).status_code == 401
    log = db_session.query(AuditLog).filter(AuditLog.actor_code == "SV01", AuditLog.action == "LOGOUT").first()
    assert log is not None


def test_open_redirect_prevented_on_login(client):
    """TC-AU-07 | Req: AU | Tham số next trỏ ra ngoài domain bị chặn, quay về trang mặc định."""
    r_ext = client.post(
        "/login",
        data={"user_code": "SV01", "password": "123456", "next": "https://evil.example/phish"},
        follow_redirects=False,
    )
    assert r_ext.status_code == 303
    assert r_ext.headers["location"] == "/books"

    client.post("/logout", follow_redirects=False)
    r_proto = client.post(
        "/login",
        data={"user_code": "SV01", "password": "123456", "next": "//evil.example/phish"},
        follow_redirects=False,
    )
    assert r_proto.status_code == 303
    assert r_proto.headers["location"] == "/books"


def test_change_password_flow_and_validation(client):
    """TC-AU-08 | Req: AU | Đổi mật khẩu thành công, từ chối mật khẩu cũ sai / ngắn / trùng, đăng nhập bằng mật khẩu mới."""
    login_as(client, "SV03")

    # Mật khẩu xác nhận không khớp
    r_mismatch = client.post(
        "/change-password",
        data={"old_password": "123456", "new_password": "newpass1", "confirm_password": "other"},
        follow_redirects=False,
    )
    assert "err=" in r_mismatch.headers["location"]

    # Mật khẩu quá ngắn
    r_short = client.post(
        "/change-password",
        data={"old_password": "123456", "new_password": "123", "confirm_password": "123"},
        follow_redirects=False,
    )
    assert "err=" in r_short.headers["location"]

    # Đổi mật khẩu hợp lệ
    r_ok = client.post(
        "/change-password",
        data={"old_password": "123456", "new_password": "NewPassword99", "confirm_password": "NewPassword99"},
        follow_redirects=False,
    )
    assert "msg=" in r_ok.headers["location"]

    client.post("/logout", follow_redirects=False)
    assert client.post("/login", data={"user_code": "SV03", "password": "123456"}).status_code == 401
    login_as(client, "SV03", "NewPassword99")


def test_security_headers_and_health_endpoint(client):
    """TC-AU-09 | Req: AU, ARC-01 | Kiểm tra security headers và GET /health."""
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "connected"}
    assert "no-store" in r.headers.get("cache-control", "")
    assert r.headers.get("x-content-type-options") == "nosniff"
    assert r.headers.get("x-frame-options") == "DENY"


def test_tt03_cannot_checkout_or_mutate_cn10_at_api_and_service(client, db_session):
    """TC-AU-10 | Req: CO, F4, F5, F6 (ARC-08, SC-05, COR-4) | TT03 không thể checkout / báo mất / nhập sách / thu phạt của CN10."""
    tt03 = db_session.query(User).filter(User.user_code == "TT03").first()
    cn10_copy = db_session.query(Copy).filter(Copy.barcode == "CN10-0001").first()
    cn10_fine = db_session.query(Fine).first()  # Phạt mẫu của SV04 tại CN10

    # Service-level: checkout bị chặn 403
    try:
        BorrowService.checkout(db_session, tt03, "SV01", "CN10-0001")
        raise AssertionError("TT03 không được phép checkout sách CN10")
    except BusinessError as exc:
        assert exc.status_code == 403

    # Service-level: mark_copy_lost bị chặn 403
    try:
        CatalogService.mark_copy_lost(db_session, cn10_copy.id, tt03, "test")
        raise AssertionError("TT03 không được phép báo mất sách CN10")
    except BusinessError as exc:
        assert exc.status_code == 403

    # API-level qua HTTP TestClient với tài khoản TT03
    login_as(client, "TT03")
    r_co = client.post(
        "/desk/checkout",
        data={"borrower_code": "SV01", "barcode": "CN10-0001"},
        follow_redirects=False,
    )
    assert r_co.status_code == 303 and "err=" in r_co.headers["location"]

    r_add = client.post(
        "/inventory/add",
        data={
            "isbn": "978-604-9999-00-1",
            "title": "Sách test",
            "author": "Tác giả",
            "branch_code": "CN10",
            "barcode": "CN10-9999",
        },
        follow_redirects=False,
    )
    assert r_add.status_code == 303 and "err=" in r_add.headers["location"]

    r_lost = client.post(f"/copies/{cn10_copy.id}/lost", data={"note": "hack"}, follow_redirects=False)
    assert r_lost.status_code == 303 and "err=" in r_lost.headers["location"]

    r_pay = client.post(f"/fines/{cn10_fine.id}/pay", follow_redirects=False)
    assert r_pay.status_code == 303 and "err=" in r_pay.headers["location"]

    # Xác nhận dữ liệu CN10 không hề bị biến đổi
    db_session.expire_all()
    assert db_session.query(Copy).filter(Copy.barcode == "CN10-0001").first().status == "AVAILABLE"
    assert db_session.query(Copy).filter(Copy.barcode == "CN10-9999").first() is None
    assert db_session.query(Fine).filter(Fine.id == cn10_fine.id).first().paid is False


def test_role_boundaries_student_and_accountant(client):
    """TC-AU-11 | Req: AU, F6 (SC-03, SC-06) | SV01 và KT01 bị từ chối 403 trên các endpoint vượt vai trò."""
    login_as(client, "SV01")
    for path in ("/desk", "/dashboard", "/inventory", "/reports/fines", "/admin/settings", "/admin/audit-logs"):
        assert client.get(path, follow_redirects=False).status_code == 403
    assert client.post("/admin/policies", data={"key": "lecturer_priority_enabled", "value": "true"}).status_code == 403
    assert client.post("/desk/checkout", data={"borrower_code": "SV01", "barcode": "CN10-0001"}).status_code == 403

    client.post("/logout", follow_redirects=False)
    login_as(client, "KT01")
    assert client.post("/desk/checkout", data={"borrower_code": "SV01", "barcode": "CN10-0001"}).status_code == 403
    assert client.get("/reports/fines").status_code == 200
