# PA design study and resolution of the R-06 over-power finding

> **Correction 2026-12-16 (SIMULATED, see [pa_simulation.md](pa_simulation.md)):** the PA does **not** limit the output near +9.4 dBm. Its simulated P1dB is +12.1 dBm and saturation ≈ +12.4 dBm, so an overdriven PA would give ≈ +11.4 dBm at J_ANT. **R-06 compliance relies on the drive cap**: the ADF4351 is fixed at its maximum setting and the pad is fixed. With that cap, the simulated worst case at J_ANT is +7.5 dBm. Gain, S-parameters and K/μ agree with the calculation to < 1e-7 dB.

Revision P0.1, 2026-12-15. Status: **PROPOSED design, CALCULATED evidence only.** Nothing is SIMULATED (no simulator) and nothing is MEASURED.

The transistor model is a **conceptual hybrid-π with ASSUMED parameters**. The UTC 2SC3355 datasheet was downloaded but could not be read here (no PDF text tool), and no S2P or nonlinear model exists. No stability, gain or harmonic figure below may be quoted as a device result.

- Script: `calculations/pa_study.py`
- Tests: `calculations/tests/test_rf_switch_pa.py`
- Outputs:
  - `calculations/output/pa_study.json`
  - `pa_stability.png`
  - `pa_feedback_conceptual.s2p` (conceptual)
- Related: `reports/rf_switch_design.md`, `calculations/rf_level_plan.py`

## 1. Necessity (from `rf_level_plan.level_plan`)

| Target at J_ANT | Net gain needed (ADF4351 at +5 dBm, 5.5 dB ASSUMED loss) | Without a PA: nominal / worst max | Worst case with a ±2 dB PA |
|---|---|---|---|
| +6 dBm (current PROPOSED) | 6.5 dB | −0.5 / +3.5 dBm | **+12.0 dBm, violates R-06** |
| +3 dBm (this study) | 3.5 dB | −0.5 / +3.5 dBm | see §2 |

**Engineering finding.** A PA is **not needed** for compliance. Without one, the output is −0.5 dBm nominal and at most +3.5 dBm worst case. Whether −0.5 dBm closes the 500 m link cannot be decided until Appendix C (GS sensitivity) is supplied (R-09 BLOCKED).

The PA is a scored block (A-03), so it is designed here as a **low-gain, resistor-defined class-A buffer**. Its job is to provide level headroom, so that a fixed select-on-test pad can set an exact output. Whether to fit it is a TA/owner decision. It is designed so that fitting it does **not** endanger R-06.

## 2. Level-setting scheme (resolves R-06)

Chain (PROPOSED): ADF4351 → BPF → interconnect → **select-on-test π pad** → RF switch (double π) → **PA** → LPF → J_ANT

1. **Program the ADF4351 at its maximum setting, +5 dBm.** No register or firmware fault can then raise the source above what the stack-up already assumes. This removes the "wrong power code" fault case entirely.
2. **The PA gain is set by resistors,** using shunt-series feedback with Rf = 160 Ω and RE1 = 12 Ω. Across all conceptual device corners the gain stays between 6.09 and 7.13 dB (6.87 dB nominal), so the PA gain tolerance is taken as ±1.0 dB rather than the ±2 dB used before.
3. **A fixed π pad in front of the switch is chosen once, after measurement, and then fixed.** This keeps the output "fixed" in the R-06 sense. It also:
   - lowers the RF level at the 1N4148 switch (linearity);
   - isolates the BPF from the switch's 3 dB return loss during ramps.
4. **The worst case is checked by arithmetic stack-up, not RSS,** and it includes measurement uncertainty U (R-06 criterion: P_meas + U ≤ +10 dBm).

