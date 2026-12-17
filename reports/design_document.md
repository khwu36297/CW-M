# Group<no> — Design Document (draft D0.4)

**CubeSat RF Downlink Prototype: CW transmitter to the KNACKSAT-2 INSTED Ground Station**

Course: Space Environment / Space Communication, KMUTNB. Structure follows Design Instruction v1.0, s6.1. Draft dated 2026-12-16, parameters revision P0.8.

Submit as `Group<no>_DesignDocument.pdf`. The group number is OPEN (A-06).

> **Status of this draft.** Every numerical result is **CALCULATED** with Python scripts in this repository, which are re-run and archived by `tools/run_regression.py`. **Nothing is SIMULATED or MEASURED yet.**
> - Circuit and EM simulators and ADIsimPLL are not installed, so G5 is BLOCKED.
> - Appendix C ground-station data are [TBS].
>
> The **Prototype vs flight hardware** statement applies: this is an educational prototype, not space-qualified.

---

## 1. Introduction and objectives

**Goal:** design, build and test a CubeSat-style RF transmitter. It sends `DE INSTED HELLO K` in CW at 146.850000 MHz, and the INSTED ground station receives it on an RTL-SDR (USB mode, dial 146.849300 MHz → 700 Hz tone) and decodes it with its CW decoder.

**Verification:**
- conducted lab tests: Stage 1a (RF parameters) and Stage 1b (decode ≥ 9/10 through ≥ 60 dB);
- a supervised over-the-air test, Stage 2: decode ≥ 8/10 from the base of the GS mast.

**Constraints (course s2):**
- one MCU;
- no ready-made RF modules;
- the RF chain is the team's own design.

## 2. Requirement analysis (R-01 to R-12)

The full traceability is in [`requirements/requirements_matrix.csv`](../requirements/requirements_matrix.csv), which gives the exact text, page, interpretation, acceptance criterion, evidence and status for each requirement.

| ID | Interpretation and design response | Status |
|---|---|---|
| R-01 | The complete text is decoded with no manual correction. Firmware sends the exact golden sequence | OPEN |
| R-02 | 146.850 MHz ± 1 kHz = ± 6.81 ppm. Exact synthesis plan plus a ±0.5 ppm TCXO | OPEN |
| R-03 | 20 WPM default; ≤ 60 WPM enforced at compile time | OPEN |
| R-04 | CW on/off with ≈ 5 ms shaped edges. Raised-cosine envelope through the designed switch | OPEN; the definition needs the TA (A-14) |
| R-05 | International Morse with 1 / 3 / 1 / 3 / 7 unit timing | OPEN |
| R-06 | Fixed ≤ +10 dBm at J_ANT. +3 dBm setpoint, +8.3 dBm worst case | OPEN |
| R-07 | OBW99 ≤ 5 kHz. Shaped keying gives ~0.1 kHz in the ideal model | OPEN; the method needs the TA (A-15) |
| R-08 | Every harmonic and spurious emission ≤ −40 dBc (design target −46 dBc). BPF + LPF cascade | OPEN |
| R-09 | Positive margin at 500 m | **BLOCKED** (App. C TBS) |
| R-10 | One Nano; ADF4351 as a bare IC (module prohibited) | OPEN; design intent complies |
| R-11 | Antenna SWR ≤ 2.0 at 146.85 MHz | OPEN |
| R-12 | Runs from its own 18650 or a bench supply; report idle and TX current | OPEN |

## 3. System architecture

```
Nano ─SPI(5→3.3 V)→ ADF4351 + 32 MHz TCXO ─→ BPF ─→ π pad ─→ RF SWITCH ─→ PA ─→ LPF ─→ J_ANT ─→ dipole
   └─ D3 shaped envelope ───────────────────────────────┘
Power: 18650 / bench → protection → 5 V boost → 3.3 V RF LDO | 3.3 V logic LDO | 3.3 V PA LDO
```

Why each block is needed (course Appendix A "ASK or CW" idea, with the Appendix B checklist):

| Block | Why |
|---|---|
| ADF4351 + TCXO | Synthesises 146.85 MHz (VCO 2349.6 MHz ÷ 16). ±0.5 ppm reference for R-02. Allowed purchase (s5.1). |
| BPF (directly after the source, App. B.7) | Cleans the divider's square-wave harmonics before any nonlinear stage. |
| π pad (select on test) | Sets a fixed level (R-06) and keeps the diode switch in its linear region. |
| RF switch (designed, scored) | Gives CW keying with a ~5 ms envelope while the PLL stays locked, so no chirp and no re-lock transients. See the [keying trade study](keying_trade_study.md). |
| PA (designed, scored) | A low, resistor-set gain gives a defined output. Installation is subject to the TA (A-03). |
| LPF (final block, App. B.7) | Removes harmonics from the switch and the PA. |
| Dipole (designed, scored) | Linear polarisation, as the course specifies. |

