# Source register

Accessed 2026-12-15. **Access limitation:** analog.com pages and PDFs could not be opened directly from this machine (connection timeouts/resets). ADF4351 facts below come from **web-search excerpts of the official ADI documents**. They are marked *excerpt*. Before design freeze, someone with working access must re-read each fact in the PDF and record the page/table number.

Fact status: **confirmed (excerpt)** = text seen in an excerpt of an official ADI document · **not confirmed** = not seen in any official text · **course** = Design Instruction PDF read in full.

## Course

| ID | Title | Publisher | Revision / date | Location | Claims supported |
|---|---|---|---|---|---|
| S-01 | Design Instruction — CubeSat RF Downlink Prototype | KMUTNB TA | v1.0, 28 Nov 2026, 14 pp, SHA-256 d474915f…0653a | docs/source/Design_Instruction_v1.0_2026-11-28.pdf | R-01..R-12, GS interface, App. B procedure, App. C TBS (all pages read, including images) |
| S-02 | Master Brief V2.1 | Project owner | V1.0 + V2.0 + V2.1 amendments, 15 Dec 2026 | CubeSat_CW_Transmitter_Claude_Code_Brief_V2.1.md | Owner choices, workflow, gates |

## Analog Devices (official)

| ID | Document | URL | Revision | Status |
|---|---|---|---|---|
| S-10 | ADF4351 data sheet, "Wideband Synthesizer with Integrated VCO" | https://www.analog.com/media/en/technical-documentation/data-sheets/adf4351.pdf | Rev. B (search-index title). The Rev. B date was garbled in the excerpt and is **not confirmed**; the change was to the PFD parameter in Table 1 | Not downloaded; excerpts only |
| S-11 | ADF4351 data sheet, Rev. A (ADI document hosted by Mouser) | https://www.mouser.com/datasheet/2/609/ADF4351-1502750.pdf | Rev. A (1/2017) | Excerpts only; used to cross-check |
| S-12 | ADF4350/ADF4351 Cheat Sheet v1 (ADI FAQ) | https://www.analog.com/media/en/technical-documentation/frequently-asked-questions/ADF4350_ADF4351_Cheat_Sheet_v1.pdf | v1 | Excerpts |
| S-13 | UG-435, EVAL-ADF4351 user guide | https://www.analog.com/media/en/technical-documentation/user-guides/ug-435.pdf | not recorded | Excerpts |
| S-14 | ADIsimPLL | https://www.analog.com/en/lp/resources/adisimpll.html | V5.90 listed | Free, Windows; **not installed** |
| S-15 | ADF4351 product page | https://www.analog.com/en/products/adf4351.html | — | Excerpts |

### ADF4351 facts used in the design

