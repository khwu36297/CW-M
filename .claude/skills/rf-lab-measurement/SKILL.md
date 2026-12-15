---
name: rf-lab-measurement
description: Writes and reviews safe conducted RF test procedures - attenuator/dummy-load level calculations, Appendix B harmonic/spur sweep, frequency, power, OBW99, envelope, VNA S11/S21 and uncertainty records - for Stage 0, 1a and 1b. Invoke when drafting test/procedures/, planning an instrument setup, processing raw measurement data, or checking that a measured result is valid.
---

# RF lab measurement

## Purpose / when to invoke
- Drafting procedures in `test/procedures/` (Stage 0, 1a, 1b; Stage 2 prep).
- Calculating expected levels at instrument inputs and attenuator ratings.
- Processing files in `test/raw_data/` into `test/processed/`.

## Required inputs and authoritative sources
- Course Appendix B procedure (PDF pp12–13) and staged criteria (V2.0.13).
- Instrument models, calibration status, input limits — from the lab (OPEN until provided; never assume).
- Attenuator/dummy-load ratings (power, frequency, duty) — OPEN until confirmed.
- Expected TX level from `rf_level_plan.py`.

## Procedure
1. Level safety: P_instr = P_TX,max − A_total; confirm below instrument max safe input with margin and below attenuator rating. TX never connected directly to analyser or RTL-SDR; antenna never connected in conducted tests.
2. Stage 0: current-limited supply, rails checked before RF ICs, RF disabled, register writes and lock checked.
3. Frequency (R-02): counter/analyser referenced to a known standard; report f, error and uncertainty.
4. Power (R-06): define the antenna-port plane; correct for cable + attenuator loss (calibrated values); report uncertainty.
5. OBW99 (R-07): state method (analyser 99 % power function or integrated trace), RBW/VBW, span, detector, averaging, message repetition.
6. Harmonics/spurs (R-08): TX → 30 dB rated attenuator → analyser; sweep to ≥1.47 GHz; RBW 100 kHz <1 GHz, 1 MHz >1 GHz; RMS/average detector; max-hold; carrier = 0 dBc; +10 dB input-attenuation cross-check; noise floor must be below limit; separate close-in sweep with narrow RBW for PLL spurs (±12.5 kHz boundary, integer-boundary spur ≈ 150 kHz (P0.2 plan)).
7. Envelope: RF detector/scope rise/fall with stated convention.
8. VNA: SOLT (or documented) calibration at the reference plane; S11/S21 export Touchstone.
9. Stage 1b: TX → ≥ 60 dB total attenuation (rated) → RTL-SDR; 10 trials; exact decoded text; ≥ 9/10 complete correct.
10. Record: instrument, serial, cal date, settings, photos, operator, date, ambient, losses.

## Key equations (units)
- P_meas,plane(dBm) = P_read(dBm) + A_cable(dB) + A_att(dB).
- dBc = P_component(dBm) − P_carrier(dBm) (attenuator cancels).
- Limit at +10 dBm carrier: −40 dBc = −30 dBm per component.
- Failure modes: analyser-generated harmonics (overload); noise floor above limit reported as pass; RBW too wide hiding close-in spurs; uncorrected cable loss; simulated data filed as measured.

## Tools / outputs
- Python/pandas/scikit-rf to process raw exports; matplotlib with "MEASURED" labels.
- Outputs: `test/procedures/*.md`, `test/raw_data/` (originals, immutable), `test/processed/`, `test/reports/`.

## Acceptance criteria / OPEN-BLOCKED
- Each result: value, uncertainty, limit, pass/fail, raw file path. No raw data → NOT RUN / OPEN.
- OPEN-BLOCKED: instrument/attenuator ratings unknown; calibration unknown (report as limitation).

## Safety / escalation
- Claude cannot operate instruments or certify measurements; humans run tests. OTA (Stage 2) only under INSTED operator supervision and licence. Stop if ratings are unknown.

## Master Brief links
[Brief](../../../CubeSat_CW_Transmitter_Claude_Code_Brief_V2.1.md): sections 11, V2.0.6 (emissions), V2.0.13, V2.1.2 L, V2.1.8 (before RF test).

## Self-review checklist
- [ ] Instrument input level computed with max TX power.
- [ ] Attenuator rating ≥ TX power with margin.
- [ ] Appendix B settings and +10 dB cross-check included.
- [ ] Close-in spur sweep included.
- [ ] Raw data immutable; uncertainty stated.

## Worked check (M1) — CALCULATED
Max TX +10 dBm → 30 dB → **−20 dBm** at analyser; a −40 dBc spur = −30 dBm at port = **−60 dBm** at analyser, so the displayed noise floor in the chosen RBW must be well below −60 dBm. Stage 1b: +10 dBm − 60 dB = **≤ −50 dBm** at RTL-SDR input (check vs receiver overload; add attenuation if needed).
