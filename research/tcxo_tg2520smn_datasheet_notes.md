# Epson TG2520SMN 32 MHz TCXO: datasheet notes (ES P/N 0057-0139-8)

Retrieved 2026-12-16. Status: DATASHEET-READ (nothing here has been measured).

## Sources

| ID | Document | Where it came from |
|---|---|---|
| [E1] | Epson datasheet "High stability and Low phase noise TCXO, TG2016SMN / TG2520SMN", Spec No TG2016/2520SMN_EN_ver.2.0, (c) Seiko Epson 2025, 18 pages | https://download.epsondevice.com/td/pdf/app/TG2520SMN_en.pdf (linked as "Data Sheet" from the Epson product page). Local copy: `research/datasheets/TG2520SMN_en.pdf`, SHA-256 `5D84EC22FFECB22393646DEE45BA27B75451D30A803D5B9FD14CAC7BEAF790F6` |
| [E2] | Epson product page TG2520SMN | https://www.epsondevice.com/crystal/en/products/crystal-oscillator/tg2520smn.html (the old www5 URL now returns a 301 redirect to this site) |
| [ES] | ES product listing, ES P/N 0057-0139-8 | https://www.es.co.th/detail.asp?Prod=005701398, read 2026-12-16 |

ES also hosts its own copy of a datasheet at https://www.es.co.th/Schemetic/PDF/X1G0054210305XX.PDF. I downloaded it to the scratchpad but did not review it, because no PDF text tool was available. All values below come from the Epson document [E1].

## 1. Identification

- [ES] lists: model TG2520SMN, Product P/N **X1G005421030514**, "32.000000MHz, Tolerance ±0.5ppm, Output Load 10pF/10kΩ", supply 2.66 V to 3.465 V, 2.5 x 2.0 mm, tape and reel of 1000 pcs, stock 1,290 (Rachaphruek), 28.56 THB/pc for 1 to 4 pcs (ex VAT).
- [E1] p.2, table (2) "Product Number / Ordering Code": the 32 MHz row of the TG2520SMN column "±0.5 ppm (-40 to +85 °C), without VC function", Vcc = 2.8 to 3.63 V, suffix MCGNNM, gives **X1G005421030527**.
- [E1] p.16 (12-2): "Product number last 2 digits code(xx) define Quantity. The standard is "27", 10 000 pcs/Reel. X1G005421xxxxxx".
- **Decode:** X1G0054210305 + "14" is the same part as X1G005421030527. Only the 2-digit packing-quantity code differs, so the part is **TG2520SMN 32.000000MHz MCGNNM**. That "14" means 1000 pcs/reel is consistent with [ES] but **NOT CONFIRMED** by Epson, because [E1] defines only "27".
- Suffix meaning ([E1] p.2, (1) Product Name):
  - S = clipped sine output
  - M = Vcc typ 2.8 to 3.3 V (TCXO)
  - C = f/T ±0.5 x10^-6 max
  - G = -40 to +85 °C
  - N = no standby function
  - N = no Vc (plain TCXO)
  - M = internal identification code (default)
- **Output:** clipped sine ([E1] p.1, p.2).
- **No enable/standby pin** (code N). Pin 1 is N.C. on the TCXO version and Vc only on the VC-TCXO version. [E1] p.13: "Please keep N.C. pin OPEN condition or GND connection. N.C. pin doesn't work as a ground pin."

## 2. Frequency tolerances

From [E1] p.3, table (4-1). Conditions: Vcc typ, load 10 kΩ // 10 pF, +25 °C.

| Parameter | Value | Conditions |
|---|---|---|
| f_tol before reflow | ±0.5 x10^-6 | 25 ± 2 °C |
| **f_tol after reflow** | **±1.5 x10^-6** | 25 ± 2 °C, measured 24 h after reflow |
| fo-Tc | ±0.5 x10^-6 | -40 to +85 °C, referenced to +25 °C |
| fo-Load | ±0.1 x10^-6 | load ±10 % |
| fo-Vcc | ±0.1 x10^-6 | Vcc ±5 % |
| Aging (32 MHz falls in the "24 MHz ≤ fo ≤ 40 MHz" band) | ±0.5 (1 y), ±1.5 (3 y), ±2.0 (5 y), ±3.5 (10 y) x10^-6 | Estimated from reliability tests, "not ... guarantee" (note ***) |

