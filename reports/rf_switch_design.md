# RF keying switch / shaped attenuator: design study

> **Update 2026-12-16 (SIMULATED, see [rf_switch_simulation.md](rf_switch_simulation.md)):**
> - At the real code-255 currents, IL is 0.88 dB nominal / 1.18 dB worst with ideal steering, or 0.75 / 1.00 dB with the simulated driver's pull-ups.
> - OFF shunt diodes act as varactors and give ON-state H2 ≈ −35 dBc (≤ −59 dBc after the LPF). Reverse-biasing them by 1–2 V is proposed.
> - The 5 V supply steps from 24.5 to 30.4 mA when keying, and Q1 V_CE is only 0.86 V when ON.
> - The envelope LUT depends strongly on diode TT, so it **must be calibrated on hardware**.

Revision P0.1, 2026-12-15. Status: **PROPOSED design, CALCULATED evidence only.** There is no circuit simulator, so nothing here is SIMULATED, and nothing is MEASURED. Every diode parameter is an ASSUMED range, because no 1N4148W datasheet or RF measurement has been read yet.

- Script: `calculations/rf_switch.py`
- Tests: `calculations/tests/test_rf_switch_pa.py`
- Outputs:
  - `calculations/output/rf_switch.json`
  - `rf_switch.png`
  - `rf_switch_PI2_on.s2p` and `rf_switch_PI2_off.s2p` (10 MHz to 1.5 GHz, nominal diode model)
- Related: `reports/keying_trade_study.md` (option A selected), `reports/pa_design_study.md` (level scheme)

## 1. Requirements and constraints

| Item | Value | Status |
|---|---|---|
| Envelope | Raised cosine with a 5 ms total edge, centred on the nominal Morse edge (firmware `envelope_table.h`, 20 ticks at 4 kHz) | SPECIFIED ~5 ms; convention OPEN (A-14) |
| Key-off carrier | ≤ −50 dBc at J_ANT; design to ≤ −56 dBc (6 dB margin) | PROPOSED, needs TA agreement |
| Spurious emissions | ≤ −40 dBc (internal target −46 dBc), including PWM-ripple sidebands | SPECIFIED (R-08) |
| Supplier | ES only: no PIN diodes; 1N4148/1N4148W, SKY13373-460LF, 2SC3355 are listed | bom/es_availability.md E-7 |
| Control | Nano Timer2 fast PWM on D3, 62.5 kHz, 8-bit; KEY_GATE on D4 | firmware/cw_tx/config.h (PROPOSED pin map) |

## 2. Why a 1N4148 is a poor PIN substitute (quantified)

A PIN diode behaves like a linear, current-controlled resistor only when two conditions hold:

1. f ≫ 1/(2πτ).
2. The stored charge I_DC·τ is much larger than the charge the RF swing removes in each half-cycle. That RF charge is Q_RF = 2·I_pk/ω.

The 1N4148 is a fast-recovery switching diode with a nanosecond lifetime. Its τ is ASSUMED to be 2–20 ns; read t_rr from the Diotec datasheet and measure.

CALCULATED with nominal +1.5 dBm at the switch (I_pk = 5.3 mA, Q_RF = 11.5 pC):

| Device | τ | f₀ / f_τ | I_DC needed for Q-ratio 10 | Q-ratio at 20 mA | Q-ratio at 1 mA |
|---|---|---|---|---|---|
| 1N4148 (ASSUMED) | 2 ns | 1.8 | 58 mA | 3.5 | 0.17 |
| 1N4148 (ASSUMED) | 4 ns | 3.7 | 29 mA | 6.9 | 0.35 |
| 1N4148 (ASSUMED) | 20 ns | 18 | 5.8 mA | 35 | 1.7 |
| PIN reference (not on ES) | 1 µs | 920 | 0.12 mA | 1700 | 87 |

At 146.85 MHz, f₀ is only 2–20 times f_τ. The 1N4148 therefore behaves partly as a quasi-static exponential junction, especially at the low currents it passes through during every ramp.

Worst-case bound from a quasi-static model (τ → 0), series diode in a 50 Ω path, harmonics before the LPF:

| I_DC | P at diode | H2 | H3 | IL (fundamental) |
|---|---|---|---|---|
| 20 mA | −1.5 dBm | −56 dBc | −78 dBc | 0.29 dB |
| 10 mA | −1.5 dBm | −44 dBc | −60 dBc | 0.50 dB |
| 3 mA | −1.5 dBm | −16 dBc | −25 dBc | 2.9 dB |
| 20 mA | +1.5 dBm (no pad) | −53 dBc | −72 dBc | 0.29 dB |
| 3 mA | +1.5 dBm (no pad) | −11 dBc | −25 dBc | 4.8 dB |

