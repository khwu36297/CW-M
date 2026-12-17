# USB-powered programming state: 5V0 current budget and RF safety (NANO-N2)

Date: 2026-12-16. Requested by the owner in Message 13 (`reports/work_order.md`). Labels: datasheet maxima are cited by document and page; other rows are SIMULATED, CALCULATED, ESTIMATED or ASSUMED as marked. Nothing is measured.

## 1. The two USB states

The board has a removable link **JP_5V1** between `5V0` and the Nano +5V pin (`NANO_5V`). Its design purpose, recorded in `reports/schematic_review_G6.md` §4 item 8 (PWR-5), is to isolate USB back-feed while programming.

| State | What USB powers (through the Nano F1 PTC and D1 Schottky, DS-20) | Allowed? |
|---|---|---|
| **A: programming procedure.** Bench supply off, **JP_5V1 removed**, USB connected | The Nano only (ATmega328P, FT232RL, LEDs) | Yes: the only programming configuration (TP-0) |
| **B: link forgotten.** Bench supply off, JP_5V1 fitted, USB connected | The Nano **and** the whole 5V0 rail: both LDOs, ADF4351, TCXO, PA, RF switch driver | Not allowed by procedure. Budgeted as the worst case because it is an easy mistake |

The MCP1642B does not back-feed into VIN_SYS in either state: with EN low its true output disconnect turns off the P-channel switch and removes the bulk-diode path (DS-02 DS20005253A §4.1.1 p.13). EN is low because VIN_SYS = 0 V keeps the LP3470 reset output low.

## 2. Current budget (worst case)

After an upload the firmware starts at once. In state B with the RF_ARM jumper fitted it would program the PLL and key the carrier, so the board loads are taken at their full key-down values.

| Load | mA | Basis |
|---|---|---|
| ADF4351 DIDD + AIDD | 27.0 | DS-01 Rev. B Table 1 p.3, max |
| ADF4351 VCO (IVCO) | 80.0 | DS-01 Table 1 p.3, max |
| ADF4351 RF output stage (IRFOUT) | 26.0 | DS-01 Table 1 p.3, max |
| ADF4351 output dividers, 4 × divide-by-2 (÷16) | 24.0 | DS-01 Table 1 p.3: "each output divide-by-2 consumes 6 mA" (no separate max). **Missing from the earlier power budget (finding PWR-B1)** |
| TCXO TG2520SMN 32 MHz | 1.8 | DS-06 ver.2.0 p.4 [5], max for 26–40 MHz |
| LDL1117 quiescent | 0.5 | DS-03 Rev 7 p.6, max |
| MCP1702 × 2 quiescent | 0.01 | DS-08 DS22008E p.3, 5 µA max each |
| SN74LVC245A + 2 × SN74LVC1T45 | 0.03 | DS-09 p.6 (ICC 10 µA); DS-10 p.6 (3 µA per supply) |
| PA 2SC3355 collector, worst corner | 35.4 | SIMULATED corner, `reports/switch_pa_es_retune.md` (no datasheet max exists for a bias point) |
| PA base divider (680 Ω + 1 kΩ from 3V3_PA) | 2.0 | CALCULATED |
| RF switch driver, 5 V rail, ON state (incl. pull-ups) | 34.1 | SIMULATED, `reports/switch_pa_es_retune.md` "5 V rail current" |
| V_SH droppers + R_BLEED 1 kΩ | 3.7 | CALCULATED; may already be inside the row above (kept: conservative) |
| Switch reference divider 1.2 kΩ + 680 Ω | 2.7 | CALCULATED; may already be inside the switch row (kept: conservative) |
| **Board subtotal (state B only)** | **237.2** | |
| ATmega328P, 16 MHz, 5 V | 18.0 | ESTIMATED: DS-21 DS40002061B p.312 gives 9 mA max at 8 MHz, 5 V; scaled × 2 |
| FT232RL | 30.0 | **ASSUMED** (kept by owner decision DR-012, Q-B5 SKIPPED: the margin is insensitive to this value). The FTDI datasheet DS_FT232R was not obtained (ftdichip.com refuses automated downloads, HTTP 403) |
| Nano LEDs (PWR, L on D13, RX, TX), 1 kΩ each | 12.0 | CALCULATED from DS-20 resistor values, LED VF 2 V ASSUMED |
| **Nano subtotal (states A and B)** | **60.0** | |
| **State A total** | **60** | |
| **State B total** | **297** | |

