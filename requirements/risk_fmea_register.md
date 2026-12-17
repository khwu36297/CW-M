# Risk and preliminary FMEA register

Revision P0.1, 2026-12-15. Scores: S = severity, L = likelihood (1–5). RPN = S×L (preliminary).

## Risks (Master Brief §15, extended)

| ID | Risk | S | L | RPN | Mitigation / required action | Status |
|---|---|---|---|---|---|---|
| RK-01 | Appendix C GS data unavailable | 4 | 4 | 16 | Request from TA/INSTED; parameterised budget ready | OPEN |
| RK-02 | TCXO datasheet not yet read (output level vs REFin) | 3 | 2 | 6 | 32 MHz ES TCXO selected (ECR-003); read Epson datasheet, design AC-coupled REFin interface | OPEN |
| RK-03 | PLL loop filter not simulated (ADIsimPLL absent) | 5 | 4 | 20 | Install ADIsimPLL (owner/IT action); until then BLOCKED for fabrication | BLOCKED |
| RK-04 | Integer-boundary spur ±150 kHz and fractional spurs at 50 kHz spacing (P0.2 plan) | 4 | 2 | 8 | Offsets far outside 20 kHz loop BW; quantify in ADIsimPLL; close-in measurement | OPEN |
| RK-05 | 5 V Nano logic into ADF4351 | 5 | 3 | 15 | Unidirectional translator; LD back-path buffer | OPEN |
| RK-06 | Keying transients → OBW / spurs | 4 | 3 | 12 | Shaped envelope via switch/attenuator, not PLL on/off (see keying trade study) | OPEN |
| RK-07 | Over-power at antenna port (> +10 dBm) | 5 | 3 | 15 | Setpoint ≤ +4 dBm or post-calibration fixed pad; no adjustable power in firmware | OPEN |
| RK-08 | Coarse DIY PCB process degrades filters | 3 | 4 | 12 | Coupons, Manhattan option, measure before release | OPEN |
| RK-09 | Analyser overload gives false harmonics | 3 | 3 | 9 | 30 dB pad + 10 dB attenuation step check (App. B.5-7) | OPEN |
| RK-10 | Antenna mismatch | 3 | 3 | 9 | Adjustable dipole, VNA tuning | OPEN |
| RK-11 | Boost-converter noise on PLL supply | 4 | 3 | 12 | Separate LDO for RF, filtering, layout separation, measure ripple | OPEN |
| RK-12 | ADF4351 not stocked by ES at all (checked 2026-12-15) | 5 | 2 | 10 | Owner exception ECR-002: buy bare IC elsewhere. Residual risk: counterfeit/remarked parts and lead time → authorised channel only, inspect marking, record supplier | MITIGATED (residual OPEN) |
| RK-13 | Unintended RF during reset/bootloader | 4 | 2 | 8 | CE pull-down, MTLD, switch default off | OPEN |
| RK-14 | Li-ion cell abuse / fire | 5 | 2 | 10 | Protected cell, no on-board charging, fuse, reverse-polarity protection | OPEN |
| RK-15 | PA omitted without TA approval → rubric loss | 3 | 3 | 9 | PA study regardless; ask TA | OPEN |

## Preliminary FMEA (functional)

| Function | Failure mode | Effect | Cause | Detection | Mitigation |
|---|---|---|---|---|---|
| Frequency generation | PLL unlocked | Wrong/unstable frequency radiated | Loop filter, supply, reference missing | MUXOUT/LD, MTLD | Firmware waits for lock with timeout → FAULT; MTLD keeps RF muted |
| Frequency generation | Frequency offset > 1 kHz | R-02 fail, decoder misses tone | TCXO tolerance, wrong registers | Frequency counter | Error budget; register unit tests |
| Keying | Hard keying | Splatter, R-07/R-08 fail | Envelope shaper failure | OBW measurement | Shaped control, verify scope envelope |
| Keying | Key stuck on | Continuous carrier | Firmware hang | Scope / current | Watchdog, default-off hardware |
| Filtering | Filter detuned | Harmonic > −40 dBc | Component tolerance, parasitics | Analyser sweep | Monte Carlo, tuning, VNA check |
| Amplification | Oscillation | Parasitic spurs | Instability | Spur moves when touching cables | K/μ analysis, decoupling |
| Power | Battery under-voltage | Brown-out, unlock | Discharged cell | UVLO | Protected cell + UVLO |
| Power | Reverse polarity | Board damage | Wrong insertion | — | Series protection (P-FET/diode) |
| Interface | 5 V on 3.3 V pins | ADF4351 damage | Missing translator | Design review | Translator, review checklist |

