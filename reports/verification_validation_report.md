# Verification and validation report — live status

Revision V0.3, 2026-12-15, parameters P0.3. This file records the state of the evidence. **No requirement is VERIFIED yet**, because no hardware exists. Circuit simulations (qucsator 1.0.8 from Qucs-S 26.2.0, ngspice 47) were added on 2026-12-16 using ASSUMED, generic or conceptual device models.

Evidence levels: CALCULATED → SIMULATED → MEASURED. A requirement becomes VERIFIED only with MEASURED evidence that meets its acceptance criterion, including uncertainty.

| ID | Acceptance criterion | Calculated | Simulated | Measured | Verdict |
|---|---|---|---|---|---|
| R-01 | Stage 1b ≥ 9/10, Stage 2 ≥ 8/10 | Firmware sequence equals the golden reference (host test) | — | NOT RUN | OPEN |
| R-02 | \|Δf\| + U ≤ 1 kHz | 0 Hz arithmetic; 740 Hz worst-case budget on assumed TCXO terms | ADIsimPLL BLOCKED | NOT RUN | OPEN |
| R-03 | ≤ 60 WPM; elements within ±1 % (proposed) | Exact at 20 and 60 WPM; ±0.125 ms elsewhere; compile-time guard | — | NOT RUN | OPEN |
| R-04 | ≈ 5 ms shaped on/off | 10–90 % 2.92 ms with a pre-distorted table; −2.47 ms element error with the current linear table at 60 WPM | ngspice-47 driver: 3.22 ms (Python attenuator); 1.06–2.49 ms with SPICE diode curves → the LUT must be calibrated on hardware | NOT RUN | OPEN |
| R-05 | Exact text and timing | Decode test passes; SHA-256 matches | — | NOT RUN | OPEN |
| R-06 | P + U ≤ +10 dBm | +3.0 dBm nominal; +8.3 dBm worst case (+9.3 dBm with U) | ngspice-47 conceptual PA: worst-case J_ANT +7.5 dBm; overdriven PA reaches ≈ +11.4 dBm, so compliance relies on the drive cap | NOT RUN | OPEN |
| R-07 | OBW99 ≤ 5 kHz | 83–215 Hz (ideal); ~109 Hz with the switch model | — | NOT RUN | OPEN |
| R-08 | All components ≤ −40 dBc | Filter cascade ≥ 23.5 dB margin (illustrative source); PA harmonics ≤ −67 dBc; spur levels OPEN | qucsator: same-model agreement < 1e-11 dB; layout-aware MC 100 % yield, +23.5 dB margin; switch H2 after LPF ≤ −59 dBc; PA ≤ −73.5 dBc. PLL spurs BLOCKED (ADIsimPLL) | NOT RUN | OPEN |
| R-09 | Margin > 0 dB at 500 m; Stage 2 | −68.1 dBm at GS terminals before GS gain | — | — | **BLOCKED** (App. C) |
| R-10 | One MCU, no prohibited modules | BOM and design inspection pass | — | Physical inspection pending | OPEN |
| R-11 | SWR ≤ 2.0 | SWR 1.30 (Carter model) | EM BLOCKED | NOT RUN | OPEN |
| R-12 | Own supply; idle/TX current reported | 225 / 291 mA at 3.6 V | ngspice behavioral rail: monotonic start-up, ripple −112 dB to the VCO, bead/Cin resonance at 52 kHz (damping proposed) | NOT RUN | OPEN |

## Software evidence (latest regression)

See `simulation/results/regression/<latest>/summary.json`. The latest run covers:
- 13 calculation scripts;
- the firmware header drift check;
- pytest over `calculations/tests` and `firmware/tests`.

**Firmware:** FW 0.1.0, parameters P0.5, `.hex` SHA-256 `e9cb4337…cbc288f`. Rebuilds are byte-identical. The previous hash `8774823e…` applied to P0.2–P0.4; ECR-005 changed the R2 word.

## Anomaly log

| # | Date | Anomaly | Cause | Action |
|---|---|---|---|---|
| AN-01 | 2026-12-15 | The RTM CSV gained an extra column | An ECR-003 text edit inserted an unquoted comma | Row repaired and CSV validated (13 columns); later edits use the csv module |
| AN-02 | 2026-12-15 | Regression flagged stale firmware headers after ECR-004 | Expected: the revision stamp changed | Headers regenerated; only the comment changed; binary identical |
| AN-03 | 2026-12-16 | Simulated PA does not clip near +9.4 dBm as `pa_design_study.md` stated (P1dB +12.1 dBm; overdriven ≈ +11.4 dBm at J_ANT) | Python clipping estimate was optimistic | R-06 argument now rests on the drive cap (ADF4351 maximum + fixed pad); note added to `pa_design_study.md` |
| AN-04 | 2026-12-16 | Switch IL 0.88 / 1.18 dB at real code-255 currents vs 0.82 / 1.09 dB in the design report | Residual 0.029 mA shunt current | With the driver's 4.7 kΩ pull-ups: 0.75 / 1.00 dB; note added to `rf_switch_design.md` |
| AN-05 | 2026-12-16 | ON-state H2 −35 dBc from OFF shunt diodes acting as varactors (missed by the Python model) | Shunt diodes at ≈ 0 V bias | Passes after the LPF (≤ −59 dBc); proposal: reverse-bias OFF shunts by 1–2 V; risk RK-25 |
