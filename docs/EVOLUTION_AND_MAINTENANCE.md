# Lab Stage 05: Software Evolution & Maintenance Guide — LibrarySystem

> **Project:** Multi-Branch Library Management System (`LibrarySystem` — Team *Bốn Cuốn Sách*)  
> **Architecture:** 3-Layer Monolith (`app/routers/` + `app/templates/` → `app/services/` → `app/models/` + `app/database.py`)  
> **Stack:** Python 3.11, FastAPI, SQLAlchemy ORM, SQLite (PostgreSQL-ready), Jinja2

This document serves two purposes:
1. **Lab Stage 05 Reference & Report Guide**: Maps software evolution and all four maintenance categories (*Corrective, Adaptive, Perfective, Preventive*) directly to real findings in the `LibrarySystem` codebase.
2. **Step-by-Step Execution Playbook**: Provides concrete, prioritized tasks so you can systematically maintain and evolve the system without introducing regressions.

---

## 1. Current System Baseline (Audit Summary)

Before changing code, every maintenance cycle begins with understanding what exists and what gaps remain:

- **Completed Core**: 3-layer separation (`routers`, `services`, `models`), 13 ORM tables, dynamic `Policy` table, branch-specific `Holiday` calendar, `AuditLog` trail, HMAC cookie auth, and `seed.py` sample data.
- **Known Gaps (from `docs/HANDOVER.md` & code audit)**:
  - **No automated test suite (`tests/`)**: `pytest` is listed in `requirements.txt`, but no unit or integration tests exist yet.
  - **No schema migration tool**: `app/main.py` relies on `Base.metadata.create_all(bind=engine)`, so schema changes require dropping/recreating `library.db`.
  - **Subtle business-logic & authorization edge cases** in `BorrowService`, `TransferService`, `CatalogService`, `ILLService`, and `FineCalculator` (detailed in Section 2).
  - **Environment & security hardening needed** for production/cloud deployment (`SECRET_KEY` fallback, no session expiry, no CSRF token, no PostgreSQL driver in `requirements.txt`).

---

## 2. The Four Maintenance Categories (Applied to `LibrarySystem`)

### 2.1 Corrective Maintenance (Fixing Defects Discovered After Release)

These are real defects/edge-case bugs identified in the current codebase:

| ID | Location | Defect Description | Fix Strategy |
| :--- | :--- | :--- | :--- |
| **COR-1** | `app/services/borrow_service.py` (`return_book`, L198–204) | `closed_dates` is queried for the **return branch** (`librarian.branch_code`), but `branch_closed_weekday` reads `copy.branch.closed_weekday` (the **owning branch**). On cross-branch returns where branches have different weekly closed days, late days are miscalculated. | Query `Branch` for `librarian.branch_code` (or reuse a shared helper in `CalendarService.build_closed_predicate(db, branch_code)`). |
| **COR-2** | `app/services/transfer_service.py` (`keep_at_return_branch`, L159–160) | Directly sets `copy.status = "AVAILABLE"` instead of checking the reservation queue. If a reader placed a hold at `from_branch_code` while the book was in transit, it skips them (unlike `confirm_received` at L115–117). | Call `ReservationService.assign_next_or_release_copy(db, copy, librarian.user_code)` before committing. |
| **COR-3** | `app/services/catalog_service.py` (`mark_copy_lost`, L98–127) | Only checks `if copy.status == "LOST"`. According to the Copy State Machine (`README.md`), only `AVAILABLE` copies should transition directly to `LOST` during inventory, or active `Loan`/`Reservation`/`TransferRequest` records become orphaned. | Restrict `mark_copy_lost` to `AVAILABLE` copies (or explicitly handle/close active holds/loans with proper business rules). |
| **COR-4** | `app/routers/circulation.py` (`circulation_desk`, L82–89) & `app/services/fine_calculator.py` (`pay_fine`, L88–114) | The `/desk` page lists unpaid fines across **all** branches, and `pay_fine` allows a `LIBRARIAN` from one branch (e.g., `CN03`) to collect fines belonging to another branch (`CN10`). | Filter `unpaid_fines` on `/desk` by `librarian.branch_code` and enforce branch ownership for `LIBRARIAN` in `FineCalculator.pay_fine` (while keeping global access for `ACCOUNTANT` and `ADMIN`). |
| **COR-5** | `app/services/ill_service.py` (`create_request`, L34–64) | Does not verify that `branch_code` exists in `Branch` (unlike `ReservationService.reserve_book`). Invalid input would trigger a raw SQL `IntegrityError` instead of a clean `BusinessError`. | Validate `db.query(Branch).filter(Branch.code == branch_code).first()` and raise `BusinessError(..., 400/404)`. |

