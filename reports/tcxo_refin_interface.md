# TCXO → ADF4351 REFin interface — design decision

2026-12-16. Status: **PASS WITH CONDITIONS** (electrically checked against the ADF4351 Rev. B and Epson datasheets on 2026-12-16; earlier it was PROPOSED and not verified). Per the owner's review on 2026-12-16, it stays unverified until the ADF4351 REFin input characteristics (input resistance, capacitance, sensitivity, maximum level) and the TCXO output level are confirmed from the full datasheets and recorded in the G6 review. Sources: `research/tcxo_tg2520smn_datasheet_notes.md` (Epson TG2016/2520SMN ver.2.0) and `research/source_register.md` (ADF4351 REFin, datasheet excerpts).

## Facts

| Item | Value | Source |
|---|---|---|
| TCXO output | Clipped sine, **≥ 0.8 V p-p** (no maximum; chart ≈ 0.95 V) | Epson p.4 |
| Load at which that level is specified | **10 kΩ ∥ 10 pF** (9–11 kΩ, 9–11 pF, probe included) | Epson p.4 |
| DC block | External ≥ 0.01 µF required | Epson |
| ADF4351 REFin sensitivity | ≥ 0.7 V p-p | ADF4351 excerpt |
| REFin input capacitance / bias | 10 pF; biased at AVDD/2, so AC coupling is expected | ADF4351 excerpt |
| REFin resistive input | **100 kΩ dc equivalent**; input current ±60 µA; level range 0.7 V p-p up to AVDD; 10–250 MHz | ADF4351 Rev. B, pin table (Table 5) and Table 1 (`research/datasheet_notes_batch2.md`) |

## Options considered

| Option | Circuit | Level guarantee | Load capacitance | Verdict |
|---|---|---|---|---|
| A | OUT → 10 nF → REFin | Not specified: the resistive load is unknown (likely ≫ 10 kΩ, which usually *raises* the level, but this is not guaranteed) | ≈ 10 pF + trace | Acceptable fallback |
| **B** | **OUT → 10 nF → [10 kΩ to GND] → 10 nF → REFin** | **Meets the Epson test load, so ≥ 0.8 V p-p is guaranteed** | ≈ 10 pF (REFin) + ≈ 1 pF (node) ≤ 11 pF | **Chosen** |
| C | Attenuator or buffer | Loses margin, or adds a part / noise | — | Rejected |

## Decision

**Option B.**
- **Circuit:** C_REF1 10 nF and C_REF2 10 nF (Samsung CL10B103KB8NNNC X7R 0603, ES 0082-0223-8), with R_REF 10 kΩ 1 % 0603 to GND at the node between them. The ES part for the 10 kΩ is still to be confirmed.
- **Second DC block:** C_REF2 keeps REFin's internal AVDD/2 bias independent of R_REF.
- **Value check:** with 10 nF, the reactance at 32 MHz is 0.5 Ω, which is negligible.

## Layout rules

- TCXO within 5 mm of the REFin pin.
- Keep the REF_LOAD node small (≤ 1 pF).
- No routing under the TCXO on any layer (Epson).
- Place a 10–100 nF bypass at TCXO pin 4.

## Verification

- **TP-0:** probe REFin with a ≤ 1 pF active probe, or through a 10:1 probe that counts toward the load. Expect ≥ 0.8 V p-p.
- **Lock confirmation:** the PLL must lock with margin, so check lock detect over the supply range 3.135–3.465 V.

## Electrical verification against the datasheets (2026-12-16)

| Check | Calculation | Limit | Result |
|---|---|---|---|
| Resistive load on the TCXO | 10 kΩ ∥ 100 kΩ (REFIN dc) = **9.09 kΩ** | 9–11 kΩ (Epson test load) | PASS |
| Capacitive load on the TCXO | REFIN 10 pF + REF_LOAD node about 1 pF = about 11 pF | 9–11 pF | PASS WITH CONDITIONS (layout must keep the node ≤ 1 pF; probe effects) |
| Signal level at REFIN | TCXO ≥ 0.8 V p-p (≈ 0.95 typical); 10 nF coupling loss is negligible (0.5 Ω vs 9 kΩ) | ≥ 0.7 V p-p, ≤ AVDD | PASS (only 0.1 V margin at the TCXO minimum) |
| DC blocking / bias | C_REF2 10 nF with 100 kΩ → high-pass at 159 Hz; C_REF1 10 nF with 10 kΩ → 1.6 kHz | ≪ 32 MHz | PASS |
| Duty cycle | RDIV2 = 1 makes the PFD duty 50 % | — | PASS |

**Status: PASS WITH CONDITIONS.** Conditions:
- layout keeps the TCXO within 5 mm of REFin and the REF_LOAD node ≤ 1 pF;
- REFin is measured at bring-up (≥ 0.8 V p-p);
- PLL lock is confirmed across the supply range.
