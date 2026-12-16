# RF switch and PA: ES-only re-tune (P0.2 / S0.2)

Revision P0.2 / S0.2, 2026-12-16.

**Status labels:**
- Switch and PA figures are **CALCULATED** (`calculations/rf_switch.py`, `calculations/pa_study.py`) and **SIMULATED** (qucsator_rf from Qucs-S 26.2.0, and ngspice-47).
- All device models are ASSUMED, generic third-party or CONCEPTUAL (section 7).
- Nothing is MEASURED.
- The envelope LUT remains **to be calibrated on hardware**.
- No firmware, BOM, requirements, `design_parameters.json` or other report was edited.

Scope of the re-tune:
- Every part of the double-π 1N4148W switch, its envelope driver and the 2SC3355 PA is now a value **in stock at Electronic Source Thailand (ES)**.
- The simulation recommendations from `rf_switch_simulation.md` were applied: Q1 headroom fixed, and the OFF shunts reverse-biased in key-ON.
- Both blocks were re-verified by calculation and by simulation.

Scripts and outputs:

| Item | Path | Notes |
|---|---|---|
| Calculation (switch) | `calculations/rf_switch.py` | Writes `output/rf_switch.json` |
| Calculation (PA) | `calculations/pa_study.py` | Writes `output/pa_study.json` |
| Simulation (switch) | `simulation/rf_switch/run_rf_switch.py` | About 94 s; results in `results/rf_switch_sim.json` and `rf_switch_comparison.csv` |
| Simulation (PA) | `simulation/amplifier/run_pa.py` | About 43 s; results in `results/pa_sim.json` and `pa_comparison.csv` |
| Tests | `calculations/tests/test_rf_switch_pa.py`, `simulation/rf_switch/test_rf_switch_sim.py`, `simulation/amplifier/test_pa_sim.py` | Run with `py -m pytest calculations/tests simulation/rf_switch simulation/amplifier -q -p no:anyio`: **195 passed** |

Tool paths can be overridden with the environment variables `CW_NGSPICE`, `CW_QUCSATOR`, `CW_NGSPICE_EXAMPLES` and `CW_QUCS_LIB`.

## 1. What changed

### 1.1 Envelope driver (P0.1 → P0.2)

| Ref | P0.1 | P0.2 (ES-stocked) | Why |
|---|---|---|---|
| R1 / C1 | 330 Ω / 680 nF | 330 Ω / **470 nF** X7R 0805 | ES has no 680 nF ceramic. The network is re-scaled rather than built from 470 + 220 nF. |
| Ra / C2 | 1.0 kΩ / 330 nF | **2.2 kΩ** / 330 nF | Restores the corner frequency with the smaller C1 |
| Rb (to 5 V) / Rc (to GND) | 1.1 k / 1.1 k (1.1 k not at ES) | **2.2 k / 1.0 k** | Lower and narrower V_ctl range (1.23–2.30 V) |
| Q2 reference | 680 / 680 Ω (2.50 V) | **1.2 k / 680 Ω** (1.81 V) | Lowers the operating point for Q1 headroom |
| Re (each emitter) | 22 Ω | **10 Ω** | Smaller steering swing is needed, so codes 67–221 are used (P0.1 LUT: 46–255; the first P0.2 trial with a wide swing: 121–255) |
| R_T (tail) | 75 Ω (0 stock at ES) | **49.9 Ω** | Keeps a tail of about 25 mA at the lower emitter voltage |
| Q1, Q2 | PN2222 stand-in, ES not checked | **MMBT2222A** (onsemi MMBT2222ALT1G) | ES-stocked, SOT-23, 40 V / 0.6 A |

Filter (CALCULATED):
- f₀ = **1026 Hz** (target about 1.08 kHz, −5 %), Q = 0.49.
- Attenuation is **−71.4 dB at 62.5 kHz** (target ≥ 70 dB) and −24.2 dB at the 4 kHz table step.
- DC group delay is 0.32 ms.
- Maximum PWM-pin current is 4.9 mA.

The P0.2 values were chosen by a search restricted to ES-verified values. The constraints were:
- Q1 V_CE ≥ 1.6 V (calculated);
- I_series 23.5–27 mA at code 255, with < 0.03 mA residual in the shunts;
- series current < 1 µA at code 0;
- 950 Hz < f₀ < 1250 Hz and ≥ 70 dB at the PWM frequency.

