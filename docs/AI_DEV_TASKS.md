# Danh sách Task Thực thi cho Dev bằng AI (AI Dev Task List)

> **Dành cho bạn tiếp nhận repo để phát triển bản v2.0 bằng AI coding agent (Claude Code / Cursor / Antigravity / Copilot / Codex).**  
> **Tài liệu kiến trúc gốc:** [docs/ADVANCED_SYSTEM_DESIGN.md](ADVANCED_SYSTEM_DESIGN.md)  
> **Lưu ý quan trọng:** Thực hiện **tuần tự từng task một** (1 prompt = 1 task). Không dán toàn bộ yêu cầu vào 1 prompt để tránh AI sửa sót hoặc sinh lỗi kiến trúc.

---

## Checklist khởi động bắt buộc (Làm đầu tiên sau `git clone`)

- [ ] `git clone https://github.com/DylanHuynh04/LibrarySystem.git && cd LibrarySystem`
- [ ] **Cài & chạy `codegraph` (`colbymchenry/codegraph`)** để biết cấu trúc phụ thuộc thật của repo:
  ```bash
  codegraph init -y .
  codegraph status .
  codegraph cycles .
  ```
- [ ] **Cài `pbakaus/impeccable`** cho phần giao diện React:
  ```bash
  npx impeccable install
  ```
- [ ] Đọc qua 4 tài liệu nền: [ADVANCED_SYSTEM_DESIGN.md](ADVANCED_SYSTEM_DESIGN.md), [DATABASE_DESIGN.md](DATABASE_DESIGN.md), [EVOLUTION_AND_MAINTENANCE_EVALUATION.md](EVOLUTION_AND_MAINTENANCE_EVALUATION.md), [CODE_DEPENDENCY_GRAPH.md](CODE_DEPENDENCY_GRAPH.md).
- [ ] Tạo branch làm việc riêng (vd: `git checkout -b feat/v2-hexagonal`).

---

## Sơ đồ Phụ thuộc Tổng thể các Task (`T0.1` → `T10.7`)

Sơ đồ dưới đây giúp DEV nhìn rõ **đường găng (Critical Path)** và các nhánh có thể triển khai song song:

