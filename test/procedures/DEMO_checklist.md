# Demo checklist (TA / INSTED demonstration)

Short checklist for a live demonstration. Each line refers to the full procedure; this sheet does not replace it.

| # | Check | Source |
|---|---|---|
| 1 | Bench supply set and current-limited per TP-0; polarity checked at J_BENCH1 | TP-0 |
| 0 | **Envelope calibrated (RK-23) BEFORE the demo day:** TP-1A section 7 done, `cal_verify.json` = PASS (rise/fall 4.5–5.5 ms, timing ±1 %), `envelope_table.h` has `ENV_TABLE_CALIBRATED 1`, the demo build compiles with no `UNCALIBRATED` and no test-build warning (`BUILD DEFAULT` in the serial banner). If not: no demo | TP-1A §7, ECR-020/021 |
| 2 | Firmware hex SHA-256 matches `firmware/BUILD_INFO.md`; programmed with bench OFF and JP_5V1 removed (NANO-N2), JP_5V1 refitted afterwards | TP-0, TP-FW |
| 3 | Load connected before power: attenuator chain (TP-1A/1B) or antenna (TP-2, only with the INSTED operator present) | TP-0 50 Ω rule, TP-2 gate |
| 4 | **RF_ARM jumper REMOVED before power-up** | ECR-011 |
| 5 | Power up: LED slow blink = SAFE TEST (no RF) | ECR-011 |
| 6 | **Fit the RF_ARM jumper**: LED steady = NORMAL, transmitting `DE INSTED HELLO K` | ECR-011 |
| 7 | If the LED keeps blinking with the jumper fitted (it was fitted at boot or after a reset): remove it, wait ≥ 1 s, fit again | ECR-011 |
| 8 | To stop RF at once: remove the RF_ARM jumper (or switch the bench supply off) | ECR-011 |
| 9 | Receiver settings confirmed with the TA (USB, dial 146.849300 MHz) | TP-1B / TP-2 |

Why step 4 matters: with the jumper fitted at power-up the transmitter deliberately stays silent (safe-start, so that a reset or re-programming never starts RF into an open port). Forgetting steps 4–6 looks like a dead transmitter in front of the TA.
