"""
Kiểm thử Xác thực, Bảo mật & Phân quyền API (AU, F6/RBAC, COR-4).
Nguồn yêu cầu: docs/Bốn cuốn sách(2).docx, docs/DESIGN.md (AU, F6), README.md (§2.1).
Bao phủ: đăng nhập hợp lệ/sai, không tự đăng ký, POST /logout, khóa brute-force 429,
đổi mật khẩu, Open Redirect, chặn TT03 thao tác dữ liệu CN10, chặn SV01 vào route nhân sự/admin.
"""
from urllib.parse import unquote_plus

import pytest

from app.models import Copy, Fine, Loan, User
from app.routers.auth import _safe_next_url
from app.services.borrow_service import BorrowService
from app.services.catalog_service import CatalogService
from app.services.exceptions import BusinessError
from tests.conftest import login_as


def test_tc_au01_valid_login_cookie_and_security_headers(client):
    """TC_AU01 | AU | Security: Đăng nhập hợp lệ SV/GV/TT10 -> 303, cookie HttpOnly, header no-store."""
    resp = login_as(client, "SV01", "123456")
    assert resp.headers["location"] == "/books"
    set_cookie = resp.headers.get("set-cookie", "").lower()
    assert "library_session=" in set_cookie
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie
    assert "no-store" in resp.headers.get("cache-control", "")
    assert resp.headers.get("x-frame-options") == "DENY"
    assert resp.headers.get("x-content-type-options") == "nosniff"

    client.cookies.clear()
    resp_tt = login_as(client, "TT10", "123456")
    assert resp_tt.headers["location"] == "/dashboard"


def test_tc_au02_invalid_password_and_unknown_user_generic_error(client):
    """TC_AU02 | AU | Security: Sai mật khẩu hoặc user không tồn tại -> 401 thông báo chung, không tự đăng ký."""
    bad_pw = client.post("/login", data={"user_code": "SV01", "password": "wrong-password"})
    assert bad_pw.status_code == 401
    assert "không đúng" in bad_pw.text.lower()

    unknown = client.post("/login", data={"user_code": "UNKNOWN99", "password": "123456"})
    assert unknown.status_code == 401
    assert "không đúng" in unknown.text.lower()


def test_tc_au03_logout_post_only_and_protected_routes_require_auth(client):
    """TC_AU03 | AU | Security: Bắt buộc POST /logout (GET -> 405); chưa đăng nhập -> 401 JSON / 303 HTML."""
    # Chưa đăng nhập gọi JSON API -> 401
    r_json = client.get("/my-loans", headers={"Accept": "application/json"}, follow_redirects=False)
    assert r_json.status_code == 401

    # Chưa đăng nhập từ trình duyệt HTML -> 303 về /login?next=...
    r_html = client.get("/my-loans", headers={"Accept": "text/html"}, follow_redirects=False)
    assert r_html.status_code == 303
    assert r_html.headers["location"].startswith("/login?next=")

    # Đăng nhập rồi kiểm tra GET /logout bị chặn 405 (chống CSRF)
    login_as(client, "SV01")
    assert client.get("/logout", follow_redirects=False).status_code == 405

    # POST /logout xóa phiên; truy cập lại /my-loans bị chặn 401
    r_out = client.post("/logout", follow_redirects=False)
    assert r_out.status_code == 303
    assert "/login?msg=" in r_out.headers["location"]
    assert client.get("/my-loans", headers={"Accept": "application/json"}, follow_redirects=False).status_code == 401


def test_tc_au04_bruteforce_lockout_after_five_failures(client):
    """TC_AU04 | AU | Security: Nhập sai 5 lần liên tiếp -> khóa tạm thời trả 429."""
    for _ in range(5):
        r = client.post("/login", data={"user_code": "SV02", "password": "bad"})
        assert r.status_code == 401

    locked = client.post("/login", data={"user_code": "SV02", "password": "123456"})
    assert locked.status_code == 429
    assert "khóa" in locked.text.lower()


def test_tc_au05_change_password_and_validation(client):
    """TC_AU05 | AU | Functional: Đổi mật khẩu thành công, chặn mật khẩu cũ sai/quá ngắn/không khớp."""
    login_as(client, "SV03")

    # Không khớp xác nhận
    r_mismatch = client.post(
        "/change-password",
        data={"old_password": "123456", "new_password": "newpass1", "confirm_password": "other"},
        follow_redirects=False,
    )
    assert "không khớp" in unquote_plus(r_mismatch.headers["location"]).lower()

    # Quá ngắn (< 6 ký tự)
    r_short = client.post(
        "/change-password",
        data={"old_password": "123456", "new_password": "123", "confirm_password": "123"},
        follow_redirects=False,
    )
    assert "ít nhất 6" in unquote_plus(r_short.headers["location"]).lower()

    # Đổi hợp lệ và đăng nhập lại bằng mật khẩu mới
    r_ok = client.post(
        "/change-password",
        data={"old_password": "123456", "new_password": "newpass123", "confirm_password": "newpass123"},
        follow_redirects=False,
    )
    assert "thành công" in unquote_plus(r_ok.headers["location"]).lower()

    client.post("/logout", follow_redirects=False)
    assert client.post("/login", data={"user_code": "SV03", "password": "123456"}).status_code == 401
    login_as(client, "SV03", "newpass123")


