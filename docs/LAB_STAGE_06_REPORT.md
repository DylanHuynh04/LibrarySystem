# LAB STAGE 06 — FINAL PROJECT REPORT
# Integrated Multi-Campus Library Management System (`LibrarySystem`)

---

## 1. Title Page (Trang bìa)

- **Course:** Software Engineering (Kỹ thuật Phần mềm)
- **Instructor:** Dr. Nguyen Ngoc Truong Minh
- **Team Name:** Bốn Cuốn Sách
- **Date:** 12/12/2026
- **Repository:** https://github.com/DylanHuynh04/LibrarySystem.git

| STT | Họ và Tên | MSSV | Vai trò luân phiên (Tuần 1 → Tuần 3) |
| :-: | :--- | :--- | :--- |
| 1 | **Lê Nguyễn Mai Anh** | `2251010003` | PM (T1) → Dev (T2) → Dev Lead (T3) |
| 2 | **Huỳnh Lê Thanh Hải** | `2251012054` | Customer (T1) → Tester (T2) → QA & Repo Lead (T3) |
| 3 | **Sihabouth Baimone** | `245101N001` | Tester (T1) → Customer (T2) → UAT & Docs (T3) |
| 4 | **Phengsouvanh Thindo** | `245101N004` | Dev (T1) → PM (T2) → PM & Integration (T3) |

---

## 2. Abstract (Tóm tắt đồ án)

**LibrarySystem** là hệ thống quản lý thư viện đa cơ sở dùng chung cho **3 chi nhánh** (`CN10` Quận 10, `CN03` Quận 3, `CNNB` Nhà Bè) và **1 thư viện đối tác giả lập** (`ĐH ABC`). Hệ thống được xây dựng bằng **Python 3.11+ / FastAPI / SQLAlchemy / SQLite (sẵn sàng chuyển PostgreSQL) / Jinja2 + HTML/CSS/JS thuần** theo kiến trúc **3 tầng nghiêm ngặt (`Presentation → Business Logic → Data Access`)**. Toàn bộ chính sách nghiệp vụ (thời hạn mượn, hạn mức, tiền phạt, điểm rèn luyện/thi đua, ngày nghỉ lễ theo chi nhánh, công tắc ưu tiên giảng viên) được cấu hình động trong bảng `policies` và `holidays`, kết hợp đồng hồ giả lập (`app/clock.py`) và nhật ký kiểm toán bất biến (`audit_logs`).

---

## 3. Introduction & Objectives (Giới thiệu & Mục tiêu)

### 3.1 Context
- Quản lý tập trung danh mục đầu sách dùng chung giữa 3 chi nhánh (`CN10`, `CN03`, `CNNB`) nhưng theo dõi từng bản sách vật lý (`Copy`) theo mã vạch duy nhất thuộc đúng 1 chi nhánh.
- Hỗ trợ 6 nhóm người dùng đăng nhập bằng tài khoản trường: Sinh viên (`STUDENT`), Giảng viên (`LECTURER`), Thủ thư (`LIBRARIAN` - giới hạn theo chi nhánh), Quản lý kho (`INVENTORY`), Kế toán (`ACCOUNTANT`), và Admin (`ADMIN`).

