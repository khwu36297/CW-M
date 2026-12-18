# Envelope robustness (ECR-020/021) and LR-06 / second key-off mechanism (ECR-022)

Follow-up of WO-C8/C9 (`reports/c8_c9_keying.md`, ECR-018), owner message after compaction (items 3 and 4).
Status of every number: SIMULATED (ngspice-47 / own 2-D field solver) on ASSUMED models unless stated. Nothing here
is MEASURED. DR-014 criteria: rise/fall 10–90 % of the RF AMPLITUDE 4.5–5.5 ms, Morse timing ±1 % (of the 60 ms
unit), OBW99 ≤ 5 kHz, key-off ≤ −50 dBc.

## 0. Full regression before this work (owner item 1)
`py tools/run_regression.py` on a **clean worktree** checkout of `c428d07` (ECR-017/018 firmware):
**all 33 steps PASS**, pytest 349 passed / 4 skipped. Archive: `simulation/results/regression/20261217T144608Z/`
(`summary.json` says `+dirty` only because the simulators rewrite their own committed result files during the run).
The revision label in `reports/register_audit.md` and `simulation/filters/results/filter_sim_summary.json` was
stale (P0.10 → P0.11); they are regenerated with this commit.

## 1. Test hygiene (ECR-019, owner item 2)
Cause: `simulation/power/test_power_sim.py::test_full_run_passes_and_is_self_consistent` ran `run_power_sim.main()`,
which writes `results/rail_*.log` and `netlists/*.cir` into tracked folders (it entered commit `59af8bf`).
Fix: the test runs the simulator into `tmp_path` (monkeypatched `RES`/`NETS`). Guard: `tools/tracked_guard.py`
snapshots `git status` + content hashes; the repo `conftest.py` FAILS any pytest session that modified a tracked
file or created a non-ignored file, and `tools/precommit_check.py` wraps its pytest step in the same before/after
comparison (`CW_ALLOW_TREE_WRITES` is removed from its environment). Verified: a full pytest run now leaves the tree
unchanged.

## 2. Default envelope LUT as a minimax over the switch models (ECR-020, owner item 3a)
Objective (owner): minimise **J = max over {TT4n, TI, PY} of max(|rise−5|/0.5, |fall−5|/0.5, |timing|/1 %)**;
J ≤ 1 ⇔ every model meets DR-014. Tool: `simulation/keying/design_minimax_lut.py` (one command, `--check` in the
regression). Search on a surrogate (exact R1/C1/Ra/C2/Rb/Rc network + ngspice DC sweep of the real driver + the
three switch maps); the surrogate reproduces the archived ngspice results of the three calibration-loop LUTs within
0.025 ms and 0.04 %. Families tried:

| LUT | J | Note |
|---|---|---|
| ECR-018 (pre-distorted from TT4n only, 34 ticks) | 7.0 (ngspice) | TI timing −7.0 %, PY +5.6 % |
| Smooth family: raised cosine pre-distorted against a geometric blend of the 3 curves, N 34…48 | 6.0 | the models' 50 % points stay apart |
| Static-step-limited free form (≤ 0.08 of full per tick) | 3.6–5.2 | rejected: the steep middle is what aligns the 50 % points |
| **Free-form monotone (PCHIP 9 knots, differential evolution, 3 seeds × N 36/40/44), chosen N = 40 (10 ms)** | **1.018 (surrogate) / 1.089 (ngspice)** | firmware table now |

**C9 with the new firmware table (ngspice, AVR PWM + KEY_GATE clamp, tmax and tmax/2; ΔV_CTL 0.07 mV, Δamplitude
≤ 7e-4 → converged):**

| Model | Rise / fall 10–90 % (ms) | Timing (% of unit) | OBW99 worst (Hz) | DR-014 |
|---|---|---|---|---|
| TT4n (design) | 4.65 / 4.62 | +0.25 | 533 | PASS |
| TI 1N4148 | 4.55 / 4.50 | −0.95 | 533 | PASS |
| PY (Python nominal) | 4.46 / 4.65 | +1.04 | 533 | rise −0.04 ms, timing +0.04 % outside |

**Worst case of the uncalibrated build: PY, rise 4.46 ms and timing +1.04 % → PASS WITH CONDITIONS** (condition:
RK-23 hardware calibration, TP-1A §7, before the demo). The table has plateaus and a steep middle (largest static
step 0.48 of full per tick); the driver RC-RC smooths it, and the spectrum stays at 533 Hz OBW99 (limit 5 kHz).
The calibrated path is unchanged: with a MEASURED curve, gen_headers pre-distorts the 8.5 ms raised cosine
(`envelope_ramp_total_ms`) and that replaces this table.

## 3. RK-23 hardware calibration procedure (ECR-021, owner item 3b)
`test/procedures/TP-1A_rf_parameters.md` §7 (steps 7.1–7.10, ≈ 60 min) with the DR-014 equipment (RTL-SDR, ≥ 70 dB
fixed attenuation, conducted only): staircase TEST build `-DCW_TEST_CARRIER=1 -DCW_TEST_ENV_STEPS=1` (marker 0.5 s
at 255 + 0.5 s at 0, then codes 0, 5 … 250, 254, 255 for 0.1 s each, repeated until the 60 s timeout; `#warning`,
build mode `TEST_ENV_STEPS`, refused without CW_TEST_CARRIER) → `rtl_sdr` capture →
`py firmware/tools/envelope_calibration.py curve …` (refuses clipped captures; noise floor from the code-0 step;
pass: ≥ 2 sweeps, repeatability ≤ 0.5 dB at codes 55–235 above −30 dB) → `gen_headers.py` → default build →
`envelope_calibration.py verify …` (pass: every rise/fall 4.5–5.5 ms, every element ±1 %, golden mark pattern).
Host tests with synthetic captures (`firmware/tests/test_envelope_calibration_tool.py`): curve recovered within
0.2 dB, 8.5 ms raised cosine → rise 5.0 ms PASS, 3 ms ramp → FAIL, clipping refused. `DEMO_checklist.md` row 0:
no demo without `cal_verify.json` = PASS and `ENV_TABLE_CALIBRATED 1`.

