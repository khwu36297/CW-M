# PLL loop filter — independent cross-check

Revision P0.2, 2026-12-15. Status: **CALCULATED cross-check only. Not a fabrication basis.**

The loop filter stays **BLOCKED for fabrication** until it is designed in ADIsimPLL, the official ADI tool (not installed). Master Brief §5.5 and V2.0.4 require ADIsimPLL. These numbers exist so the ADIsimPLL result can be checked independently, and so sensitivities show up early.

## Inputs

| Parameter | Value | Status |
|---|---|---|
| f_PFD | 16 MHz (32 MHz TCXO; now RDIV2 = 1, R = 1 per ECR-005, same PFD) | PROPOSED (ECR-003/005) |
| N | 146.85 (INT 146 + 17/20) | CALCULATED |
| I_CP | 2.50 mA (RSET 5.1 kΩ, code 7) | I_CP,max = 25.5/RSET is excerpt-confirmed; the code-7 step is **not confirmed** |
| Kvco | 40 MHz/V | Datasheet excerpt; the operating point is **not confirmed** |
| Target | BW 20 kHz, PM 60°, T31 = 0.4, γ = 1 | PROPOSED |

**Topology:** standard 3rd-order passive network, CPOUT → C1 ∥ (R2 + C2) → R3 → VTUNE with C3 to ground. This must be checked against the official ADF4351 application circuit before schematic capture.

## Method

- **Synthesis:** Banerjee's 3rd-order passive equations.
- **Independent verification:** the open-loop gain G(jω) = I_CP·Kvco·Z(jω)/(jωN) is built numerically from the component values alone. Crossover and phase margin are then read from that curve, so the check does not reuse the synthesis algebra.
- **Code:** `calculations/pll_loop_filter.py`, with 8 tests in `calculations/tests/test_pll_loop_filter.py`.

## Results

| | C1 | C2 | C3 | R2 | R3 | f_c | PM |
|---|---|---|---|---|---|---|---|
| Ideal | 5.23 nF | 157.9 nF | 1.16 nF | 189 Ω | 828 Ω | 20.00 kHz | 60.0° |
| E12 / E24 | 5.6 nF | 150 nF | 1.2 nF | 180 Ω | 820 Ω | 19.15 kHz | 58.2° |

Open-loop |G| at the spur offsets (E-series values). These figures are only for **relative** comparison; they are not predicted spur levels:

| Offset (at the VCO) | Open-loop \|G\| |
|---|---|
| Fractional channel, 800 kHz (50 kHz at the output) | −60.7 dB |
| Integer boundary, 2.4 MHz (150 kHz at the output) | −88.9 dB |
| Reference, 16 MHz | −138.3 dB |

**Monte Carlo** (2000 runs, seed 20261215). Tolerances: C ±5 %, R ±1 %, I_CP ±10 % (ASSUMED), Kvco ±25 % (ASSUMED).
- PM: minimum 55.1°, all runs ≥ 50°.
- f_c: 13.8–25.3 kHz.

**Conclusion:** the targets are self-consistent and the loop is robust to the assumed spreads. The main sensitivity is Kvco, which moves f_c by about ±25 %. The real Kvco and its variation across VCO bands must come from ADIsimPLL and the datasheet.

## Practical notes (PROPOSED)

- **C2 = 150 nF** is too large for C0G in 0603. Use a low-voltage-coefficient dielectric (C0G in a larger package, or film), because X7R capacitance varies with VTUNE. ES availability is not yet checked.
- **R2 and R3** add thermal noise, which ADIsimPLL will quantify.
- Keep the loop filter close to CPOUT and VTUNE, away from digital and boost-converter nodes.

## What closes this item

1. Install ADIsimPLL. Enter the ADF4351, the 32 MHz TCXO phase noise (from the Epson datasheet), f_PFD = 16 MHz, I_CP, and the 20 kHz / 60° targets.
2. Export the native file and the report to `simulation/pll/`.
3. Compare the result with this cross-check and explain any difference over 10 %.
4. Run a Monte Carlo over the real Kvco band range.
5. Pick exact MPNs from ES.

## Update 2026-12-16: ADIsimPLL V5.90 design (the official tool)

| | C1 | C2 | C3 | R2 | R3 | BW | PM |
|---|---|---|---|---|---|---|---|
| ADIsimPLL run 2 (unrounded, Icp 2.5 mA, Kvco 30.46 MHz/V, last pole 200 kHz) | 4.78 nF | 146 nF | 736 pF | 253 Ω | 1.59 kΩ | 20.0 kHz | 60.0° |
| Independent recompute of the same values | | | | | | 20.02 kHz | 60.0° |
| E12/E24 values (PROPOSED) | 4.7 nF | 150 nF | 680 pF | 240 Ω | 1.6 kΩ | 19.2 kHz | 61.1° |

- **Monte Carlo on the E-series values** (C ±5 %, R ±1 %, Icp ±10 %, Kvco ±25 %): PM minimum 58.6°; f_c 13.6–25.5 kHz.
- **Run 1** used ADIsimPLL's default Icp of 5.0 mA. The independent check reproduced its 20 kHz / 60° only at 5.0 mA, which confirms both tools. That run is superseded (`simulation/pll/adisimpll_run1_5mA_record.json`).
- **Kvco:** ADIsimPLL uses 30.46 MHz/V. The 40 MHz/V values in the tables above are therefore superseded.
- **Status:** SIMULATED (ADIsimPLL) and independently verified. Still needed: ES MPNs, the TCXO phase noise, and measurement.

## Update 2026-12-16: ES-stocked realisation (ES-B, ECR-007)

| C1 | C2 | C3 | R2 | R3 | BW | PM | Monte Carlo PM minimum |
|---|---|---|---|---|---|---|---|
| 4.4 nF (2 × 2.2 nF NP0 0805) | 147 nF (100 nF PEN film 1210 ‖ 47 nF C0G 1206) | 680 pF C0G 1206 | 232 Ω 0603 1 % | 1.62 kΩ 0603 1 % | 18.71 kHz | 61.1° | 59.0° |

- Every part is verified on ES (2026-12-16); see `bom/bom.csv` and `bom/es_stock_check_2026-12-16.md`.
- The low-voltage-coefficient requirement for C2 is met by the PEN film plus C0G combination.
- These values supersede the E-series row above.
