# Datasheet notes – batch 2 (ADF4351, MCP1642B-50, LDL1117S33R, 2SC3355, 1N4148W, ES damping parts)

Compiled 2026-12-16. Sources are official manufacturer documents only (ES listing data only for availability/price).
Status labels: **CONFIRMED** = read directly from the cited document; **READ FROM GRAPH** = approximate value read
visually from a plotted figure; **NOT CONFIRMED** / **NOT STATED** = not found in the cited document.

Local copies (original filenames) in `research/datasheets/`:

| File | Document | SHA-256 |
|---|---|---|
| ADF4351.pdf | ADI ADF4351 Data Sheet, Rev. B (30 pp) | 32ce8cd172cb0e1880a1a8f6c7d02484545db0b2c210b7e152f813766985506f |
| 20005253A.pdf | Microchip MCP1642B/D DS20005253A (Rev. A, Dec 2014) | b4f111cdac10d1c342093c7b9f8dcec66a19f1f4c283ed94c9a5a60ad71822f9 |
| ldl1117.pdf | ST LDL1117 DS12022 Rev 7 (22-Jan-2021), 23 pp | ffbb9e03f7f6d0c4e9d33df10fadef5204022bf6208d93f95e516e69badb62b1 |
| 2SC3355.pdf | UTC 2SC3355, doc QW-R201-036.H (4 pp, © 2026) | 1a7d04535b54e4434ecf54e47d7cb68097841afc6fa904828263ece366c6cd39 |
| 1n4148w.pdf | Diotec 1N4148W / 1N4448W, Version 2026-06-12 | 5f5e1a5cee725286244eefed78cb58f05b7e9c18bce246f1a30b48869b2653f0 |

