# Hệ thống Quản lý Thư viện Đa cơ sở (LibrarySystem)

> **Nhóm Bốn Cuốn Sách** — Đồ án môn Kỹ thuật Phần mềm  
> Repository: https://github.com/DylanHuynh04/LibrarySystem.git

Hệ thống quản lý thư viện dùng chung cho **3 chi nhánh** (`CN10` Quận 10, `CN03` Quận 3, `CNNB` Nhà Bè) và **1 thư viện đối tác giả lập** (`ĐH ABC`), xây dựng theo kiến trúc 3 tầng nghiêm ngặt chuẩn Production-Ready bằng **Python 3.11+ / FastAPI / SQLAlchemy / SQLite (hỗ trợ PostgreSQL) / Jinja2**.

---

## 1. Kiến trúc Hệ thống (3-Layer Architecture - Strict `ARC-01`)

Nguyên tắc bắt buộc: **Presentation Layer chỉ gọi Business Logic Layer**, tuyệt đối không gọi `db.query(...)` trực tiếp ở Router.

```mermaid
flowchart TB
    subgraph PL["Presentation Layer (app/routers/ & app/templates/)"]
        UI["Jinja2 HTML/CSS/JS + Leaflet Map + Help Guide"]
        R1["auth.py | catalog.py | reader.py"]
        R2["circulation.py | admin.py"]
    end

    subgraph BL["Business Logic Layer (app/services/)"]
        S1["AuthService | CatalogService | PolicyService"]
        S2["BorrowService | ReservationService | TransferService"]
        S3["FineCalculator | CalendarService | ILLService"]
        S4["DashboardService | AuditService"]
    end

    subgraph DL["Data Access & Storage Layer (app/models/ & app/database.py)"]
        M["SQLAlchemy ORM Models (13 bảng)"]
        C["app/clock.py (Asia/Ho_Chi_Minh + Mock Clock)"]
        DB[("SQLite (library.db) / PostgreSQL")]
    end

    UI --> R1 & R2
    R1 & R2 --> S1 & S2 & S3 & S4
    S1 & S2 & S3 & S4 --> M
    S2 & S3 & S4 --> C
    M --> DB
```

> **Đồ thị phụ thuộc mã nguồn thực tế (CodeGraph v1.6.7)**: Đã lập chỉ mục **36 files, 547 nodes, 1,419 edges, 0 circular imports**. Xem chi tiết sơ đồ phụ thuộc từng file tại [docs/CODE_DEPENDENCY_GRAPH.md](docs/CODE_DEPENDENCY_GRAPH.md).

---

## 2. Kiến trúc Xác thực & Bảo mật (Production-Ready Auth)

- **Bắt buộc đăng nhập** toàn hệ thống (ngoại trừ `/login`, `/help`, `/health`); tự động chuyển hướng `/login?next=...` (đã chặn Open Redirect).
- **Chống brute-force & timing attack**: Khóa 5 phút sau 5 lần nhập sai liên tiếp (`429`), so sánh hash hằng thời gian.
- **Session Cookie**: Ký `HMAC-SHA256`, có hạn `exp` (8 giờ), cờ `HttpOnly`, `SameSite=Lax`, `Secure` (khi `APP_ENV=production`).
- **CSRF & Cache**: Đăng xuất bắt buộc `POST /logout`; toàn bộ response gắn `Cache-Control: no-store`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`.

```mermaid
flowchart LR
    U["Người dùng"] -->|"GET /books (chưa đăng nhập)"| D["require_user (deps.py)"]
    D -->|"303 Redirect"| L["GET /login?next=/books"]
    L -->|"POST /login"| A["AuthService.login()"]
    A -->|"Sai >= 5 lần"| LOCK["429 Khóa tạm 5 phút + AuditLog"]
    A -->|"Hợp lệ"| CK["Set HttpOnly Signed Cookie (exp=8h) + AuditLog"]
    CK -->|"Truy cập hệ thống"| APP["Router -> Service -> DB"]
    APP -->|"POST /logout"| OUT["Xóa Cookie + AuditLog -> /login"]
