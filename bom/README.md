# BOM files

- **`bom_from_schematic.csv` / `.md`**: the authoritative board BOM, generated from the schematic catalogue by `py tools/gen_bom.py` (ES-only audit included; checked in the regression and by `test_bom_generated_and_es_only`).
- `es_lookup_2026-12-16.json`: dated ES listing evidence from `py tools/es_lookup.py` (exact-MPN lookups).
- `es_stock_check_2026-12-16.md`, `es_availability.md`: earlier ES searches and availability notes.
- `bom.csv`: the earlier procurement summary (M1/M2). Kept for history; superseded by `bom_from_schematic.csv` for the cw_tx board.
