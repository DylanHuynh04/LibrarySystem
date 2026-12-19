# Hệ thống Quản lý Thư viện Đa cơ sở (LibrarySystem)

> **Nhóm Bốn Cuốn Sách** — Đồ án môn Kỹ thuật Phần mềm  
> Repository: https://github.com/DylanHuynh04/LibrarySystem.git

Hệ thống quản lý thư viện dùng chung cho **3 chi nhánh** (`CN10` Quận 10, `CN03` Quận 3, `CNNB` Nhà Bè) và **1 thư viện đối tác giả lập** (`ĐH ABC`), xây dựng theo kiến trúc 3 tầng nghiêm ngặt chuẩn Production-Ready bằng **Python 3.11+ / FastAPI / SQLAlchemy / SQLite (hỗ trợ PostgreSQL) / Jinja2**.

---

## 1. Kiến trúc Hệ thống

Tài liệu dự án mô tả **2 thế hệ kiến trúc** rõ ràng để đội DEV vừa nắm chính xác code hiện tại (`v1.0`), vừa có bản vẽ đích để phát triển nâng cấp (`v2.0`).

### 1.1 Kiến trúc v1.0 Hiện tại (3-Layer Architecture - Strict `ARC-01`)

Nguyên tắc bắt buộc: **Presentation Layer chỉ gọi Business Logic Layer**, tuyệt đối không gọi `db.query(...)` trực tiếp ở Router (chỉ import `User` từ `models/core.py` để khai báo type hint cho `Depends(require_user)`).

```mermaid
flowchart TB
    subgraph PL["Presentation Layer (app/routers/ & app/templates/)"]
        UI["Jinja2 Templates (16 file) + Leaflet Map + Help Guide"]
        R1["auth.py (6 routes) | catalog.py (4 routes) | reader.py (7 routes)"]
        R2["circulation.py (9 routes) | admin.py (12 routes)"]
        DEPS["app/deps.py (require_user, require_roles)"]
    end

    subgraph BL["Business Logic Layer (app/services/)"]
        S1["AuthService | CatalogService | PolicyService"]
        S2["BorrowService | ReservationService | TransferService"]
        S3["FineCalculator | CalendarService | ILLService"]
        S4["DashboardService | AuditService | BusinessError (exceptions.py)"]
    end

    subgraph DL["Data Access & Core Layer (app/models/ & app/*.py)"]
        M["SQLAlchemy ORM Models (13 bảng: core, catalog, circulation)"]
        INFRA["app/config.py | app/clock.py (UTC+7 + Mock) | app/utils.py"]
        DB[("SQLite (library.db) / PostgreSQL")]
    end

    UI --> R1 & R2
    R1 & R2 --> DEPS
    R1 & R2 --> S1 & S2 & S3 & S4
    DEPS --> S1 & DB
    S1 & S2 & S3 & S4 --> M
    S1 & S2 & S3 & S4 --> INFRA
    M --> DB
```

> **Đồ thị phụ thuộc mã nguồn thực tế (CodeGraph v1.6.7 — `.codegraph/codegraph.db`)**: Đã lập chỉ mục **36 files, 547 nodes, 1,419 edges, 39 routes, 25 classes, 0 circular imports**. Xem chi tiết sơ đồ từng file tại [docs/CODE_DEPENDENCY_GRAPH.md](docs/CODE_DEPENDENCY_GRAPH.md).

### 1.2 Kiến trúc Đích v2.0 (Hexagonal + Azure Cloud + AI PoLP)

Bản vẽ tổng thể để đội DEV triển khai nâng cấp theo [docs/ADVANCED_SYSTEM_DESIGN.md](docs/ADVANCED_SYSTEM_DESIGN.md) và checklist [docs/AI_DEV_TASKS.md](docs/AI_DEV_TASKS.md):

