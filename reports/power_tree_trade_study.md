# Power-tree trade study and rail current budget

Revision P0.1, 2026-12-15. Owner skill: `power-battery-design`. Master Brief links: 6.2, V2.0.5, V2.1.2-E, V2.1.8.

**Status:** all numbers are **CALCULATED** by `calculations/power_budget.py`. The output is `calculations/output/power_budget.json`, and the tests are in `calculations/tests/test_power_budget.py`. Nothing here is SIMULATED, because ngspice/LTspice is not installed. Ripple, start-up and load-step transients are therefore **BLOCKED** until they are simulated or measured. Nothing here is MEASURED. The recommendation is **PROPOSED** and has not been approved. R-12 stays **OPEN** until TP-0 measures the currents.

Label key: **DATASHEET-EXCERPT** means the value comes from a search excerpt of the official datasheet (S-10/S-11) and the PDF was not re-read. **ES-LISTING** means the value is shown on the es.co.th product page on 2026-12-15 and the manufacturer datasheet was not read, so treat it as UNVERIFIED. **ASSUMED** means a placeholder. **PROPOSED** means a design choice.

---

## 1. Inputs and assumptions

| Parameter | Value (typ / max) | Status | Source / note |
|---|---|---|---|
| ADF4351 DIDD+AIDD | 21 / 27 mA | DATASHEET-EXCERPT | S-10/S-11 |
| ADF4351 IVCO | 70 / 80 mA | DATASHEET-EXCERPT | S-10/S-11 |
| ADF4351 IRFOUT (output enabled) | 21 / 26 mA | DATASHEET-EXCERPT | S-10/S-11 |
| ADF4351 power-down (CE low) | 7 / 10 µA | DATASHEET-EXCERPT | S-10/S-11 |
| **ADF4351 total** | **112 / 133 mA** at 3.0–3.6 V | CALCULATED | sum of the three rows above |
| TCXO Epson TG2520SMN 32 MHz | 1.5 / 2.0 mA | **ASSUMED** | datasheet not read |
| Level translator (SN74LVC245A + LVC1T45) | 0.05 / 1.0 mA | **ASSUMED** | static current plus SPI at 1 MHz |
| Arduino Nano (328P, USB-serial chip, LEDs) | 25 / 30 mA at 5 V | **ASSUMED** | board variant OPEN (E-6) |
| RF switch PIN bias (key-down only) | 10 / 15 mA at 5 V | **ASSUMED** | keying option A; about 0 mA with SKY13373 |
| Optional PA (key-down only, bias gated) | 30 / 40 mA at 5 V | **ASSUMED** | PA necessity study OPEN; fitted in the worst case |
| Misc. 5 V (pull-downs, UVLO divider, shaper) | 1 / 2 mA | **ASSUMED** | |
| Morse key-down duty, "DE INSTED HELLO K" at 20 WPM | **0.442** | CALCULATED | `morse_timing.golden()` |
| Cell NCR18650GA | 3.6 V nominal, 3300 mAh | ES-LISTING | ES 010203997 |
| Cell maximum / discharge cutoff | 4.2 V / 2.5 V | **ASSUMED** | cell datasheet not read |
| System UVLO falling / rising | **3.0 V / 3.3 V** | PROPOSED | above the cutoff, to keep margin and cycle life |
| Usable capacity | 80 % × 3.3 Ah × 3.6 V = **9.50 Wh** | **ASSUMED** derating | |
| Series resistance (P-FET + PTC + holder) | 0.3 / 0.6 Ω | **ASSUMED** | |
| MCP1642B-50 efficiency | 0.88 / 0.85 | **ASSUMED** | ES lists only a 96 % peak |
| MCP1642B fsw | 1 MHz | ES-LISTING | "1MHz Fixed Frequency"; PFM behaviour at light load OPEN |
| BD8306 efficiency / fsw | 0.85 / 0.80; 1.0 MHz | ASSUMED / ES-LISTING | |
| LDL1117S33R dropout | 0.35 V typ (ES-LISTING) / 0.60 V worst (**ASSUMED**) | | Iq 0.5 mA (ASSUMED) |
| SOT-223 θJA; ambient | 110 °C/W; 40 °C | **ASSUMED** | depends on PCB copper |

