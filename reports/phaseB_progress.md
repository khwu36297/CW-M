# Phase B progress (resume point)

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

## In progress (paused at a safe point for context compaction)
Last commit before this checkpoint: `014f356`. This checkpoint adds evidence only; no design change.

| Item | State | Exact next step |
|---|---|---|
| Pin-matrix BLOCKED closure (owner reviews 2 and 3, 2026-12-16) | 162 rows = 82 PASS / 22 COND / 58 BLOCKED, **unchanged**. `pin_matrix.py` now also writes `review/pin_matrix_summary.md` (per part: counts, reasons, document). The 58 BLOCKED rows come from 4 parts: AO3401 ×2 (6 rows), SS-23-832C (8), Nano (28), 1N4148W ×8 (16). | See the chain steps below |
| Chain check: datasheet → symbol → footprint → net | **Self-checked, pending owner visual confirmation. No row is closed yet.** Evidence is in `hardware/cw_tx/review/pin_evidence/`: DS crops `AO3401_DS11_p1_SOT23_views.png` and `1N4148W_DS05_p1_SOD123F_views.png`; KiCad exports `AO3401A_unit1.svg`, `SOT-23.svg`, `1N4148W_unit1.svg`, `D_SOD-123F.svg`. Symbols used: `Transistor_FET:AO3401A`, `Diode:1N4148W`. Footprints: `Package_TO_SOT_SMD:SOT-23` (pads 1 at (−0.94, −0.95), 2 at (−0.94, +0.95), 3 at (+0.94, 0)); `Diode_SMD:D_SOD-123F` (pad 1 at x = −1.4, pad 2 at x = +1.4). Netlist: Q_REV1 1=G→QREV1_G, 2=S→VIN_BENCH_P, 3=D→VIN_BENCH; Q_REV2 1=G, 2=S→VBAT_PROT, 3=D→VBAT_P; diodes pin 1 = K, pin 2 = A. **Observations:** the AO3401 Rev 6.1 p.1 3D views put D alone on one side and G/S on the other, with the pin-1 dot next to G. That is consistent with 1=G, 2=S, 3=D, but the document never gives pin numbers, so the rows stay BLOCKED. The Diotec 1N4148W (Version 2026-06-12) p.1 has only a 3D view with the cathode band and a symbol; pp.2–3 hold no outline drawing. | (1) Look for official numbered pinouts: an AOS package/tape-reel drawing for SOT-23 and a Diotec SOD-123F outline (diotec.com). (2) Make side-by-side composite PNGs (DS crop \| symbol \| footprint) for the owner. (3) Mark rows "self-checked, pending owner visual confirmation". |
| Nano 28 rows | Not started | Source of truth: the official Arduino Nano Rev3 schematic plus the ATmega328P datasheet. Check in detail only the used pins (SPI, D10/LE, CE, D3/OC2B, KEY_GATE, MUXOUT/LD, power, analog); mark unused pins NC with a reason; every row stays conditional on RK-34. |
| SS-23-832C | Stays BLOCKED (break-before-make not stated) | Evaluate, do NOT apply: a Schottky diode-OR or an ES ideal-diode controller (Vf at max load, effect on UVLO and on the MCP1642B minimum VIN, loss, G6-B1/B2). Then STOP for the owner. Can be deferred if Configuration A is chosen. |
| BOM TBD closure | Not started. Scope per owner: vendor RF models only for the RF, PLL, loop-filter and REFin paths; DC/bias/logic parts use generic tolerance | Order: RF path → PLL/REFin → power → rest |

Source of all instructions: `reports/work_order.md` (verbatim work order plus reviewer messages 1–9).

## Open owner decisions
1. Configuration A (bench only, battery DNP) vs. the battery path (RK-20, G6-B1/B2).
2. Back-feed protection independent of the switch (diode-OR / ideal diode): pending evaluation, then decision.
3. ADI ADF435x software install: owner to confirm; not on the critical path.
4. RK-31: no redesign until WO-C6 + WO-C7 are re-run with real models (TT/CJO sweep, ≥ 32 ramp points, PA gain at 293.7 MHz, coherent combination, Monte Carlo; pass if H2 ≤ −46 dBc at J_ANT). Fix options (2f₀ trap, lower switch drive, PIN diode) go back to the owner first.
5. RK-34: MCU board (genuine Nano vs ES clone) still open.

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