---

### 2.2 Adaptive Maintenance (Adapting to New Environments)

Modifying the system to run reliably across OSes, containers, cloud hosts, and PostgreSQL:

1. **Database Portability & Migrations (`SQLite` → `PostgreSQL` + `Alembic`)**
   - `app/config.py` already supports `DATABASE_URL`, but `requirements.txt` lacks a PostgreSQL driver (e.g., `psycopg[binary]>=3.1`).
   - Replace `Base.metadata.create_all` schema evolution with **Alembic** migrations so future table/column additions preserve existing production data.
2. **Environment Configuration & Security Hardening**
   - Add `.env.example` documenting `DATABASE_URL`, `SECRET_KEY`, `COOKIE_SECURE`, and `SESSION_TTL_HOURS`.
   - Update `AuthService.create_session_token` (`app/services/auth_service.py`) to include an expiration timestamp (`exp`) and update `app/routers/auth.py` so `secure` cookie flag is configurable for HTTPS deployments.
3. **Containerization & Health Checks**
   - Add a `GET /health` endpoint (verifying app + DB connectivity `SELECT 1`) for load balancers and container orchestrators.
   - Add `Dockerfile` and `docker-compose.yml` (FastAPI app + PostgreSQL service) for reproducible deployment across Windows/Linux/cloud.

---

### 2.3 Perfective Maintenance (Performance & New User Requirements)

Enhancing system value, responsiveness, and operator capabilities:

1. **Automated Hold Expiration (`ReservationService.expire_holds`)**
   - Currently triggered only manually via `POST /reservations/expire` in `app/templates/desk.html`.
   - Perfective improvement: schedule periodic background execution (e.g., lifespan task) or auto-expire stale `READY_FOR_PICKUP` records before reservation/availability checks.
2. **Search Scalability & Benchmarking (`< 1s` target)**
   - Create `seed_large.py` (50,000 books / 200,000 copies as planned in `docs/HANDOVER.md`) to benchmark `CatalogService.search_books`.
   - `CatalogService.search_books` currently uses `.contains(tok)` (`LIKE '%tok%'`) and returns `limit=50` without pagination. Upgrade to SQLite FTS5 / PostgreSQL `GIN` trigram indexes and add page/offset pagination.
3. **Catalog & User Management UI (Closing Operational Gaps)**
   - Add Admin/Inventory CRUD endpoints & screens for creating/editing `Book` and `Copy` records (currently only possible via `seed.py`).
   - Add Admin user management (create/deactivate accounts, reset passwords) and self-service password change.
   - Add pagination/filtering to `/inventory` and `/admin/audit-logs` (both currently hard-capped at `.limit(200)`).

---

### 2.4 Preventive Maintenance (Refactoring & Reducing Technical Debt)

Improving maintainability, testability, and safety before future changes:

1. **Build the Automated Test Suite (`tests/`)**
   - Follow `docs/HANDOVER.md`:
     - `tests/conftest.py`: isolated SQLite test DB + `app.clock.set_mock_now()` fixture.
     - `tests/test_fine_calculator.py`: unit tests for all boundary cases (0 days, 1 open day, 100 days cap `200,000đ`, >100 days, lecturer `0đ` + `THI_DUA`, holidays skipped).
     - `tests/test_circulation.py`: checkout limits (4/20), idempotency key replay, cross-branch return, offline return note validation, lecturer renewal.
     - `tests/test_reservations.py`: queue FIFO vs CR-2 `lecturer_priority_enabled`, 3-day expiration, `PENDING_TRANSFER` flow.
     - `tests/test_rbac_and_ill.py`: branch isolation for `LIBRARIAN`, role guards (`403`), CR-1 ILL state transitions & `PAUSED` partner blocking.
