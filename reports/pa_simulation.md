# PA (2SC3355 shunt-series feedback stage): circuit simulation

> **Update 2026-12-16 (ECR-008):** the PA uses a 560 nH choke and Rf = 150 + 10 Ω. Gain 6.89 dB, K_min 1.27, worst J_ANT +7.48 dBm. See [switch_pa_es_retune.md](switch_pa_es_retune.md).

Revision S0.1, 2026-12-16.

**Status: SIMULATED (ngspice-47) with a CONCEPTUAL device model.** The model is the ASSUMED hybrid-π, plus an ASSUMED Gummel-Poon card fitted to it. No 2SC3355 vendor SPICE or S2P model was available, so none of the figures below is a device result. Nothing is MEASURED.

This is the simulation counterpart of `reports/pa_design_study.md` and `calculations/pa_study.py` (Design Instruction s5.2).

- Script: `simulation/amplifier/run_pa.py`. Runtime about 41 s; it exits with code 2 and prints `BLOCKED` if ngspice is missing.
- Tests: `simulation/amplifier/test_pa_sim.py`. They skip if ngspice is missing.
- Netlists: `simulation/amplifier/netlists/`
  - `hpi_*.cir`: hybrid-π `.sp`
  - `corners/`: 64 corner runs
  - `gp_sp_*.cir`: Gummel-Poon `.op` + `.sp`
  - `tran/gp_*.cir`: power sweep
- Results: `simulation/amplifier/results/`
  - `pa_sim.json`, `pa_comparison.csv`
  - `pa_smallsignal_ngspice_vs_python.png`, `pa_large_signal_sweep.png`
  - `raw/`

## 1. Tool and settings

| Item | Setting |
|---|---|
| Simulator | ngspice-47 (`~/tools/ngspice-47/Spice64/bin/ngspice_con.exe`, env `CW_NGSPICE`) |
| Small-signal analysis | ngspice `.sp` (S-parameter analysis, supported in ngspice-47; see `examples/sp`). Ports are `V… portnum n z0 50`. Sweep: dec 50 from 100 kHz to 3 GHz, plus a single point at 146.85 MHz. Corners use dec 30. |
| Large-signal analysis | `.tran` with TMAX = T₀/128 over 5 µs, at T = 26.85 °C (VT = 25.852 mV, to match `pa_study`). `reltol = 1e-5`, `vntol = 1e-9`. FFT over the last 40 periods, with a settling check 100 periods earlier: \|ΔP_out\| ≤ 0.001 dB at every level. |
| Source and load | 50 Ω source (available power P_in) and 50 Ω load |
| Gain definition | Transducer gain: P_out(fund) − P_in,avail |

## 2. Model provenance

| Model | Source | Status |
|---|---|---|
| Hybrid-π (part a) | `pa_study.amp_sparams`, transcribed element for element into a native SPICE netlist: gm VCCS, rπ, Cπ, Cμ, r_o, rb + Lb, 0.2 Ω + Le, RE1, RE2 ∥ CE (with ESL), Rf + Cf, Rstab, R_TH, the RFC model with 10 Ω damping, and Cin/Cout with ESL. Parameters: `DEVICE_ASSUMED`, `DESIGN`. | ASSUMED (same model) |
| Gummel-Poon card (part b), nominal | Built by `run_pa.gp_card()` to match the `pa_study` ASSUMED values at the bias point. See the parameter table below. | **CONCEPTUAL / ASSUMED**. The values CJE 1.5 pF, VJE 0.8, MJE 0.4, MJC 0.33, VJC 0.75, TR 1 ns and RC 1 Ω are additional assumptions. There is no IKF, ISE, ITF or XTF, so high-injection and low-current β and fT roll-off are not modelled. |
| Gummel-Poon card, Ic_min corner | BF = 50, IS for VBE = 0.80 V at 27.2 mA (IS = 9.49e-16); otherwise as nominal | CONCEPTUAL |
| Search for a real 2SC3355 model | Not found. `grep` of the ngspice-47 examples found no 2SC3355 or NE856. A web search on 2026-12-16 found no citable vendor SPICE card; the NEC/Renesas/CEL NE856 datasheet pages could not be fetched (timeout / certificate error). | n/a |
| RFC (large signal) | 470 nH, DCR 1 Ω ASSUMED, Rp for Q = 30 at f₀, SRF 600 MHz | ASSUMED |
| Decoupling | 100 nF + 100 pF at the RFC cold end. The 10 µF part is omitted because it only acts below 100 kHz and would lengthen the transient. | Simplification |
| LPF used for "after LPF" figures | LPF-C7 realistic: IL 0.759 dB, rejection 37.1 dB at 2f₀ and 72.9 dB at 3f₀, capped at the 60 dB credible-rejection ceiling (`filter_synthesis.json`) | CALCULATED |

