# Interface Control Document (ICD) — preliminary

Revision P0.3, 2026-12-15, after ECR-003 and ECR-004. All pin assignments and connectors are **PROPOSED**. Nothing is frozen until gates G2 (architecture) and G6 (schematic review).

## 1. Block diagram (PROPOSED)

```
            SPI (D13 CLK, D11 DATA, D10 LE), D9 CE, D2 LD (via buffer)
 [Arduino Nano] ──(74LVC245 5→3.3 V)──► [ADF4351 + 32 MHz TCXO (RDIV2=1, R=1, PFD 16 MHz) + 3rd-order loop filter]
     │                                         │ RFOUTA, fixed +5 dBm setting, PLL always locked
     │                                         ▼
     │                                 [BPF-T3W: 3-pole top-C Chebyshev]       (designed, scored)
     │                                         ▼
     │                                 [select-on-test π pad ≈ 3.5 dB]
     │  D3 ENV_PWM → RC-RC (1.08 kHz) → NPN steering pair
     └───────────────────────────────► [RF switch: double-π, 5 × 1N4148W]     (designed, scored)
                                               ▼
                                       [PA: 2SC3355 CE + shunt-series feedback, ≈ 6.9 dB] (scored; install TBD by TA, A-03)
                                               ▼
                                       [LPF-C7: 7th-order Chebyshev 0.1 dB, 200 MHz]  (designed, scored)
                                               ▼
                                       J_ANT (SMA) ──► coax + 5-turn choke ──► Ø2 mm dipole ≈ 98 cm  (designed, scored)
```

## 2. RF interface table (levels CALCULATED, with ASSUMED tolerances)

| Interface | Connector | Reference plane | Max power | DC present | Nominal level |
|---|---|---|---|---|---|
| RF1 ADF4351 → BPF | on-board 50 Ω (SMA test point optional) | launch | +5 dBm setting (+8 dBm worst assumed) | No (AC-coupled) | +5 dBm |
| RF2 BPF → pad | on-board | BPF port | — | No | ≈ +3.2 dBm |
| RF3 pad → switch | on-board | switch port | — | Switch bias on the RF nodes (DC-blocked) | ≈ −0.3 dBm. The switch's return loss is only ~3 dB during ramps |
| RF4 switch → PA | on-board | PA input | — | PA bias (DC-blocked) | ≈ −1.1 dBm |
| RF5 LPF → J_ANT | SMA end-launch (ES 061003148) | **J_ANT flange = R-06 measurement plane** | **≤ +10 dBm** | No | **+3.0 dBm (PROPOSED). Worst case +8.3 dBm, or +9.3 dBm with 1 dB measurement uncertainty** |
| RF6 antenna | SMA → RG-316 → dipole | dipole feed point (R-11 VNA cal plane) | ≤ +10 dBm | No | — |

## 3. Control interface — pin map (from `firmware/README.md`, FW 0.1.0)

| Signal | Nano pin | Destination | Level / note |
|---|---|---|---|
| CLK | D13 (SCK) | ADF4351 CLK via translator | SPI mode 0, 1 MHz. The on-board D13 LED flickers during writes |
| DATA | D11 (MOSI) | ADF4351 DATA via translator | MSB first, 32-bit words. OC2A on D11 is never enabled |
| LE | D10 | ADF4351 LE via translator | 2 µs pulse |
| (MISO) | D12 | — | reserved |
| CE | D9 | ADF4351 CE via translator | **pull-down required**, so the chip stays off during reset and while the translator is unpowered |
| LD | D2 | ADF4351 LD via a **mandatory** 3.3 → 5 V buffer | ATmega328P V_IH = 0.6·VCC = 3.0 V, so a direct 3.3 V drive is marginal. **Pull-down on the buffer output** makes a missing chip read as "unlocked" |
| MUXOUT | A0 (optional) | ADF4351 MUXOUT | digital lock detect |
| ENV_PWM | D3 (Timer2 OC2B, 62.5 kHz) | RC-RC filter (330 Ω/680 nF + 1 kΩ/330 nF) → steering pair | **pull-down**; PWM at 0 or a high-impedance pin = key off |
| KEY_GATE | D4 | switch-driver enable | **pull-down** |
| KEY_REF | D5 | test point | golden-timed key command for TP-FW |
| STATUS_LED | D7 | LED | — |
| RF_ARM | D8 | jumper to GND | fitted = armed; open = safe test mode |
| GND | GND | common plane | — |

## 4. Power interface (PROPOSED, `reports/power_tree_trade_study.md`, option C)

| Rail | Source | Consumers | Typ / max current (CALCULATED) |
|---|---|---|---|
| VBAT | 18650 cell, 3.0–4.2 V (UVLO 3.0 V falling / 3.3 V rising) | AO3401 reverse-polarity FET → PTC 0.75 A + fuse → BENCH/OFF/BATT selector | 225 mA idle / 291 mA key-down at 3.6 V |
| VIN_BENCH | Bench supply 3.7 V (≤ 5.5 V), injected at the battery port | same path (break-before-make selector, so the bench supply can never charge the cell) | Suggested current limit ≈ 0.49 A |
| 5V0 | MCP1642B-50 boost (1 MHz) | Nano 5 V pin, switch bias (~25 mA), RF LDO input, PA LDO input | 140 / 168 mA idle; 180 / 224 mA key-down |
| 3V3_RF | LDL1117S33R LDO + ferrite/LC | ADF4351, TCXO only | 113.5 / 135 mA; 0.2 W dissipation |
| 3V3_LOGIC | MCP1702-3.3 or MIC5219-3.3 | translator B-side, LD buffer | few mA |
| 3V3_PA | dedicated LDO (if a PA is fitted) | 2SC3355 stage | ≈ 32–35 mA |

**Programming:** with USB connected, set the source selector to OFF.

## 5. Mechanical

- Dipole: Ø 2 mm bare wire, 2 × 50.0 cm starting cut, trimmed on the VNA to about 2 × 48.5 cm. Feed gap 10 mm.
- Board outline, mounting holes and inter-board connectors: OPEN (G2/G7).