Consequences, all built into the design:

- **Lower the RF level at the switch.** A 3–4 dB select-on-test pad goes in front of it (it also sets the output level; see the PA report).
- **Bias the ON series diodes at ≥ 20 mA,** which is ≥ 2.5 × I_pk.
- **Put shunt diodes at the input and output nodes.** The OFF diodes then see almost no RF. An OFF shunt diode at 0 V bias gives H2 ≤ −71 dBc even at +2.5 dBm.
- **Pre-distort the firmware table.** The attenuation-versus-control curve is non-linear, and the large-signal curve differs from the small-signal one at low bias, so the table must be calibrated from a curve measured at the operating RF level.
- **Rely on the LPF for ramp harmonics.** During ramps the harmonics can reach about −10 dBc relative to the instantaneous carrier, which is itself reduced. The proposed LPF-C7 rejects 2f₀ by 37 dB (CALCULATED, `filter_synthesis.json`), so even −9 dBc becomes ≤ −46 dBc. This is transient only, and must be confirmed with the Appendix B sweep while keying.

## 3. Options compared (CALCULATED at 146.85 MHz, tail current about 18–25 mA, 1N4148W ASSUMED corners best / nominal / worst)

| Option | IL on, nom / worst | Isolation, nom / worst | Worst RL during ramp | Verdict |
|---|---|---|---|---|
| (a) Series-shunt, 2 diodes | 0.33 / 0.53 dB | 39.0 / 28.5 dB | 0.1 dB | Fails ≥ 56 dB |
| (d) T, 3 diodes | 0.61 / 0.99 dB | 59.1 / 42.4 dB | 0.1 dB | Fails at worst corner |
| (d) π, 3 diodes | 0.35 / 0.55 dB | 54.8 / 41.4 dB | 2.6 dB | Fails at worst corner |
| **(d) Double π, 5 diodes (PROPOSED)** | **0.82 / 1.09 dB** | **86.5 / 64.3 dB** (58.6 dB with the 60 dB layout floor) | 3.2 dB | **Meets ≥ 56 dB at all corners** |
| (b) SKY13373-460LF | Not modelled | ~30 dB "headline" | n/a | See below |
| (c) 2SC3355 keyed by bias | See below | ≤ 17 dB with feedback, ~51 dB on/off without | n/a | Rejected |

Notes on the modelled options:
- The worst corner assumes C_j = 4 pF at 0 V, K = 55 Ω·mA^0.9, R_b = 2 Ω and L_s = 1.5 nH.
- Isolation above about 60 dB is not credited, because of the ASSUMED layout and radiation leakage floor.
- With the same topology, a generic PIN diode would give more than 137 dB of isolation (lumped). This shows that C_j of the 1N4148 is what limits the design.

**(b) SKY13373-460LF.** The datasheet has not been read. Search snippets of Skyworks document 201264 (revisions L and O) give 0.1–6 GHz (or 0.1–8 GHz), 0.45 dB IL at 2.5 GHz, and "30 dB isolation up to 2.5 GHz". Its assessment:
- 146.85 MHz is close to the lower specified frequency edge.
- It is a digital on/off switch with µs edges, so it **cannot produce the 5 ms envelope**.
- Its roughly 30 dB isolation is below the 56 dB needed.
- It could only serve as a hard gate in series with a shaped stage, switched by KEY_GATE while the envelope is already below −56 dBc.
- Being a commercial IC, it would weaken the "designed block" rubric item. **TA question:** does a student-designed envelope driver around a commercial switch count? Since that switch cannot shape the envelope anyway, the discrete design is recommended.

**(c) 2SC3355 stage keyed by bias** (conceptual hybrid-π model from `pa_study.py`, ASSUMED parameters):
- **With resistive feedback**, S21 goes from +6.9 dB at 32 mA to between −9 and −17 dB at Ic ≤ 0.1 mA, because Rf feeds the signal straight through. That is only about 16–24 dB of on/off ratio.
- **Without feedback**, S21 goes from +25.4 to −26.2 dB (about 51 dB), but the stage is potentially unstable (K < 1).
- The phase moves by up to 80° over the ramp (AM-PM).
- S11 changes from −12 to −2 dB, which disturbs the BPF termination.
- The supply current is keyed at 30 mA, which modulates the rails near the PLL.

