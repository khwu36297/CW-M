# Schematic review G6: cw_tx (KiCad 10, schematic S0.1)

Revision S0.3, 2026-12-16 (S0.2 plus the owner-requested reclassification, the datasheet → symbol → footprint → net chain check, and DR-005). Skill: `kicad-schematic-review`. Checklist: Master Brief V2.1.8 "Before schematic freeze".

**Overall status: G6 NOT PASSED. Do not start PCB layout.**

What is done:
- The schematic is captured.
- ERC is clean: **0 errors** and **4 warnings**, all four documented below.
- The netlist exported by KiCad is **proven equal** to the connectivity specification.

What blocks G6:
- An ERC pass is not enough (owner review, 2026-12-16).
- **Datasheet pin-to-pin verification (S0.4, 2026-12-17, after DR-010): 80 PASS, 82 PASS WITH CONDITIONS, 0 BLOCKED** of 162 rows (§7.4). S0.3 had 80 / 74 / 8; the 8 S1 rows changed after the owner accepted DS-16 (DR-010, Message 17 Q-B2). The S0.2 figure "0 BLOCKED" hid rows whose pin numbers were not confirmed from an exact MPN/package document; the owner's reclassification exposed them.
- 52 rows (AO3401 ×2, 1N4148W ×8, Nano) were self-checked and **confirmed by the owner** from the evidence images in `hardware/cw_tx/review/pin_evidence/` (2026-12-16, `reports/work_order.md` Message 12). They are PASS WITH CONDITIONS: AO3401 and 1N4148W on incoming inspection (TP-IN IN-1/IN-2), Nano on RK-34.
- 8 S1 rows (SS-23-832C): numbering is project-defined and break-before-make is not stated. **PASS WITH CONDITIONS** since 2026-12-17: the owner accepted DS-16 for G6 (DR-010); condition = TP-IN IN-3 continuity test on the received parts before soldering. **Finding S1-F1** (placeholder footprint with the wrong pad order) is **fixed** (§7.4).
- Two real mismatches were found and fixed earlier: the **LP3470 pinout** and its pull-up value, and the **SS-23-832C**, which is a 2P3T switch, not SP3T (§7.1).
- **DR-005 (owner, 2026-12-16): Configuration A (bench supply only) is adopted provisionally for G6.** The battery path stays in the schematic with its parts DNP. G6 condition: **"battery operation BLOCKED by RK-20 / G6-B1 / G6-B2"**.
- BOM TBD closure (Phase B, 2026-12-16): the 46 TBD references are closed except BH1 and F1 (DNP under DR-005) and A_MCU1 (RK-34). Generated BOM `bom/bom_from_schematic.md`: 65 lines, ES-only audit PASS (`py tools/gen_bom.py`, in the regression).
- The protected-cell sourcing is BLOCKED.

Status labels: everything is **PROPOSED** unless marked otherwise. Nothing is MEASURED.

## 1. Deliverables

| Item | Path |
|---|---|
| Connectivity specification: the single source of truth for parts, symbol fields, nets and no-connect pins | `hardware/cw_tx/netlist_spec.py`. JSON dump: `hardware/cw_tx/review/netlist_spec.json` |
| Deterministic generator | `hardware/cw_tx/gen_schematic.py`, with the s-expression helper `kicad_sexpr.py`. It copies and flattens library symbols from KiCad 10.0.9, places global labels on pins, and uses uuid5 UUIDs. |
| KiCad project | `hardware/cw_tx/cw_tx.kicad_pro`; root sheet `cw_tx.kicad_sch`; 4 sub-sheets; project library `cw_tx.kicad_sym`; `sym-lib-table` |
| ERC report | `hardware/cw_tx/review/erc_report.json`, from `kicad-cli sch erc --severity-all --format json` |
| Exported netlist | `hardware/cw_tx/review/cw_tx.net`, from `kicad-cli sch export netlist --format kicadsexpr` |
| Netlist check | `hardware/cw_tx/check_netlist.py`, output `review/netlist_check.json` |
| PDF | `hardware/cw_tx/review/cw_tx.pdf`, from `kicad-cli sch export pdf` |
| Tests | `hardware/cw_tx/test_schematic.py`. `py -m pytest hardware/cw_tx -q -p no:anyio` gives **14 passed** |

What the tests check:
- the spec is valid, and every reference is annotated;
- every BOM part has an MPN or is flagged TBD;
- the firmware pin map matches the spec and `firmware/cw_tx/config.h`;
- the safe-state pull-downs are present;
- the loop-filter topology and the RF chain order are correct;
- the power domains are separate;
- the generator is deterministic, and the committed files are current;
- ERC has 0 errors, and only the 4 documented warnings;
- the netlist equals the spec, and the checker catches a deliberately mutated spec;
- the KEY_GATE clamp, the LP3470 pinout and pull-up, and the 1 nF output blocks are as intended.

**To regenerate:**
1. Run `py hardware/cw_tx/gen_schematic.py`.
2. Re-run the three `kicad-cli` commands.
3. Run `py hardware/cw_tx/check_netlist.py`.

Do not hand-edit the `.kicad_sch` files. A test fails if they differ from the generator output.

## 2. Sheets

| Page | File | Content | Parts |
|---|---|---|---|
| 1 | `cw_tx.kicad_sch` (root) | The 4 sheet symbols and notes | — |
| 2 | `power.kicad_sch` | **Inputs:** J_BENCH1, BH1 (protected-cell input), F1 fuse, F2 PTC, Q_REV1/Q_REV2 AO3401, S1 selector. **Regulation:** U_UVLO1 LP3470 drives the EN pin of U_BOOST1 (MCP1642B-50). FB1, the damping branch and U_LDO_RF1 (LDL1117S33R) form the RF rail. U_LDO_LOGIC1 and U_LDO_PA1 are MCP1702-3.3. Plus rail test points. | 44 |
| 3 | `mcu_interface.kicad_sch` | A_MCU1 (Nano v3), JP_5V1 link, U_LVL1 (74LVC245A), U_LD1 and U_MUX1 (74LVC1T45), safe-state pull-downs, LED, JP_ARM1 | 34 |
| 4 | `pll.kicad_sch` | U_PLL1 ADF4351 with per-pin decoupling; Y_REF1 TCXO and the REFin network; ES-B loop filter; RSET; TEMP/VCOM/VREF capacitors; PDBRF pull-up; output terminations | 46 |
| 5 | `rf_chain.kicad_sch` | BPF-ES → π pad → double-π 1N4148W switch with envelope driver → 2SC3355 PA → LPF-C7 → J_ANT1 | 91 |

**Totals:**
- 216 components: 185 BOM-relevant and 31 test pads.
- 95 nets with 487 pin connections.
- 24 no-connect pins.
- 3 PWR_FLAGs.

**Reference designators.** KiCad annotation needs a trailing digit, so the BOM names became prefixes:
- A `1` was appended where there was no trailing digit, for example `U_PLL` → `U_PLL1`, `J_ANT` → `J_ANT1`, `Q_PA` → `Q_PA1`.
- Letter suffixes became digits:
  - `C_LF1a`/`C_LF1b` → `C_LF11`/`C_LF12`;
  - `C_LF2a`/`C_LF2b` → `C_LF21`/`C_LF22`;
  - `R_Da`, `R_Db`, `R_Dc` → `R_D2`, `R_D3`, `R_D4`.
- The full mapping is `netlist_spec.BOM_REF`, also in `review/netlist_spec.json`. The BOM owner should adopt these names or map them.

## 3. Net naming

The nets use the ICD P0.3 names: `GND, VBAT, VIN_BENCH, VIN_SYS, 5V0, 3V3_RF, 3V3_LOGIC, 3V3_PA, SPI_CLK, SPI_DATA, LE, CE, ENV_PWM, KEY_GATE, KEY_REF, RF_ARM, STATUS_LED, LD, MUXOUT, RF1…RF5`.

| Convention | Nets |
|---|---|
| Nano side (5 V) keeps the ICD name | `SPI_CLK`, `SPI_DATA`, `LE`, `CE` |
| Translated 3.3 V copies get a `_3V3` suffix | `SPI_CLK_3V3`, `SPI_DATA_3V3`, `LE_3V3`, `CE_3V3` |
| ADF4351-side (3.3 V) status lines keep the ICD name | `LD`, `MUXOUT` |
| Buffered 5 V copies get a `_5V` suffix | `LD_5V` (to D2), `MUXOUT_5V` (to A0) |
| RF nets added | `RF4P` = PA output / LPF input (it has no ICD name). `RF5` = J_ANT centre pin. RF6 (coax and dipole) is off-board. |
| Supply nets added | `5V0_RFLDO`, `NANO_5V`, `V_SH`, `PDBRF` |

## 4. Design decisions in the schematic (all PROPOSED)

**Power**

1. **Power tree: option C** from `power_tree_trade_study.md`.
   - Bench path: keyed 2-pin connector → AO3401 reverse-polarity FET.
   - Battery path: cell → 1 A fuse → RXEF075 PTC → AO3401.
   - Both go to S1, a JIALONG SS-23-832C 2P3T slide switch (ES 0047-0004-3). Its bridging slider gives BENCH / OFF / BATT, and BENCH and BATT are never bridged together. Its output is `VIN_SYS`.
   - `VIN_SYS` → MCP1642B-50 boost → `5V0`.
   - From `5V0`:
     - FB1 → LDL1117S33R → `3V3_RF` (ADF4351 and TCXO only);
     - MCP1702 → `3V3_LOGIC`;
     - MCP1702 → `3V3_PA`.
2. **Battery (owner ruling, 2026-12-16).** The cell input is drawn for a **PROTECTED 18650, or a verified 1-cell protection IC. This is BLOCKED until a part can be sourced.**
   - The ES NCR18650GA is unprotected, and ES has no protection IC.
   - BH1 is marked `Status = TBD`.
   - UVLO, PTC, fuse and reverse-polarity FET stay in as **additional** system protection. They are not Li-ion cell protection.
