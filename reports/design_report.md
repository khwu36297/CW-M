# Group<no> — Design Report (TEMPLATE, post-test)

**Status:** template only. It is filled in after Stage 1/2 testing (course s6.2). Submit it as `Group<no>_DesignReport.pdf`. The group number is still OPEN (A-06).

> Prototype vs flight hardware: this is an educational engineering prototype and is not space-qualified or flight-qualified.

## 1. Summary of the final design and changes from the Design Document
- Table of ECRs taken from `requirements/engineering_change_log.md` that were raised after the Design Document was submitted.

## 2. Construction
- Photographs of each board and of the assembled transmitter.
- As-built schematics (KiCad PDF export) and the PCB revision.
- Final BOM and sourcing record: `bom/bom.csv`, plus ES listing evidence and dates. Note the ADF4351 exception (ECR-002).

## 3. Measurement results per block: calculated vs simulated vs measured

Use one table per block: BPF, LPF, PA, antenna/matching, RF switch. Columns:

| Quantity | Calculated | Simulated (tool, model) | Measured (instrument, setup) | Abs diff | % diff | Likely cause | Pass/fail |
|---|---|---|---|---|---|---|---|

Compare only at the same reference planes. State de-embedding and uncertainty.

## 4. System test results against R-01..R-12

| ID | Requirement | Measured value ± U | Evidence file | Pass/fail |
|---|---|---|---|---|
| R-01 … R-12 | (from `requirements/requirements_matrix.csv`) | | `test/raw_data/…` | |

Stage scores: 1a (R-02, R-06, R-07, R-08, R-11); 1b __/10; 2 __/10.

## 5. Problems found and how they were solved
Use the anomaly log: symptom → root cause → corrective action → retest evidence.

## 6. Conclusion and recommendations

## 7. References and appendices
- Source code ZIP or repository link, with firmware version and SHA-256 of the binary (`firmware/BUILD_INFO.md`).
- Datasheets with revisions (`research/datasheet_register.csv`).
- Citations for any external circuits, libraries and reference designs (course s10.6).
- **AI tool declaration (course s10.6):** Claude Code (Anthropic) assisted with requirements traceability, calculation scripts, register generation, firmware drafting, documentation and component-listing research. All values were checked by the team, and all measurements were made by the team.