```

---

## 3. Thiết kế Tính năng & Quy tắc Nghiệp vụ

Chi tiết đặc tả đầy đủ xem tại [docs/DESIGN.md](docs/DESIGN.md).

| Mã | Tính năng | Vai trò | Quy tắc nghiệp vụ cốt lõi |
| :--- | :--- | :--- | :--- |
| **AU** | Đăng nhập, Đổi mật khẩu & Help Guide | Tất cả | Đăng nhập mã SV/GV/Nhân sự; không tự đăng ký; đổi mật khẩu `/change-password`; hướng dẫn `/help`. |
| **F1** | Tìm kiếm danh mục dùng chung | Bạn đọc, Nhân sự | Tìm tên, tác giả, ISBN (không dấu, không phân biệt hoa/thường & dấu `-`) qua cột `*_norm` có index (`< 1s`). |
| **F2** | Đặt giữ chỗ & Hàng đợi | SV, GV, Thủ thư | Sách đang mượn (`ON_LOAN`, kể cả quá hạn) **không** được đặt; chỉ đặt khi có bản `AVAILABLE`; FIFO; hết hạn 3 ngày. |
| **F3** | Sách đang mượn & Gia hạn | SV, GV | SV: tối đa 4 cuốn, 1 tháng, **ẩn nút Gia hạn**. GV: tối đa 20 cuốn, 4 tháng, gia hạn 1 lần (+4 tháng) khi chưa quá hạn & không có người chờ. |
| **CO** | Cho mượn tại quầy (Checkout) | Thủ thư | Thủ thư chỉ thao tác chi nhánh mình (chặn ở API); chống bấm đúp (`idempotency_key`) & khóa nguyên tử; hạn trả dời nếu rơi ngày đóng cửa. |
| **F4** | Trả sách & Trả khác chi nhánh | Thủ thư | Trả khác chi nhánh: đóng khoản mượn ngay; giữ lại nếu có người chờ tại chi nhánh trả, ngược lại chuyển `IN_TRANSIT` về chi nhánh gốc. Hỗ trợ nhập bù biên bản mất mạng. |
| **F5** | Tính phạt & Vi phạm | Hệ thống, Thủ thư, Kế toán | Đếm ngày **MỞ CỬA** trong `(due_date, return_date]`. SV: `min(2.000 * ngày, 200.000)`đ + trừ 5 điểm rèn luyện (`REN_LUYEN`). GV: `0đ` + trừ 5 điểm thi đua (`THI_DUA`). |
| **F6** | Dashboard, Kiểm kê, Nhập sách & Bản đồ | Thủ thư, Kho, Kế toán, Admin | Thống kê theo chi nhánh; kiểm kê 5 trạng thái; thêm đầu sách/bản sách (`R6 addBook`); bản đồ Leaflet + Chỉ đường Google Maps. |
| **AUD** | Nhật ký kiểm toán (`AuditLog`) | Admin | Lưu bất biến mọi thao tác; hỗ trợ lọc theo hành động và mã người thao tác. |
| **CR-1** | Mượn liên thư viện (ĐH ABC) | SV, GV, Thủ thư, Admin | Vòng đời `SUBMITTED -> APPROVED -> IN_TRANSIT -> RECEIVED_AT_BRANCH -> LOANED -> RETURNED -> SENT_BACK` (hoặc `REJECTED` kèm lý do); chặn khi đối tác `PAUSED`. |
| **CR-2** | Công tắc ưu tiên Giảng viên | Admin | Cấu hình trong `Policy` (mặc định TẮT); khi bật, GV đứng trước SV trong hàng đợi, không đẩy người đã `READY_FOR_PICKUP`. |

---

## 4. Thiết kế Cơ sở dữ liệu (13 Bảng) & Mô hình ERD

Xem đặc tả chi tiết từng cột, kiểu dữ liệu, khóa ngoại (`FK`), ràng buộc `UNIQUE`, chỉ mục (`INDEX`) của toàn bộ **13 bảng CSDL** tại: [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md).

| Nhóm | Bảng | Vai trò |
| :--- | :--- | :--- |
| **Core** | `branches`, `partner_libraries`, `users`, `policies`, `holidays`, `audit_logs` | Chi nhánh, đối tác ĐH ABC, tài khoản trường, chính sách động, ngày nghỉ/lễ chi nhánh, nhật ký kiểm toán |
| **Catalog** | `books`, `copies` | Đầu sách dùng chung (`*_norm` có index) và bản sách mã vạch duy nhất (`AVAILABLE`, `HELD`, `ON_LOAN`, `IN_TRANSIT`, `LOST`) |
| **Circulation** | `loans`, `reservations`, `fines`, `transfer_requests`, `ill_requests` | Mượn/trả/gia hạn + ghi chú biên bản offline, hàng đợi giữ chỗ, phạt/vi phạm, điều chuyển A↔B, ILL (CR-1) |

### 4.1 Sơ đồ Thực thể Kết hợp Đầy đủ (Full ERD)

```mermaid
erDiagram
    branches {
        string code PK
        string name
        string area
        int closed_weekday
    }
    partner_libraries {
        string code PK
        string name
        string status
    }
    users {
        int id PK
        string user_code UK
        string role
        string branch_code FK
    }
    policies {
        int id PK
        string key UK
        string value
    }
    holidays {
        int id PK
        string branch_code FK
        date holiday_date
    }
    audit_logs {
        int id PK
        string actor_code
        string action
        string entity_type
        datetime created_at
    }
    books {
        int id PK
        string isbn UK
        string title_norm
        string author_norm
    }
    copies {
        int id PK
        string barcode UK
        int book_id FK
        string branch_code FK
        string status
    }
    loans {
        int id PK
        int user_id FK
        int copy_id FK
        date borrow_date
        date due_date
        date return_date
        string status
        string idempotency_key UK
    }
    reservations {
        int id PK
        int user_id FK
        int book_id FK
        int copy_id FK
        string pickup_branch_code FK
        string status
        datetime expires_at
    }
    fines {
        int id PK
        int loan_id FK
        int user_id FK
        int late_days
        int amount_vnd
        int deducted_points
        string point_type
        boolean paid
    }
    transfer_requests {
        int id PK
        int copy_id FK
        string from_branch_code FK
        string to_branch_code FK
        string reason
        string status
    }
    ill_requests {
        int id PK
        string partner_code FK
        int user_id FK
        string branch_code FK
        string status
    }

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