| Item | Nominal | Upper tolerance |
|---|---|---|
| ADF4351 at +5 dBm setting | +5.0 dBm | +3.0 dB (ASSUMED, datasheet tolerance not confirmed) |
| BPF + interconnect + switch + LPF | −5.22 dB (3 + 0.5 + 0.82 CALCULATED + 1) | +1.0 dB (loss lower than assumed) |
| Trim pad | −3.55 dB (fit 3 dB or 4 dB, range 1–6 dB) | +0.3 dB |
| PA gain | +6.87 dB (CALCULATED conceptual) | +1.0 dB |
| **J_ANT setpoint** | **+3.0 dBm (2 mW)** | Σ +5.3 dB |
| **Worst-case maximum** | **+8.3 dBm** | **+9.3 dBm including U = 1 dB, which is ≤ +10** |
| Worst-case minimum | −2.3 dBm | n/a |

The table shows that +3 dBm meets R-06 with arithmetic tolerances. The derived limits are:

- **Highest nominal setpoint allowed without calibration: +3.7 dBm** (10 − U − 5.3).
- **Highest nominal setpoint allowed after select-on-test calibration: +5.0 dBm.** The residual terms are ASSUMED: ADF temperature drift 1.5 dB, PA drift 0.5 dB, passive drift 0.2 dB, pad tolerance 0.3 dB, half a pad step 0.5 dB, and calibration measurement U 1.0 dB.
- **The old +6 dBm target cannot be held with any PA** under these tolerances (a test asserts this). It must be lowered.
- **No-PA alternative:** −0.2 dBm nominal, +3.8 dBm worst. Compliant, with less link margin.

π-pad values (Z₀ = 50 Ω; E24 shown in brackets):

| Pad | Shunt R | Series R |
|---|---|---|
| 2 dB | 436 Ω [430] | 11.6 Ω [12] |
| 3 dB | 292 Ω [300] | 17.6 Ω [18] |
| 4 dB | 221 Ω [220] | 23.8 Ω [24] |
| 5 dB | 179 Ω [180] | 30.4 Ω [30] |
| 6 dB | 150 Ω [150] | 37.4 Ω [36] |

**Calibration procedure (PROPOSED):**
1. With the 3 dB pad fitted, measure J_ANT power through a calibrated attenuator.
2. Choose the pad that brings the output to +3.0 ± 0.5 dBm.
3. Record the serial and pad value.
4. Never use a variable attenuator or a firmware power code to set the level.

A "limiting stage with a supply-defined output" was considered and **rejected**:
- A limiter placed after the envelope switch would flatten the raised-cosine envelope (splatter, violates s3.2).
- Placed before the switch, it would drive the 1N4148 switch harder.
- The class-A overdrive bound is only about 2 dB above the clipping onset, which is too little to replace the tolerance stack.

The PA's own clipping is still a secondary limit. At the all-maximum corner the PA output is +9.3 dBm against a clipping onset of +9.4 dBm (Ic min), so further drive compresses rather than adds power.

## 3. Proposed 2SC3355 stage (PROPOSED values)

Device: 2SC3355G-AL3-R (UTC), ES 028201204, 12,558 in stock. The package code "AL3" is believed to be SOT-323; **CONFIRM**.

Topology: common emitter with shunt-series feedback.

| Ref | Value | Notes |
|---|---|---|
| Vcc_PA | 3.3 V from a dedicated LDO (ES LDL1117S33R or LM1117-3.3) | Keeps PA current off the PLL rail |
| R_RFC (series damping at the RFC cold end) | 10 Ω | LF damping and supply decoupling |
| RFC | 470 nH (LQW18AN class; Q 30 and SRF 600 MHz ASSUMED) | |
| Decoupling | 100 pF + 100 nF + 10 µF | |
| R1 / R2 base divider | 680 Ω / 1.0 kΩ | V_TH 1.96 V, R_TH 405 Ω, about 2 mA |
| R_stab, series in the base | 10 Ω | Raises K_min from 1.18 to 1.27 |
| RE1 (unbypassed) / RE2 ∥ CE | 12 Ω / 22 Ω ∥ 10 nF | RE1·Rf ≈ Z₀² for match |
| Rf + Cf (collector to input) | 160 Ω + 1 nF C0G | Sets gain |
| Cin, Cout | 1 nF C0G | |