Retrieval: ADF4351 from https://www.analog.com/media/en/technical-documentation/data-sheets/ADF4351.pdf (server
Last-Modified 03-Dec-2026; obtained through the built-in browser because curl to analog.com is reset/times out);
MCP1642B from https://ww1.microchip.com/downloads/aemDocuments/documents/OTH/ProductDocuments/DataSheets/20005253A.pdf
(linked from https://www.microchip.com/en-us/product/mcp1642 as "MCP1642B/D Data Sheet"; Rev. A is the latest listed);
LDL1117 from https://www.st.com/resource/en/datasheet/ldl1117.pdf; 2SC3355 from
https://www.unisonic.com.tw/datasheet/2SC3355.pdf; 1N4148W from https://diotec.com/request/datasheet/1n4148w.pdf.

---

## 1. Analog Devices ADF4351 — Data Sheet Rev. B

### 1(h) Revision
- Latest revision: **Rev. B**. Revision history (p. 2): "12/2026—Rev. A to Rev. B: Changes to Phase Detector
  Frequency Parameter, Table 1 … 3". Only this entry is shown in Rev. B (earlier history not reproduced). **CONFIRMED**
- Table 1 (p. 3) in Rev. B: PFD max 32 MHz fractional-N; 45 MHz integer-N (band select enabled); 80 MHz integer-N
  (band select disabled) for supplies < 3.3 V; 90 MHz integer-N (band select disabled) for supplies ≥ 3.3 V. **CONFIRMED**
  (What exactly the Rev. A values were is NOT CONFIRMED — Rev. A not in hand.)

### 1(a) Pin configuration, LFCSP-32 (CP-32-7) — Table 5, pp. 7–8 — **CONFIRMED**

| Pin | Mnemonic | Description (condensed from Table 5) |
|---|---|---|
| 1 | CLK | Serial clock input; data clocked into 32-bit shift register on CLK rising edge. High-Z CMOS input. |
| 2 | DATA | Serial data input, MSB first, three LSBs are control bits. High-Z CMOS input. |
| 3 | LE | Load enable; on LE high the shift register is loaded into the register selected by the control bits. High-Z CMOS input. |
| 4 | CE | Chip enable. Logic low powers down the device and puts CP into three-state; logic high powers up (subject to power-down bits). |
| 5 | SW | Fast-lock switch; connect from loop filter when using fast-lock mode. |
| 6 | VP | Charge-pump power supply; must equal AVDD; decouple to ground plane close to pin. |
| 7 | CPOUT | Charge-pump output (±ICP) to external loop filter; filter output drives VTUNE. |
| 8 | CPGND | Charge-pump ground (return for CPOUT). |
| 9 | AGND | Analog ground (return for AVDD). |
| 10 | AVDD | Analog supply, 3.0 V to 3.6 V; decouple to analog ground plane close to pin; must equal DVDD. |
| 11, 18, 21 | AGNDVCO | VCO analog ground (return pins for the VCO). |
| 12 | RFOUTA+ | VCO output (programmable level; fundamental or divided). |
| 13 | RFOUTA− | Complementary VCO output. |
| 14 | RFOUTB+ | Auxiliary VCO output. |
| 15 | RFOUTB− | Complementary auxiliary VCO output. |
| 16, 17 | VVCO | VCO supply, 3.0 V to 3.6 V; decouple to analog ground plane close to pins; must equal AVDD. |
| 19 | TEMP | Temperature compensation output; decouple to ground plane close to pin. |
| 20 | VTUNE | VCO control input (from filtered CPOUT). |
| 22 | RSET | Resistor to ground sets CP current; nominal bias 0.55 V; ICP = 25.5/RSET (RSET = 5.1 kΩ → ICP = 5 mA). |
| 23 | VCOM | Internal compensation node, biased at half the tuning range; decouple to ground plane close to pin. |
| 24 | VREF | Reference voltage; decouple to ground plane close to pin. |
| 25 | LD | Lock detect output: high = PLL locked, low = loss of lock. |
| 26 | PDBRF | RF power-down: logic low mutes RF outputs (also software controllable). |
| 27 | DGND | Digital ground (return for DVDD). |
| 28 | DVDD | Digital supply; must equal AVDD; decouple to ground plane close to pin. |
| 29 | REFIN | Reference input; CMOS, nominal threshold AVDD/2, **dc equivalent input resistance 100 kΩ**; TTL/CMOS XO or ac-coupled. |
| 30 | MUXOUT | Multiplexer output (lock detect, N divider or R counter output etc.). |
| 31 | SDGND | Digital Σ-Δ modulator ground. |
| 32 | SDVDD | Digital Σ-Δ modulator supply; must equal AVDD; decouple to ground plane close to pin. |
| EP | Exposed pad | "The LFCSP has an exposed pad that must be connected to GND." |

### 1(b) Register bit positions — Figures 24–29 (pp. 16–18) and text pp. 19–22 — all **CONFIRMED**

| Item | Datasheet | Status |
|---|---|---|
| R1 phase adjust | DB28 (PH1) (Fig. 25; text p. 19) | CONFIRMED |
| R1 prescaler | DB27 (PR1) 0 = 4/5, 1 = 8/9 | CONFIRMED |
| R1 phase value | DB26:DB15 (P12..P1); "1 (recommended)" in Fig. 25 | CONFIRMED |
| R1 MOD | DB14:DB3; R1 DB31:DB29 reserved = 0 | CONFIRMED |
| R2 reference doubler | DB25 (RD2) | CONFIRMED |
| R2 RDIV2 | DB24 (RD1) | CONFIRMED |
| R2 R counter | DB23:DB14 (R10..R1), 1–1023 | CONFIRMED |
| R2 double buffer | DB13 (D1), double-buffers R4 DB22:DB20 | CONFIRMED |
| R2 CP current | DB12:DB9 (CP4..CP1) | CONFIRMED |
| R2 LDF | DB8 (U6): 0 = FRAC-N (40 cycles), 1 = INT-N (5 cycles) | CONFIRMED |
| R2 LDP | DB7 (U5): 0 = 10 ns, 1 = 6 ns | CONFIRMED |
| R2 PD polarity | DB6 (U4): 0 = negative, 1 = positive (passive filter → 1) | CONFIRMED |
| R2 power-down | DB5 (U3) | CONFIRMED |
| R2 CP three-state | DB4 (U2); counter reset DB3 (U1) | CONFIRMED |
| R2 other | DB31 reserved 0; DB30:29 noise mode (00 low noise, 11 low spur); DB28:26 MUXOUT (110 = digital lock detect) | CONFIRMED |
| R4 feedback select | DB23 (0 divided, 1 fundamental) | CONFIRMED |
| R4 RF divider | DB22:DB20; 000 ÷1, 001 ÷2, 010 ÷4, 011 ÷8, **100 ÷16**, 101 ÷32, 110 ÷64 | CONFIRMED |
| R4 band-select clock divider | DB19:DB12 (1–255) | CONFIRMED |
| R4 VCO power-down | DB11 (0 = powered up) | CONFIRMED |
| R4 MTLD | DB10 | CONFIRMED |
| R4 AUX output select | DB9 (0 divided, 1 fundamental) | CONFIRMED |
| R4 AUX output enable | DB8 | CONFIRMED |
| R4 AUX power / RF out enable / output power | DB7:6 / DB5 / DB4:3 (00 −4, 01 −1, 10 +2, 11 +5 dBm) | CONFIRMED |
| R5 reserved | DB31:DB24 = 0, DB21 = 0, **DB20:DB19 = 11**, DB18:DB3 = 0 | CONFIRMED |
| R5 LD pin mode | **DB23:DB22**: 00 low, 01 digital lock detect, 10 low, 11 high | CONFIRMED |

### 1(c) Charge-pump current (Fig. 26, ICP column at RSET = 5.1 kΩ) — **CONFIRMED**
CP4..CP1: 0000 0.31, 0001 0.63, 0010 0.94, 0011 1.25, 0100 1.56, 0101 1.88, 0110 2.19, **0111 2.50 mA**,
1000 2.81, 1001 3.13, 1010 3.44, 1011 3.75, 1100 4.06, 1101 4.38, 1110 4.69, 1111 5.00 mA.
→ **2.50 mA = code 0111 (DB12:DB9 = 0111 = decimal 7).** Table 1: RSET range 3.9–10 kΩ; high 5 mA / low 0.312 mA at 5.1 kΩ.

### 1(d) RF output network and REFIN
- Output stage (p. 14): open-collector NPN differential pair; levels −4/−1/+2/+5 dBm "using a 50 Ω resistor to AVDD and
  ac coupling into a 50 Ω load". Used single-ended: "optimum output stage consists of a shunt inductor to VVCO. The unused
  complementary output must be terminated with a similar circuit to the used output." **CONFIRMED**
- Simple output stage (p. 28, Fig. 37): 50 Ω resistor to VVCO + 100 pF series dc-block. **CONFIRMED**
- Optimum output stage (p. 29, Fig. 38): shunt RF choke to VVCO printed as **"3.9nF"** (drawn as an inductor; evidently
  3.9 nH — printed unit is a datasheet typo, treat value as NOT CONFIRMED until checked against the EVAL board),
  **1 nF** series capacitor into 50 Ω; ≈ 5 dBm for W-CDMA band 1 (2110–2170 MHz). **CONFIRMED as printed**
- Table 8 (LC balun, p. 29) rows (L1 nH / C1 pF / L2 choke nH / C2 pF / Pout dBm): 137–300 MHz 100/10/390/1000/9;
  300–460 MHz 51/5.6/180/120/10; 400–600 MHz 30/5.6/120/120/10; 600–900 MHz 18/4/68/120/10; 860–1240 MHz 12/2.2/39/10/9;
  1200–1600 MHz 5.6/1.2/15/10/9; 1600–3600 MHz 3.3/0.7/10/10/8; 2800–3800 MHz 2.2/0.5/10/10/8. **CONFIRMED** (column
  assignment from text-extraction order; spot-checked visually for L1/C1/L2).
- REFIN (Table 1, p. 3): 10–250 MHz (for f < 10 MHz slew > 21 V/µs); sensitivity 0.7 V p-p to AVDD; biased at AVDD/2;
  input capacitance 10 pF; input current ±60 µA; pin 29: dc equivalent input resistance **100 kΩ**. Doubler max REFIN
  30 MHz (p. 20). **CONFIRMED**

### 1(e) Decoupling / exposed pad
- Pins 6, 10, 16/17, 19, 23, 24, 28, 32: "Place decoupling capacitors to the ground plane as close to this pin as
  possible." **No capacitor values are stated in Rev. B.** → values NOT STATED (use EVAL-ADF4351EB1Z schematic if needed).
- EP must be connected to GND (Table 5). PCB guidance (p. 28): thermal pad on PCB at least as large as EP; ≥ 0.25 mm
  clearance to inner pad edges; thermal vias on 1.2 mm pitch, 0.3–0.33 mm diameter, plated 1 oz Cu to plug. θJA 27.3 °C/W
  (Table 4) with EP soldered. **CONFIRMED**

### 1(f) SPI timing — Table 2 (p. 5) — **CONFIRMED** (unchanged values)
t1 LE setup 20 ns min; t2 DATA-to-CLK setup 10 ns; t3 DATA-to-CLK hold 10 ns; t4 CLK high 25 ns; t5 CLK low 25 ns;
t6 CLK-to-LE setup 10 ns; t7 LE pulse width 20 ns. Logic: VINH ≥ 1.5 V, VINL ≤ 0.6 V, ±1 µA, 3.0 pF (Table 1).

### 1(g) Register writes while CE is low
- **NOT STATED for the CE pin.** The datasheet only says CE low powers the device down and three-states the CP.
- For the *software* power-down bit (R2 DB5) it states: "Input registers remain active and capable of loading and
  latching data" and register contents are lost only if supplies are removed (p. 20).
- p. 28: after power is first applied the part requires six writes (R5…R0) for the output to become active.
  Recommendation: do not rely on writes during CE low; raise CE, then write R5→R0.

### Other ADF4351 facts used by the design
Init sequence R5, R4, R3, R2, R1, R0 (p. 22). Fractional-N PFD ≤ 32 MHz (p. 22). LDF/LDP recommended 00 for frac-N,
11 for int-N (p. 20). Band select clock should be ≤ 125 kHz unless DB23 of R3 = 1 (≤ 500 kHz). KV 40 MHz/V. Supply
currents (Table 1): DIDD+AIDD 21–27 mA, IVCO 70–80 mA, IRFOUT 21–26 mA, output dividers 6–36 mA (6 mA per ÷2 stage).

---

## 2. Microchip MCP1642B-50 — DS20005253A (Rev. A, December 2014; Appendix A)

| Item | Value | Source | Status |
|---|---|---|---|
| Output ripple | **No numeric ripple value stated**; only scope waveforms (Fig. 2-15 light-load, Fig. 2-16 high-load PWM waveforms, Fig. 2-19 load transient 20→150 mA, 100 mV/div). Eq. 5-2 dV = IOUT·dt/COUT given for estimation. | pp. 9–10, 18 | NOT STATED |
| Switching frequency | fSW 0.85 / 1.0 / 1.15 MHz (min/typ/max), -50 at VIN = 2.5 V, IOUT = 65 mA | DC char. p. 5 | CONFIRMED |
| PWM / PFM | No PFM mode: "fixed-frequency, synchronous boost … At light loads … begin to skip pulses" (PWM pulse-skipping); Fig. 2-12 shows pulse-skip threshold only over IOUT 0–25 mA. At 140–225 mA it is therefore in normal fixed-frequency PWM (inference from Fig. 2-12 range). | §4.2.2 p. 15 | CONFIRMED (PWM-only); load-range inference |
| Max output current (-50) | typ. 800 mA at 3.3 V VIN, 5.0 V VOUT; > 1 A at VIN > 3.6 V | Features / DC char. | CONFIRMED |
| Soft-start time | tSS 550 µs typ (EN low→high, to 90 % VOUT, 220 Ω load, characterisation) | p. 5 | CONFIRMED |
| Input range | Start-up (-50) typ 0.9 V, max 1.8 V; operating after start-up (-50) 0.5 V typ; max VIN < VOUT ≤ 5.5 V (VIN > VOUT loses regulation; keep 200–300 mV headroom) | pp. 3–4, §5.2.1 | CONFIRMED |
| Abs max | EN, FB, VIN, VSW, VOUT to GND +6.5 V | p. 3 | CONFIRMED |
| Inductor | 2.2–6.8 µH; **4.7 µH recommended**; Table 5-2 lists e.g. Coilcraft XFL4020-472 (57 mΩ, 2.7 A), TDK B82462G4472M (40 mΩ, 1.8 A) | §5.6 | CONFIRMED |
| COUT | Table 5-1: min 10 µF, max 100 µF, X5R/X7R; 2 × 10 µF recommended for better recovery | §5.5 | CONFIRMED |
| CIN | min 4.7 µF; 10 µF for high-power / long leads | §5.4 | CONFIRMED |
| EN threshold | VIH ≥ 75 % of VIN; VIL ≤ 20 % of VIN; leakage 0.1 µA; do not float | p. 5, §3.1, §4.2.6 | CONFIRMED |
| Shutdown (B option) | true output disconnect; IQSHDN 1 µA typ | §4.1.1 | CONFIRMED |
| Quiescent (PWM) | 400 µA typ / 500 µA max (measured at VOUT) | p. 4 | CONFIRMED |
| Accuracy (-50) | ±3 % at VIN = 2.5 V; load reg 0.5 % typ (25–500 mA, VIN 3.0 V) | p. 4 | CONFIRMED |
| Power Good | 90 % threshold, 600 µs delay, open drain 0.4 V at 5 mA | p. 5 | CONFIRMED |
| Thermal | MSOP-8 θJA 211 °C/W; TSD 150 °C, 35 °C hysteresis | pp. 5–6 | CONFIRMED |

**Pinout MSOP-8, fixed-output (-50) version (Table 3-1):** 1 EN, 2 NC (VFB only on ADJ), 3 PG, 4 VOUT, 5 SW,
6 PGND, 7 SGND, 8 VIN. (EP pin 9 exists on 2×3 DFN only.) **CONFIRMED**

---

## 3. ST LDL1117S33R — DS12022 Rev 7 (22-Jan-2021)

- Order code LDL1117S33R = 3.3 V, marking LL33, SOT-223 (Table 7). **CONFIRMED**
- **Pinout SOT-223 (Table 1):** 1 GND, 2 VOUT, 3 VIN; **tab connected to VOUT**. **CONFIRMED**
- VIN 2.6–18 V operating (20 V AMR); UVLO turn-on 2.3 typ / 2.4 max, hysteresis 200 mV; IOUT 1.2 A guaranteed;
  Isc 1.5 min / 2 typ A; IQ 250 typ / 500 max µA; accuracy ±2 % (25 °C), ±3 % (−40…125 °C). **CONFIRMED (Table 4)**
- **PSRR (SVR, Table 4, VIN = VOUT+1 V, 0.5 V ripple):** 120 Hz **87 dB**, 1 kHz **80 dB**, 100 kHz **65 dB** (typ). **CONFIRMED**
  Note: cover text says "> 40 dB at 100 kHz"; Figure 18 shows lower values than the table at 100 kHz.
- Figure 18 (SVR vs frequency, curves for VOUT = 5 V and 1.2 V only, no 3.3 V curve; 100 Hz–100 kHz) — **READ FROM GRAPH**:
  VOUT = 5 V: ≈ 89 dB @ 100 Hz, ≈ 80 dB @ 1 kHz, ≈ 64 dB @ 10 kHz, ≈ 44 dB @ 100 kHz.
  VOUT = 1.2 V: ≈ 88 dB @ 100 Hz, ≈ 85 dB @ 1 kHz, ≈ 76 dB @ 10 kHz, ≈ 49 dB @ 100 kHz.
  **1 MHz: NOT STATED** (plot ends at 100 kHz).
- Output noise eN: **60 µVrms/VOUT** (10 Hz–100 kHz, IOUT = 100 mA) → ≈ 198 µVrms at 3.3 V (calculated). Fig. 19 noise
  density is for VOUT = 1.2 V / 5 V only. **CONFIRMED (table value)**
- Dropout: 350 mV typ / 600 mV max at IOUT = 1.2 A, VOUT > 2.5 V. **Dropout at lower currents NOT STATED** (only
  Fig. 12 vs temperature; no dropout-vs-current table). Spec does not apply for VOUT < 2.5 V.
- Capacitors (§6.2): CIN ≥ 1 µF; ceramic X5R/X7R suggested; suggested 1 µF in / 4.7 µF out. Stability plan (Fig. 20,
  VOUT = 5 V): COUT 1–22 µF stable for ESR@100 kHz ≈ 0.01–0.02 Ω (lower bound) up to ≈ 10 Ω; Fig. 21 (VOUT = 1.2 V):
  COUT 3.3–22 µF, ESR ≈ 0.015 Ω to ≈ 5 Ω. **READ FROM GRAPH**; no 3.3 V stability plot (NOT STATED).
- Thermal: RthJC 15 °C/W, RthJA 120 °C/W; TSD 175 °C, 25 °C hysteresis. **CONFIRMED**

---

## 4. UTC 2SC3355 (2SC3355G-AL3-R) — QW-R201-036.H

- Ordering code meaning (Ordering Information table, p. 1): **G** = Halogen-free (L = lead-free), **AL3** = **SOT-323**
  package, **R** = tape & reel. It is **not** an hFE rank code. **CONFIRMED**
- **Pinout SOT-323 (AL3): pin 1 = B, pin 2 = E, pin 3 = C.** (SOT-89 AB3: B-C-E; TO-92: B-E-C.) **CONFIRMED**
- Abs max (TA = 25 °C): VCBO 20 V, **VCEO 12 V**, VEBO 3 V, **IC 100 mA**, **PD 200 mW (SOT-323)** (500 mW SOT-89,
  600 mW TO-92), TJ +150 °C, TSTG −40…+150 °C. **CONFIRMED**
- Electrical: ICBO ≤ 1.0 µA (VCB 10 V); IEBO ≤ 1.0 µA (VEB 1 V); **hFE 50 min / 300 max** (VCE 10 V, IC 20 mA);
  **fT 7 GHz typ** (VCE 10 V, IC 20 mA); **Cre 1.0 pF max** (VCB 10 V, f 1 MHz); NF 1.1 dB typ (VCE 10 V, IC 7 mA,
  1 GHz). **CONFIRMED** (min/typ/max column assignment from PDF layout columns)
- hFE classes / rank codes: **NOT STATED** in this UTC document. Cob (vs Cre): NOT STATED. **S-parameters, noise
  parameters, |S21|² gain: NOT STATED.** Marking: graphic only (p. 2), text not extractable.

---

## 5. Diotec 1N4148W (SOD-123F) — data sheet Version 2026-06-12

- Max ratings (TA = 25 °C): **VR 75 V**, **VRRM 100 V**, Ptot 400 mW (3 mm² pads), **IFAV 150 mA (DC)**, IFRM 300 mA,
  IFSM 0.5 A (1 s) / 1 A (1 ms) / 4 A (1 µs), Tj and TS −55…+150 °C. **CONFIRMED**
- VF (Tj = 25 °C, 1N4148W): < 0.715 V @ 1 mA, < 0.855 V @ 10 mA, < 1 V @ 50 mA, < 1.25 V @ 150 mA (maximum values).
  Typical forward curve (Tj 25 °C / 125 °C) is graphical only. **CONFIRMED (limits)**
- IR: < 25 nA @ 20 V, < 1 µA @ 75 V (25 °C); < 30 µA @ 20 V, < 50 µA @ 75 V (150 °C). **CONFIRMED**
- **Cj: typ 2 pF at VR = 0 V, f = 1 MHz. Cj vs VR curve: NOT STATED.** **CONFIRMED / NOT STATED**
- **trr < 4 ns** (IF = 10 mA → IR = 10 mA → 1 mA). RthA 312 K/W. Marking W1 (1N4148W-AQ), D1/D2/W1/W2 codes. **CONFIRMED**

---

## 6. ES (Electronic Source Thailand) availability check — 2026-12-16

Prices THB excl. VAT, qty-1 tier unless noted; stock = real-time stock shown on the page at check time.

### 6(a) 47 µF for the LDO-input damping branch

| ES P/N | MPN | Mfr | Description | Stock | Price | Page |
|---|---|---|---|---|---|---|
| 0160-0237-1 | **GRM32ER61C476ME15L** | Murata | 47 µF 16 V ±20 % X5R, 1210 (3225) | **24,752** | **7.46** | detail.asp?Prod=016002371 |
| 0160-0879-1 | GRM32EC81C476ME15L | Murata | 47 µF 16 V ±20 % X6S, 1210, 105 °C | 1,699 | 7.19 | af.asp listing (keyword 47UF, ceramic) |
| 0082-0257-5 | CL31A476MPHNNNE | Samsung | 47 µF 10 V ±20 % X5R, 1206 | 11 | 5.83 | af.asp listing |
| 0092-0472-6 | TAJB476K010RNJ | KYOCERA AVX | Tantalum 47 µF 10 V ±10 %, case B 3528-21 | 485 (2,000 due 15/01/27) | 8.32 (5–24 pcs, MOQ 5) | detail.asp?Prod=009204726 |

- ESR: **not shown on any ES page** (NOT CONFIRMED). The MLCCs have very low ESR, so a damping branch needs the series
  resistor below; the TAJ tantalum carries its own ESR (value must be taken from the KYOCERA AVX TAJ datasheet —
  NOT CONFIRMED here). Other 47 µF tantalums on ES are 6.3 V only (TAJA476M006RNJ, F930J476MBA).
- Note: X5R 16 V 1210 loses capacitance under 5 V DC bias (Murata DC-bias data not checked — NOT CONFIRMED).

### 6(b) 0.15 Ω (and nearest) resistor

| ES P/N | MPN | Mfr | Size / rating | Stock | Price | Note |
|---|---|---|---|---|---|---|
| 0842-0054-7 | **KRL2012E-C-R150-F-T5** | Susumu | 0.15 Ω ±1 %, 0805 (2012), 1 W | **40** | **3.54** | best exact-value 0805 |
| 0842-0029-8 | KRL1220E-M-R150-F-T5 | Susumu | 0.15 Ω ±1 %, listed 0805 (2012) (wide-terminal 1220), 1/2 W | 30 | 2.67 | |
| 0176-0833-8 | MCR10EZHFLR150 | ROHM | 0.15 Ω ±1 %, 0805, 1/4 W | **1** | 1.48 | stock too low |
| 0842-0043-2 | KRL1632E-M-R150-F-T5 | Susumu | 0.15 Ω ±1 %, 1206, 3/4 W | 45 | 4.17 | |
| 0842-0077-9 | KRL3216E-C-R150-F-T5 | Susumu | 0.15 Ω ±1 %, 1206, 1.5 W | 12 | 5.53 | |
| 0842-0045-6 | KRL1632E-M-R220-F-T5 | Susumu | 0.22 Ω ±1 %, 1206, 3/4 W | 4,992 | 4.97 | nearest high-stock alt |
| 0176-0790-8 | LTR18EZPFLR220 | ROHM | 0.22 Ω ±1 %, 1206, 1 W | 3,374 | 3.99 | |
| 0150-3917-1 | 1206W4J022KT5E | UniOhm | 0.22 Ω ±5 %, 1206, 1/4 W | 6,565 | 0.61 | |
| 0842-0030-3 | KRL1220E-M-R220-F-T5 | Susumu | 0.22 Ω ±1 %, 0805, 1/2 W | 15 | 2.75 | |

- Listings: vp.asp?keyword=R15 / 0.15 / R22 / 0.2 (catc=020006002, SMT Resistor). No 0603 low-ohm (0.1–0.22 Ω) part
  was found; 0.1 Ω search returned only 2512 parts on page 1 (not exhaustively paged — NOT CONFIRMED for 0.1 Ω 0805).
- Promo item Prod=029006455 ignored.
