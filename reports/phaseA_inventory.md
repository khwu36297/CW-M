# Phase A — Inventory (Work Order "Complete Design & Full Software Verification")

Date 2026-12-16. Status vocabulary: PASS / PASS WITH CONDITIONS / BLOCKED / NOT STARTED / NOT APPLICABLE.

## 1. Repository state

| Item | Value |
|---|---|
| Baseline (untouched) | `master` = `e7b855e` (ECR-008) |
| Working branch | **`wip/design-freeze`** created from `e7b855e` |
| Phase A snapshot commit | **`615c96d`**, "WIP snapshot before work order Phase B (no content changes)", 120 files |
| Not committed | `KiCad 10.0.lnk`, a Windows shortcut in the repo root. It is not project content and is left untracked |
| Regression at snapshot | `py tools/run_regression.py`, run `20261216T051202Z`: **19/19 steps PASS, 278 tests passed, 1 skipped** (`simulation/results/regression/20261216T051202Z/summary.json`) |

`git log -10` at the time of Phase A: 615c96d, e7b855e, b7c20bf, 119c979, b430818, b9b0caa.

## 2. Inventory

| Item | Path | Exists? | Status claimed | Evidence present? |
|---|---|---|---|---|
| KiCad project + 4 sheets | `hardware/cw_tx/*.kicad_pro, power/mcu_interface/pll/rf_chain.kicad_sch` | yes | G6 NOT PASSED (S0.2) | yes: `review/erc_report.json` (0 errors, 4 warnings), `review/netlist_check.json` (95/95 nets), `review/cw_tx.pdf`, `test_schematic.py` (14 tests) |
| Connectivity spec + generator | `hardware/cw_tx/netlist_spec.py, gen_schematic.py, check_netlist.py` | yes | — | yes. **Caveat:** spec and schematic come from the same agent, so the check is circular (work-order note); Phase B adds an independent check of 20 critical nets against the datasheets |
| Pin-to-pin matrix | `reports/schematic_review_G6.md` | yes | 80 PASS / 82 COND / 0 BLOCKED | yes: doc and page citations. ADF4351 and LP3470 were re-checked independently by the main agent |
| G6 review | `reports/G6_design_review.md` | yes | G6 NOT PASSED (B1–B4) | yes |
| Commit criteria | `reports/commit_criteria.md` | yes | — | n/a |
| Datasheets | `research/datasheets/` (17 PDFs, git-ignored; hashes in the notes) | yes | read | yes: `research/datasheet_notes_batch2.md`, `tcxo_tg2520smn_datasheet_notes.md`, `murata_lqw18an_q_notes.md`, `source_register.md`, `datasheet_register.csv` |
| Vendor S-parameters | `research/models/murata/*.s2p` (LQW18AN 33N/56N) | yes | Q extracted | yes. The 560 nH LQW2BASR56J00L S2P is **not yet downloaded** (needed for C7) |
| Design parameters | `calculations/design_parameters.json` (P0.8) | yes | single source of truth | yes |
| Calculation scripts + tests | `calculations/*.py`, `calculations/tests/` | yes | CALCULATED | yes (pytest) |
| Filters simulation | `simulation/filters/` | yes | SIMULATED (qucsator) | yes: netlists, results, tests. **Gap vs work order rule 6:** Q/ESR/ESL use the same assumed models; vendor S2P files are not used inside the cascade simulation |
| RF switch simulation | `simulation/rf_switch/` | yes | SIMULATED (ngspice/qucsator) | yes. Model: generic TI 1N4148 card, not a Diotec model (rule 6 gap) |
| PA simulation | `simulation/amplifier/` | yes | SIMULATED (conceptual) | yes. **No vendor 2SC3355 SPICE/S-parameter model exists** (rule 6 gap) |
| Power simulation | `simulation/power/` | yes | SIMULATED (behavioral, datasheet PSRR/fsw/soft-start) | yes. **Gaps:** averaged boost model, UVLO trip and recovery not simulated, worst-case battery corner not run |
| PLL | `simulation/pll/` (.pll, reports, `compare_adisimpll.py`) | yes | SIMULATED (ADIsimPLL) + independent check | yes |
| Cross-checks | `simulation/crosscheck/` | yes | SIMULATED (ngspice ideal) | yes |
| Firmware | `firmware/cw_tx/`, `firmware/tests/`, `BUILD_INFO.md` | yes | builds; host tests pass | yes. **Gap:** no simavr run (C14); `-Werror` build not done |
| Envelope calibration tool | `firmware/tools/envelope_calibration.py`, `firmware/calibration/` | yes | tool ready; table UNCALIBRATED | yes (tests) |
| BOM + ES | `bom/bom.csv` (49 rows), `es_availability.md`, `es_stock_check_2026-12-16.md` | yes | PASS WITH CONDITIONS | yes. 46 schematic references TBD (G6 B3) |
| Requirements / risks | `requirements/*` | yes | maintained | yes |
| Test procedures | `test/procedures/` (TP-0, FW, 1A, 1B, 2) | yes | draft | n/a (hardware) |
| Antenna | `calculations/dipole.py`, `reports/antenna_design.md` | yes | CALCULATED (Carter model) | yes. **Gap:** no NEC/EM simulation (C12) |
| Link budget | `calculations/link_budget.py` | yes | R-09 BLOCKED (App. C) | yes |
| PCB process rules | `pcb_fabrication/process_rules_DRAFT.md` | yes | DRAFT | no measurements yet |
| PCB layout | — | **no** | NOT STARTED | — |
| Traceability / hardware test plan / freeze review | — | no | NOT STARTED | — |

