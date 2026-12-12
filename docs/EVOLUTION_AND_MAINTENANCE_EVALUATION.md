# Đánh giá Hệ thống theo Lab Stage 05: Evolution and Maintenance — `LibrarySystem`

> **Dự án:** Hệ thống Quản lý Thư viện Đa cơ sở (`LibrarySystem` — Nhóm *Bốn Cuốn Sách*)  
> **Kiến trúc hiện tại:** 3-Layer Monolith (`app/routers/` + `app/templates/` → `app/services/` → `app/models/` + `app/database.py`)  
> **Công nghệ:** Python 3.11, FastAPI, SQLAlchemy 2.x, SQLite (sẵn sàng cấu hình `DATABASE_URL`), Jinja2, `pytest`  
> **Phạm vi đánh giá:** Đối chiếu thực tế mã nguồn hiện tại (`app/`, `tester/`, `requirements.txt`, `seed.py`) và kết quả chạy kiểm thử thực tế với bộ tiêu chí **Lab Stage 05 — 5) Evolution and Maintenance**.

---

## 1. Bảng tổng hợp đánh giá nhanh (Scorecard)

| Trụ cột (Lab Stage 05) | Mức độ đáp ứng hiện tại | Điểm mạnh đã có | Khoảng trống / Rủi ro cần xử lý |
| :--- | :---: | :--- | :--- |
| **Evolution & Re-engineering** | **Khá (7.5/10)** | Kiến trúc 3 tầng tách bạch, `Policy` động trong DB, `app/clock.py` giả lập thời gian, `GET /health`, cấu hình `APP_ENV` / `DATABASE_URL`. | Chưa có công cụ migration (Alembic), chưa tách API JSON (`/api/v1`), chưa có worker chạy nền hay search engine ngoài khi dữ liệu lớn. |
| **Corrective Maintenance** | **Trung bình (6.0/10)** | Đã có `AuditLog`, xử lý lỗi tập trung `BusinessError`, xác thực ngày trả offline. | Còn **5 lỗi logic nghiệp vụ** (`COR-1`..`COR-5`) và **19/22 test trong `tester/` đang fail** do lệch hợp đồng sau khi siết bảo mật & lỗi `unquote` vs `quote_plus`. |
| **Adaptive Maintenance** | **Khá (7.0/10)** | Hỗ trợ `DATABASE_URL`, `APP_ENV=production`, `COOKIE_SECURE`, `SESSION_TTL_SECONDS`, `GET /health`. | `requirements.txt` thiếu driver PostgreSQL (`psycopg`), chưa có Alembic, chưa có `Dockerfile`/`docker-compose.yml`, khóa brute-force lưu RAM (`_failed_attempts`). |
| **Perfective Maintenance** | **Khá (7.0/10)** | Tìm kiếm tiếng Việt không dấu `< 1s` (`*_norm`), Dashboard 5 trạng thái, thêm sách `addBook` (`/inventory/add`), đổi mật khẩu (`/change-password`). | Hết hạn giữ chỗ (`expire_holds`) vẫn kích hoạt thủ công; `search_books` dùng `LIKE` giới hạn 50 dòng chưa phân trang; thiếu UI quản trị User & sửa/xóa Sách. |
| **Preventive Maintenance** | **Trung bình – Khá (6.5/10)** | Đã tách `BorrowService.get_renewable_loan_ids`, `POST /logout` chống CSRF, `_safe_next_url`, security headers, timing-safe auth (`_DUMMY_HASH`). | Chưa có CI/CD (`pytest` + `ruff`), còn chuỗi trạng thái/vai trò dạng magic string, form HTML chưa có CSRF token, chưa đồng bộ `tester/` thành suite chuẩn chạy xanh. |

---

## 2. Đánh giá về Software Evolution (Tiến hóa & Tái kỹ thuật hệ thống)

Theo định nghĩa của Lab Stage 05, *Software Evolution* đảm bảo giá trị lâu dài của phần mềm khi nhu cầu người dùng, công nghệ và môi trường vận hành thay đổi, đồng thời sẵn sàng cho *System Re-engineering* khi kiến trúc hiện tại không còn đáp ứng khả năng mở rộng, hiệu năng hoặc tích hợp.

### 2.1 Những nền tảng giúp `LibrarySystem` tiến hóa tốt
1. **Phân tách 3 tầng rõ ràng (`routers` → `services` → `models`)**:
   - Toàn bộ quy tắc nghiệp vụ nằm trong `app/services/` (`BorrowService`, `ReservationService`, `TransferService`, `FineCalculator`, `ILLService`, `CalendarService`, `CatalogService`, `DashboardService`, `PolicyService`, `AuthService`, `AuditService`).
   - Nhờ vậy, có thể bổ sung REST JSON API cho ứng dụng di động hoặc máy quét mã vạch ở tầng Router mà không phải viết lại logic nghiệp vụ.