## 3. Limits and margins

| Limit | Value | Source | State A margin | State B margin |
|---|---|---|---|---|
| Nano F1, Bourns MF-FSMF050X (DS-20 label "MFFSMF050"), hold current | 0.50 A at 23 °C; **0.41 A at 40 °C** | Bourns MF-FSMF REV. K 09/26, p.1 table and p.2 Thermal Derating Table (DS-24) | 350 mA (85 %) at 40 °C | **113 mA (28 %) at 40 °C** |
| Nano D1, Vishay SS1P3L | IF(AV) 1.0 A (TL = 140 °C); VF ≤ 0.48 V at 1 A, 25 °C | Vishay 88915, 08-Mar-2022, p.1 and p.2 (DS-23) | 940 mA | 703 mA |
| USB 2.0 port after configuration | 500 mA | USB 2.0 specification §7.2.1 (standard reference, not in the MANIFEST) | 440 mA | 203 mA |

Voltage in state B: USB VBUS can be as low as 4.75 V (USB 2.0 §7.2.1). After F1 (R1max 0.80 Ω × 0.30 A = 0.24 V, DS-24 p.1) and D1 (≤ 0.48 V), 5V0 can fall to about **4.0 V**. The LDL1117 still has 0.7 V of headroom against a dropout of 0.6 V max at 1.2 A (DS-03 p.6), so 3V3_RF stays regulated. The RF switch driver was designed for 5.0 V: its bias and OFF reverse bias are **not verified at 4.0 V**. State B is therefore not a valid operating state for RF tests; it is only budgeted for safety.

Conditions on this result:
- The figures apply to the **genuine Nano** of DS-20. A clone (RK-34) may use a CH340 USB chip, a different fuse or none, and a different diode: re-check when the board is chosen.
- The FT232RL value is ASSUMED (datasheet not obtained).

**Result: PASS WITH CONDITIONS.** State A is far inside every limit. State B stays below the PTC hold current at 40 °C with a 28 % margin, but it can power the whole RF chain, so it is excluded by procedure and the RF safety measures below apply.

## 4. RF safety in the USB state (Message 13 item 2)

Before this change, the firmware sampled the RF_ARM jumper (JP_ARM1, D8) once at boot. Fitted meant NORMAL (RF armed), open meant SAFE TEST (`firmware/README.md` "RF_ARM jumper"). So with the jumper fitted, the transmitter keys **immediately** after an upload or reset, in state B as well as on bench power.

| Option | Effect | Cost |
|---|---|---|
| (a) TP-0 rule: a rated 50 Ω dummy load or attenuator on J_ANT whenever USB or any supply is connected | Covers every state, including faults in firmware | None; it is a procedure, so it relies on the operator |
| (b) Firmware safe-start: boot always in SAFE TEST (R4 safe = 0x00C8241C, RF_EN = 0, KEY_GATE low); arm only after an explicit start, which is the RF_ARM jumper seen **open, then fitted** after boot | A reset, an upload or a brown-out never starts transmission by itself | Small firmware change; operating procedure changes (power up with the jumper open, then fit it) |

**Recommendation: both.** (a) because it also protects against a firmware fault, and (b) because it removes the "transmits right after upload" behaviour without relying on the operator. Neither changes the Morse content, timing or register plan. (b) is pre-authorized under DR-008 item 3. It is implemented as ECR-011, with the TP-0 rule added at the same time.
