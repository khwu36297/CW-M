# ES (Electronic Source Thailand) stock check: 2026-12-16

- Supplier: https://www.es.co.th only (ES-only rule; ADF4351 exception ECR-002 is not part of this check).
- Method: server-rendered pages fetched on 2026-12-16 (~07:20–08:10 ICT). Pages used: keyword search (`tabs.asp`/`vp.asp`), full category dumps (`af.asp`, all pages) and product detail (`detail.asp?Prod=<ES P/N without dashes>`). The unrelated promo item (Prod=029006455) was ignored.
- Stock is the total real-time stock (Ratchaphruek + Ban Mo). Price is THB per piece excluding 7 % VAT at the first price break shown, with the break quantity (MOQ) in brackets.
- Source column: **D** = product detail page fetched; **L** = category or search listing row only (stock and first-break price from the listing).
- Status: VERIFIED-LISTED (listed, stock > 0), LISTED-OUT-OF-STOCK (listed, stock 0), NOT FOUND (no exact part or value is listed), UNVERIFIED (not confirmed on a fetched page).
- Caveat: ES keyword search misses some parts. For example, `MMBT3904` returned nothing until the parent category was listed. NOT FOUND results were therefore cross-checked against full category listings or the category's value facet. That covers ceramic capacitors (820 items), film capacitors (208), fixed inductors (143), transistors (373), Royalohm 0603 1 % resistors (121), fuses (295), fuse holders, ferrite beads, coax connectors, antenna cable, slide and toggle switches, Schottky diodes and single-conductor wire.
- URL pattern: `https://www.es.co.th/detail.asp?Prod=` + ES P/N without dashes. For example, 0160-1354-1 becomes `Prod=016013541`.

## A. PLL loop filter (ADF4351)

