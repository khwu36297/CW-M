# Work-order schematic checks WO-B6 and WO-B9 to WO-B17 (Phase B)

Date: 2026-12-16. Branch `wip/design-freeze`. Each item quotes the work-order requirement (`reports/work_order.md` Message 2, section B), the evidence, and a status from the allowed vocabulary. "CN-n" refers to row n of `hardware/cw_tx/review/critical_nets.md` (`py hardware/cw_tx/critical_nets.py`, evaluated on the KiCad-exported netlist; 20/20 PASS, in the regression suite). Configuration A (DR-005, battery path DNP) is the build under review; battery-only items are marked separately.

| Item | Requirement (short) | Evidence | Status |
|---|---|---|---|
| **WO-B6** | Unused complementary/AUX outputs terminated, none floating; unused AUX disabled in registers | CN-9: RFOUTA−, RFOUTB+ and RFOUTB− each have a 51 Ω pull-up to 3V3_RF, a 1 nF DC block and a 51 Ω load, as DS-01 p.14 requires ("The unused complementary output must be terminated with a similar circuit"). R4 = 0x00C8243C: AUX enable DB8 = 0, AUX select DB9 = 0 (`reports/register_audit.md` rows R4 DB8/DB9, DS-01 Fig. 28 p.18) | **PASS** |
| **WO-B9** | EP, VCOM, VREF, VTUNE, TEMP, SW, RSET, all supply pins and decoupling per the datasheet | CN-1 (all six supply pins on one 3V3_RF from the RF LDO, DS-01 Table 1 p.3 "must equal AVDD"); CN-2 (EP and all grounds, DS-01 p.8); CN-5 VTUNE; CN-6 RSET 5.1 kΩ (ICP = 25.5/RSET, DS-01 p.7); CN-7 VCOM/VREF/TEMP decoupled to GND; SW (pin 5) no-connect (fast-lock unused). Decoupling values: DS-01 gives none, so 100 nF + 10 pF are PROPOSED; placement and EP via array are layout items | **PASS WITH CONDITIONS**: decoupling values PROPOSED (pin matrix "datasheet ambiguity", 10 rows); placement and EP vias at G7 |
| **WO-B10** | LP3470 reset output type; pull-up to a rail that exists before the boost; threshold option vs Li-ion cutoff; hysteresis | CN-16: Reset is open-drain, active low (DS-07 SNVS003G p.3 pin 5); 10 kΩ pull-up to VIN_SYS, which exists before the boost runs, within the 0.68–68 kΩ range (§6.5, §7.3.3). Threshold 3.08 V ±1 % (-3.08 suffix). Hysteresis 35 mV typ (15–65 mV, p.5) is too small for a cell with internal resistance (G6-B2) | Configuration A (bench supply, low source impedance): **PASS WITH CONDITIONS** (WO-C1 to confirm no cycling with the bench lead resistance). Battery path: **BLOCKED** (G6-B2) |
| **WO-B11** | MCP1642B "B" variant: behaviour with EN low and effect on UVLO intent | DS-02 DS20005253A §4.1.1 p.13: the B variant has a true output disconnect: with EN low the P-channel switch is off and its bulk diode is removed, so 5V0 is isolated from VIN_SYS and the UVLO really turns the 5 V loads off. (The D variant would bypass VIN to VOUT and defeat the UVLO.) | **PASS** |
| **WO-B12** | The bench supply can never back-feed the cell in any switch position or transition | Configuration A: battery path DNP (BH1, F1, F2, Q_REV2, R_QREV2), so there is no cell to back-feed. S1 footprint fixed and checked per position (S1-F1, `test_s1_footprint_switch_positions`): BENCH and BATT are never connected. Break-before-make is not stated (DS-16); the diode-OR is deferred (DR-007) | Configuration A: **NOT APPLICABLE** (single source). Battery path: **BLOCKED** (RK-20; G6-B2 must be fixed before any diode-OR, DR-007) |
| **WO-B13** | AO3401 orientation (drain to source input, source to load, gate to GND via resistor) and VGS at maximum input | CN-19: Q_REV1 D = VIN_BENCH, S = VIN_BENCH_P, G = QREV1_G with 10 kΩ to GND. Maximum input 5.5 V (MCP1642B VIN limit, TP-0) gives VGS = −5.5 V, inside ±12 V (DS-11 Rev 6.1 p.1). Pinout owner-confirmed (pin matrix, Message 12) | **PASS WITH CONDITIONS**: incoming inspection TP-IN IN-1 |
| **WO-B14** | RK-30 damping: 0.15 Ω in series with 47 µF as a branch in parallel with the rail, not in the main path; part ratings and ES stock | CN-18: C_DAMP1 47 µF → DAMP_MID → R_DAMP1 0.15 Ω → GND, a two-node branch; FB1 → 5V0_RFLDO → LDO input is the main path. Parts: Murata GRM32ER61C476ME15L (ES 0160-0237-1), Susumu KRL2012E-C-R150-F-T5 (ES 0842-0054-7, **40 in stock**). The X5R capacitance loss at 5 V DC bias is not yet modelled | **PASS WITH CONDITIONS**: re-run `simulation/power` with the DC-bias-derated 47 µF (WO-C power corners); stock of R_DAMP1 to confirm before purchase |
| **WO-B15** | KEY_GATE cuts RF in hardware; during reset/bootloader pins are hi-Z, so pull resistors give a safe default; document the reset state of every control net | Table below. CN-10/11/14/15: pull-downs on CE (both sides), LE (both sides), CLK/DATA inputs, KEY_GATE, ENV_PWM, LD_5V, MUXOUT_5V; D_KG1 clamp. Firmware: `.init3` sets the safe state before `main()` (`test_firmware_pin_init.py`) and RF safe-start (ECR-011, `test_firmware_safe_start.py`) | **PASS WITH CONDITIONS**: scope check TP-0 step 5 NOT RUN |
| **WO-B16** | Key-off leakage target −50 dBc using at least two mechanisms; justify by simulation in Phase C | Mechanisms: (1) diode switch OFF (series diodes reverse-biased by V_SH, shunts on); (2) KEY_GATE hardware clamp forcing the switch OFF; (3) ADF4351 RF output disabled (R4 DB5 = 0) outside transmission and in SAFE TEST; (4) CE low = PLL powered down in reset/fault. SIMULATED key-off −60.0 dBc nominal, −57.0 dBc worst (`reports/switch_pa_es_retune.md`) | **PASS WITH CONDITIONS**: real-model re-run in WO-C8 (Cj sweep) |
| **WO-B17** | 3.3 V → 5 V MCU inputs via SN74LVC1T45 (VIH = 0.6 VCC = 3.0 V); VCCA/VCCB/DIR; 5 V → 3.3 V via LVC245 at 3.3 V; Ioff when 3.3 V is off | CN-12/13: LD and MUXOUT through SN74LVC1T45 with VCCA = 3V3_LOGIC, VCCB = 5V0, DIR = VCCA (A → B) (DS-10 SCES515N p.2); ATmega VIH 0.6 VCC (DS-21 Table 30-1 p.322). CN-11: LVC245 VCC = 3V3_LOGIC; inputs accept 5.5 V and Ioff supports partial power-down and back-drive protection (DS-09 SCAS218X p.1, p.5 "VI 0 to 5.5 V", p.6 Ioff ±10 µA) | **PASS** |