```mermaid
flowchart TB
    subgraph G0["Giai đoạn 0 — Baseline Fix (P0)"]
        T01["T0.1 Đồng bộ tester (22/22)"]
        T02["T0.2 Vá COR-1..COR-5"]
        T03["T0.3 StrEnum & env.example"]
        T01 --> T02 --> T03
    end

    subgraph G1["Giai đoạn 1 — Hexagonal Core (P0)"]
        T11["T1.1 Khung Hexagon + import-linter"]
        T12["T1.2 Domain Entities & Rules"]
        T13["T1.3 Outbound Ports (15 ports)"]
        T14["T1.4 Application Use Cases"]
        T15["T1.5 SQLAlchemy + Alembic"]
        T16["T1.6 FastAPI /api/v1 + Health"]
        T11 --> T12 & T13
        T12 & T13 --> T14
        T13 --> T15
        T14 & T15 --> T16
    end

    subgraph G2["Giai đoạn 2 — OAuth2/OIDC (P0)"]
        T21["T2.1 OIDC + PKCE Adapter"]
        T22["T2.2 Local Mode + Redis + Refresh"]
        T23["T2.3 RBAC + Branch ABAC + CSRF"]
    end

    subgraph G3["Giai đoạn 3 — React + impeccable + i18n (P0)"]
        T31["T3.1 Vite/TS + impeccable init"]
        T32["T3.2 react-i18next VI/EN"]
        T33["T3.3 Core UI Screens"]
        T34["T3.4 critique/audit/harden/polish"]
        T31 --> T32 --> T33 --> T34
    end

    subgraph G4["Giai đoạn 4 — Mobile PWA (P1)"]
        T41["T4.1 Manifest + SW"]
        T42["T4.2 Camera Barcode Scanner"]
        T43["T4.3 Dynamic QR 60s"]
        T41 --> T42
    end

    subgraph G5["Giai đoạn 5 — E-book Lab 2 (P1)"]
        T51["T5.1 E-book Migration"]
        T52["T5.2 Borrow/Renew/Hold 24h"]
        T53["T5.3 Blob Signed URL + Reader"]
        T54["T5.4 ĐH ABC Sync + Circuit Breaker"]
        T55["T5.5 React E-book UI"]
        T51 --> T52 --> T53 & T54
        T53 --> T55
    end

    subgraph G6["Giai đoạn 6 — Email/SMS (P1)"]
        T61["T6.1 Outbox + Retry Worker"]
        T62["T6.2 InApp/Email/SMS Adapters"]
        T63["T6.3 Notification Center UI"]
        T61 --> T62 --> T63
    end

    subgraph G7["Giai đoạn 7 — Analytics/Forecast (P2)"]
        T71["T7.1 Analytics API"]
        T72["T7.2 WMA/Seasonal/Prophet"]
        T73["T7.3 Recharts Dashboard + Export"]
        T71 --> T72 --> T73
    end

    subgraph G8["Giai đoạn 8 — Semantic + AI PoLP (P1)"]
        T81["T8.1 Hybrid Search (RRF + pgvector)"]
        T82["T8.2 ai_readonly_role + Public Views"]
        T83["T8.3 AI Gateway PoLP + PII Guard"]
        T84["T8.4 AI Assistant Drawer UI"]
        T82 --> T83 --> T84
    end

    subgraph G9["Giai đoạn 9 — Azure Cloud CI/CD (P1)"]
        T91["T9.1 Docker + compose"]
        T92["T9.2 Bicep infra/azure"]
        T93["T9.3 GitHub Actions OIDC"]
        T94["T9.4 seed_large + OpenTelemetry"]
        T91 --> T92 --> T93
    end

    subgraph G10["Giai đoạn 10 — Mở rộng (P3)"]
        T10["T10.1 Study Room | T10.2 Citation | T10.3 Offline Queue<br/>T10.4 Course Reserves | T10.5 ICS | T10.6 Decree 13 | T10.7 Flashcards"]
    end

    T02 --> T11
    T16 --> T21 & T22 & T23 & T33 & T71
    T13 --> T21 & T61
    T15 --> T51 & T61 & T81 & T82 & T94
    T21 --> T33
    T22 --> T43 & T83
    T33 --> T41 & T43 & T55 & T63 & T73 & T84 & T91
    T51 --> T81
    T52 --> T71
    T93 --> G10
```

### Quy trình Thực thi Chuẩn cho mỗi Prompt (1 Prompt = 1 Task)

```mermaid
flowchart LR
    P1["1. Chọn 1 Task ID<br/>(vd: T1.1)"] --> P2["2. codegraph sync .<br/>+ codegraph impact"]
    P2 --> P3["3. Code trong phạm vi<br/>1 task (tuân thủ DoD)"]
    P3 --> P4{"4. Cổng Kiểm tra<br/>cycles == 0?<br/>tests xanh?<br/>impeccable / PoLP OK?"}
    P4 -->|"Fail"| P3
    P4 -->|"Pass"| P5["5. Tick [x] checklist<br/>& git commit"]
```

---

## Giai đoạn 0 — Ổn định nền hiện tại (Baseline Fix — P0)

| ID | Task | File / Khu vực liên quan | Tiêu chí hoàn thành (DoD) | Trạng thái |
| :--- | :--- | :--- | :--- | :---: |
| **T0.1** | Đồng bộ bộ test `tester/` (`unquote_plus`, `POST /logout`, đăng nhập trước `/books`) | `tester/test_*.py` | Chạy `pytest tester -v` đạt **22/22 PASSED** (trừ các ca tái hiện `COR-*` nếu viết thêm) | [ ] |
| **T0.2** | Sửa 5 lỗi logic biên `COR-1`..`COR-5` (đã liệt kê trong `EVOLUTION_AND_MAINTENANCE_EVALUATION.md`) | `app/services/{borrow,transfer,catalog,fine,ill}*` | Có unit test tái hiện & pass cho cả 5 lỗi; `codegraph cycles .` = 0 | [ ] |
| **T0.3** | Chuẩn hóa hằng số trạng thái/vai trò bằng `StrEnum` & tách `env.example` | `app/` | Không còn magic string trạng thái lặp lại trong code | [ ] |

---