| Item | ES P/N | MPN (Mfr) | Package/specs | Stock | Price (THB ex-VAT, first break) | Status |
|---|---|---|---|---|---|---|
| C1 4.7 nF C0G 0603/0805 | n/a | n/a | No 4.7 nF C0G in 0603 or 0805 is listed. The ceramic value facet does list 4.7 nF, but only as X7R, safety caps or a 630 V C0G 1206. | n/a | n/a | NOT FOUND |
| C1 nearest: 4.7 nF C0G 1206 | 0169-0184-1 | CGA5F4C0G2J472J085AA (TDK) | 1206, C0G, ±5 %, 630 V | 2 | 16.72 (1) | VERIFIED-LISTED (D), stock too low |
| C1 nearest: 5.6 nF C0G 0603 | 0169-0253-3 | CGA3E2C0G1H562J080AE (TDK) | 0603, C0G, ±5 %, 50 V | 345 | 8.30 (1) | VERIFIED-LISTED (D) |
| C1 nearest: 2.2 nF C0G 0805 (2 in parallel = 4.4 nF) | 0328-0180-4 | 0805N222J500CT (Walsin) | 0805, NP0, ±5 %, 50 V | 11,668 | 0.44 (10) | VERIFIED-LISTED (D) |
| C1 alt (not C0G) | 0328-0020-7 | 0603B472J500CT (Walsin) | 0603, **X7R**, ±5 %, 50 V | 12,213 | 0.22 (50) | VERIFIED-LISTED (D), dielectric does not meet spec |
| C3 680 pF C0G 0603/0805 | n/a | n/a | No 680 pF C0G in 0603 or 0805. Only 0603 X7R (06035C681KAT2A, 21 pcs) is listed. | n/a | n/a | NOT FOUND |
| C3 nearest: 680 pF C0G 1206 | 0160-0373-9 | GRM31B5C2J681JW01L (Murata) | 1206, C0G, ±5 %, 630 V | 2,810 | 2.02 (5) | VERIFIED-LISTED (D) |
| C3 nearest: 680 pF C0G 0402 | 0160-1236-4 | GCM1555C1H681JA16D (Murata) | 0402, C0G, ±5 %, 50 V | 10,000 | 0.14 (50) | VERIFIED-LISTED (D) |
| C3 nearest values 0603 C0G | 0328-0184-2 | 0603N471J500CT (Walsin) | 470 pF, 0603, NP0, 50 V | 50,850 | 0.19 (50) | VERIFIED-LISTED (D) |
| C3 nearest values 0805 C0G | 0328-0218-3 | 0805N561J500CT (Walsin) | 560 pF, 0805, NP0, 50 V | 9,717 | 0.30 | VERIFIED-LISTED (L) |
| C2 150 nF C0G | n/a | n/a | No 150 nF C0G (or any SMD 150 nF ceramic) is listed. | n/a | n/a | NOT FOUND |
| C2 150 nF film, SMD | n/a | n/a | No SMD PPS/PEN/PP film at 150 nF. No Panasonic ECHU/ECW is listed. | n/a | n/a | NOT FOUND |
| C2 option 1 (film, THT, low voltage coefficient) | 0771-0132-8 | C322J154J60C000 (Faratronic) | 150 nF ±5 %, 630 V, metallized **PP**, THT, 15 mm pitch, 17.5×13.5×7.5 mm | 1,748 | 9.50 (1) | VERIFIED-LISTED (D) |
| C2 option 2a (100 nF film, SMD, PEN), paralleled with 2b | 0306-0198-7 | LDEDB3100JA0N00 (KEMET) | 100 nF ±5 %, 63 V, **PEN film**, SMD 1210 | 2,038 | 24.52 (1) | VERIFIED-LISTED (D) |
| C2 option 2b (47 nF C0G); 2a + 2b = 147 nF | 0160-1359-1 | GRM31M5C1H473JA01L (Murata) | 47 nF ±5 %, 50 V, C0G, 1206 | 5,290 | 2.41 (10) | VERIFIED-LISTED (D) |
| C2 option 3 (PET film, THT) | 0771-0003-5 | C242A184J2SA201 (Faratronic) | 180 nF ±5 %, 100 V, metallized polyester, 5 mm pitch | 23,653 | 2.75 (5) | VERIFIED-LISTED (D), value is 180 nF |
| C2 X7R fallback | 0160-1297-4 | RCER71H154K1K1H03B (Murata) | 150 nF ±10 %, 50 V, **X7R**, radial 5 mm | 371 | 5.41 (1) | VERIFIED-LISTED (D), **voltage-coefficient risk** |
| R2 240 Ω 1 % 0603 | n/a | n/a | Not listed: Royalohm 0603WAF (121 items) has no 240 Ω, and the ROHM MCR03/Yageo RC0603/Panasonic ERJ-3EKF lines are also checked. | n/a | n/a | NOT FOUND |
| R2 nearest | 0176-1835-9 | MCR03EZPFX2320 (ROHM) | 232 Ω 1 %, 0603, 1/10 W | 400 | 0.09 (100) | VERIFIED-LISTED (D) |
| R2 nearest | 0150-2399-9 | 0603WAF2200T5E (Royalohm) | 220 Ω 1 %, 0603 | 33,439 | 0.06 (100) | VERIFIED-LISTED (D) |
| R2 other neighbours | 0150-2639-0 / 0150-3636-7 | 0603WAF3000T5E (300 Ω) / 0603WAF2000T5E (200 Ω) (Royalohm) | 0603 1 % | 8,811 / 46,912 | 0.06 | VERIFIED-LISTED (L) |
| R3 1.6 kΩ 1 % 0603 | n/a | n/a | Not listed in 0603 1 % | n/a | n/a | NOT FOUND |
| R3 nearest (exact value, 0805) | 0150-2270-9 | 0805W8F1601T5E (Royalohm) | 1.6 kΩ 1 %, **0805**, 1/8 W | 10,427 | 0.10 (100) | VERIFIED-LISTED (D) |
| R3 nearest (exact value, 5 %) | 0150-4272-6 | 0603WAJ0162T5E (Royalohm) | 1.6 kΩ **5 %**, 0603 | 18,915 | 0.05 (100) | VERIFIED-LISTED (D) |
| R3 nearest (0603 1 %) | 0176-1829-4 | MCR03EZPFX1621 (ROHM) | 1.62 kΩ 1 %, 0603 | 9,000 | 0.09 (100) | VERIFIED-LISTED (D) |
| R3 nearest (0603 1 %) | 0150-4251-8 | 0603WAF1651T5E (Royalohm) | 1.65 kΩ 1 %, 0603 | 18,290 | 0.08 (100) | VERIFIED-LISTED (D) |

## B. Filters

