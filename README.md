# LibrarySystem v2.0 — Hệ thống Quản lý Thư viện Đa cơ sở

> **Nhóm Bốn Cuốn Sách** — Đồ án môn Kỹ thuật Phần mềm  
> **Kiến trúc:** Hexagonal Architecture (Ports & Adapters) · **Backend:** FastAPI + SQLAlchemy 2.x · **Frontend:** React 18 + TypeScript + Vite · **Cloud:** Azure App Service Ready  
> **Repository:** https://github.com/DylanHuynh04/LibrarySystem.git

[![CI](https://img.shields.io/badge/CI-GitHub%20Actions-1B3B5F?logo=githubactions&logoColor=white)](.github/workflows/ci.yml)
[![Azure](https://img.shields.io/badge/Cloud-Azure%20App%20Service%20Ready-0078D4?logo=microsoftazure&logoColor=white)](docs/AZURE_CLOUD_DEPLOY.md)
[![Architecture](https://img.shields.io/badge/Architecture-Hexagonal%20%28Ports%20%26%20Adapters%29-1F6F4A)](docs/CODE_DEPENDENCY_GRAPH.md)
[![AI Security](https://img.shields.io/badge/AI%20Assistant-PoLP%20Read--Only-9E7B3B)](#4-bao-mat-xac-thuc-dual-auth--ai-polp)
[![i18n](https://img.shields.io/badge/i18n-VI%20%7C%20EN-4B5563)](#1-tong-quan-tinh-nang)

---

## 1. Tổng quan Tính năng

Hệ thống quản lý thư viện dùng chung cho **3 chi nhánh** (`CN10` Quận 10, `CN03` Quận 3, `CNNB` Nhà Bè) và **2 thư viện đối tác mô phỏng trong CSDL tách biệt** (`ĐH ABC` & `KTH` qua `partner_library.db`).

| Phân hệ | Mô tả & Quy tắc nghiệp vụ chính |
| :--- | :--- |
| **Xác thực & Bảo mật (`AU`)** | Dual-Auth (`AUTH_MODE=local` PBKDF2/JWT/Refresh Rotation & `AUTH_MODE=oidc` Microsoft Entra ID/Google PKCE), khóa brute-force (5 sai / 5 phút), thẻ **QR động 60s**, đổi mật khẩu, `/handbook` & `/help` công khai, che PII. |
| **OPAC & Tìm kiếm Hybrid (`F1`)** | Tìm theo Tên, Tác giả, ISBN (không dấu tiếng Việt, bỏ dấu `-`), mở rộng ngữ nghĩa song ngữ + RRF ranking, hiển thị `Còn / Tổng` theo chi nhánh. |
| **Giữ chỗ & Hàng đợi (`F2`, `CR-2`)** | Chỉ đặt khi có bản `AVAILABLE` (sách `ON_LOAN` kể cả quá hạn không được đặt). Hàng đợi FIFO theo đầu sách, giữ 3 ngày, ẩn mã bạn đọc khác. Công tắc ưu tiên GV (`CR-2`) mặc định TẮT. |
| **Mượn / Trả / Gia hạn (`CO`, `F3`, `F4`)** | Xác thực **2 bước preview → confirm** tại quầy (`GOOD`/`DAMAGED`). SV: 1 tháng, 4 cuốn, không gia hạn. GV: 4 tháng, 20 cuốn, gia hạn 1 lần. Trả khác chi nhánh (`IN_TRANSIT` hoặc giữ lại cho người chờ tại chi nhánh trả). Nhập bù biên bản mất mạng bắt buộc ngày hợp lệ + số biên bản. |
| **Phạt & Vi phạm (`F5`)** | Đếm ngày **mở cửa** (bỏ qua `holidays` & `closed_weekday`). SV: `min(2.000 * ngày, 200.000)`đ + trừ 5 điểm rèn luyện (`REN_LUYEN`). GV: `0đ` + ghi trừ 5 điểm thi đua (`THI_DUA`). Xuất CSV UTF-8 BOM. |
| **E-books 24/7 (`Lab 2`)** | Quản lý license đồng thời nguyên tử (`available_licenses > 0`). SV: 7 ngày / 3 cuốn / gia hạn 1 lần. GV: 14 ngày / 10 cuốn / gia hạn 2 lần. Tự thu hồi 24/7, hàng đợi FIFO **24 giờ**, Signed URL đọc ngắn hạn (10 phút) + watermark mã bạn đọc. Đồng bộ đối tác kèm Circuit Breaker. |
| **Liên thư viện (`ILL CR-1`)** | Duyệt danh mục đối tác (`ABC`, `KTH`) từ CSDL mô phỏng riêng (`partner_library.db`), vòng đời 7 trạng thái + `REJECTED` kèm lý do, đồng bộ tồn kho đơn đặt `partner_orders`. |
| **Thông báo đa kênh (`Outbox`)** | `IN_APP`, `EMAIL`, `SMS` qua bảng `notification_outbox` + `notification_preferences`, song ngữ VI/EN. |
| **Kiểm kê, Nhập kho & Phân tích (`F6`)** | 5 trạng thái (`AVAILABLE`, `HELD`, `ON_LOAN`, `IN_TRANSIT`, `LOST`), nhập sách 2 bước kiểm tra ISBN-10/13 & tiền tố mã vạch chi nhánh, Dashboard phân tích Recharts. |
| **Trợ lý Đọc AI (`PoLP`)** | Chỉ đọc tài liệu công khai (`README`, `POLICY`, `HELP_GUIDE`, `v_public_*`), từ chối cứng truy cập bảng nhạy cảm & thao tác ghi, che PII, gắn trích dẫn `[Nguồn: ...]`, quota mỗi ngày. |
| **Đa ngôn ngữ (`i18n VI | EN`)** | `react-i18next` đồng bộ `Accept-Language: vi|en` với `DomainError` backend; hỗ trợ Light Paper & Evening Reading (`frontend/DESIGN.md`). |

---

## 2. Kiến trúc Hệ thống (Hexagonal — Ports & Adapters)

```mermaid
flowchart TB
    subgraph CLIENT["Client Layer (frontend/ — React 18 + TypeScript + Vite + impeccable)"]
        SPA["React SPA (13 Routes)<br/>National Library Editorial UI | VI / EN<br/>Light Paper & Evening Reading"]
        SCAN["Scanner & Dynamic QR 60s<br/>(/scanner & Reader Card)"]
    end

    subgraph INBOUND["Driving Adapters (backend/src/adapters/inbound/)"]
        HTTP["FastAPI REST API /api/v1/*<br/>(routers/api_v1.py + schemas + deps)<br/>OpenAPI /docs | Accept-Language | Security Headers"]
        BOOT["Composition Root (backend/src/bootstrap/)<br/>app.py (SPA Serving + /health/*) | config.py | seed.py"]
    end

    subgraph HEX["HEXAGON CORE (Pure Python — Verified by test_architecture.py)"]
        PORTS["Ports (backend/src/ports/)<br/>Inbound & Outbound Contracts<br/>(0 framework imports)"]
        APP["Application Layer (backend/src/application/)<br/>services.py Facade + 10 Modular Use Cases:<br/>auth | catalog | circulation | ebooks | ill<br/>analytics | notifications | assistant | admin | common"]
        DOM["Domain Layer (backend/src/domain/)<br/>enums.py (StrEnum) | entities | exceptions.py<br/>rules: fine, hold_queue, due_date, security, text_norm<br/>(0 framework/adapter imports)"]
    end

    subgraph OUTBOUND["Driven Adapters (backend/src/adapters/outbound/)"]
        PERS["Persistence Adapter<br/>SQLAlchemy 2.x (SQLite WAL / PostgreSQL)<br/>22 ORM Tables + 3 PoLP SQL Views"]
        AIRO["AI Read-Only Adapter (PoLP)<br/>ai_readonly.py (query_only + Authorizer)<br/>/ PostgreSQL ai_readonly_role"]
        PDB["External Partner DB Adapter<br/>partner_db.py (partner_library.db)<br/>ABC & KTH Catalog + Orders"]
        AUTH["Auth Adapter (auth.py)<br/>PBKDF2/JWT/Refresh + OIDC PKCE"]
        STOR["Object Storage Adapter (storage.py)<br/>Local Private Dir / Azure Blob Signed URL"]
        AIAD["Hybrid Search & PoLP AI (ai.py)<br/>TF-IDF Cosine Synonyms + Guardrails"]
        EXT["Clock | Cache/RateLimit | Notifications<br/>(UTC+7 Clock | Quota | Outbox)"]
    end

    SPA & SCAN -->|"HTTPS / Cookie / Bearer"| HTTP
    BOOT --> HTTP
    HTTP --> APP
    APP --> DOM
    APP --> PORTS
    PERS & AIRO & PDB & AUTH & STOR & AIAD & EXT -.->|"implements / supplies"| PORTS
```

---

## 3. Đồ thị Phụ thuộc & Kiểm chứng Biên giới Kiến trúc (`.codegraph`)

Dự án tích hợp **[colbymchenry/codegraph](https://github.com/colbymchenry/codegraph)** kết hợp kiểm thử tự động [backend/tests/test_architecture.py](backend/tests/test_architecture.py) để đảm bảo mũi tên phụ thuộc **luôn hướng vào tâm Hexagon** và **không có import vòng**.

```mermaid
flowchart TB
    subgraph VALID["Chiều Phụ thuộc Hợp lệ (ALLOW)"]
        IN["adapters/inbound/http/<br/>(api_v1, deps, schemas)"] --> APP["application/use_cases/<br/>(auth, catalog, circulation,<br/>ebooks, ill, analytics, assistant, admin)"]
        APP --> DOM["domain/<br/>(entities, enums, rules, exceptions)"]
        APP --> PORTS["ports/<br/>(inbound & outbound)"]
        OUT["adapters/outbound/<br/>(persistence, ai_readonly, partner_db,<br/>auth, storage, ai, clock, cache)"] --> PORTS
        BOOT["bootstrap/<br/>(app.py, config.py, seed.py)"] --> IN & APP & OUT
    end

    subgraph FORBIDDEN["Vi phạm bị chặn bởi test_architecture.py & CI"]
        DOM_X["domain/"] -.->|"CẤM"| FW_X["fastapi / sqlalchemy / uvicorn /<br/>httpx / openai / azure / adapters"]
        PORT_X["ports/"] -.->|"CẤM"| FW_Y["fastapi / sqlalchemy / adapters / bootstrap"]
        AI_X["use_cases/assistant.py"] -.->|"CẤM"| PRIV_X["FineModel / LoanModel / AuditLogModel /<br/>RefreshTokenModel / ReservationModel"]
    end
```

### Lệnh sử dụng CodeGraph trên máy local
```bash
# Khởi tạo / đồng bộ chỉ mục đồ thị mã nguồn vào .codegraph/
codegraph init -y .
codegraph sync .

# Kiểm tra thống kê, vòng lặp phụ thuộc và vùng ảnh hưởng khi sửa code
codegraph status .
codegraph cycles .          # Phải trả về: [OK] No circular imports found
codegraph impact <symbol>   # Xem toàn bộ caller/callee bị ảnh hưởng
codegraph affected <files>  # Xác định test liên quan trước khi commit
```

*(Chi tiết tham khảo phân tích AST ban đầu tại [docs/CODE_DEPENDENCY_GRAPH.md](docs/CODE_DEPENDENCY_GRAPH.md).)*

---

## 4. Bảo mật, Xác thực Dual-Auth & AI PoLP

### 4.1 Luồng Xác thực Dual-Auth (Local JWT + OAuth2/OIDC PKCE)

```mermaid
sequenceDiagram
    actor U as Bạn đọc / Nhân sự
    participant FE as React SPA
    participant API as FastAPI (/api/v1/auth/*)
    participant AD as Auth Adapter & RateLimiter
    participant IDP as Entra ID / Google OIDC (Optional)
    participant DB as PostgreSQL / SQLite

    alt AUTH_MODE = local (Dev / Demo)
        U->>FE: Nhập mã tài khoản & mật khẩu
        FE->>API: POST /api/v1/auth/login
        API->>AD: Check brute-force (5 sai / 5 phút -> 429) & verify PBKDF2
        AD-->>API: Hợp lệ
    else AUTH_MODE = oidc (University SSO)
        U->>FE: Đăng nhập SSO trường (PKCE)
        FE->>IDP: Authorize (code_challenge, state, nonce)
        IDP-->>FE: Callback code
        FE->>API: OIDC Exchange & Verify JWKS + allowed_domain
    end
    API->>DB: Lưu RefreshTokenModel (hash) + AuditLog
    API-->>FE: Set HttpOnly Cookies (access 15m, refresh 7d)
    FE->>API: Request tiếp theo (Bearer / Cookie + Accept-Language)
```

### 4.2 Cô lập Đặc quyền Ít nhất cho Trợ lý Đọc AI (`PoLP`)

```mermaid
flowchart LR
    Q["Câu hỏi người đọc"] --> GUARD["is_polp_violation() + redact_pii()<br/>+ Daily Quota (40 câu/ngày)"]
    GUARD -->|"Vi phạm / Hỏi dữ liệu nhạy cảm"| REFUSE["Từ chối lịch sự (refused=True)<br/>+ Log metadata ẩn PII"]
    GUARD -->|"Hợp lệ"| RO["ai_readonly_repo.fetch_public_context()<br/>• Dev SQLite: PRAGMA query_only=ON + C-level Authorizer<br/>• Prod Postgres: ai_readonly_role (SELECT ONLY)"]
    RO --> VIEWS[("CHỈ ĐƯỢC ĐỌC:<br/>v_public_books_catalog<br/>v_public_branches<br/>v_public_policies<br/>public_knowledge_chunks")]
    RO -.->|"SQLITE_DENY / PERMISSION DENIED"| BLOCK[("CẤM TUYỆT ĐỐI:<br/>users | refresh_tokens | loans<br/>reservations | fines | audit_logs<br/>INSERT / UPDATE / DELETE")]
    VIEWS --> LLM["PoLP RAG / LLM API<br/>(Citation [Nguồn: ...] + Link điều hướng)"]
    LLM --> OUT["Trả lời an toàn (không tự ghi dữ liệu)"]
```

---

## 5. Thiết kế Cơ sở dữ liệu (22 Bảng Chính + 3 PoLP Views + 2 Bảng Đối tác)

### 5.1 Sơ đồ ERD — Hệ thống Chính (`library_v2.db` / Azure PostgreSQL)

```mermaid
erDiagram
    branches {
        string code PK "CN10, CN03, CNNB"
        string name
        int closed_weekday "0..6"
        float latitude
        float longitude
    }
    partner_libraries {
        string code PK "ABC, KTH"
        string name
        string status "ACTIVE | PAUSED"
    }
    users {
        int id PK
        string user_code UK
        string role
        string branch_code FK "nullable"
        string preferred_language "vi | en"
        boolean is_active
    }
    refresh_tokens {
        int id PK
        string jti UK
        string user_code FK
        string token_hash
        boolean revoked
    }
    policies {
        int id PK
        string key UK
        string value
        string description
        string description_en
    }
    holidays {
        int id PK
        string branch_code FK
        date holiday_date
        string reason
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
        string isbn_norm
        string title_norm
        string author_norm
        string category
    }
    copies {
        int id PK
        string barcode UK
        int book_id FK
        string branch_code FK
        string status "5 states"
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
        int loan_id FK "UNIQUE"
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
    ebooks {
        int id PK
        string isbn UK
        string object_key
        int total_licenses
        int available_licenses
        string source_partner_code FK
    }
    ebook_loans {
        int id PK
        int ebook_id FK
        int user_id FK
        datetime due_at "24/7"
        string status
    }
    ebook_holds {
        int id PK
        int ebook_id FK
        int user_id FK
        datetime expires_at "+24h"
        string status
    }
    partner_sync_logs {
        int id PK
        string partner_code FK
        string status
        datetime synced_at
    }
    notifications {
        int id PK
        string user_code FK
        string channel
        string event_type
        boolean is_read
    }
    notification_preferences {
        string user_code PK
        boolean in_app_enabled
        boolean email_enabled
        boolean sms_enabled
    }
    notification_outbox {
        int id PK
        string channel
        string recipient_code
        string status "PENDING | SENT | DEAD_LETTER"
    }
    public_knowledge_chunks {
        int id PK
        string source_id UK
        string source_type
        text content
    }

    branches ||--o{ copies : "owns"
    branches ||--o{ holidays : "configures"
    branches ||--o{ users : "assigns"
    users ||--o{ refresh_tokens : "sessions"
    users ||--o{ loans : "borrows"
    users ||--o{ reservations : "places"
    users ||--o{ fines : "incurs"
    users ||--o{ ill_requests : "requests"
    users ||--o{ ebook_loans : "reads"
    users ||--o{ ebook_holds : "waits"
    users ||--o{ notifications : "receives"
    users ||--o| notification_preferences : "prefers"
    books ||--o{ copies : "has"
    books ||--o{ reservations : "queued_for"
    copies ||--o{ loans : "lent_in"
    copies ||--o{ transfer_requests : "moved_by"
    loans ||--o| fines : "generates"
    partner_libraries ||--o{ ill_requests : "supplies"
    partner_libraries ||--o{ ebooks : "shares"
    partner_libraries ||--o{ partner_sync_logs : "logs"
    ebooks ||--o{ ebook_loans : "licenses"
    ebooks ||--o{ ebook_holds : "queues"
```

### 5.2 CSDL Thư viện Đối tác Độc lập (`partner_library.db` / `PARTNER_DATABASE_URL`)

| Bảng | Vai trò |
| :--- | :--- |
| `partner_catalog_books` | Danh mục sách mô phỏng của `ABC` & `KTH` (14 đầu sách seeded), tự trừ/hoàn `available_copies` khi đặt/từ chối/gửi trả ILL. |
| `partner_orders` | Sổ cái đơn mượn liên thư viện đồng bộ qua `external_ref` (`ILL-{id}`). |

---

## 6. Sơ đồ Trạng thái Nghiệp vụ Cốt lõi

### 6.1 Máy Trạng thái Bản sách Vật lý (`CopyStatus`)

```mermaid
stateDiagram-v2
    [*] --> AVAILABLE : Nhập kho (addBook)
    AVAILABLE --> HELD : Đặt giữ chỗ tại chi nhánh
    AVAILABLE --> ON_LOAN : Checkout tại quầy (2 bước)
    AVAILABLE --> IN_TRANSIT : Điều chuyển sang chi nhánh khác
    AVAILABLE --> LOST : Kiểm kê báo thất lạc
    HELD --> ON_LOAN : Người giữ đến nhận
    HELD --> AVAILABLE : Hết hạn 3 ngày / Hủy giữ chỗ
    ON_LOAN --> AVAILABLE : Trả tại chi nhánh gốc (không ai chờ)
    ON_LOAN --> HELD : Trả sách & có người chờ tại chi nhánh trả
    ON_LOAN --> IN_TRANSIT : Trả khác chi nhánh (chuyển về gốc)
    IN_TRANSIT --> AVAILABLE : Xác nhận đã nhận / Giữ lại chi nhánh trả
    IN_TRANSIT --> HELD : Nhận sách cho lệnh giữ chỗ
```

### 6.2 Máy Trạng thái E-book Lab 2 & Hàng đợi 24h (`EbookLoan` / `EbookHold`)

```mermaid
stateDiagram-v2
    [*] --> AVAILABLE : available_licenses > 0
    AVAILABLE --> ACTIVE : Mượn atomic (SV 7d / GV 14d, 24/7)
    ACTIVE --> ACTIVE : Gia hạn (SV 1 lần / GV 2 lần, không có người chờ)
    ACTIVE --> RETURNED : Bạn đọc trả sớm
    ACTIVE --> EXPIRED : Tự động thu hồi khi đến hạn 24/7
    RETURNED --> READY_24H : Có người đầu hàng đợi FIFO
    EXPIRED --> READY_24H : Có người đầu hàng đợi FIFO
    RETURNED --> AVAILABLE : Hàng đợi rỗng
    READY_24H --> ACTIVE : Người đầu xác nhận trong 24h
    READY_24H --> READY_24H : Quá 24h -> chuyển người kế tiếp
    READY_24H --> AVAILABLE : Hết hàng đợi
```

---

## 7. Kiến trúc Triển khai Azure Cloud qua Git (CI/CD)

```mermaid
flowchart LR
    DEV["Developer / AI"] -->|"git push main"| GH["GitHub Repository"]
    GH --> CI["ci.yml<br/>pytest backend/tests<br/>npm run build (frontend)"]
    GH --> DEP["azure-deploy.yml<br/>Test + Build React dist<br/>Đóng gói release bundle"]
    DEP -->|"azure/webapps-deploy@v3<br/>(Publish Profile)"| APP["Azure App Service (Linux F1 Free)<br/>Startup: python run.py<br/>API /api/v1/* + React SPA"]
    APP --> HEALTH["Health Check:<br/>/health/live & /health/ready"]
    APP --> PG[("Azure PostgreSQL B1MS<br/>(Free 12 tháng + ai_readonly_role)")]
    APP -.->|"Khuyên dùng khi nâng cấp"| OPT["Azure Blob Storage | Entra ID OIDC<br/>Azure Comm Services | App Insights"]
```

---

## 8. Cấu trúc Thư mục Dự án

```text
LibrarySystem/
├── .github/workflows/
│   ├── ci.yml                  # CI: pytest backend/tests + frontend build
│   └── azure-deploy.yml        # CD: build bundle & deploy Azure App Service
├── backend/
│   ├── Dockerfile              # Multi-ready container (non-root appuser, HEALTHCHECK)
│   ├── requirements.txt        # fastapi, uvicorn, sqlalchemy, psycopg, pytest, httpx
│   ├── src/
│   │   ├── domain/             # Pure Python: entities, enums, rules, exceptions
│   │   ├── ports/              # Inbound & Outbound interfaces (0 framework imports)
│   │   ├── application/        # services.py facade + use_cases/ (10 modules)
│   │   ├── adapters/
│   │   │   ├── inbound/http/   # routers/api_v1.py, deps.py, schemas.py
│   │   │   └── outbound/       # persistence/ (models, views, ai_readonly), partner_db, auth, storage, ai, clock, cache
│   │   └── bootstrap/          # app.py (Composition Root + SPA serving), config.py, seed.py
│   └── tests/                  # test_architecture.py + domain unit + API integration tests
├── frontend/
│   ├── Dockerfile              # Multi-stage Node 20 build -> Nginx 1.27 Alpine
│   ├── nginx.conf              # Security headers + immutable assets + SPA fallback
│   ├── PRODUCT.md              # Product context (impeccable)
│   ├── DESIGN.md               # National Library Design System (impeccable)
│   ├── package.json            # React 18, TS, Vite 5, i18next, Recharts, Lucide
│   └── src/                    # App.tsx (13 routes), pages/, components/, context/, locales/
├── infra/
│   └── docker-compose.yml      # Full-stack local: pgvector PG16 + Redis 7 + Backend + Frontend
├── docs/                       # Tài liệu kiến trúc, CSDL, Azure deploy & báo cáo
│   ├── AZURE_CLOUD_DEPLOY.md   # Hướng dẫn chi tiết deploy Azure for Students Free
│   ├── ACCOUNTS.md             # Danh sách tài khoản mẫu (mật khẩu chỉ lưu trong docs)
│   ├── ADVANCED_SYSTEM_DESIGN.md
│   ├── AI_DEV_TASKS.md
│   ├── CODE_DEPENDENCY_GRAPH.md
│   ├── DATABASE_DESIGN.md
│   └── ...
├── .deployment                 # Cấu hình Oryx build cho Azure App Service
├── .env.example                # Mẫu biến môi trường 12-Factor App
├── .gitignore                  # Chặn .env, *.db, node_modules, dist, .codegraph, cache
├── requirements.txt            # Trỏ tới backend/requirements.txt cho Azure Oryx
├── run.py                      # Launcher hợp nhất (Local Dev & Azure Production)
└── README.md
```

---

## 9. Hướng dẫn Chạy Nhanh

### 9.1 Local bằng Python (1 lệnh duy nhất)
```bash
python run.py
```
`run.py` tự cài thư viện thiếu, tạo/seed `library_v2.db` + `partner_library.db`, build `frontend/dist` và khởi chạy tại:
- **Web App (React SPA):** `http://127.0.0.1:8000`
- **API Docs (Swagger/OpenAPI):** `http://127.0.0.1:8000/docs`
- **Health Check:** `http://127.0.0.1:8000/health/ready`

Các cờ tùy chọn:
- `python run.py --vite` — Chạy kèm Vite HMR tại `http://127.0.0.1:5173`.
- `python run.py --test` — Chạy toàn bộ `pytest backend/tests -v`.
- `python run.py --no-browser` — Không tự mở trình duyệt.

### 9.2 Chạy Full-Stack bằng Docker Compose (PostgreSQL + `pgvector` + Redis)
```bash
docker compose -f infra/docker-compose.yml up --build
```

### 9.3 Triển khai lên Azure Cloud (Gói Sinh viên Free `F1` + PostgreSQL `B1MS`)
Xem hướng dẫn từng bước đầy đủ (tạo App Service, PostgreSQL, thiết lập `Environment variables`, `ai_readonly_role` PoLP, nối GitHub Actions `azure-deploy.yml` bằng Publish Profile và kiểm tra `/health/ready`) tại:

👉 **[docs/AZURE_CLOUD_DEPLOY.md](docs/AZURE_CLOUD_DEPLOY.md)**

---

## 10. Bản đồ Tài liệu (`docs/`)

| Tài liệu | Nội dung chính |
| :--- | :--- |
| [docs/AZURE_CLOUD_DEPLOY.md](docs/AZURE_CLOUD_DEPLOY.md) | Hướng dẫn đẩy `LibrarySystem v2.0` lên **Azure for Students Free** qua GitHub Actions |
| [docs/ACCOUNTS.md](docs/ACCOUNTS.md) | Danh sách 14 tài khoản mẫu (`SV01–SV05`, `GV01–GV03`, `TT10/03/NB`, `KHO01`, `KT01`, `ADMIN`) |
| [docs/CODE_DEPENDENCY_GRAPH.md](docs/CODE_DEPENDENCY_GRAPH.md) | Phân tích đồ thị phụ thuộc AST & quy tắc Hexagonal (`codegraph`) |
| [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md) | Đặc tả chi tiết schema CSDL, khóa, index, view & PoLP |
| [docs/ADVANCED_SYSTEM_DESIGN.md](docs/ADVANCED_SYSTEM_DESIGN.md) | Thiết kế kiến trúc nâng cao v2.0 & ý tưởng mở rộng |
| [docs/AI_DEV_TASKS.md](docs/AI_DEV_TASKS.md) | Danh sách task `T0.1 → T10.7` và mẫu prompt giao việc cho AI |
| [frontend/DESIGN.md](frontend/DESIGN.md) & [frontend/PRODUCT.md](frontend/PRODUCT.md) | Ngữ cảnh sản phẩm & Design System Thư viện Quốc gia (`impeccable`) |
| [docs/EVOLUTION_AND_MAINTENANCE.md](docs/EVOLUTION_AND_MAINTENANCE.md) | Kế hoạch bảo trì & tiến hóa hệ thống (Lab Stage 05) |
| [docs/LAB_STAGE_06_REPORT.md](docs/LAB_STAGE_06_REPORT.md) | Báo cáo tổng hợp đồ án Lab Stage 06 |