## 3. Tools

| Tool | Status | Needed for |
|---|---|---|
| ngspice 47, Qucs-S 26.2.0 (qucsator 1.0.8), KiCad 10.0.9, ADIsimPLL 5.90 | installed; `py tools/tool_smoke_test.py` passes | C1–C10 |
| avr-gcc 7.3.0 | present (Arduino tools, not on PATH) | C14, C15 |
| **simavr** | **NOT installed** | C14 |
| **make** | **NOT installed**. The work order asks for `make verify` "or equivalent"; the equivalent is `py tools/run_regression.py` | rule 8 |
| **PyNEC / 4nec2 / openEMS** | **NOT installed** | C12 |
| **ADI ADF435x evaluation software** | **NOT installed** | C4 byte-for-byte cross-check |
| **MiniCore (ATmega328PB core)** | **NOT installed** | C15 |

Installing these means downloads from official sources and may need admin approval (UAC), as with ADIsimPLL. This needs owner confirmation.

## 4. Discrepancy between the work order and the current design (no change made)

Work-order items WO-B1…WO-B4 (renamed from B1–B4 to avoid collision with the G6 blockers B1–B4, per the owner's correction) describe **PFD = 32 MHz, N = 73.425 (INT 73, FRAC 17, MOD 40), band-select divider 255**. The design in force is different. Its history:
- ECR-003: 32 MHz TCXO, with R = 2;
- ECR-005: RDIV2 = 1, R = 1.

The current plan:
- **PFD = 16 MHz**
- **N = 146.85 (INT 146, FRAC 17, MOD 20)**
- **band-select divider 128 → 125 kHz**
- registers R2 = 0x19004E42, R4 = 0x00C8043C

**Owner decision (Phase A review):** verify only the current plan; no checks on the obsolete 32 MHz-PFD variant. The frequency plan will not be changed without an owner decision.

## 5. Decision record

| ID | Date | Decision | By |
|---|---|---|---|
| DR-001 | 2026-12-16 | PCB **layout design** is allowed in this phase (Work Order §0 rule 1). Manufacturing outputs (Gerber, drill, position files), fabrication and purchasing remain prohibited without explicit approval | Owner (work order) |
| DR-002 | 2026-12-16 | Work happens on branch `wip/design-freeze`; `master`/`e7b855e` is untouched; a merge needs owner approval | Owner (work order) |

## 6. Status entering Phase B

| Area | Status |
|---|---|
| Inventory and snapshot | PASS |
| G6 schematic | BLOCKED (B1 cell protection, B2 UVLO hysteresis, B3 BOM TBD, B4 approval) |
| Rule-6 real-model gaps (filters cascade with S2P, Diotec diode model, 2SC3355 model, averaged boost, NEC antenna) | NOT STARTED |
| Kept-visible risks: RK-20, RK-23, RK-29, RK-30, RK-31, RK-32, RK-34, R-09 | all OPEN or BLOCKED; none downgraded |

## 7. Regression evidence and source state (note 5)

| Run | Timestamp (UTC) | Source state | Result | Full log |
|---|---|---|---|---|
| Regression before the snapshot | 20261216T051202Z | `e7b855e83f9e745d91003f15d9083936c21b96c1` **+ uncommitted changes present** (`+dirty`; master, before snapshot 615c96d) | **19/19 steps PASS; pytest 278 passed, 1 skipped** | `simulation/results/regression/20261216T051202Z/`: `summary.json` (step list, return codes, package versions, output hashes), one `<step>.log` per step, `pytest.log`, `pytest_junit.xml`, `tool_smoke_test.json` |

From now on, `py tools/verify_all.py` writes a single combined log to `simulation/results/verify/<UTC>.log`, headed by the commit hash, branch and an "uncommitted changes present" flag.

## 8. Generated vs. hand-written files

| Class | Files |
|---|---|
| **Generated by the regression / runners**: never edit by hand; re-run to regenerate | `calculations/output/*` (git-ignored); `simulation/results/regression/<UTC>/*`; `simulation/filters/{netlists,raw,results}/*`; `simulation/rf_switch/{netlists,results}/*`; `simulation/amplifier/{netlists,results}/*`; `simulation/power/{netlists,results}/*`; `simulation/pll/comparison.json`, `eseries_check.json`; `firmware/build/*` (git-ignored); `firmware/validation/scheduler_model_timing.json` |
| **Generated by project generators**, checked for drift by the regression | `firmware/cw_tx/adf4351_regs.h`, `morse_table.h`, `envelope_table.h` (`firmware/tools/gen_headers.py --check`); `hardware/cw_tx/*.kicad_sch`, `cw_tx.kicad_sym`, `review/*` (`hardware/cw_tx/gen_schematic.py`, kicad-cli ERC/netlist/PDF; drift test in `test_schematic.py`) |
| **Tool-produced, captured by hand** | `simulation/pll/adf4351_146p85_32MHz.pll` (ADIsimPLL GUI, owner); `simulation/pll/adisimpll_report*.txt` (pasted by owner); `simulation/crosscheck/*.cir` |
| **Hand-written** | `calculations/*.py`, `design_parameters.json`, all tests, `tools/*.py`, `firmware/cw_tx/*.{ino,cpp,h}` except the generated headers, `hardware/cw_tx/netlist_spec.py` and `gen_schematic.py`, `requirements/*`, `reports/*`, `research/*` notes, `bom/*`, `test/procedures/*`, `pcb_fabrication/*` |

## 9. Notes from the owner's Phase A review applied

| Note | Done |
|---|---|
| 1. No `make`; Python entry point | `tools/verify_all.py` (returns non-zero on any required failure) |
| 2. avr-gcc via config, not PATH | `tools/toolchain.py` (environment variable → `tools/toolchain.local.json` (git-ignored) → default); `py tools/toolchain.py` shows the resolved paths. All 5 tools were found |
| 3. Datasheet manifest | `research/datasheets/MANIFEST.md` (DS-01…DS-17 with document/revision, URL status, SHA-256) |
| 4. Coverage gaps | listed in MANIFEST "Coverage" (not downloaded) |
| 5. Regression log + source state | §7 and §8 above |
