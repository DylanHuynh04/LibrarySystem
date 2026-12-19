# LibrarySystem v2.0 — National Library Design System (`impeccable`)

## Aesthetic Direction
**National Library Editorial & Heritage** — inspired by archival reading rooms and modern OPAC portals. Calm, authoritative, spacious, and unmistakably legible across Vietnamese diacritics and English prose.

## Color Tokens (Light Paper & Evening Reading)
### Light Paper (Default)
- `--bg-paper`: `#FAF8F4` (warm archival paper canvas)
- `--bg-surface`: `#FFFFFF` (crisp sheets, tables, drawers)
- `--bg-subtle`: `#F2EEE6` (table headers, quiet wells)
- `--border-hairline`: `#E5E0D5` (1px editorial dividers instead of heavy shadows)
- `--ink-primary`: `#1B2430` (Ink Navy — WCAG AAA on paper)
- `--ink-secondary`: `#4B5563`
- `--brand-oxford`: `#1B3B5F` (Royal Library Blue — primary actions & headers)
- `--brand-oxford-hover`: `#142D49`
- `--accent-brass`: `#9E7B3B` (Archival Brass — restrained active tabs, emblems, dividers)

### Evening Reading (Dark Mode)
- `--bg-paper`: `#131820`
- `--bg-surface`: `#1B222D`
- `--bg-subtle`: `#232C3A`
- `--border-hairline`: `#2F3A4A`
- `--ink-primary`: `#F1EDE4`
- `--ink-secondary`: `#B4B9C2`
- `--brand-oxford`: `#6FA0D6`
- `--accent-brass`: `#C9A45A`

### Semantic Copy & Status Colors
- `AVAILABLE` / `ACTIVE` / `OK`: `#1F6F4A`
- `HELD` / `READY_FOR_PICKUP`: `#1D4ED8`
- `ON_LOAN` / `PENDING`: `#B45309`
- `IN_TRANSIT` / `PENDING_TRANSFER`: `#6D28D9`
- `LOST` / `OVERDUE` / `REJECTED` / `CIRCUIT_OPEN`: `#B91C1C`

## Typography (Vietnamese Diacritics First)
- **Display & Headings:** `'Newsreader', Georgia, serif`
- **UI Body & Tables:** `'Be Vietnam Pro', 'Inter', system-ui, sans-serif`
- **Barcodes, ISBN, User Codes, Numeric Columns:** `'JetBrains Mono', monospace` with `font-variant-numeric: tabular-nums`
