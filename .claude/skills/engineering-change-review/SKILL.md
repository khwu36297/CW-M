---
name: engineering-change-review
description: Performs impact analysis for any proposed change to parameters, parts, topology, firmware, layout or requirements - identifies affected artifacts and requirements, defines and runs the regression set, records approval and revision history in requirements/engineering_change_log.md. Invoke before editing calculations/design_parameters.json, substituting a part, changing a frozen design, or accepting a TA/owner decision.
---

# Engineering change review

## Purpose / when to invoke
- Any edit to `calculations/design_parameters.json` (single source of truth).
- Part substitution, topology change, board split change, firmware behaviour change, stack-up change.
- Incorporating a new course PDF revision, TA ruling, or Appendix C data.

## Required inputs and authoritative sources
- Proposed change and its reason/source.
- RTM, assumptions register, risk/FMEA register, ICD, BOM.
- Regression mapping (V2.0.11).

## Procedure
1. Open an ECR entry in `requirements/engineering_change_log.md`: ID, date, requester, description, reason, source.
2. Classify: (a) routine engineering (autonomous, PROPOSED), (b) needs owner/TA/operator approval (V2.1.9 list: requirement/frequency/message/interface, MCU, synthesizer, ES rule, purchases, fabrication release, OTA, scoring deviation).
3. Impact analysis: affected requirements (R-IDs), blocks, files (scripts, sims, schematics, layout, firmware, BOM, procedures, reports), gates to re-open.
4. Regression set from mapping: ref/divider/register → frequency plan + registers; loop R/C/Kvco/Icp → PLL + Monte Carlo; filter parts → S-params + harmonic rejection; PA → bias/stability/harmonics; regulator/load → power budget/thermal; Morse/envelope → timing tests + golden; stack-up → impedance + layout review.
5. Apply change on a branch where git is used; update the JSON once (no duplicated constants).
6. Run `py -m pytest calculations/tests -q` and `py tools/run_regression.py`; attach `simulation/results/regression/<timestamp>/` path; compare before/after.
7. Update status labels (evidence that depended on old values becomes stale → OPEN until rerun).
8. Record approval (name/role/date) or "pending"; do not merge/release pending changes.

## Common failure modes
- Editing a constant in one script but not the JSON; stale plots in reports.
- Treating a convenient alternative (e.g. integer-N reference) as approved because tests pass.
- Losing previous results by overwriting; no revision bump.

## Tools / outputs
- Git 2.56.1 (if repo initialized; otherwise record file hashes), `tools/run_regression.py`, pytest.
- Outputs: `requirements/engineering_change_log.md`, updated RTM/assumptions/risk registers, regression folder.

## Acceptance criteria / OPEN-BLOCKED
- Change CLOSED only when: impact listed, regression passed (or failures diagnosed), affected statuses updated, approval recorded where required.
- OPEN-BLOCKED: approval pending; required tool missing for a regression item (record which).

## Safety / escalation
- Changes affecting compliance, safety, purchases, fabrication or OTA stop for human approval. Never delete user files or previous evidence.

## Master Brief links
[Brief](../../../CubeSat_CW_Transmitter_Claude_Code_Brief_V2.1.md): sections V2.0.1 (conflicts), V2.0.11 (regression automation), V2.0.15, V2.1.7, V2.1.9.

## Self-review checklist
- [ ] ECR logged with reason and source.
- [ ] Approval class decided correctly.
- [ ] All affected artifacts listed and regenerated.
- [ ] Regression run archived with timestamp.
- [ ] Stale evidence downgraded.

## Worked check (M1) — CALCULATED, labelled sample change
Sample ECR: "25 MHz → 24 MHz TCXO". With R = 10: f_PFD = 2.4 MHz, N = 2349.6 / 2.4 = **979** (integer-N). Impact: frequency plan, registers, error budget, loop filter (PFD 25→2.4 MHz changes loop design/spurs), TCXO BOM line, PLL footprint, firmware register table, R-02/R-08 evidence. Class: needs owner approval + datasheet PFD/N limits + ES availability; status PROPOSED only.
