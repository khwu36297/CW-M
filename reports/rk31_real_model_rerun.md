# RK-31 real-model re-run (WO-C6 + WO-C7) and the LPF-C7E fix (ECR-012)

Date: 2026-12-16. Branch `wip/design-freeze`. Owner instructions: work order Messages 10 (RK-31 plan), 14 (DR-008 item 2),
15 (items 2–4) and 16 (pass corner, TT direction, elliptic fix).
Evidence: `simulation/rf_chain/` (one command: `py simulation/rf_chain/run_rf_chain.py`, wired into
`tools/run_regression.py` as `sim_rf_chain`; tests `simulation/rf_chain/test_rf_chain.py`).
Status vocabulary: every number below is **SIMULATED** (ngspice-47 chain) or **CALCULATED** (S2P cascade). Nothing is
MEASURED.

## 1. What changed from the earlier RK-31 estimate

| Item | Earlier (`reports/switch_pa_es_retune.md` §2.2) | This re-run |
|---|---|---|
| Ramp points | 8 (10–24 mA) | 33 + ON (0.3 mA → 25.3 mA, dense above 10 mA) |
| Diode | TI card and TT 4 ns ASSUMED | TT {0, 0.3, 1.34, 5.77} ns × CJO {1, 2, 4} pF from DS-05, + TT 10 ns (sensitivity) + TI card |
| PA | not in the ramp analysis; PA H2 added separately | in the same circuit (coherent), plus the in-phase bound |
| LPF | lumped, Q 35, 37.1 dB at 2f0 | Murata S2P inductors (fitted, error ≤ 0.07 dB / 0.53°), capacitor/layout corners, Monte Carlo |
| Chokes | 560 nH, SRF 270 MHz ASSUMED | Murata S2P (typ. SRF 438.7 MHz ≈ 3f0) + the 270 MHz corner |
| Harmonics | H2 | H2…H5 |
| Pass corner | nominal | layout-degraded LPF corner (Message 16 item 1) |

## 2. Baseline LPF-C7: **FAIL** (H2)

Result file `simulation/rf_chain/results/rf_chain_sim_C7_baseline.json` (run 20261216T152611Z, 2588 s, 0 failed points;
plot `rf_chain_h2_ramp_C7_baseline.png`).

LPF-C7 2f0 rejection (S2P inductors): 34.9 dB nominal; corners 33.1–39.1 dB; the pass corner (ESR 0.1 Ω, ESL 0.4 nH,
ground L 0.3 nH, pad C 0.1 pF) is **33.1 dB**; Monte Carlo (2000 runs) P1 33.0 dB, minimum 31.8 dB.

### 2.1 Worst H2 at J_ANT per diode card (+2.5 dBm at the switch, nominal passives, Murata choke, coherent chain)

| Card | Worst H2 (dBc rel. ON) | At I_D1 (mA) | H2 at PA input (dBc) |
|---|---|---|---|
| TT 5.77 ns, CJO 1 pF | **−46.8** | 20.6 | −9.0 |
| TT 5.77 ns, CJO 2 pF | −47.0 | 20.6 | −9.2 |
| TI 1N4148 (TT 25.9 ns, CJO 4 pF) | −47.3 | 21.8 | −9.5 |
| TT 5.77 ns, CJO 4 pF | −47.8 | 20.6 | −10.1 |
| TT 1.34 ns, CJO 1 / 2 / 4 pF | −48.4 / −48.6 / −49.4 | 17.7–18.2 | −10.8 … −11.8 |
| TT 0.3 ns, CJO 1 / 2 / 4 pF | −51.3 / −51.4 / −52.1 | 15.9–16.5 | −13.8 … −14.5 |
| TT 0 (quasi-static), CJO 1 / 2 / 4 pF | −52.3 / −52.3 / −52.8 | 15.9 | −14.6 … −15.1 |

At −1.5 dBm (nominal level), the worst is −49.5 dBc (TT 1.34 ns, CJO 2 pF) and −48.6 dBc (TI card).

**Direction of TT (Message 15 item 3, Message 16 item 2).** The expectation was that short TT (rectifier-like) is the
worst end. In this model it is the opposite inside the DS-05 range: H2 rises steadily from TT 0 (−52.3 dBc) to
TT 5.77 ns (−46.8 dBc), and the peak moves up the ramp (15.9 → 20.6 mA), towards the point where the shunt diodes turn
off. The TI card (25.9 ns) is better than 5.77 ns but worse than every TT ≤ 1.34 ns card, so H2 vs TT has a maximum
somewhere between 5.77 and 25.9 ns. A TT 10 ns card (outside DS-05) was therefore added to the C7E run. Conclusion: the
worst case is reported over the full TT × CJO grid (here TT 5.77 ns, CJO 1 pF), not the TI card, and the DS-05 upper
bound (form (a), 5.77 ns) is the governing end of the in-spec range.