3. **UVLO.** The LP3470 open-drain Reset (pin 5) drives the boost EN pin, with a **10 kΩ** pull-up to `VIN_SYS` (S0.1 had 100 kΩ, which is outside the datasheet range; see §7.1).
   - This meets the EN requirement V_IH ≥ 75 % of VIN, and EN never floats (DS20005253A p. 5).
   - It senses `VIN_SYS`, after S1. So it covers both bench and battery mode, and with S1 = OFF it draws nothing from the cell.
   - The trade study preferred sensing at the cell. With the PTC and FET in the path, a drop of up to 0.29 V can trip the UVLO early. **OPEN.**
4. **MCP1642B-50 boost**, wired per DS20005253A Table 3-1:
   - Pinout: 1 EN, 2 NC, 3 PG, 4 VOUT, 5 SW, 6 PGND, 7 SGND, 8 VIN.
   - PG is not used and is marked NC.
   - C_IN: 10 µF + 100 nF (§5.4 requires ≥ 4.7 µF).
   - C_OUT: 2 × 10 µF + 100 nF (§5.5).
   - L: 4.7 µH (§5.6). The part is TBD; it needs ≥ 1.8 A saturation current.
   - *The first generator run used an assumed pinout. It was corrected when `datasheet_notes_batch2.md` arrived.*
5. **RF LDO input filter.**
   - FB1 is BLM18PG121SN1D, the same bead as in the simulation. Its ES availability is not checked.
   - It feeds 10 µF + 100 nF of low-ESR ceramic.
   - In parallel is a **damping branch: a 47 µF capacitor in series with 0.15 Ω**:
     - C_DAMP1: Murata GRM32ER61C476ME15L, ES 0160-0237-1 (47 µF, 16 V, X5R, 1210);
     - R_DAMP1: Susumu KRL2012E-C-R150-F-T5, ES 0842-0054-7, 0805. **ES has only 40 in stock.**
   - The X5R capacitance loss under 5 V DC bias is not checked. It shifts the damping optimum, so re-run `simulation/power` with the derated value.
6. **LDL1117S33R** pinout per DS12022 Table 1: 1 GND, 2 VOUT, 3 VIN. **The tab is VOUT, not GND.** The layout must put the tab copper on `3V3_RF`.
7. **PA LDO: MCP1702-3.3** rather than a second LDL1117.
   - The PA draws about 35 mA; the part is rated 250 mA.
   - It has lower quiescent current, and the part is already in the BOM.
   - Dissipation is about 1.7 V × 35 mA ≈ 60 mW (SOT-89).
8. **JP_5V1 link** (2-pin header) between `5V0` and the Nano 5V pin. It does three things:
   - It is the R-12 current-measurement point.
   - Removing it isolates USB back-feed while programming (PWR-5).
   - It separates the Nano's 5V pin, which is a power output, from the boost output. That is a real electrical conflict, not an ERC workaround.

**Logic and safe states**

9. **Level translation.** The 74LVC245A runs at VCC = `3V3_LOGIC`, with DIR high (A→B) and OE# tied to GND.
   - Port A takes the 5 V Nano signals; port B drives the ADF4351.
   - The ADF4351 inputs need V_INH ≥ 1.5 V (Rev. B Table 1), which 3.3 V meets.
   - The unused A5–A8 inputs are tied to GND; B5–B8 are NC.
10. **Safe states (HW-FW-1).**
    - 10 kΩ pull-downs on:
      - `CE` and `LE`, on **both** sides of the translator;
      - `KEY_GATE` and `ENV_PWM`;
      - `LD_5V` and `MUXOUT_5V`.
    - The CLK and DATA translator inputs are also pulled down.
    - If D3 is high-impedance, V_CTL ≈ 1.48 V, which is below V_ref = 1.81 V, so the key stays OFF (CALCULATED).
11. **PDBRF (pin 26)**: 10 kΩ pull-up to `3V3_RF` (main-agent decision). The mute pin itself is not used. RF is muted instead by:
    - the R4 RF-enable bit;
    - MTLD;
    - the CE pull-down, which holds the chip in power-down during an MCU reset.

    **SW (pin 5)**, the fast-lock switch, is unused and carries a no-connect flag.
12. **LD buffer and MUXOUT buffer.**
    - LD: SN74LVC1T45 with VCCA = 3V3_LOGIC, VCCB = 5V0 and DIR = VCCA, plus a pull-down on the 5 V output.
    - MUXOUT → A0 gets a **second SN74LVC1T45**, because the firmware README calls for a buffer. The ICD lists this line as optional.

**PLL**

13. **TCXO → REFin.** Circuit: `OUT → C_REF1 10 nF → REF_LOAD → R_REF1 10 kΩ to GND (FITTED) → C_REF2 10 nF → REFin`. **This is a PROPOSED design decision. It is NOT electrically verified.**
    - ADF4351 Rev. B gives REFin a 100 kΩ DC equivalent resistance, 10 pF of capacitance and 0.7 V p-p minimum sensitivity (Table 1, Table 5).
    - The TCXO therefore sees about 10 kΩ ∥ 100 kΩ = 9.1 kΩ. Epson specifies 9–11 kΩ, so this is just inside.
    - The capacitive load is about 10 pF plus the REF_LOAD node and trace, against an 11 pF maximum.
    - The level margin is 0.8 − 0.7 = 0.1 V p-p.
    - Schematic note: "TCXO within 5 mm of REFin; keep REF_LOAD node capacitance ≤ 1 pF; total load ≤ 11 pF".
    - 10 kΩ 0603 1 % is not in `bom.csv`, so it is an ES check item.
    - TCXO pin 1 is NC (left open). Pin 4 has a 100 nF bypass.
14. **Loop filter ES-B (ECR-007)**, between CPOUT (pin 7) and VTUNE (pin 20):
    - C1 = C_LF11 ∥ C_LF12 (2 × 2.2 nF), CPOUT → GND;
    - R_LF2 = 232 Ω, CPOUT → `LF_C2`;
    - C2 = C_LF21 (100 nF PEN) ∥ C_LF22 (47 nF C0G), `LF_C2` → GND;
    - R_LF3 = 1.62 kΩ, CPOUT → VTUNE;
    - C_LF3 = 680 pF, VTUNE → GND.

    RSET is 5.1 kΩ to GND. That gives ICP,max = 25.5/RSET = 5.0 mA, and code 0111 = 2.50 mA (Rev. B Fig. 26). The RSET part number is TBD.
15. **ADF4351 RF outputs** (main-agent decision; Rev. B p. 28 Fig. 37, simple output stage):
    - Each output has a **51 Ω pull-up to VVCO** (`3V3_RF`) and a **1 nF C0G series DC block** (Walsin 0805N102J500CT; −j1.1 Ω at 147 MHz). S0.1 used 100 pF.
    - RFOUTA+ goes to `RF1`.
    - RFOUTA− is terminated the same way into 51 Ω to GND, as p. 14 requires.
    - **Choice for RFOUTB±:** the AUX output is disabled in R4 (DB8 = 0). Both pins are **terminated identically**: 51 Ω pull-up, 1 nF, then 51 Ω to GND.
    - The ~3.9 nH choke in Fig. 38 was rejected: it is sized for GHz and is about 3.6 Ω at 147 MHz.
    - 51 Ω is the nearest E24 value to the 50 Ω nominal. The 51 Ω 0603 part is TBD (ES check).
    - Rev. B p. 14 specifies the −4/−1/+2/+5 dBm output levels with exactly this load: a 50 Ω resistor to the supply and AC coupling into 50 Ω. So the +5 dBm level plan (ECR-004) is consistent with this stage. The 51 Ω vs 50 Ω difference is negligible.
16. **ADF4351 decoupling.**
    - VP, AVDD, VVCO (pin 16), VVCO (pin 17), DVDD and SDVDD each get 100 nF + 10 pF.
    - TEMP, VCOM and VREF each get 100 nF.
    - Rev. B says only "decouple close to the pin" and gives **no values**, so these are PROPOSED.
    - EP goes to GND with a via array (p. 28).

**RF chain**

17. **π pad**, select-on-test for about 3.5 dB. Placeholders are 249 / 20.5 / 249 Ω; theory gives 251 / 20.7 Ω. Part numbers are TBD.
18. **Switch and driver.** These follow the P0.2 design in `switch_pa_es_retune.md` and the P02 netlists element by element:
    - V_A = `5V0`; V_SH = V_A − 2 × 1N4148W.
    - 1 kΩ bleed, with 1 nF + 10 nF bypass.
    - A′ island and stacking RFC.
    - 4.7 kΩ pull-ups; 22 Ω ballasts.
    - Driver: 330 Ω / 470 nF, then 2.2 kΩ / 330 nF; level shift 2.2 kΩ / 1 kΩ; reference 1.2 kΩ / 680 Ω; Re = 10 Ω; tail 49.9 Ω; an MMBT2222A pair.
19. **KEY_GATE (D4) = hard key-off.** D_KG1 (1N4148W) has its anode on `VCTL` and its cathode on `KEY_GATE`. When KEY_GATE is low, V_CTL is clamped to about 0.65 V, below V_ref, so the shunt diodes turn on and the key is OFF. When KEY_GATE is high, the diode is reverse-biased and has no effect. SIMULATED; see §7.2(b).
20. **PA**, per `gp_sp_nom.cir`, using the 2SC3355 in SOT-323 (B = 1, E = 2, C = 3; UTC p. 1).
    - Base: 680 Ω / 1 kΩ divider, plus a 10 Ω stabiliser.
    - Emitter: RE = 12 Ω + (22 Ω ∥ 10 nF).
    - Feedback: Rf = 150 Ω + 10 Ω, with 1 nF.
    - Collector supply: 10 Ω → 100 pF / 100 nF → 560 nH RFC.
    - DC blocks: 1 nF.
    - Whether to fit it is for the TA to decide (A-03). No bypass link is drawn. **OPEN.**
21. **LPF-C7**: 18 pF, 56 nH, 33 pF, 56 nH, 33 pF, 56 nH, 18 pF, shunt capacitor first. It is the last block before J_ANT1, which is a NELTRON 7087-SJ7501 (the R-06 measurement plane).

**MCU**

22. **Nano.** The ATmega328P Nano v3 symbol and footprint are kept. The ES "B0003" board, whose page says ATmega328PB, is **not assumed compatible** (RK-34). Bootloader, clock, pin map, timers and firmware must all be checked.

## 5. ERC result

`kicad-cli sch erc --severity-all` over the whole hierarchy gives **0 errors and 4 warnings** (`review/erc_report.json`).