| Item | ES P/N | MPN (Mfr) | Package/specs | Stock | Price | Status |
|---|---|---|---|---|---|---|
| 27 nH 0603 ±2 % (LQW18AN27N*) | n/a | n/a | No 27 nH exists at ES in any series (fixed-inductor inductance facet: …22 nH, 33 nH…). The LQW18 family has 12 items, none at 27 nH. | n/a | n/a | NOT FOUND |
| 27 nH nearest | 0160-1065-3 | LQW18AN33NJ10D (Murata) | 33 nH ±5 %, 0603, 550 mA, SRF 2.5 GHz | 13,071 | 2.34 | VERIFIED-LISTED (L) |
| 27 nH nearest | 0160-1066-5 | LQW18AN11NG00D (Murata) | 11 nH ±2 %, 0603 (for a series combination, e.g. 11 + 16) | 11,210 | 2.24 | VERIFIED-LISTED (L) |
| 22 nH (facet value) | n/a | 22 nH appears in the fixed-inductor facet, but no part was identified | n/a | n/a | n/a | UNVERIFIED |
| 56 nH 0603 ±2 % | 0160-1354-1 | LQW18AN56NG00D (Murata) | 56 nH ±2 %, 0603, 360 mA, DCR 0.35 Ω, SRF 2.4 GHz | 2,670 | 1.95 (10) | VERIFIED-LISTED (D) |
| 10 pF C0G 0603 | 0082-0168-1 | CL10C100JB8NNNC (Samsung) | 0603, C0G, ±5 %, 50 V | 19,701 | 0.33 (100) | VERIFIED-LISTED (D) |
| 18 pF C0G 0603 (Samsung CL10C180) | n/a | CL10C180JB8NNNC | Not listed | n/a | n/a | NOT FOUND |
| 18 pF alternative | 0306-0077-8 | C0603C180J5GACTU (KEMET) | 0603, C0G, ±5 %, 50 V | 7,812 | 0.34 (100) | VERIFIED-LISTED (D) |
| 22 pF C0G 0603 | 0082-0200-6 | CL10C220JB8NNNC (Samsung) | 0603, C0G, ±5 %, 50 V | 27,909 | 0.22 (100) | VERIFIED-LISTED (D) |
| 24 pF C0G 0603 | n/a | CL10C240JB8NNNC | Not listed. No 24 pF in any ceramic (facet: 22 pF, 27 pF). | n/a | n/a | NOT FOUND |
| 24 pF nearest | 0082-0200-6 / 0328-0173-7 | CL10C220JB8NNNC (22 pF) / 0603N270J500CT (Walsin, 27 pF) | 0603 C0G 50 V | 27,909 / 12,814 | 0.22 / 0.11 (100) | VERIFIED-LISTED (D) |
| 24 pF by parallel | 0328-0251-1 + n/a | 0603N200F500CT (20 pF ±1 %) + 3.9 pF CL10C3R9BB8NNNC (0082-0270-7) | 0603 C0G | 6,122 / 10,203 | 0.31 (10) / 0.19 | VERIFIED-LISTED (D/L) |
| 33 pF C0G 0603 (Samsung CL10C330) | n/a | CL10C330JB8NNNC | Not listed | n/a | n/a | NOT FOUND |
| 33 pF alternative | 0328-0211-9 | 0603N330J500CT (Walsin) | 0603, NP0, ±5 %, 50 V | 22,827 | 0.20 (100) | VERIFIED-LISTED (D) |

## C. RF switch driver