Operating states:
- **SAFE_OFF:** Nano running, CE low.
- **IDLE / standby:** PLL locked, RFOUT enabled but muted by the RF switch (per `reports/keying_trade_study.md`), switch bias 0, PA bias off.
- **KEY-DOWN:** idle plus switch bias plus PA.
- **Message average:** idle + 0.442 × (key-down − idle).
- **WORST-CASE TX:** continuous key-down, all maximum currents, worst efficiency, worst series resistance, at UVLO 3.0 V.

---

## 2. Rail current budget (recommended Option C), mA. CALCULATED from the inputs above

| Rail (V) | Loads | SAFE_OFF typ/max | IDLE (locked, muted) typ/max | KEY-DOWN typ/max | Message avg (duty 0.442) typ/max |
|---|---|---|---|---|---|
| 5V0 (boost out, direct loads) | Nano, PIN bias, misc, PA | 26 / 32 | 26 / 32 | 66 / 87 | 43.7 / 56.3 |
| 3V3_RF (LDO_RF) | ADF4351, TCXO | 1.5 / 2.0 | 113.5 / 135.0 | 113.5 / 135.0 | 113.5 / 135.0 |
| 3V3_LOGIC (LDO_LOGIC) | translators | 0.05 / 1.0 | 0.05 / 1.0 | 0.05 / 1.0 | 0.05 / 1.0 |
| **5V0 total boost output** (adds LDO inputs and Iq) | | — | ≈140 / 168 | ≈180 / **223.5** | — |

- **Variant:** if RFOUT is disabled (R4 DB5 = 0) during standby, outside a message, the ADF4351 draws 91 / 107 mA. That assumes IRFOUT drops to about 0 (ASSUMED) and saves about 21 mA on 3V3_RF.
- **Start-up (CALCULATED, ASSUMED caps and soft-start):** charging 47 µF on 5 V and 30 µF on 3.3 V in 1 ms adds 0.235 A + 0.099 A. The 5 V rail then peaks at about 0.50 A, which is about **0.89 A from the battery at 3.3 V** for about 1 ms. This is still well inside the boost capability. Hot-plug inrush into the input capacitor depends on cell and wiring impedance and is **OPEN** (measure in TP-0). VCO band-select calibration current is not specified and is OPEN.

---

## 3. Power-tree options compared

Battery-terminal currents were computed with a fixed-point solution that includes the series drop.