| Type | Count | Items | Justification |
|---|---|---|---|
| `pin_to_pin` (warning) | 4 | U_LVL1 pins 6–9 (A5–A8, typed *bidirectional*) on `GND`, which carries a PWR_FLAG (a power output) | Intentional. The unused A-port inputs of the '245 (A→B direction) are tied to GND, the normal handling for unused CMOS inputs. KiCad flags any bidirectional pin on a net that has a power-output pin. There is no real conflict. |

There are 3 PWR_FLAGs:

| Net | Why it needs a PWR_FLAG |
|---|---|
| `GND` | No symbol has a power-output pin on GND |
| `VIN_SYS` | It is driven through the passive selector S1, from connectors or the cell |
| `5V0_RFLDO` | It is driven from 5V0 through the passive bead FB1 |

No PWR_FLAG sits on a net that already has a power-output pin, so no real driver conflict is hidden. The one genuine conflict (boost VOUT against the Nano 5V pin) is resolved in the circuit by JP_5V1 (decision 8).

## 6. Netlist check

`check_netlist.py` parses the netlist exported by KiCad and checks it against the spec. Result: **PASS**.
- 95 of 95 nets, with exactly the listed 487 pins.
- No extra connections.
- The 24 no-connect pins are each in their own `unconnected-*` net.
- 216 of 216 components, with identical Value, Footprint, MPN, ES_PN and Status fields.
- In the test, removing one node from the spec makes the checker report FAIL.

The netlist check does **not** show that the spec is electrically correct. That is the job of §7 (datasheet pins) and §8 (values).

## 7. Pin-to-pin verification against datasheets

All sources are official documents saved in `research/datasheets/` under their original filenames.

**Sources added in revision S0.2 (2026-12-16):**

| File | Document | SHA-256 |
|---|---|---|
| `lp3470.pdf` | TI LP3470 SNVS003G (Apr 2016) | 99e6639f3b9e22d8cac28925b6e9b12acaecc76e65c82d8bc32f47e96b0c3106 |
| `22008E.pdf` | Microchip MCP1702 DS22008E | eebbb32821ad97abd2476a321cae17d405442889940d2c70bd159563c4772ea9 |
| `sn74lvc245a.pdf` | TI SN74LVC245A SCAS218X (Jan 2015) | ad3e705aef834214404d6e1e38cb00f95fdb6f0d9807a784a6f58c4d060f13a3 |
| `sn74lvc1t45.pdf` | TI SN74LVC1T45 SCES515N (Jun 2024) | e6fbd8400161399554fe905326e73236e74bb3af0b546ea1942deed14310536e |
| `AO3401.pdf` | AOS AO3401 Rev 6.1 (Feb 2024) | a6abd2ad26b7305d45c71b3a7cbc6196410ddbc9124c4316a34b9aac2ca1b89a |
| `AO3401A.pdf` | AOS AO3401A (reference only) | 0d8e3261ae280e007b5837fff60c55142f2d92af71edc4d02aee6f7a760a785c |
| `mmbt2222lt1-d.pdf` | onsemi MMBT2222LT1/D Rev. 13 | b2a59a93c647953b3393d4dc74289badbfb0983cacc3b2f27eda8bfb10227dd1 |
| `A000005-datasheet.pdf` | Arduino Nano A000005 datasheet (modified 15/12/2026) | ac40b0ffb61639a355521f4e5ffd20ea990c7a6f330d37e96b23db3701980887 |
| `A000005-full-pinout.pdf` | Arduino Nano full pinout (30/06/2021) | 2b9140b09cb66c788c1c4e01da33498a63e245fc133ac7d32697e140b00ea317 |
| `SS-23-832C.PDF` | JIALONG SS-23-832C drawing (ES-hosted, ES 0047-0004-3) | 309f646e918b20e7f5ec451094dbd0311c4a7d8202df674ff6f8db4fa4b7af30 |
| `7087-SJ7501.PDF` | Neltron 7087-SJ7501 drawing rev D (ES-hosted) | 1362c9b1b9428f33dd2111fb38864decf16507a13bebd18cf560c2144c62337f |

Datasheets from the earlier batches: ADF4351 Rev. B, MCP1642B/D DS20005253A, LDL1117 DS12022 Rev 7, UTC 2SC3355, Diotec 1N4148W (`research/datasheet_notes_batch2.md`), and Epson TG2520SMN (`research/tcxo_tg2520smn_datasheet_notes.md`).

How the text was obtained:
- Text was extracted with `py -I` and pypdf 7.4.0.
- The SOT-23 view of the AO3401 was read from a layout-mode text extraction.
- The SS-23-832C and 7087-SJ7501 drawings are vector-only, so they were read visually in the built-in PDF viewer.

**Totals (S0.4, DR-010): 80 PASS, 82 PASS WITH CONDITIONS, 0 BLOCKED pin rows** (S0.3: 80 / 74 / 8) (`py hardware/cw_tx/pin_matrix.py`). History: S0.1 31 / 34 / 85; S0.2 80 / 82 / 0; reclassification 82 / 22 / 58; self-check 80 / 22 / 60; S0.3 after owner confirmation 80 / 74 / 8 (§7.4).

### 7.1 Mismatches found and fixed in S0.2

| # | Finding | Fix |
|---|---|---|
| 1 | **LP3470 pinout was wrong.** The assumed symbol had 1 RESET#, 3 SRT, 4 NC, 5 VCC. The datasheet (SNVS003G p. 3) gives **1 SRT, 2 GND, 3 VCC1 (must be tied to VCC), 4 VCC, 5 Reset**. | Custom symbol rebuilt. VCC1 and VCC both go to `VIN_SYS`, Reset to `BOOST_EN`, SRT to C_SRT1. |
| 2 | **LP3470 pull-up was out of range.** R_EN1 was 100 kΩ, but the datasheet requires 0.68–68 kΩ, typically 20 kΩ (p. 4 table 6.5; p. 6 §7.3.3). | R_EN1 changed to **10 kΩ**, the same part as the other 10 kΩ ES-check items. |
| 3 | **SS-23-832C is a 2P3T switch, not SP3T.** The ES drawing shows 2 × 4 contacts and a bridging slider. | New 8-pin custom symbol. Position 1 bridges contacts 1-2, position 2 bridges 2-3 (OFF), position 3 bridges 3-4. Wiring: 1 = BENCH, 2 and 3 = VIN_SYS, 4 = BATT, and the second pole in parallel. BENCH and BATT can never be bridged together. The footprint is a **placeholder**: a custom 2 × 4 footprint is needed. |
| 4 | **ADF4351 DC blocks.** 100 pF is −j10.8 Ω at 147 MHz. | Changed to **1 nF C0G** (Walsin 0805N102J500CT, ES 0328-0182-8, already in the BOM), which is −j1.1 Ω. |
| 5 | **KEY_GATE had no hardware function** (open issue 6 in S0.1). | Added **D_KG1** (1N4148W): anode on `VCTL`, cathode on `KEY_GATE`. KEY_GATE low clamps V_CTL and forces the key off. See §7.2. |

No mismatch was found in MCP1702, SN74LVC245A, SN74LVC1T45, AO3401, MMBT2222A, the Nano header (by signal name) or the 7087-SJ7501.

### 7.2 Electrical checks requested by the main agent

**(a) LP3470 driving MCP1642B EN.** CALCULATED from datasheet limits.

| State | Requirement | Calculation | Result |
|---|---|---|---|
| EN high | V_IH ≥ 75 % of VIN (DS20005253A p. 5) | V_EN = VIN − (I_LEAK,max 6 µA + I_EN 0.1 µA) × 10 kΩ ≈ VIN − 0.06 V, about 98 % of VIN at 3.0 V | **PASS** |
| EN low | V_IL ≤ 20 % of VIN, i.e. 0.60 V at 3.0 V | V_OL ≤ 0.4 V at 4 mA (VCC = V_RTH − 100 mV); the sink current here is only 3.0 V / 10 kΩ = 0.3 mA | **PASS** |
| Low VCC | Reset must hold EN low as the supply comes up | Reset is guaranteed low for VCC > 0.5 V (V_OL 0.1 V at 30 µA, VCC 0.5 V). Below 0.5 V the boost cannot start: its start-up minimum is 0.9 V typ / 1.8 V max. | **PASS** |
| Current while in UVLO | — | 0.3–0.42 mA through R_EN1 | Note |

**PASS WITH CONDITIONS:**
- The LP3470 hysteresis is only 35 mV typ (15–65 mV) at 3.08 V ± 1 %. The 3.0 V / 3.3 V target from the power study is **not met**. Near the threshold, load-step droop across the PTC and FET can cause restart cycling. tRP = 200 ms (100 nF) spaces the restarts. **OPEN** for the power owner: an external hysteresis network or a different supervisor.

**(b) KEY_GATE hard key-off.** SIMULATED with ngspice-47 DC operating point, using the P0.2 driver netlist with the TI 1N4148 model for D_KG1. Archived in `hardware/cw_tx/review/key_gate_clamp_sim/`.

| Condition | V_CTL | Series diode current (D1) | Shunt diode current (D2) | Effect |
|---|---|---|---|---|
| PWM = 5 V, KEY_GATE = 5 V | 2.228 V | 24.39 mA | 0 | Unchanged from P0.2 |
| PWM = 5 V (code 255), KEY_GATE = 0 V | 0.659 V | ≈ 0 (9e-18 A) | 5.38 mA (each shunt string) | **Key OFF**; V_ref = 1.77 V |
| PWM = 0, KEY_GATE = 0 V | 0.614 V | ≈ 0 | 5.38 mA | Key OFF |

- When KEY_GATE is high, D_KG1 is reverse-biased by 2.7 V or more and leaks less than 25 nA (Diotec), so the envelope is unaffected.
- The firmware raises KEY_GATE 2.5 ms before each ramp and drops it 2.5 ms after the envelope reaches zero. In normal keying the clamp therefore never cuts a ramp.
- In a fault, or with the MCU in reset, it gives a hard cut. A key click in a fault is accepted (firmware README §4).
- The D4 pin sinks at most (5 − 0.65)/2.2 kΩ + (5 − 0.65)/2.53 kΩ ≈ 3.7 mA, within the 20 mA per-pin limit (Nano pinout p. 1).
- Why this solution: one ES-stocked part, no change to the simulated P0.2 envelope path, and it works even if the PWM pin is stuck high.