Rejected as the keying element. KEY_GATE gating of PA bias could be kept as a back-up isolation booster only.

## 4. PROPOSED design: double-π 1N4148W attenuator with complementary current steering

### 4.1 RF path

All diodes are 1N4148W (SOD-123, ES 199800416). Five diodes are needed plus spares.

- J_in: 1 nF C0G DC block
- **Node A**: D2 shunt (anode at A; cathode to 1 nF C0G to GND, and DC through 22 Ω ballast to Q2)
- **D1** series, anode A to cathode M′
- M′ to M through a 1 nF block
- **Node M**: D3 shunt, same arrangement as D2
- M to M″ through a 1 nF block
- **D4** series, anode M″ to cathode B′
- B′ to B through a 1 nF block
- **Node B**: D5 shunt
- 1 nF DC block to J_out

DC feeds:
- Node A (anodes of D1 and D2): RFC 470 nH from V_A = +5 V.
- M (D3 anode): RFC from V_A.
- B (D5 anode): RFC from V_A.
- Stacking choke M′ → M″, so D1 and D4 carry the same current.
- B′ (D4 cathode): RFC to the Q1 collector.
- 4.7 kΩ pull-ups from each cathode island to V_A, so OFF diodes sit at exactly 0 V and their DC is defined.

Six RFCs in total. Each RFC is a Murata LQW18AN-class part, with ASSUMED Q = 30 and SRF = 600 MHz; confirm the value and SRF are available on ES. Shunt cathode bypass: 1 nF C0G each, placed right at the via.

Layout:
- Ground vias at every shunt diode.
- A fenced, short RF path.
- The isolation credited is capped at 60 dB (ASSUMED layout floor). Measure it.

### 4.2 Envelope driver: Arduino PWM, 2nd-order RC, level shift, V-to-I steering pair

| Ref | Value | Function |
|---|---|---|
| R1 / C1 | 330 Ω / 680 nF C0G or X7R | Pole 1 (PWM pin load ≤ 5.9 mA) |
| Ra / C2 | 1.0 kΩ / 330 nF | Pole 2 |
| Rb (to +5 V) / Rc (to GND) | 1.1 kΩ / 1.1 kΩ | Level shift: V_ctl = 1.77 + 0.293·V_PWM, so 1.77–3.23 V |
| Q2 base reference | 680 Ω / 680 Ω divider from +5 V = 2.50 V | Ratiometric with the PWM swing |
| Q1, Q2 | NPN pair, general purpose. ES availability **NOT checked**; 2SC3355 (on ES) is electrically usable | Q1: series diodes (key ON). Q2: shunt diodes (key OFF) |
| Re (each emitter) / R_T (tail to GND) | 22 Ω / 75 Ω | Steering range about ±0.55 V around 2.5 V |

Filter (CALCULATED):
- f₀ = 1.08 kHz, Q = 0.47.
- Attenuation at 62.5 kHz PWM: −70.5 dB. At the 4 kHz table steps: −23.5 dB.
- DC group delay 0.31 ms. It is the same on both edges, so Morse timing is preserved.

Steering (behavioural, ASSUMED VBE = 0.75 V at 10 mA):

| PWM code | Series current | Shunt current (total) | State |
|---|---|---|---|
| 0 | 0.00004 mA | 17.9 mA | Key OFF |
| 255 | 25.3 mA | 0.03 mA | Key ON |

The supply current is roughly constant (18–25 mA from +5 V), so there is no keying-rate load step on the rails.

**Fail-safe:** if the PWM pin is at 0, or Hi-Z with the existing pull-down, V_ctl falls to 1.77 V and the shunts are fully on, so the key is OFF.

### 4.3 Shaping fidelity (CALCULATED, single dot at 60 WPM, 200 kHz model; staircase, 8-bit, RC-RC and attenuator curve)

| Case | 10–90 % rise | 50 % delay (rise / fall) | Element length error |
|---|---|---|---|
| Ideal raised cosine, 5 ms total | 2.95 ms | 0 / 0 | 0 |
| Current firmware table (linear duty, no pre-distortion) | 1.82 ms | 1.55 / −0.92 ms | **−2.47 ms (−12 % of a 60 WPM dot)** |
| **PROPOSED pre-distorted table, nominal diodes** | **2.92 ms** | **0.32 / 0.32 ms** | **0.000 ms** |
| Same table, worst diodes | 3.10 ms | 0.25 / 0.38 ms | +0.13 ms |
| Same table, best diodes | 2.86 ms | 0.60 / 0.04 ms | −0.56 ms (2.8 % at 60 WPM, 0.9 % at 20 WPM) |

