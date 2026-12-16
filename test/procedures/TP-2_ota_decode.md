# TP-2 Over-the-air decode (Stage 2: R-01, R-09, pass ≥ 8/10)

**Authorisation gate:** run ONLY with the INSTED station operator present and under the station licence. Record the operator name, date, time and authorisation. Without that, the test is not performed.

**RF arming (ECR-011 safe-start; do this every time power is applied or the board is reset):**
a. Connect the load first (attenuator/dummy load per this procedure, or the antenna in TP-2). Never arm into an open port (TP-0 50 Ω rule).
b. Power up with the RF_ARM jumper (JP_ARM1) **removed**. LED = slow blink (SAFE TEST, RF disabled).
c. Fit the RF_ARM jumper. LED = steady (NORMAL, RF armed). The firmware accepts each state only after 5 stable reads (≈ 5 ms debounce).
d. If the jumper was already fitted at power-up, after a reset or after re-programming, the board stays in SAFE TEST and does **not** transmit: remove the jumper, wait ≥ 1 s, fit it again.
e. Removing the jumper while transmitting stops RF (FAULT_ARM_REMOVED); repeat b–c to restart.
Record "armed: LED steady" in the log before the first measurement/trial.

1. Confirm with the operator: frequency, power (≤ +10 dBm, measured in TP-1A), test time, antenna placement at the base of the GS mast, receiver configuration.
2. Place the dipole as instructed (record orientation and height; photograph).
3. Transmit 10 messages; log each decoded text.
4. Stop immediately if the operator requests it.

**Pass:** ≥ 8/10 (score 6 pts; 4–7 = 3; 1–3 = 1).