- **What the ES "±0.5 ppm" refers to:** it matches the "C" code, which is f/T ±0.5 ppm over -40 to +85 °C, and also the before-reflow initial tolerance. It is **not** a total tolerance.
- Epson gives no total-tolerance figure; that is **NOT CONFIRMED**. My own worst-case linear sum for year 1 after reflow is 1.5 + 0.5 + 0.1 + 0.1 + 0.5 = **±2.7 ppm**. At 146.85 MHz that is ±396 Hz, and at the 2.3496 GHz VCO it is ±6.3 kHz. Re-check the frequency-error budget (R-02 / frequency_plan) against this.
- Typical f/T measured at 32 MHz (n = 40, [E1] p.6 chart): spread about -0.3 to +0.35 ppm. This is a chart reading, not a guarantee.

## 3. Supply and current

- **Supply range:** [E1] p.3 table [3] gives Vcc = 2.8 V ±5 % (2.66 to 2.94 V), 3.0 V ±5 % (2.85 to 3.15 V) and 3.3 V ±5 % (3.135 to 3.465 V). This is the source of the ES "2.66 to 3.465 V".
- The p.2 ordering table header says "2.8 to 3.63 V", and the p.1 feature list says "1.7 V to 3.63 V". For design use, take 3.3 V ±5 %.
- **Absolute maximum Vcc:** +4.0 V ([E1] p.3 [2]).
- **Icc:** max 1.8 mA for 26 MHz < fo ≤ 40 MHz ([E1] p.4 [5]). No typical value is in the table. The chart in (6-6), p.8, shows about 1.4 mA at about 32 MHz (chart reading).
- **Power-up:** the supply must ramp monotonically ([E1] p.17 item 7).

## 4. Output

From [E1] p.3 [3] and p.4 [5].

- **Output level:** Vpp **0.8 V min** (no typical or max value). Chart (6-6), p.8, shows about 0.95 to 0.98 V p-p at 30 to 32 MHz (chart reading).
- **Load:** Load_R 9 to 11 kΩ (10 kΩ typ), Load_C 9 to 11 pF (10 pF typ). Load_C includes probe capacitance (p.12, (7-3)(2)).
- **DC-cut capacitor:** Cc **≥ 0.01 µF** is required. "DC-cut capacitor is not included in this TCXO. Please attach an external DC-cut capacitor to the out pin."
- **Symmetry:** 40 to 60 % (GND level, after DC-cut).
- **Harmonics:** ≤ -10.0 dBc max.
- **Do not short OUT to GND.** Epson says to "Always use with an appropriate load resistor connected" (p.17 item 15).

## 5. Phase noise (dBc/Hz)

Two sources:
- **Spec table** ([E1] p.4 [5]): **fo = 26 MHz**, typical values. The table's footnote says to use chart (6-8) for other frequencies.
- **32 MHz** ([E1] p.10, chart (6-8)(12)): fo = 32 MHz, +25 °C, n = 5 pcs. Values come from the inset table on the chart; they are typical and not guaranteed.

| Offset | 26 MHz (spec table, typ) | **32 MHz (chart 6-8(12))** | 32 MHz scaled to 146.85 MHz (+13.2 dB) |
|---|---|---|---|
| 1 Hz | -66 | -63 | -49.8 |
| 10 Hz | -94 | **-92** | -78.8 |
| 100 Hz | -120 | **-117** | -103.8 |
| 1 kHz | -142 | **-139** | -125.8 |
| 10 kHz | -157 | **-156** | -142.8 |
| 100 kHz | -161 | **-161** | (outside loop BW, filtered) |
| 1 MHz | -163 | **-162** | (filtered) |

- The scaling column is 20·log10(146.85/32) = +13.2 dB. It applies only inside the loop bandwidth, and it is my calculation, not Epson data.
- **Implication for the ADIsimPLL run of 2026-12-16 (146.85 MHz output):**
  - That run's "Ref" column was "--", so reference noise was **not** included.
  - The scaled TCXO noise at a 100 Hz offset (about -104 dBc/Hz) is **worse** than the ADIsim total of -111.5 dBc/Hz. It would dominate close-in noise.
  - At 1 kHz (about -126 vs -112.5 dBc/Hz) the TCXO adds only about 0.2 dB.
  - Re-run ADIsimPLL with a custom reference noise profile using the 32 MHz values above.
- Other data: ADEV (26 MHz) is about 3 to 9 x10^-11 for tau = 1 ms to 10 s ([E1] p.11). G-sensitivity (26 MHz) is about 0.4 x10^-9/g on the X axis ([E1] p.7).

## 6. Start-up and settling

From [E1] p.4 [5].

- **Start-up to 90 % amplitude:** ≤ 1.0 ms.
- **Start-up to within ±0.5 x10^-6 of final frequency:** ≤ 2.0 ms.
- **Drift rate (max):**
  - 0.050 x10^-6 from 0.1 to 0.6 s
  - 0.014 x10^-6 from 0.6 to 1.6 s
  - 0.005 x10^-6 from 1.6 s up to 40 s