Among the solutions, the LUT that uses the most PWM codes was preferred.

### 1.2 RF path: OFF-shunt reverse bias (recommendation of `rf_switch_simulation.md` §4.3)

**Mechanism.** In P0.1 the 4.7 k cathode pull-ups held the three OFF shunt diodes at 0 V in key-ON. Their C_j(V) varactor action then set the ON-state H2 at −35 dBc.

**P0.2 change:**
- The shunt anode nodes A, M and B are now fed through their RFCs from **V_SH = V_A − 2 × 1N4148W**, with a 1.0 k bleed to GND and 1 nF + 10 nF bypass.
- The series string is fed from V_A at a **new A′ island**: A → 1 nF → A′, with one extra 560 nH RFC from V_A to A′, and D1's anode at A′.
- The cathode pull-ups still go to V_A. In key-ON the shunt junctions therefore sit at **−1.27 V (calculated), −1.25 V (ngspice driver), −1.28 V (ngspice RF netlist)**, which is inside the requested 1–2 V.
- In key-OFF, Q2's current forward-biases the shunts as before. V_SH falls only from 3.68 V to 3.52 V.

**Python model.** The pull-ups are now modelled explicitly. Each pull-up supplies (V_rev + V_F)/R_pu before the shunt diode conducts (`shunt_state`), and C_j follows (1 + V_r/0.75)^−0.33. This also removes the P0.1 inconsistency in which the 0.03 mA residual steering current was put through the shunt diodes; the simulation had shown the pull-ups take it.

### 1.3 RF chokes and passives (switch and PA)

The 470 nH LQW18AN-class choke assumed before is **not stocked at ES**. Its replacement is **Murata LQW2BASR56J00L**:
- 560 nH ±5 %, 0805;
- SRF 270 MHz, 230 mA, DCR 1.9 Ω (ES listing);
- Q at f₀ is ASSUMED to be 25 (Q curve not read).

Check against 146.85 MHz (CALCULATED, model (r_s + jωL) ∥ C_p):

| Quantity | 560 nH LQW2BAS (P0.2) | 470 nH assumed (P0.1) |
|---|---|---|
| f₀ / SRF | 0.54 (SRF = 1.84 f₀) | 0.24 |
| \|Z\| at f₀ / 2f₀ / 3f₀ | 734 / 5594 / 932 Ω | 462 / 1141 / 2823 Ω |
| Behaviour at 2f₀ | Close to self-resonance; capacitive above 270 MHz | Inductive |
| Equivalent parallel R at f₀ | 12.9 kΩ | n/a |
| \|Z\| / RL_eff (34 Ω) at the PA collector | 21.6 | 13.6 |
| DC current: switch (≈ 25 mA) / PA (I_c max 35.4 mA) | Margin 9.2× / 6.5× against 230 mA | n/a |

The choke is above its SRF at 2f₀ and 3f₀. This is covered by the wideband S-parameter and stability analyses (10 MHz–3 GHz), which include C_p. The SRF tolerance should be confirmed with a VNA (section 7).

Other ES substitutions:
- **1 nF C0G is 0805** (Walsin 0805N102J500CT). There is no 1 nF C0G in 0603 at ES. ESL is still ASSUMED to be 0.6 nH.
- **PA Rf = 150 Ω + 10 Ω in series** (no 160 Ω at ES).
- **PA bulk decoupling is 1 µF X7R 0805.** The 10 µF CL21A106KAYNNNE is listed at ES with 0 stock. The 10 µF part acted below 100 kHz only, and the LDO output capacitor provides the bulk.

## 2. Switch results: calculation vs simulation

### 2.1 Small signal (qucsator, same linear model as the Python cascade)

| Quantity, at PWM code 255 / 0 steering currents | Python | qucsator | Max \|Δ\|, 10 MHz–1.5 GHz |
|---|---|---|---|
| IL ON, nominal / worst / best | 0.685 / 0.980 / 0.576 dB | 0.685 / 0.980 / 0.576 dB | 4.8e-8 dB (all S-parameters, all corners) |
| S11 ON, nominal / worst | −17.0 / −20.9 dB | Same | Same |
| Isolation OFF, nominal / worst / best | 82.5 / 61.0 / 104.5 dB | Same | Same |
| Touchstone file check (`rf_switch_PI2_{on,off}.s2p`) | n/a | ≤ 9e-9 dB | n/a |