### 3.2 Objectives & Scope
1. **AU — Đăng nhập & Bảo mật Production-Ready**: Bắt buộc đăng nhập mã trường, khóa tạm thời chống brute-force (5 lần sai khóa 5 phút), cookie `HttpOnly` ký `HMAC-SHA256` có `exp` 8 giờ, `POST /logout` chống CSRF, `/change-password`, `/help`.
2. **F1 — Tìm kiếm danh mục `< 1s`**: Tìm theo tên sách, tác giả, ISBN (không dấu tiếng Việt, không phân biệt hoa/thường và dấu `-`) qua cột chuẩn hóa `*_norm` có chỉ mục.
3. **F2 — Đặt giữ chỗ & Hàng đợi**: Sách đang mượn (`ON_LOAN`, kể cả quá hạn) không được đặt giữ; chỉ đặt khi có bản `AVAILABLE`; hàng đợi FIFO theo đầu sách; giữ chỗ 3 ngày.
4. **F3 — Sách đang mượn & Gia hạn**: Sinh viên (1 tháng, tối đa 4 cuốn, **ẩn nút Gia hạn**); Giảng viên (4 tháng/1 học kỳ, tối đa 20 cuốn, gia hạn 1 lần +4 tháng khi chưa quá hạn và không có người chờ).
5. **CO & F4 — Mượn tại quầy & Trả sách khác chi nhánh / Offline**: Chống bấm đúp (`idempotency_key`), khóa nguyên tử chống quét trùng; trả khác chi nhánh chuyển `IN_TRANSIT` hoặc giữ lại nếu có người chờ tại chi nhánh trả; nhập bù biên bản mất mạng bắt buộc ngày hợp lệ + ghi chú số biên bản.
6. **F5 — Tính phạt & Vi phạm**: Đếm ngày **MỞ CỬA** trong `(due_date, return_date]`; SV phạt `min(2.000 * ngày, 200.000)`đ + trừ 5 điểm rèn luyện (`REN_LUYEN`); GV phạt `0đ` + ghi vi phạm trừ 5 điểm thi đua (`THI_DUA`).
7. **F6 — Dashboard, Kiểm kê, Nhập sách & Bản đồ**: Kiểm kê 5 trạng thái (`AVAILABLE`, `HELD`, `ON_LOAN`, `IN_TRANSIT`, `LOST`), thêm sách `addBook`, bản đồ Leaflet + Chỉ đường Google Maps, xuất báo cáo CSV.
8. **CR-1 & CR-2**: Mượn liên thư viện ĐH ABC (`ILLRequest`) và công tắc ưu tiên Giảng viên (`lecturer_priority_enabled`).

---

## 4. Requirement Analysis (Phân tích yêu cầu)

### 4.1 Bảng chính sách chính thức (Request #2 — Lưu trong bảng `policies`)

| Tiêu chí | Sinh viên (`STUDENT`) | Giảng viên (`LECTURER`) |
| :--- | :--- | :--- |
| Thời hạn mượn | 1 tháng (dời nếu trúng ngày nghỉ) | 1 học kỳ (4 tháng) |
| Số sách mượn tối đa | 4 cuốn | 20 cuốn |
| Gia hạn | Không được gia hạn | 1 lần (+4 tháng, chưa quá hạn, không có người chờ) |
| Phạt tiền trễ hạn | `2.000đ / ngày mở cửa / cuốn`, trần `200.000đ` | `0đ` (Không phạt tiền) |
| Xử lý kỷ luật | Trừ `5` điểm rèn luyện (`REN_LUYEN`) | Ghi vi phạm trừ `5` điểm thi đua (`THI_DUA`) |
| Giữ chỗ khi sẵn sàng | 3 ngày (`hold_expiry_days = 3`) | 3 ngày (`hold_expiry_days = 3`) |

### 4.2 Yêu cầu phi chức năng (NFR)
- **Kiến trúc 3 tầng nghiêm ngặt (`ARC-01`)**: Presentation (`app/routers/`) chỉ gọi Business Logic (`app/services/`), không gọi `db.query(...)` trực tiếp.
- **Hiệu năng**: Cột `title_norm`, `author_norm`, `isbn_norm` đánh chỉ mục tìm kiếm `< 1 giây`.
- **Toàn vẹn & Đồng thời**: `idempotency_key` + `UPDATE ... WHERE status = expected` chống double-checkout.
- **Khả năng kiểm thử & Kiểm toán**: Giả lập thời gian qua `app/clock.py`; mọi thao tác ghi `audit_logs`.

---

## 5. System Models (Các mô hình hệ thống & CSDL)

### 5.1 Contextual Modeling — Kiến trúc 3 tầng (Component Diagram)

```mermaid
flowchart TB
    subgraph PL["Presentation Layer (app/routers/ & app/templates/)"]
        UI["Jinja2 HTML/CSS/JS + Leaflet Map + Help Guide"]
        R["auth.py | catalog.py | reader.py | circulation.py | admin.py"]
    end

    subgraph BL["Business Logic Layer (app/services/)"]
        S["AuthService | CatalogService | PolicyService | BorrowService<br/>ReservationService | TransferService | FineCalculator<br/>CalendarService | ILLService | DashboardService | AuditService"]
    end

    subgraph DL["Data Access & Storage Layer (app/models/ & app/database.py)"]
        M["SQLAlchemy ORM Models (13 bảng)"]
        C["app/clock.py (UTC+7 + Mock Clock)"]
        DB[("SQLite (library.db) / PostgreSQL")]
    end

    UI --> R
    R --> S
    S --> M & C
    M --> DB
```

