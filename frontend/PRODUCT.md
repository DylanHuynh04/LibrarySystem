# LibrarySystem v2.0 — Product Context (`impeccable`)

## Product Purpose
Integrated multi-campus university library management system (**Nhóm Bốn Cuốn Sách**) serving 3 campuses (`CN10`, `CN03`, `CNNB`) and partner library **ĐH ABC**. Combines OPAC discovery, circulation desk operations, Lab 2 digital e-book licensing, demand forecasting, PWA barcode scanning, dynamic 60s QR reader cards, bilingual EN–VI support, and a least-privilege (PoLP) AI reading assistant.

## Primary Users & Modes
- **Mode:** *Read & Operate* (high legibility for long reading sessions, crisp tabular speed for librarians).
- **Readers (`STUDENT`, `LECTURER`):** Search print/e-books, reserve available copies, track loans/fines, read watermarked e-books, scan shelf barcodes, ask the PoLP AI assistant.
- **Librarians (`LIBRARIAN`):** Fast branch-scoped checkout/return, cross-branch transfers, hold expiry, unpaid fine collection, offline slip backdating, ILL CR-1 workflow.
- **Operations (`INVENTORY`, `ACCOUNTANT`, `ADMIN`):** 5-state inventory reconciliation, add books, analytics/forecasting dashboard, CSV export, dynamic policies, CR-2 priority toggle, holidays, partner status & Circuit Breaker, AuditLog.

## Anti-Goals
- No generic purple/neon gradients, no heavy glassmorphism, no nested card clutter.
- No hardcoded Vietnamese or English strings inside components (strict `locales/vi.json` & `locales/en.json`).
- No AI-initiated write actions or access to private tables.
