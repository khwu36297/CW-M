# Engineering Change Log

| ECR | Date | Change | Reason | Impact / affected artifacts | Approval | Status |
|---|---|---|---|---|---|---|
| ECR-007 | 2026-12-16 | **Loop filter built from ES-stocked parts (ES-B):** C1 = 2 × 2.2 nF NP0 (4.4 nF), C2 = 100 nF PEN film ‖ 47 nF C0G (147 nF), C3 = 680 pF C0G 1206, R2 = 232 Ω, R3 = 1.62 kΩ. Independent check: 18.71 kHz / 61.1°; Monte Carlo PM minimum 59.0°. Parameters revision P0.7 | ES lacks 4.7 nF C0G, a low-voltage-coefficient 150 nF, and 240 Ω / 1.6 kΩ in 0603 1 % (ES check 2026-12-16) | design_parameters.json loop_filter, BOM (6 rows), loop-filter regression test, docs | **Owner, 2026-12-16 (in chat)** | Done |
| ECR-006 | 2026-12-16 | **PLL loop filter from ADIsimPLL V5.90** at Icp 2.5 mA, 20 kHz / 60°. ADIsimPLL Kvco 30.46 MHz/V replaces the 40 MHz/V assumption. E-series values: C1 4.7 nF, C2 150 nF, C3 680 pF, R2 240 Ω, R3 1.6 kΩ. Parameters revision P0.4 | The ADIsimPLL gate in Master Brief §5.5. Run 1 used the tool's default of 5 mA; the owner chose 2.5 mA | design_parameters.json, BOM LF row, RTM R-02/R-08, firmware header revision stamp (binary unchanged) | Owner (2.5 mA choice, 2026-12-16) | Done |
| ECR-005 | 2026-12-16 | Reference path RDIV2 = 1, R = 1 instead of R = 2, the setup ADIsimPLL chose. Same 16 MHz PFD, with a 50 % duty reference that allows CSR. R2 word 0x18008E42 → **0x19004E42** (only DB24 and DB23:14 change). Parameters revision P0.5. Added `plan_from_parameters()`: two modules had silently ignored `ref_div2`, and a guard test now prevents this | Better reference duty cycle; loop design unchanged | design_parameters.json, frequency_plan.py, adf4351_registers.py, pll_loop_filter.py, compare_adisimpll.py, tests, firmware headers and binary (new hash e9cb4337…), docs | **Owner, 2026-12-16 (in chat)** | Done |
| ECR-004 | 2026-12-15 | Antenna-port setpoint +6 → **+3 dBm**. ADF4351 output fixed at the +5 dBm maximum; level set by a select-on-test π pad (≈ 3.5 dB) and a resistor-set-gain PA (≈ 6.9 dB). Parameters revision P0.3 | +6 dBm could not be guaranteed ≤ +10 dBm under the tolerances; the new worst case is +8.3 dBm (+9.3 dBm with 1 dB measurement uncertainty) | design_parameters.json, link budget (EIRP +4.65 dBm), ICD, RTM R-06, firmware header revision stamp (binary unchanged) | Engineering decision within the owner's delegated authority (V2.1.9); no course requirement changed | Done |
| ECR-003 | 2026-12-15 | **Baseline reference changed 25 MHz → 32 MHz TCXO** (Epson TG2520SMN, ES 005701398). R = 2, PFD 16 MHz, INT 146 / FRAC 17 / MOD 20, band-select divider 128. Parameters revision P0.2 | No 25 MHz TCXO on ES; spur moves from ±25 kHz to ±150 kHz; in-band floor −1.9 dB vs 25 MHz PFD (CALCULATED) | `design_parameters.json`, `frequency_plan.py` (cases reordered), register image, tests, BOM, RTM, assumptions, risks, ICD, review, skills | **Project owner, 2026-12-15 (in chat)** | Approved |
| ECR-002 | 2026-12-15 | **Procurement exception:** the ADF4351 IC (bare IC, e.g. ADF4351BCPZ) may be bought outside Electronic Source Thailand. Scope: this one part only; every other purchased item remains ES-only | ES does not stock the ADF4351 in any form (checked 2026-12-15) | `bom/bom.csv` U_PLL, `bom/es_availability.md` E-1, A/B-02, RK-12, G3 status | **Project owner, 2026-12-15 (in chat)** | Approved |
| ECR-001 | 2026-12-15 | Added reference-plan case E (32 MHz ES-listed TCXO, R=2) to `frequency_plan.py` as a study case only; baseline unchanged | No 25 MHz TCXO on ES | Trade study only; `design_parameters.json` unchanged | Not required (analysis) | Done |
| ECR-000 | 2026-12-15 | Baseline repository created from Master Brief V2.1 and Design Instruction v1.0 | Start of milestone M1 | All | Project owner (brief) | Baseline |

## Revision history of controlling documents

| Document | Revision | Date | SHA-256 | Notes |
|---|---|---|---|---|
| Design Instruction.pdf | 1.0 | 2026-11-28 | d474915f9658052c4d4aa00c533b9a0a7efa4cd82eb3ecb5b2be0c5026e0653a | Archived as docs/source/Design_Instruction_v1.0_2026-11-28.pdf |
| CubeSat_CW_Transmitter_Claude_Code_Brief_V2.1.md | V1.0 + V2.0 + V2.1 amendments | 2026-12-15 | 3939d2133721a6fdaf0f42a923f36a35ea8d2f201fe71c582b93411904cb9885 | Kept unmodified at repo root |

## Change procedure

Any change to `calculations/design_parameters.json`, register images, Morse timing, filter values or stack-up: add an ECR row, run `py tools/run_regression.py`, reference the new regression folder in the row, and update affected evidence paths in `requirements/requirements_matrix.csv`.