Other calculated figures:
- In the 20 mA / 0 mA topology table, the double π gives IL 0.76 / 1.09 dB and isolation 85.1 / 63.2 dB, or 58.3 dB with the 60 dB layout floor.
- Shunts at 0 V (the P0.1 bias) with the new currents would give 0.64 / 0.98 dB. The reverse bias therefore changes IL by ≤ 0.04 dB.
- The reduced shunt C_j produces a ≤ 0.02 dB dip near full ON, so the curve is monotonic within 0.05 dB.

### 2.2 Large signal (ngspice transient + FFT, −1.5 dBm nominal / +2.5 dBm worst)

**Harness check.** The quasi-static harness card was re-run against `qs_series`. Agreement is within 0.01 dB on IL and 0.01 dB on H2.

**ON-state harmonics, same currents, P0.1 bias vs P0.2 bias:**

| Card, level | P0.1 (shunts 0 V): H2 / H3 | **P0.2 (shunts −1.28 V): H2 / H3** | H2 improvement | P0.2 H2 after LPF-C7 (−37.1 dB) |
|---|---|---|---|---|
| TI 1N4148, −1.5 dBm | −35.4 / −50.7 dBc | **−48.0 / −76.7 dBc** | **12.6 dB** | −85.1 dBc |
| TI 1N4148, +2.5 dBm | −26.8 / −33.4 dBc | **−43.9 / −68.7 dBc** | **17.1 dB** | **−81.0 dBc (worst ON)** |
| TT 4 ns (ASSUMED), −1.5 dBm | −40.6 / −56.0 dBc | −53.2 / −81.2 dBc | 12.5 dB | −90.3 dBc |
| TT 4 ns (ASSUMED), +2.5 dBm | −33.1 / −39.5 dBc | −49.1 / −73.1 dBc | 16.0 dB | −86.2 dBc |

**Diagnostic: the shunt CJO set to 0, ON state, TI card:**
- P0.1 → −51.9 dBc.
- P0.2 → −110 dBc.
- The remaining P0.2 H2 of −48 dBc is therefore the reverse-biased C_j(V) varactor. More reverse bias would reduce it further (one more dropper diode gives about 2 V), but it is not needed.

**IL ON (ngspice):** 0.37 dB (TI) and 0.36 dB (TT 4 ns). **Isolation OFF:** 125 dB (TI) and 115 dB (TT 4 ns). Both are lumped values; the ASSUMED 60 dB layout floor applies.

**Ramp harmonics (H2 relative to the full-ON carrier, sampled at 10, 15, 18, 20, 21, 22, 23 and 24 mA series current):**

| Card | P0.1 worst (same points) | P0.2 worst | P0.2 after LPF-C7 |
|---|---|---|---|
| TI 1N4148 | −14.8 dBc (24 mA) | −12.4 dBc (22 mA) | −49.5 dBc |
| TT 4 ns | −12.2 dBc (22 mA) | −12.9 dBc (20 mA) | −50.0 dBc |

**Correction to `rf_switch_simulation.md`.** Its "worst ramp −21.9 dBc → −59 dBc after LPF" was sampled only at 0.3, 1, 3, 10 and 20 mA, which misses the peak where the shunts turn off. With dense sampling, the ramp H2 peak is about −12 dBc relative to ON **with either bias network**; the reverse bias only moves the peak along the ramp. After LPF-C7 it is **−49.5 dBc**, a 3.5 dB margin to −46 dBc. The peak is transient (a few ms per edge) and depends on the CALCULATED 37.1 dB LPF rejection at 2f₀. It must be checked with the Appendix B sweep while keying.

### 2.3 Envelope driver (ngspice-47, MMBT2222A card, TI diode card)

