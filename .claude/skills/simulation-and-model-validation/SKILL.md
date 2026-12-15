---
name: simulation-and-model-validation
description: Selects a valid simulator/model for each block, records model provenance and solver settings, checks convergence and port definitions, cross-checks against analytical results, and archives evidence via tools/run_regression.py. Invoke before running or citing any simulation, when a tool is missing, or when labelling a result SIMULATED.
---

# Simulation and model validation

## Purpose / when to invoke
- Planning or running any simulation (`reports/simulation_plan.md`).
- Before labelling any number SIMULATED, or comparing calculation vs simulation vs measurement.
- When a needed simulator is unavailable (decide BLOCKED vs valid alternative).

## Required inputs and authoritative sources
- Tool audit 2026-12-15: available Python 3.14.3, numpy 2.4.4, scipy 1.17.1, pandas 3.0.2, matplotlib 3.10.8, pytest 9.2.0, scikit-rf 2.3.0. **NOT installed: KiCad, ngspice, LTspice, QUCS-S, openEMS, ADIsimPLL.**
- Vendor models (S-parameter, SPICE) with version and validity range from `research/source_register.md`.
- `calculations/design_parameters.json` as the only parameter source.

## Procedure
1. State the question and the physics; choose the simplest valid tool (V2.0.11 table). Write why it is valid (frequency range, linear/nonlinear, layout effects).
2. If the required tool is missing: mark the dependent result **OPEN-BLOCKED**, record in assumptions register, continue independent work. Never fabricate output or claim a different tool is equivalent (e.g. generic SPICE ≠ ADIsimPLL).
3. Record model provenance: ideal / vendor / measured / extracted; file name, version, validity range.
4. Define ports (50 Ω reference), reference planes, frequency grid (include 146.85 MHz exactly and harmonics to 1.4685 GHz), solver settings.
5. Run nominal; check warnings, convergence, passivity (|S21|² + |S11|² ≤ 1 for passive networks), reciprocity.
6. Analytical cross-check at known points; compute absolute and % difference; explain discrepancies.
7. Tolerance: worst-case and Monte Carlo with recorded seed.
8. Archive: inputs, logs, raw data, plots, scripts; never overwrite. Run `py tools/run_regression.py` → `simulation/results/regression/<timestamp>/` with versions, parameter hash, pass/fail summary.

## Key equations / checks (units)
- %diff = |x_sim − x_calc| / |x_calc| × 100.
- Passive check: 1 − |S11|² − |S21|² ≥ 0 (dissipated fraction).
- Failure modes: ideal components presented as realistic; frequency grid missing the carrier point; port impedance mismatch; screenshot without raw data; random seed not fixed; a run that "converged" with an invalid model.

## Tools / outputs
- scikit-rf for network cascades/Touchstone, scipy for transient/envelope math, matplotlib plots with units and status label in title.
- `py -m pytest calculations/tests -q`; `py tools/run_regression.py`.
- Outputs: `simulation/<block>/`, `simulation/results/`, `reports/simulation_plan.md`.

## Acceptance criteria / OPEN-BLOCKED
- SIMULATED label requires: named tool + version, model provenance, retained inputs/raw outputs, analytical cross-check within an explained tolerance.
- OPEN-BLOCKED: PLL loop/phase noise (no ADIsimPLL), SPICE power/bias (no ngspice/LTspice), EM antenna/PCB (no openEMS), schematic-level RF in QUCS-S.

## Safety / escalation
- Installing new tools requires the user's approval and trusted sources only (V2.1.3); never run unreviewed downloaded scripts.

## Master Brief links
[Brief](../../../CubeSat_CW_Transmitter_Claude_Code_Brief_V2.1.md): sections 10, V2.0.11, V2.1.2 J, V2.1.2 K, V2.1.3, V2.1.7.

## Self-review checklist
- [ ] Tool/model validity stated.
- [ ] Missing tools → BLOCKED, not substituted silently.
- [ ] Analytical cross-check recorded with %diff.
- [ ] Seeds, versions, raw data archived; nothing overwritten.
- [ ] Plots labelled idealized/realistic.

## Worked check (M1) — CALCULATED reference for validating a simulator
An ideal 5th-order Butterworth LPF (any f_c, 50 Ω) must show |S21| = **−3.01 dB at f_c** and **−30.1 dB at 2·f_c** (10·log10(1 + 2^10)). A scikit-rf cascade of the ideal ladder that deviates by more than ~0.01 dB at these points indicates a setup error (ports, units, element mapping), not a design result.

**Tool status 2026-12-16 (supersedes any earlier "not installed" text above):** ngspice 47, Qucs-S 26.2.0 (qucsator 1.0.8) and KiCad 10.0.9 are installed and smoke-tested with `py tools/tool_smoke_test.py`. ADIsimPLL is still missing. Existing runners: `simulation/filters/run_filter_sims.py`, `simulation/rf_switch/run_rf_switch.py`, `simulation/amplifier/run_pa.py`. To get a frequency-dependent R in qucsator, use RFEDD with the frequency variable `F`. To get large-signal harmonics in ngspice, use transient analysis plus FFT.
