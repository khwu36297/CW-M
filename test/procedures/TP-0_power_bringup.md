# TP-0 Power and subsystem bring-up (engineering gate G9)

**Pre-conditions:** visual inspection done; continuity and short checks done; battery disconnected; RF output terminated in a rated 50 Ω load; ADF4351 CE held low.

1. Bench supply: current limit 100 mA (adjust after the current budget is calculated), input voltage at the nominal value. Check polarity with a DMM before connecting.
2. Measure every rail with no load ICs fitted (if sockets/0 Ω links allow): 5V0 and 3V3_RF. Record values and ripple (oscilloscope, 20 MHz BW limit, ground spring).
3. Reverse-polarity test on the protection circuit only (sacrificial board, or before the ICs are fitted).
4. Fit ICs, power up again, and record idle current.
5. Nano boot: confirm the KEY and CE lines stay low through reset and bootloader (scope on CE/KEY during upload). Pass: no high pulse > 1 µs.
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
