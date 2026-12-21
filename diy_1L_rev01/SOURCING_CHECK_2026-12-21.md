# Sourcing check — 21 Dec 2026 (ES + Lazada TH + Thai distributors)

Shopee could not be checked: shopee.co.th requires sign-in (traffic-verification page for guests).
Lazada Thailand was used as the marketplace stand-in. Prices are listing prices on the check date (THB, may change).

| Part (schematic) | ES (es.co.th) | Lazada TH | Distributor TH | Verdict / proposed substitute |
|---|---|---|---|---|
| Si5351A-B-GT (MSOP-10) U105 | not listed | breakout modules only (Si5351A module ~฿50, CJMCU-5351 ~฿43) | RS TH 823-1987 ~฿108 (25+), Digi-Key TH | Bare IC: RS/Digi-Key/LCSC. No MSOP-10→DIP adapter found on Lazada → **decision needed** |
| MRF4427 (SO-8) Q202 | not listed | not found | not found (lifecycle buy) | **Not purchasable** → substitute 2SC1970 TO-220 (Mitsubishi VHF 1.3 W class, ฿50–120 Lazada) or 2SC2053 TO-92L — **footprint change** |
| 2N5109 (TO-39) Q201 | not listed | 5 pcs ฿680 (import) | — | Buyable but expensive; 2N3866 TO-39 5 pcs ฿220 (same E-B-C, same footprint) |
| MA4P203-54 PIN D201/D202 | no PIN diodes | not found (BAR64 none) | RS TH BAR64 only SMD SOT-323/SC-79 | **Not purchasable as THT** → 1N4148 DO-35 (ES 0.33 ฿, Lazada) same footprint; switch needs re-simulation |
| 25 MHz crystal ≤5 ppm Y101 | HC49S 25 MHz ±10/20 ppm (009902366) | none ≤5 ppm | — | Fails RevA ±5 ppm by itself → buy ±10 ppm and **calibrate in firmware** against a counter |
| LD1117V33 TO-220 U104 | SOT-223 only | SOT-223 only | — | → L78L33 TO-92 (100 mA) — **footprint change** |
| 2SC3355 (alt. RF NPN) | SOT-323 only | TO-92 50 pcs ฿119 | — | available THT on Lazada |
| SMA edge/PCB connector J102/J201/J202/J301/J302 | NELTRON 7087-SJ7501 end-launch ฿54 | "SMA PCB edge" ฿167 / 10× PCB SMA ฿99 | — | OK (check 1.6 mm fit) |
| 30 dB 2 W SMA attenuator ATT1 | none | 2 W 30 dB DC-6 GHz ฿287–324 | Pasternack/Molex (expensive) | OK — Lazada |
| 50 Ω 2 W SMA dummy load | none | 2 W ฿249/2 pcs | — | OK — Lazada |
| C0G/NP0 pF caps (2.2–33 pF) | ceramic listed (values to verify) | monolithic/NP0 kits ฿53–95 (dielectric often unstated) | — | buy NP0 disc explicitly; verify C0G marking |
| 0.47 µH RFC axial | — | molded choke ฿24 | — | OK |
| SO-8→DIP-8 adapter | — | ฿12 | — | OK (only if MRF4427 stays) |
| Raspberry Pi Pico | not listed | ฿70–148 | — | OK |
| 2N3904, L7805/12/15, 1N4148, 1N4735A, 1N5819, 3386P trimmer, enamelled wire 0.5 mm | ES / Lazada | ฿5–60 | — | OK |
| PPTC 0.5 A radial | RXEF075 0.75 A only | generic PPTC radial | — | use RXEF050/generic 0.5 A |

Sources: es.co.th search (tabs.asp), lazada.co.th catalog search, RS Thailand
(https://th.rs-online.com/web/p/clock-drivers-distribution/8231987), Digi-Key Thailand.