### 4.2 Vòng đời Bản sách (Copy State Machine)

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

### 4.3 Luồng Tuần tự: Cho mượn tại quầy (Checkout) & Trả khác chi nhánh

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

### 4.4 Luồng Trả sách Khác chi nhánh (Mượn A, Trả B) & Giữ chỗ

```mermaid
flowchart TD
    R["Trả sách chi nhánh A tại quầy B"] --> F["Tính ngày mở cửa trễ & lập Fine (nếu trễ)"]
    F --> C{"Có người chờ sách tại B?"}
    C -->|"Có"| K["Đổi sở hữu sang B, gán HELD (3 ngày)"]
    C -->|"Không"| T["Copy -> IN_TRANSIT + TransferRequest (B -> A)"]
    T --> D{"Xác nhận của Thủ thư"}
    D -->|"Đã nhận tại A"| A1["Copy -> AVAILABLE tại A"]
    D -->|"Giữ lại tại B"| B1["Đổi sở hữu sang B -> AVAILABLE"]
```

---

## 5. Cấu trúc Thư mục Dự án

```text
LibrarySystem/
├── app/
│   ├── __init__.py
│   ├── config.py               # Cấu hình 12-Factor (APP_ENV, SECRET_KEY, DATABASE_URL, TTL, Rate-limit)
│   ├── database.py             # SQLAlchemy Engine, SessionLocal, get_db()
│   ├── clock.py                # Đồng hồ UTC+7 (hỗ trợ set_mock_now khi test)
│   ├── utils.py                # Chuẩn hóa không dấu, ISBN, cộng tháng, PBKDF2-HMAC-SHA256
│   ├── deps.py                 # require_user, require_roles, Jinja2 globals
│   ├── main.py                 # FastAPI app, Security Headers, /health, error handlers
│   ├── models/                 # 13 ORM models (core.py, catalog.py, circulation.py)
│   ├── services/               # 11 Services nghiệp vụ (độc lập UI)
│   ├── routers/                # 5 Routers (chỉ gọi Services, 0 db.query)
│   └── templates/              # 16 Templates Jinja2 tiếng Việt (gồm help.html, change_password.html)
├── docs/                       # Toàn bộ tài liệu dự án
│   ├── ACCOUNTS.md             # Danh sách 14 tài khoản & mật khẩu đăng nhập
│   ├── CODE_DEPENDENCY_GRAPH.md# Đồ thị phụ thuộc mã nguồn (CodeGraph v1.6.7)
│   ├── DATABASE_DESIGN.md      # Đặc tả chi tiết 13 bảng CSDL, khóa, index & sơ đồ
│   ├── DESIGN.md               # Đặc tả chi tiết tính năng & luồng nghiệp vụ
│   ├── HANDOVER.md             # Hướng dẫn bàn giao cho tuần sau (Tester/Dev/PM)
│   ├── Bốn cuốn sách(2).docx
│   ├── Bốn cuốn sách.md
│   ├── Prompt_Kit_Thu_vien.docx
│   └── yeucaucoban.md
├── seed.py                     # Nạp dữ liệu mẫu 3 chi nhánh, ĐH ABC, 14 user, 8 đầu sách, 48 bản
├── run.py                      # Launcher Python (tự cài thư viện thiếu, seed & chạy Uvicorn)
├── run.bat / run.sh            # Launcher 1-click cho Windows / macOS / Linux
├── requirements.txt
├── .gitignore
└── README.md
```