PROPOSED pre-distorted 20-entry table (PWM codes, nominal model; **must be re-derived from the measured curve**):
`46, 62, 81, 108, 137, 162, 181, 194, 205, 213, 219, 224, 229, 233, 237, 240, 244, 248, 252, 255`

Spectrum of the message at 20 WPM (40 kHz model):

| Case | OBW99 | Power outside ±2.5 kHz | Power outside ±12.5 kHz |
|---|---|---|---|
| Ideal raised cosine | 108 Hz | −58.4 dB | −67.1 dB |
| Pre-distorted, nominal diodes | 109 Hz | −68.6 dB | −101 dB |
| Pre-distorted, worst diodes | 103 Hz | −68.5 dB | −101 dB |

The model limits these figures (see `keying_trade_study.md`). All cases are far inside the 5 kHz OBW99 limit.

PWM ripple sidebands at ±62.5 kHz: ≤ −76.6 dBc worst (code 222). They are transient and occur during ramps only. With duty 255 the output is DC. Code 0 gives the 1/256 AVR fast-PWM spike, which is negligible.

### 4.4 Key-off leakage (CALCULATED at PWM code 0, with the 60 dB layout floor)

| Diode corner | Isolation, raw → with floor | Margin to −50 dBc |
|---|---|---|
| Nominal | −83.4 → −60.0 dBc | 10.0 dB |
| Worst | −61.3 → −57.6 dBc | 7.6 dB |

Leakage ratios are unchanged by the PA, because the PA amplifies carrier and leakage equally. Leakage paths that bypass the switch (radiation from the PLL board, ground currents) are outside this model and must be measured with the key up.

## 5. What must be obtained or measured

1. **Diotec 1N4148W datasheet:** C_D versus V_R, t_rr, V_F(I_F). Replace the ASSUMED C_j, τ, Is and n.
2. **VNA S21/S11 of a single diode** (series and shunt jig) versus 0–25 mA at 146.85 MHz. This gives K and x and the RF resistance curve, and replaces the corner sets.
3. **Breadboard of the double π:** S21 at PWM codes 0–255 at the operating RF level (−2 to +1.5 dBm), which gives the large-signal curve; then regenerate the pre-distortion table. Also measure isolation with the real layout to replace the 60 dB floor assumption.
4. **Envelope on a scope through a detector, and close-in spectrum while keying.** Check the 10–90 % convention (A-14) and the Appendix B harmonic sweep with the key toggling.
5. **ES audit** of a general-purpose NPN pair (or confirm 2SC3355 for Q1/Q2), the RFC value and SRF, and the 680 nF / 330 nF capacitors.
6. **SKY13373 datasheet** (if the TA wants the IC compared): isolation and IL at 147 MHz.

## 6. Proposed shared-document updates (not edited here)

- `design_parameters.json`:
  - `rf_chain_assumptions.switch_il_dB`: keep 1.0 ASSUMED, add a note "CALCULATED 0.82 nom / 1.09 worst (rf_switch.py)".
  - Add `switch.key_off_target_dBc = −50` (PROPOSED).
  - Add `switch.topology = "double-pi 1N4148W"` (PROPOSED).
  - Add `switch.tail_current_mA = 18–25`.
- `firmware/tools/gen_headers.py`: add an optional pre-distortion LUT (`ENV_RAMP_UP` from measured data); the current linear table gives a −2.5 ms element-length error at 60 WPM with this attenuator.
- ICD:
  - KEY line: replace "D5/D6 (Timer0 PWM)" with D3 OC2B, plus the RC-RC and level-shift network above. V_ctl is 1.77–3.23 V and fails safe to key-off.
  - Add V_A = +5 V switch bias at about 25 mA.
  - RF3 note: switch RL is only 3 dB during ramps, so the pad in front isolates the BPF.
- RTM:
  - R-04 evidence: `rf_switch.json` (CALCULATED).
  - R-07: OBW99 about 110 Hz (CALCULATED ideal-oscillator).
  - R-08: note the PWM sidebands (≤ −76 dBc) and the ramp harmonics, which depend on the LPF.
- Assumptions register: add the 1N4148W RF parameters, τ, the 60 dB layout floor and the −50 dBc key-off target as ASSUMED / PROPOSED rows.
- TA questions:
  - Is −50 dBc key-off acceptable?
  - Does a commercial switch with a designed driver count as the designed block? Not needed if the discrete design is accepted.