**(c) DC blocks.** Changed to 1 nF C0G (§7.1 item 4).

### 7.3 Pin tables

#### U_PLL1 - ADF4351BCPZ (ADF4351BCPZ)

Datasheet reference: ADF4351 Data Sheet Rev. B (`ADF4351.pdf`): Table 5 pp. 7-8; output stage p. 14, p. 28 Fig. 37; REFIN Table 1 p. 3; ICP Fig. 26; EP Table 5 / p. 28.

| Ref | Pin | Symbol pin name | Datasheet pin / function | Net | Status |
|---|---|---|---|---|---|
| U_PLL1 | 1 | CLK | CLK serial clock, CMOS in | SPI_CLK_3V3 | PASS |
| U_PLL1 | 2 | DATA | DATA serial data in | SPI_DATA_3V3 | PASS |
| U_PLL1 | 3 | LE | LE load enable | LE_3V3 | PASS |
| U_PLL1 | 4 | CE | CE chip enable (low = power-down) | CE_3V3 | PASS |
| U_PLL1 | 5 | SW | SW fast-lock switch | NC flag | PASS WITH CONDITIONS: unused (no fast-lock) -> NC flag; no NC rule stated |
| U_PLL1 | 6 | Vp | VP charge-pump supply (= AVDD) | 3V3_RF | PASS WITH CONDITIONS: decap 100 nF + 10 pF PROPOSED (no value in Rev.B) |
| U_PLL1 | 7 | CPout | CPOUT to loop filter | CPOUT | PASS |
| U_PLL1 | 8 | CPGND | CPGND | GND | PASS |
| U_PLL1 | 9 | AGND | AGND | GND | PASS |
| U_PLL1 | 10 | AVDD | AVDD 3.0-3.6 V | 3V3_RF | PASS WITH CONDITIONS: decap 100 nF + 10 pF PROPOSED (no value in Rev.B) |
| U_PLL1 | 11 | AGNDVCO | AGNDVCO | GND | PASS |
| U_PLL1 | 12 | RF_OUT_A+ | RFOUTA+ open collector | RFOUTA_P | PASS WITH CONDITIONS: Fig. 37 topology: 51 Ohm to VVCO + 1 nF C0G -> RF1 |
| U_PLL1 | 13 | RF_OUT_A- | RFOUTA- complementary | RFOUTA_N | PASS WITH CONDITIONS: terminated like the used output (p.14): 51 Ohm + 1 nF + 51 Ohm |
| U_PLL1 | 14 | RF_OUT_B+ | RFOUTB+ aux | RFOUTB_P | PASS WITH CONDITIONS: aux disabled (R4 DB8=0); terminated identically (design choice) |
| U_PLL1 | 15 | RF_OUT_B- | RFOUTB- aux complementary | RFOUTB_N | PASS WITH CONDITIONS: aux disabled; terminated identically (design choice) |
| U_PLL1 | 16 | VVCO | VVCO 3.0-3.6 V | 3V3_RF | PASS WITH CONDITIONS: decap 100 nF + 10 pF PROPOSED (no value in Rev.B) |
| U_PLL1 | 17 | VVCO | VVCO | 3V3_RF | PASS WITH CONDITIONS: decap 100 nF + 10 pF PROPOSED (no value in Rev.B) |
| U_PLL1 | 18 | AGNDVCO | AGNDVCO | GND | PASS |
| U_PLL1 | 19 | TEMP | TEMP, decouple | PLL_TEMP | PASS WITH CONDITIONS: 100 nF PROPOSED (no value) |
| U_PLL1 | 20 | VTUNE | VTUNE VCO control in | VTUNE | PASS |
| U_PLL1 | 21 | AGNDVCO | AGNDVCO | GND | PASS |
| U_PLL1 | 22 | RSET | RSET to GND, ICP = 25.5/RSET | RSET | PASS |
| U_PLL1 | 23 | VCOM | VCOM, decouple | PLL_VCOM | PASS WITH CONDITIONS: 100 nF PROPOSED (no value) |
| U_PLL1 | 24 | VREF | VREF, decouple | PLL_VREF | PASS WITH CONDITIONS: 100 nF PROPOSED (no value) |
| U_PLL1 | 25 | LD | LD lock-detect output | LD | PASS |
| U_PLL1 | 26 | PDB_RF | PDBRF, low mutes RF | PDBRF | PASS WITH CONDITIONS: 10 kOhm pull-up to 3V3_RF (design decision) |
| U_PLL1 | 27 | DGND | DGND | GND | PASS |
| U_PLL1 | 28 | DVDD | DVDD (= AVDD) | 3V3_RF | PASS WITH CONDITIONS: decap 100 nF + 10 pF PROPOSED (no value in Rev.B) |
| U_PLL1 | 29 | REFIN | REFIN, 100 kOhm dc, 10 pF | REFIN | PASS WITH CONDITIONS: pin OK; REFin network PROPOSED, NOT electrically verified (AC load ~9.1 kOhm vs Epson 9-11 kOhm, C near 11 pF, 0.1 V p-p margin) |
| U_PLL1 | 30 | MUXOUT | MUXOUT output | MUXOUT | PASS |
| U_PLL1 | 31 | SDGND | SDGND | GND | PASS |
| U_PLL1 | 32 | SDVDD | SDVDD (= AVDD) | 3V3_RF | PASS WITH CONDITIONS: decap 100 nF + 10 pF PROPOSED (no value in Rev.B) |
| U_PLL1 | 33 | EP | EP: must connect to GND | GND | PASS |

#### U_BOOST1 - MCP1642B-50 (MCP1642B-50I/MS)

Datasheet reference: Microchip MCP1642B/D DS20005253A (`20005253A.pdf`): Table 3-1; EN levels p. 5.

| Ref | Pin | Symbol pin name | Datasheet pin / function | Net | Status |
|---|---|---|---|---|---|
| U_BOOST1 | 1 | EN | EN (VIH >= 75 % VIN, VIL <= 20 % VIN, do not float) | BOOST_EN | PASS WITH CONDITIONS: driven by LP3470 open-drain Reset + 10 kOhm pull-up to VIN (see 7.1) |
| U_BOOST1 | 2 | NC | NC (VFB only on ADJ) | NC flag | PASS |
| U_BOOST1 | 3 | PG | PG open drain | NC flag | PASS WITH CONDITIONS: PG unused -> NC |
| U_BOOST1 | 4 | VOUT | VOUT | 5V0 | PASS |
| U_BOOST1 | 5 | SW | SW | BOOST_SW | PASS |
| U_BOOST1 | 6 | PGND | PGND | GND | PASS |
| U_BOOST1 | 7 | SGND | SGND | GND | PASS |
| U_BOOST1 | 8 | VIN | VIN | VIN_SYS | PASS |

#### U_LDO_RF1 - LDL1117S33R (LDL1117S33R)

Datasheet reference: ST LDL1117 DS12022 Rev 7 (`ldl1117.pdf`): Table 1.

| Ref | Pin | Symbol pin name | Datasheet pin / function | Net | Status |
|---|---|---|---|---|---|
| U_LDO_RF1 | 1 | GND | GND | GND | PASS |
| U_LDO_RF1 | 2 | VO | VOUT (tab = VOUT) | 3V3_RF | PASS WITH CONDITIONS: tab = VOUT: tab copper on 3V3_RF |
| U_LDO_RF1 | 3 | VI | VIN | 5V0_RFLDO | PASS |

#### U_LDO_LOGIC1 - MCP1702-3.3 (MCP1702T-3302E/MB)

Datasheet reference: Microchip MCP1702 DS22008E (`22008E.pdf`): p. 11 Table 3-1 (SOT-89 column), p. 1 package types; Cout 1-22 uF p. 1.

| Ref | Pin | Symbol pin name | Datasheet pin / function | Net | Status |
|---|---|---|---|---|---|
| U_LDO_LOGIC1 | 1 | GND | GND | GND | PASS |
| U_LDO_LOGIC1 | 2 | VI | VIN (tab = VIN) | 5V0 | PASS WITH CONDITIONS: tab = VIN: tab copper on 5V0 |
| U_LDO_LOGIC1 | 3 | VO | VOUT | 3V3_LOGIC | PASS |

#### U_LDO_PA1 - MCP1702-3.3 (MCP1702T-3302E/MB)

Datasheet reference: Microchip MCP1702 DS22008E: p. 11 Table 3-1.

| Ref | Pin | Symbol pin name | Datasheet pin / function | Net | Status |
|---|---|---|---|---|---|
| U_LDO_PA1 | 1 | GND | GND | GND | PASS |
| U_LDO_PA1 | 2 | VI | VIN (tab = VIN) | 5V0 | PASS WITH CONDITIONS: tab = VIN: tab copper on 5V0 |
| U_LDO_PA1 | 3 | VO | VOUT | 3V3_PA | PASS |

#### U_UVLO1 - LP3470M5-3.08 (LP3470M5-3.08/NOPB)

Datasheet reference: TI LP3470 SNVS003G (`lp3470.pdf`): p. 3 Pin Functions (DBV SOT-23-5); p. 4 table 6.5; p. 6 section 7.3.3.

| Ref | Pin | Symbol pin name | Datasheet pin / function | Net | Status |
|---|---|---|---|---|---|
| U_UVLO1 | 1 | SRT | SRT: cap to GND sets tRP = 2000 x C1 | UVLO_SRT | PASS WITH CONDITIONS: 100 nF -> tRP 200 ms |
| U_UVLO1 | 2 | GND | GND | GND | PASS |
| U_UVLO1 | 3 | VCC1 | VCC1: always connect to VCC (pin 4) | VIN_SYS | PASS |
| U_UVLO1 | 4 | VCC | VCC supply and threshold monitor | VIN_SYS | PASS |
| U_UVLO1 | 5 | /Reset | Reset: open-drain, active low, external pull-up | BOOST_EN | PASS WITH CONDITIONS: pull-up 10 kOhm (datasheet range 0.68-68 kOhm; was 100 kOhm = out of range, FIXED) |

#### U_LVL1 - SN74LVC245APWR (SN74LVC245APWR)