## 4. LR-06 sweep and the second key-off mechanism (owner item 4, WO-B16, Message 28 item 2)
`simulation/keying/run_lr06_stray_sweep.py` (`results/lr06_stray_sweep.json/.png`):

| Case | Key-off at 0.01 / 0.1 / 0.3 pF | C_s for −50 dBc |
|---|---|---|
| SPICE, C_s across the switch ports, TT4n / TI cards | −106 / −89 / −80 dBc; −130 / −107 / −97 dBc | not reached (> 1 pF): in key-off the shunt diodes short the input node |
| Bound: C_s from a full-signal upstream node to the switch output, qucsator worst diode corner added in phase (no shunt credit) | — | **21 fF** (−56 dBc: 5.7 fF) |
| Same bound + ADF4351 RF mute (45 dB typ, ASSUMED) | — | 6.3 pF |

Realistic stray (own 2-D quasi-static FD solver, checked: 50.9 Ω vs Hammerstad 51.2 Ω; grid halved: −1.1 %).
ASSUMED: 2-layer FR-4 er 4.5, h 1.6 mm, solid bottom ground (as `reports/filter_simulation.md`), 2.9 mm 50 Ω
traces, ≤ 5 mm exposure at ≥ 5 mm spacing with a grounded via-fenced 1 mm guard: 0.77 fF/mm → **3.9 fF**
(6.4 fF without the guard; 7.5 fF/mm at 2 mm spacing). That is below the 21 fF limit (14.7 dB margin in C) and
below the 5.7 fF −56 dBc point. Not included: component bodies, choke-to-choke magnetic coupling, enclosure.
LR-06 is updated to these numbers; with the second mechanism the key-off requirement no longer depends on it.

**Second mechanism (ECR-022, firmware only, no schematic change → no STOP):** during the steady key-off part of
every space the tick ISR writes the existing safe R4 word (DB5 = 0, `0x00C8241C`) and writes the RF-on word
(`0x00C8243C`) again before the next rise; the register plan is unchanged (the two words already exist and differ
only in DB5, static_assert). Sequence (Message 28 item 2), checked in the C9 ngspice run and in host tests:

| Event (20 WPM, 1-unit gap = 60 ms) | Time | Switch state at the write |
|---|---|---|
| fall ramp ends | boundary + 5.0 ms | — |
| R4 DB5 → 0 (mute) | boundary + 6.25 ms (4 ticks + 1 ISR tick) | TT4n −115, TI −124, PY −81 dBc (fully off) |
| muted | 46.9 ms | key-off −60.1 dBc (switch worst) − 45 dB = **−105 dBc** |
| R4 DB5 → 1 (unmute) | 1.75 ms before the rise ramp starts | same, fully off |
| rise ramp starts | next boundary − 5.0 ms | — |

Budget: 5.0 (fall tail) + 1.25 (mute delay) + 0.09 (2 SPI words) + 1.75 (settle) + 5.0 (rise head) = 13.1 ms ≤ 60 ms.
Settle (`run_mute_settle.py`, CALCULATED, linear PLL with the snapped loop filter — itself a cross-check pending
ADIsimPLL): the output-stage turn-on is bounded by the datasheet open-loop pulling, ADF4351 Rev. B Table 1 p. 3
"Frequency Pulling (Open-Loop) 90 kHz into 2.00 VSWR load", plus pushing 1 MHz/V × 10 mV ASSUMED: 6.25 kHz initial
error at f0, < 10 Hz after 144 µs, < 1 Hz after 195 µs (corrected 2026-12-18: the first version used the E12 values
of `pll_loop_filter.py` instead of the ES loop filter and gave 151 µs); with the ×4.06 ADIsimPLL/linear lock-time
correction (`reports/c10_monte_carlo.md` §2) 791 µs; 1.75 ms available (2.2×). Lock detect: peak PFD time error
0.30 ns against the 10 ns window (Rev. B p. 20, R2 DB8:DB7 = 00) → LD not affected; MTLD stays set in both words
(fail-safe). Mute depth: Rev. B Table 1 p. 4 "Level of Signal with RF Mute Enabled −40 dBm" typ vs +5 dBm → 45 dB,
ASSUMED (typ only). OBW99 with the mute in the message model: 533 Hz (unchanged). Hardware checks: TP-1A step 7.10
(close-in spectrum at element start, key-off with/without `-DCW_KEYOFF_RF_MUTE=0`, 10 min without FAULT_LOCK_LOST).

## 5. Status
| Item | Status |
|---|---|
| Full regression at c428d07 | PASS (33/33) |
| Test hygiene guard | PASS (pytest leaves the tree unchanged) |
| C9 uncalibrated minimax build | PASS WITH CONDITIONS (worst PY 4.46 ms / +1.04 %; RK-23 calibration before the demo) |
| C9 OBW99 | PASS WITH CONDITIONS (533 Hz, SIMULATED) |
| C8 key-off | PASS WITH CONDITIONS (switch −60.1 dBc worst; with mute −105 dBc, mute depth ASSUMED typ) |
| LR-06 | PASS WITH CONDITIONS (3.9 fF estimate vs 21 fF limit; layout not drawn yet) |
| Mute settle / LD | PASS WITH CONDITIONS (CALCULATED; TP-1A 7.10 on hardware) |
| RK-23 procedure | ready; calibration itself NOT STARTED (needs hardware) |