### 5.2 Interaction Modeling — Sơ đồ Tuần tự (Sequence Diagram: Checkout tại quầy)

```mermaid
sequenceDiagram
    actor TT as Thủ thư (CN10)
    participant Router as circulation.py
    participant Service as BorrowService
    participant Cal as CalendarService
    participant DB as SQLite/PostgreSQL

    TT->>Router: POST /desk/checkout (borrower_code, barcode, idempotency_key)
    Router->>Service: checkout(db, librarian, borrower_code, barcode)
    Service->>DB: Kiểm tra idempotency_key & User hợp lệ
    Service->>DB: Kiểm tra Copy thuộc CN10 & AVAILABLE/HELD cho đúng người
    Service->>DB: Kiểm tra số sách đang mượn < Policy (4 SV / 20 GV)
    Service->>DB: UPDATE Copy SET status='ON_LOAN' WHERE status=expected (Atomic)
    Service->>Cal: Tính due_date (+1/+4 tháng) & dời nếu trúng ngày nghỉ
    Cal-->>Service: due_date hợp lệ
    Service->>DB: INSERT Loan + INSERT AuditLog
    Service-->>Router: Trả về Loan + hạn trả (dd/mm/yyyy)
    Router-->>TT: Hiển thị kết quả
```

### 5.3 Structural Modeling — Mô hình ERD 13 Bảng & Đồ thị Phụ thuộc CodeGraph

```mermaid
erDiagram
    branches ||--o{ copies : "owns"
    branches ||--o{ holidays : "configures"
    branches ||--o{ users : "manages"
    books ||--o{ copies : "has"
    books ||--o{ reservations : "queued_for"
    users ||--o{ loans : "borrows"
    users ||--o{ reservations : "places"
    users ||--o{ fines : "incurs"
    copies ||--o{ loans : "lent_in"
    copies ||--o{ transfer_requests : "moved_by"
    loans ||--o| fines : "generates"
    partner_libraries ||--o{ ill_requests : "supplies"
    users ||--o{ ill_requests : "requests"
```

> Chi tiết 13 bảng (tên cột, kiểu dữ liệu, PK/FK/UNIQUE/INDEX): xem [docs/DATABASE_DESIGN.md](DATABASE_DESIGN.md).  
> Đồ thị phụ thuộc trích xuất từ **CodeGraph v1.6.7** (`36` files, `547` nodes, `1,419` edges, `0` circular imports): xem [docs/CODE_DEPENDENCY_GRAPH.md](CODE_DEPENDENCY_GRAPH.md).

### 5.4 Behavioral Modeling — Máy Trạng thái Bản sách (`Copy State Machine`)

```mermaid
stateDiagram-v2
    [*] --> AVAILABLE : Nhập kho
    AVAILABLE --> HELD : Đặt giữ chỗ tại chi nhánh
    AVAILABLE --> ON_LOAN : Cho mượn tại quầy
    AVAILABLE --> IN_TRANSIT : Điều chuyển sang chi nhánh khác
    HELD --> ON_LOAN : Người giữ chỗ đến nhận
    HELD --> AVAILABLE : Hết hạn 3 ngày / Hủy giữ chỗ
    ON_LOAN --> AVAILABLE : Trả tại chi nhánh sở hữu (không có hàng đợi)
    ON_LOAN --> HELD : Trả sách & có người chờ tại chi nhánh trả
    ON_LOAN --> IN_TRANSIT : Trả khác chi nhánh (chuyển về chi nhánh gốc)
    IN_TRANSIT --> AVAILABLE : Xác nhận đã nhận / Giữ lại chi nhánh trả
    IN_TRANSIT --> HELD : Nhận sách cho lệnh giữ chỗ
    AVAILABLE --> LOST : Kiểm kê báo thất lạc
```

---

## 6. Design, Implementation, Verification & Evolution

