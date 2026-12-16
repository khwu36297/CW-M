# Envelope calibration (RK-23)

`TEMPLATE_switch_attenuation.csv` is **illustrative only** and is never used by the build.

The header generator uses a calibration only when a **measured** file is present at `firmware/calibration/switch_attenuation.csv`. Without it, `envelope_table.h` keeps the uncalibrated ramp, and its header says `UNCALIBRATED`.

## Measurement (TP-FW step 7)
1. Build the firmware with a fixed-code test mode, or drive ENV_PWM (D3) from a bench PWM at 62.5 kHz through the real RC-RC driver.
2. Set up the RF path: 146.85 MHz at the design level (about −1.5 dBm at the switch input), then switch → 50 Ω → analyser (or VNA S21). Calibrate out the cables.
3. For at least 8 codes, including 0 and 255, record the steady-state S21 in dB. Use denser points between codes 60 and 230, where the curve is steep.
4. Save the results as `switch_attenuation.csv` with columns `code,s21_dB`.
5. Run `py firmware/tools/gen_headers.py`, rebuild, and record the new `.hex` hash in `BUILD_INFO.md`.
6. Verify the RF envelope with a detector or zero-span measurement: 10–90 % rise, and the 50 % points at the golden edges.