Nominal Gummel-Poon parameters:

| Parameter | Value | Matched to |
|---|---|---|
| IS | 7.82e-15 | VBE = 0.75 V at 32.2 mA, including the Early factor |
| BF | 120 | β |
| VAF | 30 | V_A |
| RB | 10 Ω | rb |
| RE | 0.2 Ω | Emitter series resistance |
| CJC | 0.811 pF | Cμ = 0.6 pF at V_CB = 1.12 V |
| TF | 29.2 ps | fT = 5 GHz at 32 mA |

Lb = 0.8 nH and Le = 1.0 nH are external.

## 3. (a) Small signal: hybrid-π in ngspice `.sp` vs `pa_study.py`

| Quantity, nominal at 146.85 MHz | ngspice | Python | Δ |
|---|---|---|---|
| S21 | 6.8731 dB | 6.8731 dB | < 1e-7 dB |
| S11 | −18.322 dB | −18.322 dB | < 1e-7 dB |
| S22 | −21.377 dB | −21.377 dB | < 1e-7 dB |
| S12 | −13.591 dB | −13.591 dB | < 1e-7 dB |
| K | 1.2956 | 1.2956 | < 1e-8 |
| μ | 1.838 | 1.838 | < 1e-8 |
| max \|ΔS\|, 1 MHz–3 GHz | 8e-9 (complex) | n/a | n/a |
| K_min, all 32 corners × Ic min/max | **1.2705** | 1.2705 | 1.7e-6 |
| μ_min, 10 MHz–3 GHz, all corners | **1.458** | 1.458 | 3e-6 |
| μ_min, 100 kHz–3 GHz, all corners | 1.0009 (at 100 kHz, where the DC blocks open; passive region) | 1.0009 | n/a |
| S21 corner range | 6.09–7.13 dB | 6.09–7.13 dB | < 2e-5 dB |
| Bare CE (no feedback), nominal | K_min 0.59, μ_min 0.78 | report: K −0.21 (worst corner) | n/a |

The bare CE row confirms that the bare stage is potentially unstable.

**Result:** ngspice and Python agree to numerical precision. Corner values differ by up to 3e-6 because ngspice uses a 30 points/decade grid against Python's 450-point grid. **The CALCULATED stability claim (K > 1 and μ > 1 over 10 MHz–3 GHz at all ASSUMED corners) is reproduced by an independent solver.** It is still a conceptual-model result.

## 4. (b) Large signal: conceptual Gummel-Poon card

### 4.1 DC bias and linearised small signal

| Quantity | ngspice GP (nominal) | Python `bias_point` | Δ | Likely cause |
|---|---|---|---|---|
| Ic | 32.11 mA | 32.25 mA | −0.4 % | rb, RE and Rstab drops, Early factor |
| V_CE | 1.846 V | 1.872 V | −1.4 % | RFC DCR 1 Ω and RC 1 Ω, which the Python model does not include |
| P_transistor | 59.3 mW | 60.4 mW | −1.8 % | Same as above |
| Supply current | 34.2 mA | about 34 mA | n/a | n/a |
| S21 at f₀ (`.sp` of the linearised GP stage) | 6.89 dB | 6.87 dB | +0.02 dB | Junction-capacitance bias dependence |
| S11 / S22 at f₀ | −18.3 / −21.1 dB | −18.3 / −21.4 dB | ≤ 0.3 dB | Same as above |
| K / μ at f₀ | 1.29 / 1.82 | 1.30 / 1.84 | n/a | n/a |
| K_min / μ_min, 1 MHz–3 GHz (nominal and Ic_min cards) | 1.28 / 1.005 (at 1 MHz, DC-block region) | n/a | n/a | n/a |
| Ic_min corner (β 50, VBE 0.80) | Ic 27.19 mA, V_CE 2.06 V, P 56.0 mW, S21 6.52 dB | Ic 27.22 mA, V_CE 2.08 V, P 56.7 mW | n/a | n/a |

