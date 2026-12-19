# Đồ thị Phụ thuộc Mã nguồn (Code Dependency Graph)

> Được phân tích và trích xuất trực tiếp bằng công cụ **[colbymchenry/codegraph](https://github.com/colbymchenry/codegraph)** (v1.6.7 — Tree-sitter AST + SQLite Knowledge Graph) từ thư mục `.codegraph/codegraph.db` của dự án.

---

## 1. Thống kê chỉ mục CodeGraph (`codegraph status .`)

| Chỉ số | Giá trị thực tế |
| :--- | :--- |
| **Tổng số file Python đã lập chỉ mục** | `36` files (`35` files có symbol) |
| **Tổng số Nodes (AST Symbols)** | `547` (`256` import, `100` function, `55` method, `39` route, `36` file, `36` variable, `25` class) |
| **Tổng số Edges (Liên kết phụ thuộc)** | `1,419` (`472` contains, `385` imports, `253` calls, `184` references, `125` instantiates) |
| **Chi tiết 25 Classes** | `13` ORM Models (`core`, `catalog`, `circulation`) + `11` Services + `1` Exception (`BusinessError`) |
| **Chi tiết 39 Routes** | `main.py` (`1`), `auth.py` (`6`), `catalog.py` (`4`), `reader.py` (`7`), `circulation.py` (`9`), `admin.py` (`12`) |
| **Vòng lặp phụ thuộc (`codegraph cycles .`)** | **`0` vòng lặp** (`[OK] No circular imports found`) |

---

## 2. Sơ đồ Đồ thị Phụ thuộc giữa các Tầng (Layer Dependency Graph — Verified từ `codegraph.db`)

Sơ đồ dưới đây thể hiện chính xác luồng phụ thuộc `IMPORTS` / `CALLS` / `REFERENCES` / `INSTANTIATES` thực tế trong `.codegraph/codegraph.db`:

```mermaid
flowchart LR
    subgraph ENTRY["Entry, Seed & Tests"]
        RUN["run.py"]
        SEED["seed.py"]
        TESTS["tester/conftest.py<br/>test_system | test_user_flows | test_release"]
    end

    subgraph PL["Presentation Layer (app/routers/)"]
        MAIN["app/main.py<br/>(GET /health)"]
        DEPS["app/deps.py"]
        R_AUTH["routers/auth.py (6)"]
        R_CAT["routers/catalog.py (4)"]
        R_READ["routers/reader.py (7)"]
        R_CIRC["routers/circulation.py (9)"]
        R_ADM["routers/admin.py (12)"]
    end

    subgraph BL["Business Logic Layer (app/services/)"]
        S_EXC["exceptions.py (BusinessError)"]
        S_AUTH["auth_service.py"]
        S_CAT["catalog_service.py"]
        S_BOR["borrow_service.py"]
        S_RES["reservation_service.py"]
        S_FIN["fine_calculator.py"]
        S_CAL["calendar_service.py"]
        S_TRN["transfer_service.py"]
        S_ILL["ill_service.py"]
        S_DSH["dashboard_service.py"]
        S_POL["policy_service.py"]
        S_AUD["audit_service.py"]
    end

    subgraph DL["Data Access & Core Utilities"]
        M_CORE["models/core.py (6)"]
        M_CAT["models/catalog.py (2)"]
        M_CIRC["models/circulation.py (5)"]
        DB["app/database.py"]
        CFG["app/config.py"]
        CLK["app/clock.py"]
        UTL["app/utils.py"]
    end

    RUN --> SEED & MAIN
    TESTS --> SEED & MAIN & CLK & DB
    TESTS --> S_FIN & S_POL & S_RES

    MAIN --> R_AUTH & R_CAT & R_READ & R_CIRC & R_ADM & DB & S_EXC
    R_AUTH --> DEPS & S_AUTH & S_AUD & S_EXC & CFG
    R_CAT --> DEPS & S_CAT & S_POL & S_RES
    R_READ --> DEPS & S_BOR & S_CAT & S_FIN & S_ILL & S_POL & S_RES & S_EXC & CLK
    R_CIRC --> DEPS & S_BOR & S_FIN & S_ILL & S_RES & S_TRN & S_EXC & UTL
    R_ADM --> DEPS & S_AUD & S_CAL & S_CAT & S_DSH & S_ILL & S_POL & S_EXC
    DEPS --> S_AUTH & S_EXC & DB & CLK & UTL

    S_AUTH & S_CAT & S_BOR & S_RES & S_FIN & S_CAL & S_TRN & S_ILL & S_DSH & S_POL & S_AUD --> M_CORE & M_CAT & M_CIRC
    M_CORE & M_CAT & M_CIRC --> DB
    M_CIRC --> CLK
    DB --> CFG
    SEED --> M_CORE & M_CAT & M_CIRC & DB & CLK & UTL
```

> **Kiểm chứng kiến trúc `ARC-01` (từ `codegraph.db`)**:
> - Toàn bộ 5 router **không import** `models/catalog.py` hay `models/circulation.py` và **không gọi** `db.query(...)` trực tiếp.
> - Các router chỉ import `User` từ `models/core.py` (kèm `app/database.py` cho `Depends(get_db)`) để phục vụ khai báo type hint của FastAPI.
> - Phát hiện phụ thuộc phụ để lưu ý khi tách sang Hexagonal (`T1.1–T1.6`): `routers/auth.py` → `config.py`, `routers/circulation.py` → `utils.py`, `routers/reader.py` → `clock.py`.

---

## 3. Đồ thị Phụ thuộc Nội bộ Tầng Nghiệp vụ (`app/services/` & Core Utils)

```mermaid
flowchart TD
    BOR["borrow_service.py"] --> CAL["calendar_service.py"]
    BOR --> FIN["fine_calculator.py"]
    BOR --> RES["reservation_service.py"]
    BOR --> POL["policy_service.py"]
    BOR --> AUD["audit_service.py"]
    BOR --> EXC["exceptions.py"]
    BOR --> CLK["app/clock.py"]
    BOR --> UTL["app/utils.py"]

    TRN["transfer_service.py"] --> RES & POL & AUD & EXC & CLK
    RES --> POL & AUD & EXC & CLK

    AUTH["auth_service.py"] --> AUD & EXC & UTL
    AUTH --> CFG["app/config.py"]

    CAT["catalog_service.py"] --> AUD & EXC & UTL
    CAL --> AUD & EXC
    FIN --> AUD & EXC & CLK
    ILL["ill_service.py"] --> AUD & EXC & CLK
    POL --> AUD & EXC & CLK
    DSH["dashboard_service.py"] --> EXC & CLK
    AUD --> CLK
```

---

## 4. Quy tắc Ranh giới Kiến trúc khi Nâng cấp lên Hexagonal v2.0 (`T1.1` → `T1.6`)

Khi đội DEV tách dần từ `app/` sang `backend/src/`, **CodeGraph + `import-linter`** trong CI bắt buộc kiểm tra hướng mũi tên phụ thuộc luôn đi **vào trong tâm Hexagon**:

```mermaid
flowchart TB
    subgraph ALLOWED["Chiều IMPORT HỢP LỆ (ALLOW)"]
        IN["adapters/inbound/<br/>(FastAPI HTTP, Jobs)"] --> APP["application/use_cases/"]
        OUT["adapters/outbound/<br/>(SQLAlchemy, OIDC, Redis, Blob, ACS, LLM, ABC)"] --> PORTS["ports/ (inbound & outbound)"]
        APP --> PORTS
        APP --> DOM["domain/ (Entities, Rules, Enums)"]
        BOOT["bootstrap/ (DI Container)"] --> IN & OUT & APP
    end

    subgraph FORBIDDEN["Chiều IMPORT BỊ CẤM (FAIL CI)"]
        DOM2["domain/"] -.->|"CAM"| FW["FastAPI / SQLAlchemy / Azure SDK / LLM SDK"]
        APP2["application/"] -.->|"CAM"| OUT2["adapters/outbound/*"]
    end
```

---

## 5. Lệnh cập nhật lại CodeGraph khi sửa code

```bash
# Đồng bộ thay đổi mới vào .codegraph/codegraph.db
codegraph sync .

# Kiểm tra thống kê, vòng lặp và phạm vi ảnh hưởng trước khi mở PR
codegraph status .
codegraph cycles .
codegraph impact <symbol>
codegraph affected <files>
```
