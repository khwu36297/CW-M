# WO-C10 Monte Carlo, ES loop-filter re-check, keying sidebands, regression hygiene (owner Message 29)

Status vocabulary per the work order. SIMULATED = qucsator_rf / ngspice; CALCULATED = Python models; nothing is
MEASURED. Sources: `simulation/c10/results/c10_mc.json` (`py simulation/c10/run_c10_mc.py`),
`simulation/pll/es_loop_check.json` (`py simulation/pll/es_loop_check.py`), `simulation/keying/results/c8_c9_envelope.json`,
`simulation/keying/results/mute_settle.json`. All three are steps of `tools/run_regression.py`.

## 1. Regression hygiene (ECR-024, item 1)
`tools/run_regression.py` now runs every step in a **sandbox** (a detached git worktree of HEAD overlaid with the
uncommitted working-tree state, under the git-ignored `simulation/results/regression_runs/<stamp>/`) and **compares**
every file the steps regenerate with the committed file (`tools/results_compare.py`):
- path / line-ending normalisation for every text file;
- `*.json`: same structure, numbers within |a−b| ≤ 1e-12 + 1e-6·max(|a|,|b|), run-time keys (`run_s`, `elapsed*`,
  `timestamp*` …) not compared;
- `*.log` / `*.txt` / `*.csv`: simulator timing/date lines dropped, numbers with the same tolerance;
- `*.png` / `*.pdf` / `*.svg`: not compared (plots of the compared JSON; not byte-stable);
- anything else (netlists, reports, headers, S2P): byte-identical.
A DIFFERENT, NEW or DELETED file fails `results_match_committed`; the working tree is snapshotted before and after
(`working_tree_unchanged`). Archives (logs, `summary.json`, `comparison.json`, `diffs/`) are git-ignored. Updating
committed results is the separate command `py tools/update_results.py` (runs the steps in place, lists changed
files for review). Development option `--only step,…` (a full run remains the gate).

## 2. Loop filter with the snapped ES values (item 2)
ADIsimPLL V5.90 is installed but GUI-only (`tools/tool_smoke_test.py`), so it cannot be scripted. The owner's manual
"run 4" with the ES values is requested (`simulation/pll/ADIsimPLL_entry_sheet.md`, batched question). Independent
cross-check (`es_loop_check.py`, open loop G = Icp·Kvco·Z/(sN), Icp 2.5 mA, Kvco 30.46 MHz/V, N 146.85):

| | C1 / C2 / C3 | R2 / R3 | f_c | PM | lock 1 kHz / 10 Hz (linear, relative) |
|---|---|---|---|---|---|
| ADIsimPLL run-2 design (recomputed) | 4.78 n / 146 n / 736 p | 253 / 1590 Ω | **20.00 kHz** | **60.0°** | 64 / 190 µs (ADIsimPLL: 261 / 392 µs) |
| **Snapped ES values (on the schematic)** | 4.4 n / 147 n / 680 p | 232 / 1620 Ω | **18.71 kHz** | **61.1°** | 66 / 169 µs |

The ES values reproduce the recorded design figures (18.7 kHz / 61.1°, ECR-007). The method reproduces ADIsimPLL's
bandwidth and phase margin exactly. It does **not** reproduce ADIsimPLL's absolute lock time (64 vs 261 µs on the
same design), so lock times are reported RELATIVE only: ES and run 2 are equal within 4 % to 1 kHz. Phase noise:
the run-3 ADIsimPLL contribution table (run-2 loop + Epson TCXO noise) re-shaped by the ES closed loop:

| Offset | 100 Hz | 1 kHz | 10 kHz | 100 kHz | 1 MHz |
|---|---|---|---|---|---|
| ADIsimPLL run 3 (dBc/Hz) | −103.1 | −112.2 | −113.9 | −135.1 | −156.1 |
| ES values (CALCULATED) | −103.1 | −112.2 | −113.3 | −135.1 | −156.1 |

Status: PASS WITH CONDITIONS (independent CALCULATED check; condition: ADIsimPLL run 4 by the owner).
Consequence for ECR-022: the mute-settle estimate now uses the ES loop (was wrongly the E12 values of
`pll_loop_filter.py`): < 1 Hz after 195 µs (linear), **791 µs with the ×4.06 ADIsimPLL/linear correction**, against
1.75 ms available (2.2×); peak PFD time error 0.30 ns vs the 10 ns lock-detect window.