### 4.2 Power sweep at 146.85 MHz

Nominal card:

| P_in (dBm) | P_out (dBm) | Gain (dB) | H2 (dBc) | H3 (dBc) | Ic avg (mA) | P_tr (mW) | V_CE min (V) |
|---|---|---|---|---|---|---|---|
| −25 | −18.11 | 6.89 | −66.0 | −103.0 | 32.11 | 59.5 | 1.79 |
| −10 | −3.12 | 6.88 | −50.9 | −73.3 | 32.12 | 58.5 | 1.55 |
| **−2.87 (level-scheme nominal)** | **4.00** | **6.87** | **−43.3** | **−58.3** | 32.13 | 54.6 | 1.17 |
| −1.0 (brief's "about −1 dBm") | 5.85 | 6.85 | −41.1 | −54.0 | 32.15 | 52.0 | 1.01 |
| **+1.43 (level-scheme worst max)** | **8.25** | 6.82 | −37.8 | −47.6 | 32.19 | 46.6 | 0.74 |
| +4 | 10.70 | 6.70 | −32.7 | −38.2 | 32.32 | 36.7 | 0.36 |
| +6 | 12.02 | 6.02 | −24.6 | −22.6 | 32.21 | 27.9 | 0.20 |
| +8 | 12.42 | 4.42 | −18.6 | −15.1 | 31.48 | 22.3 | 0.18 |
| +12 | 12.16 | 0.16 | −12.2 | −10.8 | 30.32 | 16.0 | 0.16 |

Ic_min card:
- Gain is 6.52 dB.
- At +1.43 dBm input: P_out 7.84 dBm, H2 −36.4 dBc, H3 −45.0 dBc.

| Quantity | Simulated | CALCULATED (`pa_study`) | Δ | Likely cause |
|---|---|---|---|---|
| Output P1dB, nominal | **+12.06 dBm** (P_in +6.2 dBm) | Clipping onset +10.9 dBm | +1.2 dB | Python uses a hard class-A current limit, I_c·RL_eff with RL_eff = 34 Ω. In the simulation the feedback stage keeps going into partial cut-off and saturation, so 1 dB compression happens above the onset. |
| Output P1dB, Ic_min | **+11.05 dBm** | Onset +9.4 dBm | +1.7 dB | Same as above |
| P_sat (P_in +8 to +12 dBm) | +12.4 dBm | n/a | n/a | n/a |
| H2 / H3 at P_out 4.0 dBm (nominal) | −43.3 / −58.3 dBc | −42.5 / −59.4 dBc | −0.8 / +1.1 dB | Close. The quasi-static junction model captures the main nonlinearity; the simulation adds reactances and Rf feedback. |
| H2 / H3 at P_out 9.3 dBm (Ic_min) | −31.3 / −37.3 dBc | −30.0 / −38.6 dBc | −1.3 / +1.3 dB | Same as above |
| Dissipation with drive | Falls from 59 to 47 mW at worst drive | Report: "highest at no drive" | n/a | Confirmed: class-A dissipation is highest at quiescence |

### 4.3 Level-scheme checks

Drive levels from `pa_study.level_scheme`:
- Nominal: setpoint +3 dBm, LPF 1 dB, gain 6.87 dB → PA input −2.87 dBm.
- Worst maximum: +3 (ADF) + 1 (passives) + 0.3 (pad) → +1.43 dBm.

| Check | Result | Target | Verdict |
|---|---|---|---|
| PA output at nominal drive | +4.00 dBm, giving J_ANT +3.24 dBm with the 0.759 dB LPF (+3.0 dBm with the 1.0 dB allowance) | +3.0 dBm setpoint | **PASS** |
| PA output at worst drive (worse of the two cards) | +8.25 dBm, giving J_ANT **+7.49 dBm** (0.759 dB LPF) or +7.25 dBm (1.0 dB LPF) | ≤ +8.3 dBm (level-scheme worst); ≤ +9.0 dBm so that P + U ≤ +10 | **PASS** with 0.8 dB margin. The level scheme also adds a +1 dB PA-gain tolerance, which is not modelled here. |
| Absolute PA output cap (P_sat) | +12.4 dBm, giving J_ANT +11.4 dBm | n/a | **Note.** The PA is not a +10 dBm limiter. R-06 compliance relies on drive being capped by the ADF4351 maximum setting and the fixed pad, as in the level scheme, not on PA clipping. The design report's statement that the clipping onset is "+9.4 dBm (Ic min) … further drive compresses" is optimistic by 1.7–2.4 dB for this model. |
| Harmonics after LPF, nominal drive | H2 −43.3 − 37.1 = **−80.4 dBc**; H3 −58.3 − 60 (ceiling) = **−118 dBc** | ≤ −46 dBc | **PASS** |
| Harmonics after LPF, worst drive | H2 **−73.5 dBc**; H3 **−105 dBc** | ≤ −46 dBc | **PASS** with more than 27 dB margin |
| Stability | K > 1 and μ > 1, 10 MHz–3 GHz, all ASSUMED corners (hybrid-π); GP K_min 1.28, μ_min 1.005 at 1 MHz | K > 1 and μ > 1 | **PASS** (conceptual) |
| Gain | 6.87 dB (hybrid-π), 6.89 dB (GP `.sp`), 6.89 dB (GP transient at −25 dBm) | About 6.9 dB | **PASS** |
| DC: Ic, V_CE, dissipation | 32.1 mA, 1.85 V, 59 mW (Tj ≈ 62 °C at 25 °C with θ_JA 625 °C/W ASSUMED) | Within P_C, ASSUMED ≥ 100 mW | **PASS** (ASSUMED ratings) |

## 5. Limitations

- No real 2SC3355 model. Both device models are conceptual and derived from the same ASSUMED parameters, so the simulation checks the circuit implementation and the large-signal mechanism, not the device. The Gummel-Poon card has no high-current β roll-off (IKF), no fT roll-off (ITF/XTF) and no low-current recombination (ISE). Real compression and harmonics may be worse.
- Single temperature (26.85 °C). No self-heating or Monte Carlo; only the nominal and Ic_min corners in large signal.
- No package or layout parasitics beyond Lb, Le and the ESLs. There is no EM model, so the stability results do not cover layout feedback paths.
- Load mismatch (SWR 2, open or short) was not simulated in this run.

## 6. Status label

The following are **SIMULATED (ngspice-47) with a CONCEPTUAL / ASSUMED device model**:
- PA small-signal gain, S11, S22, K and μ;
- DC bias;
- compression (P1dB);
- harmonics;
- the worst-case output against the level scheme.

The stability claim still needs a vendor S2P or a VNA measurement before it can be treated as a device result (R-06 / R-08 evidence remains OPEN until MEASURED).

## 7. Proposed shared-document updates (not edited)

- `reports/pa_design_study.md`:
  - §3/§4: add the SIMULATED column. In ngspice, K_min is 1.27 and μ_min (10 MHz–3 GHz) is 1.46, identical to the CALCULATED values. Gain is 6.87 dB, with P1dB of +12.1 dBm (nominal) and +11.1 dBm (Ic_min).
  - Replace "clipping onset +9.4 dBm caps the output" with "PA saturates at about +12.4 dBm. R-06 relies on the drive cap (ADF4351 at its maximum setting plus the fixed pad), not on PA clipping."
  - Worst-case J_ANT, SIMULATED: +7.5 dBm with the 0.759 dB LPF (level scheme +8.3 dBm).
- RTM R-06 / R-08: add `simulation/amplifier/results/pa_sim.json` (SIMULATED, conceptual model).
- Assumptions register: add the conceptual Gummel-Poon card parameters (CJE, TF, MJC, TR), RFC DCR 1 Ω, and "no 2SC3355 SPICE model found (2026-12-16)".
- `.claude/skills/simulation-and-model-validation/SKILL.md` and `rf-pa-and-switch/SKILL.md`: the tool audit says ngspice and QUCS-S are not installed. Both are now installed and smoke-tested, so the "SPICE power/bias BLOCKED" entries should be updated.
- Datasheet action (unchanged): read the UTC 2SC3355 datasheet (hFE class, Cre, fT conditions, P_C, VCEO). If a vendor or CEL NE856 SPICE card is obtained, rerun `run_pa.py` with it as a new card.