The interfaces, pin map and power rails are in the [ICD](../requirements/interface_control_document.md).

## 4. Frequency plan, synthesizer settings, reference and tolerance budget

Detail: [`calculations/frequency_plan.py`](../calculations/frequency_plan.py), [`adf4351_registers.py`](../calculations/adf4351_registers.py) and the [loop-filter cross-check](pll_loop_filter_crosscheck.md).

**Synthesizer settings (CALCULATED):**

| Item | Value |
|---|---|
| Reference | Epson TG2520SMN 32 MHz ±0.5 ppm, the only TCXO listed on ES (ECR-003) |
| Reference path / PFD | RDIV2 = 1, R = 1 → f_PFD = 16 MHz with a 50 % duty reference (ECR-005, as ADIsimPLL configures it), within the 32 MHz frac-N limit |
| N | 146 + 17/20 = 146.85; 4/5 prescaler |
| VCO / output | VCO 2349.600000 MHz, ÷ 16 → **146.850000 MHz, 0 Hz arithmetic error** |
| USB tone check | 146.850000 − 146.849300 MHz = **700 Hz** ✓ |
| Registers | R5 0x00580005, R4 0x00C8243C, R3 0x000004B3, R2 0x19004E42, R1 0x000080A1, R0 0x00490088 |
| Write order / RF output | R5 → R0. RF is enabled only after lock; mute-till-lock (MTLD) is set |

**Spurs:**
- The integer-boundary spur sits at **±150 kHz**: 2.4 MHz at the VCO ÷ 16.
- Fractional spurs are spaced **50 kHz** apart at the output.
- The reference spur sits at ±1 MHz at the output (16 MHz ÷ 16).
- All of these are in the spurious domain (beyond ±12.5 kHz). Their levels are OPEN until ADIsimPLL is run and the hardware is measured.

**Loop filter (updated 2026-12-16, ADIsimPLL V5.90):**
- ADIsimPLL design at I_CP 2.5 mA, Kvco 30.46 MHz/V (tool model), 20 kHz / 60°.
- Built from ES-stocked parts (ECR-007): C1 4.4 nF (2 × 2.2 nF NP0), C2 147 nF (100 nF PEN film ‖ 47 nF C0G), C3 680 pF C0G, R2 232 Ω, R3 1.62 kΩ → 18.7 kHz / 61.1°. Monte Carlo PM minimum 59.0°.
- Lock time to 1 kHz is 261 µs. Phase noise including the Epson TCXO reference (run 3): −103.1 dBc/Hz at 100 Hz (reference-dominated), −112.2 at 1 kHz, −113.9 at 10 kHz, −135.1 at 100 kHz; jitter 532 fs rms (1 kHz–20 MHz); ACP at 25 kHz −76.4 dBc.
- Worst-case fractional spurs −114 dBc.
- The earlier cross-check below used Kvco 40 MHz/V and is superseded.

**Earlier cross-check (superseded):**
- Targets: 3rd-order passive, 20 kHz, 60°, I_CP 2.5 mA, Kvco 40 MHz/V (datasheet excerpt).
- Independent cross-check: C1 5.6 nF, C2 150 nF, C3 1.2 nF, R2 180 Ω, R3 820 Ω → 19.2 kHz, 58.2°.
- Monte Carlo: phase margin ≥ 55° in all runs.
- **Not a fabrication basis.** ADIsimPLL is required.

**Tolerance budget:** ±1 kHz = ±6.81 ppm. With ASSUMED TCXO terms (initial 2, temperature 0.5, supply 0.2, ageing 1, reflow 1 ppm) plus 50 Hz instrument allowance, the worst case is 740 Hz, so it passes on assumptions only. The Epson datasheet must replace these assumed values.

## 5. Modulation choice and protocol design

**Choice: CW.** It is rated "easy", carries no bonus, and is the most robust against decoder and timing errors. It allows a continuously locked synthesizer with a designed switch, so the RF blocks can be the focus. The trade-off is giving up the FSK/BPSK bonus of +1/+2 points (s8.2).

**Message:** `DE INSTED HELLO K`, International Morse.

**Timing at 20 WPM:**
- dot 60 ms, dash 180 ms;
- gaps 60 ms (within a character), 180 ms (between characters), 420 ms (between words);
- 129 units = 7.74 s; key-down duty 0.442.

The golden reference is [`calculations/morse_timing.py`](../calculations/morse_timing.py), with sequence SHA-256 `f692c66b…`.

**Encoding steps:**
1. Tokenise into words.
2. Encode each character into marks plus intra-character gaps (no trailing gap).
3. The scheduler inserts the 3-unit or 7-unit gaps between characters and words.
4. Messages repeat with a 7-unit gap.