## Risks added at M2 (2026-12-15)

| ID | Risk | S | L | RPN | Mitigation | Status |
|---|---|---|---|---|---|---|
| RK-16 | LPF IL > 1 dB if real inductor Q < ~25 | 2 | 3 | 6 | Read Murata Q/SRF data for 56 nH; measure on VNA | OPEN |
| RK-17 | BPF parasitic pass-band near 1.45 GHz (capacitor ESL + via inductance) | 3 | 3 | 9 | LPF covers it; short grounds, multiple vias; VNA sweep to 3 GHz | OPEN |
| RK-18 | VCO leakage at 2349.6 MHz not assessed | 3 | 3 | 9 | Measure; shielding; sweep to 3 GHz | OPEN |
| RK-19 | 1 MHz boost harmonics near the carrier (147th harmonic ≈ 150 kHz offset; tolerance can land on 146.85 MHz) | 4 | 3 | 12 | LC filter + LDO on 3V3_RF; layout separation; ripple ≤ 10 mV at VCO; measure | OPEN |
| RK-20 | No Li-ion protection IC on ES; ES cell likely unprotected | 5 | 3 | 15 | UVLO (LP3470), PTC, fuse, reverse FET; owner decision on an exception | OPEN — owner |
| RK-21 | 1N4148W is not a true PIN diode (distortion at low bias) | 3 | 3 | 9 | ≥ 20 mA on-bias, pad before switch, shunt end diodes, pre-distorted table, LPF | OPEN |
| RK-22 | PA unstable without feedback (bare K < 1) | 4 | 2 | 8 | Shunt-series feedback + base resistor (K ≥ 1.27 conceptual); VNA open/short test | OPEN |
| RK-23 | Envelope timing error from switch nonlinearity (−2.47 ms at 60 WPM with the linear table) | 3 | 3 | 9 | Regenerate the table from a measured curve | OPEN |
| RK-24 | Dipole too close to ground or mast | 3 | 3 | 9 | Tune at ≥ 1.5 m; keep ≥ 1 m from the mast | OPEN |

## Risks added from simulation (2026-12-16)

| ID | Risk | S | L | RPN | Mitigation | Status |
|---|---|---|---|---|---|---|
| RK-25 | OFF shunt diodes act as varactors → ON-state H2 ≈ −35 dBc before the LPF | 3 | 3 | 9 | Reverse-bias the OFF shunts by 1–2 V; LPF gives ≤ −59 dBc | OPEN |
| RK-26 | BPF stop-band above H5 is layout-sensitive (H7 notch lost, H8 down to 14 dB) | 3 | 4 | 12 | Credit only the LPF for H6–H10; VNA check of the built BPF | OPEN |
| RK-27 | The PA is not an output limiter (saturation ≈ +12.4 dBm) | 4 | 2 | 8 | Keep the ADF4351 at its fixed maximum and the pad fixed; no adjustable gain; measure the J_ANT worst case | OPEN |
| RK-28 | Switch driver near saturation (V_CE 0.86 V) and a 6 mA supply step on keying | 2 | 3 | 6 | Adjust the bias network in hardware; 5 V rail decoupling | OPEN |

## PLL update (2026-12-16)

| ID | Update |
|---|---|
| RK-03 | ADIsimPLL design done (run 2) and independently verified. Remaining: ES MPNs for the loop-filter parts and the TCXO phase noise. RPN lowered to 8 |
| RK-04 | ADIsimPLL worst-case fractional spurs −114 dBc (400 kHz) and −131 dBc (800 kHz), far below the limit. The integer-boundary spur at 150 kHz is not reported separately; measure close-in |
| RK-29 | Reference spurs are not modelled (charge-pump leakage set to 0 A). Must be measured (TP-1A close-in sweep) |

## Power-rail simulation update (2026-12-16)