DC bias (CALCULATED; hFE 50–250 and VBE 0.70–0.80 V both ASSUMED):
- Ic is 32.2 mA nominal, with a range of 27.2–35.4 mA.
- Vce is 1.87 V nominal.
- P_transistor is 60 mW nominal, 61.5 mW maximum.

Thermal (θ_JA ASSUMED 400–833 °C/W; Ta 50 °C ASSUMED):
- Tj is 63 °C at 25 °C ambient (nominal θ) and **101 °C worst case**.
- The margin against the lowest ASSUMED P_C rating (100 mW) is 38 mW.
- Class-A dissipation is highest with no drive, so load mismatch, open or short does not raise it above quiescent.

Small signal at 146.85 MHz (nominal conceptual model):

| Parameter | Value |
|---|---|
| S21 | 6.87 dB |
| S11 | −18.3 dB |
| S22 | −21.4 dB |

**Stability:**
- Method: Rollet K, |Δ| and μ / μ′ computed from the 2-port S-matrix over 100 kHz–3 GHz (450 points).
- Corners: all 32 combinations of β {50, 250}, fT {3, 7} GHz, Cμ {0.4, 1.0} pF, Le {0.5, 1.5} nH and rb {5, 20} Ω, each at Ic min and Ic max.
- K is cross-checked against scikit-rf `Network.stability`; the difference is 4×10⁻¹⁵.

| Variant | K_min | μ_min, 10 MHz–3 GHz | Unconditionally stable at all corners |
|---|---|---|---|
| Bare CE (RE bypassed, no Rf, no R_stab) | −0.21 | −0.13 (about 21 MHz) | **No** |
| Feedback, no R_stab, no RFC damping R | 1.18 | 1.34 | Yes |
| Feedback, no R_stab | 1.19 | 1.35 | Yes |
| **Feedback + R_stab 10 Ω + 10 Ω RFC damping (PROPOSED)** | **1.27** | **1.46** | **Yes** |

μ approaches 1.00 at 100 kHz because the DC blocks open there. That region is passive, not a gain region.

Unconditional stability matters here because the PA input sees the switch output. In key-off the shunt diode presents almost a short, |Γs| ≈ 1. **This is a conceptual result.** The measurements needed are:
- VNA S-parameters of the built stage, 10 MHz–3 GHz, at Ic min and Ic max; compute K and μ from them;
- a key-off test, with the PA input shorted or opened and the output on a spectrum analyser, looking for oscillation.

## 4. Output power, back-off, harmonics

The collector sees 50 Ω ∥ Rf_eff, giving RL_eff ≈ 34 Ω. The stage is current-limited.

| Case | Clipping onset at PA output | PA output | Back-off |
|---|---|---|---|
| Nominal (Ic 32 mA) | +10.9 dBm | +4.0 dBm | 6.9 dB |
| Ic min (27 mA) | +9.4 dBm | +9.3 dBm (all tolerances at maximum) | 0.1 dB, compressing (also caps the power) |

Harmonics, CONCEPTUAL quasi-static estimate (exponential junction with 12.5 Ω degeneration; ignores reactances and the extra linearisation from Rf):

| Case | H2 | H3 | After LPF-C7 (37.1 dB at 2f₀, 72.9 dB at 3f₀) |
|---|---|---|---|
| Nominal | −42.5 dBc | −59.4 dBc | −80 / −132 dBc |
| Worst corner | −30.0 dBc | −38.6 dBc | −67 / −111 dBc |

LPF rejection needed to reach −46 dBc in the worst case: 16 dB at 2f₀ and 7.4 dB at 3f₀. LPF-C7 provides this with more than 20 dB margin, but only within the 60 dB credible-rejection ceiling of `filter_synthesis.py`.

A real device can produce more harmonics. Per V2.0.7, no large-signal claim is made; the result must be measured with the Appendix B sweep.