2. **Tham số hóa chính sách (`Policy` + `PolicyService`) & Lịch chi nhánh (`Holiday` + `CalendarService`)**:
   - Thời hạn mượn, giới hạn cuốn, tiền phạt/ngày, trần phạt `200,000đ`, bật/tắt ưu tiên Giảng viên (`lecturer_priority_enabled`), ngày nghỉ lễ theo chi nhánh đều cấu hình động trong CSDL thay vì hard-code.
3. **Truy vết & khả năng kiểm chứng (`AuditLog` + `app/clock.py`)**:
   - Mọi thao tác thay đổi trạng thái (mượn, trả, phạt, giữ chỗ, điều chuyển, ILL, đăng nhập/đăng xuất, đổi mật khẩu) đều ghi `AuditLog`, giúp điều tra sự cố sau triển khai và đáp ứng yêu cầu kiểm toán.

### 2.2 Đánh giá nhu cầu Re-engineering theo từng giai đoạn tăng trưởng
- **Hiện tại (quy mô trường học / vài chục nghìn bản sách):** Kiến trúc Modular 3-Layer Monolith trên FastAPI + SQLite/PostgreSQL là phù hợp, không cần tách microservice sớm (tránh độ trễ mạng và giao dịch phân tán).
- **Khi mở rộng liên cơ sở lớn / tích hợp hệ thống nhà trường (Medium-term):**
  - Chuyển schema evolution từ `Base.metadata.create_all` (`app/main.py`) sang **Alembic** để nâng cấp CSDL không mất dữ liệu.
  - Bổ sung tích hợp **SSO của trường (OAuth2/OIDC)** và **API đối tác thật** cho `ILLService` thay cho bảng `PartnerLibrary` cục bộ.
- **Khi cần Re-engineering kiến trúc (Long-term):**
  - Tách **tìm kiếm danh mục** sang PostgreSQL FTS/`pg_trgm` hoặc search engine chuyên dụng (Meilisearch) khi vượt ngưỡng hàng trăm nghìn đầu sách.
  - Tách **tác vụ nền** (tự động hết hạn giữ chỗ 3 ngày, nhắc hạn trả qua email, xuất báo cáo lớn) sang worker queue (Celery/RQ) và tách **trạng thái khóa đăng nhập** sang Redis khi chạy đa worker/nhiều container.

---

## 3. Đánh giá 4 loại Maintenance trên mã nguồn thực tế

### 3.1 Corrective Maintenance (Sửa lỗi phát hiện sau phát hành)

#### A. Kết quả chạy bộ kiểm thử hiện có (`pytest tester -v`)
Chạy thực tế ngày `12/12/2026` trên môi trường `.venv`: **22 test cases → 3 PASSED, 19 FAILED**.  
Phân tích nguyên nhân cho thấy đây là sự kết hợp giữa **lỗi trong bộ test** và **lệch hợp đồng sau đợt siết bảo mật**:

1. **Lỗi giải mã URL trong test (`unquote` vs `quote_plus`)**:
   - Các router (`app/routers/circulation.py`, `reader.py`, `admin.py`) mã hóa flash message bằng `urllib.parse.quote_plus(...)` (khoảng trắng thành `+`), trong khi `tester/test_release.py`, `tester/test_system.py`, `tester/test_user_flows.py` lại dùng `urllib.parse.unquote(...)` nên chuỗi nhận về còn nguyên dấu `+` (ví dụ `'/desk?msg=Trả+sách+CN10-0001...'`), dẫn đến fail hàng loạt dù nghiệp vụ chạy đúng.
2. **Lệch hợp đồng sau đợt nâng cấp bảo mật (`auth.py` & `catalog.py`)**:
   - `tester/test_system.py::test_e2e_login_and_logout` gọi `GET /logout` và nhận **`405 Method Not Allowed`**, vì `app/routers/auth.py` đã chuyển sang `POST /logout` để chống CSRF.
   - `tester/test_system.py::test_e2e_search_books_accentless_isbn_and_branch` gọi `GET /books` khi chưa đăng nhập và nhận **`401 Unauthorized`**, vì `app/routers/catalog.py` yêu cầu `Depends(require_user)`.

#### B. Các lỗi logic nghiệp vụ còn tồn tại trong `app/services/`

