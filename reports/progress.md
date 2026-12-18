# Progress / resume point (renamed from phaseB_progress.md at the start of Phase C, per DR-008)

**Standing authorization DR-008 (Message 14):** run to Design Freeze; pre-authorized changes recorded as DR/ECR; questions batched per phase; hard rules unchanged. Full instructions: `reports/work_order.md` (messages 1–14).

## Current state (update at every checkpoint)
- **Phase B: CLOSED** at checkpoint `dcfba0d` (report `reports/phaseB_report.md`; clean-worktree `verify_all.py` PASS, 297 passed / 2 skipped; batched questions Q-B1…Q-B5). ADI zip: three automated download attempts failed → Q-B1.
- **Phase C item 1 (RK-31, WO-C6+C7): DONE** at `6dccc30`: LPF-C7 FAIL (H2 −43.0 dBc) → ECR-012 LPF-C7E PASS WITH CONDITIONS (H2 −73.8 dBc, H3–H5 ≤ −85.7 dBc, MC yield 100 %; SIMULATED). Report `reports/rk31_real_model_rerun.md`. Full regression 20261216T161153Z: 25/25 steps PASS, pytest 312 passed / 1 skipped; rf_chain result reproduced without the cache.
- **Resume here (after G6-B4 recorded):** Phase C item 2: C8 key-off ≤ −50 dBc, C9 envelope/OBW99 ≤ 5 kHz with the firmware LUT, C10 Monte Carlo — all with LPF-C7E (C10: re-run the qucsator filter Monte Carlo for C7E; the lumped LPF-C7 figures in filter_synthesis / simulation/filters / rf_switch LPF_REJ_2F0_dB / run_pa are history).
- **Review follow-ups after ECR-012 (2026-12-17): DONE** — ECR-012a notch MC with stray C across the tank (worst H2 −68.6 dBc, margin 22.6 dB, PASS); ECR-014 relaxed test limits recorded (2, no others); ECR-013 LPF IL allowance 1.5 dB + link-budget min-power corner (−2.85 dBm uncal / 0.0 dBm after select-on-test); RK-30 evidence present (DC-bias/ESR open → WO-C1). Sims run sequentially (owner item 5).
- **Inputs carried to C1 (rest):** LPF IL allowance 1.5 dB (ECR-013); WO-C1 motorboating with cell/lead resistance and PA step; PWR-B1 +24 mA; power corners ≤ +10 dBm.
- **Owner answers Q-B1…Q-B5 received (Message 17), recorded as DR-009…DR-012** (DR-006 cancelled; DS-16 accepted → S1 rows PASS WITH CONDITIONS, pin matrix 80 / 82 / 0; bench terminal accepted with TP-0 step 0 and silkscreen LR-01; FT232R value stays ASSUMED). RK-34 Nano still pending (owner lab check).
- **WO-C1 first item RK-30 DONE (ECR-015, 2026-12-17):** derated caps + Murata bead model, 9 corners, 0.15 Ω kept, R_DAMP1 ES alternate added; `reports/rk30_damping_c1.md`.
- **Q-C1 decided (Message 19): Option B applied as ECR-016** — MMTL431A detector + Q_OV1 cut-off, gate clamps on both FETs; trip 4.95–5.25 V worst, hot-plug 5.5–12 V → VIN_SYS ≤ 1 mV; protected range −12…+12 V (TP-0 step 0a, LR-01). `tools/precommit_check.py` added (DR-013).
- **G6-B4 APPROVED (DR-015, 2026-12-17): G6 = PASS WITH CONDITIONS, Configuration A.** Range 3.8–4.2 V (setpoint 4.0 V); TP-0 key-down J_BENCH1 ≥ 3.73/3.90/4.07 V; surge minimum ≥ 3.282 V (converged). Conditions carried to G7 in DR-015. **Next: Phase C item 2 (C8, C9, C10 with LPF-C7E, strict DR-014 criteria).**
- **First after compaction (Message 25):** firmware has NO continuous-carrier test mode (checked 2026-12-17: `firmware/cw_tx/cw_tx.ino` only SAFE_TEST / NORMAL Morse). Add one under DR-008 item 3 (compile-time test option, still behind RF_ARM safe-start, carrier into 50 Ω load; host tests), then reference it in TP-0 step 0 key-down check. Message 26 requirements: auto-timeout (e.g. 60 s) back to safe state, restart needs RF_ARM again (host test); build-time warning like the uncalibrated-envelope warning + BUILD_INFO records the mode, default/demo build excludes it (test); C11 thermal includes the 100 %-duty carrier for the timeout duration (PA 2SC3355, LDO, boost). Then Phase C item 2. Rule: show time-step convergence for every fast-event simulation (C8 key-off edges, C9 envelope, C10) before reporting PASS; `py tools/precommit_check.py` before every commit; sims sequential.
- **Continuous-carrier test mode DONE (ECR-017, 2026-12-17):** `-DCW_TEST_CARRIER=1` (60 s auto-timeout → safe state, re-arm needs RF_ARM open → fitted, FAULT 8 backstop, #warning + FW_BUILD_MODE + BUILD_INFO row); default build hex byte-identical `482d1b75…`; host tests `firmware/tests/test_firmware_carrier_mode.py` (+ gated compile test passed); TP-0 step 0 references it. **C11 must include the 100 %-duty 60 s carrier (PA 2SC3355, LDO, boost) — Message 26 item 3.** **Next: Phase C item 2 — C8, C9, C10 with LPF-C7E, time-step convergence for each.**
- **Phase C item 2, C8 + C9 DONE (ECR-018, 2026-12-17), `reports/c8_c9_keying.md`:** the old 20-tick code ramp FAILED the strict envelope criteria (10–90 % 0.3–1.3 ms, timing −3…−5 %) → 34-tick table pre-distorted from the SIMULATED switch curve: design model rise/fall 4.95/4.92 ms, timing −0.51 %, OBW99 267 Hz; converged (ΔV_CTL 0.08 mV). C8 key-off worst −60.1 dBc (qucsator worst corner), LR-06 stray C < 0.017 pF. Model spread → RK-23 calibration is a hard condition. **Next: C10** (re-run the qucsator filter Monte Carlo for LPF-C7E: add C7E to filter_synthesis / run_filter_sims; BPF, PA bias, loop filter MC ≥ 95 %), then C1 rest, C2–C5, C11 (incl. 100 % carrier 60 s), C12–C15.
- **Owner follow-up after compaction + Message 28 DONE (2026-12-17), `reports/envelope_robustness_lr06.md`:** full regression at c428d07 PASS 33/33 (`20261217T144608Z`); ECR-019 test hygiene guard; ECR-020 minimax default LUT (40 ticks, worst PY 4.46 ms / +1.04 % → PASS WITH CONDITIONS); ECR-021 RK-23 calibration staircase build + RTL-SDR tool + TP-1A §7 + DEMO row 0; LR-06 sweep (21 fF at −50 dBc bound, 3.9 fF estimate); ECR-022 ADF4351 R4 DB5 key-off mute (−105 dBc, settle 151 µs ≪ 1.75 ms, LD margin 0.29/10 ns, budget 13.1/60 ms); ECR-023 BOM single source (bom.csv generated, legacy DEPRECATED + frozen, 44 OPEN datasheet items in bom/bom_open_items.md). **Next: C10** (LPF-C7E qucsator MC: add C7E to filter_synthesis/run_filter_sims; BPF, PA bias, loop filter MC ≥ 95 %), then C1 rest, C2–C5, C11 (incl. 100 % carrier 60 s), C12–C15.
- **Message 29 + WO-C10 DONE (2026-12-18), `reports/c10_monte_carlo.md`:** ECR-024 sandbox regression (compares regenerated vs committed, tree never written; `tools/update_results.py` for intended updates); ES loop filter 18.71 kHz / 61.1° (ADIsimPLL run-2 recomputed 20.00 kHz / 60.0°), PN within +0.6 dB, lock relative only (linear model ≠ ADIsimPLL absolute) → owner ADIsimPLL run 4 requested; keying sidebands worst −57.5 dBc (all models, ±2.5/5/10 kHz); C10 MC yield 100 % (filters qucsator 1000 runs, PA bias 20 000, loop 5000; Wilson lows 99.6/99.98/99.9 %). **Next: C1 rest, C2–C5, C11 (incl. 100 % carrier 60 s), C12–C15.**
- **Phase D may start only after Phase C is complete** (work order).
- **DR-014 done:** R-10 PASS; R-09 PASS WITH CONDITIONS (ASSUMED station data, margin 22.0 dB worst); TP-1B ≥ 70 dB attenuation; strict criteria for C8/C9 in `reports/owner_assumptions.md`.
- **Still with the owner:** G6-B4 approval (review of `reports/G6_config_A_assessment.md`), TA email.
- **Phase C: STARTING.** Plan below, in this order (each item: `sim/<block>/` with model files, run script, result file and README stating assumptions and model sources; wire into `tools/run_regression.py`; commit per item).

| Order | Item | First concrete step | Inputs / notes |
|---|---|---|---|
| 1 | **C6 + C7 RK-31 real-model re-run** | Build `sim/rf_chain/`: LPF-C7 with Murata LQW18AN56NG00 S2P (`research/models/murata/`), capacitor ESR/ESL models; 560 nH choke LQW2BASR56J00L (needs Murata S2P via PIM API, see murata notes); 1N4148W TT/CJO sweep from DS-05 (trr < 4 ns, CT 2 pF at 0 V); ramp ≥ 32 points; PA gain at 293.7 MHz from the PA model; coherent sum of switch H2 + PA H2; Monte Carlo. Pass: H2 ≤ −46 dBc at J_ANT | If it fails: DR-008 item 2: 2f0 trap / extra LPF section with ES parts, then lower switch drive; PIN diode = STOP |
| 2 | C8 key-off isolation, C9 envelope/OBW (actual firmware LUT), C10 Monte Carlo | Reuse `simulation/rf_switch`, firmware `envelope_table.h` | OBW99 ≤ 5 kHz; ≤ −50 dBc key-off |
| 3 | C1 power (incl. WO-C1 UVLO motorboating with cell/lead resistance and PA load step; PWR-B1 +24 mA ADF4351 dividers; 10 µF/47 µF DC-bias derating) and power corners/Monte Carlo ≤ +10 dBm output | `simulation/power/run_power_sim.py` | G6-B2 Configuration A condition |
| 4 | C2 ripple → RF spurs; C3 PLL (ADIsimPLL exports already in repo); C4 registers (Python vs firmware; ADI software pending Q-B1); C5 TCXO→REFin corners | | |
| 5 | C11 thermal; C12 antenna (PyNEC venv, segment convergence < 1 %, radius 1 mm, real ground ≥ 1.5 m, choke balun with ES ferrite impedance at 146.85 MHz); C13 link budget | | R-09 stays BLOCKED (Appendix C) |
| 6 | C14 firmware (warnings-as-errors build, host tests, static timing; no simavr: DR-004), C15 MiniCore 328PB build (RK-34) | | |
| then | Phase D: first draw the J_ANT1 footprint from DS-17 "Recommended P.C.B Layout"; stack-up, 50 Ω geometry, layout design, DRC; no Gerber/drill/position | | |
| then | Phase E: traceability matrix, hardware test plan, design freeze review, clean-worktree regression, final Thai report → STOP | | |

---
## Phase B history

Updated 2026-12-16 at each checkpoint. Branch `wip/design-freeze`.

## Done
| Item | Evidence | Commit |
|---|---|---|
| Phase A inventory, DR-001/002 | `reports/phaseA_inventory.md` | c2c4197, 1471aa8 |
| `verify_all.py`, `toolchain.py`, datasheet MANIFEST | `tools/`, `research/datasheets/MANIFEST.md` | 1471aa8 |
| DR-003 → ECR-009: band-select divider 130; R4 = 0x00C8243C, safe R4 = 0x00C8241C (generator-confirmed); mode limit asserted in code | `calculations/adf4351_registers.py`, tests, firmware headers (hex ced1ffd1…) | this checkpoint |
| Register decode audit: 43 fields PASS; reviewer pre-check 16/16 confirmed (DS-01 Figs. 24–29, pp. 16–22) | `reports/register_audit.md` (`py calculations/register_audit.py`; in regression) | this checkpoint |
| DR-004 tools: PyNEC in venv `C:\Users\ACER\tools\nec-venv` (smoke: λ/2, a = 0.5 mm → 81.6 + j46.5 Ω; NOT yet convergence-tested); MiniCore 3.1.3 via the official MCUdude index | `requirements/engineering_change_log.md` DR-004 | this checkpoint |
| ADI ADF435x software URL reported to the owner (not installed) | `https://www.analog.com/media/en/evaluation-boards-kits/evaluation-software/ADF435x_v4_5_0.zip` (EVAL-ADF4351 page, Rev. 4.5.0) | — |
| TA email: question 10a added (is the battery mandatory for the demo?) | `reports/ta_insted_questions_draft.md` | this checkpoint |

## In progress
Checkpoints this session: `47c2547` (DR-005/DR-006 recorded), `2a81ede` (AO3401 + 1N4148W chain), `1e48341` (Nano + SS-23-832C chain), then this checkpoint (G6 review S0.3).
Later checkpoints: `a82b2b9` DR-005 DNP; `bb05ff2` diode-OR evaluation; `30ee2a1` ECR-010 NANO-F1 (pull-ups, SS evidence, pin-init host test); `c2b7d6c` S1-F1 fixed (project footprint + switch-position test); `aa29406` .gitattributes LF for generated KiCad files (fresh worktree passes); `15586e2` TP-IN incoming inspection + NANO-N1; `af74921` NANO-N2; `e093192` DR-007 diode-OR deferred.

Further checkpoints: `f24f658` NANO-N2 budget + ECR-011 safe-start; this checkpoint: critical-nets review (20/20 PASS, `hardware/cw_tx/critical_nets.py`, in regression) and `reports/wo_phaseB_schematic_checks.md` (WO-B6, B9–B17).
ADI ADF435x zip: two download attempts failed (curl reset, PowerShell timeout) → owner downloads manually; batched question.

**Next (exact, superseded order per Message 13):** BOM TBD closure (RF → PLL/REFin → power → rest) → Configuration A G6 assessment → clean-worktree regression → Phase B report → continue to Phase C (DR-008). Old list: (1) ADI ADF435x v4.5.0 zip: download retry running; then report the Authenticode signer and SHA-256 of the installer and wait for the owner before UAC (Message 11 item 6). (2) DONE: owner confirmed AO3401 / 1N4148W / Nano images (Message 12) → 80 PASS / 74 COND / 8 BLOCKED (S1 only, needs TP-IN IN-3). (3) Critical-nets report, WO-B6/B9–B17, BOM TBD closure, Configuration A G6 status, clean-checkout regression, Phase B report (Thai) → STOP.

| Item | State | Exact next step |
|---|---|---|
| Pin-matrix chain check (Messages 7, 8, 10) | **Done as self-check.** 162 rows = 80 PASS / 22 COND / 60 BLOCKED. 52 BLOCKED rows are "self-checked, pending owner visual confirmation" (AO3401 6, 1N4148W 16, Nano 30); 8 S1 rows BLOCKED (S1-F1). Evidence: `hardware/cw_tx/review/pin_evidence/*_chain.png` + `chain_check.md` (`py hardware/cw_tx/review/make_pin_evidence.py`). G6 review S0.3 §7.4–7.6 updated | Owner looks at the 4 PNGs. Then set the confirmed rows (PASS / PASS WITH CONDITIONS as noted per row) |
| Findings | S1-F1 **fixed** (`c2b7d6c`); NANO-F1 **fixed** (ECR-010); NANO-N1/N2 in TP-0; incoming inspection TP-IN | S1 contact sequence: continuity test of a sample (TP-IN IN-3) |
| DR-005 Configuration A | **Done** (`a82b2b9`): BH1, F1, F2, Q_REV2, R_QREV2 DNP; netlist check enforces the set; bom.csv annotated | — |
| SS-23-832C back-feed (diode-OR / ideal diode) | **Evaluated, not applied**: `reports/backfeed_diode_or_evaluation.md` (SS14-E3/5AT ES 0135-0285-5, DS-22; VF ≤ 0.50 V; cell cutoff rises to ≈ 3.6 V; **makes G6-B2 motorboating worse**; B1 unchanged; no ideal-diode IC at ES) | **Deferred by the owner (DR-007)**; rule: fix G6-B2 before any diode-OR if the battery returns |
| DR-006 ADI ADF435x software | Approved; not installed yet | After the items above: download from the analog.com URL only, report before UAC, cross-check R0–R5 |
| BOM TBD closure | Not started (scope: vendor RF models only for RF/PLL/loop-filter/REFin) | RF path → PLL/REFin → power → rest |

Source of all instructions: `reports/work_order.md` (verbatim work order plus messages 1–10).

## Open owner decisions
1. ~~Configuration A~~ **Decided: DR-005, Configuration A provisional** (battery path DNP; reversible if the TA requires the battery).
2. ~~Back-feed protection~~ **Decided: DR-007, deferred under DR-005** (G6-B2 first if the battery returns).
3. ~~ADI software~~ **Decided: DR-006 approved** (analog.com URL only; second R0–R5 cross-check).
4. RK-31: no redesign until WO-C6 + WO-C7 are re-run with real models (TT/CJO sweep, ≥ 32 ramp points, PA gain at 293.7 MHz, coherent combination, Monte Carlo; pass if H2 ≤ −46 dBc at J_ANT). Fix options (2f₀ trap, lower switch drive, PIN diode) go back to the owner first.
5. RK-34: owner is checking lab stock for a genuine Nano (ATmega328P); Nano rows stay conditional.
6. ~~Visual confirmation~~ done (Message 12); ~~NANO-F1~~ applied (ECR-010).

## Tools note
PyMuPDF install stalled. **pypdfium2** (PyPI wheel, user site) is used for rendering PDF pages.

## Next (sequential, in the main session; one checkpoint each)
1. Finish the pin-matrix reclassification and update `schematic_review_G6.md` → tests → commit.
2. `reports/critical_nets_review.md` (20 nets, from datasheets) → commit.
3. WO-B6, B9–B17 checks → `reports/wo_phaseB_schematic_checks.md` → commit.
4. BOM TBD closure (group by group) → integrate into `netlist_spec` → netlist check + tests → commit.
5. RK-31 facts (a)–(d) → Phase B report; prepare the Configuration A (bench-only) option (not applied).
6. `verify_all.py` + regression on a clean worktree checkout → STOP: Phase B report (includes the 82-COND breakdown).

## RK-31 facts (owner question, from `reports/switch_pa_es_retune.md` §2.2–2.3)
- **(a) Where computed:** H2 generated by the **diode switch during the envelope ramp**, worst −12.4 dBc relative to the full-ON carrier (TI 1N4148 card, 22 mA series current), sampled at 8 ramp points.
- **(b) LPF included:** yes. −49.5 dBc = −12.4 dBc − 37.1 dB, where 37.1 dB is the LPF-C7 (fc 200 MHz) **CALCULATED** lumped-model rejection at 2f₀, not an S2P model. The margin is 3.5 dB to the −46 dBc design target (9.5 dB to the −40 dBc limit).
- **(c) Nonlinear after the LPF:** no. The chain is BPF → pad → switch → PA → LPF → J_ANT. Note that the PA sits between the switch and the LPF; its own H2 at nominal drive (−43 dBc) is added in-band before the LPF, and how the switch and PA H2 combine during the ramp is not yet analysed.
- **(d) Dates/versions:** the ramp analysis is from 2026-12-16 (ECR-008, switch P0.2); LPF-C7 has been unchanged since M2 (2026-12-15). The rejection figure is the lumped model with Q 35, so WO-C6 must re-run it with Murata S2P inductors and real capacitor models together with WO-C7.

## Battery-path backlog (DR-007; evaluate BEFORE any battery reinstatement — owner Message 23 item 5)
Cell internal resistance plus the PTC/fuse make UVLO restart cycling worse than the bench results (WO-C1 PTC stress
rows already cycle at 3.8-4.0 V). Items to evaluate:
1. UVLO hysteresis fix (G6-B2): external hysteresis or a supervisor with a larger, defined hysteresis.
2. Hold-up capacitance on VIN_SYS against the boost soft-start surge (1.2-1.6 A for ~0.55 ms; mF-class if used alone).
3. Lower-threshold supervisor variant (e.g. an LP3470 option with a lower V_RTH), checked against the cell cut-off.
Plus the RK-20 protected-cell sourcing (B1).