## Giai đoạn 1 — Tái cấu trúc Kiến trúc Hexagonal (Ports & Adapters — P0)

| ID | Task | Phụ thuộc | Tiêu chí hoàn thành (DoD) | Trạng thái |
| :--- | :--- | :--- | :--- | :---: |
| **T1.1** | Khởi tạo khung `backend/src/{domain,ports,application,adapters,bootstrap}` + `import-linter` | T0.2 | `domain/` không import FastAPI/SQLAlchemy/SDK; `codegraph cycles .` = 0 | [ ] |
| **T1.2** | Di chuyển Domain Entities & Pure Rules (`FineCalculator`, `HoldQueuePolicy`, `DueDateRule`, `CopyStateMachine`, `EbookLicenseRule`) | T1.1 | `pytest tests/unit` chạy nhanh `< 1s`, không chạm DB | [ ] |
| **T1.3** | Định nghĩa Outbound Ports (`BookRepoPort`, `CopyRepoPort`, `LoanRepoPort`, `UserRepoPort`, `PolicyRepoPort`, `HolidayRepoPort`, `AuditLogPort`, `ClockPort`, `AuthProviderPort`, `NotificationPort`, `ObjectStoragePort`, `VectorSearchPort`, `LLMProviderPort`, `PartnerLibraryPort`, `RateLimiterPort`) | T1.1 | Tất cả interface dùng `typing.Protocol` hoặc `abc.ABC`, có type hints đầy đủ | [ ] |
| **T1.4** | Implement Application Use Cases (`checkout`, `return_book`, `renew_loan`, `reserve`, `transfer`, `ill`, `policy`, `dashboard`) | T1.2, T1.3 | Giữ nguyên chính sách Request #2; có contract test cho ports | [ ] |
| **T1.5** | Implement SQLAlchemy PostgreSQL/SQLite Persistence Adapter + **Alembic** migrations + `psycopg[binary]` | T1.3 | `alembic upgrade head` chạy sạch trên cả SQLite & PostgreSQL; không dùng `create_all` ở prod | [ ] |
| **T1.6** | Implement Inbound FastAPI REST API `/api/v1/*` + ProblemDetails JSON + OpenAPI + `GET /health/live` & `/health/ready` | T1.4, T1.5 | Mọi lỗi trả `error_code` ổn định + dịch theo `Accept-Language: vi\|en` | [ ] |

---

## Giai đoạn 2 — Ép Phạm vi Đăng nhập Ready-to-Use & OAuth2 / OIDC (P0)

| ID | Task | Phụ thuộc | Tiêu chí hoàn thành (DoD) | Trạng thái |
| :--- | :--- | :--- | :--- | :---: |
| **T2.1** | Tạo `AuthProviderPort` + `OIDCAuthAdapter` (Authorization Code + PKCE cho Microsoft Entra ID / Google / SSO trường) | T1.3, T1.6 | Xác minh `JWKS`, `iss`, `aud`, `exp`, `nonce`, domain email trường; fail-fast nếu thiếu env ở prod | [ ] |
| **T2.2** | Chế độ `AUTH_MODE=local` cho dev/test + **Redis** Rate Limiter Adapter (thay dict RAM) + Refresh Token Rotation & Revocation | T1.6 | Khóa 5 phút sau 5 lần sai đồng bộ đa worker; có test `429` | [ ] |
| **T2.3** | Rà soát RBAC + Branch-Scoped ABAC (`LIBRARIAN` chỉ thao tác đúng chi nhánh mình, chống IDOR cho SV/GV) + CSRF token | T1.6 | Test chứng minh `TT03` bị `403` trên mọi API của `CN10` (gồm cả `pay_fine` & `add_copy`) | [ ] |

---

## Giai đoạn 3 — Frontend React + `pbakaus/impeccable` + Đa ngôn ngữ EN/VI (P0)