| ID | Update |
|---|---|
| RK-19 | Conducted 1 MHz ripple path SIMULATED (behavioral): −112 dB to the VCO, spur ≤ −148 dBc even at 10 MHz/V pushing, so conducted ripple is not a concern. Radiated and layout coupling remain OPEN |
| RK-30 | **New:** ferrite-bead / LDO-Cin resonance at about 52 kHz (5 V → VCO only −32 dB there). Mitigation: a parallel 47 µF + 0.15 Ω damping branch (−45 dB). ES parts found 2026-12-16 (C_DAMP1 GRM32ER61C476ME15L ES 0160-0237-1, 47 µF 16 V X5R 1210, 24,752 pcs; R_DAMP1 KRL2012E-C-R150-F-T5 ES 0842-0054-7, 0.15 Ω 1 % 0805 1 W, 40 pcs; research/datasheet_notes_batch2.md §6); circuit location CN-18 PASS (WO-B14). **2026-12-17 (ECR-015): re-simulated with DC-bias-derated C (27.4 / 4.8 µF) and the Murata bead model, 9 corners incl. bead DC-bias ×0.35: peaking ≤ +0.33 dB, 0.15 Ω within R_opt 0.114–0.263 Ω → MITIGATED (SIMULATED); confirm ripple in TP-0 step 2** (reports/rk30_damping_c1.md) |

## ECR-008 updates (2026-12-16)

| ID | Risk | S | L | RPN | Mitigation | Status |
|---|---|---|---|---|---|---|
| RK-21 | (update) Varactor H2 from OFF shunts | — | — | — | Reverse bias −1.25 V: ON-state H2 −48 dBc before the LPF, −81 dBc after it | MITIGATED (simulated) |
| RK-23 | (update) Envelope LUT | 3 | 4 | 12 | The firmware table (0–255) **does not match** the new driver range (codes ~67–221); placeholder `67…221` in switch_pa_es_retune.md. Must be calibrated on hardware before RF tests | OPEN |
| RK-23 | (update 2026-12-17, ECR-018) Envelope LUT | 3 | 4 | 12 | Table now 34 ticks, pre-distorted from the SIMULATED switch curve (TT4n model): C9 PASS on that model only; the same table fails on the PY/TI models (rise 3.0–3.8 ms, timing −7.0…+5.6 %). Calibration-loop study shows each model passes once calibrated on its own curve → measure `firmware/calibration/switch_attenuation.csv` (code step ≤ 5 in codes 55–235) and regenerate before RF tests; verify with TP-1A envelope | OPEN |
| RK-23 | (update 2026-12-17, ECR-020/021) Envelope LUT | 3 | 3 | 9 | Default table is now the minimax over three switch models: worst PY 4.46 ms / +1.04 % (J 1.09, ngspice), TT4n and TI pass. Calibration procedure TP-1A §7 (RTL-SDR, staircase build, `envelope_calibration.py`) is ready and is MANDATORY before the demo (DEMO_checklist row 0) | OPEN (procedure ready, hardware needed) |
| RK-31 | H2 during the envelope ramp ≈ −12 dBc before the LPF → −49.5 dBc after it: only **3.5 dB** margin to −46 dBc (transient) | 3 | 3 | 9 | Measure the close-in and 2f0 spectrum while keying; consider slower ramp segments or a 9th-order LPF if needed | OPEN |
| RK-32 | 560 nH chokes: SRF 270 MHz is near 2f0 (293.7 MHz); Q ASSUMED 25 | 2 | 3 | 6 | VNA check of choke \|Z\| at f0 and 2f0 | OPEN |
| RK-33 | BPF loss is sensitive to inductor Q (Q 20 → 3.31 dB, over budget) | 3 | 2 | 6 | Murata S-parameter Q extraction in progress | OPEN |

| RK-16 / RK-33 | Closed 2026-12-16: Murata Q is 45.5 (33 nH) and 35.8 (56 nH). BPF IL 1.69 dB and LPF IL 0.74 dB at design Q |

## Owner review 2026-12-16

| ID | Update |
|---|---|
| RK-20 | **BLOCKED.** UVLO/PTC/fuse does not replace cell protection. A protected 18650, or a verified protection IC (overcharge, overdischarge, overcurrent, short circuit), is required before use. Needs a sourcing decision (no protection IC and no protected cell at ES) |
| RK-34 | Arduino board substitution: the ES item is "ATmega328PB-based". It must **not** be assumed equivalent to ATmega328P/Nano until bootloader, clock, pin mapping, timers (Timer1 tick, Timer2 OC2B on D3) and a firmware build/run are verified |