| Quantity | Python (CALCULATED) | ngspice (SIMULATED) | Δ / comment |
|---|---|---|---|
| V_ctl at code 0 / 255 | 1.229 / 2.297 V (unloaded); 2.238 V loaded | 1.233 / 2.228 V | The ON value includes the Q1 base current (β ≈ 230 in Python, BF 274 card) |
| V_ref | 1.809 V | 1.808 V | n/a |
| Series current, ON (D1) | 25.30 mA | 24.39 mA (D4 24.56 mA) | −3.6 %. Diode V_F and pull-up share. P0.1 sim was 24.38 mA. |
| Shunt diode current, OFF / ON | 17.78 / 0 mA (Q2 17.78, pull-ups take ≈ 1.2) | 16.15 / 0.000 mA | The pull-ups take 1.4 mA in OFF |
| **Q1 V_CE, ON** | **1.84 V** (P0.1 model: 0.91 V) | **1.81 V** (P0.1 sim: 0.86 V) | **Target ≥ 1.5 V: PASS** |
| Q2 V_CE, OFF | 1.63 V | 1.60 V | n/a |
| Shunt reverse bias, ON | 1.27 V | 1.25 V | Target 1–2 V: PASS |
| 5 V rail current, OFF / ON | 25.8 / 34.1 mA (including the PWM pin) | 25.4 / 32.5 mA (5 V rail); PWM pin +1.1 mA ON | n/a |
| **Supply step at keying** | 8.3 mA (including the pin; P0.1 model 7.5 mA) | **7.1 mA** rail, 6.8 mA including the pin (P0.1 sim: 5.9 mA) | **Not reduced** (see below) |
| PWM sideband at 62.5 kHz (worst code 214) | −69.5 dBc | −70.2 dBc (ripple 88 µV) | ≤ −46 dBc: PASS (P0.1: −78 dBc) |
| Key-off (code 0), Python attenuator with simulated currents | −81.8 dBc | −81.3 dBc | With the 60 dB layout floor: −60.0 dBc (worst diodes −57.0 dBc) |
| RF 10–90 % rise, 60 WPM dot, P0.2 LUT | 2.94 ms | 3.46 ms (sim currents → Python attenuator) | +0.52 ms. LUT mis-calibration from V_ctl loading, finite β, diode V_F and AVR (code+1)/256. |
| Element-length error | −0.01 ms | −0.25 ms (1.2 % of a 60 WPM dot) | n/a |
| Same simulated currents through the SPICE `.ac` curve, TI / TT 4 ns | n/a | Rise 0.78 / 2.95 ms; element error −4.6 / −3.1 ms | The diffusion-capacitance curve again shows **the LUT must be measured** |

**DC operating-point sensitivity** (three NPN cards; code 255 / code 0):

| Card | Q1 V_CE, ON | I_D1, ON | Shunt diodes, OFF | Reverse bias, ON |
|---|---|---|---|---|
| MMBT2222A (Diodes Inc., Qucs-S lib) | 1.81 V | 24.39 mA | 16.15 mA | 1.25 V |
| MMBT3904 (Diodes Inc., Qucs-S lib) | 1.84 V | 24.02 mA | 15.97 mA | 1.07 V (Q2 leaves 0.17 mA, so more pull-up drop) |
| PN2222 (Fairchild, ngspice examples) | 1.83 V | 24.18 mA | 15.93 mA | 1.26 V |

**Q1 dissipation** is 45 mW (SOT-23; rating to be read from the datasheet). R_T dissipation is 32 mW on a 0.1 W part.

**Supply step: checked, not reduced.** With a resistor-tail pair, the step is ΔV/(R_T + Re). ΔV is the swing above V_ref needed to turn Q2 fully off. Q1 headroom caps R_T + Re at about 66 Ω. Reducing Re from 22 to 10 Ω was the only lever that did not cost headroom; at fixed headroom the remaining step of about 7 mA is inherent.

Why it is accepted:
- It follows the raised-cosine envelope, so it ramps over about 3 ms rather than stepping.
- It is drawn from the 5 V rail, not from the PLL's 3.3 V LDO rail.
- Adding the PWM-pin current, the step is about 1 mA larger than in P0.1.

**Action:** the power/PLL owner should include a 7 mA, 3 ms ramp on the 5 V rail in the rail/PSRR study (`simulation/power/`) before freezing. A constant-current tail does not fit within the swing and headroom limits; that was checked by hand.

## 3. PA results: calculation vs simulation (560 nH choke)