| ID | Task | Phụ thuộc | Tiêu chí hoàn thành (DoD) | Trạng thái |
| :--- | :--- | :--- | :--- | :---: |
| **T3.1** | Khởi tạo `frontend/` (React + Vite + TypeScript) và chạy `impeccable /init`, `/document`, `/extract` | — | Sinh `frontend/PRODUCT.md`, `frontend/DESIGN.md` & design tokens chuẩn **Thư viện Quốc gia** (`#FAF8F4`, `#1B3B5F`, `#9E7B3B`, font `Newsreader`/`Be Vietnam Pro`/`JetBrains Mono`) | [ ] |
| **T3.2** | Cài đặt `react-i18next` + nút chuyển ngôn ngữ **`VI \| EN`** cố định trên header (mọi trang, kể cả `/login`, `/help`) | T3.1 | 0 text hard-code; đồng bộ `Accept-Language` sang API; format ngày/tiền theo locale | [ ] |
| **T3.3** | Xây dựng UI các màn hình lõi (Login SSO/local, Help Guide, OPAC Search, Chi tiết sách & giữ chỗ, My Loans/Phiếu mượn số, Quầy Thủ thư, Dashboard, Admin Policy/Holiday/User/AuditLog) | T1.6, T2.1, T3.2 | Chạy `impeccable /shape`, `/typeset`, `/layout`, `/distill` cho từng nhóm màn hình | [ ] |
| **T3.4** | Rà soát chất lượng & hoàn thiện bằng `impeccable /critique`, `/audit`, `/harden`, `/adapt`, `/polish` | T3.3 | Không tràn chữ khi đổi Anh–Việt; đạt tương phản WCAG 2.1 AA; responsive mobile tốt | [ ] |

---

## Giai đoạn 4 — Mobile PWA & Quét Mã vạch bằng Camera Điện thoại (P1)

| ID | Task | Phụ thuộc | Tiêu chí hoàn thành (DoD) | Trạng thái |
| :--- | :--- | :--- | :--- | :---: |
| **T4.1** | Cấu hình PWA (`manifest.json`, Service Worker, icon, install prompt) | T3.3 | Cài được lên màn hình chính điện thoại; cache static shell ổn định | [ ] |
| **T4.2** | Trang **Scanner** quét mã vạch sách / thẻ QR bằng camera (`@zxing/browser` hoặc `html5-qrcode`) | T4.1 | Quét trên điện thoại hoạt động mượt: bạn đọc xem sách/giữ chỗ; thủ thư checkout/return/kiểm kê | [ ] |
| **T4.3** | Thẻ bạn đọc số QR động (xoay vòng mỗi 60s bằng HMAC/TOTP) & Phiếu mượn điện tử | T2.2, T3.3 | QR cũ hết hạn bị từ chối tại quầy | [ ] |

---

## Giai đoạn 5 — Tài nguyên Số & Sách Điện tử (E-books — Chuẩn Lab 2) (P1)

| ID | Task | Phụ thuộc | Tiêu chí hoàn thành (DoD) | Trạng thái |
| :--- | :--- | :--- | :--- | :---: |
| **T5.1** | Mô hình & Migration bảng `ebooks`, `ebook_loans`, `ebook_holds`, `partner_sync_logs` | T1.5 | Lưu `total_licenses`, `available_licenses`, `source_partner_code` | [ ] |
| **T5.2** | Use cases mượn/trả/gia hạn/hàng đợi 24h (SV: 7 ngày/3 cuốn/1 lần gia hạn; GV: 14 ngày/10 cuốn/2 lần gia hạn; không phạt) | T5.1 | Test đồng thời: còn 1 license + 2 request cùng lúc → chỉ **1** người thành công | [ ] |
| **T5.3** | `AzureBlobStorageAdapter` (dev: local filesystem) + trình đọc PDF/EPUB trực tuyến dùng Signed URL 5–15 phút + watermark | T5.2 | Hết hạn tự mất quyền đọc (24/7 không phụ thuộc ngày lễ) | [ ] |
| **T5.4** | Adapter đồng bộ ĐH ABC mỗi 15 phút + **Circuit Breaker** | T5.2 | Khi đối tác sập: chặn mượn mới (thông báo chuẩn), người đang mượn vẫn đọc bình thường | [ ] |
| **T5.5** | Giao diện React kho E-book, số license live, hàng đợi FIFO 24h & trình đọc | T3.3, T5.3 | Dùng `impeccable /critique` cho trải nghiệm đọc dài giờ | [ ] |

---

