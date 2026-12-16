# TP-FW Morse timing and message (R-03, R-05)

**Setup:** logic analyser (≥ 1 MHz sample rate) on the KEY command line; RF disabled or terminated.

1. Run the firmware in safe test mode (RF output disabled) at 20 WPM; capture ≥ 2 full messages.
2. Export edges as CSV to `test/raw_data/TP-FW/<date>/`.
3. Compare with `calculations/output/morse_golden_20wpm.json` using a comparison script (to be written in `test/processed/`): every element duration within ±1 % (PROPOSED tolerance, A-16), and the sequence identical (129 units, SHA-256 f692c66b…).
4. Repeat at 60 WPM, and at one intermediate speed.
5. Confirm the firmware refuses a speed > 60 WPM.
6. Decode the capture in software (Python decoder) → text must be exactly `DE INSTED HELLO K`. This gives the course protocol score evidence (s8.1).

**Pass:** identical sequence; timing within tolerance; correct decode.

## Additions for FW 0.1.0
- Probe **KEY_REF (D5)** for timing. Compare against `firmware/validation/scheduler_model_timing.json`, as well as the golden JSON.
- Probe **D3 after the RC-RC filter** to see the envelope control voltage (expected 1.77–3.23 V, about 0.31 ms group delay on both edges).
- **Fault injection:** build with `-DCW_SAFE_REQUIRE_LOCK=1` and leave LD low. Expected: FAULT within 100 ms, and CE, KEY_GATE and ENV_PWM all low.
- **Lock loss during TX:** pull LD low. Expected: CE and key outputs low within 1.25 ms.
- Record the firmware version and the `.hex` SHA-256 from `firmware/BUILD_INFO.md`.

## Step 7: envelope calibration (closes RK-23; required before any RF test)
Measure the switch S21 against the PWM code and save it as `firmware/calibration/switch_attenuation.csv`. The full method is in `firmware/calibration/README.md`. Then regenerate the headers, rebuild, and check that the build no longer prints the "UNCALIBRATED" warning.