Datasheet reference: TI SN74LVC245A SCAS218X (`sn74lvc245a.pdf`): p. 3 Pin Functions (PW column); p. 5 ROC (VIH 2 V at VCC 2.7-3.6 V, VI up to 5.5 V); p. 9 Table 1.

| Ref | Pin | Symbol pin name | Datasheet pin / function | Net | Status |
|---|---|---|---|---|---|
| U_LVL1 | 1 | DIR | DIR (high = A to B) | 3V3_LOGIC | PASS |
| U_LVL1 | 2 | A1 | A1 | SPI_CLK | PASS |
| U_LVL1 | 3 | A2 | A2 | SPI_DATA | PASS |
| U_LVL1 | 4 | A3 | A3 | LE | PASS |
| U_LVL1 | 5 | A4 | A4 | CE | PASS |
| U_LVL1 | 6 | A5 | A5 | GND | PASS WITH CONDITIONS: unused input tied to GND |
| U_LVL1 | 7 | A6 | A6 | GND | PASS WITH CONDITIONS: unused input tied to GND |
| U_LVL1 | 8 | A7 | A7 | GND | PASS WITH CONDITIONS: unused input tied to GND |
| U_LVL1 | 9 | A8 | A8 | GND | PASS WITH CONDITIONS: unused input tied to GND |
| U_LVL1 | 10 | GND | GND | GND | PASS |
| U_LVL1 | 11 | B8 | B8 | NC flag | PASS |
| U_LVL1 | 12 | B7 | B7 | NC flag | PASS |
| U_LVL1 | 13 | B6 | B6 | NC flag | PASS |
| U_LVL1 | 14 | B5 | B5 | NC flag | PASS |
| U_LVL1 | 15 | B4 | B4 | CE_3V3 | PASS |
| U_LVL1 | 16 | B3 | B3 | LE_3V3 | PASS |
| U_LVL1 | 17 | B2 | B2 | SPI_DATA_3V3 | PASS |
| U_LVL1 | 18 | B1 | B1 | SPI_CLK_3V3 | PASS |
| U_LVL1 | 19 | /OE | OE (active low) | GND | PASS WITH CONDITIONS: OE tied low (always enabled); TI recommends OE pull-up for Hi-Z at power-up - safe here because inputs and B outputs are pulled down and Ioff holds outputs off when VCC = 0 |
| U_LVL1 | 20 | VCC | VCC | 3V3_LOGIC | PASS |

#### U_LD1 - SN74LVC1T45DBVR (SN74LVC1T45DBVR)

Datasheet reference: TI SN74LVC1T45 SCES515N (`sn74lvc1t45.pdf`): p. 2 Table 4-1 (DBV); pp. 4-5 ROC; VCC isolation p. 1.

| Ref | Pin | Symbol pin name | Datasheet pin / function | Net | Status |
|---|---|---|---|---|---|
| U_LD1 | 1 | VCCA | VCCA 1.65-5.5 V | 3V3_LOGIC | PASS |
| U_LD1 | 2 | GND | GND | GND | PASS |
| U_LD1 | 3 | A | A (referenced to VCCA) | LD | PASS |
| U_LD1 | 4 | B | B (referenced to VCCB) | LD_5V | PASS |
| U_LD1 | 5 | DIR | DIR (referenced to VCCA; low = B to A) | 3V3_LOGIC | PASS |
| U_LD1 | 6 | VCCB | VCCB 1.65-5.5 V | 5V0 | PASS |

#### U_MUX1 - SN74LVC1T45DBVR (SN74LVC1T45DBVR)

Datasheet reference: TI SN74LVC1T45 SCES515N: p. 2 Table 4-1.

| Ref | Pin | Symbol pin name | Datasheet pin / function | Net | Status |
|---|---|---|---|---|---|
| U_MUX1 | 1 | VCCA | VCCA | 3V3_LOGIC | PASS |
| U_MUX1 | 2 | GND | GND | GND | PASS |
| U_MUX1 | 3 | A | A | MUXOUT | PASS |
| U_MUX1 | 4 | B | B | MUXOUT_5V | PASS |
| U_MUX1 | 5 | DIR | DIR | 3V3_LOGIC | PASS |
| U_MUX1 | 6 | VCCB | VCCB | 5V0 | PASS |

#### Q_REV1 - AO3401 (AO3401)

Datasheet reference: AOS AO3401 Rev 6.1 Feb 2024 (`AO3401.pdf`): p. 1 SOT23 top view (G bottom-left, S bottom-right, D top); RDS(on) < 85 mOhm at VGS -2.5 V.

| Ref | Pin | Symbol pin name | Datasheet pin / function | Net | Status |
|---|---|---|---|---|---|
| Q_REV1 | 1 | G | G | QREV1_G | PASS |
| Q_REV1 | 2 | S | S | VIN_BENCH_P | PASS |
| Q_REV1 | 3 | D | D | VIN_BENCH | PASS |

#### Q_REV2 - AO3401 (AO3401)

Datasheet reference: AOS AO3401 Rev 6.1: p. 1 SOT23 top view.

| Ref | Pin | Symbol pin name | Datasheet pin / function | Net | Status |
|---|---|---|---|---|---|
| Q_REV2 | 1 | G | G | QREV2_G | PASS |
| Q_REV2 | 2 | S | S | VBAT_PROT | PASS |
| Q_REV2 | 3 | D | D | VBAT_P | PASS |

#### Q_SW1 - MMBT2222A (MMBT2222ALT1G)

Datasheet reference: onsemi MMBT2222LT1/D Rev. 13 (`mmbt2222lt1-d.pdf`): p. 1 SOT-23 CASE 318 STYLE 6.

| Ref | Pin | Symbol pin name | Datasheet pin / function | Net | Status |
|---|---|---|---|---|---|
| Q_SW1 | 1 | B | BASE | VCTL | PASS |
| Q_SW1 | 2 | E | EMITTER | Q1E | PASS |
| Q_SW1 | 3 | C | COLLECTOR | Q1C | PASS |

#### Q_SW2 - MMBT2222A (MMBT2222ALT1G)

Datasheet reference: onsemi MMBT2222LT1/D Rev. 13: p. 1.

| Ref | Pin | Symbol pin name | Datasheet pin / function | Net | Status |
|---|---|---|---|---|---|
| Q_SW2 | 1 | B | BASE | VREF_SW | PASS |
| Q_SW2 | 2 | E | EMITTER | Q2E | PASS |
| Q_SW2 | 3 | C | COLLECTOR | Q2C | PASS |

#### Q_PA1 - 2SC3355 (2SC3355G-AL3-R)

Datasheet reference: UTC 2SC3355 QW-R201-036.H (`2SC3355.pdf`): p. 1 pin table (AL3 = SOT-323).

| Ref | Pin | Symbol pin name | Datasheet pin / function | Net | Status |
|---|---|---|---|---|---|
| Q_PA1 | 1 | B | B | PA_B | PASS |
| Q_PA1 | 2 | E | E | PA_E | PASS |
| Q_PA1 | 3 | C | C | PA_C | PASS |

#### Y_REF1 - TG2520SMN 32MHz (X1G005421030514 (TG2520SMN))

Datasheet reference: Epson TG2520SMN ver. 2.0 (`TG2520SMN_en.pdf`): p. 1, p. 13.

| Ref | Pin | Symbol pin name | Datasheet pin / function | Net | Status |
|---|---|---|---|---|---|
| Y_REF1 | 1 | NC | N.C. (keep open or GND) | NC flag | PASS WITH CONDITIONS: NC flag (open) |
| Y_REF1 | 2 | GND | GND (lid) | GND | PASS |
| Y_REF1 | 3 | OUT | OUT clipped sine, DC-cut >= 0.01 uF | TCXO_OUT | PASS |
| Y_REF1 | 4 | VCC | Vcc 3.3 V +/-5 % | 3V3_RF | PASS |

#### S1 - BENCH/OFF/BATT (SS-23-832C)

Datasheet reference: JIALONG SS-23-832C ES drawing (`SS-23-832C.PDF`, ES 0047-0004-3): CIRCUIT view, 2 x 4 contacts, bridging slider, 2P3T.

| Ref | Pin | Symbol pin name | Datasheet pin / function | Net | Status |
|---|---|---|---|---|---|
| S1 | 1 | A1 | pole A contact 1 (end) | VIN_BENCH_P | PASS WITH CONDITIONS: contact order from the ES drawing circuit view; pin NUMBERS project-defined; verify bridging with continuity test |
| S1 | 2 | A2 | pole A contact 2 | VIN_SYS | PASS WITH CONDITIONS: contact order from the ES drawing circuit view; pin NUMBERS project-defined; verify bridging with continuity test |
| S1 | 3 | A3 | pole A contact 3 | VIN_SYS | PASS WITH CONDITIONS: contact order from the ES drawing circuit view; pin NUMBERS project-defined; verify bridging with continuity test |
| S1 | 4 | A4 | pole A contact 4 (end) | VBAT_PROT | PASS WITH CONDITIONS: contact order from the ES drawing circuit view; pin NUMBERS project-defined; verify bridging with continuity test |
| S1 | 5 | B1 | pole B contact 1 | VIN_BENCH_P | PASS WITH CONDITIONS: contact order from the ES drawing circuit view; pin NUMBERS project-defined; verify bridging with continuity test |
| S1 | 6 | B2 | pole B contact 2 | VIN_SYS | PASS WITH CONDITIONS: contact order from the ES drawing circuit view; pin NUMBERS project-defined; verify bridging with continuity test |
| S1 | 7 | B3 | pole B contact 3 | VIN_SYS | PASS WITH CONDITIONS: contact order from the ES drawing circuit view; pin NUMBERS project-defined; verify bridging with continuity test |
| S1 | 8 | B4 | pole B contact 4 | VBAT_PROT | PASS WITH CONDITIONS: contact order from the ES drawing circuit view; pin NUMBERS project-defined; verify bridging with continuity test |

#### J_ANT1 - SMA J_ANT (7087-SJ7501)

Datasheet reference: Neltron 7087-SJ7501 drawing rev D 2023-09-05 (`7087-SJ7501.PDF`): views + Recommended P.C.B Layout.