## WO-B15: reset state of every control net (MCU pins hi-Z during reset and bootloader, DS-21 p.88)

| Net | Driver | Default during reset | Resulting RF state | Evidence |
|---|---|---|---|---|
| CE (5 V side and CE_3V3) | MCU D9 → LVC245 | 10 kΩ pull-downs on both sides → low | ADF4351 powered down, CP three-state (DS-01 Table 5 pin 4) | CN-10 |
| LE (both sides) | MCU D10 → LVC245 | pull-downs → low | no register latch | CN-11 |
| SPI_CLK / SPI_DATA | MCU D13 / D11 → LVC245 | translator inputs pulled down | no clocking | `reports/schematic_review_G6.md` §4 item 10 |
| KEY_GATE | MCU D4 | 10 kΩ pull-down → low; D_KG1 clamps V_CTL ≈ 0.65 V < V_ref 1.81 V | switch OFF (SIMULATED) | CN-14 |
| ENV_PWM | MCU D3 (OC2B) | pull-down → low | V_CTL ≈ 1.48 V < V_ref (CALCULATED) | CN-15 |
| LD_5V, MUXOUT_5V | LVC1T45 B outputs | pull-downs (outputs active once powered) | inputs only | CN-12/13 |
| LVC245 OE# | tied to GND | always enabled; outputs follow the pulled-down inputs; Ioff when 3V3_LOGIC is off | — | DS-09 p.1, p.6 |
| PDBRF | 10 kΩ pull-up to 3V3_RF | high = RF output stage not powered down by the pin; RF muted by R4 DB5, MTLD and CE instead | — | G6 review §4 item 11 |
| After reset | firmware `.init3` | outputs low, pull-ups on unused inputs (ECR-010); boots in SAFE TEST until RF_ARM open → fitted (ECR-011) | RF off | firmware tests |

## Summary

| Status | Items |
|---|---|
| PASS | WO-B6, WO-B11, WO-B17 |
| PASS WITH CONDITIONS | WO-B9, WO-B10 (Configuration A), WO-B13, WO-B14, WO-B15, WO-B16 |
| NOT APPLICABLE (Configuration A) | WO-B12 |
| BLOCKED (battery path only) | WO-B10 hysteresis (G6-B2), WO-B12 (RK-20) |
