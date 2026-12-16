# Test procedures (controlled, preliminary P0.1 — 2026-12-15)

| ID | Stage | Requirements | Status |
|---|---|---|---|
| TP-IN_incoming_inspection.md | Before placement | pin-matrix conditions (AO3401, 1N4148W, SS-23-832C) | Draft, NOT RUN |
| TP-0_power_bringup.md | Stage 0 (internal gate) | R-12, safety | Draft, NOT RUN |
| TP-FW_morse_timing.md | Firmware bench | R-03, R-05 | Draft, NOT RUN |
| TP-1A_rf_parameters.md | Stage 1a | R-02, R-04, R-06, R-07, R-08, R-11 | Draft, NOT RUN |
| TP-1B_conducted_decode.md | Stage 1b | R-01 | Draft, NOT RUN |
| TP-2_ota_decode.md | Stage 2 | R-01, R-09 | Draft, NOT RUN — requires INSTED operator authorisation |
| DEMO_checklist.md | Live demo | R-01 (demo), ECR-011 RF arming | Draft; RF_ARM arming step also in TP-1A/1B/2 |

Every run records: date, operator, instrument model and serial, calibration status, settings, cable/attenuator losses, ambient conditions, firmware version and hash, photograph of setup. Raw instrument exports go to `test/raw_data/<TP-ID>/<date>/` unmodified. **Simulated or calculated data must never be placed in `test/raw_data/`.**

Universal safety rules (course s7, s10.3; brief V2.0.13):
- Never switch the transmitter on without an antenna or a rated 50 Ω load connected.
- Never connect the TX directly to a signal analyser or an RTL-SDR.
- Use a current-limited bench supply for the first power-up.
- No over-the-air transmission except Stage 2 under INSTED supervision.