| Ref | Pin | Symbol pin name | Datasheet pin / function | Net | Status |
|---|---|---|---|---|---|
| J_ANT1 | 1 | In | centre contact (50 Ohm, DC-6 GHz) | RF5 | PASS |
| J_ANT1 | 2 | Ext | body / ground legs | GND | PASS WITH CONDITIONS: footprint must follow the drawing's Recommended PCB Layout (G7) |

#### A_MCU1 - Arduino Nano V3 (B0003)

Datasheet reference: Arduino Nano A000005 datasheet (Modified 15/12/2026, `A000005-datasheet.pdf`): p. 2 power (5 V pin 27, VIN pin 30), p. 10 sections 5.1/5.2; full pinout `A000005-full-pinout.pdf` p. 1.

| Ref | Pin | Symbol pin name | Datasheet pin / function | Net | Status |
|---|---|---|---|---|---|
| A_MCU1 | 1 | D1/TX | D1/TX | NC flag | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 2 | D0/RX | D0/RX | NC flag | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 3 | /RESET | RESET | NC flag | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 4 | GND | GND | GND | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 5 | D2 | D2 | LD_5V | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 6 | D3 | D3 | ENV_PWM | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 7 | D4 | D4 | KEY_GATE | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 8 | D5 | D5 | KEY_REF | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 9 | D6 | D6 | NC flag | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 10 | D7 | D7 | STATUS_LED | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 11 | D8 | D8 | RF_ARM | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 12 | D9 | D9 | CE | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 13 | D10 | D10 | LE | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 14 | D11 | D11 | SPI_DATA | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 15 | D12 | D12 | NC flag | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 16 | D13 | D13 | SPI_CLK | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 17 | 3V3 | +3V3 | NC flag | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 18 | AREF | AREF | NC flag | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 19 | A0 | A0 | MUXOUT_5V | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 20 | A1 | A1 | NC flag | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 21 | A2 | A2 | NC flag | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 22 | A3 | A3 | NC flag | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 23 | A4 | A4 | NC flag | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 24 | A5 | A5 | NC flag | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 25 | A6 | A6 | NC flag | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 26 | A7 | A7 | NC flag | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 27 | +5V | +5V (datasheet: pin 27) | NANO_5V | PASS |
| A_MCU1 | 28 | /RESET | RESET | NC flag | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 29 | GND | GND | GND | PASS WITH CONDITIONS: signal name matches the official pinout; header pin NUMBER from KiCad symbol (datasheet connector tables are inconsistent); 328PB clone board not assumed compatible (RK-34) |
| A_MCU1 | 30 | VIN | VIN (datasheet: pin 30) | NC flag | PASS |

#### 1N4148W diodes (D_SW1-D_SW5, D_SH1-D_SH2, D_KG1)

Datasheet reference: Diotec 1N4148W 2026-06-12 (`1n4148w.pdf`; research/datasheet_notes_batch2.md s.5): VR 75 V, IFAV 150 mA, Cj 2 pF at 0 V, trr < 4 ns. Pad 1 = cathode is the KiCad symbol/footprint convention; the SOD-123F cathode-band drawing was not compared.

| Ref | Pin 1 (K) net | Pin 2 (A) net | Status |
|---|---|---|---|
| D_SW1 | SW_MP | SW_A1 | PASS WITH CONDITIONS: cathode band vs pad 1 to confirm on the drawing |
| D_SW2 | SW_K2 | SW_A | PASS WITH CONDITIONS: cathode band vs pad 1 to confirm on the drawing |
| D_SW3 | SW_K3 | SW_M | PASS WITH CONDITIONS: cathode band vs pad 1 to confirm on the drawing |
| D_SW4 | SW_BP | SW_MPP | PASS WITH CONDITIONS: cathode band vs pad 1 to confirm on the drawing |
| D_SW5 | SW_K5 | SW_B | PASS WITH CONDITIONS: cathode band vs pad 1 to confirm on the drawing |
| D_SH1 | VSH_MID | 5V0 | PASS WITH CONDITIONS: cathode band vs pad 1 to confirm on the drawing |
| D_SH2 | V_SH | VSH_MID | PASS WITH CONDITIONS: cathode band vs pad 1 to confirm on the drawing |
| D_KG1 | KEY_GATE | VCTL | PASS WITH CONDITIONS: cathode band vs pad 1 to confirm on the drawing |

### 7.4 Per-part summary of BLOCKED and conditional rows (owner review, Message 7)

The status and category of each row are entered by hand in `hardware/cw_tx/pin_matrix.py`, each with its document, page and table. There is no automatic rule engine; §7.5 re-reads three parts against the cited pages to check the hand classification.

| Part | MPN | Package | Rows (BLOCKED before owner confirmation) | Reason | Document used / exact document needed (official URL) | What closes it |
|---|---|---|---|---|---|---|
| Q_REV1, Q_REV2 | AO3401 | SOT-23 | 6 | AOS never numbers the SOT-23 pins: DS-11 Rev 6.1 p.1 names G/S/D on a 3D view; DS-12, DS-18 (outline PO-00001 ver. N) and DS-19 (tape/reel) give no numbers. The chain is self-checked (`pin_evidence/AO3401_chain.png`): G at the pin-1 dot, D the single lead = pad 3, symbol 1=G 2=S 3=D | Used: DS-11; DS-18 https://www.aosmd.com/sites/default/files/res/package/SOT23.pdf. No AOS document with pin numbers exists | **Owner-confirmed (Message 12) → PASS WITH CONDITIONS**: JEDEC SOT-23 numbering; TP-IN IN-1 |
| D_SW1–5, D_SH1–2, D_KG1 | 1N4148W (Diotec) | SOD-123F | 16 | Self-checked for all 8 (`pin_evidence/1N4148W_chain.png`): DS-05 p.1 band = cathode; symbol pin 1 = K; `Diode_SMD:D_SOD-123F` (not generic SOD-123) pad 1 carries the cathode mark; DS-05 p.2 "Dimensions" (body 2.7 × 1.6, length 3.8 +0.2/−0.4, lead 0.6 mm) fits the pads | Used: DS-05 https://diotec.com/request/datasheet/1n4148w.pdf (p.2 outline). Diotec gives no land pattern | **Owner-confirmed (Message 12) → PASS WITH CONDITIONS**: TP-IN IN-2; IPC-7351 land pattern at G7 |
| A_MCU1 | Arduino Nano A000005 | 2 × 15 header | 30 | All 30 pins traced header → ATmega328P port → KiCad symbol/footprint → net → `firmware/cw_tx/config.h` (`pin_evidence/Nano_chain.png`); used pins and intentional NC listed in `chain_check.md`. All rows conditional on RK-34 | Used: DS-20 https://docs.arduino.cc/resources/schematics/A000005-schematics.pdf (NanoV3.3); DS-21 https://ww1.microchip.com/downloads/aemDocuments/documents/MCU08/ProductDocuments/DataSheets/ATmega48A-PA-88A-PA-168A-PA-328-P-DS-DS40002061B.pdf (Fig. 1-1 p.12) | **Owner-confirmed (Message 12) → PASS WITH CONDITIONS**: RK-34 (board actually bought); NANO-F1 closed by ECR-010 |
| S1 | SS-23-832C (JIALONG) | 2P3T slide, THT | 8 | Contact numbers project-defined; break-before-make not stated. **S1-F1 FIXED**: the old placeholder `PinHeader_2x04_P2.54mm` numbered pads across the rows, so every position would have tied BENCH, BATT and VIN_SYS together; replaced by `cw_tx:SS-23-832C` from DS-16, checked by `test_s1_footprint_switch_positions` | Used: DS-16 (ES-hosted JIALONG drawing 11-SS-23-832C, rev A0). Needed: a JIALONG specification with contact numbering and break-before-make (not found on ES; no manufacturer URL recorded) | Continuity test of a sample (bridging sequence) + G7 land-pattern review; back-feed independent of the switch (diode-OR, deferred under DR-005) |

Status/category totals:

| Status | Category | Rows |
|---|---|---|
| BLOCKED | pinout not confirmed from exact MPN/package document | 0 (the 8 S1 rows moved to PASS WITH CONDITIONS, DR-010) |
| PASS WITH CONDITIONS | datasheet ambiguity / value not stated | 10 |
| PASS WITH CONDITIONS | design choice beyond datasheet | 3 |
| PASS WITH CONDITIONS | layout-dependent | 6 |
| PASS WITH CONDITIONS | measurement-dependent | 3 |
| PASS WITH CONDITIONS | owner-confirmed; MCU board not decided (RK-34) | 30 |
| PASS WITH CONDITIONS | owner-confirmed; incoming inspection (TP-IN) | 22 |

### 7.5 Spot-check of the classification on three parts (owner review, Message 7)

Each row below was re-read against the cited datasheet page on 2026-12-16 (text extracted with pypdfium2): LP3470 SNVS003G p.3 "Pin Functions"; LDL1117 DS12022 Rev 7 p.3 Table 1 ("The tab is connected to VOUT"); SN74LVC1T45 SCES515N p.2 "Pin Functions" (DBV). The KiCad symbol `Regulator_Linear:LD1117S33TR_SOT223` has the same numbering as the LDL1117 (1 GND, 2 VOUT, 3 VIN), and the footprint `SOT-223-3_TabPin2` ties the tab to pin 2 = VOUT. No row was misclassified.

**U_UVLO1, LP3470M5-3.08**

| Pin | Datasheet name | Net | Doc, page, table | Status | Category (why) |
|---|---|---|---|---|---|
| 1 | SRT | UVLO_SRT | DS-07 SNVS003G p.3 Pin Functions | PASS | — (pin number and function read from the cited table) |
| 2 | GND | GND | DS-07 SNVS003G p.3 Pin Functions | PASS | — (pin number and function read from the cited table) |
| 3 | VCC1 | VIN_SYS | DS-07 SNVS003G p.3 Pin Functions | PASS | — (pin number and function read from the cited table) |
| 4 | VCC | VIN_SYS | DS-07 SNVS003G p.3 Pin Functions | PASS | — (pin number and function read from the cited table) |
| 5 | Reset | BOOST_EN | DS-07 SNVS003G p.3, 4, 6 Pin Functions; 6.5; 7.3.3 | PASS | — (pin number and function read from the cited table) |

**U_LDO_RF1, LDL1117S33R**

