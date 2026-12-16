# RF keying switch (double π, 5 × 1N4148W): circuit simulation

> **Update 2026-12-16 (ECR-008):** the switch is retuned for ES parts and the OFF shunts are reverse-biased. See [switch_pa_es_retune.md](switch_pa_es_retune.md). **Correction:** the "worst ramp −21.9 dBc" below was sampled too sparsely. The ramp H2 peak is about −12 dBc before the LPF (−49.5 dBc after it).

Revision S0.1, 2026-12-16.

**Status: SIMULATED.** Tools: qucsator_rf (Qucs-S 26.2.0) and ngspice-47. All diode and transistor models are ASSUMED or third-party generic cards, not 1N4148W vendor models. Nothing here is MEASURED.

It is the simulation counterpart of `reports/rf_switch_design.md` and `calculations/rf_switch.py` (CALCULATED), per Design Instruction s5.2.

- Script: `simulation/rf_switch/run_rf_switch.py`. Runtime about 47 s; it exits with code 2 and prints `BLOCKED` if a simulator is missing.
- Tests: `simulation/rf_switch/test_rf_switch_sim.py`. They skip if a tool is missing.
- Netlists: `simulation/rf_switch/netlists/`
  - qucsator: `switch_PI2_{on,off}_{best,nominal,worst}.net`
  - ngspice: `single_*.cir`, `pi2_*.cir`, `ac_curve/*.cir`, `driver_*.cir`
- Results: `simulation/rf_switch/results/`
  - `rf_switch_sim.json`, `rf_switch_comparison.csv`
  - `switch_sparams_qucsator_vs_python.png`, `switch_harmonics_vs_bias.png`, `switch_envelope_driver.png`
  - `raw/` holds the simulator outputs.

## 1. Tools and settings

| Tool | Version | Path (env override) | Use |
|---|---|---|---|
| qucsator_rf | Qucs-S 26.2.0 distribution (`qucsator_rf -v` reports "Qucsator 1.0.8") | `~/tools/qucs-s-26.2.0/bin/qucsator_rf.exe` (`CW_QUCSATOR`) | Linear S-parameters, 50 Ω ports, list sweep of the 300-point Python grid (10 MHz–1.5 GHz) plus f₀, 2f₀ and 3f₀ |
| ngspice | ngspice-47 | `~/tools/ngspice-47/Spice64/bin/ngspice_con.exe` (`CW_NGSPICE`) | `.op`, `.ac` and `.tran` |

ngspice solver settings:
- `.tran`: TMAX = T₀/200 (34 ps) over 2 µs for the double π (1 µs for the single diode). FFT over the last 40 carrier periods, resampled to 256 points per period.
- `reltol = 1e-5`, `vntol = 1e-9`.
- Settling check: the same FFT taken 40 periods earlier. |ΔH1| < 0.01 dB at every bias point except the deep-off 0.3 mA point of the TT = 2–4 ns cards (≤ 0.36 dB, where the output is already 50–70 dB down).
- Convergence: the first transient step sometimes failed ("timestep too small" within the first picosecond). The runner retries with a different first step (tstep only; TMAX is unchanged) and keeps the netlist that converged.
- Damping resistors: 1 kΩ in parallel with the 1 nH package L and the 0.6 nH ESL. Their Q at f₀ is above 1000, so the effect is negligible.
- RF level: −1.5 dBm available at the switch input (nominal, `rf_switch.py`), and +2.5 dBm (worst).

## 2. Model provenance