## Giai đoạn 6 — Thông báo Đa kênh (Email, SMS & Tài khoản trường) (P1)

| ID | Task | Phụ thuộc | Tiêu chí hoàn thành (DoD) | Trạng thái |
| :--- | :--- | :--- | :--- | :---: |
| **T6.1** | Implement `NotificationPort` + Outbox Table + Retry Worker | T1.3, T1.5 | Lỗi gửi Email/SMS không làm rollback giao dịch mượn/trả | [ ] |
| **T6.2** | Adapters: `InAppNotificationAdapter`, `EmailAdapter` (Azure Communication Services / SMTP), `SMSAdapter` (Twilio/ACS + Mock dev) | T6.1 | Mẫu thông báo song ngữ Anh–Việt cho nhắc hạn, sách giữ sắp hết hạn, e-book đến lượt | [ ] |
| **T6.3** | UI Trung tâm Thông báo (badge header) & Trang cài đặt tùy chọn kênh nhận | T3.3, T6.2 | Người dùng tự bật/tắt Email / SMS / In-App | [ ] |

---

## Giai đoạn 7 — Phân tích & Dự báo Nhu cầu (Analytics & Forecasting) (P2)

| ID | Task | Phụ thuộc | Tiêu chí hoàn thành (DoD) | Trạng thái |
| :--- | :--- | :--- | :--- | :---: |
| **T7.1** | API tổng hợp chỉ số quay vòng sách, heatmap giờ cao điểm, sách nóng/sách ế, so sánh e-book vs sách giấy | T1.6, T5.2 | Lọc đúng theo chi nhánh/thời gian/vai trò; query tối ưu `< 1s` | [ ] |
| **T7.2** | Module dự báo nhu cầu (Weighted Moving Average + Seasonal Index; mở rộng Prophet/SARIMAX) | T7.1 | Sinh gợi ý điều chuyển (`CNNB -> CN10`) hoặc mua bổ sung / mở thêm license | [ ] |
| **T7.3** | Dashboard phân tích React (Recharts) theo chuẩn `impeccable` (bảng rõ ràng, màu tiết chế) + xuất PDF/CSV/Excel | T3.3, T7.2 | Đúng phân quyền Admin / Kho / Kế toán / Thủ thư chi nhánh | [ ] |

---

## Giai đoạn 8 — Tìm kiếm Ngữ nghĩa & Trợ lý Đọc AI (Least Privilege - PoLP) (P1)

| ID | Task | Phụ thuộc | Tiêu chí hoàn thành (DoD) | Trạng thái |
| :--- | :--- | :--- | :--- | :---: |
| **T8.1** | Hybrid Search: kết hợp `*_norm` keyword + `pgvector` / Azure AI Search (RRF ranking) | T1.5, T5.1 | Truy vấn tự nhiên trả kết quả liên quan trong `< 1.5s` | [ ] |
| **T8.2** | Tạo **DB role riêng `ai_readonly_role`** + VIEW công khai (`v_public_books_catalog`, `v_public_branches`, `v_public_policies`) + bảng `public_knowledge_chunks` (README, Help Guide, chính sách công khai) | T1.5 | Kiểm thử SQL: `ai_readonly_role` bị **`PERMISSION DENIED`** trên `users`, `loans`, `fines`, `audit_logs` và mọi lệnh ghi | [ ] |
| **T8.3** | `AIAssistantUseCase` + `LLMProviderAdapter` (Azure OpenAI / Gemini API) với **chỉ đọc tối thiểu ở mức README/chính sách công khai/metadata sách**, PII redaction, prompt-injection guard, rate/token quota Redis & trích dẫn nguồn bắt buộc | T8.2, T2.2 | Prompt tấn công hỏi mật khẩu/khoản phạt người khác bị từ chối lịch sự; mọi câu trả lời có `[Nguồn: ...]` | [ ] |
| **T8.4** | UI Drawer **Trợ lý đọc AI** (EN/VI) trên React (có cảnh báo AI, hiển thị nguồn trích dẫn, nút link hành động để người dùng tự xác nhận) | T3.3, T8.3 | Không cho AI tự động gọi API ghi (đặt giữ chỗ / gia hạn) | [ ] |

---

