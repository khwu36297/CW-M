---
name: requirements-traceability
description: Maintains the R-01..R-12 Requirements Traceability Matrix, assumptions register, source citations and status labels for the CubeSat CW transmitter. Invoke when creating or updating requirements/requirements_matrix.csv, logging an assumption or source conflict, or checking whether a requirement's evidence justifies its status.
---

# Requirements traceability (RTM, assumptions, sources)

## Purpose / when to invoke
- Creating or editing `requirements/requirements_matrix.csv` or `requirements/assumptions_register.md`.
- A new course PDF revision, TA/operator answer, or owner decision arrives.
- Any report states a requirement as PASS/VERIFIED: check the evidence first.
- Before any gate review (G0, G1, G12 in V2.0.16).

## Required inputs and authoritative sources (priority order, V2.0.1)
1. Course PDF `docs/source/Design_Instruction_v1.0_2026-11-28.pdf` (controls requirements; quote section/page).
2. Master Brief (owner choices and process; must not override the PDF).
3. Official datasheets (`research/datasheet_register.csv`, `research/source_register.md`).
4. `calculations/design_parameters.json` (single source of truth for numeric values and their status).

## Procedure
1. Extract every requirement from the PDF with section/page. Keep IDs R-01..R-12 unchanged; never renumber. Derived atomic requirements get suffixes (e.g. R-08.a) that point to a parent.
2. RTM columns exactly (V2.0.2): `ID, exact_requirement, source_document, source_section_page, interpretation, design_block, verification_method, test_procedure, acceptance_criterion, evidence_path, status, owner, notes`.
3. For each row, check: the acceptance criterion is numeric and measurable; the verification method matches the PDF (Test / Analysis / Inspection); `evidence_path` points to a real file or is blank.
4. Assign status using only: SPECIFIED, PROPOSED, CALCULATED, SIMULATED, MEASURED, VERIFIED (state by analysis/simulation/inspection/test), OPEN-BLOCKED.
5. Cross-check each numeric value in the RTM against `design_parameters.json`; mismatches are defects. Do not duplicate numbers where a pointer suffices.
6. Log every assumption in `assumptions_register.md`: ID, statement, reason, impact, validation method, owner, status.
7. Log source conflicts (PDF vs brief vs datasheet) quoting both locations; do not reconcile silently. Escalate if compliance is affected.
8. Link risks to `requirements/risk_fmea_register.md` and changes to `requirements/engineering_change_log.md`.

## Key checks / equations and common failure modes
- Frequency tolerance in ppm: tol_ppm = Δf / f_c × 10^6 (Hz/Hz).
- dBc ↔ absolute: P_spur(dBm) = P_carrier(dBm) + L(dBc).
- Failure modes: marking R-09 PASS from a sensitivity scenario; citing the brief instead of the PDF page; using a schematic value as "VERIFIED"; "approximately 5 ms" rise/fall and 99 % OBW method left undefined (keep as OPEN interpretation, V2.1.11).

## Tools / scripts and outputs
- pandas to validate the CSV (`py -c "import pandas as pd; pd.read_csv('requirements/requirements_matrix.csv')"`): 12 base rows, no blank `acceptance_criterion`, status within allowed set.
- Outputs: `requirements/requirements_matrix.csv`, `requirements/assumptions_register.md`, `requirements/interface_control_document.md`, `requirements/risk_fmea_register.md`.

## Acceptance criteria / OPEN-BLOCKED triggers
- G1 passes only when all 12 rows have source page, method, criterion and status, and all open inputs are logged.
- Force OPEN-BLOCKED: R-09 while Appendix C fields are null; any Test-method requirement with no MEASURED raw data in `test/raw_data/`; R-10 until physical assembly inspection.

## Safety / escalation
- Changing any requirement, message, frequency, USB dial (146.849300 MHz), tone (700 Hz) or MCU/synthesizer choice requires owner/TA approval (V2.1.9). Record via `engineering-change-review`.

## Master Brief links
[Brief](../../../CubeSat_CW_Transmitter_Claude_Code_Brief_V2.1.md): sections 2, V2.0.1, V2.0.2, V2.0.15, V2.0.16, V2.0.18, V2.1.2 A, V2.1.11.

## Self-review checklist
- [ ] IDs R-01..R-12 unchanged; every row cites PDF section/page.
- [ ] Every status label is from the allowed set and backed by an existing evidence file.
- [ ] Numbers match `design_parameters.json`.
- [ ] New assumptions and conflicts logged with owner.
- [ ] No requirement shown as compliant without MEASURED or analysis evidence appropriate to its method.

## Worked check (M1) — CALCULATED, sample
R-02 row: f_c = 146.850000 MHz, Δf = ±1 kHz → tol = 1000 / 146.85e6 × 1e6 ≈ **6.81 ppm**. The TCXO target (±0.5 ppm, about ±73.4 Hz) is one contribution only. Status of R-02 stays **OPEN** (Test method; no measurement yet). Acceptance criterion text: "|f_meas − 146.850000 MHz| + U_meas ≤ 1 kHz".
