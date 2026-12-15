---
name: rf-filter-design
description: Synthesizes and verifies the source-cleanup BPF and final harmonic LPF (topology choice, element values, realistic Q/SRF/parasitics, S-parameters to 1.4685 GHz, tolerance/Monte Carlo, VNA plan). Invoke when choosing filter order/topology, computing required harmonic rejection with calculations/harmonic_rejection.py, or reviewing filter simulations or measurements.
---

# RF filter design (BPF and LPF)

## Purpose / when to invoke
- Designing or changing the BPF (directly after ADF4351) or LPF (final RF filter before antenna port).
- Computing required rejection per harmonic/spur (Appendix B.6 method).
- Reviewing filter S-parameter simulations, tolerance runs or VNA data.

## Required inputs and authoritative sources
- Source/PA spectrum: measured or simulated harmonic levels in dBc (do not assume a waveform shape; obtain datasheet, simulated or measured data).
- `design_parameters.json`: `spurious_limit_dBc` (−40, SPECIFIED), `spurious_design_target_dBc` (−46, PROPOSED), `harmonics_to_check` (10), IL allowances.
- Component Q, SRF, ESR/ESL from datasheets in `research/datasheet_register.csv` only.

## Procedure
1. List every emission to reject: harmonics n·146.85 MHz (n = 2..10), reference/fractional/integer-boundary spurs, digital clock products (Appendix B warns about clock harmonics near the carrier).
2. Run `py calculations/harmonic_rejection.py`: required rejection R_n = L_source,n(dBc) − target(dBc) relative to carrier IL.
3. Compare ≥2 topologies/orders (e.g. Butterworth vs Chebyshev vs elliptic LPF; coupled-resonator BPF) on IL at carrier, rejection, sensitivity, part count, manufacturability.
4. Compute ideal element values (prototype g_k, frequency/impedance scaling) and record as CALCULATED-ideal.
5. Replace with realistic models: inductor Q and SRF (SRF well above the highest frequency where rejection is needed), capacitor ESR/ESL, pad/trace parasitics, connectors. Ideal-only results are preliminary.
6. Simulate S11/S21 from low frequency to ≥ 1.4685 GHz (scikit-rf available; QUCS-S not installed). Separately inspect close-in response near the carrier.
7. Monte Carlo with deterministic seed on L/C tolerances; report worst-case IL and rejection at each harmonic.
8. Define VNA fixture, calibration plane and de-embedding; compare analytical vs simulated vs measured at same reference planes.

## Key equations (units)
- Butterworth |S21|²: A(f) dB = 10·log10(1 + (f/f_c)^(2n)).
- Lowpass scaling: C_k = g_k / (2π f_c Z0) [F], L_k = g_k Z0 / (2π f_c) [H], Z0 = 50 Ω.
- Butterworth g_k = 2·sin((2k−1)π/(2n)).
- Loaded/unloaded Q: IL rises as Q_L/Q_U rises; narrow BPF with low-Q inductors = high IL.
- Failure modes: inductor SRF below harmonic band (filter becomes transparent); assuming BPF rejects close-in PLL spurs; using App. B −9.5 dBc example as real data; comparing unlike reference planes.

## Tools / outputs
- `calculations/harmonic_rejection.py`, scikit-rf scripts under `simulation/filters/`, Touchstone `.s2p` and plots under `simulation/results/`.
- QUCS-S/openEMS not installed: layout-EM effects remain model-limited; say so.

## Acceptance criteria / OPEN-BLOCKED
- Pass design check when worst-case (Monte Carlo) rejection meets R_n at every harmonic with margin and carrier IL fits the level plan.
- OPEN-BLOCKED: no measured/simulated source spectrum; component Q/SRF without datasheet; R-08 until MEASURED per Appendix B.

## Safety / escalation
- LPF must stay the final RF filter before the antenna port unless TA approves otherwise. Part MPNs only via `es-only-bom-audit`.

## Master Brief links
[Brief](../../../CubeSat_CW_Transmitter_Claude_Code_Brief_V2.1.md): sections 7.1, 7.2, V2.0.6, V2.1.2 D, 10.3.

## Self-review checklist
- [ ] Required rejection computed per harmonic from real/simulated source data.
- [ ] Realistic Q/SRF/parasitics included; idealized runs labelled.
- [ ] Sweep reaches 1.4685 GHz; close-in inspected.
- [ ] Monte Carlo seed recorded.
- [ ] Measurement plan defines reference planes.

## Worked check (M1) — CALCULATED, sample (not a design)
Harmonic targets: 2nd 293.70 MHz, 3rd 440.55 MHz, 10th 1468.50 MHz. App. B.6 example: 3rd at −9.5 dBc → need −9.5 − (−46) = **36.5 dB** extra rejection at 440.55 MHz. Sample 5th-order Butterworth LPF, f_c = 200 MHz, 50 Ω: g = 0.618, 1.618, 2.000, 1.618, 0.618 → C1 ≈ 9.84 pF, L2 ≈ 64.4 nH, C3 ≈ 31.8 pF. Ideal attenuation: 0.2 dB at carrier, 16.8 dB at 2nd, **34.3 dB at 3rd (< 36.5 dB → insufficient)**. A 7th-order gives 48.0 dB at 3rd (ideal). Shows order must be chosen from data.

**Tool status 2026-12-16 (supersedes any earlier "not installed" text above):** ngspice 47, Qucs-S 26.2.0 (qucsator 1.0.8) and KiCad 10.0.9 are installed and smoke-tested with `py tools/tool_smoke_test.py`. ADIsimPLL is still missing. Existing runners: `simulation/filters/run_filter_sims.py`, `simulation/rf_switch/run_rf_switch.py`, `simulation/amplifier/run_pa.py`. To get a frequency-dependent R in qucsator, use RFEDD with the frequency variable `F`. To get large-signal harmonics in ngspice, use transient analysis plus FFT.