## Giai đoạn 9 — Cloud Azure Deploy qua Git & Đảm bảo Chất lượng (P1)

| ID | Task | Phụ thuộc | Tiêu chí hoàn thành (DoD) | Trạng thái |
| :--- | :--- | :--- | :--- | :---: |
| **T9.1** | `Dockerfile` multi-stage (backend + frontend), `infra/docker-compose.yml` (Postgres + pgvector + Redis) & `.env.example` | T1.6, T3.3 | `docker compose up` chạy sạch toàn bộ full-stack local | [ ] |
| **T9.2** | Template `infra/azure/` (Bicep): Container Apps, Static Web Apps, PostgreSQL Flexible Server, Redis, Blob Storage, Key Vault, Communication Services, App Insights | T9.1 | Managed Identity + không hard-code secret | [ ] |
| **T9.3** | GitHub Actions CI/CD (`.github/workflows/ci.yml` & `deploy-azure.yml`) | T9.2 | Tự chạy `ruff`, `mypy`, `codegraph cycles .`, `pytest`, `npm run build`, `alembic upgrade head`, deploy Azure bằng OIDC Federated Credentials | [ ] |
| **T9.4** | Script benchmark `seed_large.py` (50.000 đầu sách / 200.000 bản) & OpenTelemetry tracing | T1.5 | Đo tìm kiếm thực tế P95 `< 1s` | [ ] |

---

## Giai đoạn 10 — Ý tưởng Mở rộng (Chọn làm thêm nếu còn thời gian — P3)

- [ ] **T10.1** Đặt phòng học nhóm (Study Room Booking + QR check-in tự hủy sau 15 phút).
- [ ] **T10.2** Copy trích dẫn học thuật 1-click (`APA`, `IEEE`, `BibTeX`).
- [ ] **T10.3** Offline-First biên bản giấy bằng IndexedDB Queue trên PWA.
- [ ] **T10.4** Danh sách đọc theo học phần (Course Reserves) cho Giảng viên.
- [ ] **T10.5** Xuất file lịch `.ics` nhắc hạn trả vào Google/Outlook Calendar.
- [ ] **T10.6** Trang "Dữ liệu của tôi" tuân thủ Nghị định 13/2023/NĐ-CP (tải lịch sử cá nhân, quản lý consent thông báo).
- [ ] **T10.7** AI Study Companion tạo flashcard/câu hỏi ôn tập từ e-book bạn đọc đang mượn hợp lệ.

---

## Mẫu Prompt Copy-Paste để giao từng Task cho AI

> **Quy tắc:** Luôn dán ngữ cảnh CodeGraph + chọn đúng 1 ID task từ bảng trên.

```text
Bạn là Senior Software Architect (Python FastAPI + React TypeScript + Azure Cloud).
Dự án: LibrarySystem - Nhóm Bốn Cuốn Sách (https://github.com/DylanHuynh04/LibrarySystem.git).
Hãy đọc `docs/ADVANCED_SYSTEM_DESIGN.md` và `docs/AI_DEV_TASKS.md`.

Trước khi sửa code, hãy chạy `codegraph init -y .` / `codegraph sync .` và dùng `codegraph impact` để kiểm tra ảnh hưởng.
Nếu task có UI React, bắt buộc tuân thủ `pbakaus/impeccable` (phong cách Thư viện Quốc gia, `PRODUCT.md`, `DESIGN.md`, chế độ Read & Operate, song ngữ EN/VI).
Nếu task liên quan Trợ lý đọc AI, bắt buộc áp dụng Principle of Least Privilege (chỉ đọc README/metadata công khai/chunks hợp lệ qua `ai_readonly_role`, cấm truy cập `users`, `fines`, `audit_logs`, password hay API ghi).

Nhiệm vụ lần này: CHỈ thực hiện duy nhất task [DIỀN MÃ TASK, vd: T1.1].
Ràng buộc:
- Giữ nguyên toàn bộ chính sách Request #2 và Lab 2 E-book trong bảng Policy (không hard-code).
- Sau khi làm xong, chạy `codegraph cycles .` (phải = 0 vòng lặp) và chạy test liên quan.
- Trả về danh sách file đã sửa/tạo, lệnh kiểm tra và tóm tắt ngắn gọn.
```