```mermaid
flowchart TB
    subgraph CLIENT["Client Layer (React + impeccable + i18n EN/VI)"]
        WEB["React SPA (National Library UI)<br/>OPAC | E-book Reader | Analytics | Admin"]
        PWA["Mobile PWA & Camera Scanner<br/>Barcode/QR + Dynamic QR 60s"]
    end

    subgraph EDGE["Driving Adapters (Inbound)"]
        API["FastAPI REST API /api/v1/*<br/>OpenAPI | ProblemDetails | Accept-Language"]
        JOB["Worker / Timer Adapter<br/>expire_holds | ebook_reclaim | partner_sync | forecast"]
    end

    subgraph HEX["Hexagon Core (Pure Python — Zero Framework)"]
        INP["Inbound Ports (Use Cases)"]
        APP["Application Services & RBAC/ABAC Guard"]
        DOM["Domain Entities & Rules<br/>Fine | HoldQueue | CopyState | EbookLicense"]
        OUTP["Outbound Ports (Protocol / ABC)"]
    end

    subgraph CLOUD["Driven Adapters & Azure Cloud Infrastructure"]
        PG[("Azure PostgreSQL + pgvector<br/>App RW Role & AI Read-Only Views")]
        RED[("Azure Redis<br/>Rate Limit | Token Quota | Lock")]
        OIDC["OAuth2 / OIDC (PKCE)<br/>Entra ID / Google / SSO + Local Dev"]
        ACS["Azure Comm Services<br/>Outbox -> In-App | Email | SMS"]
        BLOB["Azure Blob Storage<br/>Private E-book PDF/EPUB + Signed URL"]
        LLM["AI Gateway (PoLP)<br/>Hybrid RRF + Scoped LLM API"]
        EXT["Partner ĐH ABC Adapter<br/>HTTP + Circuit Breaker"]
    end

    WEB & PWA --> API
    API & JOB --> INP --> APP --> DOM
    APP --> OUTP
    OUTP --> PG & RED & OIDC & ACS & BLOB & LLM & EXT
```

---

## 2. Kiến trúc Xác thực & Bảo mật

### 2.1 Luồng v1.0 Đang chạy (Production-Ready Cookie Auth)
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