| | **A** Boost 5 V → Nano; one LDO 5→3.3 V (RF + logic) | **B1** Buck-boost 3.3 V feeds everything | **B2** Buck-boost 3.7 V → LDO 3.3 V RF; separate boost 5 V for Nano | **C** Boost 5 V → Nano; LDO_RF and LDO_LOGIC 5→3.3 V | **D** LDO 3.3 V from cell (reference) |
|---|---|---|---|---|---|
| Switchers | 1 (MCP1642B) | 1 (BD8306) | 2 | 1 (MCP1642B) | 1 (for Nano) |
| I_bat typ at 3.6 V: off / idle / key-down / msg avg (mA) | 44 / 225 / 291 / 254 | 30 / 152 / 197 / 172 | 44 / 182 / 247 / 211 | **44 / 225 / 291 / 254** | 43 / 156 / 220 / 184 |
| I_bat worst key-down at 4.2 / 3.6 / 3.0 V (mA) | 328 / 391 / 485 | 226 / 267 / 328 | 284 / 336 / 416 | **328 / 391 / 485** | 263 / 286 / 319 |
| I_bat worst key-down at the 2.5 V cutoff (mA) | 617 | 408 | 523 | 617 | (does not regulate) |
| Overall efficiency, typ key-down | 0.67 | 0.84 | 0.79 | 0.67 | (n/a) |
| LDO headroom at minimum battery | 1.7 V (OK) | no LDO | 0.4 V vs 0.35 / 0.60 V dropout: **MARGINAL** | **1.7 V (OK)** | **−0.49 V at 3.0 V: FAIL** |
| LDO P_diss typ / worst; Tj worst | 0.196 / 0.234 W; 66 °C | — | 0.056 W; 46 °C | **0.196 / 0.232 W; 66 °C** | — |
| Runtime typ, h: idle / continuous message / continuous key-down | 11.7 / 10.4 / 9.1 | 17.3 / 15.3 / 13.4 | 14.5 / 12.5 / 10.7 | **11.7 / 10.4 / 9.1** | (invalid) |
| Runtime worst, continuous key-down at UVLO, h | 6.5 | 9.7 | 7.6 | **6.5** | — |
| Switching-noise risk to PLL | Medium: ripple post-regulated by the LDO; logic shares the RF LDO | **High**: PLL fed directly from the switcher | Medium–high: two 1 MHz sources | **Medium (lowest of the viable options)**: LDO plus pi-filter, logic separated | — |
| Nano supply validity | 5 V OK | **328P at 16 MHz is out of speed grade at 3.3 V** (recalled ≈3.8 V minimum; UNVERIFIED) | 5 V OK | 5 V OK | 5 V OK |
| Verdict | Acceptable | **REJECT** | Possible but marginal | **PROPOSED** | **REJECT** |

**Regulator rating checks (CALCULATED):**
- Worst 3V3_RF budget is 135.5 mA including Iq.
  - LDL1117 (1.2 A, ES-LISTING): OK.
  - LM1117 (0.8 A), MIC5219 (0.5 A peak, ES-LISTING), BU33SD5WG (0.5 A), AP2114 (1 A): OK.
  - MCP1702 (0.25 A): OK, with less than 2× margin.
  - **TPS76933 (0.1 A) is FLAGGED**: its rating is below the RF-rail budget, so do not use it for 3V3_RF. It is acceptable for 3V3_LOGIC.
  - Ratings marked "family nominal" are UNVERIFIED until the datasheets are read.
- Worst 5V0 boost output is **223.5 mA**.
  - MCP1642B: estimated capability 0.69 / 0.83 / 0.99 A at 2.5 / 3.0 / 3.6 V in. This uses an **ASSUMED** 1.8 A switch limit, so it is UNVERIFIED. Result: OK. The ES "1 A" output figure does not state its Vin condition.
  - MCP16251: 0.25 / 0.30 A, using an ASSUMED 0.65 A limit. **MARGINAL** (below 1.5× budget); not recommended for 5V0.

**Verified:** the LDO input from the 5 V rail has 5.0 − 3.3 = **1.7 V headroom** at every battery voltage, because the boost holds 5 V down to its start-up and hold-up limits. That is about 2.8× the ASSUMED worst dropout.

---

## 4. Switching-noise risk to the PLL (CALCULATED, parametric; OPEN)

- **Switching frequency vs loop bandwidth:** both candidate switchers list fsw = 1 MHz (ES-LISTING), which is 50× the 20 kHz loop bandwidth (PROPOSED). The PLL loop therefore does **not** suppress supply-induced VCO modulation at fsw. That modulation appears as FM spurs at ±1 MHz from the carrier, reduced by the ÷16 output divider (20·log16 = 24 dB).
- **Spur estimate:** with an **ASSUMED** 10 MHz/V VCO pushing, 50 mVpp boost ripple and 20 dB LDO PSRR at 1 MHz, the spur is about **−62 dBc**. Keeping a −50 dBc internal target needs residual ripple at the VCO pin of at most about **10 mV peak**. All three inputs are placeholders: ADF4351 pushing is not known, and the LDL1117 PSRR curve has not been read. **OPEN.**
- **Harmonics near the carrier:** the 147th harmonic of 1.000 MHz falls at 147.000 MHz, **150 kHz** from the carrier. With an ASSUMED ±20 % fsw tolerance, some harmonic can fall exactly on 146.85 MHz. Radiated and conducted coupling from the switch node is therefore a real R-08 and close-in spur risk.
- **Mitigations (PROPOSED):**
  - Ferrite plus LC pi-filter between 5V0 and LDO_RF (corner at least 10× below fsw).
  - Boost on a separate board section with a compact hot loop, shielding can optional.
  - Check whether MCP1642B "B" uses PFM at light load. Our load stays at 140 mA or more, so it probably stays in PWM, but this is OPEN; a PWM-only variant would avoid burst tones inside the loop bandwidth.
  - Measure the close-in spectrum at ±1 MHz and ±150 kHz in TP-1A, in battery mode and bench mode.