| Item | ES P/N | MPN (Mfr) | Package/specs | Stock | Price | Status |
|---|---|---|---|---|---|---|
| 680 nF X7R 0603/0805 | n/a | n/a | No 680 nF ceramic at ES (facet goes 0.47 µF to 1 µF). Only X2 film caps at 0.68 µF. | n/a | n/a | NOT FOUND |
| 680 nF nearest | 0328-0144-2 | 0805B474K500CT (Walsin) | 470 nF, X7R, 50 V, 0805 | 75,879 | 0.54 (10) | VERIFIED-LISTED (D) |
| 680 nF nearest | 0082-0165-2 | CL21B105KBFNNNE (Samsung) | 1 µF, X7R, 50 V, 0805 | 39,782 | 0.94 (10) | VERIFIED-LISTED (D) |
| 680 nF by parallel | 0328-0144-2 + 0328-0109-1 | 0805B474K500CT + 0603B224K250CT (220 nF X7R 25 V 0603) | 470 + 220 = 690 nF | 75,879 / 20,049 | 0.54 / 0.99 (10) | VERIFIED-LISTED (D) |
| 330 nF X7R 0805 | 0328-0205-4 | 0805B334K500CT (Walsin) | 0805, X7R, ±10 %, 50 V | 168,488 | 1.03 (10) | VERIFIED-LISTED (D) |
| 330 nF X7R 0805 (alt) | 0082-0226-4 | CL21B334KBFNNNE (Samsung) | 0805, X7R, ±10 %, 50 V | 21,981 | 0.53 (10) | VERIFIED-LISTED (D) |
| 330 nF 0603 | 0306-0186-1 | C0603C334K8RACTU (KEMET) | 0603, X7R, 10 V (below 16 V spec) | 7,797 | 5.04 | VERIFIED-LISTED (L), voltage below spec |
| NPN MMBT3904 | 0235-0222-1 | MMBT3904LT1G (onsemi) | SOT-23, 40 V/0.2 A | 57,729 | 0.63 (10) | VERIFIED-LISTED (D) |
| NPN MMBT3904 (alt) | 1998-0048-1 | MMBT3904 (Diotec) | SOT-23, 40 V/0.2 A, hFE 100–300 | 29,876 | 0.61 (10) | VERIFIED-LISTED (D) |
| NPN BC847 | 0016-0214-6 | BC847B,215 (Nexperia) | SOT-23, 45 V/0.1 A | 28,630 | 0.54 (10) | VERIFIED-LISTED (D) |
| NPN 2N3904 | 0123-0294-4 | 2N3904TA (onsemi) | TO-92 | 8,108 | 2.08 (10) | VERIFIED-LISTED (D) |
| NPN MMBT2222A | 0235-0237-0 | MMBT2222ALT1G (onsemi) | SOT-23, 40 V/0.6 A | 61,228 | 0.61 (10) | VERIFIED-LISTED (D) |
| NPN MMBT2222A (alt) | 1998-0034-9 | MMBT2222A (Diotec) | SOT-23 | 49,838 | 0.70 (10) | VERIFIED-LISTED (D) |
| NPN PN2222A | 0123-0221-7 | PN2222ATA (onsemi) | TO-92 | 11,463 | 2.33 (10) | VERIFIED-LISTED (D) |
| 4.7 kΩ 1 % 0603 | 0150-3222-1 | 0603WAF4701T5E (Royalohm) | 0603, 1 %, 1/10 W | 36,263 | 0.07 (100) | VERIFIED-LISTED (D) |
| 22 Ω 1 % 0603 | 0150-3053-6 | 0603WAF220JT5E (Royalohm) | 0603, 1 %, 1/10 W | 15,412 | 0.06 (100) | VERIFIED-LISTED (D) |
| 75 Ω 1 % 0603 | 0102-0318-1 | ERJ-3EKF75R0V (Panasonic) | 0603, 1 %, 1/10 W | **0** | 1.09 (10) | LISTED-OUT-OF-STOCK (D) |
| 75 Ω nearest | 0150-4273-8 / 0150-2314-2 | 0603WAF499JT5E (49.9 Ω) / 0603WAF1000T5E (100 Ω) | 0603 1 % (e.g. 150 Ω ∥ 150 Ω = 75 Ω: 0603WAF1500T5E, 0150-3209-4, 13,999 pcs) | 57,048 / 90,140 / 13,999 | 0.07 | VERIFIED-LISTED (L) |
| 1.1 kΩ 1 % 0603 | n/a | n/a | Not listed | n/a | n/a | NOT FOUND |
| 1.1 kΩ nearest | 0150-2454-3 / 0150-3845-2 | 0603WAF1001T5E (1.0 kΩ) / 0603WAF1201T5E (1.2 kΩ) | 0603 1 % (1.0 k + 100 Ω in series = 1.1 kΩ) | 238,100 / 107,082 | 0.07 / 0.06 (100) | VERIFIED-LISTED (D) |

## D. PA

