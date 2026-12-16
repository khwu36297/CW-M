# ES-only availability audit — Electronic Source Thailand (www.es.co.th)

Checked 2026-12-15 by fetching ES product detail pages (category listings where marked). Stock and prices are as displayed that day (THB, excl. 7 % VAT) and **will go stale**; re-check before ordering. No purchase was made.

Site mechanics: search via `tabs.asp?keyword=…`; product pages `detail.asp?Prod=<ES P/N>`; stock is shown as real-time quantity (Ratchaphruek warehouse + Ban Mo branch).

## Critical findings — owner decision required

| # | Finding | Impact | Options (per Master Brief V2.1.2-M) |
|---|---|---|---|
| E-1 | **ADF4351 not stocked in any form** (IC or module); Analog Devices not in ES manufacturer list | Core part not purchasable under the ES-only rule | **RESOLVED by ECR-002 (owner, 2026-12-15):** bare ADF4351 IC may be bought outside ES. Exception covers this part only; module/breakout still prohibited |
| E-2 | **No 25 MHz TCXO.** Only TCXO on ES: Epson TG2520SMN 32 MHz ±0.5 ppm (005701398, 1290 pcs) | 25 MHz plan cannot be sourced | 32 MHz TCXO with R = 2 gives an exact plan (PFD 16 MHz, INT 146, FRAC 17, MOD 20, CALCULATED) and moves the integer-boundary spur from ±25 kHz to ±150 kHz — **RESOLVED: owner selected it (ECR-003).** The reference path is now RDIV2 = 1, R = 1 (ECR-005), giving the same 16 MHz PFD. Datasheet check still needed (output waveform vs REFin ≥ 0.7 Vpp) |
| E-3 | **No attenuators / dummy loads** | Cannot self-supply the 30 dB / ≥60 dB test chain | Course s7/s10.3: INSTED provides attenuators and 50 Ω loads — confirm with TA |
| E-4 | **No protected 18650.** Panasonic NCR18650GA listed (normally unprotected) | Safety: protection circuit must be designed/added | Owner decision; add a protection IC + MOSFETs (search ES) or require a protected cell |
| E-5 | **No copper-clad FR-4, no ferric chloride** | In-house PCB fabrication materials not sourceable | Owner decision (policy exception or lab stock) |
| E-6 | Arduino Nano listing is ATmega**328PB** compatible, 0 stock | Single-MCU target unavailable as specified | Owner decision: wait for stock, accept 328PB (needs board package check), or another ES-listed single MCU board (Arduino UNO R3 A000066 is listed, 24 pcs, 1,390 THB) |
| E-7 | No PIN diodes (BAR64/BAP64); RF switch IC SKY13373-460LF listed | RF-switch block design approach | Study discrete switch with ES-listed parts vs IC; confirm rubric acceptability with TA |

## Item table