| Pin | Datasheet name | Net | Doc, page, table | Status | Category (why) |
|---|---|---|---|---|---|
| 1 | GND | GND | DS-03 DS12022 Rev 7 p.3 Table 1 | PASS | — (pin number and function read from the cited table) |
| 2 | VOUT | 3V3_RF | DS-03 DS12022 Rev 7 p.3 Table 1 + note | PASS WITH CONDITIONS | layout-dependent |
| 3 | VIN | 5V0_RFLDO | DS-03 DS12022 Rev 7 p.3 Table 1 | PASS | — (pin number and function read from the cited table) |

**U_LD1, SN74LVC1T45DBVR**

| Pin | Datasheet name | Net | Doc, page, table | Status | Category (why) |
|---|---|---|---|---|---|
| 1 | VCCA | 3V3_LOGIC | DS-10 SCES515N p.2 Table 4-1 (DBV) | PASS | — (pin number and function read from the cited table) |
| 2 | GND | GND | DS-10 SCES515N p.2 Table 4-1 (DBV) | PASS | — (pin number and function read from the cited table) |
| 3 | A | LD | DS-10 SCES515N p.2 Table 4-1 (DBV) | PASS | — (pin number and function read from the cited table) |
| 4 | B | LD_5V | DS-10 SCES515N p.2 Table 4-1 (DBV) | PASS | — (pin number and function read from the cited table) |
| 5 | DIR | 3V3_LOGIC | DS-10 SCES515N p.2 Table 4-1 (DBV) | PASS | — (pin number and function read from the cited table) |
| 6 | VCCB | 5V0 | DS-10 SCES515N p.2 Table 4-1 (DBV) | PASS | — (pin number and function read from the cited table) |

### 7.6 Breakdown of the conditional rows (owner review, Message 5)

The S0.2 report listed 82 PASS WITH CONDITIONS rows. After the owner's correction, 58 of them were rows whose pin number was not confirmed from an exact MPN/package document. They became BLOCKED (AO3401 6, SS-23-832C 8, Nano 28, 1N4148W 16). Two moved to PASS in the reclassification (commit 014f356), and 22 remain conditional. In S0.3 the two Nano power rows (pins 27 and 30), which were PASS, are also pending, because every Nano row is conditional on RK-34. The 22 conditional rows:

| Category | Rows | Pins (ref.pin name) |
|---|---|---|
| datasheet ambiguity / value not stated | 10 | U_PLL1.5 SW; U_PLL1.6 VP; U_PLL1.10 AVDD; U_PLL1.16 VVCO; U_PLL1.17 VVCO; U_PLL1.19 TEMP; U_PLL1.23 VCOM; U_PLL1.24 VREF; U_PLL1.28 DVDD; U_PLL1.32 SDVDD |
| design choice beyond datasheet | 3 | U_PLL1.14 RFOUTB+; U_PLL1.15 RFOUTB-; U_LVL1.19 OE (active low) |
| layout-dependent | 6 | U_PLL1.33 EP; U_LDO_RF1.2 VOUT; U_LDO_LOGIC1.2 VIN (and tab); U_LDO_PA1.2 VIN (and tab); J_ANT1.1 centre contact; J_ANT1.2 body / ground legs |
| measurement-dependent | 3 | U_PLL1.12 RFOUTA+; U_PLL1.29 REFIN; Y_REF1.3 OUT |

## 8. Values and parts that are PROPOSED or TBD

Every part carries `Status`, `MPN`, `ES_PN`, `Manufacturer` and `Note` fields in the schematic. **Every value is PROPOSED.**

**Status TBD (S0.3): 3 references remain**: BH1 and F1 (DNP, DR-005) and A_MCU1 (RK-34). The earlier 46 were closed on 2026-12-16 with dated ES lookups (`bom/es_lookup_2026-12-16.json`, `tools/es_lookup.py`); see `bom/bom_from_schematic.md`. The table below is the S0.2 list, kept for history.

| Reference(s) | Value / item | Why TBD |
|---|---|---|
| BH1 | Protected 18650 (holder AD18650, ES 1749-0002-1) | **BLOCKED:** a protected cell or a verified protection IC must be sourced (owner ruling) |
| J_BENCH1 | Keyed 2-pin bench connector | Part OPEN |
| F1 | 1 A fast fuse + holder | Not searched on ES |
| L_BOOST1 | 4.7 µH (DS20005253A §5.6) | Part and footprint TBD; needs ≥ 1.8 A saturation current |
| C_BIN1, C_BOUT1, C_BOUT3, C_RFI1, C_RFO1 | 10 µF X5R/X7R | The CL21A106KAYNNNE had 0 stock at ES |
| FB1 | BLM18PG121SN1D | ES availability not checked |
| A_MCU1 | Nano V3 (ES B0003) | Variant OPEN, RK-34 |
| JP_5V1, JP_ARM1 | Header + shunt | ES P/N TBD |
| D_LED1 | Green 0603 LED | ES P/N TBD |
| 15 × 10 kΩ | R_PD_* (10), R_QREV1/2, R_PDBRF1, R_REF1, R_EN1 | 10 kΩ 0603 1 % is not in `bom.csv`: ES check item |
| R_SET1 | 5.1 kΩ 1 % | ES check item |
| C_PLL12 … C_PLL62 | 10 pF C0G | ES check item |
| R_RFPU1–4, R_RFT2–4 | 51 Ω 1 % | ES check item |
| R_PAD1–3 | 249 / 20.5 / 249 Ω | π pad is select-on-test |

**PROPOSED values with no datasheet value behind them:**
- ADF4351 decoupling: 6 × (100 nF + 10 pF), and 100 nF on TEMP, VCOM and VREF.
- TCXO bypass: 100 nF.
- Logic IC bypass: 100 nF.
- MCP1702 capacitors: 1 µF each, inside the 1–22 µF range (DS22008E p. 1).
- Pull-downs: 10 kΩ.
- LED resistor: 1 kΩ.

**Values with a datasheet basis:**
- LP3470 SRT 100 nF → tRP = 200 ms (SNVS003G §7.3.1).
- R_EN1 10 kΩ (0.68–68 kΩ allowed).
- MCP1642B L and C values (DS20005253A §5.4–5.6).
- LDL1117 C_OUT 10 µF (DS12022 §6.2; 4.7 µF suggested).
- Loop filter ES-B, BPF-ES, LPF-C7, switch/driver/PA P0.2 values, damping branch: all from approved reports.

## 9. Pin assignments still carrying conditions

BLOCKED rows are listed in §7.4. These carry conditions:

| Ref | Condition |
|---|---|
| A_MCU1 | Owner-confirmed (Message 12): conditional on RK-34 (genuine A000005 vs ES clone) NANO-F1 closed by ECR-010; NANO-N1 (USB and board 5V together). |
| Q_REV1, Q_REV2; 1N4148W × 8 | Owner-confirmed (Message 12): incoming inspection TP-IN IN-1 (AO3401 body diode D→S) and IN-2 (1N4148W band = cathode) for each lot; SOD-123F land pattern by IPC-7351 at G7. |
| J_ANT1 | The footprint must follow the drawing's "Recommended P.C.B Layout" (G7). |
| U_LVL1 pin 19 | OE is tied low, which deviates from TI's "OE pull-up for Hi-Z at power-up". It is justified by the pull-downs and Ioff. |
| U_PLL1 | Decoupling values are not stated in the datasheet; RFOUTB termination is a design choice; the REFin network is not electrically verified. |
| LDO tabs | LDL1117 tab = VOUT; MCP1702 tab = VIN (layout, G7). |

## 10. Open issues

| # | Issue | Owner |
|---|---|---|
| 1 | Protected 18650 or a verified protection IC: sourcing BLOCKED (owner ruling, PWR-1). | Owner |
| 2 | The TCXO → REFin network is PROPOSED and not verified: load about 9.1 kΩ, about 10 pF plus parasitics against 11 pF, 0.1 V p-p margin. Measure at bring-up. | PLL owner |
| 3 | Measure the RF1 level. Fig. 37 is the condition for the datasheet output levels (p. 14). The π pad is select-on-test. | RF owner |
| 4 | No datasheet values for the ADF4351 decoupling and TEMP/VCOM/VREF capacitors. Check against the EVAL-ADF4351 schematic. | PLL owner |
| 5 | **LP3470 hysteresis is 35 mV typ**, not 3.0/3.3 V, so restart cycling near UVLO is possible. Consider external hysteresis or another supervisor. UVLO senses VIN_SYS (PTC/FET drop ≤ 0.29 V). | Power owner |
| 6 | Damping capacitor DC-bias derating at 5 V; R_DAMP1 stock is only 40. Re-run `simulation/power`. | Power owner |
| 7 | **CLOSED (2026-12-16):** TBD lines resolved from ES (dated lookups). Value changes: RFOUT terminations 51 → 49.9 Ω (closer to the DS-01 50 Ω); π pad nominal 220/20/220 Ω (select-on-test, 3.69 dB, S11 −32 dB CALCULATED); boost inductor Murata LQH44PN4R7MPRL (2050/1900 mA, DS-25) with a project footprint; bench input DINKLE ED350V-02P screw terminal (keyed XH not stocked; DS-26) with a project footprint. Authoritative BOM: `bom/bom_from_schematic.md`. | BOM owner |
| 8 | Footprints that are placeholders or unchecked: AD18650 holder, **SS-23-832C (custom 2 × 4 needed)**, 7087-SJ7501 (custom per drawing), fuse holder, RXEF075, boost inductor. | Layout (G7) |
| 9 | No PA bypass option for the "PA not fitted" build (A-03). | RF owner / TA |
| 10 | ICD changes to propose: the `_3V3`/`_5V` nets, `RF4P`, MUXOUT buffer, JP_5V1, PDBRF pull-up, PA LDO = MCP1702, and **KEY_GATE = hard key-off clamp (D_KG1)**. | Main agent (ECR) |
| 11 | Layout notes: LDL1117 tab = VOUT; **MCP1702 tab = VIN**; ADF4351 EP vias; TCXO ≤ 5 mm from REFin; ground via pair per shunt RF part; LPF last. | Layout (G7) |
| 12 | Hardware check of the KEY_GATE clamp: scope V_CTL and the RF envelope with KEY_GATE forced low during key-down (add to TP-FW / fault injection). | Test owner |
| 13 | **S1-F1: FIXED.** Project footprint `cw_tx:SS-23-832C` (`hardware/cw_tx/footprints.py`, DS-16: pitch 6.5 mm, rows 8.2 mm, terminals 3 × 0.5 mm). `test_s1_footprint_switch_positions` checks BENCH = {VIN_BENCH_P, VIN_SYS}, OFF = {VIN_SYS}, BATT = {VIN_SYS, VBAT_PROT}; `test_placeholder_footprint_would_fail` shows the old placeholder tied all three together in every position. Still open: continuity test of a sample. | Layout (G7) / Test owner |
| 14 | **NANO-F1: CLOSED by ECR-010.** Unused MCU inputs PD6, PB4 (MISO), PC1–PC5 now have internal pull-ups (DS-21 p.88); SS (PB2) is an output before SPI master mode (DS-21 §19.3.2 p.174). Host test `firmware/tests/test_firmware_pin_init.py`. | Firmware |
| 15 | **NANO-N1:** USB and board power never together. **Programming procedure (TP-0): bench off, JP_5V1 removed** (PWR-5), so USB powers only the Nano. | Test owner |
| 16 | **DR-005:** battery-path parts are DNP (Configuration A). Battery operation stays BLOCKED by RK-20 / G6-B1 / G6-B2 until the owner reverses DR-005. | Owner |
| 17 | **Incoming inspection (owner Message 11 item 2):** AO3401 and 1N4148W pin numbering rests on the JEDEC SOT-23 convention and the band marking; condition = DMM diode test of each lot before placement (`test/procedures/TP-IN_incoming_inspection.md` IN-1, IN-2). S1 contact sequence: IN-3. | Test owner |
| 18 | **SOD-123F land pattern:** Diotec gives no land pattern; compute it with IPC-7351 from DS-05 p.2 (body 2.7 × 1.6, length 3.8 +0.2/−0.4, lead 0.6 mm) and compare with `Diode_SMD:D_SOD-123F` before routing. | Layout (G7) |
| 19 | **NANO-N2:** budget in `reports/usb_programming_state_budget.md`: JP_5V1 removed = Nano only, about 60 mA; JP_5V1 forgotten = about 297 mA worst case, 28 % below the Nano F1 PTC hold current at 40 °C (Bourns MF-FSMF050X, DS-24 p.2), 5V0 down to about 4.0 V. Excluded by procedure. RF safety: mandatory 50 Ω load rule (TP-0) and firmware safe-start (ECR-011). | Test owner / Firmware |
| 20 | **PWR-B1:** the ADF4351 output dividers draw 6 mA per divide-by-2 stage (DS-01 Table 1 p.3): +24 mA for ÷16 on 3V3_RF. The earlier power budget (112/133 mA) omitted it. Feed into WO-C1 / power corners and R-12 runtime. | Power owner |