**Envelope:**
- 5 ms raised-cosine ramps centred on each element boundary, so the 50 % points are exact and Morse timing is unchanged.
- 10–90 % = 2.95 ms in the current firmware. If the TA defines 10–90 % = 5 ms, the ramp becomes 8.47 ms in total.
- OBW99 is about 0.1 kHz (ideal model).
- Firmware FW 0.1.0 ([`firmware/`](../firmware/README.md)) compiles to 3290 B of flash, and its scheduler reproduces the golden edges exactly.

## 6. Link budget for 500 m

| Item | Value | Status |
|---|---|---|
| TX power at J_ANT | +3.0 dBm | PROPOSED (ECR-004) |
| TX feeder loss | 0.5 dB | ASSUMED |
| TX dipole gain | 2.15 dBi (2.0 realized) | CALCULATED |
| EIRP | +4.65 dBm | CALCULATED |
| FSPL, 146.85 MHz, 0.5 km | 69.76 dB (Friis check 69.77 dB) | CALCULATED |
| Polarisation allowance | 3 dB | ASSUMED |
| Level at the GS antenna terminals, before GS gain | **−68.1 dBm** | CALCULATED |
| GS antenna gain, feed loss, Rx sensitivity | — | **[TBS] Appendix C** |
| Margin | — | **OPEN** |

A hypothetical sensitivity grid is in `calculations/output/link_budget_sensitivity_HYPOTHETICAL.csv`. These are not INSTED values. The conclusion will be written when Appendix C arrives.

## 7. Circuit design of each block (s5.2): calculations

| Block | Proposed design | Key CALCULATED results | Report |
|---|---|---|---|
| **BPF** | BPF-ES (ECR-008), 3-pole Chebyshev 0.1 dB, top-C coupled: 3 × 33 nH, resonator caps 18/22/18 pF, end coupling 18 pF, internal coupling 6.8 pF; all ES-stocked | IL 1.99 dB (Monte Carlo max 2.71 dB); S11 −39 dB; 3 dB band 129.0–170.9 MHz; checked against qucsator and an ngspice ideal model | [bpf_es_redesign.md](bpf_es_redesign.md) |
| **LPF** | 7th-order Chebyshev 0.1 dB, 200 MHz: 18 pF – 56 nH – 33 pF – 56 nH – 33 pF – 56 nH – 18 pF (all ES-stocked; Murata Q 35.8 → IL 0.74 dB) | IL 0.76 dB; rejection at 2f₀ 37 dB on its own. BPF + LPF meet −46 dBc at H2–H10 with ≥ 23.5 dB margin (illustrative source spectrum) | same |
| **RF switch** | Double π with 5 × 1N4148W, OFF shunts reverse-biased −1.25 V; D3 PWM → 470 nF/330 nF RC-RC → MMBT2222A steering pair (≈ 25 mA) | IL 0.685 dB (0.98 worst); isolation 82.5 dB nominal (58.3 dB with the layout floor); key-off −60 dBc; H2 after LPF −81 dBc ON, −49.5 dBc during the ramp | [switch_pa_es_retune.md](switch_pa_es_retune.md) |
| **PA** | 2SC3355 common emitter with shunt-series feedback (Rf 150 + 10 Ω), 32 mA, 560 nH choke (ES), own 3.3 V LDO | Gain 6.89 dB; K_min 1.27, μ_min 1.52 (64 corners, conceptual model); harmonics after the LPF ≤ −73.7 dBc; worst-case J_ANT +7.5 dBm | [switch_pa_es_retune.md](switch_pa_es_retune.md) |
| **Antenna** | Ø 2 mm dipole: start cut 2 × 50.0 cm, trim to ≈ 2 × 48.5 cm, 5-turn RG-316 choke | Z ≈ 65 Ω, SWR 1.30, 2:1 bandwidth 10.4 MHz, −1.49 MHz per cm | [antenna_design.md](antenna_design.md) |
| **Power** | 18650 → protection → MCP1642B 5 V → LDL1117 3.3 V RF + logic and PA LDOs; damping branch 47 µF + 0.15 Ω at the RF-LDO input | 225 mA idle / 291 mA key-down at 3.6 V; ≈ 10 h on messages. Behavioral ngspice: 1 MHz ripple −112 dB to the VCO, monotonic start-up | [power_tree_trade_study.md](power_tree_trade_study.md), [power_rail_simulation.md](power_rail_simulation.md) |