| Model | Source | Status |
|---|---|---|
| Linear diode (part a) | Exactly as in `rf_switch.diode_z`: Rb + jωLs + (Rj ∥ Cj) with Rj = K/I^x. Corners best / nominal / worst from `DIODE_1N4148W`. RFC = (r_s + jωL) ∥ Cp, with r_s = ω₀L/Q. DC block = 1 nF + 0.6 nH. Same element order as `TOPOLOGIES['PI2']`. | ASSUMED (same model) |
| **TI 1N4148 card** | ngspice-47 `examples/p-to-n-examples/TLC555.LIB`, subckt `1N4148`, `.MODEL D_1N4148_1`. Card: IS = 1n, N = 1.7, RS = 2m, CJO = 4p, VJ = 0.75, M = 0.33, FC = 0.5, TT = 25.9n, BV = 75. It sits inside the Texas Instruments TLC555 PSpice macromodel ((C) 2011 TI, Analog eLab Design Center, 13 JUN 2011, v1.0). File SHA-256 `33238fb4…ac32fb24`. | Third-party generic card. It is **not** a Diotec 1N4148W model. RS = 2 mΩ is unphysical, so the nominal Rb = 1 Ω and Ls = 1 nH are added externally. Its TT = 25.9 ns also looks long against the usual 1N4148 t_rr ≤ 4 ns (datasheet not read here). |
| ASSUMED cards | IS = 2.7n, N = 1.8, RS = 1 Ω (nominal from `rf_switch.py`), CJO = 2 pF, VJ = 0.75, M = 0.33, TT = 2 / 4 / 10 / 20 ns (`TAU_1N4148_ASSUMED_s`). The harness card is the same with TT = 0 and CJO = 0. Ls = 1 nH external. | ASSUMED |
| PN2222 (steering pair) | ngspice-47 `examples/tclspice/tcl-testbench1/PN2222.mod` ("Fairchild pid=19 case=TO92 88-09-07"). SHA-256 `d8336b50…7404f57`. | Third-party generic stand-in for the unspecified NPN pair. ES availability not checked. |
| RFC, large signal | 470 nH, DCR 2 Ω (ASSUMED), Rp = 13.0 kΩ (Q = 30 at f₀), Cp for SRF = 600 MHz | ASSUMED |

The ngspice examples were searched first: `grep` for 1N4148, 2N3904, 2N2222 and PN2222. There is no 2N3904 card.

## 3. (a) Small signal: qucsator vs `rf_switch.py` (same-model check)

The steering currents are those of `rf_switch.steering` at PWM code 255 (ON: 25.31 mA series, 0.029 mA shunt total) and code 0 (OFF: 3.8e-5 mA series, 17.89 mA shunt).

| Corner / state | S21 qucsator | S21 Python | S11 (both) | max \|ΔS\| over 10 MHz–1.5 GHz |
|---|---|---|---|---|
| nominal ON | −0.881 dB | −0.881 dB | −15.26 dB | 1.6e-9 dB |
| worst ON | −1.176 dB | −1.176 dB | −22.47 dB | 1.6e-9 dB |
| best ON | −0.885 dB | −0.885 dB | −12.82 dB | 2.8e-9 dB |
| nominal OFF | −84.16 dB | −84.16 dB | −3.00 dB | 9.4e-9 dB |
| worst OFF | −62.42 dB | −62.42 dB | −4.61 dB | 7.2e-8 dB |
| best OFF | −106.2 dB | −106.2 dB | −1.96 dB | 1.9e-8 dB |

Other checks:
- Against `calculations/output/rf_switch_PI2_{on,off}.s2p`: max \|ΔS21\| ≤ 1.1e-8 dB.
- Reciprocity: \|S21 − S12\| ≤ 4e-16.
- Passivity holds everywhere: 1 − \|S11\|² − \|S21\|² ≥ 0.115.

**Result: the two tools agree to within 1e-7 dB.** The Python ABCD/scikit-rf cascade is therefore implemented correctly.

**Disagreement with the design report.** The report's "0.82 / 1.09 dB" IL (§3) was computed at 20 mA series and **0 mA shunt** (`topology_table`). At the real code-255 steering currents, the Python model itself gives 0.88 / 1.18 dB. The extra 0.06–0.20 dB comes from the 0.029 mA that the ideal steering model leaves in the shunt diodes.

In the simulated driver (§5), the 4.7 kΩ pull-ups take that current: the shunt diodes carry only 0.002 mA in total. That gives:

| Corner | IL at simulated currents (24.4 mA series, 0.002 mA shunt) |
|---|---|
| Nominal | 0.75 dB |
| Worst | 1.00 dB |

## 4. (b) Large signal: ngspice transient and FFT

### 4.1 Harness check (same equations as `rf_switch.qs_series`)

Quasi-static card (TT = 0, CJ = 0), single series diode, −1.5 dBm, 1 nF couplings:

| I_DC | IL ngspice / Python | H2 ngspice / Python | H3 ngspice / Python |
|---|---|---|---|
| 20 mA | 0.290 / 0.288 dB | −56.49 / −56.49 dBc | −77.97 / −77.98 dBc |
| 10 mA | 0.507 / 0.505 dB | −44.02 / −44.01 dBc | −59.63 / −59.62 dBc |
| 3 mA | 2.916 / 2.914 dB | −16.10 / −16.09 dBc | −25.09 / −25.08 dBc |
| 1 mA | 10.27 / 10.28 dB | −5.96 / −5.96 dBc | −20.61 / −20.57 dBc |