---

## 5. Power-tree diagram (PROPOSED, Option C)

```
 BENCH IN (3.7 V set, CL ≈ 0.5 A)        18650 NCR18650GA (unprotected, in AD18650 holder)
        │                                        │
   [J_BENCH, keyed]                         [F1 PTC 0.75 A hold, RXEF075]  (+ fuse, OPEN)
        │                                        │
   [Q1 P-FET rev.-pol. AO3401]              [Q2 P-FET rev.-pol. AO3401]
        │                                        │
        └──────► [S1 source selector, break-before-make: BENCH | OFF | BATT] ◄──┘
                                 │  (no back-feed: only one source connected at a time)
                         [UVLO: LP3470-3.08 or MCP1321-29 → EN of boost, hysteresis 3.0/3.3 V]
                                 │  VIN_SYS 2.7–4.2 V
                       [U_BOOST MCP1642B-50, 1 MHz] ── 5V0 ──┬──► Nano 5V pin (+ USB-diode note)
                                                             ├──► PIN-switch bias / shaper
                                                             ├──► PA (if fitted)
                                                             ├──[FB + LC π]──► [LDO_RF LDL1117S33R] ── 3V3_RF ──► ADF4351 AVDD/DVDD/VVCO/VP, TCXO
                                                             └──► [LDO_LOGIC MCP1702-3.3 / MIC5219-3.3] ── 3V3_LOGIC ──► SN74LVC245A, LVC1T45 B-side
 Charging: external charger only, cell removed from the holder (out of scope).
```

---

## 6. Protection (PROPOSED)

**ES search results, 2026-12-15.** Only what the pages showed is reported.

| Search (es.co.th `tabs.asp?keyword=`) | Result |
|---|---|
| DW01A, FS8205, BQ2970, BQ29700, S-8261, LM66100 (ideal diode) | **"Product categories not found"**: no hit |
| "battery protection" | 2 hits, both MIC5219-3.3YM5-TR LDO ("reverse-battery protection"): **not a cell protector** |
| "li-ion" → Battery Management (9) | Chargers MCP73831/MCP73832, BD99954; fuel gauges BQ27441, MAX17048 (0 stock); 6–10-cell AFEs BQ7693000/BQ7693006; USB QC interface CHY103D. **No 1-cell protection IC (OV/UV/OC/short) was found.** |
| AO3401 | AO3401 (ES 155400061, 9,642 pcs, 1.50 THB) and AO3401A (155400011, 290 pcs): P-ch 30 V 4 A, ES gives "85 mΩ max" and "50 mΩ" in two places |
| PolySwitch category, page 1 of 3 | MF-MSMF050-2 (1812, 0.5 A hold, 15 V, 6,094 pcs); RXEF075 (0.75 A hold, 269 pcs); RUEF135 (1.35 A, 3,689 pcs); others. Pages 2–3 not read. |
| Supervisors category, page 1 of 5 | LP3470M5-3.08/NOPB (3.08 V, open-drain, 1,134 pcs, 57.45 THB); MCP1321T-29LE/OT (2.9 V, 1,866 pcs); MCP121T-300E/LB (2.93 V, **1 pc**) |

These are listing data only. **No datasheets were read**, so every protection part above is UNVERIFIED. Fuses and Schottky diodes were not searched (OPEN).

