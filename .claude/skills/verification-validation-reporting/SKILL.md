---
name: verification-validation-reporting
description: Builds test cases and acceptance criteria, reviews evidence against R-01..R-12, applies status labels and guard-banding with uncertainty, and produces milestone status reports, the V&V report and Design Document/Report sections. Invoke when writing reports/ (engineering_review_M1.md, verification_validation_report.md, design_document.md, design_report.md) or deciding pass/fail/blocked for any requirement.
---

# Verification, validation and reporting

## Purpose / when to invoke
- Milestone reports (V2.1.10 format), engineering reviews, V&V report, Design Document (pre-build) and Design Report (post-test).
- Any pass/fail/blocked decision on a requirement or gate.

## Required inputs and authoritative sources
- `requirements/requirements_matrix.csv` (RTM), evidence files under `calculations/output/`, `simulation/results/`, `test/raw_data/`, `test/processed/`.
- Gate definitions (V2.0.16) and stage criteria (V2.0.13).
- Course deliverable naming: `Group<no>_DesignDocument.pdf`, `Group<no>_DesignReport.pdf`.

## Procedure
1. For each requirement: list evidence by type (analysis, simulation, inspection, test) and confirm the file exists and is the raw/regenerable source.
2. Apply label: CALCULATED/SIMULATED/MEASURED for values; VERIFIED (by method) only when the acceptance criterion is met with appropriate evidence; else OPEN-BLOCKED.
3. Guard-band with uncertainty: PASS only if |result − nominal| + U ≤ limit (or result + U ≤ max). Ambiguous → OPEN, not PASS.
4. Comparison table per block: analytical, simulated, measured, abs diff, % diff, discrepancy sources, uncertainty, pass/fail (10.2). Same reference planes only.
5. Staged tests: Stage 1b ≥ 9/10 complete correct decodes; Stage 2 ≥ 8/10, supervised; log every trial text.
6. Milestone report sections: Status; Work completed (files); Engineering results with labels; Requirement impact; Sources; Risks/limitations; Next actions + human decisions.
7. Include the Prototype-vs-Flight statement and AI-usage declaration in reports.
8. Never hide failed tests; preserve failed runs with diagnosis.

## Key equations (units)
- Frequency: e = f_meas − 146.850000 MHz (Hz); PASS if |e| + U_f ≤ 1000 Hz.
- Power: P_port + U_P ≤ +10 dBm. Spur: L_dBc + U ≤ −40 dBc.
- Decode ratio k/10 vs threshold.
- Failure modes: "design complete" without artifacts; simulation reported as measurement; scenario link budget reported as compliance; ignoring uncertainty; omitting noise-floor limitation.

## Tools / outputs
- `py tools/run_regression.py` (attach the timestamped summary), `py -m pytest calculations/tests -q`, pandas for RTM summaries, matplotlib plots with status labels.
- Outputs: `reports/engineering_review_M1.md`, `reports/verification_validation_report.md`, `reports/design_document.md`, `reports/design_report.md`.

## Acceptance criteria / OPEN-BLOCKED
- G12 only when every R-01..R-12 has pass/fail/blocked with evidence path.
- Forced OPEN-BLOCKED: R-09 (Appendix C null), all Test-method requirements until MEASURED, loop filter (no ADIsimPLL), ERC/DRC (no KiCad).

## Safety / escalation
- Declaring final compliance with missing Appendix C or measurement evidence requires owner/TA decision — default is OPEN (V2.1.9).

## Master Brief links
[Brief](../../../CubeSat_CW_Transmitter_Claude_Code_Brief_V2.1.md): sections 10.2, 14, 16, V2.0.13, V2.0.15, V2.0.16, V2.1.10.

## Self-review checklist
- [ ] Every claim has a status label and evidence path.
- [ ] Uncertainty applied to pass/fail.
- [ ] Failed/blocked items visible, not buried.
- [ ] Report format follows V2.1.10.
- [ ] Prototype-vs-flight and AI-use statements present.

## Worked check (M1) — CALCULATED, labelled sample input
Sample (not a measurement): f_meas = 146.850400 MHz, U = 50 Hz → |e| + U = 450 Hz ≤ 1000 Hz → would be PASS (R-02, by test). Sample decode log 8/10 in Stage 1b → **FAIL** (needs ≥ 9/10); the same 8/10 in Stage 2 → PASS. Current real status of all Test-method requirements: **OPEN** (no measurements).