**Load mismatch.** With an open J_ANT, the collector swing is about Ic·Rf_eff, clipped by Vcc. The peak Vce stays below about 6 V, against VCEO, which is ASSUMED to be at least 10 V; **read it**. With the PA unconditionally stable, any passive load is safe for stability.

**Keying interaction.** The PA is biased continuously and keying happens upstream, so there are no bias transients.

**Power sequencing.** The PA LDO comes up with the RF rails. The ADF4351 RF output stays disabled (MTLD) until lock, so the PA sees no drive during power-up.

**DC current:** about 34 mA from 3.3 V (≈112 mW in). Efficiency at +4 dBm is about 2 %. This is acceptable for a small-signal buffer, but it counts in the R-12 battery budget.

## 5. Recommendations

1. **Set the J_ANT setpoint to +3.0 dBm nominal** (replacing +6 dBm). Program the ADF4351 at +5 dBm, fit a select-on-test π pad (nominal 3–4 dB) and fit the low-gain feedback PA. Worst case is +8.3 dBm, or +9.3 dBm with U.
2. **If the TA does not require the PA to be installed,** omit it (0 Ω link and pad re-selection). The output becomes −0.2 dBm nominal and +3.8 dBm worst. The PA then remains a "designed, not installed" block, which needs the A-03 decision.
3. **Do not raise the setpoint above +3.7 dBm** unless select-on-test calibration is adopted and its residual terms are measured; even then, not above +5.0 dBm.

## 6. Needed from datasheets or measurement

- **UTC 2SC3355 datasheet:** hFE class (the suffix of the ES part), P_C, Tj max, VCEO, Cre (Cμ), fT test conditions, package outline and θ_JA. It was downloaded but not read; the PDF must be read with a proper viewer and the values logged in `research/datasheet_register.csv`.
- **2SC3355 S-parameters:** vendor S2P at about 3 V / 30 mA if one exists, otherwise VNA measurement of the built stage. Required before any stability claim.
- **ADF4351 output-power tolerance** versus temperature and units at the +5 dBm setting. This replaces the ±3 dB ASSUMED value and could raise the allowed setpoint.
- **Measured chain losses** (BPF, switch, LPF) and the power-meter/attenuator uncertainty U.

## 7. Proposed shared-document updates (not edited here)

- `design_parameters.json`:
  - `rf_chain_assumptions.antenna_port_target_dBm`: 6 → **3** (PROPOSED, this study).
  - `synthesizer.rf_output_power_setting_dBm`: keep at 5, with the source text "max setting: fault-proof level plan".
  - Add `rf_chain_assumptions.pa_gain_dB = 6.9` (CALCULATED conceptual), `pa_gain_tol_dB = 1.0` (ASSUMED), `trim_pad_dB = 3.5` (PROPOSED, select-on-test) and `meas_uncertainty_dB = 1.0` (ASSUMED).
  - Update `rf_level_plan.py` to include the trim pad and the U term in a future revision (ECR).
- ICD:
  - RF4 / J_ANT setpoint: "≤ +4 dBm proposed" → "+3.0 dBm nominal; worst +8.3 dBm (+9.3 dBm with U)".
  - Add the trim-pad interface between the BPF and the switch.
  - V_PA: 3.3 V dedicated LDO at about 35 mA.
- RTM:
  - R-06 evidence: `calculations/output/pa_study.json` (CALCULATED level scheme). The status stays OPEN until measured.
  - R-08: the PA harmonic estimate is CONCEPTUAL; LPF-C7 margin noted.
  - R-12: add the PA current (34 mA) and the switch bias (25 mA).
- Assumptions register:
  - C-06: PA gain tolerance ±2 → ±1 dB (resistor-defined feedback; conceptual corners give ±0.8 dB).
  - C-07: +6 → +3 dBm.
  - Add rows for the 2SC3355 hybrid-π parameters, θ_JA, P_C and U = 1 dB, all ASSUMED.
- Engineering change log: the setpoint change and the "ADF4351 at maximum setting plus select-on-test pad" scheme need an ECR (`engineering-change-review`) before they are frozen.
