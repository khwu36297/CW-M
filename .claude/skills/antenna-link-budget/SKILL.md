---
name: antenna-link-budget
description: Half-wave dipole design and VNA tuning procedure for SWR<=2 (R-11), plus the parameterized 500 m link budget (R-09) with Appendix C ground-station fields kept OPEN. Invoke when editing calculations/link_budget.py, dipole dimensions, balun/matching, antenna measurement plans, or any statement about link margin.
---

# Antenna and link budget

## Purpose / when to invoke
- Dipole first-order design, feed/balun, matching and tuning plan.
- Any link-budget calculation, sensitivity scenario or claim about R-09 margin.
- Reviewing antenna S11/SWR measurement data.

## Required inputs and authoritative sources
- `design_parameters.json` → `link_budget_tx` (distance 500 m SPECIFIED, feeder loss ASSUMED, dipole gain CALCULATED ideal, polarization loss ASSUMED) and `link_budget_gs_TBS` (all null = OPEN-TBS).
- Course PDF Appendix C (p14): GS antenna gain, feed-line loss, receiver sensitivity are [TBS]. Only INSTED/TA may supply them.
- Measured antenna-port power (R-06) when available.

## Procedure — link budget
1. Run `py calculations/link_budget.py`. It must compute FSPL in code and independently (Friis form) and refuse to report a final margin while any Appendix C field is null.
2. Received power: P_rx = P_tx − L_tx_feed + G_tx − L_pol − FSPL + G_rx − L_rx_feed − L_impl.
3. Margin = P_rx − S_rx. Provide (a) blank Appendix C input form, (b) sensitivity sweep over clearly labelled HYPOTHETICAL ranges, (c) final budget only after official data.
4. Never label hypothetical values as INSTED specifications.

## Procedure — dipole
1. λ = c / f; half-wave length λ/2; apply end-effect shortening (conductor diameter dependent) and make the prototype adjustable.
2. Document conductor diameter, feed gap, balun/choke strategy, feedline, mounting height/environment, orientation (linear polarization).
3. EM model (openEMS NOT installed → EM simulation BLOCKED; label analytic estimates).
4. VNA: calibrate at the antenna feed reference plane (or de-embed cable), measure S11 across e.g. 140–154 MHz, tune to minimum SWR at 146.850 MHz, record setup photos.

## Key equations (units)
- FSPL(dB) = 32.44 + 20·log10(f_MHz) + 20·log10(d_km); Friis check: 20·log10(4π d f / c).
- |Γ| = (SWR − 1)/(SWR + 1); RL(dB) = −20·log10|Γ|; ML(dB) = −10·log10(1 − |Γ|²).
- Failure modes: km vs m unit error; filling TBS fields with guesses; claiming gain from ideal 2.15 dBi in a cluttered site; measuring SWR through an uncalibrated cable; common-mode currents on feedline detuning the dipole.

## Tools / outputs
- `calculations/link_budget.py`, tests in `calculations/tests/`, outputs under `calculations/output/`; VNA raw `.s1p` in `test/raw_data/`; scikit-rf for S11 processing.

## Acceptance criteria / OPEN-BLOCKED
- R-09: **OPEN-BLOCKED** until official Appendix C values AND measured antenna-port power exist; OTA success does not replace the analysis.
- R-11: VERIFIED only by MEASURED SWR ≤ 2.0 at 146.850 MHz with calibration record.

## Safety / escalation
- No radiating tests except supervised Stage 2 under INSTED operator and licence. VNA tuning uses VNA-level power only. Request Appendix C data from INSTED/TA (owner sends the request; do not contact on their behalf).

## Master Brief links
[Brief](../../../CubeSat_CW_Transmitter_Claude_Code_Brief_V2.1.md): sections 7.5, 8, V2.0.8, V2.0.12, V2.1.2 G.

## Self-review checklist
- [ ] FSPL computed twice and agrees.
- [ ] Appendix C fields still null unless officially supplied (with source).
- [ ] Scenarios clearly labelled hypothetical.
- [ ] Antenna claims tied to measurement, not length.
- [ ] Calibration plane documented.

## Worked check (M1) — CALCULATED
FSPL at 146.85 MHz, 0.5 km = 32.44 + 43.34 − 6.02 ≈ **69.76 dB** (Friis exact 69.76 dB). λ = 2.0415 m → λ/2 = 1.0207 m; with a typical ~5 % end-effect shortening ≈ 0.97 m tip-to-tip (starting point only; tune on VNA). SWR 2.0 → |Γ| = 1/3, RL = 9.54 dB, mismatch loss 0.51 dB. Margin: OPEN (G_rx, L_rx_feed, S_rx = null).

M2 update (`calculations/dipole.py`, Carter model): resonant length is about 3.9 % shorter than λ/2, giving 0.981 m for Ø 2 mm wire. The ARRL 468/f rule gives 0.971 m. A dipole cut to exactly λ/2 is 73 + j42.5 Ω, which is SWR 2.18 and **fails R-11**.