| Item | ES P/N | MPN (Mfr) | Stock (total) | Price | Status |
|---|---|---|---|---|---|
| ADF4351 IC / module | — | — | — | — | NOT FOUND |
| 25 MHz TCXO | — | — | — | — | NOT FOUND |
| 32 MHz TCXO ±0.5 ppm | 005701398 | X1G005421030514 TG2520SMN (EPSON) | 1,290 | 28.56 | VERIFIED-LISTED |
| 25 MHz XO ±50 ppm 3.3 V DIP-14 | 009901906 | OSC-25M-MEC-LF (MEC) | 77 | 50.87 | VERIFIED-LISTED (±50 ppm = 7.3 kHz → fails R-02 budget) |
| 25 MHz crystals ±10/±20 ppm | 005700241 / 016005323 / 009902366 | TSX-3225 (EPSON) / XRCGB25M000F2P00R0 (MURATA) / HC49S (MEC) | 1,440 / 1,898 / 977 | 8–11 | VERIFIED-LISTED (crystal only; ±10 ppm alone = 1.47 kHz → fails) |
| Arduino Nano compatible | 099937674 | B0003 (ATmega328PB stated) | 0 | 235.80 | LISTED-BUT-MPN-UNCLEAR |
| Arduino UNO R3 | 071300099 | A000066 (ARDUINO) | 24 | 1,390.00 | VERIFIED-LISTED |
| Translator | 008604126 | SN74LVC245APWR (TI) | 6,561 | 7.88 | VERIFIED-LISTED |
| Translator | 008612225 | SN74LVC1T45DBVR (TI) | 2,851 | 2.63 (5+) | VERIFIED-LISTED |
| Translator | 123700101 | 74LVC8T245PW,118 (NEXPERIA) | 26 | 20.74 | VERIFIED-LISTED |
| Buffer | 008600395 / 008605345 | CD4050BE / CD4050BDR (TI) | 616 / 412 | 19.27 / 9.55 | VERIFIED-LISTED |
| 3.3 V LDO | 008307351 | LDL1117S33R (ST) | 376 | 11.60 | VERIFIED-LISTED |
| 3.3 V LDO | 007801698 | LM1117MPX-3.3/NOPB (TI) | 4,515 | 5.96 (5+) | VERIFIED-LISTED |
| 3.3 V LDO | 003525131 / 008606366 / 017605713 / 038600965 / 003508265 | MIC5219-3.3YM5-TR / TPS76933DBVR / BU33SD5WG-TR / AP2114HA-3.3TRG1 / MCP1702T-3302E/MB | 2,064 / 652 / 10,041 / 4,028 / 574 | 3.8–22.9 | VERIFIED-LISTED |
| 5 V boost | 003518462 | MCP1642B-50I/MS (MICROCHIP) | 880 | 42.72 | VERIFIED-LISTED |
| Buck-boost | 017621461 | BD8306MUV-E2 (ROHM) | 609 | 40.22 | VERIFIED-LISTED |
| Adj. boost | 003518401 | MCP16251T-I/CH (MICROCHIP) | 1,975 | 26.20 | VERIFIED-LISTED |
| RF switch IC | 129000011 | SKY13373-460LF (SKYWORKS) | 255 | 21.50 | VERIFIED-LISTED |
| PIN diodes BAR64/BAP64 | — | — | — | — | NOT FOUND |
| 1N4148 / 1N4148W | 199800052 / 199800416 | DIOTEC | 139,667 / 3,690 | 0.33 / 0.70 | VERIFIED-LISTED |
| RF NPN | 028201204 | 2SC3355G-AL3-R (UTC) | 12,558 | 2.70 | VERIFIED-LISTED |
| RF NPN | 036400737 | 2SC4226-T1-A-R25 (RENESAS) | 0 | 18.24 | VERIFIED-LISTED (out of stock) |
| VHF NPN | 012303105 | KSP10TA (ONSEMI) | 1 | 1.05 | VERIFIED-LISTED |
| BFR92/93, 2N3866, 2SC3356, BFU5xx, MMBTH10 | — | — | — | — | NOT FOUND |
| SMA end-launch | 061003148 / 000714027 | 7087-SJ7501 (NELTRON) / RFS78F7L502GBE (GTK) | 298 / 51 | 54.34 / 69.92 | VERIFIED-LISTED |
| SMA right-angle | 061001751 | SMA-RR1005 (NELTRON) | 1,894 | 63.67 | VERIFIED-LISTED |
| SMA attenuators / terminations | — | — | — | — | NOT FOUND |
| 18650 cell | 010203997 | NCR18650GA (PANASONIC) | 408 | 306.00 | LISTED-BUT-MPN-UNCLEAR (protection not stated) |
| 18650 holder | 174900021 | AD18650 (ANDU) | 510 | 38.08 | VERIFIED-LISTED |
| Copper-clad FR-4 / ferric chloride | — | — | — | — | NOT FOUND |
| RF inductors 0603 | e.g. 016011205 | Murata LQW18AN series | several values in stock | not captured | VERIFIED-LISTED |
| C0G caps 0603 | e.g. 008202006 | Samsung CL10C series | several values | ~0.1–1 | VERIFIED-LISTED |

Not checked: full ceramic-capacitor/inductor value sweep; Si5351 or other synthesizers; Li-ion protection ICs; prices of every LQW/CL10C value. Listing-only (no detail page): 24 MHz XO C4M2400033AFBH-0-ES08 (HKC), translators 74LVCH8T245PW-Q10J, NVT2008PW — status UNVERIFIED.

## Additional ES checks at M2 (2026-12-15, by the power study; detail pages unless noted)

| Item | ES result | Status |
|---|---|---|
| Li-ion protection ICs (DW01A, FS8205, BQ2970, BQ29700, S-8261, LM66100) | "Product categories not found" | NOT FOUND → E-4 escalated (RK-20) |
| AO3401 P-MOSFET | 155400061, 9,642 pcs | VERIFIED-LISTED |
| PTC RXEF075 (0.75 A hold) | 269 pcs | VERIFIED-LISTED. MF-MSMF050-2 (0.5 A hold) is too small |
| UVLO supervisors LP3470M5-3.08, MCP1321T-29 | 1,134 / 1,866 pcs | VERIFIED-LISTED |

**Still to check on ES:**
- **Filters:** LQW18AN 27N and 56N, and CL10C 10 / 18 / 22 / 24 / 33 pF, each value individually.
- **Loop filter:** 150 nF with low voltage coefficient, 5.6 nF and 1.2 nF; 180 Ω and 820 Ω resistors.
- **Switch driver:** 680 nF and 330 nF; an NPN pair.
- **PA:** 470 nH choke.
- **Antenna materials:** coax (RG-316/RG-58), SMA plugs or cable assemblies, ferrite (#43/#61), 2 mm copper/brass wire, PVC/acrylic stock.
- **Power:** fuse, BENCH/OFF/BATT selector switch, Schottky diodes.