| Item | ES P/N | MPN (Mfr) | Package/specs | Stock | Price | Status |
|---|---|---|---|---|---|---|
| 470 nH inductor ≥ 100 mA | n/a | n/a | No 470 nH (0.47 µH) inductor at ES. The fixed-inductor facet jumps from 56 nH to 560 nH, then 1 µH. | n/a | n/a | NOT FOUND |
| 470 nH nearest | 0160-0958-7 | LQW2BASR56J00L (Murata) | 560 nH ±5 %, 0805 (2015), 230 mA, DCR 1.9 Ω, SRF 270 MHz | 3,601 | 2.46 (10) | VERIFIED-LISTED (D) |
| 470 nH nearest (1 µH) | 0160-1011-1 | LQM21PN1R0MC0D (Murata) | 1 µH ±20 %, 0805, 800 mA, ferrite multilayer | 633 | 2.10 | VERIFIED-LISTED (L) |
| 1 nF 0603 X7R | 0328-0124-4 | 0603B102K500CT (Walsin) | 0603, X7R, ±10 %, 50 V | 2,032 | 0.16 (100) | VERIFIED-LISTED (D) |
| 1 nF 0603 X7R (alt) | 0328-0022-3 | 0603B102K101CT (Walsin) | 0603, X7R, 100 V | 12,837 | 0.18 | VERIFIED-LISTED (L) |
| 1 nF C0G | 0328-0182-8 | 0805N102J500CT (Walsin) | **0805**, NP0, ±5 %, 50 V (no 1 nF C0G 0603 found) | 34,963 | 0.33 (10) | VERIFIED-LISTED (D) |
| 10 nF 0603 X7R | 0082-0223-8 | CL10B103KB8NNNC (Samsung) | 0603, X7R, ±10 %, 50 V | 142,262 | 0.20 (100) | VERIFIED-LISTED (D) |
| 10 nF 0603 X7R (alt) | 0328-0033-0 | 0603B103K500CT (Walsin) | 0603, X7R, 50 V | 134,482 | 0.10 (100) | VERIFIED-LISTED (D) |

## E. Antenna & RF

