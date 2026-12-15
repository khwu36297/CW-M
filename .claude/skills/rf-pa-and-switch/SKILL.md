---
name: rf-pa-and-switch
description: PA necessity study and design (bias, matching, K/mu stability, compression, thermal, harmonics) plus RF keying switch design (IL, isolation, control levels, ~5 ms CW envelope shaping, key-off leakage, splatter). Invoke when deciding whether a PA is installed, selecting/assessing a PA or switch device, or designing the CW envelope/keying path.
---

# RF power amplifier and RF keying switch

## Purpose / when to invoke
- PA design study (scored block even if not installed) and PA install/omit decision.
- RF switch / envelope-shaping design, key-up/key-down transient and splatter assessment.
- Any change that could alter antenna-port power or harmonic content.

## Required inputs and authoritative sources
- Level plan from `calculations/rf_level_plan.py` (see `rf-system-architecture`).
- Device datasheets and vendor S-parameter/nonlinear models listed in `research/datasheet_register.csv` (none validated yet: OPEN, V2.1.11).
- `design_parameters.json` (`max_antenna_port_power_dBm`, `rise_fall_time_ms`, IL assumptions).
- `reports/keying_trade_study.md`.

## Procedure — PA
1. Necessity: required gain G_req = P_setpoint − (P_source − ΣIL). If G_req ≤ 0 with margin, document PA as "designed, not installed" and seek TA confirmation (V2.0.2).
2. If needed: pick device only from datasheet + ES listing; define bias point and quiescent current.
3. Stability: compute Rollet K and |Δ| (and μ) from vendor S-parameters across a wide band (not just 146.85 MHz). Add stabilization if K < 1 or μ < 1 anywhere.
4. Matching: specify source/load impedances, reference planes, Q; Smith-chart trajectories.
5. Output power/compression: design so that max antenna-port power ≤ +10 dBm under all tolerances; use back-off. Use nonlinear vendor model for harmonics or label as conceptual.
6. Thermal: T_j = T_a + P_diss·θ_JA; check SOA. Load mismatch tolerance (SWR up to 2 and open/short faults).

## Procedure — RF switch / envelope
1. Compare keying via RF switch with shaped control vs synthesizer enable (lock/settling transients).
2. Check switch IL, isolation (key-off leakage at decoder input must be below detection), power handling, control voltage vs Nano 5 V/level shifter.
3. Envelope: define the rise/fall convention (e.g. 10–90 % amplitude) — definition is OPEN; shape ~5 ms (raised-cosine or RC) inside the Morse element without altering nominal timing.
4. Simulate time-domain envelope and resulting spectrum; estimate OBW99 and keying sidebands.

## Key equations (units)
- K = (1 − |S11|² − |S22|² + |Δ|²) / (2|S12 S21|), Δ = S11S22 − S12S21; unconditional if K > 1 and |Δ| < 1.
- μ = (1 − |S11|²) / (|S22 − Δ·S11*| + |S12 S21|) > 1.
- P_diss(W) = P_DC + P_in − P_out.
- Failure modes: stable at 146.85 MHz but oscillating at low/high frequency; small-signal model used for output power/harmonics; hard switching causing splatter; rise/fall consuming most of a 60 WPM dot; key-off leakage decoded as carrier.

## Tools / outputs
- scikit-rf (installed) for K/μ from Touchstone; scipy for envelope spectra. ngspice/LTspice/QUCS-S NOT installed → bias/transient circuit simulation BLOCKED; label any Python envelope model as idealized.
- Outputs: `simulation/amplifier/`, `reports/keying_trade_study.md`, stability plots.

## Acceptance criteria / OPEN-BLOCKED
- Worst-case antenna-port power ≤ +10 dBm; K>1 & |Δ|<1 (or μ>1) over band with model provenance; envelope shaping meets the defined convention; OBW99 ≤ 5 kHz.
- OPEN-BLOCKED: no validated vendor model; envelope definition unconfirmed; PA omission without TA decision.

## Safety / escalation
- First PA power-up only with current-limited supply, dummy load and attenuator. Installing/omitting the PA affects scoring → owner/TA decision.

## Master Brief links
[Brief](../../../CubeSat_CW_Transmitter_Claude_Code_Brief_V2.1.md): sections 7.3, 7.4, V2.0.3 (keying), V2.0.7, V2.1.2 F.

## Self-review checklist
- [ ] PA necessity computed from the level plan, not assumed.
- [ ] Stability checked over a wide band with sourced S-parameters.
- [ ] Max power case ≤ +10 dBm.
- [ ] Envelope convention stated; Morse timing untouched.
- [ ] Control-level compatibility verified.

## Worked check (M1) — CALCULATED, sample
At 20 WPM dot = 60 ms: 5 ms rise + 5 ms fall occupy 10/60 ≈ 17 % of a dot. At 60 WPM dot = 20 ms: 10/20 = **50 %** → envelope must still reach full level; verify decoder timing at 60 WPM. PA need with ASSUMED losses: G_req = 6 − (5 − 5.5) = **6.5 dB** (OPEN until measured).

**Tool status 2026-12-16 (supersedes any earlier "not installed" text above):** ngspice 47, Qucs-S 26.2.0 (qucsator 1.0.8) and KiCad 10.0.9 are installed and smoke-tested with `py tools/tool_smoke_test.py`. ADIsimPLL is still missing. Existing runners: `simulation/filters/run_filter_sims.py`, `simulation/rf_switch/run_rf_switch.py`, `simulation/amplifier/run_pa.py`. To get a frequency-dependent R in qucsator, use RFEDD with the frequency variable `F`. To get large-signal harmonics in ngspice, use transient analysis plus FFT.