## 3. Keying sidebands with the minimax LUT (item 3, C9 addendum)
Analyser max-hold over the repeating message, Hann RBW 100 Hz, 1 ms hop, relative to the max-hold carrier peak;
ngspice driver transient at tmax/2 (converged, ΔV_CTL 0.07 mV); ECR-022 mute included.

| Model | ±2.5 kHz (+ / − / worst beyond) | ±5 kHz | ±10 kHz | vs −40 dBc |
|---|---|---|---|---|
| TT4n | −63.4 / −63.4 / −61.1 | −65.8 / −65.8 / −65.5 | −83.5 / −83.5 / −79.0 | PASS |
| TI | −62.5 / −62.5 / −60.1 | −70.7 / −70.7 / −69.7 | −86.3 / −86.3 / −70.9 | PASS |
| PY | −61.0 / −61.8 / −57.5 | −64.6 / −66.5 / −64.6 | −71.6 / −73.4 / −71.6 | PASS |

Worst: −57.5 dBc (PY, beyond 2.5 kHz), 17.5 dB margin. Status: PASS WITH CONDITIONS (SIMULATED; TP-1A step 4).

## 4. WO-C10 Monte Carlo (≥ 95 % yield, ES part-code tolerances)
| Block | Model / runs | Tolerances | Criteria | Yield (Wilson 95 % low; first half) | Status |
|---|---|---|---|---|---|
| BPF-ES + **LPF-C7E** | qucsator_rf "same" variant (ASSUMED Q0 35 √f, ESR/ESL, ground L, pad C), 1000 runs × (cascade + LPF) | L56 G ±2 %, L33 J ±5 %, C > 10 pF J ±5 %, 9.0/6.8 pF ±0.25 pF, Q0 ±20 % (ASSUMED) | cascade IL ≤ BPF+LPF budget, R_n (illustrative), LPF IL ≤ 1.5 dB, LPF 2f₀ rejection ≥ 32.2 dB (H2 ≤ −46 dBc at J_ANT) | **100 %** (99.6 %; 100 %) | PASS WITH CONDITIONS |
| PA bias 2SC3355 | pa_study.bias_point, 20 000 runs | hFE 50–300 (UTC QW-R201-036.H), VBE 0.70–0.80 V ASSUMED, R 1 %, Vcc ±2 % ASSUMED | Vce ≥ 1.0 V, clip onset ≥ 7.5 dBm, Ic ≤ 50 mA, Tj ≤ 125 °C (Ta 50 °C, 833 °C/W), Pd ≤ 200 mW | **100 %** (99.98 %; 100 %) | PASS WITH CONDITIONS |
| Loop filter (ES nominal) | linear loop, 5000 runs | C J ±5 % per part (2×2.2 n, 100 n PEN, 47 n, 680 p), R F ±1 %, Icp ±10 %, Kvco ±25 % (ASSUMED) | PM ≥ 45°, 10 ≤ f_c ≤ 40 kHz, mute settle (corrected) ≤ 1.17 ms | **100 %** (99.92 %; 100 %) | PASS WITH CONDITIONS |

Ranges seen: filters: cascade IL max 3.84 dB (p99 3.63), LPF IL max 1.18 dB, LPF 2f₀ rejection min 60.5 dB →
worst H2 at J_ANT −73.8 dBc; harmonic rejections reach the 60 dB credibility ceiling (margins at the ceiling).
PA: Ic 26.8–36.9 mA, Vce ≥ 1.63 V, clip onset ≥ 9.30 dBm, Pd ≤ 61.9 mW, Tj ≤ 101.6 °C. Loop: PM 58.8–62.1°,
f_c 13.1–24.8 kHz, settle ≤ 888 µs. Failing cases: none in any block. Layout stray across the LPF tank is covered by
`lpf_c7e_notch_mc.py` (Murata S2P, 0–0.5 pF stray). Conditions: ASSUMED component models (Q, parasitics), ASSUMED
VBE/Vcc/Icp/Kvco spreads, no layout yet; continuous-carrier thermal belongs to C11.
Time-step convergence: the filter blocks are frequency-domain (no time step); the loop-settle step responses were
checked at dt and dt/2 in `run_mute_settle.py` / `es_loop_check.py`; sample-size convergence: first-half yields equal.
