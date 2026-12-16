# TP-0 Power and subsystem bring-up (engineering gate G9)

**Pre-conditions:** visual inspection done; TP-IN incoming inspection passed for the lots fitted; continuity and short checks done; battery disconnected; RF output terminated in a rated 50 Ω load; ADF4351 CE held low.

**Operating rule NANO-N1 (USB and external power; owner Message 11 item 4):**
- Connect the Nano USB cable **only for programming, with the bench supply OFF** (output disabled or disconnected).
- Reason (DS-20 Arduino NanoV3.3 schematic): USB 5 V reaches the Nano +5V net through the on-board SS1P3L Schottky D1, and the board feeds the same +5V pin (NANO_5V) from its 5V0 rail with VIN open. The board cannot back-feed USB through D1, but with both present USB can source about 4.9 V into 5V0 and the LDOs, the PLL and the PA, bypassing the board UVLO and current limit. Running both together is not proven safe, so it is not allowed.
- After programming: unplug USB, then switch the bench supply on.
- **NANO-N2 (what USB powers during programming):** with USB plugged in, D1 also feeds the board 5V0 rail and so both LDOs, the TCXO, the ADF4351 (CE held low) and the PA LDO, even with the bench supply off. The MCP1642B is isolated: with EN low its "true output disconnect" turns off the P-channel switch and removes the bulk-diode path (DS-02 DS20005253A §4.1.1 p.13), and EN is low because VIN_SYS = 0 holds the LP3470 reset low. Not verified for VIN = 0 exactly (the datasheet describes EN low); check in step 5 that VIN_SYS stays at 0 V during upload. Measure the USB current with an in-line USB meter during upload: record it; stop if it exceeds 400 mA (margin to a 500 mA port). Keep the RF output terminated in 50 Ω during upload.

**DR-005 (Configuration A, provisional):** the battery path (BH1, F1, F2, Q_REV2, R_QREV2) is DNP. Skip step 7 until the owner reinstates the battery path; then G6-B1 (protected cell) and G6-B2 (UVLO hysteresis) must be closed first.

1. Bench supply: current limit 100 mA (adjust after the current budget is calculated), input voltage at the nominal value. Check polarity with a DMM before connecting.
2. Measure every rail with no load ICs fitted (if sockets/0 Ω links allow): 5V0 and 3V3_RF. Record values and ripple (oscilloscope, 20 MHz BW limit, ground spring).
3. Reverse-polarity test on the protection circuit only (sacrificial board, or before the ICs are fitted).
4. Fit ICs, power up again, and record idle current.
5. Nano boot (bench supply OFF, USB connected, per NANO-N1/N2): confirm the KEY and CE lines stay low through reset and bootloader (scope on CE/KEY during upload). Pass: no high pulse > 1 µs; VIN_SYS stays at 0 V; USB current recorded and ≤ 400 mA.
6. SPI write with RF disabled (R4 DB5 = 0): confirm MUXOUT digital LD goes high within the firmware timeout.
7. Battery mode: connect the protected 18650 through the protection path and repeat steps 4–6. Check UVLO by lowering bench supply voltage on the battery input (if a separate test input is provided).
8. Record idle current and key-down current (into the 50 Ω load) in both modes → R-12 evidence.

**Pass:** rails within tolerance (TBD from datasheets); no unintended RF; lock detected; currents recorded.

## Additions from the power trade study (option C)
- **Bench input:** 3.0 / 3.7 / 4.2 V at the battery port, current limit ≈ 0.49 A, never above 5.5 V.
- **Rails:** measure VBAT, 5V0, 3V3_RF and 3V3_LOGIC in each state: SAFE_OFF, idle (locked, RF muted) and key-down.
- **UVLO:** confirm the trip at about 3.0 V falling and release at about 3.3 V rising.
- **Ripple on 3V3_RF:** use a 1 MHz-aware probe setup. Target ≤ 10 mV peak at the VCO supply (PROPOSED, RK-19).
- **Thermal:** touch or IR check of the RF LDO, which is expected to dissipate about 0.2 W.
- **Reference values for comparison (CALCULATED):** 225 mA idle and 291 mA key-down at 3.6 V.
