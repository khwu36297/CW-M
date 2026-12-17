# WO-C8 key-off isolation and WO-C9 envelope / OBW99 (Phase C item 2), 2026-12-17

All results here are **SIMULATED**: ngspice-47 driver transient plus Python and SPICE-.ac switch models. Nothing in this report is MEASURED.

- **Reproduce:**
  - `py simulation/keying/run_c8_c9_envelope.py` (about 3 min), which writes `simulation/keying/results/c8_c9_envelope.json` and `.png`;
  - `py simulation/keying/run_c9_calibration_loop.py` (about 10 min), which writes `results/c9_calibration_loop.json`.
- **Regression steps:** `sim_switch_curve_check`, `sim_c8_c9_envelope`, `sim_c9_calibration_loop`.
- **Tests:** `simulation/keying/test_c8_c9.py`.
- **Criteria** (DR-014, `reports/owner_assumptions.md` items 5, 6 and 8):
  - 10–90 % of RF **amplitude** within 4.5–5.5 ms;
  - OBW99 ≤ 5 kHz, taken over the whole repeating message (max-hold);
  - Morse timing within ±1 %;
  - key-off ≤ −50 dBc at J_ANT.

## 1. Model chain
1. **Firmware table.** `ENV_RAMP_UP` is parsed from `firmware/cw_tx/envelope_table.h`, so the actual table is used.
2. **AVR fast PWM, 62.5 kHz, modelled exactly as the firmware drives it:**
   - code 0: OC2B disconnected, so the pin is a true 0 V (no 1/256 spikes);
   - code 255: continuously high;
   - other codes: high for (code+1)/256 of the period;
   - the code changes at BOTTOM.
3. **KEY_GATE.** The pin is high during the ramps and key-down. The **D_KG1 clamp** (1N4148W, anode V_CTL) is now in the model; the netlist used for `run_rf_switch` part (c) did not include it.
4. **Driver.** The RC-RC network, MMBT2222A steering pair and 1N4148 strings come from the `simulation/rf_switch` driver netlist. Run in ngspice transient at tmax 0.25 µs and 0.125 µs.
5. **Diode currents → RF amplitude, three switch models:**
   - **TT4n:** SPICE .ac of the double-π with the ASSUMED TT 4 ns card (DS-05). This is the **design model**.
   - **TI:** generic DO-35 1N4148 card, TT 25.9 ns.
   - **PY:** Python small-signal attenuator, complex, so it includes AM-PM.
6. **PA and LPF-C7E.** The PA is treated as linear: nominal output 4.5 dBm against P1dB 12.0 dBm. The BPF and LPF-C7E (passband about 200 MHz, group delay 1.3 ns) act as a constant gain and delay on a millisecond-scale envelope.
7. **Full message.** The simulated rise and fall waveforms are placed at every golden edge of the repeating message (7-unit gap + "DE INSTED HELLO K", period 8.16 s, fs 256 kHz). Each edge settles inside the ±26 ms window: deviation < 1e-3.
8. **Spectra:**
   - (a) exact periodic DFT of one period;
   - (b) analyser-style max-hold: Hann window, RBW 100 Hz, 1 ms hop, 20 kHz span.

   OBW99 uses 0.5 % tails, and the worst of the methods is reported.

**Not included:** PLL phase noise (C3); PA AM-AM compression at the worst-drive corner (8.7 dBm against P1dB 11.1 dBm), which would slightly sharpen the top of the ramp.

## 2. Time-step convergence (owner Messages 24/25)
The firmware table was run at tmax 0.25 µs and again at 0.125 µs:

| Quantity | Change when tmax is halved |
|---|---|
| max \|ΔV_CTL\| | **0.076 mV** (criterion < 5 mV) |
| max \|Δamplitude\|, all three models | ≤ 6.2e-4 of full scale (criterion < 0.5 %) |
| Δrise / Δfall | < 2e-6 ms |
| ΔOBW99 | 0 Hz |

**Converged.**

## 3. C9 results

| Table | Model | Rise / fall 10–90 % (ms) | Timing (dot 60 ms) | OBW99, worst method | Verdict |
|---|---|---|---|---|---|
| Previous firmware table (20 ticks, code-linear raised cosine) | TT4n | 0.77 / 0.76 | −4.2 % | 533 Hz | FAIL (rise, timing) |
| | PY | 1.27 / 1.26 | −3.3 % | 533 Hz | FAIL |
| | TI | 0.31 / 0.31 | −4.8 % | 800 Hz | FAIL |
| **ECR-018 table** (34 ticks, pre-distorted from the TT4n curve) | **TT4n** | **4.95 / 4.92** | **−0.51 %** | **267 Hz** | **PASS** |
| | PY | 3.84 / 3.79 | +5.6 % | 267 Hz | FAIL (rise, timing) |
| | TI | 2.99 / 2.96 | −7.0 % | 267 Hz | FAIL (rise, timing) |

