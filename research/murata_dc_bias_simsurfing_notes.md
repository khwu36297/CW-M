# Murata SimSurfing characteristic data: RK-30 damping network (accessed 2026-12-17)

Source: the official Murata product pages (pim.murata.com). Their "Characteristic Data (SimSurfing)" charts are drawn as
SVG in the page. The curve points below were read from the SVG path coordinates in the built-in browser and mapped
with the chart's own axis tick labels (linear axes; the bead chart has a log frequency axis).

Reading resolution:
- DC-bias charts: about 0.5 % per pixel.
- Bead reactance chart: about 0.7 Ω per pixel.

All values are **typical** (Murata: "simulations … typical response … not a specification"). They are not guaranteed
limits.

| ID | Part (ES P/N) | Page | Chart | Values read |
|---|---|---|---|---|
| SS-1 | GRM32ER61C476ME15L, 47 µF ±20 % 16 V X5R 1210 (C_DAMP1, ES 0160-0237-1) | https://pim.murata.com/en-us/pim/details/?partNum=GRM32ER61C476ME15%23 | "C-DC bias (Cap Change), 25.0 degC, AC0.5Vrms" | 3 V −21.9 %, 4 V −32.0 %, 4.5 V −36.7 %, **5 V −41.8 %**, 5.5 V −45.8 %, 6 V −49.5 % |
| SS-1 | same | same | "C-Temp. (Cap Change), DC0.0V, AC0.5Vrms" | −55 °C −11.2 % (lowest point), 25 °C 0 %, 60 °C +5.0 %, 85 °C −2.9 % |
| SS-2 | GRM21BR61C106KE15L, 10 µF ±10 % 16 V X5R 0805 (C_RFI1, ES 0160-0260-1) | https://pim.murata.com/en-us/pim/details/?partNum=GRM21BR61C106KE15%23 | "C-DC bias", 25 °C | 3.3 V −34.5 %, **5 V −52.0 %**, 5.5 V −56.6 % |
| SS-2 | same | same | "C-Temp." | not used: the SVG mapping of this chart could not be validated (it reads +21 % at 25 °C). The X5R class limit ±15 % (−55…+85 °C) is used instead |
| SS-3 | BLM18PG121SN1D ferrite bead (FB1); product page: 120 Ω ±25 % at 100 MHz, DCR 0.05 Ω max, 2000 mA at 85 °C | https://pim.murata.com/en-us/pim/details/?partNum=BLM18PG121SN1%23 | **Superseded — do not use.** The chart reading (\|X\| 3.15 Ω at 1 MHz → 0.50 µH) was a y-axis mapping error. Use SS-4 |
| SS-4 | BLM18PG121SN1 Murata SPICE netlist and S2P (0 A, 25 °C, 1 MHz–3 GHz) → `research/models/murata/BLM18PG121SN1.cir` / `.s2p` | https://pimapi.murata.com/public/api/pim/v1/characteristics/search/netlist?partNum=BLM18PG121SN1%23&productCategoryId=ferriteBeadInductortypefilter&languageRegion=en-us (and …/s-parameter?…) | Low-frequency L = L1 + L2 + L3 = 0.5506 + 0.1236 + 0.1980 = **0.872 µH**; the S2P gives Z(1 MHz) = 0.47 + j5.44 Ω → 0.866 µH (agrees). SHA-256: .cir aa04c66a6e6ceac729c2f87782abf2b391d7c95af4435a209fb0240074e8073f (as served, CRLF), .s2p b12abe43bbbd85a6afbd4348b4184bc53bb359fdfa8e7bd5bd53aa6377dc19e7 |
| SS-5 | BLM18 series reference specification JENF243A_0003AN-01 (14 pp) → `research/datasheets/murata_BLM18_JENF243A_0003.pdf` | https://pim.murata.com/asset/pim4/ferriteBeadInductortypefilter/ENFA0003_PDF_FERRITEBEADINDUCTORTYPEFILTER?lastModifiedDatetime=20260603144239 | p.1: BLM18PG121SN1D 120 Ω ±25 % at 100 MHz, rated 2000 mA (85 °C) / 1000 mA (125 °C), DCR 0.05 Ω max (0.10 Ω after testing). **No impedance-versus-DC-current curve** in the spec, on the product page or in the SPICE model (stated "DC Bias Current = 0 A") |

## Values used in C1 (RK-30)

The worst case combines the typical DC-bias curve with the tolerance and the X5R temperature limit. This is an
ASSUMPTION: the DC-bias curve is typical, and DC bias and temperature effects are treated as independent.

| Capacitor | Nominal value at 5 V, 25 °C | Worst-low value | Worst-high value |
|---|---|---|---|
| C_DAMP1 47 µF | 47 × 0.582 = **27.4 µF** | × 0.80 (tolerance) × 0.85 (X5R) = **18.6 µF** | × 1.20 × 1.05 = 34.5 µF |
| C_RFI1 10 µF | 10 × 0.480 = **4.8 µF** | × 0.90 × 0.85 = **3.7 µF** | × 1.10 × 1.05 = 5.5 µF |
| FB1 bead | Murata SPICE model (SS-4), L0 = 0.87 µH at 0 A | L × 0.35 (ASSUMED DC-bias corner; no vendor data, SS-5) | L × 1.0 |

The previous model assumed C_DAMP1 = 47 µF, C_RFI1 = 10 µF and a bead L of 1 µH (behavioral, ASSUMED). The rail current through FB1 is about 113.5 mA (3V3_RF load), 5.7 % of the 2 A rating.
