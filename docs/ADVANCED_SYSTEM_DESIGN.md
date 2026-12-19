# Thiết kế Hệ thống Nâng cao (Advanced System Design) — LibrarySystem v2.0

> **Nhóm Bốn Cuốn Sách** — Bản thiết kế định hướng chuyển đổi từ MVP 3-Layer Monolith lên **Hexagonal Architecture (Ports & Adapters)**, **React + FastAPI**, **Chuẩn Thư viện Quốc gia (`pbakaus/impeccable`)**, **OAuth2/OIDC**, **Tài nguyên số & E-book**, **Tìm kiếm ngữ nghĩa & Trợ lý đọc AI (Least Privilege)** và **Sẵn sàng Deploy lên Azure Cloud qua Git**.  
> **Lưu ý:** Tài liệu này là **bản thiết kế ý tưởng & đặc tả kỹ thuật** (không sửa mã nguồn hiện tại). Danh sách task thực thi chi tiết để giao cho AI coding agent xem tại [docs/AI_DEV_TASKS.md](AI_DEV_TASKS.md).

---

## 0. Quy ước bắt buộc khi làm việc tiếp với CodeGraph (`colbymchenry/codegraph`)

> **Ghi chú quan trọng cho Dev tải repo về làm bằng AI:**  
> Repo này đã thiết kế sẵn luồng phân tích phụ thuộc bằng **[colbymchenry/codegraph](https://github.com/colbymchenry/codegraph)** (xem [CODE_DEPENDENCY_GRAPH.md](CODE_DEPENDENCY_GRAPH.md)). Trước và sau mỗi task sửa/tách kiến trúc, **luôn chạy CodeGraph** để AI hiểu đúng cấu trúc thật thay vì đọc mù toàn bộ repo:

```bash
# Cài đặt (nếu máy chưa có)
# Windows PowerShell:
irm https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.ps1 | iex
# Hoặc npm:
npm i -g @colbymchenry/codegraph

# Khởi tạo / cập nhật chỉ mục đồ thị phụ thuộc
codegraph init -y .        # Lần đầu sau git clone
codegraph sync .           # Sau mỗi lần AI sửa code

# Kiểm tra kiến trúc trước khi mở PR / push
codegraph status .         # Thống kê nodes, edges, files
codegraph cycles .         # PHẢI trả về [OK] No circular imports found (exit 0)
codegraph impact <symbol>  # Đánh giá phạm vi ảnh hưởng trước khi sửa service/port
codegraph affected <files> # Tìm các file test bị ảnh hưởng
```

**Lợi ích khi dùng CodeGraph với Hexagonal:**
- Đảm bảo **Domain Core (`domain/`) không import bất kỳ framework/adapter nào** (FastAPI, SQLAlchemy, Azure SDK, OpenAI/Gemini SDK).
- Kiểm chứng `codegraph cycles .` luôn bằng **0** khi tách dần các file từ `app/services/` sang `domain/` + `ports/` + `adapters/`.

```mermaid
flowchart LR
    INIT["codegraph init / sync"] --> IMPACT["codegraph impact & affected"]
    IMPACT --> CODE["DEV / AI sửa code<br/>theo đúng biên giới Hexagonal"]
    CODE --> GATE{"Kiểm tra cổng kiến trúc<br/>codegraph cycles == 0?<br/>import-linter pass?"}
    GATE -->|"Fail (Vi phạm / Vòng lặp)"| CODE
    GATE -->|"Pass"| PR["Mở PR / GitHub Actions CI"]
```

---

## 1. Kiến trúc Hexagonal (Ports & Adapters) — Ready for Azure Cloud

### 1.1 Sơ đồ Kiến trúc Hexagonal tổng thể (Dependency Inversion)

> **Quy tắc mũi tên phụ thuộc:** Mọi adapter (`inbound` lẫn `outbound`) đều **phụ thuộc ngược vào `ports/` và `core/`** — lõi `domain/` tuyệt đối không import FastAPI, SQLAlchemy, Azure SDK hay LLM SDK.

```mermaid
flowchart TB
    subgraph DRIVING["Driving Adapters (Inbound - Đầu vào)"]
        WEB["React SPA (TypeScript + Vite + i18n EN/VI)<br/>Phong cách Thư viện Quốc gia (impeccable)"]
        PWA["Mobile Web / PWA<br/>Camera Barcode Scanner & Phiếu mượn số"]
        REST["FastAPI Inbound Routers (/api/v1/*)<br/>OpenAPI + ProblemDetails + Accept-Language"]
        CRON["Scheduler / Worker Adapter<br/>expire_holds | ebook_reclaim | partner_sync | forecast"]
    end

    subgraph CORE["HEXAGON — Application & Domain Core (Pure Python, Zero Framework)"]
        IN_PORTS["Inbound Ports (Use Case Interfaces)<br/>AuthUseCase | CatalogUseCase | CirculationUseCase<br/>ReservationUseCase | EbookUseCase | ILLUseCase<br/>NotificationUseCase | AnalyticsUseCase | AIAssistantUseCase"]
        APP_SVC["Application Services (Orchestration)<br/>Transaction Boundary | Policy Guard | RBAC/ABAC Check"]
        DOMAIN["Domain Entities & Business Rules<br/>Book | Copy | Loan | Reservation | Fine | Ebook | License<br/>FineCalculator | HoldQueuePolicy | DueDateRule | CopyStateMachine"]
        OUT_PORTS["Outbound Ports (abc.ABC / typing.Protocol)<br/>BookRepoPort | CopyRepoPort | LoanRepoPort | UserRepoPort<br/>PolicyRepoPort | HolidayRepoPort | AuditLogPort | ClockPort<br/>AuthProviderPort | NotificationPort | ObjectStoragePort<br/>VectorSearchPort | LLMProviderPort | PartnerLibraryPort | RateLimiterPort"]
    end

    subgraph DRIVEN["Driven Adapters (Outbound - Implement Outbound Ports)"]
        PG["SQLAlchemy Adapter<br/>PostgreSQL (Azure) / SQLite (Local Dev)"]
        REDIS["Redis Adapter<br/>Rate Limiter | Cache | Token Quota"]
        OIDC["OAuth2 / OIDC Adapter<br/>Microsoft Entra ID / Google / University SSO"]
        NOTIFY["Notification Adapters<br/>Azure Email/SMTP | SMS Gateway | In-App/Web Push"]
        BLOB["Object Storage Adapter<br/>Azure Blob Storage (E-book DRM/PDF, Cover Images)"]
        SEARCH["Search & AI Adapters<br/>pgvector / Azure AI Search + Scoped LLM API"]
        ABC_API["External Partner Adapter<br/>ĐH ABC HTTP Client + Circuit Breaker"]
    end

    WEB & PWA --> REST
    REST & CRON --> IN_PORTS
    IN_PORTS --> APP_SVC --> DOMAIN
    APP_SVC --> OUT_PORTS
    PG & REDIS & OIDC & NOTIFY & BLOB & SEARCH & ABC_API -.->|"implements"| OUT_PORTS
```

### 1.2 Cấu trúc thư mục đích (Backend + Frontend tách bạch)

```text
LibrarySystem/
├── backend/
│   ├── src/
│   │   ├── domain/                    # Thuần Python (KHÔNG import FastAPI/SQLAlchemy/SDK)
│   │   │   ├── entities/              # Book, Copy, Loan, Reservation, Fine, Ebook, User, ILLRequest
│   │   │   ├── enums.py               # StrEnum: Role, CopyStatus, HoldStatus, ILLStatus, PointType
│   │   │   ├── rules/                 # FineCalculator, HoldQueuePolicy, CopyStateMachine, EbookLicenseRule
│   │   │   └── exceptions.py          # DomainError (error_code chuẩn i18n)
│   │   ├── ports/                     # Giao diện trừu tượng (Protocol / ABC)
│   │   │   ├── inbound/               # Use-case contracts
│   │   │   └── outbound/              # Repo, Clock, Auth, Notification, Storage, Search, LLM, Partner, Cache
│   │   ├── application/               # Use cases điều phối Domain + Outbound Ports
│   │   │   └── use_cases/             # checkout, return_book, reserve, renew, ebook_borrow, ai_assist, ...
│   │   ├── adapters/
│   │   │   ├── inbound/
│   │   │   │   ├── http/              # FastAPI REST API /api/v1/* + Pydantic schemas + Auth middleware
│   │   │   │   └── jobs/              # APScheduler / Azure Functions timer adapters
│   │   │   └── outbound/
│   │   │       ├── persistence/       # SQLAlchemy 2.x + Alembic migrations (SQLite / PostgreSQL)
│   │   │       ├── auth/              # OAuth2/OIDC (Entra ID / Google) + Local Dev Fallback
│   │   │       ├── cache/             # Redis Rate Limiter & Lock (in-memory adapter cho dev/test)
│   │   │       ├── notifications/     # Email (ACS/SMTP), SMS (Twilio/ACS), In-App DB
│   │   │       ├── storage/           # Azure Blob Storage (local filesystem adapter cho dev)
│   │   │       ├── ai/                # Semantic Embedding + Scoped LLM Assistant (Least Privilege)
│   │   │       ├── partner/           # ABC University HTTP Adapter + Circuit Breaker
│   │   │       └── clock/             # SystemClock (UTC+7) & MockClock (test)
│   │   └── bootstrap/                 # Composition Root (Dependency Injection container, FastAPI app)
│   ├── alembic/                       # Quản lý phiên bản schema CSDL
│   ├── tests/
│   │   ├── unit/                      # Test Domain thuần (không cần DB/HTTP)
│   │   ├── contract/                  # Contract test cho Ports & Adapters
│   │   └── integration/               # Test API end-to-end với SQLite/Postgres
│   ├── Dockerfile
│   └── pyproject.toml                 # (hoặc requirements.txt tách prod/dev)
├── frontend/
│   ├── PRODUCT.md                     # Ngữ cảnh sản phẩm cho impeccable
│   ├── DESIGN.md                      # Design system Thư viện Quốc gia (sinh qua impeccable)
│   ├── src/
│   │   ├── app/                       # Router, AuthProvider (OIDC PKCE), i18n Provider (EN/VI)
│   │   ├── components/                # Design System primitives (Button, Table, Modal, Badge, EmptyState)
│   │   ├── features/
│   │   │   ├── auth/                  # Trang đăng nhập SSO / mã trường, đổi MK, khóa tạm, Help Guide
│   │   │   ├── catalog/               # Tìm kiếm hybrid (từ khóa + ngữ nghĩa), chi tiết sách, giữ chỗ
│   │   │   ├── ebooks/                # Kho sách điện tử, số license live, trình đọc trực tuyến, hàng đợi 24h
│   │   │   ├── reader/                # My Loans, phiếu mượn số, thông báo, thẻ QR
│   │   │   ├── scanner/               # Quét mã vạch bằng camera điện thoại (PWA)
│   │   │   ├── desk/                  # Quầy mượn/trả thủ thư, điều chuyển A↔B, nhập bù biên bản
│   │   │   ├── analytics/             # Dashboard phân tích & dự báo nhu cầu (Recharts)
│   │   │   ├── assistant/             # Trợ lý đọc AI (Least Privilege, trích dẫn nguồn)
│   │   │   └── admin/                 # Chính sách, lịch nghỉ, đối tác, user, AuditLog
│   │   ├── locales/
│   │   │   ├── vi.json                # Tiếng Việt chuẩn học thuật
│   │   │   └── en.json                # English
│   │   └── lib/                       # API client (auto-attach token + Accept-Language + refresh)
│   ├── public/                        # PWA manifest, Service Worker, icons
│   ├── Dockerfile
│   └── package.json
├── infra/
│   ├── azure/                         # Bicep / Terraform template cho Azure Cloud
│   └── docker-compose.yml             # Chạy full-stack local (backend + frontend + postgres + redis)
├── .github/workflows/                 # CI/CD: lint, codegraph cycles, pytest, build, Azure deploy
├── docs/
└── README.md
```

### 1.3 Bảng ánh xạ từ code hiện tại sang Hexagonal (Migration Map)

| Hiện tại (`app/`) | Đích trong Hexagonal (`backend/src/`) | Ghi chú |
| :--- | :--- | :--- |
| `app/services/fine_calculator.py` (`calculate`) | `domain/rules/fine_calculator.py` | Giữ thuần Python, tách khỏi DB |
| `app/services/borrow_service.py` | `application/use_cases/circulation/` | Chia nhỏ `checkout`, `return_book`, `renew_loan` |
| `app/services/reservation_service.py` | `domain/rules/hold_queue.py` + `application/use_cases/reservation/` | Tách thuật toán FIFO/CR-2 khỏi SQL |
| `app/services/ill_service.py` | `domain/rules/ill_state_machine.py` + `adapters/outbound/partner/` | Bổ sung Circuit Breaker |
| `app/services/auth_service.py` | `ports/outbound/auth_port.py` + `adapters/outbound/auth/` | Hỗ trợ OAuth2/OIDC + Redis lockout |
| `app/models/*.py` | `adapters/outbound/persistence/models/` | Thêm Alembic migration & `pgvector` |
| `app/clock.py` | `ports/outbound/clock_port.py` + `adapters/outbound/clock/` | Tiêm qua DI thay vì biến global |
| `app/routers/*.py` | `adapters/inbound/http/` | Trả JSON REST `/api/v1/*` chuẩn OpenAPI |
| `app/templates/*.html` | `frontend/src/features/` | Chuyển sang React + TypeScript + `impeccable` |

```mermaid
flowchart LR
    subgraph V1["v1.0 Hiện tại (app/)"]
        V1_T["app/templates/*.html"]
        V1_R["app/routers/*.py"]
        V1_S["app/services/*.py<br/>(Rules + Orchestration)"]
        V1_M["app/models/*.py"]
        V1_C["app/clock.py & config.py"]
    end

    subgraph V2["v2.0 Đích (Hexagonal)"]
        V2_FE["frontend/src/features/<br/>(React + impeccable + i18n)"]
        V2_IN["adapters/inbound/http/<br/>(REST /api/v1/*)"]
        V2_APP["application/use_cases/"]
        V2_DOM["domain/rules & entities"]
        V2_OUT["adapters/outbound/<br/>(persistence, auth, cache, ai, blob)"]
    end

    V1_T --> V2_FE
    V1_R --> V2_IN
    V1_S --> V2_APP & V2_DOM
    V1_M --> V2_OUT
    V1_C --> V2_OUT
```

---

## 2. Triển khai Azure Cloud qua Git (CI/CD Architecture)

```mermaid
flowchart TB
    subgraph CICD["Control & CI/CD Plane (GitHub)"]
        DEV["Dev / AI Agent"] -->|"git push / PR"| GH["GitHub Repository"]
        GH --> CI["GitHub Actions CI<br/>ruff | mypy | codegraph cycles == 0<br/>pytest | npm build | a11y audit"]
        CI -->|"Build & Push"| ACR["Azure Container Registry (ACR)"]
        CI -->|"OIDC Federated Deploy"| SWA["Azure Static Web Apps<br/>(React PWA + EN/VI)"]
    end

    subgraph AZ["Azure Cloud Runtime Plane (Managed Identity — Zero Hardcoded Secret)"]
        ACR --> ACA_BE["Azure Container Apps<br/>(FastAPI /api/v1/*)"]
        ACR --> ACA_WK["Azure Container Apps Job/Worker<br/>(Outbox | Reclaim | Sync | Forecast)"]
        KV["Azure Key Vault<br/>(OIDC | LLM Keys | Secrets)"]
        PG[("PostgreSQL Flexible Server<br/>+ pgvector + AI Read-Only Views")]
        RED[("Azure Cache for Redis<br/>(Rate Limit | AI Quota | Locks)")]
        BLOB[("Azure Blob Storage<br/>(Private E-books / Covers)")]
        ACS["Azure Communication Services<br/>(Email & SMS)"]
        AIAPI["Azure OpenAI / Gemini API<br/>(Scoped Key, PoLP)"]
        MON["Azure Monitor & App Insights<br/>(OpenTelemetry Logs/Traces/Alerts)"]
    end

    SWA -->|"HTTPS + Access Token"| ACA_BE
    ACA_BE & ACA_WK --> PG & RED & BLOB & KV & MON
    ACA_BE --> AIAPI
    ACA_WK --> ACS
```

**Nguyên tắc Ready-to-Deploy Azure:**
- Dùng **OIDC Federated Credentials** giữa GitHub Actions và Azure (không lưu secret dài hạn trong GitHub).
- Dùng **Managed Identity** để `Azure Container Apps` đọc `Key Vault`, `Blob Storage`, `PostgreSQL` không cần mật khẩu cứng.
- Có `GET /health/live` (liveness) và `GET /health/ready` (kiểm tra PostgreSQL + Redis).
- Không chạy `Base.metadata.create_all()` ở production — bắt buộc chạy **`alembic upgrade head`** trong pipeline deploy.

---

## 3. Hệ thống Giao diện Chuẩn Thư viện Quốc gia với `pbakaus/impeccable`

Dự án sử dụng **[pbakaus/impeccable](https://github.com/pbakaus/impeccable)** làm khung kiểm soát chất lượng thiết kế UI/UX cho toàn bộ dự án React + TypeScript nhằm tránh giao diện "AI slop" đại trà (gradient tím sáo rỗng, card lồng card rối mắt, độ tương phản thấp).

### 3.1 Định hướng thẩm mỹ: **National Library Aesthetic** (Phong cách Thư viện Quốc gia)
- **Mode của Impeccable:** *Read & Operate* — ưu tiên độ rõ ràng, dễ đọc dài giờ, trang nghiêm, trật tự, tốc độ thao tác nhanh thay vì hiệu ứng lòe loẹt.
- **Bảng màu gợi ý (Editorial & Heritage):**
  - Nền giấy ngà ấm / trắng dịu: `#FAF8F4` (surface chính), `#FFFFFF` (panel/bảng).
  - Mực chính độ tương phản cao (WCAG AA/AAA): `#1B2430` (Ink Navy).
  - Màu thương hiệu chính: `#1B3B5F` (Oxford / Royal Library Blue).
  - Màu nhấn di sản (dùng tiết chế cho huy hiệu, viền nhấn, active tab): `#9E7B3B` (Archival Brass / Gold).
  - Màu ngữ nghĩa trạng thái bản sách (`AVAILABLE` `#1F6F4A`, `HELD` `#1D4ED8`, `ON_LOAN` `#B45309`, `IN_TRANSIT` `#6D28D9`, `LOST` `#B91C1C`).
- **Typography hỗ trợ dấu tiếng Việt hoàn hảo:**
  - Tiêu đề trang trọng (Editorial Serif): `Newsreader` hoặc `Merriweather` / `Lora` (có subset `vietnamese`).
  - Nội dung & bảng biểu (Clean Sans-Serif): `Inter` hoặc `Be Vietnam Pro` (tối ưu riêng cho dấu tiếng Việt).
  - Mã vạch, ISBN, mã SV/GV: `JetBrains Mono` (tabular numbers để các cột số thẳng hàng).
- **Layout & Density:**
  - Thanh tìm kiếm trung tâm như cổng tra cứu OPAC của Thư viện Quốc gia (hỗ trợ cả tìm từ khóa, ISBN và hỏi AI ngữ nghĩa).
  - Lưới rộng thoáng, phân cách bằng đường kẻ mảnh `1px` (`#E5E0D5`) thay vì đổ bóng dày.
  - Đầy đủ chế độ sáng/tối dịu mắt (Light Paper / Evening Reading) và hỗ trợ Responsive cho điện thoại khi quét mã vạch.

### 3.2 Quy trình & Kiến trúc Frontend áp dụng `impeccable`

```mermaid
flowchart LR
    subgraph TOKENS["Design System (National Library)"]
        T1["Palette: #FAF8F4 / #1B3B5F / #9E7B3B"]
        T2["Fonts: Newsreader / Be Vietnam Pro / JetBrains Mono"]
        T3["i18n: vi.json & en.json (react-i18next)"]
    end

    subgraph WORKFLOW["Impeccable Workflow"]
        W1["/init & /document<br/>PRODUCT.md + DESIGN.md"] --> W2["/extract<br/>CSS Variables & Primitives"]
        W2 --> W3["/shape & /typeset & /layout<br/>Feature Screens"]
        W3 --> W4["/critique & /audit<br/>WCAG 2.1 AA"]
        W4 --> W5["/harden & /adapt & /polish<br/>i18n overflow & Mobile"]
    end

    subgraph FEATURES["React Feature Modules (frontend/src/features/)"]
        F1["auth | catalog | ebooks | reader"]
        F2["scanner | desk | analytics | assistant | admin"]
    end

    TOKENS --> WORKFLOW --> FEATURES
```

```bash
# Cài đặt impeccable vào workspace
npx impeccable install
```
| Giai đoạn | Lệnh `impeccable` | Mục đích áp dụng |
| :--- | :--- | :--- |
| Khởi tạo ngữ cảnh | `/init`, `/document` | Sinh `frontend/PRODUCT.md` & `frontend/DESIGN.md` (chuẩn Thư viện Quốc gia) |
| Thiết kế màn hình | `/shape` | Lên bố cục UX cho OPAC, Quầy Thủ thư, Trình đọc E-book, Dashboard phân tích |
| Tinh chỉnh thị giác | `/typeset`, `/layout`, `/colorize`, `/distill`, `/quieter` | Chuẩn hóa font tiếng Việt, nhịp khoảng trắng, bảng biểu tối giản |
| Rà soát chất lượng | `/critique`, `/audit` | Chấm điểm UX, kiểm tra accessibility WCAG 2.1 AA, tương phản, responsive |
| Trước khi release | `/harden`, `/adapt`, `/optimize`, `/polish` | Xử lý text tràn khi đổi Anh–Việt (i18n), empty states, loading skeletons, tốc độ tải |
| Tạo design tokens | `/extract` | Rút CSS variables & component chuẩn dùng chung toàn bộ React app |
| Chỉnh trực tiếp | `/live` | So sánh biến thể UI ngay trên trình duyệt Vite dev server |

---

## 4. Chuẩn hóa Phạm vi Đăng nhập Ready-to-Use & OAuth2 / OIDC

### 4.1 Luồng đăng nhập chuẩn doanh nghiệp (OAuth2 / OIDC + PKCE)
```mermaid
sequenceDiagram
    actor U as Bạn đọc / Nhân sự
    participant FE as React SPA
    participant IDP as Microsoft Entra ID / Google / SSO Trường
    participant API as FastAPI Auth Adapter
    participant DB as PostgreSQL + Redis

    U->>FE: Bấm "Đăng nhập bằng tài khoản trường (SSO)"
    FE->>IDP: Authorization Code Request + PKCE (code_challenge, state, nonce)
    IDP-->>FE: Redirect về /auth/callback?code=...&state=...
    FE->>API: POST /api/v1/auth/oidc/callback (code, code_verifier, state)
    API->>IDP: Đổi authorization_code lấy id_token + access_token
    API->>API: Xác minh chữ ký JWKS, iss, aud, exp, nonce, domain trường (@school.edu.vn)
    API->>DB: Map claim -> User nội bộ & role/branch_code (không tự cấp quyền cao)
    API-->>FE: Set HttpOnly Secure SameSite=Lax Refresh Cookie + short-lived Access Token (15m)
```

### 4.2 Ma trận phạm vi & kiểm soát truy cập (AuthN / AuthZ Matrix)

```mermaid
flowchart TD
    REQ["HTTP Request"] --> PUB{"Route public?<br/>(/health/*, /login, /help, /api/v1/auth/*)"}
    PUB -->|"Có"| ALLOW_PUB["Cho phép (Rate Limit)"]
    PUB -->|"Không"| MODE{"AUTH_MODE"}
    MODE -->|"oidc (Production)"| OIDC_V["Verify Access Token + Refresh Cookie"]
    MODE -->|"local (Dev/Test)"| LOC_V["Verify Session/Token + Redis Lockout (5 sai -> 429)"]
    OIDC_V & LOC_V -->|"Invalid"| E401["401 Unauthorized"]
    OIDC_V & LOC_V -->|"Valid"| CSRF{"Method ghi dữ liệu?<br/>(POST/PUT/PATCH/DELETE)"}
    CSRF -->|"Thiếu/Sai CSRF"| E403C["403 Forbidden (CSRF)"]
    CSRF -->|"Hợp lệ / GET"| RBAC{"Kiểm tra RBAC + ABAC"}
    RBAC -->|"STUDENT/LECTURER"| IDOR["user_id == current_user.id"]
    RBAC -->|"LIBRARIAN"| BR["resource.branch_code == current_user.branch_code"]
    RBAC -->|"INVENTORY/ACCOUNTANT"| SCOPE["Đúng domain nghiệp vụ (Kho / Phạt)"]
    RBAC -->|"ADMIN"| ADM["Toàn quyền + AuditLog"]
    IDOR & BR & SCOPE & ADM -->|"Đạt"| UC["Thực thi Application Use Case"]
    IDOR & BR & SCOPE & ADM -->|"Vi phạm"| E403["403 Forbidden + AuditLog"]
```

- **Public (chưa đăng nhập):** `/health/live`, `/health/ready`, `/login`, `/help` (Help Guide), `/api/v1/auth/*` (callback/refresh).
- **Authenticated (bắt buộc đăng nhập):** Mọi route còn lại (`/books`, `/ebooks`, `/my-loans`, `/branches`, `/scanner`, `/assistant`...).
- **Role-Based + Branch-Scoped (RBAC + ABAC):**
  - `STUDENT` / `LECTURER`: Chỉ xem/sửa dữ liệu **của chính mình** (chống IDOR bằng `user_id == current_user.id`).
  - `LIBRARIAN`: Mọi thao tác checkout, trả sách, thu phạt, điều chuyển, nhập sách, xử lý ILL đều kiểm tra `resource.branch_code == current_user.branch_code` (khắc phục luôn lỗi `COR-4` đã ghi nhận ở Stage 05).
  - `INVENTORY` / `ACCOUNTANT`: Đọc/ghi đúng phạm vi nghiệp vụ (Kho không sửa chính sách; Kế toán không thao tác kho).
  - `ADMIN`: Toàn quyền cấu hình `Policy`, `Holiday`, `PartnerLibrary`, quản lý `User` & xem `AuditLog`.
- **Chế độ Dual-Auth an toàn:**
  - `AUTH_MODE=oidc`: Bắt buộc SSO trường qua OAuth2/OIDC trên Cloud/Production.
  - `AUTH_MODE=local`: Chỉ bật cho phát triển/kiểm thử nội bộ (`seed.py` accounts), dùng **Redis** cho khóa brute-force (thay dict RAM) + Refresh Token Rotation + Revocation list + CSRF Double-Submit/Header token cho mọi request thay đổi dữ liệu.
- **Ép cấu hình Production:** Khởi động fail-fast nếu `APP_ENV=production` mà thiếu `SECRET_KEY`, `OIDC_CLIENT_ID`, `OIDC_ISSUER`, `DATABASE_URL` hoặc để `COOKIE_SECURE=false`.

---

## 5. Hệ thống Thông báo Đa kênh (Email, SMS & Tài khoản trường)

```mermaid
flowchart LR
    UC["Use Case<br/>(Checkout / Return / Hold / E-book / ILL)"] -->|"Cùng 1 DB Transaction"| OUTBOX[("notification_outbox<br/>(Outbox Pattern)")]
    OUTBOX -->|"Poll / Trigger"| WK["Notification Relay Worker<br/>(Exponential Backoff + DLQ)"]
    WK --> PREF[("notification_preferences<br/>& locale (vi/en)")]
    PREF --> C1["InAppNotificationAdapter<br/>(DB notifications + Web Push)"]
    PREF --> C2["EmailAdapter<br/>(Azure Comm Services / SMTP)"]
    PREF --> C3["SMSAdapter<br/>(Twilio / ACS / Mock Dev)"]
    WK -.->|"Vượt số lần retry"| DLQ[("Dead-Letter Queue<br/>+ Alert Admin")]
```

- **Kiến trúc Event-Driven (Outbound `NotificationPort`):** Use case phát sự kiện miền (`DomainEvent`: `HoldReadyEvent`, `HoldExpiringSoonEvent`, `LoanDueSoonEvent`, `LoanOverdueEvent`, `FineCreatedEvent`, `TransferArrivedEvent`, `EbookTurnArrivedEvent`, `ILLStatusChangedEvent`, `SecurityLoginAlertEvent`).
- **3 kênh gửi song song qua Adapters:**
  1. **Tài khoản trường (In-App Notification Center + Web Push):** Bảng `notifications` (`user_id`, `channel`, `title_i18n_key`, `payload_json`, `is_read`, `created_at`), badge chưa đọc realtime trên header.
  2. **Email:** Azure Communication Services Email hoặc SMTP (mẫu HTML song ngữ Anh–Việt chuẩn Thư viện Quốc gia).
  3. **SMS:** Twilio / Azure SMS / Brandname VN (có `MockSMSAdapter` ghi log khi chạy dev để không tốn phí).
- **Tùy chọn người dùng & độ tin cậy:** Bảng `notification_preferences` cho phép bật/tắt từng kênh (nhắc hạn trả trước 3 ngày, sách giữ sắp hết hạn trước 24h); hỗ trợ **Outbox Pattern + Retry exponential backoff + Dead-letter queue** để lỗi gửi SMS/Email không bao giờ làm rollback giao dịch mượn/trả sách.

---

## 6. Trải nghiệm Di động (PWA) & Quét Mã vạch bằng Camera Điện thoại

```mermaid
flowchart TB
    PWA["PWA (manifest.json + Service Worker)"] --> CAM["Camera Scanner<br/>(@zxing/browser / html5-qrcode / BarcodeDetector)"]
    CAM --> ROLE{"Vai trò người dùng"}
    ROLE -->|"Bạn đọc"| R1["Quét mã sách trên kệ<br/>-> Trạng thái, chi nhánh khác,<br/>Đặt giữ chỗ / Hỏi AI"]
    ROLE -->|"Thủ thư"| L1["Quét QR động bạn đọc (60s HMAC/TOTP)<br/>+ Quét mã vạch sách"]
    L1 --> NET{"Có kết nối mạng?"}
    NET -->|"Online"| API["POST /api/v1/desk/*<br/>(Checkout / Return / Inventory)"]
    NET -->|"Offline (T10.3)"| IDB[("IndexedDB Queue<br/>(Biên bản giấy + sync tự động)")]
    API --> FB["Phản hồi rung / âm thanh"]
```

- **Progressive Web App (PWA):** `manifest.json`, biểu tượng ứng dụng, cài đặt thẳng lên màn hình chính iOS/Android không cần App Store riêng.
- **Quét mã vạch / QR bằng camera điện thoại:**
  - Dùng thư viện web chuẩn (`@zxing/browser` hoặc `html5-qrcode`, có fallback Native `BarcodeDetector API`).
  - **2 luồng sử dụng thực tế:**
    - *Bạn đọc:* Quét mã vạch sách trên kệ → xem ngay trạng thái bản sách, vị trí kệ, chi nhánh còn bản khác, nút **Đặt giữ chỗ** / **Hỏi trợ lý AI**.
    - *Thủ thư:* Quét liên tục mã thẻ SV/GV + mã vạch sách để **Checkout / Trả sách / Kiểm kê** trực tiếp trên điện thoại hoặc máy tính bảng khi đi quanh kho sách (hỗ trợ rung/âm thanh phản hồi khi quét đúng/sai).
- **Phiếu mượn điện tử & Thẻ bạn đọc số:** Hiển thị lịch sử mượn, hạn trả đếm ngược, biên lai trả sách số và mã QR định danh bạn đọc tại quầy (mã QR có chữ ký + xoay vòng mỗi 60 giây chống chụp màn hình mượn hộ).

---

## 7. Tài nguyên Số & Sách Điện tử (Digital Resources & E-books — Chuẩn Lab 2)

Tích hợp đầy đủ quy tắc chính thức **Lab 2** từ [Bốn cuốn sách(2).docx](Bốn%20cuốn%20sách(2).docx):

| Quy tắc | Sinh viên | Giảng viên |
| :--- | :--- | :--- |
| Thời hạn mượn (tính giờ thực 24/7, không tính ngày lễ) | **7 ngày** (`dd/mm/yyyy hh:mm`) | **14 ngày** (`dd/mm/yyyy hh:mm`) |
| Số e-book mượn đồng thời | **3 cuốn** | **10 cuốn** |
| Gia hạn (chặn khi có người chờ) | **1 lần** (+7 ngày) | **2 lần** (+14 ngày/lần) |
| Phạt tiền / điểm trừ | Không có (hệ thống tự thu hồi) | Không có (hệ thống tự thu hồi) |
| Giữ license cho người đầu hàng đợi | **24 giờ** | **24 giờ** |

- **Đồng thời tuyệt đối:** Khi còn đúng `1` license và có `2` người bấm mượn cùng lúc → dùng **PostgreSQL row lock (`SELECT ... FOR UPDATE`) hoặc atomic update `WHERE available_licenses > 0`** để đảm bảo chỉ 1 người thành công.
- **Hàng đợi FIFO theo đầu e-book** (không tách chi nhánh, khác sách giấy vì không phải vận chuyển). Chặn tự xếp hàng nếu đang mượn chính e-book đó.
- **Tự động thu hồi 24/7:** Job nền thu hồi quyền đọc đúng giờ hết hạn và trao quyền 24 giờ cho người đầu hàng đợi; nếu quá 24 giờ không mượn thì chuyển sang người kế tiếp.
- **Lưu trữ an toàn:** File PDF/EPUB lưu trên **Azure Blob Storage** (private container), trình đọc web dùng **Signed URL ngắn hạn (5–15 phút)** + watermark mã bạn đọc (chống phát tán trái phép).
- **Đồng bộ thư viện đối tác ĐH ABC (mỗi 15 phút):** Nếu mất kết nối (Circuit Breaker mở) → chặn mượn mới e-book ĐH ABC với thông báo *"Tạm thời không thể mượn, vui lòng thử lại sau"*, **nhưng người đang mượn vẫn đọc tiếp bình thường**; khi kết nối lại mà lệch số license thì ghi `AuditLog` để Admin kiểm tra (không tự thu hồi quyền đang đọc).

### 7.1 Máy Trạng thái E-book & Hàng đợi 24 giờ (Lab 2)

```mermaid
stateDiagram-v2
    [*] --> AVAILABLE : Còn license (> 0)
    AVAILABLE --> LOANED : Mượn (SV 7d / GV 14d, 24/7)
    LOANED --> LOANED : Gia hạn (SV 1 lần / GV 2 lần, không có người chờ)
    LOANED --> RETURNED : Trả sớm hoặc hết hạn tự thu hồi 24/7
    RETURNED --> RESERVED_24H : Có người đầu hàng đợi FIFO
    RETURNED --> AVAILABLE : Hàng đợi rỗng
    RESERVED_24H --> LOANED : Người chờ xác nhận trong 24h
    RESERVED_24H --> RESERVED_24H : Quá 24h -> chuyển người kế tiếp
    RESERVED_24H --> AVAILABLE : Hết hàng đợi
```

### 7.2 Kiểm soát Đồng thời (1 License / 2 Người mượn)

```mermaid
sequenceDiagram
    actor U1 as Sinh viên A
    actor U2 as Sinh viên B
    participant API as EbookUseCase
    participant DB as PostgreSQL (Row Lock)

    par Đồng thời
        U1->>API: POST /api/v1/ebooks/{id}/borrow
        U2->>API: POST /api/v1/ebooks/{id}/borrow
    end
    API->>DB: UPDATE ebooks SET available_licenses = available_licenses - 1 WHERE id=? AND available_licenses > 0
    DB-->>API: Row count = 1 (Sinh viên A thắng)
    API-->>U1: 201 Created + Signed URL (5-15m)
    API->>DB: UPDATE ebooks ... WHERE id=? AND available_licenses > 0
    DB-->>API: Row count = 0 (Hết license)
    API-->>U2: 409 Conflict -> Gợi ý xếp hàng FIFO 24h
```

### 7.3 Đồng bộ ĐH ABC mỗi 15 phút & Circuit Breaker

```mermaid
flowchart TD
    SYNC["Timer Job (mỗi 15 phút)"] --> CALL["Gọi API ĐH ABC (Circuit Breaker)"]
    CALL -->|"Thành công"| DIFF{"Lệch số license?"}
    DIFF -->|"Không"| OK["Cập nhật available_licenses"]
    DIFF -->|"Có"| AUD["Ghi AuditLog cảnh báo Admin<br/>(KHÔNG tự thu hồi người đang đọc)"]
    CALL -->|"Lỗi / Timeout"| OPEN["Mở Circuit Breaker"]
    OPEN --> NEW["Chặn mượn mới e-book ĐH ABC<br/>(Tạm thời không thể mượn...)"]
    OPEN --> OLD["Người đang mượn VẪN ĐỌC bình thường"]
```

---

## 8. Bảng điều khiển Phân tích & Dự báo Nhu cầu (Analytics & Demand Forecasting)

```mermaid
flowchart LR
    SRC["Operational Data<br/>(loans, reservations, fines,<br/>ebook_loans, zero-result logs)"] --> AGG["Analytics Aggregator<br/>(Turnover | Peak Heatmap |<br/>Hot/Cold | E-book vs Paper)"]
    AGG --> FC["Forecast Adapter<br/>P1: WMA + Seasonal Index<br/>P2: Prophet / SARIMAX"]
    FC --> PRES["Prescriptive Engine<br/>(Đề xuất chuyển CNNB -> CN10<br/>hoặc mua thêm / mở license)"]
    AGG & PRES --> UI["React Dashboard (Recharts)<br/>Phân quyền Admin/Kho/Kế toán/TT"]
    UI --> EXP["Export PDF / CSV / Excel"]
```

- **Phân tích vận hành (Realtime & Historical):**
  - Tỷ lệ quay vòng sách (turnover rate) theo đầu sách, thể loại, chi nhánh (`CN10`, `CN03`, `CNNB`).
  - Bản đồ nhiệt (heatmap) khung giờ cao điểm tại quầy để bố trí nhân sự thủ thư.
  - Thống kê trả trễ, tiền phạt phát sinh vs đã thu, xu hướng đọc e-book vs sách giấy.
  - Phát hiện sách "ế" (không ai mượn > 12 tháng) và sách "nóng" (tỷ lệ giữ chỗ / số bản cao).
- **Dự báo nhu cầu (Demand Forecasting Adapter):**
  - Giai đoạn 1 (nhẹ, không cần GPU): **Weighted Moving Average + Seasonal Index** theo học kỳ/tuần thi (tháng 4–5, 11–12).
  - Giai đoạn 2 (nâng cao): **Prophet / SARIMAX** dự báo lượt mượn 4–8 tuần tới theo từng đầu sách/chuyên ngành.
  - **Gợi ý hành động tự động (Prescriptive):** *"Sách 'Cấu trúc dữ liệu' tại CN10 dự báo thiếu 6 bản trong kỳ thi tới → Đề xuất điều chuyển 3 bản dư từ CNNB sang CN10 hoặc mua bổ sung 3 bản / mở thêm 5 license e-book."*
- **Xuất báo cáo:** Xuất PDF/CSV/Excel cho Ban Giám hiệu, Kế toán và Quản lý kho (đúng phân quyền).

---

## 9. Tìm kiếm Ngữ nghĩa & Trợ lý Đọc AI với Đặc quyền Ít nhất (PoLP)

### 9.1 Tìm kiếm Ngữ nghĩa (Hybrid Search)

```mermaid
flowchart LR
    Q["Truy vấn người dùng<br/>(tự nhiên hoặc ISBN)"] --> KW["Keyword / BM25<br/>(cột *_norm có index)"]
    Q --> VEC["Embedding Model<br/>-> pgvector / Azure AI Search"]
    KW & VEC --> RRF["Reciprocal Rank Fusion (RRF)<br/>+ Lọc chi nhánh / định dạng"]
    RRF --> RES["Kết quả xếp hạng (< 1.5s)<br/>Sách giấy + E-book"]
```

- Kết hợp **Keyword/BM25** (giữ ưu điểm tìm chính xác ISBN & tiếng Việt không dấu `*_norm`) + **Vector Semantic Search** (`pgvector` trên PostgreSQL hoặc `Azure AI Search`).
- Hiểu ý định tự nhiên của người đọc: *"tìm sách học máy cho người mới bắt đầu có ví dụ Python"* → trả về các sách liên quan dù tiêu đề không khớp nguyên văn từ khóa.
- Hỗ trợ **Reciprocal Rank Fusion (RRF)** trộn điểm từ khóa + điểm vector và lọc kết quả theo chi nhánh / trạng thái / định dạng (sách giấy / e-book).

### 9.2 Trợ lý Đọc AI kéo API — Thiết kế **Đặc quyền Ít nhất (Principle of Least Privilege - PoLP)**

> **Yêu cầu cốt lõi của dự án:** Trợ lý đọc AI **chỉ có quyền đọc tối thiểu** để giải đáp người đọc (hướng dẫn sử dụng ở mức `README`/Help Guide, thông tin thư mục công khai, chính sách mượn công khai, và đoạn trích e-book mà chính người đọc đang có quyền truy cập). **TUYỆT ĐỐI KHÔNG** để AI tiếp cận dữ liệu nhạy cảm hoặc thực hiện thao tác ghi/thay đổi CSDL.

```mermaid
flowchart TB
    U["Người đọc (Đã đăng nhập)"] -->|"Câu hỏi"| GW["AI Gateway (FastAPI)<br/>Auth + Redis Token Quota +<br/>PII Redact + Prompt-Injection Guard"]

    subgraph ALLOW["ALLOW — Least Privilege (ai_readonly_role: SELECT ONLY)"]
        V1["v_public_books_catalog<br/>(title, author, ISBN, chi nhánh)"]
        V2["v_public_branches & v_public_policies"]
        V3[("public_knowledge_chunks<br/>(README, Help Guide, FAQ,<br/>chunks e-book user có quyền đọc)")]
    end

    subgraph DENY["DENY ALL — Bị chặn cứng ở DB & Tool Layer"]
        D1["users / password_hash / email / SĐT"]
        D2["loans / reservations / fines người khác"]
        D3["audit_logs / refresh_tokens / env / secrets"]
        D4["INSERT / UPDATE / DELETE / SQL tự do<br/>Function Calling ghi dữ liệu"]
    end

    GW -->|"Read-only Query"| ALLOW
    GW -.->|"PERMISSION DENIED"| DENY
    ALLOW -->|"Ngữ cảnh tối thiểu"| LLM["LLM API Adapter<br/>(Azure OpenAI / Gemini API — Key Vault)"]
    LLM -->|"Trả lời + [Nguồn: ...]"| FIL["Output Filter + Safe Metadata Log<br/>(role, latency, tokens, source_ids)"]
    FIL --> U
```

**Checklist bắt buộc cho Trợ lý Đọc AI (PoLP Hardening):**
1. **Không dùng chung kết nối DB quản trị:** Tạo riêng một DB role **`ai_readonly_role`** chỉ có quyền `SELECT` trên các **VIEW công khai** (`v_public_books_catalog`, `v_public_branches`, `v_public_policies`) và bảng vector `public_knowledge_chunks` (chứa nội dung `README.md`, `HELP_GUIDE`, FAQ công khai, mô tả sách).
2. **Không cho phép Function Calling ghi dữ liệu:** AI chỉ được gọi tối đa các tool chỉ đọc (`search_public_catalog`, `get_readme_guide`, `get_branch_hours`, `get_public_policy_summary`). Mọi hành động như "đặt giữ chỗ giúp tôi" hay "gia hạn giúp tôi" AI **không tự thực thi** — chỉ trả về nút/link điều hướng để chính người dùng xác nhận trên UI.
3. **API Key riêng & hạn mức:** Dùng key tách biệt trong `Azure Key Vault`, giới hạn quota token theo người dùng/ngày (`Redis`) để chống lạm dụng chi phí (FinOps).
4. **Phòng vệ Prompt Injection & Rò rỉ PII:** Che thông tin cá nhân (MSSV, email, SĐT) trước khi gửi lên LLM bên ngoài; system prompt khóa chặt phạm vi (*"Chỉ trả lời dựa trên ngữ cảnh README, chính sách công khai và danh mục sách được cung cấp; nếu không chắc chắn hoặc câu hỏi ngoài phạm vi/liên quan dữ liệu cá nhân người khác thì từ chối lịch sự"*).
5. **Bắt buộc trích dẫn nguồn:** Mọi câu trả lời phải gắn nhãn nguồn (ví dụ: `[Nguồn: README.md#Chính-sách]`, `[Nguồn: Sách #12]`) và cảnh báo nội dung do AI tạo.
6. **Ghi log an toàn:** Chỉ lưu `user_role`, `latency_ms`, `tokens_used`, `source_ids` (không lưu prompt chứa dữ liệu cá nhân nhạy cảm).

---

## 10. Đa ngôn ngữ Anh – Việt (i18n EN/VI)

```mermaid
flowchart LR
    TOGGLE["Header Toggle (VI | EN)<br/>(Mọi trang, kể cả /login, /help)"] --> STORE["localStorage +<br/>user.preferred_language"]
    STORE --> FE["react-i18next<br/>(locales/vi.json | en.json)"]
    FE -->|"Header: Accept-Language: vi|en"| BE["FastAPI ProblemDetails<br/>error_code -> Dịch message"]
    FE --> FMT["Locale Formatter<br/>VI: dd/mm/yyyy | 200.000 ₫<br/>EN: YYYY-MM-DD | 200,000 VND"]
```

- **Frontend (`react-i18next`):**
  - Nút chuyển đổi ngôn ngữ **`VI | EN`** đặt cố định ở thanh Header (kể cả trên trang `/login` và `/help`).
  - Lưu lựa chọn vào `localStorage` và hồ sơ người dùng (`preferred_language`).
  - **Không hard-code chuỗi văn bản** trong component React — toàn bộ nhãn, placeholder, thông báo lỗi, tooltip, aria-label, email/SMS templates nằm trong `locales/vi.json` và `locales/en.json`.
- **Backend:**
  - Trả về `error_code` ổn định (vd: `LOAN_LIMIT_REACHED`, `COPY_NOT_AVAILABLE`, `BRANCH_ACCESS_DENIED`) kèm message dịch theo header **`Accept-Language: vi | en`**.
- **Định dạng bản địa hóa:**
  - Tiếng Việt: `dd/mm/yyyy`, `200.000 ₫`.
  - Tiếng Anh: `YYYY-MM-DD` (hoặc `DD MMM YYYY`), `200,000 VND`.
  - Kiểm tra tràn chữ khi đổi ngôn ngữ bằng lệnh `impeccable /harden`.

---

## 11. Gợi ý Thêm các Ý tưởng Sáng tạo & Giá trị Cao (Bonus Ideas)

Các ý tưởng dưới đây giúp đồ án nổi bật khi chấm điểm Kỹ thuật Phần mềm và dễ mở rộng thành sản phẩm thực tế:

| STT | Ý tưởng | Giá trị mang lại | Độ khó |
| :-: | :--- | :--- | :---: |
| 1 | **Thẻ bạn đọc QR động (Dynamic QR Card)** | QR tự làm mới mỗi 60s (TOTP/HMAC), chống chụp màn hình mượn hộ sách tại quầy | Thấp |
| 2 | **Đặt phòng học nhóm (Study Room Booking)** | Sinh viên đặt phòng tự học theo chi nhánh & khung giờ, check-in bằng QR, quá 15 phút tự hủy | Trung bình |
| 3 | **Trích dẫn học thuật 1-click (APA / IEEE / BibTeX)** | Ở trang chi tiết sách/e-book, bấm copy trích dẫn chuẩn cho sinh viên làm khóa luận | Thấp |
| 4 | **Offline-First Biên bản Giấy (IndexedDB Sync)** | Khi mất mạng, thủ thư nhập biên bản vào hàng đợi cục bộ trên PWA; có mạng tự đồng bộ lên server kèm số biên bản và cờ review (mở rộng nâng cao của Request #2) | Trung bình |
| 5 | **Lộ trình đọc & Kệ sách cộng đồng (Reading Lists / Course Reserves)** | Giảng viên tạo danh sách giáo trình theo học phần; sinh viên mở môn học là thấy đủ sách giấy + e-book cần mượn | Thấp–TB |
| 6 | **Tóm tắt & Câu hỏi ôn tập từ e-book (AI Study Companion)** | Dùng chung AI Gateway PoLP để tạo flashcard/mindmap ôn tập từ chương sách e-book bạn đọc đang mượn hợp lệ | Trung bình |
| 7 | **Gamification (Huy hiệu đọc sách & Chuỗi đọc)** | Khuyến khích văn hóa đọc, tổng kết "Reading Wrapped" cuối học kỳ (ẩn danh hoặc tự chọn công khai) | Thấp |
| 8 | **Kiểm tra trùng lặp & Gợi ý mua sách theo nhu cầu (Acquisition Workflow)** | Khi 10+ sinh viên tìm cùng chủ đề không có sách (zero-result search log), tự đề xuất cho Văn phòng Khoa duyệt mua | Trung bình |
| 9 | **Tuân thủ bảo vệ dữ liệu cá nhân (Nghị định 13/2023/NĐ-CP & GDPR-lite)** | Trang "Dữ liệu của tôi": tải xuống lịch sử cá nhân (JSON/CSV), ẩn danh dữ liệu cũ, quản lý consent nhận Email/SMS | Trung bình |
| 10 | **Self-Checkout Kiosk & Sẵn sàng RFID** | Tách `ScannerPort` để tương lai cắm đầu đọc RFID bàn thư viện không cần sửa use case `checkout`/`return` | Trung bình |
| 11 | **Observability & FinOps Cloud** | OpenTelemetry trace từ React → FastAPI → PostgreSQL/LLM; cảnh báo chi phí API AI & hiệu năng tìm kiếm P95 `< 500ms` | Trung bình |
| 12 | **Multi-Campus / Multi-Tenant SaaS** | Thêm `tenant_id` vào mô hình Hexagonal để bán giải pháp cho nhiều trường đại học khác dùng chung hạ tầng Azure | Cao |
| 13 | **Hỗ trợ người khiếm thị (Accessibility WCAG 2.1 AA + TTS)** | Đọc to mô tả sách/giao diện, điều hướng 100% bằng bàn phím (kiểm chứng bằng `impeccable /audit`) | Trung bình |
| 14 | **Chính sách "Tất cả đều kiểm chứng tự động"** | Architecture test (`import-linter` / `codegraph cycles .`) chạy trong CI để chặn mọi import vi phạm biên giới Hexagonal | Thấp |
| 15 | **Đồng bộ lịch Google / Outlook (.ics)** | Nút "Thêm hạn trả vào lịch" xuất file `.ics` nhắc trước hạn trả 2 ngày ngay trên điện thoại | Thấp |
