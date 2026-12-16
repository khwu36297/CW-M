# G6 Design Review Report — schematic freeze review

Project: CubeSat CW transmitter (146.850 MHz). Date 2026-12-16. Parameters P0.8; schematic revision S0.2 (`hardware/cw_tx/`).

**Review basis:**
- owner criteria in [`reports/commit_criteria.md`](commit_criteria.md);
- Master Brief V2.1.8, "Before schematic freeze".

Evidence references are given per item. The detailed per-pin table (162 IC pin rows) is in [`schematic_review_G6.md`](schematic_review_G6.md).

## Verdict

**G6 is NOT PASSED. Schematic freeze is not granted.** The schematic is electrically consistent and every IC pin is checked against its datasheet. Freeze is blocked by:
- **B1:** Li-ion cell protection sourcing;
- **B2:** the UVLO hysteresis;
- **B3:** BOM reconciliation of the TBD references;
- **B4:** owner approval.

**PCB layout, fabrication files and purchasing remain prohibited** until the owner approves after these are resolved.

| Result | Count |
|---|---|
| PASS | 9 |
| PASS WITH CONDITIONS | 11 |
| BLOCKED | 4 |

## 1. Owner commit criteria

| # | Criterion | Result | Evidence |
|---|---|---|---|
| C1 | Datasheet verification of every IC | **PASS WITH CONDITIONS** | Datasheets read and archived (`research/datasheets/`, hashes in the notes): ADF4351 Rev. B; MCP1642B DS20005253A; LDL1117 DS12022 Rev 7; MCP1702 DS22008E; LP3470 SNVS003G; SN74LVC245A SCAS218X; SN74LVC1T45 SCES515N; AO3401 Rev 6.1; MMBT2222A Rev 13; 2SC3355 QW-R201-036.H; 1N4148W 2026-06-12; Epson TG2520SMN ver.2.0; Murata LQW18AN JELF243A. **Conditions:** the Nano connector numbering comes from the KiCad symbol, because the Arduino tables are inconsistent; the 1N4148W cathode band needs checking against the SOD-123F drawing |
| C2 | ADF4351 registers match the datasheet | **PASS** | All R0–R5 field positions, ÷16 = 100, CP code 0111 = 2.50 mA and R5 DB20:19 = 11 confirmed against the Rev. B register-map figures (`research/datasheet_notes_batch2.md`). Image: R5 0x00580005, R4 0x00C8243C, R3 0x000004B3, R2 0x19004E42, R1 0x000080A1, R0 0x00490088 |
| C3 | ERC clean or warnings explained | **PASS** | `kicad-cli sch erc`: **0 errors, 4 warnings**. All four are the unused 74LVC245 A5–A8 inputs tied to GND, which is intentional (`hardware/cw_tx/review/erc_report.json`) |
| C4 | Netlist vs spec, and pin-to-pin vs the datasheets | **PASS WITH CONDITIONS** | Exported netlist = spec: 95/95 nets, 216/216 components, 487 nodes, 24 NC, 0 errors (`review/netlist_check.json`). Pin table: **80 PASS, 82 PASS WITH CONDITIONS, 0 BLOCKED**. The ADF4351 (32 pins + EP) and LP3470 were also re-checked independently by the main agent against Table 5 (pp. 7–8) and SNVS003G p. 3 |
| C5 | Simulations use real values in place of key assumptions | **PASS WITH CONDITIONS** | Real values now used: ADF4351 Kvco (ADIsimPLL), TCXO noise (Epson chart), inductor Q (Murata S2P), LDL1117 PSRR and MCP1642B fsw and soft-start. **Still assumed:** 2SC3355 small- and large-signal model (no S-parameters or SPICE model published), the 1N4148 SPICE card (generic TI card; Diotec gives trr < 4 ns and Cj 2 pF but no model), VCO pushing, and boost ripple amplitude (no datasheet figure) |
| C6 | BOM and ES status updated | **PASS WITH CONDITIONS** | `bom/bom.csv` has 49 rows with ES P/Ns. **Condition (also B3):** 46 schematic references are still TBD (10 kΩ, 51 Ω, 10 pF, 10 µF, 100 kΩ, 5.1 kΩ, connectors, fuse, inductor, ferrite bead, LED, π-pad), and the schematic BOM is not yet reconciled into `bom.csv` |
| C7 | Regression passes | **PASS** | `tools/run_regression.py` covers calculations, firmware headers, 4 simulations, PLL comparison and schematic tests; see the run recorded with this report |
| C8 | Limitations reported | **PASS** | §3 below and each design report |

## 2. Schematic-freeze checklist (Master Brief V2.1.8)