| Quantity (nominal unless stated) | Python (CALCULATED) | ngspice (SIMULATED) | P0.1 (470 nH) | Target | Verdict |
|---|---|---|---|---|---|
| S21 at f₀ (hybrid-π) | 6.892 dB | 6.892 dB (Δ < 1e-7 dB) | 6.873 dB | ≈ 6.9 dB | **PASS** |
| S11 / S22 at f₀ | −18.49 / −23.64 dB | −18.49 / −23.64 dB | −18.3 / −21.4 dB | < −15 dB | **PASS** |
| S21 range, 64 corners | 6.11–7.15 dB | 6.11–7.15 dB | 6.09–7.13 dB | ±1 dB tolerance | **PASS** |
| K_min, 64 corners, 100 kHz–3 GHz | 1.2697 | 1.2697 | 1.2705 | > 1 | **PASS** |
| μ_min, 10 MHz–3 GHz, 64 corners | 1.515 | 1.515 | 1.458 | > 1 | **PASS** |
| μ_min, 100 kHz–3 GHz | 1.001 (100 kHz, DC-block region, passive) | 1.001 | 1.0009 | n/a | Note |
| Gummel-Poon linearised: S21, K_min, μ_min | n/a | 6.90 dB, 1.285, 1.008 | 6.89 dB, 1.28, 1.005 | n/a | **PASS** |
| Bias I_c / V_CE / P_tr (GP nominal) | 32.25 mA / 1.81 V / 58.4 mW (now including DCR) | 32.11 mA / 1.82 V / 58.4 mW | 32.1 mA / 1.85 V / 59 mW | Not saturated; P_C rating ASSUMED ≥ 100 mW | **PASS (ASSUMED ratings)** |
| I_c spread; T_j worst (Ta 50 °C, θ 833 °C/W ASSUMED) | 27.2–35.4 mA; 99 °C | I_c min card 27.18 mA | n/a | < 150 °C | PASS (ASSUMED) |
| P1dB at output, nominal / I_c min | Clip onset +10.9 / +9.4 dBm | **+12.0 / +11.1 dBm** | +12.06 / +11.05 dBm | n/a | n/a |
| P_sat (+12 dBm in), J_ANT absolute cap | n/a | +12.1 dBm; +11.3 dBm at J_ANT | +12.4 dBm | n/a | **R-06 relies on the drive cap** |
| H2 / H3 at nominal drive (PA out +4.0 dBm) | −42.5 / −59.4 dBc | −43.5 / −58.0 dBc | −43.3 / −58.3 dBc | n/a | n/a |
| Harmonics after LPF, worst drive (both cards) | n/a | H2 **−73.7 dBc**, H3 **−104.8 dBc** | −73.5 / −105 dBc | ≤ −46 dBc | **PASS (27.7 dB margin)** |
| J_ANT at worst drive (P_in +1.41 dBm = ADF +3, passives +1, pad +0.3; LPF 0.759 dB) | Level scheme +8.3 dBm | **+7.48 dBm** | +7.49 dBm | ≤ +9.0 dBm (P + U ≤ +10) | **PASS** |
| Same, plus the excess gain of the highest-gain corner (+0.26 dB) | n/a | **+7.74 dBm**, giving **+8.74 dBm** with U = 1 dB | n/a | ≤ +10 dBm | **PASS** |

The PA was re-verified with the bias-point model now including the 1.9 Ω choke DCR (V_CE 1.87 → 1.81 V). Gain, match and stability change by ≤ 0.06 dB / 0.06 in μ, and S22 improves by 2.2 dB, because the 560 nH choke has a higher |Z| at f₀. Nothing in the level scheme changes: the pad is still 3.6 dB nominal and the worst case is +8.3 dBm arithmetic, +9.3 dBm with U.

## 4. Pass/fail against targets

