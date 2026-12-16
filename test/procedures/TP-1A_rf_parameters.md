# TP-1A RF parameters (Stage 1a: R-02, R-04, R-06, R-07, R-08, R-11)

**Setup (course s7, App. B.5):** TX → 30 dB attenuator (power rating ≥ 1 W, frequency range ≥ 1.5 GHz, calibrated loss recorded) → signal analyser. Expected analyser input level: at most +10 − 30 = −20 dBm. Check analyser maximum input before connecting.

**RF arming (ECR-011 safe-start; do this every time power is applied or the board is reset):**
a. Connect the load first (attenuator/dummy load per this procedure, or the antenna in TP-2). Never arm into an open port (TP-0 50 Ω rule).
b. Power up with the RF_ARM jumper (JP_ARM1) **removed**. LED = slow blink (SAFE TEST, RF disabled).
c. Fit the RF_ARM jumper. LED = steady (NORMAL, RF armed). The firmware accepts each state only after 5 stable reads (≈ 5 ms debounce).
d. If the jumper was already fitted at power-up, after a reset or after re-programming, the board stays in SAFE TEST and does **not** transmit: remove the jumper, wait ≥ 1 s, fit it again.
e. Removing the jumper while transmitting stops RF (FAULT_ARM_REMOVED); repeat b–c to restart.
Record "armed: LED steady" in the log before the first measurement/trial.

1. **Frequency (R-02):** continuous carrier (test mode). Analyser counter or marker count with the analyser referenced to a known standard; record the reference accuracy. Pass: |Δf| + U ≤ 1 kHz.
2. **Power (R-06):** mean carrier power with the attenuator and cable loss corrected to the J_ANT plane; power meter preferred. Pass: P + U ≤ +10 dBm. Record repeatability over 3 reconnections.
3. **Envelope (R-04):** RF detector or analyser zero-span; RBW ≥ 30 kHz. Measure rise and fall (10–90 % amplitude, pending A-14). Pass: ≈ 5 ms (agreed tolerance).
4. **OBW (R-07):** message repeating without gaps; analyser OBW 99 %; span 50 kHz; RBW ≤ 100 Hz; RMS detector; trace average ≥ 20 (PROPOSED, A-15). Pass: ≤ 5 kHz.
5. **Harmonics and spurs (R-08):** sweep from the analyser minimum to ≥ 1.47 GHz; RBW 100 kHz below 1 GHz and 1 MHz above 1 GHz; RMS/average detector; max-hold. Then a close-in sweep of ±100 kHz with RBW ≤ 1 kHz to catch the reference/fractional/integer-boundary spur (integer boundary predicted at ±150 kHz; fractional spacing 50 kHz). Record every component above the noise floor in dBm and dBc. Repeat with analyser input attenuation +10 dB: a genuine spur keeps the same level. Pass: all ≤ −40 dBc, with the noise floor demonstrably below the limit.
6. **SWR (R-11):** separate VNA test, SOL calibration at the end of the feed cable; dipole at its use height and orientation, away from objects. Record S11 from 140 to 154 MHz. Pass: SWR ≤ 2.0 (|S11| ≤ −9.54 dB) at 146.850 MHz.

Report table per App. B.5 step 8 with screenshots and raw trace exports.
