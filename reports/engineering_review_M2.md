# Engineering review: Milestone M2 (block designs, firmware, integration)

Date 2026-12-15 · Parameters P0.3 · ECR-002 to ECR-004 · Earlier milestone: [engineering_review_M1.md](engineering_review_M1.md)

## 1. Status

| Gate | Status | Change since M1 |
|---|---|---|
| G0 / G1 | PASS (draft) | RTM evidence updated for all 12 requirements |
| G2 Architecture | **PROPOSED complete** | Keying (designed double-π switch), level scheme (+3 dBm), power tree (option C), pin map, ICD P0.3. Awaiting owner/TA review |
| G3 Component selection | OPEN | Reference = ES 32 MHz TCXO; ADF4351 exception granted. Per-value ES checks for passives still open; no Li-ion protection IC on ES |
| G4 Analytical design | **Largely complete (CALCULATED)** | BPF, LPF, switch, PA, antenna, power and loop-filter cross-check |
| G5 Simulation | **PARTIAL** | ngspice 47, Qucs-S 26.2.0 and KiCad 10.0.9 are installed and smoke-tested; native netlists still to be created. ADIsimPLL still missing (owner action) |
| G6–G12 | Not started | KiCad not installed; no hardware |

## 2. Results added at M2 (all CALCULATED)

| Block | Result | Evidence |
|---|---|---|
| BPF + LPF | Meet −46 dBc at H2–H10 with ≥ 23.5 dB Monte Carlo worst-case margin; IL 1.78 + 0.76 dB; 100 % IL yield | `reports/filter_design.md`, `filter_synthesis.py` |
| RF switch | Double π with 5 × 1N4148W: IL 0.82 dB, key-off −60 dBc, 5 ms envelope with a pre-distorted table | `reports/rf_switch_design.md` |
| PA | 6.9 dB gain, stable (K ≥ 1.27, conceptual model), worst-case output ≤ +10 dBm | `reports/pa_design_study.md` |
| Level scheme | **+3 dBm nominal, +8.3 dBm worst** (ECR-004) | same |
| Antenna | 98.1 cm resonant length, SWR 1.30; an **uncut λ/2 fails R-11 (SWR 2.18)** | `reports/antenna_design.md` |
| Power | Option C: 225 / 291 mA at 3.6 V; ≈ 10 h on messages; RF LDO 0.2 W | `reports/power_tree_trade_study.md` |
| PLL loop | Cross-check 19.2 kHz / 58.2°; phase margin ≥ 55° in Monte Carlo (not a fabrication basis) | `reports/pll_loop_filter_crosscheck.md` |
| Firmware | FW 0.1.0, 3290 B flash; exact golden timing; fail-safe state machine; reproducible build | `firmware/` |
| Documents | Design Document draft D0.3, V&V report, Design Report template, manufacturing notes | `reports/` |

## 3. Integration review findings (main agent)

All five work-package reports were checked against the evidence:
- every test was rerun: 202 pass, plus 1 slow compile test skipped by design;
- the firmware was rebuilt with an identical hash;
- the LPF element values were checked by hand against Chebyshev g-values;
- the PA level chain was re-added: 5 − 5.32 − 3.55 + 6.87 = 3.0 dBm;
- the ATmega328P 3.8 V minimum at 16 MHz was confirmed from the datasheet speed grade.

Two defects were found and fixed (AN-01, AN-02 in the V&V report).

**Cross-package consistency items to resolve in hardware:**
1. The firmware's envelope table is linear. The switch study requires a **pre-distorted** table from a measured diode curve (RK-23).
2. The filters, switch and PA use ASSUMED device models. The Murata Q, the 1N4148W RF resistance and the 2SC3355 S-parameters must be measured.
3. The 1 MHz boost harmonics near the carrier (RK-19) interact with the PLL supply. Ripple must be measured.

## 4. Decisions needed (owner / TA / INSTED)

1. **ADIsimPLL done (2026-12-16):** loop filter designed and independently verified (ECR-006). ECR-005 applied (RDIV2 = 1, R = 1; R2 word 0x19004E42). Open items: ES MPNs and the TCXO phase noise.
2. **Cell protection:** ES has no Li-ion protection IC. Choose either an exception for a protection IC or protected cell, or the ES-only UVLO + PTC + fuse scheme.
3. **Nano:** the only Nano on ES is 328PB-compatible and out of stock. Choose between waiting, accepting it, or another ES board.
4. **PCB material:** copper-clad board and etchant are not on ES.
5. **TA:**
   - PA installation required?
   - 5 ms definition
   - OBW method
   - timing tolerance
   - −50 dBc key-off
   - commercial vs designed switch
   - group number
6. **INSTED:** Appendix C data, RTL-SDR safe input level, GS antenna polarisation.

## 5. Next autonomous actions

These can proceed once datasheets are available:
- per-value ES checks for the passives;
- datasheet reading for the TCXO, 2SC3355, 1N4148W and Murata Q;
- regenerate the envelope table from a measured or datasheet diode curve.