| Target | Result | Verdict |
|---|---|---|
| Switch IL ≤ 1.1 dB | 0.685 nominal / 0.980 worst dB (calculated = qucsator); 0.37 dB ngspice TI | **PASS** |
| Isolation ≥ 50 dB | 82.5 / 61.0 dB (qucsator); 125 dB ngspice TI (lumped); 58.3 dB worst with the 60 dB layout floor | **PASS** (layout leakage not simulated) |
| Key-off ≤ −50 dBc | −60.0 dBc nominal, −57.0 dBc worst (with floor); −81.3 dBc simulated currents | **PASS** (7 dB margin worst) |
| H2 after LPF ≤ −46 dBc | ON: −81.0 dBc worst. Ramp peak: −49.5 dBc. | **PASS.** ON has a large margin; the ramp margin is only 3.5 dB and depends on the CALCULATED LPF. |
| OFF-shunt reverse bias 1–2 V, H2 improvement shown | −1.25 to −1.28 V; H2 improved by 12.5–17.1 dB (TI and TT 4 ns cards) | **PASS** |
| Q1 headroom V_CE ≥ ~1.5 V | 1.81 V (MMBT2222A); 1.81–1.84 V across 3 cards; 1.84 V calculated | **PASS** (P0.1: 0.86 V) |
| Supply step | 7.1 mA (5 V rail), shaped over about 3 ms | **CHECKED, not reduced.** Hand-off to the power study. |
| PWM sideband ≤ −46 dBc | −70.2 dBc | **PASS** |
| Filter corner ~1.08 kHz, ≥ 70 dB at 62.5 kHz | 1026 Hz, −71.4 dB | **PASS** |
| PA gain ≈ 6.9 dB | 6.89 dB (6.11–7.15 dB corners) | **PASS** |
| PA K > 1 and μ > 1 | K_min 1.270; μ_min 1.515 (10 MHz–3 GHz); 64 corners in Python and in ngspice | **PASS** (conceptual model) |
| PA harmonics after LPF ≤ −46 dBc | −73.7 dBc worst | **PASS** |
| J_ANT worst ≤ +10 dBm with the drive cap | +7.48 dBm (+7.74 dBm with corner gain), +8.74 dBm with U | **PASS** |
| All parts ES-stocked | Section 5. Every value is VERIFIED-LISTED with stock > 0. | **PASS** (stock as of 2026-12-16) |
| Envelope shape / LUT | Driver works as designed. The LUT depends on the diode model (rise 0.8–3.5 ms). | **CONDITIONAL:** calibrate on hardware |

## 5. ES parts (Electronic Source Thailand only)

Evidence codes:
- **S** = `bom/es_stock_check_2026-12-16.md`.
- **A** = `bom/es_availability.md` (2026-12-15).
- **F** = ES `tabs.asp?keyword=<MPN>` page fetched 2026-12-16 for this re-tune.

### Switch and driver

| Ref | Qty | Value | MPN (Mfr) | ES P/N | Stock | Evidence |
|---|---|---|---|---|---|---|
| D_SW1–5, D_SH1–2 | 7 | 1N4148W | 1N4148W (Diotec) | 1998-0041-6 | 3,690 | A |
| Q_SW1–2 | 2 | NPN 40 V / 0.6 A | MMBT2222ALT1G (onsemi) | 0235-0237-0 | 61,228 | S |
| L_SW1–6 | 6 | 560 nH, SRF 270 MHz, 230 mA | LQW2BASR56J00L (Murata) | 0160-0958-7 | 3,601 | S |
| C_SW (blocks and bypass) | 11 | 1 nF C0G 0805 | 0805N102J500CT (Walsin) | 0328-0182-8 | 34,963 | S |
| C_SW_LF | 2 | 10 nF X7R 0603 | CL10B103KB8NNNC (Samsung) | 0082-0223-8 | 142,262 | S |
| C_D1 | 1 | 470 nF X7R 50 V 0805 | 0805B474K500CT (Walsin) | 0328-0144-2 | 75,879 | S |
| C_D2 | 1 | 330 nF X7R 50 V 0805 | 0805B334K500CT (Walsin) | 0328-0205-4 | 168,488 | S |
| R_D1 | 1 | 330 Ω 1 % 0603 | 0603WAF3300T5E (Royalohm) | 0150-2825-4 | 45,508 | F |
| R_Rr2 | 1 | 680 Ω 1 % 0603 | 0603WAF6800T5E (Royalohm) | 0150-3281-2 | 32,465 | F |
| R_Da, R_Db | 2 | 2.2 kΩ 1 % 0603 | 0603WAF2201T5E (Royalohm) | 0150-2233-2 | 27,025 | F |
| R_Dc, R_BLEED | 2 | 1.0 kΩ 1 % 0603 | 0603WAF1001T5E (Royalohm) | 0150-2454-3 | 238,100 | S |
| R_Rr1 | 1 | 1.2 kΩ 1 % 0603 | 0603WAF1201T5E (Royalohm) | 0150-3845-2 | 107,082 | S |
| R_E1–2 | 2 | 10 Ω 1 % 0603 | 0603WAF100JT5E (Royalohm) | 0150-2826-7 | 28,739 | F |
| R_T | 1 | 49.9 Ω 1 % 0603 | 0603WAF499JT5E (Royalohm) | 0150-4273-8 | 57,048 | S |
| R_BAL2, 3, 5 | 3 | 22 Ω 1 % 0603 | 0603WAF220JT5E (Royalohm) | 0150-3053-6 | 15,412 | S |
| R_PU1–5 | 5 | 4.7 kΩ 1 % 0603 | 0603WAF4701T5E (Royalohm) | 0150-3222-1 | 36,263 | S |