Agreement is within 0.01 dB IL and 0.05 dB on harmonics. The residual 0.002 dB IL comes from the 1 nF coupling caps, which are not in the Python model. **The transient/FFT harness is validated.**

### 4.2 Charge storage, single series diode, −1.5 dBm (H2 in dBc)

| I_DC | Python quasi-static (τ → 0) | TT 2 ns | TT 4 ns | TT 10 ns | TT 20 ns | TI card (TT 25.9 ns) |
|---|---|---|---|---|---|---|
| 20 mA | −56.5 | −69.3 | −79.7 | −95.1 | −107 | −112 |
| 10 mA | −44.0 | −57.2 | −67.7 | −83.1 | −95.0 | −100 |
| 3 mA | −16.1 | −34.0 | −46.3 | −62.2 | −74.2 | −79.2 |
| 1 mA | −6.0 | −9.1 | −17.3 | −42.2 | −55.3 | −60.4 |
| 0.3 mA | −2.9 | −5.4 | −5.7 | −11.2 | −29.8 | −38.1 |

This confirms that the Python quasi-static figure is a worst-case bound. Any TT ≥ 2 ns lowers the series-diode harmonics by 13 dB or more at the ON bias. The IL falls from 0.29 dB to about 0.09–0.14 dB, because the SPICE diffusion capacitance TT·g_d shunts r_d.

### 4.3 Full double π with bias network (−1.5 dBm, TI card)

The physical bias network (report §4.1) is included: V_A = 5 V, RFC feeds, stacking choke, 4.7 kΩ pull-ups and 22 Ω ballasts. The steering pair is replaced by ideal current sinks set so that the D1 current equals the target. Shunt currents follow `rf_switch.steering`.

| I_D1 (I_shunt total) | S21 ngspice .tran | S21 ngspice .ac | S21 Python (nominal) | H2 / H3 (dBc of the instantaneous carrier) | H2 relative to full-ON carrier |
|---|---|---|---|---|---|
| 0.3 mA (17.7) | −58.8 dB | −58.7 dB | −62.8 dB | −6.6 / −28.0 | −65.1 dBc |
| 1 mA (17.1) | −48.8 | −48.8 | −45.5 | −29.6 / −56.4 | −78.0 |
| 3 mA (15.6) | −46.4 | −46.4 | −32.4 | −55.6 / −88.5 | −102 |
| 10 mA (10.3) | −45.8 | −45.8 | −20.8 | −41.1 / −74.8 | −86.6 |
| 20 mA (2.9) | −34.3 | −34.5 | −9.7 | −27.9 / −58.7 | −61.9 |
| **ON, 25.3 mA (0.03)** | **−0.41** | −0.40 | −0.88 | **−35.0 / −49.9** | −35.0 |
| **OFF (17.9)** | **−125.2** | −125.2 | −84.2 | n/a | n/a |
| ON at +2.5 dBm | −0.46 | n/a | n/a | −26.3 / −32.5 | n/a |

With the ASSUMED TT = 4 ns card:
- ON: IL 0.35 dB, H2 −40.5 dBc, H3 −55.6 dBc.
- OFF: −116.6 dB.
- Ramp H2 relative to the ON carrier: at most −21.9 dBc (at 20 mA).

**Diagnostic: where the ON-state H2 comes from.** With the OFF shunt diodes' CJO set to 0 (otherwise the TI card), H2 falls from −35.0 to **−52.3 dBc**. The ON-state H2 is therefore dominated by the **varactor action of the three OFF shunt diodes**, which sit at about 0 V bias (the 4.7 kΩ pull-ups equalise anode and cathode) with C_j(V) = 4 pF. It is not caused by the series diodes.

`rf_switch.qs_shunt_off` models only the resistive junction (H2 ≤ −95 dBc), so it misses this mechanism. Even so, after LPF-C7 (37.1 dB at 2f₀, CALCULATED):

| Case | H2 at switch | H2 after LPF-C7 |
|---|---|---|
| Nominal level | −35.0 dBc | −72 dBc |
| Worst level (+2.5 dBm) | −26.3 dBc | −63 dBc |
| Worst ramp point | −21.9 dBc | −59 dBc |