def test_tc_au06_safe_next_url_blocks_open_redirect():
    """TC_AU06 | AU | Security: _safe_next_url chỉ cho phép đường dẫn nội bộ (chống Open Redirect)."""
    assert _safe_next_url("/books", "/dashboard") == "/books"
    assert _safe_next_url("https://evil.example/phish", "/books") == "/books"
    assert _safe_next_url("//evil.example/phish", "/books") == "/books"
    assert _safe_next_url("", "/books") == "/books"


def test_tc_au07_tt03_cannot_checkout_or_mutate_cn10_data(client, db_session):
    """TC_AU07 | F6, CO, COR-4 | Security/RBAC: TT03 (CN03) không được checkout/báo mất/thêm sách/thu phạt CN10."""
    tt03 = db_session.query(User).filter(User.user_code == "TT03").first()
    cn10_copy = db_session.query(Copy).filter(Copy.barcode == "CN10-0002").first()
    cn10_fine = db_session.query(Fine).filter(Fine.paid == False).first()
    assert cn10_copy is not None and cn10_copy.branch_code == "CN10"
    assert cn10_fine is not None

    # Tầng Service: chặn 403 khi TT03 thao tác dữ liệu CN10
    with pytest.raises(BusinessError) as exc_co:
        BorrowService.checkout(db_session, tt03, "SV01", "CN10-0002")
    assert exc_co.value.status_code == 403

    with pytest.raises(BusinessError) as exc_lost:
        CatalogService.mark_copy_lost(db_session, cn10_copy.id, tt03, "Test cross-branch")
    assert exc_lost.value.status_code == 403

    with pytest.raises(BusinessError) as exc_add:
        CatalogService.add_book_and_copy(
            db_session, tt03, "978-604-9999-00-1", "Test Book", "Author", "CN10", "CN10-9999"
        )
    assert exc_add.value.status_code == 403

    # Tầng HTTP API: đăng nhập TT03 và thử gọi endpoint tác động lên CN10
    login_as(client, "TT03")

    r_co = client.post(
        "/desk/checkout",
        data={"borrower_code": "SV01", "barcode": "CN10-0002"},
        follow_redirects=False,
    )
    assert r_co.status_code == 303
    assert "err=" in r_co.headers["location"]
    assert "CN10" in unquote_plus(r_co.headers["location"])
    assert db_session.query(Loan).filter(Loan.copy_id == cn10_copy.id, Loan.status == "ON_LOAN").first() is None
    db_session.refresh(cn10_copy)
    assert cn10_copy.status == "AVAILABLE"

    r_lost = client.post(
        f"/copies/{cn10_copy.id}/lost",
        data={"note": "Thử báo mất chéo chi nhánh"},
        follow_redirects=False,
    )
    assert r_lost.status_code == 303
    assert "err=" in r_lost.headers["location"]
    db_session.refresh(cn10_copy)
    assert cn10_copy.status == "AVAILABLE"

    r_pay = client.post(f"/fines/{cn10_fine.id}/pay", follow_redirects=False)
    assert r_pay.status_code == 303
    assert "err=" in r_pay.headers["location"]
    db_session.refresh(cn10_fine)
    assert cn10_fine.paid is False

    r_add = client.post(
        "/inventory/add",
        data={
            "isbn": "978-604-9999-00-2",
            "title": "Cross Branch Book",
            "author": "Tester",
            "branch_code": "CN10",
            "barcode": "CN10-9998",
        },
        follow_redirects=False,
    )
    assert r_add.status_code == 303
    assert "err=" in r_add.headers["location"]
    assert db_session.query(Copy).filter(Copy.barcode == "CN10-9998").first() is None


def test_tc_au08_student_blocked_from_staff_and_admin_routes(client):
    """TC_AU08 | AU, F6 | Security/RBAC: SV01 bị chặn 403 trên các route Thủ thư/Kho/Kế toán/Admin."""
    login_as(client, "SV01")
    for path in ("/desk", "/dashboard", "/inventory", "/reports/fines", "/admin/settings", "/admin/audit-logs"):
        resp = client.get(path, follow_redirects=False)
        assert resp.status_code == 403, f"Kỳ vọng 403 cho SV01 truy cập {path}, nhận {resp.status_code}"