**Findings and proposal:**

1. **Cell protection (overdischarge, overcurrent, short):** the ES cell appears unprotected, and no 1-cell protector IC was found on ES. This needs an **owner decision**, extending finding E-4. Two routes:
   - **(i) Preferred for safety:** an ECR exception, as with ECR-002, to buy a 1-cell protector (DW01A + FS8205-class or BQ2970-class) or a protected 18650 outside ES.
   - **(ii) ES-only discrete fallback:**
     - UVLO supervisor (LP3470-3.08) drives the MCP1642B EN pin. The ES listing says "true output disconnect" on EN low, which is UNVERIFIED. Alternatively, it drives a high-side P-FET load switch.
     - A PTC limits overcurrent.
     - A fast fuse at the cell clears a short; the part is OPEN and must be searched on ES.
     - Overcharge is not applicable, because there is no charge path on the board: charging is external and the cell is removed. This holds only if back-feed from the bench is blocked (item 3).
   - **Important:** a boost converter keeps running well below the cell cutoff (ES lists 0.65 V start-up), so **without UVLO it will over-discharge the cell**. UVLO is mandatory.
   - The supervisor should sense at the cell side of the PTC/FET. At 0.6 Ω worst series resistance and 0.49 A, the drop is about 0.29 V, which would trip UVLO early.
   - A cell left in the holder still sees the supervisor's quiescent current, so the procedure must be "remove the cell after use".

2. **Reverse polarity:** an AO3401 P-FET on each input, with drain toward the source, source toward the load and gate to GND through about 10 kΩ, plus an optional zener clamp if Vin can exceed Vgs(max). At 0.49 A worst, the drop is 41 mV and the loss is 20 mW (CALCULATED, using the 85 mΩ ES figure). Vgs(th) is 0.5–1.3 V (ES), so the FET is enhanced at 3.0 V, but Rds(on) at Vgs = −2.7 V is not known (OPEN). **This P-FET alone does NOT block back-feed.**

3. **Bench/battery OR-ing without back-feed (PROPOSED):**
   - Use a **break-before-make 3-position source selector (BENCH / OFF / BATT)**. Back-feed into the cell is mechanically impossible, so there is no uncontrolled charging, and the same switch acts as the power switch. The switch part is to be searched on ES (OPEN).
   - Alternative if hot switchover is needed: Schottky OR. The drop is about 0.3–0.45 V; the boost tolerates this, at a cost of about 10 % efficiency. A dual-P-FET ideal diode would need an ideal-diode controller, and LM66100 is not on ES.
   - **Bench setting:** the bench supply is applied at the battery port at **3.7 V (PROPOSED)**, so both modes share the same path (R-12 equivalence). It must never exceed the 5.5 V MCP1642B maximum input (ES). At or above 5 V the boost runs at Vin ≥ Vout, which is UNVERIFIED behaviour.
   - **Bench current limit for full TP-0 bring-up:** **≈0.49 A** (1.3 × 379 mA worst key-down at 3.7 V). Keep the TP-0 step-1 limit of 100 mA for the unpopulated board.

4. **Fuse / PTC sizing (CALCULATED):** worst steady battery current is 485 mA at 3.0 V. With an ASSUMED 0.8 hold derating, the required hold current is **≥ 0.61 A**. **MF-MSMF050-2 (0.5 A) is too small**; RXEF075 (0.75 A) or RUEF135 (1.35 A) is OK. Without a PA the worst case falls by about 0.1 A. The 0.89 A × ~1 ms start-up surge is far below the PTC trip energy. An NCR18650 can deliver over 10 A, and a PTC trips slowly, so a series fast fuse is still advised (OPEN).

5. **USB back-feed:** when USB is plugged in for programming, the Nano's USB Schottky lets USB 5 V power 5V0, and so the LDOs and the ADF4351. The boost output must not back-drive into VIN; the ES listing says "true output disconnect", which is UNVERIFIED. **Procedure:** program with S1 = OFF and CE held low; check this in TP-0 step 5.