| Fact | Value | Source | Status |
|---|---|---|---|
| Orderable parts | ADF4351BCPZ, ADF4351BCPZ-RL7; 32-lead LFCSP (CP-32-7) | S-10 ordering guide | confirmed (excerpt); body size not confirmed |
| Temperature range | −40 to +85 °C | S-10 | confirmed (excerpt) |
| Supplies | 3.0–3.6 V; VP must equal AVDD | S-10 | confirmed (excerpt) |
| Supply current | DIDD+AIDD 21 mA typ / 27 max; IVCO 70 / 80 mA; IRFOUT 21 / 26 mA; sleep 7 µA / 10 µA | S-10, S-11 | confirmed (excerpt) → about 112 mA typ, 133 mA max on 3.3 V |
| Logic inputs | VINH 1.5 V min, VINL 0.6 V max, ±1 µA, 1.8 V compatible | S-10 Table 1 | confirmed (excerpt) |
| Digital I/O absolute maximum | −0.3 V to VDD + 0.3 V | S-10 | confirmed (excerpt) → **a 5 V Nano cannot drive the inputs directly** |
| MUXOUT | VOH = DVDD − 0.4 V at 500 µA; VOL 0.4 V | S-10 | confirmed (excerpt) |
| SPI timing | t1 20, t2 10, t6 10, t7 20 ns min; t3 10, t4 25, t5 25 ns (from Rev. 0/A, missing from Rev. B excerpt) | S-10/S-11 | partly confirmed |
| REFin | 10–250 MHz; 30 MHz maximum with the doubler; 0.7 V p-p minimum; biased at AVDD/2 so AC coupling is used; 10 pF | S-10/S-11 | confirmed (excerpt) |
| PFD maximum | 32 MHz fractional-N; 45 MHz integer-N (Rev. A); Rev. B changed this parameter | S-10/S-11 | 32 MHz confirmed; the Rev. B integer-N figure is not confirmed |
| Band-select clock | ≤ 125 kHz in normal mode (80 µs); ≤ 500 kHz in fast mode (R3 DB23 = 1, 20 µs) | S-10, S-12 | confirmed (excerpt) |
| VCO / dividers | 2200–4400 MHz; ÷1 to ÷64; output 35–4400 MHz | S-10, S-15 | confirmed (excerpt); the code for ÷16 is not confirmed |
| Output power | R4 DB4:3 = −4/−1/+2/+5 dBm | S-10 | confirmed (excerpt) |
| INT/MOD | 4/5 prescaler INT 23–65535; 8/9 prescaler INT 75–65535 (required above 3.6 GHz); MOD 2–4095 | S-10 | confirmed (excerpt) |
| Charge pump | I_CP = 25.5 / RSET; RSET 5.1 kΩ → 5.0 mA max, 0.312 mA min; R2 DB12:9 | S-10 | confirmed (excerpt). **Code 7 = 2.50 mA is NOT confirmed in ADI text** (assumed linear step) |
| Kvco | 40 MHz/V | S-10 | excerpt only, operating point not stated; tuning range 0.5–2.5 V unverified |
| Write order | R5 → R0 | S-10, S-12 | confirmed (excerpt) |
| R5 DB20:19 = 11 | reserved pattern | — | **not confirmed** |
| R1 phase bits, R2 doubler/RDIV2/R counter/LDF/LDP/PD/PDN, R4 VCO-PD/MTLD/AUX select/AUX enable | bit positions | — | **not confirmed** (the generator uses the standard map; re-check against the PDF) |
| RF output stage | open-collector differential; pull-up through a shunt inductor (preferred) or 50 Ω to VVCO; terminate the unused output the same way | S-10 | confirmed (excerpt) |
| Phase-noise floor | −221 / −220 dBc/Hz normalized (ABP 3 / 6 ns) | preliminary sheet only | not confirmed for Rev. B |
| EVAL board (reference only; project now uses 32 MHz) | 25 MHz TCXO, 25 MHz PFD, loop BW about 35 kHz | S-13 | confirmed (excerpt); component values not confirmed |

## Microchip / Arduino

| ID | Fact | Status |
|---|---|---|
| S-20 | ATmega328P VIH = 0.6·VCC (3.0 V at 5 V), so a 3.3 V LD/MUXOUT into the Nano is marginal | Datasheet not re-read in this session: **not confirmed** |

## Standards (from the course reference list)

ITU-R SM.329-13 (2024) and SM.1539-2 (2024); NBTC NTC TS 1018-2550. Cited by the course; not yet read.

## Update 2026-12-16: full datasheets obtained (`research/datasheet_notes_batch2.md`; PDFs in `research/datasheets/`)

ADF4351 **Rev. B** (12/2026; the change was the PFD parameter in Table 1), 30 pp, read in full. Every register field previously marked **not confirmed** is now **CONFIRMED** in the register-map figures:
- **R1:** phase adjust DB28; phase DB26:15.
- **R2:** doubler DB25; RDIV2 DB24; R counter DB23:14; double buffer DB13; LDF DB8; LDP DB7; PD polarity DB6; power-down DB5.
- **R4:** VCO power-down DB11; MTLD DB10; AUX select/enable DB9/DB8; RF divider ÷16 = 100.
- **R5:** DB20:19 = 11; LD mode DB23:22.

Other datasheet facts:
- **Charge pump:** code 0111 = **2.50 mA** at RSET 5.1 kΩ (confirmed).
- **PFD:** 32 MHz maximum in frac-N.
- **REFIN:** 100 kΩ dc, 10 pF, 0.7 V p-p up to AVDD.
- **SPI timing:** t1 20, t2 10, t3 10, t4 25, t5 25, t6 10, t7 20 ns (minimums).
- **Pin table:** Table 5, pp. 7–8 (32 pins + EP).
- **Writes with CE low:** not stated. The firmware rewrites R5→R0 after CE goes high, which is safe.
- **Decoupling:** no capacitor values are given, so the schematic values are PROPOSED.

Also read: Microchip MCP1642B/D DS20005253A; ST LDL1117 DS12022 Rev 7; UTC 2SC3355 QW-R201-036.H; Diotec 1N4148W (2026-06-12).
