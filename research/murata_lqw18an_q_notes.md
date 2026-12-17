# Murata LQW18AN inductors: Q, L and SRF at 146.85 MHz

Parts (as sold by Electronic Source Thailand): **LQW18AN33NJ10D** (33 nH ±5 %) and **LQW18AN56NG00D** (56 nH ±2 %).
Accessed: 2026-12-16. Only official Murata sources were used (pim.murata.com / pimapi.murata.com, which is where murata.com product pages redirect).
Status: S-parameter values are **Murata typical data**, extracted here. They are not measured on our hardware.

## 1. Sources

| # | Document / file | URL | Revision / date | SHA-256 |
|---|---|---|---|---|
| S1 | Product page LQW18AN33NJ10D | https://www.murata.com/en-us/products/productdetail?partno=LQW18AN33NJ10D → https://pim.murata.com/en-us/pim/details/?partNum=LQW18AN33NJ10D | live page, 2026-12-16 | n/a (rendered page) |
| S2 | Product page LQW18AN56NG00D | https://pim.murata.com/en-us/pim/details/?partNum=LQW18AN56NG00D | live page, 2026-12-16 | n/a |
| S3 | Reference specification "LQW18AN□□□□10□ REFERENCE SPECIFICATION" (CHIP COIL for Consumer & Industrial equipment) | https://pim.murata.com/asset/pim4/inductor/JELF243A-0026_PDF_INDUCTOR?lastModifiedDatetime=20251223164305 | Spec No. JELF243A_0026U-01, 12 pp, PDF dated 2025-09-19 | d55e431bffc965654324c849457ad3ac8398ba130bd706b3af5de2cf5a181884 |
| S4 | Reference specification "LQW18AN□□□□00□ REFERENCE SPECIFICATION" | https://pim.murata.com/asset/pim4/inductor/JELF243A-0024_PDF_INDUCTOR?lastModifiedDatetime=20251223164305 | Spec No. JELF243A_0024AC-01, 14 pp, PDF dated 2025-09-19 | be795e7f314706838324684ee7d5f5694f8c68ee5a3351556dae6190fded697a |
| S5 | Part Numbering (RF inductors) | https://pim.murata.com/asset/pim4/inductor/PARTNUMBERING_LQ3E_PDF_INDUCTOR?lastModifiedDatetime=20250708075915 | PDF dated 2025-03-13 | cf4d0bda760a15510259017f0ee28ecf6fa81fb79d6283a42d9dc26c1f0bbea6 |
| S6 | Reference Data LQW18AN_10 (typ. Q 800 MHz–2.4 GHz, E4991A & 16197A) | https://pim.murata.com/asset/pim4/inductor/RD_LQW18AN_10E_PDF_INDUCTOR?lastModifiedDatetime=20250708075454 | PDF dated 2013-12-16 | a661581b48b1e1adb9ec5ce844b335a04680d0a6497b24513478c5c9c3faf7e9 |
| S7 | Reference Data LQW18AN_00 | https://pim.murata.com/asset/pim4/inductor/RD_LQW18AN_00E_PDF_INDUCTOR?lastModifiedDatetime=20250708075447 | PDF dated 2013-12-16 | 20b7c6f04aa4f38647840fcb0f370385c83d3f8b3dc443aaf3448b260f7e8e1f |
| S8 | S-parameters LQW18AN33NJ10 → `models/murata/LQW18AN33NJ10.s2p` | https://pimapi.murata.com/public/api/pim/v1/characteristics/search/s-parameter?partNum=LQW18AN33NJ10%23&productCategoryId=inductor&languageRegion=en-us | header: "Measured in Series Mode Connection", 50 MHz–20 GHz, 401 log points, RI, 50 Ω | d46f57de1db36754d3b2c8e9304d2180080643b0f9ba6a7b5d55aa643bce845c |
| S9 | S-parameters LQW18AN56NG00 → `models/murata/LQW18AN56NG00.s2p` | same API, partNum=LQW18AN56NG00%23 | same format | bb224c2269a30b8b00413dfe49e160d698f939afe18d25f0033528dd5ffc7306 |
| S10 | S-parameters LQW18AN33NJ00, a sibling used only for comparison → `models/murata/LQW18AN33NJ00.s2p` | same API, partNum=LQW18AN33NJ00%23 | same format | 65b616627c4682eaa6bfb29eebc0d1c6fc75319d84078dd3bc07b5d6ea482b2b |
| S11 | Q-frequency chart images (product page "Product Data") | https://pim.murata.com/asset/pim4/inductor/Q_LQW18AN33NJ10_PNG_INDUCTOR , .../Q_LQW18AN56NG00_PNG_INDUCTOR | 2025-07-08 | b235a400…2232b1 / 0d5ab727…6b19c7be |