---

## 6. Hướng dẫn Cài đặt & Chạy thử

### Chạy nhanh bằng Python (Khuyên dùng)
```bash
python run.py
```
*(Tự động cài đặt thư viện nếu thiếu ở môi trường dev, nạp `seed.py` nếu chưa có `library.db`, mở trình duyệt và chạy tại `http://127.0.0.1:8000`.)*

- **Windows (1-click)**: Nhấp đúp file [run.bat](run.bat)
- **macOS / Linux**: `chmod +x run.sh && ./run.sh`
- **Kiểm tra sức khỏe server**: `GET http://127.0.0.1:8000/health`

### Chạy ở môi trường Production (PostgreSQL)
```bash
set APP_ENV=production
set SECRET_KEY=your-strong-random-secret-key
set DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/library_db
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

---

## 7. Tài khoản & Mật khẩu Đăng nhập Mẫu

Xem file chi tiết tại [docs/ACCOUNTS.md](docs/ACCOUNTS.md). Mật khẩu chung mặc định cho dữ liệu mẫu là **`123456`**:

| Mã đăng nhập | Mật khẩu | Vai trò | Chi nhánh | Quyền hạn chính |
| :--- | :--- | :--- | :--- | :--- |
| `SV01` – `SV05` | `123456` | `STUDENT` | Dùng chung | Tìm sách, giữ chỗ khi `AVAILABLE`, xem sách mượn (**không** gia hạn), ILL |
| `GV01` – `GV03` | `123456` | `LECTURER` | Dùng chung | Tìm sách, giữ chỗ, gia hạn 1 lần (+4 tháng), ILL |
| `TT10`, `TT03`, `TTNB` | `123456` | `LIBRARIAN` | `CN10` / `CN03` / `CNNB` | Mượn/trả tại quầy, điều chuyển, thu phạt, kiểm kê (đúng chi nhánh mình) |
| `KHO01` | `123456` | `INVENTORY` | Toàn hệ thống | Kiểm kê 5 trạng thái, thêm bản sách, báo thất lạc |
| `KT01` | `123456` | `ACCOUNTANT` | Toàn hệ thống | Báo cáo tiền phạt, vi phạm & xuất CSV |
| `ADMIN` | `123456` | `ADMIN` | Toàn hệ thống | Cấu hình `Policy`, công tắc ưu tiên GV (CR-2), lịch nghỉ, đối tác, `AuditLog` |

---

## 8. Ghi chú cho người tiếp nhận sau khi `git clone` (Tuần tiếp theo)

Khi **`git clone`** repository này về để làm tiếp:
1. **Chạy thử ứng dụng**: `git clone https://github.com/DylanHuynh04/LibrarySystem.git` → `cd LibrarySystem` → `python run.py`.
2. **Tạo thư mục `tests/`**: Viết các file kiểm thử `.py` bằng `pytest` (gợi ý: `conftest.py`, `test_fine_calculator.py`, `test_auth.py`, `test_catalog_search.py`, `test_borrow_return.py`, `test_reservations.py`, `test_transfers_ill.py`) và chạy `pytest -v`.
3. **Lưu tài liệu kiểm thử vào `docs/`**: Sau khi kiểm thử xong, ghi lại đầy đủ báo cáo kết quả kiểm thử đã kiểm (test case, Pass/Fail, bug report, ma trận truy vết) vào thư mục `docs/` (ví dụ: `docs/TEST_REPORT.md`).

```mermaid
flowchart LR
    T1["Tuần hiện tại (Đã xong):<br/>Code 3 tầng + Production Auth + Docs"] --> T2["Sau khi git clone:<br/>Tạo thư mục tests/*.py"]
    T2 --> T3["Chạy pytest -v<br/>(F1-F6, CR-1, CR-2)"]
    T3 --> T4["Ghi báo cáo kiểm thử<br/>vào docs/TEST_REPORT.md & Push"]
```

Chi tiết phân công cho **Tester, Dev và PM** xem tại: [docs/HANDOVER.md](docs/HANDOVER.md).