| Mã | Vị trí trong mã nguồn | Mô tả lỗi thực tế | Hướng khắc phục |
| :--- | :--- | :--- | :--- |
| **COR-1** | `app/services/borrow_service.py` (`return_book`, L231–237) | `closed_dates` lấy theo chi nhánh trả (`librarian.branch_code`), nhưng `branch_closed_weekday` lại đọc `copy.branch.closed_weekday` (chi nhánh sở hữu bản sách). Khi trả khác chi nhánh có ngày nghỉ tuần khác nhau, số ngày trễ bị tính sai. | Truy vấn `Branch` theo `librarian.branch_code` hoặc dùng trực tiếp `CalendarService.count_open_days_between(db, librarian.branch_code, ...)` / helper dùng chung. |
| **COR-2** | `app/services/transfer_service.py` (`keep_at_return_branch`, L175–176) | Gán thẳng `copy.status = "AVAILABLE"` thay vì kiểm tra hàng đợi giữ chỗ. Nếu có bạn đọc đang chờ tại `from_branch_code`, bản sách bị bỏ qua thay vì giữ cho người chờ (khác với `confirm_received` ở L131–133). | Gọi `ReservationService.assign_next_or_release_copy(db, copy, librarian.user_code)` trước khi ghi `AuditLog` và `commit`. |
| **COR-3** | `app/services/catalog_service.py` (`mark_copy_lost`, L201–205) | Chỉ kiểm tra `if copy.status == "LOST"`. Bản sách đang `ON_LOAN`, `HELD` hoặc `IN_TRANSIT` vẫn có thể bị đánh dấu `LOST` trực tiếp, làm mồ côi `Loan` / `Reservation` / `TransferRequest` đang mở. | Chỉ cho phép báo mất khi bản sách ở trạng thái `AVAILABLE` (hoặc có quy trình đóng/hủy khoản mượn, giữ chỗ, điều chuyển liên quan). |
| **COR-4** | `app/routers/circulation.py` (L38) & `app/services/fine_calculator.py` (`pay_fine`, L111–125) | Màn hình `/desk` gọi `FineCalculator.get_unpaid_fines(db)` lấy toàn bộ khoản phạt của mọi chi nhánh, và `pay_fine` không kiểm tra phạm vi chi nhánh khi `actor.role == "LIBRARIAN"`. | Lọc danh sách chưa thu theo chi nhánh trên `/desk` và ràng buộc quyền thu phạt theo chi nhánh cho `LIBRARIAN` (vẫn giữ toàn quyền cho `ACCOUNTANT` và `ADMIN`). |
| **COR-5** | `app/services/ill_service.py` (`create_request`, L44–75) | Chưa kiểm tra `branch_code` có tồn tại trong bảng `Branch` trước khi tạo `ILLRequest`. Dữ liệu sai sẽ gây lỗi khóa ngoại CSDL (`IntegrityError`) thay vì `BusinessError` rõ ràng. | Kiểm tra `Branch` tồn tại trước khi `db.add(req)` và ném `BusinessError(..., 404/400)`. |

---

### 3.2 Adaptive Maintenance (Thích nghi môi trường & hạ tầng mới)

**Điểm đã làm tốt:**
- `app/config.py` đã hỗ trợ cấu hình qua biến môi trường (`APP_ENV`, `DATABASE_URL`, `SECRET_KEY` kèm kiểm tra bắt buộc đổi ở production, `SESSION_TTL_SECONDS`, `COOKIE_SECURE`, `LOGIN_MAX_ATTEMPTS`, `LOGIN_LOCKOUT_SECONDS`).
- `app/main.py` đã có endpoint `GET /health` kiểm tra `SELECT 1` phục vụ Docker / Load Balancer và ẩn stack trace khi gặp lỗi 500.

**Điểm cần bổ sung để vận hành ổn định trên Cloud / PostgreSQL / Multi-container:**
1. **Driver PostgreSQL & Schema Migration:** `requirements.txt` hiện chỉ có 6 gói cơ bản (`fastapi`, `uvicorn`, `sqlalchemy`, `jinja2`, `python-multipart`, `pytest`), chưa có driver PostgreSQL (`psycopg[binary]`) và chưa có **Alembic** (hiện `app/main.py` vẫn dùng `Base.metadata.create_all(bind=engine)`).
2. **Đóng gói môi trường:** Chưa có `Dockerfile`, `docker-compose.yml` và `.env.example` để chuẩn hóa triển khai giữa Windows/Linux và môi trường cloud.
3. **Bộ đếm khóa đăng nhập trong RAM:** `AuthService._failed_attempts` (`app/services/auth_service.py`, L29) dùng `dict` trong bộ nhớ tiến trình; khi chạy nhiều worker (`uvicorn --workers 4`) hoặc scale ngang nhiều container, trạng thái khóa brute-force sẽ không đồng bộ (cần chuyển sang Redis hoặc bảng CSDL).

---

### 3.3 Perfective Maintenance (Cải tiến hiệu năng & bổ sung tính năng)

**Điểm đã làm tốt:**
- Chuẩn hóa tìm kiếm tiếng Việt không dấu & ISBN không gạch ngang (`title_norm`, `author_norm`, `isbn_norm` trong `Book` + `CatalogService.search_books`).
- Đã bổ sung chức năng thêm đầu sách/bản sách (`CatalogService.add_book_and_copy`, `/inventory/add`) và trang đổi mật khẩu (`/change-password`).