### 6.1 Implementation Summary
- **Data Access (`app/models/`)**: 13 ORM models (`core.py`, `catalog.py`, `circulation.py`).
- **Business Logic (`app/services/`)**: 11 service độc lập UI (`auth_service.py`, `catalog_service.py`, `borrow_service.py`, `reservation_service.py`, `fine_calculator.py`, `calendar_service.py`, `transfer_service.py`, `ill_service.py`, `dashboard_service.py`, `policy_service.py`, `audit_service.py`).
- **Presentation (`app/routers/` & `app/templates/`)**: 5 routers + 16 templates Jinja2 tiếng Việt.

### 6.2 Chương 4 — System Verification and Testing (Kiểm thử & Xác minh hệ thống)

#### 4.1 Chiến lược kiểm thử (Testing Strategy)
Hệ thống áp dụng mô hình kiểm thử đa tầng (Hybrid: Waterfall cho nghiệp vụ chính sách chặt + Agile cho giao diện người dùng) với bộ kiểm thử tự động `pytest` trong thư mục `tester/`:
- **Unit & Release Testing (`tester/test_release.py`)**: Kiểm thử độc lập `FineCalculator.calculate(...)`, biên ngày trễ (`0`, `1`, `100`, `101` ngày), ngày nghỉ/lễ chi nhánh, giả lập thời gian qua `app/clock.py` (`set_mock_now`), chính sách động `PolicyService`.
- **User Flow & Integration Testing (`tester/test_user_flows.py`)**: Kiểm thử luồng bạn đọc & thủ thư: đặt giữ chỗ (chỉ khi `AVAILABLE`, chặn khi `ON_LOAN`), hàng đợi FIFO, công tắc ưu tiên Giảng viên (`CR-2`), hết hạn giữ 3 ngày, gia hạn Giảng viên (1 lần +4 tháng, chặn khi có người chờ), trả khác chi nhánh (`IN_TRANSIT` / giữ lại khi có người chờ), nhập bù biên bản mất mạng.
- **System & Security Testing (`tester/test_system.py`)**: Kiểm thử end-to-end đăng nhập/đăng xuất, phân quyền chi nhánh ở tầng API (Thủ thư `TT03` bị chặn thao tác bản sách `CN10`), tìm kiếm tiếng Việt không dấu & ISBN không gạch ngang, và `AuditLog`.

#### 4.2 Kết quả kiểm thử & Đánh giá thực tế (`docs/EVOLUTION_AND_MAINTENANCE_EVALUATION.md`)
- Tổng số test cases tự động: **22 test cases** trong `tester/` (`conftest.py` dùng SQLite cô lập + `seed_database()`).
- **Phát hiện sau đợt nâng cấp bảo mật Production-Ready**:
  1. `GET /logout` đã chuyển sang `POST /logout` (chống CSRF) và `GET /books` đã bắt buộc đăng nhập (`401`) → Cần đồng bộ lại 2 test trong `tester/test_system.py`.
  2. Các router dùng `urllib.parse.quote_plus` mã hóa flash message (dấu `+` cho khoảng trắng), cần dùng `unquote_plus` trong test thay vì `unquote`.
  3. Phát hiện 5 điểm cần vá ở tầng nghiệp vụ (`COR-1`..`COR-5`: `closed_weekday` theo chi nhánh trả, `keep_at_return_branch` kiểm tra hàng đợi, `mark_copy_lost` chỉ cho từ `AVAILABLE`, lọc `unpaid_fines` theo chi nhánh thủ thư, kiểm tra `Branch` tồn tại trong `ILLService.create_request`).

---

### 6.3 Chương 5 — System Maintenance and Evolution (Bảo trì & Tiến hóa hệ thống)

Đánh giá theo 4 trụ cột của **Lab Stage 05** ([docs/EVOLUTION_AND_MAINTENANCE.md](EVOLUTION_AND_MAINTENANCE.md) & [docs/EVOLUTION_AND_MAINTENANCE_EVALUATION.md](EVOLUTION_AND_MAINTENANCE_EVALUATION.md)):

