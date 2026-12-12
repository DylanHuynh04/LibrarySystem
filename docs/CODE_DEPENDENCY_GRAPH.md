# Đồ thị Phụ thuộc Mã nguồn (Code Dependency Graph)

> Được phân tích và trích xuất trực tiếp bằng công cụ **[colbymchenry/codegraph](https://github.com/colbymchenry/codegraph)** (v1.6.7 — Tree-sitter AST + SQLite Knowledge Graph) từ thư mục `.codegraph/codegraph.db` của dự án.

---

## 1. Thống kê chỉ mục CodeGraph (`codegraph status .`)

| Chỉ số | Giá trị thực tế |
| :--- | :--- |
| **Tổng số file Python đã lập chỉ mục** | `36` files (`35` files có symbol) |
| **Tổng số Nodes (AST Symbols)** | `547` (`256` import, `100` function, `55` method, `39` route, `36` file, `36` variable, `25` class) |
| **Tổng số Edges (Liên kết phụ thuộc)** | `1,419` (`472` contains, `385` imports, `253` calls, `184` references, `125` instantiates) |
| **Vòng lặp phụ thuộc (`codegraph cycles .`)** | **`0` vòng lặp** (`[OK] No circular imports found`) |

---

## 2. Sơ đồ Đồ thị Phụ thuộc giữa các Tầng (Layer Dependency Graph)

Sơ đồ dưới đây thể hiện chính xác luồng phụ thuộc `CALLS` / `IMPORTS` giữa các module thực tế trong `.codegraph/codegraph.db`:

```mermaid
flowchart LR
    subgraph ENTRY["Entry & Seed & Tests"]
        RUN["run.py"]
        SEED["seed.py"]
        TESTS["tester/conftest.py<br/>test_system.py | test_user_flows.py | test_release.py"]
    end

    subgraph PL["Presentation Layer (app/routers/)"]
        MAIN["app/main.py"]
        DEPS["app/deps.py"]
        R_AUTH["routers/auth.py"]
        R_CAT["routers/catalog.py"]
        R_READ["routers/reader.py"]
        R_CIRC["routers/circulation.py"]
        R_ADM["routers/admin.py"]
    end

    subgraph BL["Business Logic Layer (app/services/)"]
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
        M_CORE["models/core.py"]
        M_CAT["models/catalog.py"]
        M_CIRC["models/circulation.py"]
        DB["app/database.py"]
        CFG["app/config.py"]
        CLK["app/clock.py"]
        UTL["app/utils.py"]
    end

    RUN --> SEED
    RUN --> MAIN
    TESTS --> SEED & MAIN & CLK & DB
    TESTS --> S_FIN & S_POL & S_RES

    MAIN --> R_AUTH & R_CAT & R_READ & R_CIRC & R_ADM & DB
    R_AUTH --> DEPS & S_AUTH & S_AUD
    R_CAT --> DEPS & S_CAT & S_POL & S_RES
    R_READ --> DEPS & S_BOR & S_CAT & S_FIN & S_ILL & S_POL & S_RES
    R_CIRC --> DEPS & S_BOR & S_FIN & S_ILL & S_RES & S_TRN
    R_ADM --> DEPS & S_AUD & S_CAL & S_CAT & S_DSH & S_ILL & S_POL
    DEPS --> S_AUTH & DB

    S_AUTH & S_CAT & S_BOR & S_RES & S_FIN & S_CAL & S_TRN & S_ILL & S_DSH & S_POL & S_AUD --> M_CORE & M_CAT & M_CIRC
    M_CORE & M_CAT & M_CIRC --> DB & CLK
    DB --> CFG
    S_AUTH & S_CAT & S_BOR --> UTL
    SEED --> M_CORE & M_CAT & M_CIRC & DB & CLK & UTL
```

---

## 3. Đồ thị Phụ thuộc Nội bộ Tầng Nghiệp vụ (`app/services/`)

```mermaid
flowchart TD
    BOR["borrow_service.py"] --> CAL["calendar_service.py"]
    BOR --> FIN["fine_calculator.py"]
    BOR --> RES["reservation_service.py"]
    BOR --> POL["policy_service.py"]
    BOR --> AUD["audit_service.py"]

    TRN["transfer_service.py"] --> RES
    TRN --> POL
    TRN --> AUD

    RES --> POL
    RES --> AUD

    AUTH["auth_service.py"] --> AUD
    CAL --> AUD
    CAT["catalog_service.py"] --> AUD
    FIN --> AUD
    ILL["ill_service.py"] --> AUD
    POL --> AUD
```

> **Kiểm chứng kiến trúc**: Toàn bộ các module trong `app/routers/` chỉ gọi xuống `app/services/` và `app/deps.py`, không phụ thuộc vòng và không gọi trực tiếp hàm truy vấn dữ liệu ở tầng dưới.

---

## 4. Lệnh cập nhật lại CodeGraph khi sửa code

```bash
# Đồng bộ thay đổi mới vào .codegraph/codegraph.db
codegraph sync .

# Kiểm tra thống kê và vòng lặp phụ thuộc
codegraph status .
codegraph cycles .
```