All are ≤ −46 dBc. **Design note (PROPOSED, not edited):** to recover margin, reverse-bias the OFF shunt diodes in key-ON by 1–2 V instead of 0 V. For example, return their pull-ups to a rail above V_A, or lower the anode-feed voltage.

### 4.4 Attenuation curve (SPICE `.ac` along the steering line, 23 PWM codes)

The two diode models give very different attenuation curves:
- **Python (quasi-static Rj = K/I):** the curve is gradual.
- **SPICE cards with TT:** the shunt diodes' diffusion capacitance keeps the attenuator at −45 to −55 dB until the shunt current falls below about 3 mA. Attenuation then collapses over PWM codes 200–240. For example, at code 200 SPICE gives −35 dB (TI) or −16.5 dB (TT 4 ns), against −10 dB in Python.

Caveat: the SPICE diode treats Cd = TT·g_d as an ideal capacitor. A real switching diode at f·τ ≫ 1 has an RF resistance floor set by stored charge, which SPICE does not model. The SPICE curve therefore probably **over-states** the attenuation at low shunt current. The true curve lies between the two models and must be measured (report §5, item 3).

## 5. (c) Envelope driver: ngspice transient

Circuit: AVR fast PWM at 62.5 kHz on D3, high time (code + 1)/256, pre-distorted table `46 … 255`, held 250 µs per entry. Then R1/C1 330 Ω / 680 nF, Ra/C2 1 kΩ / 330 nF, level shift Rb/Rc 1.1 k / 1.1 k, Q2 reference 680/680 Ω, PN2222 pair with Re 22 Ω and R_T 75 Ω, and TI-card diode strings with pull-ups and ballasts. The test case is a single 60 WPM dot (20 ms), 40 ms simulated, TMAX 0.25 µs.

| Quantity | ngspice | Python (`rf_switch.py`) | Δ | Likely cause |
|---|---|---|---|---|
| V_ctl, code 0 / 255 | 1.774 / 3.177 V | 1.769 / 3.231 V | +0.005 / −0.054 V | Q1 base current loads the level-shift node (Python takes base current = 0). AVR (code + 1)/256 against Python's code/255. |
| Series diode current, ON | 24.38 mA (D1), 24.56 mA (D4) | 25.31 mA | −3.7 % | PN2222 V_BE and β against the ASSUMED 0.75 V and α = 1; island pull-up adds current to D4 |
| Shunt current total, OFF / ON | 17.43 / 0.002 mA | 17.89 / 0.029 mA | −2.6 % / n/a | Finite β; the pull-ups take the residual shunt current |
| Supply current, 5 V | 24.5 (OFF) to 30.4 (ON) mA | "roughly constant 18–25 mA" | ON is +6 mA | Q2 base-divider current, pull-up currents and the higher V_ctl load. The step at the keying rate is 6 mA, not ≈ 0. |
| Q1 V_CE minimum (ON) | 0.86 V | n/a | n/a | Q1 runs close to saturation: V_C ≈ 3.31 V against V_E ≈ 2.44 V. Margin is small. |
| PWM ripple sideband at code 222 | −78.4 dBc (V_ctl ripple 110 µV) | −76.6 dBc (113 µV) | −1.8 dB | Same filter; the attenuator slope comes from the hybrid model |
| **RF envelope 10–90 % rise / fall** (sim currents → Python attenuator) | **3.22 / 3.20 ms** | 2.92 / 2.91 ms | +0.30 ms (+10.6 %) | The V_ctl and I_on differences above shift the LUT calibration |
| 50 % delay, rise / fall | 0.59 / 0.07 ms | 0.32 / 0.32 ms | n/a | Same cause |
| Element-length error | −0.52 ms (−2.6 % of a 60 WPM dot) | 0.00 ms | n/a | Same cause |
| Rise with the SPICE `.ac` curve, TI / TT 4 ns | 1.06 / 2.49 ms | n/a | n/a | Diffusion-capacitance curve (§4.4); the LUT is mis-calibrated |
| Element-length error with the SPICE curve, TI / TT 4 ns | −3.71 / −2.14 ms | n/a | n/a | Same as above |
| Key-off (code 0), Python attenuator | −82.9 dBc | −83.3 dBc | +0.4 dB | n/a |