## 11. G6 checklist (Master Brief V2.1.8, "Before schematic freeze")

| Item | Status | Evidence / what is missing |
|---|---|---|
| Exact MPN or explicit TBD | **PASS WITH CONDITIONS** | Tests `test_bom_parts_have_mpn_or_tbd`, `test_bom_generated_and_es_only` (ES-only audit PASS). Remaining TBD: BH1/F1 (DNP, DR-005), A_MCU1 (RK-34). |
| Every pin matches the datasheet pinout and package drawing | **PASS WITH CONDITIONS** (S1 by DR-010) | §7.4: 80 PASS, 82 PASS WITH CONDITIONS, 0 BLOCKED (2026-12-17). The 52 AO3401/1N4148W/Nano rows are owner-confirmed (conditions TP-IN, RK-34); 8 rows (S1) need a continuity test of a sample (S1-F1 footprint fixed). Footprints compared with drawings so far: SOT-23 (AO3401), SOD-123F (1N4148W), Nano, SS-23-832C. |
| Power pins, exposed pads, thermal pads and NC pins reviewed | **PASS WITH CONDITIONS** | ADF4351 EP to GND; LDL1117 tab = VOUT; MCP1702 tab = VIN; LP3470 VCC1 tied to VCC; all NC pins flagged. Decoupling values PROPOSED. |
| Logic voltage compatibility | **PASS** | Nano 5 V → '245 (VI ≤ 5.5 V, V_IH 2 V at 3.3 V; SCAS218X p. 5) → ADF4351 (V_INH 1.5 V). LD/MUXOUT 3.3 V → 1T45 (VCCA 3.3 V / VCCB 5 V) → Nano. MCP1642B EN driven within V_IH/V_IL (§7.2a). |
| Reset and boot states safe | **PASS WITH CONDITIONS** | Pull-downs on CE/LE (both sides), KEY_GATE, ENV_PWM, LD_5V, MUXOUT_5V. **KEY_GATE now forces key-off in hardware (SIMULATED).** Hardware scope check NOT RUN. |
| RF signal path and 50 Ω reference planes documented | **PASS WITH CONDITIONS** | RF1–RF5; J_ANT1 = R-06 plane; 1 nF DC blocks. No RF test launches. |
| BPF, PA study, RF switch and final LPF accounted for | **PASS** | `test_rf_chain_order`. Whether the PA is fitted is TBD (A-03). |
| Test points and measurement access | **PASS WITH CONDITIONS** | 31 test pads plus the JP_5V1 current link |
| Protection, battery and connector polarity | **BLOCKED** (battery) / evaluated under DR-005 (bench only) | DR-005: Configuration A provisional, battery parts DNP; battery operation BLOCKED by RK-20 / G6-B1 / G6-B2. Bench path: reverse FET Q_REV1 (pending pin confirmation); S1 footprint fixed (S1-F1), DS-16 accepted (DR-010), continuity test TP-IN IN-3 open. Bench input: Q_REV1 ratings PASS for 3.0–4.2 V (DR-011); overvoltage protection evaluated, owner decision Q-C1 (reports/bench_overvoltage_evaluation.md). The UVLO hysteresis issue is open. |
| ERC | **PASS** | 0 errors, 4 documented warnings |
| Netlist ↔ spec / BOM | **PASS** (spec) / OPEN (BOM) | §6 |
| R-10 prohibited modules | **PASS** | Single MCU, no RF module |

**Verdict: G6 = NOT PASSED.** Remaining blockers:
- protected-cell sourcing;
- TBD parts in the power and PLL blocks;
- footprint and drawing checks (G7 inputs);
- owner approval.

Pin-level verification is a blocker only for S1 until its contact sequence is confirmed by a continuity test (TP-IN IN-3). **Do not start the PCB layout.**

## Addendum 2026-12-16: ECR-012 (LPF-C7 → LPF-C7E)

| Check | Result | Evidence |
|---|---|---|
| Parts changed | C_LPF1/C_LPF7 18 → 27 pF (Walsin 0603N270J500CT, ES 0328-0173-7); L_LPF4 56 → 33 nH (Murata LQW18AN33NJ10D, ES 0160-1065-3, already used in the BPF); new C_LPF4 9.0 pF across L_LPF4 (Yageo CC0603CRNPO9BN9R0, ES 0151-0855-6) | `hardware/cw_tx/netlist_spec.py`; `tools/es_lookup.py` 2026-12-16 |
| Pin mapping | Two-terminal 0603 C/L, non-polarised: no pin-order risk; same 0603 footprints as the existing LPF parts | netlist_spec `two()` |
| Netlist vs spec | PASS (C_LPF4 between LPF_N2 and LPF_N3, parallel to L_LPF4) | `py hardware/cw_tx/check_netlist.py` |
| Critical nets | 20/20 PASS (RF5 / J_ANT1 unchanged) | `review/critical_nets.md` |
| ERC | 0 errors, 4 pin_to_pin warnings (unchanged) | `review/erc_report.json` |
| BOM | 67 lines, ES-only PASS | `bom/bom_from_schematic.md` |
| RF performance | RK-31 PASS WITH CONDITIONS (SIMULATED) | `reports/rk31_real_model_rerun.md` |

G6 status of the LPF block: **PASS WITH CONDITIONS** (simulation only; confirm with TP-1A step 5 Appendix B sweep while keying).

## Addendum 2026-12-17: ECR-016 bench overvoltage cut-off (owner Q-C1)

| Item | Result |
|---|---|
| Parts added | Q_OV1 AO3401; U_OV1 Diotec MMTL431A (ES 1998-0162-8); Q_OVD1 MMBT3906LT1G (ES 0235-0223-4); D_GREV1, D_GOV1 BZX84B10 (ES 1998-0157-5); R_GOV1 100k, R_OVH1 220k, R_OVT1/R_OVB1 10k, R_OVK1 2.2k, R_OVBE1 1k, C_GOV1 100 nF. All ES (dated lookups 2026-12-17) |
| Pin evidence | MMTL431A R(1) K(2) A(3): DS-34 p.1. This differs from the KiCad TL431DBZ symbol (K=1, REF=2), so the project symbol `cw_tx:MMTL431A` is used. BZX84B10 A(1)/NC(2)/K(3): DS-35 p.1. MMBT3906 B(1) E(2) C(3): DS-36 p.1. AO3401 as Q_REV1 (owner-confirmed, TP-IN IN-1) |
| Checks | ERC 0 errors (4 documented warnings, unchanged); netlist = spec PASS; critical nets 21/21, incl. the new "Bench OVP cut-off" check; pin matrix 92 PASS / 85 PASS WITH CONDITIONS / 0 BLOCKED |
| Simulation | `simulation/power/run_bench_ovp.py`: trip 4.95–5.25 V worst case, hot-plug 5.5–12 V → VIN_SYS ≤ 1 mV, \|Vgs\| ≤ 9.92 V, reverse −12 V safe. Protected range −12 … +12 V |
| G6 status of the bench-protection block | **PASS WITH CONDITIONS**: SIMULATED with ASSUMED FET, PNP and zener models; bench check TP-0 step 0a |

## Addendum 2026-12-17: G6-B4 recorded (DR-015)

G6 = **PASS WITH CONDITIONS** for Configuration A. The owner gave conditional approval in Messages 20/21; the
conditions and the Message 24 checks were verified and recorded as DR-015. Bench range 3.8–4.2 V (setpoint 4.0 V).
TP-0 primary check: key-down J_BENCH1 voltage ≥ 3.73 / 3.90 / 4.07 V. Conditions carried to G7 are listed in DR-015.