### PA

| Ref | Qty | Value | MPN (Mfr) | ES P/N | Stock | Evidence |
|---|---|---|---|---|---|---|
| Q_PA | 1 | 2SC3355 | 2SC3355G-AL3-R (UTC) | 0282-0120-4 | 12,558 | A |
| L_PA | 1 | 560 nH | LQW2BASR56J00L (Murata) | 0160-0958-7 | 3,601 (shared with the switch: 7 in total) | S |
| R_PA1 | 1 | 680 Ω | 0603WAF6800T5E | 0150-3281-2 | 32,465 | F |
| R_PA2 | 1 | 1.0 kΩ | 0603WAF1001T5E | 0150-2454-3 | 238,100 | S |
| R_PAE1 | 1 | 12 Ω | 0603WAF120JT5E | 0150-3869-6 | 5,070 | F |
| R_PAE2 | 1 | 22 Ω | 0603WAF220JT5E | 0150-3053-6 | 15,412 | S |
| R_PAF1 | 1 | 150 Ω (Rf part 1) | 0603WAF1500T5E | 0150-3209-4 | 13,999 | S |
| R_PAF2, R_PASTAB, R_PADAMP | 3 | 10 Ω | 0603WAF100JT5E | 0150-2826-7 | 28,739 | F |
| C_PAIN, C_PAOUT, C_PAF | 3 | 1 nF C0G 0805 | 0805N102J500CT | 0328-0182-8 | 34,963 | S |
| C_PAE | 1 | 10 nF X7R 0603 | CL10B103KB8NNNC | 0082-0223-8 | 142,262 | S |
| C_PAD1 | 1 | 100 pF C0G 0603 | 0603N101J500CT (Walsin) | 0328-0164-6 | 16,401 | F |
| C_PAD2 | 1 | 100 nF X7R 0603 | 0603B104K500CT (Walsin) | 0328-0024-9 | 28,444 | F |
| C_PAD3 | 1 | 1 µF X7R 0805 | CL21B105KBFNNNE (Samsung) | 0082-0165-2 | 39,782 | S |

### Values checked and NOT usable (2026-12-16, keyword page shows "Product categories not found" or 0 stock)

- 56 Ω (0603WAF560JT5E): not found.
- 820 Ω (0603WAF8200T5E): not found.
- 160 Ω (0603WAF1600T5E): not found; Rf is made from 150 + 10 Ω.
- 10 µF CL21A106KAYNNNE (0082-0213-5): listed, 0 stock.
- 2.7 kΩ (0603WAF2701T5E, 0150-3832-5, 39,509 pcs): available but not used.

## 6. Envelope LUT note (firmware not changed)

PROPOSED P0.2 pre-distorted table (Python nominal model, re-tuned driver):

`67, 82, 98, 119, 140, 159, 173, 183, 191, 198, 202, 206, 210, 212, 214, 216, 217, 219, 220, 221`

| Table / curve, single 60 WPM dot | 10–90 % rise | Element-length error |
|---|---|---|
| P0.2 LUT, Python nominal | 2.94 ms | −0.01 ms |
| P0.2 LUT, Python worst diodes | 3.13 ms | +0.10 ms |
| P0.2 LUT, Python best diodes | 2.84 ms | −0.58 ms |
| P0.2 LUT, simulated driver currents | 3.46 ms | −0.25 ms |
| P0.2 LUT, SPICE TI `.ac` curve | 0.78 ms | −4.6 ms |
| P0.2 LUT, SPICE TT 4 ns `.ac` curve | 2.95 ms | −3.1 ms |
| Current linear firmware table, Python nominal | 1.21 ms | −1.95 ms |

How to read the table:
- The steering saturates at code ≈ 221, so codes 222–254 are unused during ramps. Steady key-ON stays at 255.
- The table is a **placeholder**. The P0.1 table (46 … 255) is no longer valid for the P0.2 driver.
- As before, **the LUT must be re-derived from the measured large-signal S21-versus-code curve** (`rf_switch_design.md` §5, item 3) before `firmware/` is changed.
- The `firmware/cw_tx/envelope_table.h` table is unchanged; `test_firmware_table_matches_header` still passes.