**Điểm cần nâng cấp theo yêu cầu vận hành:**
1. **Tự động hết hạn giữ chỗ (`ReservationService.expire_holds`):** Hiện chỉ chạy khi bấm thủ công `POST /reservations/expire` trên `/desk`. Cần bổ sung lịch chạy định kỳ (hoặc tự động quét các phiếu quá hạn `expires_at` trước khi kiểm tra tồn kho/đặt giữ chỗ).
2. **Mở rộng & kiểm chứng hiệu năng tìm kiếm (`< 1s`):** `CatalogService.search_books` đang dùng `LIKE '%tok%'` (`.contains(tok)`) và cắt cứng `limit=50` không có phân trang. Tương tự, `/inventory` và `/admin/audit-logs` đều đang giới hạn `.limit(200)`. Cần bổ sung phân trang (`page`/`limit`), chỉ mục trigram/FTS (`SQLite FTS5` hoặc PostgreSQL `GIN pg_trgm`) và script `seed_large.py` (50.000 đầu sách / 200.000 bản sách) để đo benchmark thực tế.
3. **Hoàn thiện giao diện quản trị nghiệp vụ:** Bổ sung màn hình quản lý tài khoản người dùng (tạo/khóa tài khoản, reset mật khẩu cho `ADMIN`) và chỉnh sửa thông tin đầu sách/chi nhánh.

---

### 3.4 Preventive Maintenance (Tái cấu trúc & giảm nợ kỹ thuật)

**Điểm đã làm tốt:**
- Đã loại bỏ trùng lặp logic gia hạn giữa UI và Service bằng cách trích xuất `BorrowService.get_renewable_loan_ids` dùng trong `app/routers/reader.py`.
- Đã áp dụng các lớp phòng thủ ngăn rủi ro bảo mật: `POST /logout`, `_safe_next_url` chống Open Redirect, security headers (`X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Cache-Control: no-store`), PBKDF2-HMAC-SHA256 (`100_000` vòng) và `_DUMMY_HASH` chống timing attack.

**Nợ kỹ thuật cần xử lý sớm để giảm rủi ro cho các thay đổi sau:**
1. **Sửa & chuẩn hóa bộ kiểm thử tự động + CI:**
   - Sửa `tester/` (`unquote_plus`, `POST /logout`, đăng nhập trước `/books`), hợp nhất chuẩn hóa thư mục test và bổ sung unit test riêng cho `COR-1`..`COR-5`.
   - Thêm `.github/workflows/ci.yml` tự động chạy `pytest` và linter (`ruff`) trên mỗi lần push/PR.
   - Tối ưu fixture test: hiện `reset_clock_and_db` chạy `seed_database()` trước **mỗi** test (tạo lại toàn bộ 14 tài khoản × 100.000 vòng PBKDF2), khiến thời gian chạy 22 test mất ~15s và sẽ chậm đáng kể khi bộ test phình to.
2. **Loại bỏ trùng lặp ở lịch đóng cửa (`BorrowService.return_book`):** Tự tạo closure `is_closed_fn` thay vì gọi thẳng helper thống nhất trong `CalendarService`.
3. **Chuẩn hóa hằng số & bảo vệ form HTML:** Thay thế các chuỗi magic string (`"AVAILABLE"`, `"ON_LOAN"`, `"HELD"`, `"IN_TRANSIT"`, `"LOST"`, `"LIBRARIAN"`, ...) bằng `StrEnum`, và bổ sung **CSRF token** cho các biểu mẫu POST HTML khi triển khai thực tế.

---

## 4. Lộ trình hành động đề xuất (Ưu tiên từ cao đến thấp)

1. **[Ngắn hạn — P0 | Corrective + Preventive]:** Sửa `tester/` (`unquote_plus`, `POST /logout`, auth cho `/books`) để đạt **22/22 PASSED**, đồng thời bổ sung test tái hiện và vá dứt điểm `COR-1`..`COR-5`.
2. **[Trung hạn — P1 | Adaptive + Preventive]:** Thêm `.env.example`, `Alembic`, `psycopg[binary]`, `Dockerfile` + `docker-compose.yml`, chuyển chuỗi trạng thái sang `StrEnum` và bật GitHub Actions CI (`pytest` + `ruff`).
3. **[Dài hạn — P2 | Perfective + Evolution]:** Tự động hóa `expire_holds`, thêm phân trang cho `/books` / `/inventory` / `/admin/audit-logs`, kiểm thử tải `seed_large.py` (50k sách / 200k bản `< 1s`), và tách `auth` lockout sang Redis + mở rộng REST API `/api/v1` / SSO khi cần tích hợp quy mô lớn.