The API returns the S2P file without a filename (Content-Type application/json, no Content-Disposition). We named the local files after the part number in each file's own header (`!Murata Part Number: …`).
The S-parameter data and the reference spec / SimSurfing data are per **base part number** (LQW18AN33NJ10#, LQW18AN56NG00#), where "#" is the packaging code. They therefore apply exactly to the …D (180 mm reel) parts that ES sells. **No sibling-MPN substitution was needed.**

## 2. Suffix analysis (S5, S3, S4, S1, S2)

Murata part-number positions are LQ | W | 18 | A | N | 33N | J | **1 / 0** (8th position, Features) | **0** (9th position, Electrode) | **D** (Packaging):

- **8th position, Features**: `0` = Standard Type (LQG/LQP/LQW/LQH). `1` = "High-Q or Low DC Resistance" (LQW04A/15A/15C/18A/2BH).
- **9th position, Electrode**: `0` = Sn (LQWppA). Both parts are the same here.
- **Packaging**: `D` = paper taping, ø180 mm reel (4000 pcs). Other codes are J = ø330 mm reel and B = bulk. Packaging does not affect electrical data.

So "…10D" and "…00D" are **two different product series** (LQW18AN_10 "High Q, Low DC Resistance Type" vs LQW18AN_00 "Wound Type"). They have separate reference specifications and **different RF characteristics**. They are not packaging variants of each other. Comparison at the same 33 nH J value:

| | LQW18AN33NJ10D (S3) | LQW18AN33NJ00D (S4) |
|---|---|---|
| Q min @ 250 MHz | 42 | 40 |
| DCR max | 0.132 Ω | 0.23 Ω |
| SRF min | 2500 MHz | 3200 MHz |
| Rated current | 550 mA | 420 mA |
| S2P Q @ 146.85 MHz | 45.5 | 31.3 |

For 56 nH, the ES part LQW18AN56NG00D belongs to the _00 series. The S3 table for the _10 series ends at 33 nH, so no 56 nH _10 part exists.

## 3. Extraction method

- File header (S8/S9): "These Parameters are Measured in Series Mode Connection", with the device in series between port 1 and port 2. Z0 = 50 Ω.
- Series formula: **Z = 2·Z0·(1 − S21)/S21**. Cross-check: Z = 2·Z0·S11/(1 − S11) agrees to < 5e-14 relative error. The files are exactly reciprocal and symmetric, with S11 + S21 = 1, i.e. an ideal series element. This suggests the data were de-embedded or post-processed.
- L = Im(Z)/(2πf). Q = Im(Z)/Re(Z). SRF = linear-interpolated zero crossing of Im(Z), cross-checked against the |Z| peak.
- Values at 146.85 MHz are interpolated against log(f) between grid points. The grid step is about 1.5 % per point.
- Tools: Python 3.14, scikit-rf 2.3.0, numpy. Scripts were run from the scratchpad and nothing downloaded was executed.
- CSV: `research/models/murata/lqw18an_q_vs_f.csv` has columns part,f_Hz,L_nH,Q. It holds every S2P grid point from 50 to 600 MHz, plus an interpolated row at 146.85 MHz, for the two ES parts.

## 4. Results

| Part | L @146.85 MHz | Q @146.85 MHz | Q @ datasheet test f (S2P) vs Q min | SRF (S2P, Im Z = 0) | SRF min (datasheet) | DCR max | I rated | L @100 MHz (S2P) |
|---|---|---|---|---|---|---|---|---|
| **LQW18AN33NJ10D** | **32.5 nH** | **45.5** | 63.4 @ 250 MHz vs min 42: **PASS** | 4.67 GHz (\|Z\| peak 4.68 GHz) | 2500 MHz | 0.132 Ω | 550 mA | 32.67 nH |
| **LQW18AN56NG00D** | **54.6 nH** | **35.8** | 42.0 @ 200 MHz vs min 38: **PASS** | 3.94 GHz (\|Z\| peak 3.97 GHz) | 2400 MHz | 0.35 Ω | 360 mA | 54.88 nH |
| (LQW18AN33NJ00D, comparison only) | 32.2 nH | 31.3 | 40.5 @ 250 MHz vs min 40 (marginal) | 3.59 GHz | 3200 MHz | 0.23 Ω | 420 mA | 32.40 nH |

Datasheet facts:
- S3 p.2 has the 33NJ10D table row. S3 p.3 §7: L is measured at 100 MHz and Q at 250 MHz with an E4991A + 16197A fixture at about 0 dBm. SRF is measured with an N5230A.
- S4 p.3 has the 56NG00D row. S4 §7.1 gives the Q test frequency as 200 MHz for 43–68 nH.
- Rated current (S3/S4 §7.5) is defined by a temperature rise of ≤ 20 °C and an L change within ±10 %.
- The product pages S1/S2 give the same values.

Other S2P points:
- 33NJ10: Q = 28.8 @ 50 MHz, 38.0 @ 100 MHz. Q max is about 122 near 940 MHz.
- 56NG00: Q = 21.6 @ 50 MHz, 29.7 @ 100 MHz. Q max is about 61 near 760 MHz.

Independent cross-check against Murata's own Q-f chart images (S11; E4991A-type data, read by eye to about ±3):
- 33NJ10: Q ≈ 42 at 150 MHz, against 45.5 from the S2P.
- 56NG00: Q ≈ 40 at 150 MHz, against 35.8 from the S2P.
- At 146.85 MHz the two Murata sources agree within about ±10 %.
- **Suggested design values: Q ≈ 42 (33 nH) and Q ≈ 36 (56 nH).** For each part this is the lower of the two Murata typical figures.

## 5. NOT CONFIRMED / caveats

1. **Fixture / de-embedding of the S2P is not documented.** Apart from the "series mode" note, the header has no information on the test board, the reference plane or the processing. The two Murata typical sources also disagree at UHF:
   - At 800 MHz, the S6/S7 Reference Data (E4991A & 16197A) give Q_typ = 78 for 33N_00 and 80 for 56N_00.
   - At the same frequency the S2P gives 50 and 61.
   - The chart SRF for 56NG00 is about 2.9 GHz, against 3.94 GHz from the S2P.
   - At 146.85 MHz the disagreement is much smaller (about ±10 %).
2. **SRF:** the SRF extracted from the S2P (4.67 GHz / 3.94 GHz) is well above the datasheet minimum (2.5 / 2.4 GHz). Use the datasheet minimum for guaranteed margin. The S2P SRF is a typical value in Murata's S2P fixture condition.
3. The S6 (LQW18AN_10) Reference Data row for 33N could not be reliably column-parsed from the PDF text: the values do not fall monotonically as the SRF approaches. It is not used.
4. All figures are Murata *typical* data at about 0 dBm and room temperature. There is no lot-to-lot spread, no PCB pad effect and no temperature or power dependence. Q min (S3/S4) is the only guaranteed figure, and it is given only at 250 / 200 MHz. **No guaranteed Q at 146.85 MHz is published.**
5. The 56NG00 typical L at 100 MHz is 54.88 nH (−2.0 % from nominal). This is at the edge of the ±2 % G tolerance in this typical dataset. The tolerance applies to production parts measured per S4 §7.1.

## 5. Added 2026-12-16 (Phase C, RK-31)

| # | File | URL | Header | SHA-256 |
|---|---|---|---|---|
| S12 | `models/murata/LQW2BASR56J00.s2p` (560 nH choke, ES LQW2BASR56J00L) | https://pimapi.murata.com/public/api/pim/v1/characteristics/search/s-parameter?partNum=LQW2BASR56J00%23&productCategoryId=inductor&languageRegion=en-us | "Measured in Series Mode Connection", 50 MHz–20 GHz, 401 points | c4e2600c8868fad5c349b65c0c8928e525e8026fe4d9618322590728ed5b24d5 |
| S13 | `models/murata/LQW18AN47NG00.s2p` (47 nH, ES LQW18AN47NG00D; candidate in the LPF-C7E search) | same API, partNum=LQW18AN47NG00%23 | same format | 60c141a2de5e85cd8619b76928fe3957f10b9876a41a1f2b7d4416ad260b57c9 |

Extracted (same method as §3): LQW2BASR56J00 L 572.6 nH at 50 MHz; at f0 Z = 13.9 + j579.5 Ω (Q 41.7); at 2f0 Z = 89.8 + j1832 Ω
(Q 20.4); SRF (Im Z = 0) 438.7 MHz typical, i.e. ≈ 3f0. The ES listing gives SRF 270 MHz (minimum); both are used as corners
in `simulation/rf_chain`. LQW18AN47NG00: 46 nH, Q 33.7 at f0; SRF 3.36 GHz.