### 2.2 Corners (worst card, whole ramp)

| Corner | Worst H2 (dBc) |
|---|---|
| Choke SRF 270 MHz (min), PA nominal, passives nominal | −47.1 |
| Murata choke, PA Ic_min card | −47.1 |
| Capacitor/layout **lo/lo** (33.1 dB LPF corner) | **−44.9** |
| Capacitor/layout hi/hi | −51.2 |
| Choke SRF 270 MHz, PA Ic_min, hi/hi | −51.7 |

In-phase bound at the worst point: switch H2 through a linear PA −46.5 dBc, PA-only H2 −80.1 dBc, sum −46.4 dBc vs
coherent −46.8 dBc (the PA's own H2 is negligible during the ramp because the PA is driven below its ON level).

### 2.3 Baseline summary

| | Worst (dBc) | vs −40 dBc (R-08) | vs −46 dBc target |
|---|---|---|---|
| H2 (worst nonlinear −44.9 dBc + LPF MC P1 loss 1.9 dB) | **−43.0** | PASS | **FAIL (−3.0 dB)** |
| H3 | −81.6 | PASS | PASS |
| H4 | −90.7 | PASS | PASS |
| H5 | −98.9 | PASS | PASS |

The choke SRF ≈ 3f0 (Message 15 item 2) does not create an H3 problem: H3 is −81.6 dBc worst with either choke corner
(the choke is in the bias feeds, not in the series RF path). The H3…H5 values in the table are already the larger of
the simulated value and the 60 dB-ceiling estimate (harmonic at the LPF input minus 60 dB).

**RK-31 with LPF-C7: FAIL.** This triggers DR-008 item 2.

## 3. Fix: LPF-C7E (ECR-012)

### 3.1 Design (DR-008 item 2; Message 16 item 3: elliptic section, not a separate trap)

`py simulation/rf_chain/lpf_elliptic_design.py 50` searched, with ES-stocked parts only: the tank position (L2, L4, L6),
the tank inductor (LQW18AN47NG00D / 56NG00D / 33NJ10D, Murata S2P each), one or two tank capacitors (2.7–12 pF) and the
four shunt capacitors (10–33 pF): screening IL(f0) ≤ 1.0 dB, RL(f0) ≥ 15 dB at nominal parasitics, then the worst 2f0
rejection over the 9 parasitic corners, then Monte Carlo with ES tolerances. Chosen (single tank capacitor, best worst-corner
rejection among single-capacitor tanks):

| Ref | LPF-C7 | **LPF-C7E** | MPN | ES P/N | ES stock (2026-12-16) |
|---|---|---|---|---|---|
| C_LPF1, C_LPF7 | 18 pF | **27 pF ±5 %** | Walsin 0603N270J500CT | 0328-0173-7 | 12,814 |
| L_LPF2, L_LPF6 | 56 nH | 56 nH ±2 % (unchanged) | Murata LQW18AN56NG00D | 0160-1354-1 | — |
| C_LPF3, C_LPF5 | 33 pF | 33 pF (unchanged) | Walsin 0603N330J500CT | 0328-0211-9 | — |
| L_LPF4 | 56 nH | **33 nH ±5 %** | Murata LQW18AN33NJ10D (S2P SRF 4.67 GHz ≫ 2f0) | 0160-1065-3 | 13,021 |
| **C_LPF4 (new)** | — | **9.0 pF ±0.25 pF across L_LPF4** | Yageo CC0603CRNPO9BN9R0 | 0151-0855-6 | 6,407 |

The tank L_LPF4 ∥ C_LPF4 has its transmission zero at 2f0 (33 nH S2P ∥ 9.0 pF ≈ 294 MHz). Part count +1, all ES (VERIFIED-LISTED
by `tools/es_lookup.py`, 2026-12-16).

### 3.2 Filter figures (CALCULATED, Murata S2P inductors, nominal parasitics unless stated)

| Quantity | LPF-C7 | LPF-C7E |
|---|---|---|
| IL at f0, nominal | 0.72 dB | 0.89 dB |
| IL at f0, Monte Carlo median / max | — / 1.01 dB | 1.02 / 1.28 dB |
| RL at f0, nominal | 31.8 dB | 22.5 dB |
| Rejection 2f0 nominal / worst corner | 34.9 / 33.1 dB | 76.1 / 73.2 dB |
| Rejection 2f0 Monte Carlo P1 / min (2000 runs, ES tolerances, parasitics uniform) | 33.0 / 31.8 dB | 63.9 / 62.6 dB |
| Rejection 2f0 at the worst corner, Monte Carlo P5 / min (3000 runs, design tool) | — | 64.2 / 61.6 dB |
| Rejection H3 / H4 / H5 nominal | 70.2 / 98.3 / 130.6 dB | 74.7 / 96.0 / 126.2 dB |
| Group delay at f0 | 5.5 ns | 6.8 ns |
| Fitted-LPF error vs S2P, f0…5f0 | ≤ 0.07 dB, ≤ 0.53° | ≤ 0.10 dB; phase ≤ 0.65° except 6.9° at 2f0 (inside the notch) |

Tolerances used (ES parts): 56 nH ±2 % (G), 33 nH ±5 % (J; shifts the zero by about ±2.5 %), 27/33 pF ±5 %, 9.0 pF
±0.25 pF; ESR 0.1–0.6 Ω, ESL 0.4–1.0 nH, ground L 0.3–1.0 nH, pad C 0.1–0.3 pF.

### 3.3 Chain result with LPF-C7E: **PASS**

Result file `simulation/rf_chain/results/rf_chain_sim.json` (run 20261216T160555Z, 2319 s, 717 chain points, 0 failed;
plot `rf_chain_h2_ramp.png`). Same cards (plus TT 10 ns), corners and levels as §2.

| Harmonic | Worst at J_ANT (dBc rel. ON) | Governing term | vs −40 dBc | vs −46 dBc |
|---|---|---|---|---|
| H2 | **−73.8** | 60 dB credible-rejection ceiling on the H2 at the LPF input (−13.8 dBc) | PASS | **PASS (27.8 dB margin)** |
| H3 | −85.7 | 60 dB ceiling | PASS | PASS |
| H4 | −96.0 | corners | PASS | PASS |
| H5 | −96.2 | corners | PASS | PASS |

Without the ceiling, the coherent chain worst is −89.9 dBc (stage 1, TI card), −87.7 dBc over the corners (capacitor/
layout hi/hi), and −75.3 dBc after adding the full LPF Monte Carlo P1 loss (12.3 dB) on top of the corner result (double
counting, conservative). In-phase bound at the worst point: −89.0 dBc (switch through a linear PA −89.2 dBc; PA-only −122 dBc).

**Yield (Message 16 item 3).** The worst H2 at the LPF input (switch + PA, all cards and corners) is −13.8 dBc relative to
the ON carrier, so H2 ≤ −46 dBc needs ≥ 32.2 dB of 2f0 rejection. The minimum over 2000 Monte Carlo runs is 62.6 dB
(3000 runs at the worst parasitic corner: 61.6 dB). **Yield 100 % (≥ 95 % required)**, margin ≥ 29 dB before the 60 dB
ceiling. The 33.1 dB-equivalent layout corner of LPF-C7 (capacitor/layout lo/lo) gives 76.0 dB with C7E; the chain result
at that corner is −92.2 dBc.

**Output power.** ON carrier at J_ANT at the worst level: 8.14 dBm (C7: 8.26 dBm), ≤ +10 dBm. IL rises by 0.17 dB nominal;
the Monte Carlo maximum 1.28 dB exceeds the 1.0 dB `lpf_il_dB` allowance by 0.28 dB at the ESR 0.6 Ω corner. The maximum-
power corner uses the lowest loss and is not made worse. The minimum-power corner falls by up to 0.28 dB beyond the
allowance; R-06 sets only a maximum, so this goes into C1 (power corners) as an input, not a failure.

**C9 (OBW/envelope).** The group delay at f0 changes from 5.5 to 6.8 ns. The keying envelope is about 5 ms, so the change is
about 3 × 10⁻⁷ of the edge time and cannot change OBW99. C9 is the next Phase C item and runs with LPF-C7E anyway.

## 4. Status

| Item | Status |
|---|---|
| RK-31 (WO-C6 + WO-C7) with LPF-C7 | FAIL (H2 −43.0 dBc) → fixed by ECR-012 |
| RK-31 with LPF-C7E | **PASS WITH CONDITIONS**: SIMULATED only; PA model CONCEPTUAL (bounded); capacitor/layout parasitics ASSUMED (cornered); must be confirmed by the Appendix B sweep while keying (TP-1A step 5) |
| H3–H5 | PASS WITH CONDITIONS (same conditions) |
| LPF fit validity | PASS (≤ 0.10 dB) |

Open: the lumped-model LPF-C7 figures in `calculations/filter_synthesis.py`, `simulation/filters/`, `simulation/rf_switch`
(`LPF_REJ_2F0_dB` 37.1) and `simulation/amplifier` (H2 after LPF) are history for LPF-C7 and are superseded for the board by
this report; C10 (filter Monte Carlo in qucsator) is to be re-run for C7E.

## 5. Follow-up review (2026-12-17): notch robustness, test limits, IL allowance, RK-30

### 5.1 Notch Monte Carlo with part-code tolerances and stray C across the tank (ECR-012a)

`py simulation/rf_chain/lpf_c7e_notch_mc.py` → `results/lpf_c7e_notch_mc.json` (regression step `sim_lpf_c7e_notch_mc`).
Tolerances are the ones of the exact part codes (dated ES listings 2026-12-16; vendor datasheets not stored locally):
LQW18AN33NJ10D **±5 %** (J), LQW18AN56NG00D ±2 % (G), CC0603CRNPO9BN9R0 **±0.25 pF** (C), 0603N270/330J500CT ±5 % (J).
These were already the values in both earlier Monte Carlo runs. New: a stray/pad capacitance **across** the 9.0 pF
(0, +0.2, +0.5 pF; it pulls the notch down). Earlier, pad C was modelled only from each node to ground.

| Case | Notch (MHz) | 2f0 rejection min (dB) | IL f0 max (dB) |
|---|---|---|---|
| Nominal | 292.2 | 76.1 | 0.89 |
| Corners, stray 0 pF (L_t ±5 %, C_t ±0.25 pF, 9 parasitic corners, other parts all-low/nom/all-high) | 279.8–304.9 | 58.7 | 1.43 |
| Corners, stray +0.2 pF | 277.0–301.6 | 57.0 | 1.43 |
| Corners, stray +0.5 pF | 272.9–296.8 | **54.8** | 1.43 |
| Monte Carlo 5000, stray uniform 0–0.5 pF, parasitics uniform | 274.1–303.0 | 58.2 (P1 60.5) | 1.29 |
| Monte Carlo 3000, stray +0.5 pF at the worst parasitic corner | 275.5–296.6 | 56.7 (P1 57.8) | 0.91 |

The notch moves by up to −19 / +13 MHz from 2f0 = 293.7 MHz. Rejection still needed for H2 ≤ −46 dBc: 32.2 dB (H2 at the
LPF input −13.8 dBc). Worst H2 at J_ANT = −13.8 − 54.8 = **−68.6 dBc → PASS, margin 22.6 dB** (was 29.3 dB). Yield 100 %
in both Monte Carlo sets. The margin falls by 6.7 dB; it does not disappear, so no tighter capacitor or wider notch is
needed. Status: CALCULATED (vendor S2P inductors, ASSUMED parasitics, no layout yet).

### 5.2 Relaxed test limits (ECR-014)

Two limits in `simulation/rf_chain/test_rf_chain.py` were relaxed during development:
- **LPF fit phase, 5° → 10°.** At 2f0 the phase error is 6.95°, on the slope of the transmission zero; the magnitude error
  there is 0.10 dB.
- **Settling, 0.5 dB → 10 dB, only where H2 < −66 dBc.** The largest value seen is 6.5 dB, at about −90 dBc.

The justification for each is in ECR-014. A diff of the first test file against commit 6dccc30 shows no other limit was
relaxed.

### 5.3 IL allowance (ECR-013)

`lpf_il_dB` changes from 1.0 to **1.5 dB**, which covers the 1.43 dB stacked worst corner.

The link budget now reports a min-power corner:
- uncalibrated **−2.85 dBm** (the passive spread is now 1.555 dB instead of 1.0 dB, so the margin is 0.555 dB lower);
- **0.0 dBm** after select-on-test;
- the R-09 margin formula with the Appendix C values [TBS] (R-09 is still OPEN).

The nominal +3 dBm setpoint is held by a select-on-test pad that is 0.5 dB smaller.

### 5.4 RK-30 evidence

The damping branch is in the repo with full evidence:
- C_DAMP1 GRM32ER61C476ME15L, ES 0160-0237-1, 47 µF 16 V X5R 1210, 24,752 pcs;
- R_DAMP1 KRL2012E-C-R150-F-T5, ES 0842-0054-7, 0.15 Ω 1 % 0805 1 W, 40 pcs;
- ES listings from 2026-12-16 (`research/datasheet_notes_batch2.md` §6a/6b);
- circuit location CN-18 PASS (WO-B14).

Still open for WO-C1:
- X5R DC-bias derating at 5 V;
- MLCC ESR;
- the vendor datasheets are not stored.

This evidence is in the repo independently of the background agent that ended without an output file.
