# TP-1B Conducted decode (Stage 1b: R-01, pass ≥ 9/10)

**Setup:** TX → **≥ 70 dB total fixed attenuation** (DR-014; for example 30 dB + 40 dB pads; each pad power-rated, the first pad rated ≥ 1 W, far above the +10 dBm = 10 mW maximum) → RTL-SDR at the INSTED GS configuration (USB, dial 146.849300 MHz, CW decoder). RTL-SDR input: at most +10 − 70 = **−60 dBm** at the worst-case transmitter output. This is 60 dB below the ASSUMED 0 dBm damage limit and 20 dB below the ASSUMED −40 dBm linear limit (`reports/owner_assumptions.md` item 4; no INSTED answer awaited). Record the actual pad values and verify the total with the analyser before connecting the RTL-SDR. If the decoder needs more signal, reduce attenuation only after a measured check, never below 60 dB.

**RF arming (ECR-011 safe-start; do this every time power is applied or the board is reset):**
a. Connect the load first (attenuator/dummy load per this procedure, or the antenna in TP-2). Never arm into an open port (TP-0 50 Ω rule).
b. Power up with the RF_ARM jumper (JP_ARM1) **removed**. LED = slow blink (SAFE TEST, RF disabled).
c. Fit the RF_ARM jumper. LED = steady (NORMAL, RF armed). The firmware accepts each state only after 5 stable reads (≈ 5 ms debounce).
d. If the jumper was already fitted at power-up, after a reset or after re-programming, the board stays in SAFE TEST and does **not** transmit: remove the jumper, wait ≥ 1 s, fit it again.
e. Removing the jumper while transmitting stops RF (FAULT_ARM_REMOVED); repeat b–c to restart.
Record "armed: LED steady" in the log before the first measurement/trial.

1. Confirm receiver settings with the TA (record a screenshot).
2. Transmit the message 10 times; record the exact decoded text for each trial.
3. A trial passes only if the full text `DE INSTED HELLO K` is decoded with no manual correction.

**Pass:** ≥ 9/10 (score 4 pts; 5–8 = 2; 1–4 = 1).