| Item | ES P/N | MPN (Mfr) | Package/specs | Stock | Price | Status |
|---|---|---|---|---|---|---|
| Coax RG-316 / RG-174 / RG-58 by metre | n/a | n/a | No bulk coax is listed. RG174/RG-58 appear only as cable on finished cellular antennas (PR1KCL25, PR1KS536). | n/a | n/a | NOT FOUND |
| SMA male crimp/solder plug for RG-316/174 | n/a | n/a | No cable-mount SMA plug. The "Coaxial Connectors (RF)" category (12 items) holds PCB jacks only. | n/a | n/a | NOT FOUND |
| Ready-made SMA–SMA cable assembly | n/a | n/a | None. The antenna-cable category (4 items) has RG6 TV cables, an SMA-F bulkhead to MCF pigtail and an SMA-F to IPEX pigtail (0 stock). | n/a | n/a | NOT FOUND |
| nearest: SMA jack, PCB end-launch 50 Ω | 0610-0314-8 | 7087-SJ7501 (Neltron) | SMA jack, end launch, 50 Ω, 6 GHz | 298 | 54.34 (1) | VERIFIED-LISTED (D) |
| nearest: SMA jack, PCB straight | 0007-1103-9 | RFS78F5N502-01 (GTK) | Female SMA, straight PCB | 1,900 | 66.87 (1) | VERIFIED-LISTED (D) |
| nearest: SMA jack, PCB right angle | 0610-0175-1 | SMA-RR1005 (Neltron) | SMA jack R/A, 50 Ω, 6 GHz | 1,894 | 63.67 (1) | VERIFIED-LISTED (D) |
| nearest: SMA-F bulkhead pigtail | 0662-0002-2 | 0271113MCF-100 (Chang Hong) | SMA-F bulkhead to MCF male R/A, 100 mm | 756 | 142.30 (1) | VERIFIED-LISTED (D), wrong far-end connector |
| Clamp-on ferrite (#43/#61) | n/a | n/a | No clamp-on/split ferrite and no #43/#61 material is listed | n/a | n/a | NOT FOUND |
| nearest: ferrite ring | 0160-0585-4 | FSRB100060RTB00B (Murata) | Ferrite ring core, 316 Ω @100 MHz | **0** | 9.55 | LISTED-OUT-OF-STOCK (D) |
| nearest: ferrite bead core | 0266-0002-4 | K15-RH-4X4X1.5 (King Core) | Ø4 × 4 mm, hole 1.5 mm, 42 Ω @100 MHz (hole too small for RG-316) | 9,154 | 2.64 (5) | VERIFIED-LISTED (D) |
| nearest: toroid | 0266-0005-4 | A07T9X3X5-CG (King Core) | Ø10 mm toroid, MnZn µ≈7000 (low-frequency material, not #43/#61) | 16,022 | 3.98 | VERIFIED-LISTED (L) |
| Bare Cu/brass wire or rod ~2 mm | n/a | n/a | None listed | n/a | n/a | NOT FOUND |
| nearest: 2.5 mm² stranded wire | 0767-0045-2 | 60.7012-10021 (Stäubli FlexiVolt-E) | 2.5 mm² PVC-insulated multistrand, 3.6 mm OD; listing does not state the selling unit | 231 | 120.00 | VERIFIED-LISTED (L) |
| nearest: 22 AWG UL1007 | 0460-0041-3 | WIRE-22AWG-300V-BLACK (Alps) | 22 AWG stranded, 100 ft roll | 1,350 | 2.55 | VERIFIED-LISTED (L) |

## F. Power

| Item | ES P/N | MPN (Mfr) | Package/specs | Stock | Price | Status |
|---|---|---|---|---|---|---|
| Fuse 1 A fast, 5×20 mm | 0054-0030-0 | 5F1A250V(G) (Sun Electric) | 5×20 mm glass, fast-acting, 1 A/250 V | 2,856 | 2.24 (5) | VERIFIED-LISTED (D) |
| Fuse 1 A fast, 5×20 axial | 0054-0036-8 | 5FP1A250V(G) (Sun Electric) | 5×20 glass, axial leads, fast, 1 A | 18,485 | 4.91 | VERIFIED-LISTED (L) |
| 5×20 holder (PCB, with cover) | 1926-0001-3 | 5X20(BLX-A) (Jiexing) | THT holder with cover, 6 A/250 V | 39,981 | 2.17 (5) | VERIFIED-LISTED (D) |
| 5×20 PCB clips | 0054-0006-6 | FC-53-11 (Sun Electric) | 5 mm fuse clip, PCB lug (2 per fuse) | 26,024 | 0.89 (10) | VERIFIED-LISTED (D) |
| Fuse 1 A SMD 1206 | n/a | n/a | No 0.75–1 A 1206 chip fuse. The only 1206 fuse is 1.5 A slow. | n/a | n/a | NOT FOUND |
| SMD 1206 nearest | 0141-0424-2 | SF-1206S150-2 (Bourns) | 1206, 1.5 A, slow-blow, 63 V | 4,773 | 7.01 (1) | VERIFIED-LISTED (D) |
| 3-position slide, DP3T | 0047-0004-3 | SS-23-832C (Jialong) | 2P3T (DP3T) vertical slide, 3 A/250 VAC, THT | 3,816 | 11.18 (1) | VERIFIED-LISTED (D) |
| 3-position slide, SP3T | 0171-0126-3 | SK-13D11-G4-ROHS (Wealth Metal) | 1P3T R/A slide, 0.3 A/50 VDC | 3 | 2.32 (5) | VERIFIED-LISTED (D), too few and low current |
| SPDT centre-off toggle | n/a | n/a | Toggle category holds 1 item: NKK B12AH, SPDT ON-NONE-ON, 0.1 A, **0 stock** (not centre-off) | 0 | 119.00 | NOT FOUND (centre-off) |
| Schottky SS14 | 0204-0007-4 | SS14 (LGE) | SMA (DO-214AC), 40 V/1 A | 402,736 | 1.03 (10) | VERIFIED-LISTED (D) |
| Schottky SS14 (alt) | 0135-0285-5 | SS14-E3/5AT (Vishay) | SMA, 40 V/1 A | 38,310 | 2.83 (5) | VERIFIED-LISTED (D) |
| Schottky 1N5819 | 0204-0041-4 | 1N5819 (LGE) | DO-41, 40 V/1 A | 95,406 | 0.75 (10) | VERIFIED-LISTED (D) |
| Schottky BAT54 (single) | 0176-1457-3 | BAT54HMT116 (ROHM) | SOT-23, 30 V/200 mA | 4,968 | 0.81 (10) | VERIFIED-LISTED (D) |
| Ferrite bead 0603 (BLM18) | 0160-1244-3 | BLM18PG121SN1D (Murata) | 0603, 120 Ω @100 MHz, 2 A, 0.05 Ω | 24,000 | 0.71 (10) | VERIFIED-LISTED (D) |
| Ferrite bead 0603 (BLM18, higher Z) | 0160-0207-8 | BLM18PG471SN1D (Murata) | 0603, 470 Ω, 1 A, 0.2 Ω | 8,358 | 0.71 (10) | VERIFIED-LISTED (D) |
| Ferrite bead 0805 (BLM21) | 0160-0880-6 | BLM21PG121SN1D (Murata) | 0805, 120 Ω, 3 A | 8,961 | 0.88 | VERIFIED-LISTED (L) |

## Gaps and nearest alternatives

1. **C1 4.7 nF C0G (0603/0805):** not at ES. Options: 2 × 0805N222J500CT (2.2 nF NP0, 4.4 nF total), 5.6 nF C0G 0603 CGA3E2C0G1H562J080AE (345 pcs), or a 1206 4.7 nF C0G (2 pcs only). Any of these needs the loop filter re-simulated (ECR).
2. **C3 680 pF C0G (0603/0805):** not at ES. Use GRM31B5C2J681JW01L (680 pF C0G 1206, 2,810 pcs) or GCM1555C1H681JA16D (0402, 10,000 pcs). Both keep the exact value; the footprint changes.
3. **C2 150 nF low-voltage-coefficient:** there is no C0G or SMD film at 150 nF. Options are (a) THT PP film C322J154J60C000 (exact 150 nF ±5 %, large 15 mm pitch box); (b) SMD PEN LDEDB3100JA0N00 (100 nF) in parallel with GRM31M5C1H473JA01L (47 nF C0G), giving 147 nF (−2 %); (c) PET 180 nF C242A184J2SA201. The only 150 nF ceramic is the radial X7R RCER71H154K1K1H03B, which carries **voltage-coefficient risk**.
4. **R2 240 Ω and R3 1.6 kΩ 0603 1 %:** not listed. Nearest values: 232 Ω (MCR03EZPFX2320, 400 pcs) or 220 Ω. For R3: 1.62 kΩ (MCR03EZPFX1621) or 1.65 kΩ (0603WAF1651T5E), or exact 1.6 kΩ in 0805 1 % (0805W8F1601T5E) or 0603 5 %.
5. **27 nH:** no 27 nH inductor at ES at all. 56 nH LQW18AN56NG00D is in stock. The 27 nH filter element must be re-designed around stocked values (33 nH, 11 nH, 47 nH, 56 nH LQW18) or a series combination.
6. **Samsung 18/24/33 pF:** CL10C180/240/330 are not listed. 18 pF is covered by KEMET C0603C180J5GACTU and 33 pF by Walsin 0603N330J500CT. **24 pF does not exist at ES in any brand.** Use 22 pF or 27 pF, or 20 pF (±1 %) plus 3.9 pF in parallel.
7. **680 nF:** no ceramic at that value. Use 470 nF (0805B474K500CT) + 220 nF, or 1 µF (CL21B105KBFNNNE), after a timing check of the envelope RC.
8. **75 Ω 1 % 0603:** ERJ-3EKF75R0V is listed but at 0 stock. Use 2 × 150 Ω in parallel (0603WAF1500T5E) or re-scale. **1.1 kΩ:** not listed. Use 1.0 kΩ + 100 Ω in series, or 1.0 kΩ / 1.2 kΩ.
9. **470 nH:** none. Nearest is LQW2BASR56J00L 560 nH (230 mA, SRF 270 MHz; check bias current and SRF margin at 146.85 MHz) or a 1 µH multilayer.
10. **RF cabling:** ES lists no bulk coax, no cable-mount SMA plugs, no SMA–SMA cable assemblies, no clamp-on #43/#61 ferrites and no 2 mm Cu/brass rod. Only PCB SMA jacks are stocked. Antenna feed, choke and element materials need an owner decision under the ES-only rule. One option is to solder the coax directly or to the board-edge SMA jack, using lab-owned cable assemblies as test equipment rather than BOM parts.
11. **SPDT centre-off toggle:** none available. The DP3T slide SS-23-832C (3 A, 3,816 pcs) covers BENCH/OFF/BATT.
12. **1 A SMD 1206 fuse:** none. Use the 5×20 mm 1 A fast fuse 5F1A250V(G) with the 5X20(BLX-A) holder, or the 1.5 A slow 1206 SF-1206S150-2 (rating differs).