2. **Eliminate Duplicated Business Logic**
   - **Renewal Eligibility Duplication**: `app/routers/reader.py` (`my_loans_page`, L54–67) duplicates the exact rules in `BorrowService.renew_loan` (`app/services/borrow_service.py`, L314–343). Extract `BorrowService.get_renewable_loan_ids(db, user, loans, cfg, today)` so UI and service never drift apart.
   - **Calendar Predicate Duplication**: `BorrowService.return_book` manually builds `is_closed_fn` instead of reusing `CalendarService` directly. Centralize in `CalendarService`.
3. **Replace Magic Strings with Enums & Add Tooling**
   - Define `StrEnum` constants for `CopyStatus`, `LoanStatus`, `ReservationStatus`, `ILLStatus`, and `UserRole`.
   - Add CSRF protection for HTML form POST routes.
   - Add `ruff` linting + GitHub Actions CI workflow (`.github/workflows/ci.yml`) to run `pytest` and `ruff` automatically on every commit.

---

## 3. Software Evolution & Re-engineering Roadmap

As user load, branch count, and institutional integration needs grow, evolve `LibrarySystem` in three deliberate phases rather than premature rewrites:

```mermaid
flowchart LR
    P1["Phase 1: Stabilize Monolith<br/>(T0.1-T0.3: Tests, COR-1..5, StrEnum)"] --> P2["Phase 2: Hexagonal & Cloud Ready<br/>(T1-T3, T9: Ports, Alembic, Postgres, Docker, OIDC, React)"]
    P2 --> P3["Phase 3: Advanced Capabilities<br/>(T4-T8, T10: PWA, E-book Lab 2, Notify, Forecast, AI PoLP)"]
```

- **Phase 1 — Stabilize the 3-Layer Monolith (Immediate)**:
  - Implement `tests/` suite, fix `COR-1`..`COR-5`, and deduplicate `BorrowService`/`CalendarService` logic.
- **Phase 2 — Production Readiness & Integration (Medium-term)**:
  - Adopt Alembic + PostgreSQL + Docker.
  - Add versioned JSON API (`/api/v1/...`) alongside Jinja2 SSR so mobile apps or barcode scanners can integrate cleanly.
  - Integrate real university SSO (OAuth2/OIDC) instead of local password login, and real HTTP/REST adapters for partner library ILL instead of local-only `PartnerLibrary` rows.
- **Phase 3 — System Re-engineering (When Scale Demands)**:
  - Offload catalog search to a dedicated search engine (PostgreSQL FTS/`pg_trgm` or Meilisearch) if catalog grows beyond hundreds of thousands of records.
  - Extract background jobs (overdue notifications, hold expiry sweeps, report exports) into a separate worker queue (Celery/RQ/Dramatiq).
  - Split high-traffic bounded contexts (Catalog vs. Circulation) only if independent scaling or team autonomy requires it.

---

## 4. Step-by-Step Guide to Execute Maintenance Safely

Follow this workflow for every maintenance task (the **Red → Green → Refactor → Verify** loop):

1. **Set up your isolated environment & verify baseline**
   - Create `.venv`, install `requirements.txt`, and run `python seed.py` to confirm the app starts cleanly.
2. **Write a failing test first (especially for Corrective & Preventive work)**
   - Reproduce `COR-1` or `COR-2` in `pytest` using `app.clock.set_mock_now()` before editing service code.
3. **Apply minimal, single-layer edits**
   - Business rules belong in `app/services/`; HTTP/redirect handling belongs in `app/routers/`; schema changes belong in `app/models/` + migrations.
4. **Update `AuditLog` coverage if adding/changing state transitions**
   - Ensure every mutating operation records `AuditService.log(...)`.
5. **Run the full test suite & manual smoke check**
   - Run `pytest` and verify affected flows in the browser before committing.
