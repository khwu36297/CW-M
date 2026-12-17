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
3. **Envelope (R-04):** RF detector or analyser zero-span; RBW ≥ 30 kHz. Measure rise and fall (10–90 % of the RF AMPLITUDE, DR-014). Pass: 4.5–5.5 ms. Do section 7 (RK-23 calibration) first; section 7 step 7.9 is the same check with the RTL-SDR when no analyser is available.
4. **OBW (R-07):** message repeating without gaps; analyser OBW 99 %; span 50 kHz; RBW ≤ 100 Hz; RMS detector; trace average ≥ 20 (PROPOSED, A-15). Pass: ≤ 5 kHz.
5. **Harmonics and spurs (R-08):** sweep from the analyser minimum to ≥ 1.47 GHz; RBW 100 kHz below 1 GHz and 1 MHz above 1 GHz; RMS/average detector; max-hold. Then a close-in sweep of ±100 kHz with RBW ≤ 1 kHz to catch the reference/fractional/integer-boundary spur (integer boundary predicted at ±150 kHz; fractional spacing 50 kHz). Record every component above the noise floor in dBm and dBc. Repeat with analyser input attenuation +10 dB: a genuine spur keeps the same level. Pass: all ≤ −40 dBc, with the noise floor demonstrably below the limit.
6. **SWR (R-11):** separate VNA test, SOL calibration at the end of the feed cable; dipole at its use height and orientation, away from objects. Record S11 from 140 to 154 MHz. Pass: SWR ≤ 2.0 (|S11| ≤ −9.54 dB) at 146.850 MHz.

7. **Envelope calibration (RK-23, ECR-021) — MANDATORY before the demo.** Until this is done the firmware carries the UNCALIBRATED minimax table (ECR-020; the build prints `#warning ... UNCALIBRATED` and `envelope_table.h` has `ENV_TABLE_CALIBRATED 0`).

   **Equipment (DR-014, no purchase):** the transmitter with the real switch and driver; **≥ 70 dB total fixed attenuation** (first pad ≥ 1 W, e.g. 30 dB + 40 dB; values from the pad labels, verified with the analyser if available); RTL-SDR (R820T class) with a PC that has the osmocom `rtl_sdr` utility and this repository; 50 Ω cables. RTL-SDR input ≤ +10 − 70 = −60 dBm at the worst-case output (`reports/owner_assumptions.md` item 4). Conducted only: no antenna.

   **Time:** about 60 min (set-up 15 min, staircase capture 2 min, processing and rebuild 15 min, verification capture and processing 10 min, records 15 min).

   | Step | Action | Command / record |
   |---|---|---|
   | 7.1 | Build and flash the calibration test build (conducted only; `#warning CW_TEST_ENV_STEPS build` expected). Record the hex SHA-256. | `arduino-cli compile --fqbn arduino:avr:nano --build-property "compiler.cpp.extra_flags=-DCW_TEST_CARRIER=1 -DCW_TEST_ENV_STEPS=1" firmware/cw_tx` |
   | 7.2 | Connect TX → attenuators → RTL-SDR. Load first, then power (TP-0 50 Ω rule). RF_ARM removed at power-up. | — |
   | 7.3 | Start the capture, then fit RF_ARM (open → fitted). The carrier ramps up and repeats the code staircase (0.5 s at 255, 0.5 s at 0, then codes 0, 5 … 250, 254, 255 for 0.1 s each; 6.3 s per sweep) until the 60 s timeout. Fixed gain, never AGC; tuned 50 kHz below the carrier. | `rtl_sdr -f 146800000 -s 1024000 -g 20 -n 66560000 cal_steps.cu8` (65 s) |
   | 7.4 | Process. The tool refuses a clipped capture (exit 2): lower `-g` and repeat 7.3. Pass: ≥ 2 complete sweeps; sweep-to-sweep repeatability ≤ 0.5 dB at codes 55–235 (levels ≥ −30 dB); ON/OFF span ≥ 30 dB; code step ≤ 5 between codes 55 and 235 (built into the staircase). | `py firmware/tools/envelope_calibration.py curve --iq cal_steps.cu8 --fs 1024000 --out firmware/calibration/switch_attenuation.csv --json cal_curve.json` |
   | 7.5 | Regenerate the headers from the MEASURED curve. Check that `envelope_table.h` says `CALIBRATED from switch_attenuation.csv` and `ENV_TABLE_CALIBRATED 1`. | `py firmware/tools/gen_headers.py` |
   | 7.6 | Build the default (demo) build: **no** `UNCALIBRATED` warning and no test-build warning. Record the hex SHA-256 in `firmware/BUILD_INFO.md`. Flash it. | `arduino-cli compile --fqbn arduino:avr:nano firmware/cw_tx` |
   | 7.7 | Re-arm (RF_ARM open → fitted), the message repeats. Capture ≥ 2 message periods. | `rtl_sdr -f 146800000 -s 1024000 -g 20 -n 20480000 verify.cu8` (20 s) |
   | 7.8 | Verify. **Pass:** every rise and fall 10–90 % of the AMPLITUDE within **4.5–5.5 ms**; every element (50 %-to-50 %) within **±1 %** of its nominal length (±0.6 ms per 60 ms unit); the mark pattern equals the golden `DE INSTED HELLO K`. Exit code 0 = PASS. | `py firmware/tools/envelope_calibration.py verify --iq verify.cu8 --fs 1024000 --json cal_verify.json` |
   | 7.9 | Records: commit `switch_attenuation.csv`, the regenerated `envelope_table.h`, BUILD_INFO hashes, `cal_curve.json`, `cal_verify.json`, the attenuator values and the RTL-SDR gain. Then run `py tools/precommit_check.py`. | — |

   | 7.10 | **Key-off mute (ECR-022) checks**, same set-up, default build. (a) Close-in spectrum at element start: analyser zero-span/spectrogram or RTL-SDR waterfall, ±20 kHz around f0, ≥ 20 element starts; pass: no visible frequency excursion at the start of any element (CALCULATED bound: 6.25 kHz initial error decays below 1 Hz within 151 µs, 1.75 ms before the ramp starts; `simulation/keying/results/mute_settle.json`). (b) Key-off level in a long gap with the default build and with a diagnosis build `-DCW_KEYOFF_RF_MUTE=0`: record both (the difference is the measured mute depth; datasheet typ 45 dB, ASSUMED). (c) Lock: run the message 10 min, no `FAULT_LOCK_LOST` (LED) and MUXOUT/LD on a scope shows no drop at the R4 writes. | analyser / `rtl_sdr` capture |

   If 7.8 fails: repeat 7.3–7.8 once (check cables, gain, clipping). If it fails again, STOP and report (RK-23 open; no demo with an unverified envelope). Status after 7.8 PASS: R-04 envelope and timing MEASURED with the RTL-SDR (uncertainty: RTL-SDR sample clock tens of ppm, negligible for 1 %; amplitude linearity ASSUMED over the −20…0 dB range of the 10–90 % points; cross-check with the analyser zero-span in step 3 when available).

Report table per App. B.5 step 8 with screenshots and raw trace exports.
