<div align="center">

# 📚 LibrarySystem v2.0 — Hệ thống Quản lý Thư viện Đa cơ sở

**Nhóm Bốn Cuốn Sách** · Đồ án môn Kỹ thuật Phần mềm  
Kiến trúc **Hexagonal (Ports & Adapters)** · **FastAPI + SQLAlchemy 2.x** · **React 18 + TypeScript + Vite** · **Azure Cloud Ready**

<p>
  <a href="https://library-boncuonsach-e7fueehkd3c6h5aj.eastasia-01.azurewebsites.net/"><img src="https://img.shields.io/badge/Live%20Demo-Azure%20App%20Service-0078D4?style=for-the-badge&logo=microsoftazure&logoColor=white" alt="Live Demo"/></a>
  <a href=".github/workflows/azure-deploy.yml"><img src="https://img.shields.io/badge/CI%2FCD-GitHub%20Actions-1B3B5F?style=for-the-badge&logo=githubactions&logoColor=white" alt="CI/CD"/></a>
  <a href="backend/tests/test_architecture.py"><img src="https://img.shields.io/badge/Architecture-Hexagonal%20Verified-1F6F4A?style=for-the-badge" alt="Hexagonal"/></a>
  <a href="test/README.md"><img src="https://img.shields.io/badge/Tests-30%20Pytest%20%2B%207%20Smoke-16A34A?style=for-the-badge&logo=pytest&logoColor=white" alt="Tests"/></a>
</p>

<p>
  <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python"/>
  <img src="https://img.shields.io/badge/FastAPI-0.110+-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI"/>
  <img src="https://img.shields.io/badge/Uvicorn-ASGI-20232A?style=flat-square&logo=gunicorn&logoColor=white" alt="Uvicorn"/>
  <img src="https://img.shields.io/badge/SQLAlchemy-2.x-D71F00?style=flat-square&logo=sqlalchemy&logoColor=white" alt="SQLAlchemy"/>
  <img src="https://img.shields.io/badge/PostgreSQL-Azure%20B1ms-4169E1?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL"/>
  <img src="https://img.shields.io/badge/SQLite-WAL%20%2F%20PoLP-003B57?style=flat-square&logo=sqlite&logoColor=white" alt="SQLite"/>
  <img src="https://img.shields.io/badge/psycopg-3.x-336791?style=flat-square&logo=postgresql&logoColor=white" alt="psycopg"/>
</p>

<p>
  <img src="https://img.shields.io/badge/React-18.3.1-61DAFB?style=flat-square&logo=react&logoColor=111827" alt="React"/>
  <img src="https://img.shields.io/badge/TypeScript-5.6.3-3178C6?style=flat-square&logo=typescript&logoColor=white" alt="TypeScript"/>
  <img src="https://img.shields.io/badge/Vite-5.4.11-646CFF?style=flat-square&logo=vite&logoColor=white" alt="Vite"/>
  <img src="https://img.shields.io/badge/React%20Router-6.28-CA4245?style=flat-square&logo=reactrouter&logoColor=white" alt="React Router"/>
  <img src="https://img.shields.io/badge/i18next-VI%20%7C%20EN-26A69A?style=flat-square&logo=i18next&logoColor=white" alt="i18next"/>
  <img src="https://img.shields.io/badge/Recharts-2.13-FF6B6B?style=flat-square" alt="Recharts"/>
  <img src="https://img.shields.io/badge/Lucide-Icons-0F172A?style=flat-square" alt="Lucide"/>
</p>

<p>
  <img src="https://img.shields.io/badge/Auth-JWT%20%2B%20OAuth2%2FOIDC-9E7B3B?style=flat-square&logo=openid&logoColor=white" alt="Auth"/>
  <img src="https://img.shields.io/badge/AI%20Assistant-PoLP%20Read--Only-7C3AED?style=flat-square" alt="AI PoLP"/>
  <img src="https://img.shields.io/badge/Docker-Compose%20Ready-2496ED?style=flat-square&logo=docker&logoColor=white" alt="Docker"/>
  <img src="https://img.shields.io/badge/HTTPX-Async%20Client-2B5B84?style=flat-square" alt="HTTPX"/>
  <img src="https://img.shields.io/badge/CodeGraph-AST%20Verified-059669?style=flat-square" alt="CodeGraph"/>
  <img src="https://img.shields.io/badge/Azure%20Cost-%240%2Fth%C3%A1ng%20Student-16A34A?style=flat-square" alt="Azure Cost"/>
