# BOM files

- **`bom.csv` = `bom_from_schematic.csv` (byte-identical) / `bom_from_schematic.md`**: the ONE authoritative board BOM (ECR-023), generated from the schematic catalogue by `py tools/gen_bom.py` (ES-only audit included; checked in the regression and by `test_bom_generated_and_es_only`).
- `es_lookup_2026-12-16.json`: dated ES listing evidence from `py tools/es_lookup.py` (exact-MPN lookups).
- `es_stock_check_2026-12-16.md`, `es_availability.md`: earlier ES searches and availability notes.
- **`bom_open_items.md`** (generated): fitted lines whose datasheet is not yet on file/read (the former "TBD" datasheet fields).
- `legacy/bom_manual_M2_DEPRECATED.csv`: the hand-written M1/M2 summary, **DEPRECATED, not for procurement**, frozen (SHA-256 and ES P/N consistency checked by `gen_bom.py --check`, which runs in the pre-commit check and the regression).