---

## 7. Recommendation (PROPOSED)

**Option C:** MCP1642B-50 boost to 5V0 for the Nano, switch bias and PA, then **LDL1117S33R as LDO_RF** (ADF4351 + TCXO only, behind a ferrite/LC pi-filter) and a small separate **LDO_LOGIC** (MCP1702-3.3 or MIC5219-3.3; not TPS76933 on the RF rail). Protection uses a 3-position source selector, P-FET reverse protection per input, a 0.75 A PTC plus a fuse, and UVLO at 3.0 / 3.3 V on boost EN. Cell protection needs an owner decision, (i) or (ii) above.

**Rationale:**
- 1.7 V LDO headroom over the whole cell range.
- Only one switcher, isolated from the PLL by an LDO.
- Logic edges kept off the PLL rail.
- Every part is on ES.
- **Cost:** about 33 % lower efficiency than B1 (overall 0.67 vs 0.84) and about 0.2 W of LDO heat (Tj ≈ 66 °C, ASSUMED θJA).
- **Runtime:** about **10 h** of continuous beaconing at typical current (ASSUMED loads) and **≥ 6.5 h** in worst-case continuous key-down. This is ample for lab and OTA sessions.
- **When to revisit:** choose B2 instead only if runtime becomes a requirement and the LDO dropout is confirmed below 0.3 V at 135 mA.

**Key numbers (Option C, CALCULATED):**

| Quantity | Value |
|---|---|
| 3V3_RF | 113.5 / 135 mA |
| 5V0 output | 140 / 168 mA idle; 180 / 223.5 mA key-down |
| Battery current at 3.6 V | **225 mA idle, 291 mA key-down, 254 mA message average** (44 mA SAFE_OFF) |
| Worst battery current | **485 mA** at 3.0 V; 617 mA at a 2.5 V cutoff |
| Bench current at 3.7 V | 219 mA idle / 283 mA key-down |
| LDO_RF dissipation | **0.196 W** typ / 0.232 W worst |

---

## 8. R-12 measurement plan

The procedure is [TP-0 power bring-up](../test/procedures/TP-0_power_bringup.md), steps 4–8. Additions are proposed for the TP-0 owner and have not been edited into TP-0:

1. Measure DC current with a shunt or DMM at (a) the bench/battery input, after S1, and (b) each rail: 5V0 out, 3V3_RF, 3V3_LOGIC. Use 0 Ω links or jumpers in each rail as current-measurement points; this is a layout requirement.
2. Record each state from §1: SAFE_OFF; IDLE locked and muted; continuous KEY-DOWN using a test firmware mode into a 50 Ω load; and the message average over at least 10 repeats, using a DMM average or a scope with a shunt.
3. Do this in **bench mode at 3.7 V** and in **battery mode** at whatever cell voltage is present. Record the cell voltage. Also run the bench at 3.0 V and 4.2 V to emulate the cell range.
4. Compare each measurement with `power_budget.json`. If a measured current exceeds the CALCULATED max, raise an ECR. Replace the ASSUMED load currents with MEASURED values and re-run the script.
5. UVLO: ramp the bench at the battery port down and up and record the trip and release voltages (PROPOSED 3.0 / 3.3 V).
6. Measure 5V0 and 3V3_RF ripple: 20 MHz bandwidth for the regular check, plus a wideband or spectrum-analyser check at 1 MHz and its harmonics.
7. Take a thermal reading of LDO_RF after 10 min of key-down (thermocouple or IR).
8. Measure the start-up input current with a scope and shunt, to close the OPEN start-up and inrush items.

---

## 9. Risks