</p>

[🌐 Mở Web Azure](https://library-boncuonsach-e7fueehkd3c6h5aj.eastasia-01.azurewebsites.net/) · [📖 Hướng dẫn Deploy Azure](docs/AZURE_CLOUD_DEPLOY.md) · [🔑 Tài khoản Mẫu](docs/ACCOUNTS.md) · [🧪 Bộ Kiểm thử `test/`](test/README.md) · [🕸️ CodeGraph](docs/CODE_DEPENDENCY_GRAPH.md)

</div>

---

## 1. Tech Stack Chi tiết theo Từng Thư mục

| Tầng / Thư mục | Công nghệ & Phiên bản | Vai trò & Mục đích sử dụng trong `LibrarySystem` |
| :--- | :--- | :--- |
| **`backend/src/domain/`** | ![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white) `StrEnum`, `dataclasses`, `hmac` | Lõi nghiệp vụ thuần (**0 framework import**): máy trạng thái, tính phạt ngày mở cửa, hàng đợi ưu tiên `CR-2`, quy tắc E-book Lab 2, token QR động 60s, chuẩn hóa ISBN/tiếng Việt. |
| **`backend/src/ports/`** | `typing.Protocol`, `ABC` | Hợp đồng **Inbound/Outbound Ports** tách biệt lõi nghiệp vụ khỏi DB, Auth, Storage, AI và đối tác liên thư viện. |
| **`backend/src/application/`** | `services.py` Facade + 10 `use_cases/` | Điều phối nghiệp vụ (`auth`, `catalog`, `circulation`, `ebooks`, `ill`, `analytics`, `notifications`, `assistant`, `admin`, `common`). Hỗ trợ tự đăng ký **`@ou.edu.vn` & `@gmail.com`**. |
| **`backend/src/adapters/inbound/`** | ![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688?style=flat-square&logo=fastapi&logoColor=white) `python-multipart` | REST API `/api/v1/*`, Swagger OpenAPI `/docs`, dependency RBAC/branch isolation, validate schema, đa ngôn ngữ `Accept-Language: vi\|en`. |
| **`backend/src/adapters/outbound/`** | ![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.x-D71F00?style=flat-square&logo=sqlalchemy&logoColor=white) ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-psycopg3-4169E1?style=flat-square&logo=postgresql&logoColor=white) ![SQLite](https://img.shields.io/badge/SQLite-WAL-003B57?style=flat-square&logo=sqlite&logoColor=white) | 22 bảng ORM + 3 PoLP SQL Views (`CREATE VIEW IF NOT EXISTS` cho SQLite / `CREATE OR REPLACE VIEW` cho PostgreSQL), `partner_db.py` (`ABC` & `KTH`), `ai_readonly.py`, PBKDF2/JWT/OIDC PKCE, Local/Blob Signed URL, Hybrid Search (`TF-IDF + RRF`). |
| **`backend/src/bootstrap/`** | ![Uvicorn](https://img.shields.io/badge/Uvicorn-ASGI-20232A?style=flat-square) `12-Factor Env` | Composition Root (`app.py`), cấu hình (`config.py`), tự động **seed PostgreSQL/SQLite idempotent** (`seed.py` khi `AUTO_SEED=true`), health checks `/health/live` & `/health/ready`, serve React SPA `frontend/dist`. |
| **`frontend/`** | ![React](https://img.shields.io/badge/React-18.3-61DAFB?style=flat-square&logo=react&logoColor=111827) ![TS](https://img.shields.io/badge/TypeScript-5.6-3178C6?style=flat-square&logo=typescript&logoColor=white) ![Vite](https://img.shields.io/badge/Vite-5.4-646CFF?style=flat-square&logo=vite&logoColor=white) | Giao diện phong cách **Thư viện Quốc gia** (13 routes), `react-router-dom`, `react-i18next` (**VI \| EN**), `recharts` (biểu đồ phân tích), `lucide-react`, Light Paper & Evening Reading, PWA Service Worker & Camera Barcode/QR Scanner. |
| **`backend/tests/`** | ![pytest](https://img.shields.io/badge/pytest-8.x-0A9EDC?style=flat-square&logo=pytest&logoColor=white) `httpx` | **30 test tự động** kiểm chứng biên giới Hexagonal (`test_architecture.py`), PoLP AI (`test_ai_readonly_polp.py`), Domain rules (`test_domain_unit.py`) và API Integration (`test_api_integration.py`). |
| **`test/`** | `PowerShell` + `httpx` | Bộ **Production Smoke Test** (`smoke_test_live.py` — 7 kiểm tra live Azure) & script tự động 1 lệnh `run_all_tests.ps1` (pytest → build React → smoke test → git push). |
| **`infra/` & Root** | ![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white) `Nginx 1.27` `run.py` | Dockerfile Backend (non-root) & Frontend (multi-stage Nginx), `docker-compose.yml` (`pgvector` PG16 + Redis 7), `.deployment` Oryx, `run.py` launcher hợp nhất Local & Azure. |
| **`.github/workflows/`** | ![Actions](https://img.shields.io/badge/GitHub%20Actions-CI%2FCD-1B3B5F?style=flat-square&logo=githubactions&logoColor=white) | `ci.yml` + `azure-deploy.yml` (có **`concurrency:`** chống deploy đụng nhau, build React trên runner miễn phí, deploy bằng Publish Profile lên Azure App Service). |
| **`.codegraph/` & `docs/`** | `colbymchenry/codegraph` + `Mermaid` | Chỉ mục đồ thị phụ thuộc AST, tài liệu thiết kế CSDL, hướng dẫn Azure `$0/tháng`, danh sách tài khoản mẫu & báo cáo Lab Stage 06. |

---

## 2. Tổng quan Tính năng Nghiệp vụ

Hệ thống quản lý thư viện dùng chung cho **3 chi nhánh** (`CN10` Quận 10, `CN03` Quận 3, `CNNB` Nhà Bè) và **2 thư viện đối tác mô phỏng độc lập** (`ĐH ABC` & `KTH`).

| Phân hệ | Quy tắc & Tính năng chính |
| :--- | :--- |
| **🔐 Xác thực & Bảo mật (`AU`)** | Dual-Auth (`local` PBKDF2 + JWT + Refresh Rotation & `oidc` Microsoft Entra ID / Google PKCE), tự đăng ký bằng **`@ou.edu.vn` hoặc `@gmail.com`**, khóa brute-force (5 sai / 5 phút), **thẻ QR động 60s**, đổi mật khẩu, `/handbook` & `/help` công khai, che PII. |
| **🔎 OPAC & Tìm kiếm Hybrid (`F1`)** | Tìm tiếng Việt không dấu, ISBN có/không gạch ngang, mở rộng ngữ nghĩa song ngữ + RRF ranking, hiển thị `Còn / Tổng` theo từng chi nhánh. |
| **📌 Giữ chỗ & Hàng đợi (`F2`, `CR-2`)** | Chỉ đặt khi có bản `AVAILABLE`. Hàng đợi FIFO theo đầu sách, giữ 3 ngày, ẩn mã bạn đọc khác. Công tắc ưu tiên GV (`CR-2`) mặc định **TẮT** và không đẩy người đã `READY_FOR_PICKUP`. |
| **📖 Mượn / Trả / Gia hạn (`CO`, `F3`, `F4`)** | Quầy 2 bước **preview → confirm** (`GOOD`/`DAMAGED`). SV: 1 tháng, 4 cuốn, không gia hạn. GV: 4 tháng, 20 cuốn, gia hạn 1 lần. Trả khác chi nhánh (`IN_TRANSIT` hoặc giữ lại cho người chờ). Nhập bù biên bản mất mạng bắt buộc ngày hợp lệ + số biên bản. |
| **💸 Phạt & Vi phạm (`F5`)** | Đếm ngày **mở cửa** (trừ `holidays` & `closed_weekday`). SV: `min(2.000 × ngày, 200.000)`đ + `-5` `REN_LUYEN`. GV: `0đ` + `-5` `THI_DUA`. Xuất CSV UTF-8 BOM. |
| **📱 E-books 24/7 (`Lab 2`)** | Trừ license đồng thời nguyên tử (`available_licenses > 0`). SV: 7 ngày / 3 cuốn / gia hạn 1 lần. GV: 14 ngày / 10 cuốn / gia hạn 2 lần. Tự thu hồi 24/7, hàng đợi FIFO **24 giờ**, Signed URL đọc 10 phút + watermark, **Circuit Breaker** đối tác. |
| **🤝 Liên thư viện (`ILL CR-1`)** | Duyệt danh mục `ABC` & `KTH` từ CSDL riêng (`PARTNER_DATABASE_URL`), vòng đời 7 trạng thái + `REJECTED` kèm lý do, đồng bộ tồn kho `partner_orders`. |
| **📊 Kho 5 Trạng thái & Phân tích (`F6`)** | `AVAILABLE`, `HELD`, `ON_LOAN`, `IN_TRANSIT`, `LOST`. Nhập sách kiểm tra ISBN-10/13 & mã vạch chi nhánh. Dashboard Recharts + dự báo nhu cầu WMA. |
| **🤖 Trợ lý Đọc AI (`PoLP`)** | Chỉ đọc nguồn công khai (`v_public_*`, `public_knowledge_chunks`), từ chối cứng bảng nhạy cảm & thao tác ghi, che PII, gắn trích dẫn `[Nguồn: ...]`, quota/ngày. |
| **🌐 Đa ngôn ngữ (`i18n VI \| EN`)** | `react-i18next` đồng bộ `Accept-Language: vi\|en` giữa Frontend và `DomainError` Backend; giao diện Light Paper & Evening Reading. |

---

## 3. Kiến trúc Hexagonal (Ports & Adapters)

```mermaid
flowchart TB
    classDef client fill:#EFF6FF,stroke:#1D4ED8,color:#1E3A8A,stroke-width:2px
    classDef inbound fill:#EEF2FF,stroke:#4338CA,color:#312E81,stroke-width:2px
    classDef core fill:#ECFDF5,stroke:#047857,color:#064E3B,stroke-width:2px
    classDef dom fill:#FEF3C7,stroke:#B45309,color:#78350F,stroke-width:2px
    classDef outbound fill:#F1F5F9,stroke:#334155,color:#0F172A,stroke-width:2px
    classDef sec fill:#F5F3FF,stroke:#6D28D9,color:#4C1D95,stroke-width:2px

    subgraph CLIENT["🖥️ Client Layer — frontend/ (React 18 + TS + Vite)"]
        SPA["React SPA (13 Routes)<br/>National Library UI · VI / EN<br/>Light Paper & Evening Reading"]:::client
        SCAN["PWA Camera Scanner<br/>& Dynamic QR Card (60s)"]:::client
    end

    subgraph INBOUND["🚪 Driving Adapters — backend/src/adapters/inbound/"]
        HTTP["FastAPI REST /api/v1/*<br/>routers/api_v1.py · schemas · deps<br/>OpenAPI /docs · Security Headers"]:::inbound
        BOOT["Composition Root — bootstrap/<br/>app.py (SPA + /health/*)<br/>config.py · seed.py (idempotent)"]:::inbound
    end

    subgraph HEX["🔷 HEXAGON CORE — Pure Python (Verified by test_architecture.py)"]
        PORTS["Ports — ports/<br/>Inbound & Outbound Contracts<br/>(0 framework imports)"]:::core
        APP["Application — application/<br/>services.py Facade + 10 Use Cases:<br/>auth · catalog · circulation · ebooks · ill<br/>analytics · notifications · assistant · admin"]:::core
        DOM["Domain — domain/<br/>StrEnum · Entities · DomainError<br/>Rules: fine · hold_queue · due_date · security"]:::dom
    end

    subgraph OUTBOUND["🔌 Driven Adapters — backend/src/adapters/outbound/"]
        PERS["Persistence Adapter<br/>SQLAlchemy 2.x (SQLite / PostgreSQL)<br/>22 ORM Tables + 3 PoLP Views"]:::outbound
        AIRO["AI Read-Only Adapter<br/>SQLite query_only / PG ai_readonly_role"]:::sec
        PDB["Partner DB Adapter<br/>partner_db.py (ABC & KTH)"]:::outbound
        AUTH["Auth Adapter<br/>PBKDF2 · JWT · OIDC PKCE"]:::sec
        STOR["Storage Adapter<br/>Signed URLs (Local / Azure Blob)"]:::outbound
        AIAD["Hybrid Search & PoLP RAG<br/>TF-IDF + RRF + Guardrails"]:::sec
        EXT["Clock (UTC+7) · RateLimit · Outbox"]:::outbound
    end

    SPA & SCAN -->|"HTTPS · HttpOnly Cookie · Bearer"| HTTP
    BOOT --> HTTP
    HTTP --> APP
    APP --> DOM
    APP --> PORTS
    PERS & AIRO & PDB & AUTH & STOR & AIAD & EXT -.->|"implements"| PORTS
```

---

## 4. Đồ thị Phụ thuộc & Kiểm chứng Biên giới (`.codegraph`)

Dự án dùng **[colbymchenry/codegraph](https://github.com/colbymchenry/codegraph)** kết hợp [backend/tests/test_architecture.py](backend/tests/test_architecture.py) để đảm bảo **không có vòng lặp import** và mũi tên phụ thuộc luôn hướng vào tâm Hexagon.

```mermaid
flowchart TB
    classDef ok fill:#ECFDF5,stroke:#059669,color:#065F46,stroke-width:2px
    classDef core fill:#FEF3C7,stroke:#D97706,color:#92400E,stroke-width:2px
    classDef bad fill:#FEE2E2,stroke:#DC2626,color:#991B1B,stroke-width:2px

    subgraph VALID["✅ Chiều Phụ thuộc Hợp lệ (ALLOW)"]
        IN["adapters/inbound/http/"]:::ok --> APP["application/use_cases/"]:::ok
        APP --> DOM["domain/"]:::core
        APP --> PORTS["ports/"]:::core
        OUT["adapters/outbound/"]:::ok --> PORTS
        BOOT["bootstrap/"]:::ok --> IN & APP & OUT
    end

    subgraph FORBIDDEN["🚫 Vi phạm bị Chặn tự động trong CI"]
        DX["domain/"]:::bad -.->|"CẤM"| FWX["fastapi / sqlalchemy / httpx / adapters"]:::bad
        PX["ports/"]:::bad -.->|"CẤM"| FWY["fastapi / sqlalchemy / bootstrap"]:::bad
        AX["assistant.py"]:::bad -.->|"CẤM"| PVX["users / fines / loans / audit_logs"]:::bad
    end
```

```bash
codegraph init -y . && codegraph sync .   # Đồng bộ đồ thị AST vào .codegraph/
codegraph cycles .                        # Kết quả chuẩn: [OK] No circular imports found
codegraph impact <symbol>                 # Kiểm tra vùng ảnh hưởng trước khi refactor
```

---

## 5. Bảo mật Xác thực Dual-Auth & Cô lập AI (PoLP)

### 5.1 Luồng Xác thực (`AUTH_MODE=local` & `AUTH_MODE=oidc`)

```mermaid
sequenceDiagram
    autonumber
    actor U as Bạn đọc / Nhân sự
    participant FE as React SPA (VI/EN)
    participant API as FastAPI (/api/v1/auth/*)
    participant AD as Auth & RateLimiter
    participant IDP as Entra ID / Google OIDC
    participant DB as PostgreSQL / SQLite

    alt AUTH_MODE = local (Mã trường / @ou.edu.vn / @gmail.com)
        U->>FE: Nhập mã SV/GV & mật khẩu (hoặc Đăng ký)
        FE->>API: POST /api/v1/auth/login | /register
        API->>AD: Check brute-force (5 sai / 5p → 429) & verify PBKDF2
        AD-->>API: Hợp lệ
    else AUTH_MODE = oidc (University SSO)
        U->>FE: Nhấn Đăng nhập SSO Trường
        FE->>IDP: OAuth2 PKCE (state, nonce, code_challenge)
        IDP-->>FE: Callback code
        FE->>API: Exchange & verify JWKS + allowed_domain
    end
    API->>DB: Lưu RefreshToken (hash) + AuditLog
    API-->>FE: Set HttpOnly Cookies (access 15m · refresh 7d)
    FE->>API: Request tiếp theo (+ Accept-Language: vi|en)
```

### 5.2 Cô lập Đặc quyền Ít nhất cho Trợ lý Đọc AI (`PoLP`)

```mermaid
flowchart LR
    classDef safe fill:#ECFDF5,stroke:#059669,color:#065F46,stroke-width:2px
    classDef guard fill:#F5F3FF,stroke:#7C3AED,color:#4C1D95,stroke-width:2px
    classDef deny fill:#FEE2E2,stroke:#DC2626,color:#991B1B,stroke-width:2px
    classDef view fill:#EFF6FF,stroke:#2563EB,color:#1E40AF,stroke-width:2px

    Q["Câu hỏi người đọc"] --> G["is_polp_violation()<br/>redact_pii() · Quota/ngày"]:::guard
    G -->|"Hỏi dữ liệu riêng tư"| R["Từ chối lịch sự<br/>(refused = True)"]:::deny
    G -->|"Hợp lệ"| RO["ai_readonly_repo<br/>SQLite query_only + Authorizer<br/>PG: ai_readonly_role (SELECT)"]:::safe
    RO --> V[("CHỈ ĐƯỢC ĐỌC:<br/>v_public_books_catalog<br/>v_public_branches<br/>v_public_policies<br/>public_knowledge_chunks")]:::view
    RO -.->|"DENY / ERROR"| B[("CẤM TUYỆT ĐỐI:<br/>users · fines · loans · audit_logs<br/>INSERT / UPDATE / DELETE")]:::deny
    V --> LLM["PoLP RAG / LLM<br/>(+ Trích dẫn Nguồn)"]:::guard
    LLM --> O["Trả lời an toàn"]:::safe
```

---

## 6. Thiết kế CSDL (22 Bảng Chính + 3 PoLP Views + 2 Bảng Đối tác)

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
        string email UK
        string role
        string branch_code FK
        string preferred_language "vi | en"
    }
    books {
        int id PK
        string isbn UK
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
    }
    reservations {
        int id PK
        int user_id FK
        int book_id FK
        int copy_id FK
        string pickup_branch_code FK
        string status
    }
    fines {
        int id PK
        int loan_id FK "UNIQUE"
        int user_id FK
        int late_days
        int amount_vnd
        int deducted_points
        boolean paid
    }
    transfer_requests {
        int id PK
        int copy_id FK
        string from_branch_code FK
        string to_branch_code FK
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
        datetime created_at
    }
    refresh_tokens {
        int id PK
        string jti UK
        string user_code FK
        boolean revoked
    }
    notifications {
        int id PK
        string user_code FK
        string channel
        boolean is_read
    }
    public_knowledge_chunks {
        int id PK
        string source_id UK
        text content
    }

    branches ||--o{ copies : owns
    branches ||--o{ holidays : configures
    branches ||--o{ users : assigns
    users ||--o{ refresh_tokens : sessions
    users ||--o{ loans : borrows
    users ||--o{ reservations : places
    users ||--o{ fines : incurs
    users ||--o{ ill_requests : requests
    users ||--o{ ebook_loans : reads
    users ||--o{ ebook_holds : waits
    users ||--o{ notifications : receives
    books ||--o{ copies : has
    books ||--o{ reservations : queued_for
    copies ||--o{ loans : lent_in
    copies ||--o{ transfer_requests : moved_by
    loans ||--o| fines : generates
    partner_libraries ||--o{ ill_requests : supplies
    partner_libraries ||--o{ ebooks : shares
    ebooks ||--o{ ebook_loans : licenses
    ebooks ||--o{ ebook_holds : queues
```

> Ngoài ra còn có 3 bảng vận hành (`notification_preferences`, `notification_outbox`, `partner_sync_logs`), **3 PoLP Views** (`v_public_books_catalog`, `v_public_branches`, `v_public_policies` — tự dùng `CREATE OR REPLACE VIEW` trên PostgreSQL) và **2 bảng CSDL đối tác tách biệt** (`partner_catalog_books`, `partner_orders`).

---

## 7. Máy Trạng thái Nghiệp vụ

### 7.1 Bản sách Vật lý (`CopyStatus`)
```mermaid
stateDiagram-v2
    [*] --> AVAILABLE : Nhập kho
    AVAILABLE --> HELD : Đặt giữ chỗ
    AVAILABLE --> ON_LOAN : Checkout 2 bước
    AVAILABLE --> IN_TRANSIT : Điều chuyển chi nhánh
    AVAILABLE --> LOST : Báo thất lạc
    HELD --> ON_LOAN : Bạn đọc nhận sách
    HELD --> AVAILABLE : Hết hạn 3 ngày / Hủy
    ON_LOAN --> AVAILABLE : Trả tại CN gốc (trống hàng đợi)
    ON_LOAN --> HELD : Trả sách (có người chờ)
    ON_LOAN --> IN_TRANSIT : Trả khác chi nhánh
    IN_TRANSIT --> AVAILABLE : Đã nhận / Giữ lại CN trả
    IN_TRANSIT --> HELD : Nhận cho lệnh giữ chỗ
```

### 7.2 E-book 24/7 (`Lab 2`)
```mermaid
stateDiagram-v2
    [*] --> AVAILABLE : available_licenses > 0
    AVAILABLE --> ACTIVE : Mượn atomic (SV 7d / GV 14d)
    ACTIVE --> ACTIVE : Gia hạn (SV 1x / GV 2x)
    ACTIVE --> RETURNED : Trả sớm
    ACTIVE --> EXPIRED : Thu hồi tự động 24/7
    RETURNED --> READY_24H : Có người chờ FIFO
    EXPIRED --> READY_24H : Có người chờ FIFO
    RETURNED --> AVAILABLE : Hàng đợi trống
    READY_24H --> ACTIVE : Nhận trong 24h
    READY_24H --> AVAILABLE : Hết hàng đợi
```

---

## 8. Kiến trúc CI/CD & Triển khai Azure Cloud ($0/tháng)

```mermaid
flowchart LR
    classDef dev fill:#F1F5F9,stroke:#334155,color:#0F172A,stroke-width:2px
    classDef gh fill:#1B3B5F,stroke:#0F172A,color:#FFFFFF,stroke-width:2px
    classDef az fill:#0078D4,stroke:#004E8C,color:#FFFFFF,stroke-width:2px
    classDef db fill:#1F6F4A,stroke:#14532D,color:#FFFFFF,stroke-width:2px

    DEV["Developer"]:::dev -->|"git push main"| GH["GitHub Actions<br/>concurrency lock (không đụng job)<br/>pytest (30) + React build"]:::gh
    GH -->|"Publish Profile<br/>azure/webapps-deploy@v3"| APP["Azure App Service Linux<br/>Startup: python run.py<br/>FastAPI + React dist"]:::az
    APP --> HC["/health/live & /health/ready"]:::az
    APP --> PG[("Azure PostgreSQL B1ms<br/>library_v2 + partner_library<br/>AUTO_SEED idempotent")]:::db
```

---

## 9. Cấu trúc Thư mục Dự án

```text
LibrarySystem/
├── .github/workflows/
│   ├── ci.yml                  # CI: pytest + build frontend
│   └── azure-deploy.yml        # CD: concurrency lock + build bundle + deploy Azure
├── backend/
│   ├── Dockerfile              # Container non-root + HEALTHCHECK
│   ├── requirements.txt        # FastAPI, Uvicorn, SQLAlchemy, psycopg3, pytest, httpx
│   ├── src/
│   │   ├── domain/             # Pure Python: enums, entities, rules, exceptions
│   │   ├── ports/              # Inbound & Outbound contracts
│   │   ├── application/        # services.py facade + 10 modular use_cases/
│   │   ├── adapters/
│   │   │   ├── inbound/http/   # api_v1.py, deps.py, schemas.py
│   │   │   └── outbound/       # persistence (models, views), partner_db, auth, storage, ai, clock, cache
│   │   └── bootstrap/          # app.py (SPA + health), config.py, seed.py
│   └── tests/                  # 30 tests (architecture, PoLP AI, unit, API integration)
├── test/
│   ├── smoke_test_live.py      # 7 live smoke tests cho Azure / Local
│   ├── run_all_tests.ps1       # 1 lệnh: pytest → build React → smoke test → git push
│   └── README.md               # Hướng dẫn chạy test & cấu hình SSO OAuth2/OIDC
├── frontend/
│   ├── Dockerfile              # Multi-stage Node 20 → Nginx 1.27 Alpine
│   ├── nginx.conf              # Security headers + cache + SPA fallback
│   ├── package.json            # React 18, TS 5.6, Vite 5, i18next, Recharts, Lucide
│   └── src/                    # 13 routes, pages/, components/, context/, locales/ (VI | EN)
├── infra/
│   └── docker-compose.yml      # Full-stack local (PG16 pgvector + Redis 7 + BE + FE)
├── docs/                       # Tài liệu kiến trúc, CSDL, Azure deploy & báo cáo Lab
├── .deployment                 # Cấu hình Oryx build trên Azure App Service
├── .env.example                # Mẫu biến môi trường 12-Factor App
├── run.py                      # Launcher hợp nhất Local Dev & Azure Production
└── README.md
```

---

## 10. Hướng dẫn Chạy Nhanh & Tự động hóa

### 10.1 Chạy Local (1 lệnh duy nhất)
```powershell
python run.py
```
- **Web App:** `http://127.0.0.1:8000` · **API Docs:** `http://127.0.0.1:8000/docs` · **Health:** `http://127.0.0.1:8000/health/ready`
- Tùy chọn: `--vite` (HMR port `5173`), `--test` (chạy pytest), `--no-browser`.

### 10.2 Chạy Full Test + Build + Tự động Push Git
```powershell
powershell -ExecutionPolicy Bypass -File .\test\run_all_tests.ps1 -Push -CommitMessage "your commit message"
```

### 10.3 Kiểm tra trực tiếp Website Azure (7 Smoke Tests)
```powershell
python test/smoke_test_live.py
```

### 10.4 Chạy bằng Docker Compose (`pgvector` + Redis + Backend + Frontend)
```bash
docker compose -f infra/docker-compose.yml up --build
```

---

## 11. Tài liệu Liên quan (`docs/`)

| Tài liệu | Nội dung |
| :--- | :--- |
| [docs/AZURE_CLOUD_DEPLOY.md](docs/AZURE_CLOUD_DEPLOY.md) | Triển khai Azure for Students siêu tiết kiệm (**$0/tháng** `F1` + `B1ms`) |
| [docs/ACCOUNTS.md](docs/ACCOUNTS.md) | Danh sách 14 tài khoản mẫu (`SV01–SV05`, `GV01–GV03`, `TT10/03/NB`, `KHO01`, `KT01`, `ADMIN`) |
| [test/README.md](test/README.md) | Hướng dẫn chạy bộ smoke test live & bật SSO OAuth2/OIDC trên Azure |
| [docs/CODE_DEPENDENCY_GRAPH.md](docs/CODE_DEPENDENCY_GRAPH.md) | Đồ thị phụ thuộc AST & quy tắc Hexagonal (`codegraph`) |
| [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md) | Đặc tả chi tiết schema CSDL, index, view & PoLP |
| [docs/ADVANCED_SYSTEM_DESIGN.md](docs/ADVANCED_SYSTEM_DESIGN.md) | Thiết kế kiến trúc nâng cao v2.0 |
| [docs/AI_DEV_TASKS.md](docs/AI_DEV_TASKS.md) | Danh sách task `T0.1 → T10.7` |
| [frontend/DESIGN.md](frontend/DESIGN.md) | Design System Thư viện Quốc gia (`impeccable`) |
| [docs/LAB_STAGE_06_REPORT.md](docs/LAB_STAGE_06_REPORT.md) | Báo cáo tổng hợp đồ án Lab Stage 06 |