| Item | Result | Notes and evidence |
|---|---|---|
| Exact MPN or explicit TBD | PASS WITH CONDITIONS | Rule followed; 46 TBD remain (B3) |
| Symbol pins = datasheet | PASS WITH CONDITIONS | 0 BLOCKED. Two real errors were found and fixed: the **LP3470 pinout** (an assumed pinout replaced by SNVS003G p. 3) and the **SS-23-832C** (2P3T, not SP3T) |
| Power, EP, NC pins | PASS | ADF4351 EP → GND (Rev. B pin table); LDL1117 tab = VOUT and MCP1702 tab = VIN are noted for layout |
| Logic-level compatibility | PASS | 5 V → 3.3 V through SN74LVC245A (5 V-tolerant inputs per SCAS218X); LD and MUXOUT 3.3 → 5 V through SN74LVC1T45; ADF4351 VINH 1.5 V |
| Safe reset and boot states | PASS WITH CONDITIONS | 10 kΩ pull-downs on CE, LE, CLK, DATA, KEY_GATE and ENV_PWM; PDBRF pulled up with RF muted by the R4/MTLD + CE design; KEY_GATE now forces key-off in hardware (ngspice: V_CTL 0.659 V, series diode current ≈ 0). **Condition:** scope check at power-up |
| RF path and 50 Ω reference planes | PASS WITH CONDITIONS | ADF4351 Fig. 37 resistive output: 51 Ω to VVCO and 1 nF C0G block; complementary and B outputs terminated. **Condition:** measure the RF1 level; the select-on-test pad absorbs any difference |
| BPF, PA, RF switch, LPF present | PASS | BPF-ES, PA (2SC3355), double-π switch with driver and KEY_GATE clamp, LPF-C7 |
| TCXO → REFin | PASS WITH CONDITIONS | 10 kΩ ∥ REFIN 100 kΩ = 9.09 kΩ, within the 9–11 kΩ test load; level ≥ 0.8 V p-p against ≥ 0.7 V p-p ([`tcxo_refin_interface.md`](tcxo_refin_interface.md)). Conditions: layout ≤ 1 pF at the node, and measure at bring-up |
| Test points | PASS | 31 test pads on rails and key signals |
| Protection and battery | **BLOCKED (B1, B2)** | See §3 |
| Connector polarity | PASS WITH CONDITIONS | The SS-23-832C bridging order and pin numbering were inferred from the drawing, so verify by continuity before fitting |
| No modules; single MCU (R-10) | PASS | ADF4351 is a bare IC (ECR-002); one Nano |
| Footprints | PASS WITH CONDITIONS (G7 input) | Placeholders: SMA, selector, battery holder, fuse holder, PTC, boost inductor. Custom footprints from the drawings are needed before layout |

## 3. BLOCKED items (owner action required)

| ID | Item | Why it blocks | Resolution |
|---|---|---|---|
| **B1** | Li-ion cell protection (RK-20) | Owner ruling: UVLO + PTC + fuse is not full protection, and ES has no protected 18650 or protection IC | Source a protected 18650, or a protection IC verified for overcharge, overdischarge, overcurrent and short circuit (procurement exception needed) |
| **B2** | UVLO hysteresis | LP3470 hysteresis is **35 mV typical** (15–65 mV, SNVS003G p. 5), so the 3.0 V / 3.3 V target is not met and the boost may cycle on/off near the threshold | Add external hysteresis (resistor feedback around the reset), or choose another ES-stocked supervisor or comparator. This needs design work and approval |
| **B3** | BOM reconciliation | 46 schematic references are TBD; `bom.csv` is not yet generated from the schematic | Run the ES check for the listed values, then generate the BOM from `netlist_spec.py` |
| **B4** | Owner approval of G6 | Required by the owner's rules | After B1–B3 |

## 4. Open conditions carried to G7 and bring-up

- ADF4351 decoupling values: the datasheet gives none, so 100 nF + 10 pF is PROPOSED. Compare with the EVAL-ADF4351 schematic if obtained.
- Damping resistor KRL2012E: only 40 pcs at ES. A 0.22 Ω fallback is available. 47 µF DC-bias derating is not checked.
- Nano board choice: the ES 328PB board is out of stock and not assumed compatible (RK-34).
- Envelope LUT is uncalibrated (RK-23), and the firmware warns at build time.
- Ramp-H2 margin is only 3.5 dB (RK-31).
- Choke SRF is near 2f0 (RK-32).
- Reference spurs are not modelled (RK-29).
- Appendix C is TBS, so R-09 is BLOCKED.
- The PLL board LFCSP fabrication route needs an owner decision.