Spectrum (CALCULATED, 20 WPM message, nominal LUT):
- OBW99 is 109 Hz.
- Power outside ±2.5 kHz is −62.6 dB.

## 7. Limitations

- **Diodes.** There is still no 1N4148W vendor model. The TI generic 1N4148 card (TT 25.9 ns) and ASSUMED TT 2–20 ns cards bound the behaviour. The SPICE diode has no RF-resistance floor, so the charge-storage curves and the ramp-H2 peak are qualitative. The ramp H2 margin of 3.5 dB after the LPF must be measured.
- **NPN models.** The cards are Diodes Inc. MMBT2222A / MMBT3904 cards from the Qucs-S library (`Transistors.lib`, SHA-256 E0770B03…205F77, transcribed at run time) and the Fairchild PN2222. The ES parts are onsemi or Diotec, so the cards represent the same device type, not the actual part. The hFE spread (ASSUMED 100–300) is covered only by the three cards.
- **2SC3355.** The device model is still CONCEPTUAL (ASSUMED hybrid-π / Gummel-Poon). Stability needs a vendor S2P or a VNA measurement.
- **LQW2BASR56J00L.** The datasheet was not read. Q at f₀ (25) and the SRF tolerance are ASSUMED or taken from the ES listing. The choke operates at 0.54 × SRF, and SRF = 270 MHz is close to 2f₀ = 294 MHz. Measure |Z| (f₀, 2f₀, 3f₀) with a VNA, or confirm from the datasheet.
- **1 nF C0G 0805.** The ESL of 0.6 nH is ASSUMED; 0805 parts may be about 0.7–0.9 nH, which slightly lowers the isolation and shunt effectiveness.
- **Analysis scope:** lumped only (no layout or EM), a single temperature, and no Monte Carlo. The isolation above about 60 dB is not credible for hardware.
- **Envelope:** a hybrid of simulated currents and a calculated or `.ac` attenuator, not an RF co-simulation.

## 8. Proposed shared-document updates (not edited here)

- **`bom/bom.csv`:** add the rows given in the hand-off. Change the D_SW1–5 quantity to 7, or add D_SH1–2.
- **`bom/es_availability.md`:** add the 2026-12-16 F-evidence rows: 10, 330, 680, 2.2 k, 2.7 k and 12 Ω; 100 pF and 100 nF; the NOT FOUND values 56, 820 and 160 Ω; and 10 µF at 0 stock.
- **`reports/rf_switch_design.md` §4:**
  - P0.2 driver values and the reverse-bias network (V_SH, A′ island).
  - Correct the ramp-H2 statement (peak about −12 dBc relative to ON, −49.5 dBc after LPF).
  - Replace the LUT with the P0.2 placeholder.
- **`reports/rf_switch_simulation.md`:** the worst-ramp row (−21.9 dBc) was under-sampled. See section 2.2.
- **`reports/pa_design_study.md` §3:** RFC 470 nH → 560 nH LQW2BASR56J00L; Rf = 150 + 10 Ω; bulk 10 µF → 1 µF.
- **`design_parameters.json` (via ECR):**
  - `switch.*` driver values;
  - `switch_il_dB` note "0.68 nom / 0.98 worst CALCULATED, 0.37 SIMULATED (ngspice TI)";
  - a 5 V switch-load note: 25.4 mA OFF / 32.5 mA ON, with a 7 mA step shaped over about 3 ms.
- **Power study (R-12, `simulation/power/`):** add the switch load of 25–33 mA, including the 3.7 mA V_SH bleed, and the 7 mA envelope-shaped step on the 5 V rail.
- **ECR (`engineering-change-review`):** part substitutions (choke, driver values, NPN), the topology change (V_SH network plus the A′ island adds 2 diodes, 1 RFC, 1 nF, 1 k and 10 nF) and the new LUT placeholder.
- **Assumptions register:**
  - LQW2BAS Q = 25 and SRF from the ES listing;
  - the Qucs-S Diodes Inc. NPN cards;
  - 1 nF 0805 ESL;
  - V_SH reverse bias of 1.25 V nominal (about 1.07 V with a higher-β NPN).