- **Firmware note:** wait at least 2 ms after TCXO power-up before relying on lock (more margin is better).

## 7. Package, pinout, land pattern

From [E1] p.1 and p.13.

- **Package:** 2.5 ± 0.2 x 2.0 ± 0.2 x 0.8 ± 0.1 mm, Au-plated terminals.
- **Pins (top view, marking p.14):**

  | Pin | Position | Function |
  |---|---|---|
  | #1 | bottom-left, 1-pin mark | N.C. (TCXO) |
  | #2 | bottom-right | GND |
  | #3 | top-right | OUT |
  | #4 | top-left | Vcc |

  The metal lid is tied to GND (pin 2).
- **Recommended footprint:**
  - pads 0.8 (W) x 1.0 (H) mm
  - pad-centre pitch 2.1 mm horizontal and 1.4 mm vertical
  - no traces between the pads
- **Bypass capacitor:** 0.01 to 0.1 µF between Vcc and GND, placed as close as possible on the same side of the board.
- **Layout rules (p.17):**
  - no signal, supply or GND routing under the part on any layer
  - keep the OUT trace short
  - thick, low-impedance Vcc/GND routing
  - a series filter on Vcc may cause malfunction; verify margin if one is used
  - supply noise and ripple degrade phase noise
- **Assembly:**
  - MSL 1
  - ESD 2000 V HBM
  - reflow peak 260 °C per J-STD-020D.1
  - no ultrasonic cleaning and no adhesive
- A footprint file from Epson's "Footprint Data" tool was not downloaded; **NOT CONFIRMED** beyond the PDF drawing.

## 8. Compatibility with ADF4351 REFin

ADF4351 values here come from the project brief: ≥ 0.7 V p-p, biased at AVDD/2, AC coupling, 10 pF input capacitance.

- **Level:** TCXO 0.8 V p-p min vs 0.7 V p-p needed. It passes with only **+0.1 V (about 1.2 dB) worst-case margin**; typical is about 0.95 V p-p.
  - Keep the coupling path loss-free: no series resistor or attenuator.
  - The Load_C limit of 11 pF must not be exceeded. The ADF4351 10 pF plus trace and pad capacitance can approach this, so keep the OUT-to-REFin trace a few mm long.
  - Verify amplitude at REFin with a ≤ 10 pF probe, or via an active probe (measurement item).
- **DC block:** **required by both parts.** Epson requires an external DC-cut capacitor ≥ 0.01 µF, and the ADF4351 REFin self-biases at AVDD/2.
  - **Recommendation: 10 nF X7R/C0G 0402 in series** (about 0.5 Ω at 32 MHz). 100 nF is also acceptable.
- **Resistive load:**
  - Epson specifies the output at Load_R 10 kΩ (9 to 11 kΩ). The ADF4351 REFin DC/AC input resistance is not in the brief: **NOT CONFIRMED** here, so check the ADF4351 datasheet.
  - If REFin is high-impedance, the TCXO sees roughly 10 pF with no 10 kΩ, which is outside the specified load.
  - Option: OUT → 10 nF → 10 kΩ to GND → 10 nF → REFin, so Epson's 10 kΩ // C load is met without disturbing the ADF4351 self-bias.
  - Whether the simpler single-cap connection (OUT → 10 nF → REFin) is acceptable is **NOT CONFIRMED**. Decide at schematic review, or ask Epson/ES.
- **Symmetry (40 to 60 %):** irrelevant with ECR-005, where RDIV2 = 1 gives a 50 % PFD duty cycle.
- **Harmonics (-10 dBc max):** acceptable for the REFin comparator.
- **Supply:** run the TCXO from a clean 3.3 V rail (3.135 to 3.465 V), with 10 nF to 100 nF at pin 4.

## NOT CONFIRMED items

1. That the packing code "14" means 1000 pcs/reel. Epson defines only "27" (10 000 pcs/reel).
2. A total frequency tolerance from Epson. The ±2.7 ppm year-1 figure above is my own sum.
3. Typical Icc and typical/max Vpp as table values. Only chart readings are available.
4. Guaranteed phase noise at 32 MHz. The values are typical chart readings, n = 5.
5. The ADF4351 REFin input resistance, and whether a direct single-cap connection keeps the TCXO within its specified load.
6. The content of the ES-hosted PDF X1G0054210305XX.PDF. It was downloaded but not reviewed; Epson [E1] ver.2.0 was used instead.
7. The Epson footprint CAD file. Only the PDF drawing was used.
