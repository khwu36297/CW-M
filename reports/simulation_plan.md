# Block-level simulation plan

Revision P0.1, 2026-12-15.

**Tool status update (2026-12-15, later):** ngspice 47, Qucs-S 26.2.0 (qucsator_rf) and KiCad 10.0.9 are now installed and smoke-tested (`tools/tool_smoke_test.py`). BPF, LPF, RF switch, PA (small-signal) and power-rail simulations are therefore **unblocked**, and can move from CALCULATED to SIMULATED once native netlists are created. ADIsimPLL and an EM solver are still missing.

**Original audit (earlier 2026-12-15).** No circuit, RF or EM simulator was installed:
- missing: KiCad, ngspice, LTspice, QUCS-S, openEMS, ADIsimPLL;
- available: Python 3.14.3 with numpy, scipy, scikit-rf 2.3.0 and pytest.

Until the missing tools are installed, every **SIMULATED** item below stays **BLOCKED**. Python and scikit-rf may be used for ideal and lumped-element network calculations. Results from them are labelled **CALCULATED (lumped model)**, not SIMULATED, unless the model's validity is shown.

| Block | Question | Tool (preferred → fallback) | Models needed (source) | Outputs | Pass criterion | Status |
|---|---|---|---|---|---|---|
| PLL / loop filter | BW 20 kHz, PM 60°, phase noise, reference and fractional spurs, lock time; integer-boundary spur at 150 kHz offset | **ADIsimPLL V5.90** (official) → independent 3rd-order passive equations in Python as a cross-check only | ADF4351 model in ADIsimPLL; TCXO phase noise (datasheet); Kvco and Icp from datasheet | native .pll file, report PDF, R/C values, Monte Carlo | PM ≥ 55° worst case; spur at ±150 kHz ≤ −46 dBc (target); BW per design | **BLOCKED** (ADIsimPLL not installed) |
| BPF | IL at f0, rejection at 2f0..10f0 and near spurs, S11 | QUCS-S → scikit-rf lumped ABCD | inductor Q/SRF (Murata/Coilcraft S2P if the ES part has one), C ESR, pad parasitics | S2P, plots to 1.5 GHz, Monte Carlo | IL ≤ 3 dB (allowance); S11 ≤ −15 dB; contributes to harmonic budget | OPEN (topology not chosen) |
| LPF | IL at f0; attenuation per `harmonic_rejection.py` | QUCS-S → scikit-rf | same as BPF | S2P to 1.5 GHz | Meets per-harmonic required rejection (with the BPF) + 6 dB | OPEN. Screening: an ideal 5th-order 200 MHz Butterworth gives only 34 dB at 3f0, below the 36.5 dB example → 7th order or Chebyshev/elliptic needed. With the ASSUMED −20 dBc 2nd harmonic, the binding harmonic is 2f0 (26 dB needed at 293.7 MHz): of the ideal Butterworth grid only fc 180 MHz / 7th order meets all harmonics alone (+3.5 dB). BPF rejection must be included and the real source spectrum obtained |
| RF switch | IL, isolation, envelope, transient | QUCS-S / ngspice with PIN-diode SPICE model → lumped calculation | PIN diode SPICE / R(I) curve from datasheet | S2P on and off states; time-domain envelope | isolation ≥ 50 dB (proposed); rise ≈ 5 ms | OPEN |
| PA (study) | bias, gain, K/μ stability, P1dB, harmonics, thermal | QUCS-S / ngspice with vendor model; scikit-rf for K/μ from vendor S-parameters | vendor S2P + nonlinear SPICE | stability plots, gain, harmonic levels | K > 1 and μ > 1 (DC–1.5 GHz) or a documented stabilisation; worst-case port power ≤ +10 dBm | OPEN |
| Matching / antenna | dipole impedance, S11, SWR band | openEMS or NEC-family → analytical dipole | geometry, conductor diameter, environment | impedance vs frequency | SWR ≤ 2 at 146.85 MHz (model); final by VNA | BLOCKED (no EM solver). Substitute: Carter induced-EMF analytical model, `calculations/dipole.py` (CALCULATED) |
| Power | ripple, start-up, load step, thermal | ngspice / LTspice → Python analytical | regulator SPICE models | transient plots | rail tolerance and ripple limits TBD from the ADF4351 PSRR data | BLOCKED (no SPICE) |
| Keying spectrum | OBW99 and click sidebands | Python (`keying_spectrum.py`) | ideal envelope | JSON, PNG | OBW99 ≤ 5 kHz | CALCULATED: 83–215 Hz at 20 WPM (ideal) |
| Firmware timing | golden sequence | Python pytest | — | golden JSON + hash | exact match | CALCULATED (63 tests pass) |
| Link budget | margin at 500 m | Python | Appendix C | JSON + sensitivity CSV | margin > 0 with official data | BLOCKED (App. C TBS) |

## Install requests (need owner action; all free, from official vendor sites)

1. ADIsimPLL (analog.com, Windows). This is the critical-path item for the PLL gate.
2. KiCad 9.x: schematic, ERC/DRC, PCB.
3. ngspice and/or LTspice; QUCS-S.
4. openEMS (optional; for the antenna EM study).

Per Master Brief V2.1.3, nothing was downloaded or installed in this session without the owner's go-ahead.

## Status update 2026-12-16 — simulations run

| Block | Tool | Result | Report |
|---|---|---|---|
| BPF / LPF / cascade | qucsator 1.0.8 (Qucs-S 26.2.0), 6,222-point sweep, RFEDD √f inductor loss, layout-aware microstrip variant, 200-run MC | Same-model agreement < 1e-11 dB; +23.5 dB credited margin; 100 % yield | `reports/filter_simulation.md` |
| Ideal LPF independent check | ngspice 47 | Agrees with Python within 0.1 dB | `simulation/crosscheck/README.md` |
| RF switch | qucsator S-params; ngspice large-signal and driver transient | IL 0.75–1.18 dB; isolation ≥ 62 dB (lumped); H2 after LPF ≤ −59 dBc; LUT needs calibration | `reports/rf_switch_simulation.md` |
| PA | ngspice `.sp` (64 corners) and Gummel-Poon transient | Gain 6.89 dB, K ≥ 1.27; P1dB +12.1 dBm; harmonics after LPF ≤ −73.5 dBc | `reports/pa_simulation.md` |
| PLL | ADIsimPLL 5.90 | Run 2 done: 20 kHz / 60° at 2.5 mA, lock 261 µs, frac spurs ≤ −114 dBc; independent check ALL GATES PASS | `simulation/pll/` |
| Power rails | ngspice 47 (behavioral, ASSUMED regulator models) | 1 MHz ripple −112 dB to the VCO; supply-pushing spur ≤ −148 dBc; key-down transient ≤ 25 Hz; monotonic start-up; **bead/Cin resonance at 52 kHz → damping branch 47 µF + 0.15 Ω proposed** | `reports/power_rail_simulation.md` |
| Antenna | — | No EM solver; analytical model only | — |

All circuit runs are part of `tools/run_regression.py`.