Interpretation:
- The driver circuit behaves as designed, within a few percent: the filter, the steering pair, fail-safe to OFF, and ripple at −78 dBc.
- The envelope shape depends entirely on the diode attenuation curve. The ±0.3 ms difference in rise time with the same (Python) curve comes from real driver non-idealities.
- With SPICE charge-storage curves the pre-distorted LUT gives much sharper edges: 10–90 % rise of 1.1–2.5 ms, with up to −3.7 ms element-length error. **This confirms the design report's requirement that the table be re-derived from a measured large-signal attenuation curve.**

## 6. Pass/fail against design targets

| Target | Result | Verdict |
|---|---|---|
| IL ON ≤ about 1.1 dB | qucsator (same model) at ideal-steering currents: 0.88 nom / 1.18 worst dB. At simulated driver currents: 0.75 / 1.00 dB. ngspice: 0.41 (TI) / 0.35 (TT 4 ns) dB. | **PASS** with the simulated driver. The ideal-steering worst corner (1.18 dB) FAILS by 0.08 dB and depends on the residual shunt current. |
| Isolation ≥ 50 dB (key-off −50 dBc; design ≥ 56 dB) | qucsator nom / worst: 84.2 / 62.4 dB. ngspice TI / TT 4 ns: 125 / 117 dB. Envelope key-off −82.9 dBc. All lumped; the ASSUMED 60 dB layout floor still applies (58.0 dB worst with the floor). | **PASS** (lumped). Layout leakage not simulated (no EM tool). |
| Envelope ~5 ms raised cosine (10–90 % ≈ 2.95 ms) | 3.22 ms with the Python curve; 1.06–2.49 ms with the SPICE curves | **CONDITIONAL.** The driver is OK; the LUT must be calibrated on measured hardware. |
| Spurious ≤ −46 dBc after LPF (switch contribution) | Worst H2 at ON: −26 dBc at +2.5 dBm → −63 dBc after LPF-C7; ramp ≤ −59 dBc | **PASS** (given the CALCULATED LPF rejection) |
| PWM sidebands ≤ −46 dBc | −78.4 dBc | **PASS** |

## 7. Limitations

- No 1N4148W vendor model. The TI card is a generic DO-35 1N4148 taken from a 555 macromodel, and its TT may not be representative. The SPICE diode has no conductivity-modulation or RF-resistance floor, so all charge-storage results are qualitative bounds.
- Bias in part (b) uses ideal current sinks; part (c) uses a generic PN2222 pair, not the eventual ES part.
- Envelope RF amplitude is a hybrid: SIMULATED currents mapped through either the Python attenuator or the SPICE `.ac` curve. It is not a full RF-plus-envelope co-simulation (5 ms against 6.8 ns would need about 10⁸ steps).
- Lumped only: no layout coupling, radiation or ground inductance. The isolation figures above about 60 dB are not credible for hardware.
- Python checks are at 27 °C / 300 K only; no temperature or Monte Carlo.

## 8. Status label

The following are **SIMULATED (qucsator_rf, Qucs-S 26.2.0; ngspice-47) with ASSUMED / generic models**:
- switch IL;
- isolation;
- harmonic generation;
- envelope-driver currents and filter behaviour.

The following remain CALCULATED or ASSUMED until measured:
- the RF envelope shape and the LUT;
- the layout isolation floor.

## 9. Proposed shared-document updates (not edited)

- `reports/rf_switch_design.md`:
  - §3/§6: quote IL at the real steering currents (0.88 / 1.18 dB for ideal steering, 0.75 / 1.00 dB with the simulated driver), not the 20 mA / 0 mA figure.
  - Add the SIMULATED evidence column.
  - Add the OFF-shunt varactor H2 mechanism (−35 dBc at ON) and the proposal to reverse-bias the OFF shunts.
  - Note the 6 mA supply step and Q1's 0.86 V V_CE headroom.
- `design_parameters.json`: add a note to `switch_il_dB` ("SIMULATED 0.4 dB ngspice TI card / 0.88 dB qucsator same-model").
- RTM R-04 / R-08: add `simulation/rf_switch/results/rf_switch_sim.json` as SIMULATED evidence with the generic-model caveat.
- Assumptions register: add the TI 1N4148 card provenance, TT uncertainty (2–26 ns), RFC DCR 2 Ω and the PN2222 stand-in.
- `simulation_plan.md` / skills: ngspice and qucsator are now installed. The `simulation-and-model-validation` skill text "NOT installed: … ngspice … QUCS-S" is out of date.