| ID | Risk | Effect | Mitigation | Status |
|---|---|---|---|---|
| PWR-1 | No 1-cell protection IC on ES; the cell is unprotected | Over-discharge or short leading to a cell hazard | ECR exception, or the discrete UVLO + PTC + fuse route; remove the cell after use | OPEN (owner) |
| PWR-2 | Boost runs below the cell cutoff | Deep discharge | UVLO on EN, sensed at the cell | PROPOSED |
| PWR-3 | 1 MHz switcher spurs (±1 MHz, a harmonic near 146.85 MHz) | R-08 / close-in spurs | Pi-filter + LDO, layout separation, TP-1A check | OPEN |
| PWR-4 | Bench back-feed charges the cell | Uncontrolled charging | Break-before-make selector | PROPOSED |
| PWR-5 | USB 5 V powers the rails while the cell is connected | Back-drive into the boost | Program with S1 = OFF; verify output disconnect | OPEN |
| PWR-6 | Load currents for TCXO, Nano, switch and PA are ASSUMED | Budget error | Datasheets plus TP-0 measurement | OPEN |
| PWR-7 | Bench voltage above 5.5 V destroys the boost | Damage | TP-0 procedure; optional TVS or crowbar at the input | OPEN |
| PWR-8 | LDO θJA depends on copper area | Tj higher than estimated | Use about 2 cm² or more of copper on the SOT-223 tab; measure | OPEN |

## 10. Open items

1. Read the datasheets for MCP1642B/D (PFM mode, switch limit, soft-start, EN threshold, output disconnect), LDL1117 (PSRR at 1 MHz, dropout at 150 mA, Iq, θJA), Epson TG2520SMN (current), NCR18650GA (cutoff, maximum discharge, internal resistance) and AO3401 (Rds(on) at Vgs = −2.7 V).
2. ADF4351 VCO supply pushing: replace the ASSUMED 10 MHz/V.
3. Search ES for a fast fuse, a 3-position slide switch and a Schottky diode. Read pages 2–3 of PolySwitch and pages 2–5 of Supervisors.
4. Owner decision on cell protection, route (i) or (ii); update E-4.
5. Confirm the exact Nano board and its current (E-6).
6. Transient, ripple and start-up simulation is BLOCKED (no SPICE). Measure in TP-0 instead.

## 11. Proposed updates to shared documents (not edited here; need an ECR or owner action)

- `requirements/interface_control_document.md` §4:
  - 5V0 = MCP1642B-50, worst load 223.5 mA.
  - 3V3_RF = LDL1117S33R, 135 mA, feeding ADF4351 + TCXO only.
  - 3V3_LOGIC = separate LDO.
  - VBAT range 3.0 (UVLO) to 4.2 V.
  - Bench injected at the battery port at 3.7 V.
  - Break-before-make selector.
- `bom/bom.csv`: add U_LDO_LOGIC, Q_REV ×2 (AO3401), F1 (RXEF075), U_UVLO (LP3470M5-3.08), S1 selector (TBD), F2 fuse (TBD), FB/LC filter. Mark TPS76933 as unsuitable for 3V3_RF.
- `bom/es_availability.md`: add the protection-IC search results (none found), plus the AO3401, PTC and supervisor listings dated 2026-12-15.
- `calculations/design_parameters.json`, via an ECR: add a `power` section (UVLO, bench voltage, capacity derating) once approved.
- `test/procedures/TP-0_power_bringup.md`: add the §8 steps and the 0.49 A full-load current limit.
- `requirements/risk_fmea_register.md`: add PWR-1 to PWR-8.

> **Update 2026-12-16:** ripple, load-step and start-up are now **SIMULATED** with a behavioral ngspice model; see [power_rail_simulation.md](power_rail_simulation.md). The new finding is a bead/Cin resonance at 52 kHz, and a damping branch (47 µF + 0.15 Ω) is proposed.

> **Owner review 2026-12-16 (binding):** UVLO + PTC + fuse is **not** acceptable as complete Li-ion protection. Use either a **protected 18650** or a protection circuit whose datasheet confirms overcharge, overdischarge, overcurrent and short-circuit protection. The ES-only route (UVLO + PTC + fuse + reverse-polarity FET) stays as additional system protection only. RK-20 is **BLOCKED** until the owner decides on sourcing.