**Simulations (S-parameters) required by s5.2.** As of 2026-12-16 the BPF, LPF, RF switch and PA are **SIMULATED** with qucsator 1.0.8 (Qucs-S 26.2.0) and ngspice 47:
- **Filters** ([filter_simulation.md](filter_simulation.md)): identical models agree with the calculation to < 1e-11 dB. A layout-aware variant with 200-run Monte Carlo gives +23.5 dB credited margin to −46 dBc and 100 % yield.
- **RF switch** ([rf_switch_simulation.md](rf_switch_simulation.md)): IL 0.75–1.18 dB; switch H2 ≤ −59 dBc after the LPF.
- **PA** ([pa_simulation.md](pa_simulation.md)): gain 6.89 dB; K ≥ 1.27; worst case at J_ANT +7.5 dBm.

Device models are ASSUMED, generic or conceptual (see assumptions register F). Measurement on a VNA is the remaining leg of the three-way comparison.

## 8. Bill of materials and cost

The full list is [`bom/bom.csv`](../bom/bom.csv), generated from the schematic by `tools/gen_bom.py` (ECR-023; open datasheet items in [`bom/bom_open_items.md`](../bom/bom_open_items.md); the earlier hand-written list is deprecated in `bom/legacy/`). ES P/N, MPN and stock were checked on 2026-12-15/16. Evidence is in [`bom/es_availability.md`](../bom/es_availability.md) and [`bom/es_stock_check_2026-12-16.md`](../bom/es_stock_check_2026-12-16.md).

Every purchased part comes from Electronic Source Thailand, with one approved exception: the **ADF4351** (ECR-002).

**Estimated cost (ES prices, excluding 7 % VAT):** about **880 THB** for the 37 priced rows, plus about 9 THB for the BPF set. The following are not priced yet:
- ADF4351 (bought outside ES)
- LPF parts and the remaining RF passives
- AO3401, PTC, UVLO and the damping parts
- PCB material
- antenna materials (not available at ES)

The total cost therefore remains OPEN.

**Gaps that need owner decisions:**
- antenna coax, SMA plugs, ferrite and wire (none at ES)
- Li-ion protection IC
- Nano availability
- copper-clad board and etchant

## 9. Test plan mapped to the requirements

| Stage | Procedure | Requirements |
|---|---|---|
| 0 (internal gate) | [TP-0](../test/procedures/TP-0_power_bringup.md) | R-12, safety |
| Firmware | [TP-FW](../test/procedures/TP-FW_morse_timing.md) | R-03, R-05 (protocol score) |
| 1a | [TP-1A](../test/procedures/TP-1A_rf_parameters.md): 30 dB pad → analyser; VNA for the antenna | R-02, R-04, R-06, R-07, R-08, R-11 |
| 1b | [TP-1B](../test/procedures/TP-1B_conducted_decode.md): ≥ 60 dB → RTL-SDR; ≥ 9/10 | R-01 |
| 2 | [TP-2](../test/procedures/TP-2_ota_decode.md): with the INSTED operator only; ≥ 8/10 | R-01, R-09 |

Each designed block is also measured on a VNA (S11/S21) and compared three ways: calculation, simulation and measurement. This is the course s5.2 requirement.

## 10. Schedule and division of work

The course dates are [TBD] (s9), so this plan is PROPOSED. Names are to be filled in by the group of 5.

| Work package | Owner | Depends on | Target |
|---|---|---|---|
| WP1 PLL/TCXO and firmware bring-up | — | ADIsimPLL, ADF4351 purchase | before the Stage 1 date |
| WP2 BPF + LPF build and VNA | — | ES passives, PCB material | — |
| WP3 RF switch + envelope (+ PA) | — | WP2 | — |
| WP4 Power board + protection | — | owner decision RK-20 | — |
| WP5 Antenna build, VNA tuning; report integration | — | VNA booking | — |

## Open decisions and blockers (summary)

1. Install ADIsimPLL, KiCad, ngspice/LTspice and QUCS-S (owner).
2. Appendix C data and the RTL-SDR safe input level (TA/INSTED).
3. Ask the TA:
   - whether the PA must be installed (A-03);
   - the 5 ms definition (A-14);
   - the OBW method (A-15);
   - the Morse timing tolerance (A-16);
   - whether −50 dBc key-off is acceptable;
   - the group number.
4. Owner decisions on ES gaps:
   - cell protection (RK-20);
   - Nano 328PB / out of stock (E-6);
   - copper-clad board and etchant (E-5).
5. Datasheets: Epson TG2520SMN and Murata LQW18AN are done. ADF4351 Rev. B (full), MCP1642B, LDL1117, 2SC3355 and 1N4148W are being read (`research/datasheet_notes_batch2.md`).

## AI tool declaration (course s10.6)

Claude Code (Anthropic) was used to draft the requirements traceability, the calculation and test scripts, the firmware, the design studies and this document, and to search ES product listings. Every value must be reviewed by the team before submission.