**Why the old table failed.** The switch transfer is very nonlinear: below code ~55 the output is less than −100 dB, it climbs 50 dB over codes 55–220, and it is flat above 230. A code-linear ramp therefore compresses the RF edge to under 1.3 ms and moves the 50 % points.

**The fix (ECR-018).** A raised-cosine **amplitude** target with total length 8.5 ms (10–90 % = 0.5903 × 8.5 = 5.02 ms). The table is pre-distorted by `envelope_calibration.py`, the same code that will consume the MEASURED curve, from the SIMULATED design curve `firmware/calibration/switch_attenuation_SIMULATED.csv`. Golden edges, Morse content and the register plan are unchanged. Flash grows 3448 → 3462 B.

**Calibration-loop study.** For each model, its own curve is derived, a table is pre-distorted from it, and that table is evaluated on all three models (see `results/c9_calibration_loop.json`):
- **Diagonal (table calibrated on its own model):** every model passes.
  - TT4n: 4.95 / 4.92 ms, −0.51 %
  - TI: 4.58 / 4.53 ms, −0.20 %
  - PY: 4.95 / 4.92 ms, −0.09 %
- **Off-diagonal (table used on a model it was not calibrated for):** rise and/or timing fail.

**Conclusion.** The method is sound, but the simulated table is only as good as the switch model. RK-23 hardware calibration is therefore a **hard condition**.
- The TI diagonal passes with only 0.03 ms margin, so the measured curve needs code steps ≤ 5 in codes 55–235.
- The power-domain 10–90 % (3.9 ms for TT4n) is reported for information only. The criterion is the amplitude.

**OBW99.** 83–267 Hz across all methods and models, against the 5 kHz limit, a margin of more than 18×. The power outside ±5 kHz is −64 to −75 dB. The max-hold bin is 66.7 Hz, so 267 Hz is 4 bins and is resolution-limited, but far below the limit.

## 4. C8 key-off isolation

**Static key-off.** The bias is taken from the simulated driver: code 0, KEY_GATE low, V_CTL 0.61 V, series current 0, total shunt current 16.1 mA.

| Model | Key-off relative to key-on |
|---|---|
| SPICE .ac TT4n | −112.8 dBc |
| SPICE .ac TI | −124.8 dBc |
| Python nominal | −81.3 dBc |
| Qucsator worst ASSUMED diode corner (Cj max) | **−60.1 dBc** (worst case) |

**PASS** against −50 dBc, with 10.1 dB margin. The PA is assumed to stay on during key-off; KEY_GATE gating of the PA path is not credited.

**Dynamic key-off.** After the nominal fall boundary, the amplitude drops below −50 dBc within 4.25 ms in every model. That is inside the 4.25 ms half-ramp and far inside the shortest key-up of 60 ms. Convergence is shown in §2.

**Two mechanisms (WO-B16).**
- During transmission: the double-π switch plus the D_KG1 hard clamp on V_CTL.
- In SAFE, COMPLETE and FAULT: the ADF4351 RF output is disabled (R4 safe 0x00C8241C) or CE is low.

**Layout condition (new, for Phase D).** Any stray coupling across the switch, from switch input to switch output, must stay below **0.017 pF** to keep key-off ≤ −56 dBc (6 dB margin). This is a series-C estimate between two 50 Ω ports, with no credit for the shunt diodes. Recorded as layout requirement LR-06.

## 5. Status
- **C8: PASS WITH CONDITIONS** (SIMULATED, converged). Conditions:
  - layout LR-06, stray coupling across the switch < 0.017 pF;
  - TP-1A key-off step;
  - diode models are ASSUMED or generic.
- **C9 rise/fall and timing: PASS WITH CONDITIONS** on the design model only (SIMULATED, converged). Conditions:
  - RK-23 measured calibration (`switch_attenuation.csv`, then regenerate the table);
  - TP-1A envelope and timing check at the RF 50 % points.

  The model spread shows the uncalibrated table may fail on real hardware, so the `#warning` stays.
- **C9 OBW99: PASS WITH CONDITIONS** (SIMULATED; margin > 18× in every model). Condition: TP-1A OBW measurement, which includes phase noise.
