# TP-0 Power and subsystem bring-up (engineering gate G9)

**Pre-conditions:** visual inspection done; TP-IN incoming inspection passed for the lots fitted; continuity and short checks done; battery disconnected; RF output terminated in a rated 50 Ω load; ADF4351 CE held low.

**Mandatory RF rule (owner Message 13 item 2a):** a rated 50 Ω dummy load or attenuator is connected to J_ANT **whenever USB or any supply is connected**, in every step and every state, including programming.

**Programming procedure (NANO-N1/N2, PWR-5; budget in `reports/usb_programming_state_budget.md`):**
- Bench supply OFF, **JP_5V1 removed**, then connect USB. USB then powers only the Nano (about 60 mA, far inside the Nano F1 PTC hold current of 0.41 A at 40 °C).
- Never connect USB with JP_5V1 fitted. With the link fitted, USB would power the whole RF chain through the Nano D1 and F1 (about 297 mA worst case, 5V0 down to about 4.0 V), outside the verified operating conditions.
- Never connect USB and the bench supply together.
- After programming: unplug USB, refit JP_5V1, then switch the bench supply on. The firmware boots in SAFE TEST whatever the RF_ARM jumper does (safe-start, ECR-011); transmission starts only after the jumper is opened and then fitted.

**DR-005 (Configuration A, provisional):** the battery path (BH1, F1, F2, Q_REV2, R_QREV2) is DNP. Skip step 7 until the owner reinstates the battery path; then G6-B1 (protected cell) and G6-B2 (UVLO hysteresis) must be closed first.

0. **Bench supply set-up BEFORE connecting (DR-011, owner Q-B4):** with the output OFF and the board NOT connected, set the voltage to the **4.0 V setpoint (allowed 3.8–4.2 V at the board terminals**, Messages 21/22; justification in `reports/G6_config_A_assessment.md` B2; never above 5.5 V, the MCP1642B input limit; above 12 V the Q_REV1 gate rating, DS-11 p.1, is exceeded) and set the current limit (step 1 value; ≤ 0.49 A in later steps). Verify both on the open output with a DMM, then switch OFF. Check that the leads match the + / − silkscreen marking at J_BENCH1 (screw terminal, not keyed). Pass: voltage and limit recorded before the first connection. Only then connect and switch ON.
   **Slow ramp note (owner Message 23 item 4):** if the supply is ramped up slowly with the board connected, the boost may restart once while the input passes about 3.5 V (UVLO band; simulated in WO-C1). This is expected and harmless; normal procedure is to set the voltage first (step 0) and then connect.
0a. **Protected range (ECR-016):** the bench input is protected from **−12 V to +12 V** (reverse polarity by Q_REV1, overvoltage by the Q_OV1 cut-off, which opens above 4.95–5.25 V and closes again below about 4.8 V). **Above +12 V or below −12 V the board is NOT protected** (FET V_DS 30 V and gate-clamp/resistor ratings can be exceeded by cable ringing; simulated 30.6 V V_DS at 20 V). First bring-up check of the cut-off on the bare board (no ICs fitted, VIN_SYS loaded with 1 kΩ): raise the bench from 4.2 V in 0.1 V steps with a 50 mA limit; record the trip voltage (pass: 4.9–5.3 V) and the release voltage on the way down (pass: ≥ 4.6 V); then 4.2 V must pass to VIN_SYS within 0.1 V.
1. Bench supply: current limit 100 mA (adjust after the current budget is calculated), input voltage at the nominal value. Check polarity with a DMM before connecting.
2. Measure every rail with no load ICs fitted (if sockets/0 Ω links allow): 5V0 and 3V3_RF. Record values and ripple (oscilloscope, 20 MHz BW limit, ground spring).
3. Reverse-polarity test on the protection circuit only (sacrificial board, or before the ICs are fitted).
4. Fit ICs, power up again, and record idle current.
5. Nano boot (bench power, USB unplugged, JP_5V1 fitted): scope CE and KEY_GATE while (i) switching the bench supply on and (ii) pressing the Nano reset button (external reset runs the bootloader). Pass: no high pulse > 1 µs on either line; the firmware stays in SAFE TEST (slow LED blink) with the RF_ARM jumper fitted at boot.
6. SPI write with RF disabled (R4 DB5 = 0): confirm MUXOUT digital LD goes high within the firmware timeout.
7. Battery mode: connect the protected 18650 through the protection path and repeat steps 4–6. Check UVLO by lowering bench supply voltage on the battery input (if a separate test input is provided).
8. Record idle current and key-down current (into the 50 Ω load) in both modes → R-12 evidence.

**Pass:** rails within tolerance (TBD from datasheets); no unintended RF; lock detected; currents recorded.

## Additions from the power trade study (option C)
- **Bench input:** setpoint 4.0 V; also test 3.8 V and 4.2 V **measured at J_BENCH1** (the allowed range); current limit ≈ 0.49 A; no PTC or fuse in the bench leads. **PRIMARY acceptance check (owner Message 24, WO-C1 `simulation/power/results/wo_c1_limits.json`):** with the board idle (boost running, key up) measure V_set at the J_BENCH1 screw terminals with a DMM; then during key-down at full PA drive — use the **continuous-carrier TEST build** (`-DCW_TEST_CARRIER=1`, ECR-017, firmware/README §3: 50 Ω dummy load fitted, RF_ARM open → fitted starts one steady carrier, auto-off after 60 s; re-arm RF_ARM for another reading; reflash the default build afterwards and check its hex SHA-256 against BUILD_INFO) — measure the J_BENCH1 terminal voltage again. It must be **≥ V_min_board: 3.73 V at a 3.8 V setting, 3.90 V at 4.0 V, 4.07 V at 4.2 V** — equivalently a key-down drop of **≤ 0.07 V** (one rule valid for the whole range). If it fails, use shorter/thicker leads and repeat. Reference only (not the acceptance test): the design tolerates a total loop resistance up to R* = 0.28 / 0.42 / 0.56 Ω at 3.8 / 4.0 / 4.2 V before the start-up dip reaches the 3.126 V UVLO threshold (fine-step simulation, LP3470 delay not credited); the check above keeps the loop ≤ R*/1.5. A DMM cannot measure ~0.2 Ω reliably; if a resistance figure is wanted, use a 4-wire method or the voltage drop at a known current; never above 5.5 V.
- **Rails:** measure VBAT, 5V0, 3V3_RF and 3V3_LOGIC in each state: SAFE_OFF, idle (locked, RF muted) and key-down.
- **UVLO (LP3470, DS-07):** confirm the reset trip at 3.08 V ±1.5 % falling and release about 35 mV higher (15–65 mV) after t_RP ≈ 200 ms; at the 3.8 V lower limit the boost must start once and run through key-down without a restart (WO-C1).
- **Ripple on 3V3_RF:** use a 1 MHz-aware probe setup. Target ≤ 10 mV peak at the VCO supply (PROPOSED, RK-19).
- **Thermal:** touch or IR check of the RF LDO, which is expected to dissipate about 0.2 W.
- **Reference values for comparison (CALCULATED):** 225 mA idle and 291 mA key-down at 3.6 V.