| Loại bảo trì | Điểm mạnh hiện tại | Kế hoạch hành động (P0 → P2) |
| :--- | :--- | :--- |
| **Corrective** | Đã có `AuditLog`, `BusinessError`, xác thực ngày trả offline. | **P0:** Đồng bộ `tester/` (`unquote_plus`, `POST /logout`, auth `/books`) đạt 22/22 PASSED; vá `COR-1`..`COR-5`. |
| **Adaptive** | Hỗ trợ `DATABASE_URL` (SQLite → PostgreSQL), `APP_ENV`, `GET /health`. | **P1:** Thêm `Alembic` migration, driver `psycopg[binary]`, `Dockerfile` + `docker-compose.yml`, chuyển rate-limiter sang Redis khi chạy đa worker. |
| **Perfective** | Tìm kiếm không dấu `< 1s` (`*_norm`), Dashboard 5 trạng thái, `addBook`, `/change-password`. | **P2:** Tự động hóa `expire_holds` bằng background worker, phân trang `/books` & `/audit-logs`, kiểm thử tải `seed_large.py` (50k sách / 200k bản). |
| **Preventive** | Tách 3 tầng nghiêm ngặt (`0` circular imports theo CodeGraph), `POST /logout`, `_safe_next_url`, security headers. | **P1:** Chuyển magic string sang `StrEnum`, thêm GitHub Actions CI (`pytest` + `ruff`), tối ưu fixture test không hash lại PBKDF2 100k vòng mỗi test. |

---

## 7. Chương 6 — Discussion and Reflection (Thảo luận & Bài học kinh nghiệm)

### 7.1 Thách thức & Cách giải quyết
1. **Thay đổi yêu cầu giữa kỳ (Request #1 → Request #2 → CR-1 & CR-2)**:
   - *Thách thức:* Chính sách thay đổi hoàn toàn (chỉ giữ chỗ khi `AVAILABLE`, tách điểm rèn luyện SV vs điểm thi đua GV, thêm lịch nghỉ từng chi nhánh, thêm ILL và ưu tiên GV).
   - *Giải pháp:* Đưa toàn bộ tham số vào bảng `policies` và `holidays`, giúp đổi chính sách không cần sửa code lõi.
2. **Đảm bảo kiến trúc 3 tầng & An toàn đồng thời**:
   - *Thách thức:* Tránh router gọi thẳng CSDL và tránh 2 thủ thư cùng checkout 1 cuốn sách.
   - *Giải pháp:* Kiểm chứng bằng **CodeGraph** (`0` circular imports, `app/routers/` chỉ gọi `app/services/`) và dùng `idempotency_key` + cập nhật nguyên tử `WHERE status = expected`.

### 7.2 Phân công & Luân phiên vai trò nhóm (4 thành viên)
- **Lê Nguyễn Mai Anh (`2251010003`)**: PM (Tuần 1) → Dev (Tuần 2) → Dev Lead (Tuần 3): Thiết kế kiến trúc 3 tầng, sơ đồ thiết kế, cài đặt `services/` & `models/`.
- **Huỳnh Lê Thanh Hải (`2251012054`)**: Customer (Tuần 1) → Tester (Tuần 2) → QA & Repo Lead (Tuần 3): Đặc tả yêu cầu, viết bộ test `pytest` (`tester/`), quản lý GitHub repo.
- **Sihabouth Baimone (`245101N001`)**: Tester (Tuần 1) → Customer (Tuần 2) → UAT & Docs (Tuần 3): Kiểm thử luồng người dùng, nghiệm thu UAT, tổng hợp tài liệu báo cáo.
- **Phengsouvanh Thindo (`245101N004`)**: Dev (Tuần 1) → PM (Tuần 2) → PM & Integration (Tuần 3): Điều phối tiến độ, review cổng pha, đánh giá Lab Stage 05 & tích hợp.

### 7.3 Bài học kinh nghiệm (Key Learnings)
- Thiết kế CSDL chuẩn hóa và tách biệt tầng nghiệp vụ ngay từ đầu giúp việc nâng cấp bảo mật (Production-Ready Auth) và bảo trì diễn ra nhanh chóng, ít rủi ro.
- Kết hợp công cụ phân tích tĩnh (**CodeGraph**) và đồng hồ giả lập (**Mock Clock**) là chìa khóa để kiểm soát chất lượng phần mềm trong môn Kỹ thuật Phần mềm.