### 2.2 Hướng nâng cấp v2.0 (OAuth2/OIDC + Dual-Auth + Branch ABAC)
- Chế độ `AUTH_MODE=oidc` (Microsoft Entra ID / Google / SSO trường với Authorization Code + PKCE) và `AUTH_MODE=local` cho dev/test.
- Chuyển bộ đếm khóa brute-force sang **Redis** (đồng bộ đa worker), bổ sung Refresh Token Rotation & kiểm tra phạm vi chi nhánh `resource.branch_code == current_user.branch_code` cho `LIBRARIAN`. Chi tiết sơ đồ xem [docs/ADVANCED_SYSTEM_DESIGN.md](docs/ADVANCED_SYSTEM_DESIGN.md#4-chuẩn-hóa-phạm-vi-đăng-nhập-ready-to-use--oauth2--oidc).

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
├── docs/                       # Toàn bộ tài liệu dự án & bản vẽ DEV
│   ├── ACCOUNTS.md             # Danh sách 14 tài khoản & mật khẩu đăng nhập
│   ├── ADVANCED_SYSTEM_DESIGN.md # Bản vẽ kiến trúc đích v2.0 (Hexagonal, Azure, AI PoLP, ...)
│   ├── AI_DEV_TASKS.md         # Checklist T0.1 -> T10.7 + sơ đồ DAG + Mẫu Prompt giao AI
│   ├── CODE_DEPENDENCY_GRAPH.md# Đồ thị phụ thuộc mã nguồn (CodeGraph v1.6.7)
│   ├── DATABASE_DESIGN.md      # Đặc tả chi tiết 13 bảng v1.0 + mở rộng v2.0 & AI PoLP views
│   ├── DESIGN.md               # Đặc tả chi tiết tính năng & luồng nghiệp vụ v1.0
│   ├── EVOLUTION_AND_MAINTENANCE.md # Hướng dẫn bảo trì & tiến hóa hệ thống (Lab Stage 05)
│   ├── EVOLUTION_AND_MAINTENANCE_EVALUATION.md # Đánh giá thực tế & lỗi biên COR-1..COR-5
│   ├── HANDOVER.md             # Hướng dẫn bàn giao cho Dev / Tester / PM
│   ├── LAB_STAGE_06_REPORT.md  # Báo cáo tổng kết Lab Stage 06
│   ├── Bốn cuốn sách(2).docx
│   ├── Bốn cuốn sách.md
│   ├── Bốn cuốn sách_Lab03_Final.docx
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

## 8. Lộ trình Phát triển cho DEV (`T0.1 → T10.7`)

Sau khi `git clone`, đội DEV nên đi theo đúng lộ trình dưới đây để kiểm thử ổn định `v1.0` trước khi nâng cấp dần lên `v2.0` (chi tiết từng task và prompt giao AI nằm tại [docs/AI_DEV_TASKS.md](docs/AI_DEV_TASKS.md)):

```mermaid
flowchart LR
    G0["G0: Baseline Fix<br/>(T0.1-T0.3)<br/>Fix tester & COR-1..5"] --> G1["G1: Hexagonal Core<br/>(T1.1-T1.6)<br/>Ports, Alembic, API v1"]
    G1 --> G2["G2: OAuth2/OIDC<br/>(T2.1-T2.3)<br/>Redis + Branch ABAC"]
    G1 --> G3["G3: React + impeccable<br/>(T3.1-T3.4)<br/>UI Quốc gia + i18n EN/VI"]
    G3 --> G4["G4: PWA Barcode<br/>(T4.1-T4.3)"]
    G1 & G3 --> G5["G5: E-book Lab 2<br/>(T5.1-T5.5)"]
    G1 & G3 --> G6["G6: Email/SMS<br/>(T6.1-T6.3)"]
    G5 --> G7["G7: Analytics/Forecast<br/>(T7.1-T7.3)"]
    G2 & G5 --> G8["G8: Semantic + AI PoLP<br/>(T8.1-T8.4)"]
    G2 & G3 & G6 & G8 --> G9["G9: Azure Cloud CI/CD<br/>(T9.1-T9.4)"]
    G9 --> G10["G10: Bonus Ideas<br/>(T10.1-T10.7)"]
```

### Bản đồ Tài liệu dành cho DEV

| Tài liệu | Mục đích sử dụng |
| :--- | :--- |
| [docs/ADVANCED_SYSTEM_DESIGN.md](docs/ADVANCED_SYSTEM_DESIGN.md) | Bản vẽ Mermaid đầy đủ 10 trụ cột kiến trúc v2.0 (Hexagonal, Azure, React/impeccable, OIDC, Email/SMS, PWA, E-book Lab 2, Forecast, i18n, AI PoLP) |
| [docs/AI_DEV_TASKS.md](docs/AI_DEV_TASKS.md) | Danh sách task `T0.1 → T10.7`, sơ đồ phụ thuộc DAG, DoD và Mẫu Prompt Copy-Paste |
| [docs/CODE_DEPENDENCY_GRAPH.md](docs/CODE_DEPENDENCY_GRAPH.md) | Đồ thị phụ thuộc thật trích xuất từ `.codegraph/codegraph.db` + quy tắc chặn import vòng |
| [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md) | Đặc tả 13 bảng v1.0 + ERD mở rộng v2.0 + phân quyền DB `ai_readonly_role` |
| [docs/DESIGN.md](docs/DESIGN.md) | Chi tiết luồng nghiệp vụ v1.0 (F1–F6, CR-1, CR-2) |
| [docs/EVOLUTION_AND_MAINTENANCE_EVALUATION.md](docs/EVOLUTION_AND_MAINTENANCE_EVALUATION.md) | Chi tiết 5 lỗi biên `COR-1..COR-5` & kế hoạch khắc phục `P0` |
| [docs/HANDOVER.md](docs/HANDOVER.md) | Hướng dẫn bàn giao cho **Dev, Tester và PM** sau khi `git clone` |
