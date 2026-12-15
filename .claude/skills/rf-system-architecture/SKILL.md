---
name: rf-system-architecture
description: Builds and reviews the RF chain block diagram, 50-ohm interface table, power-level plan, chain loss budget and trade studies (keying location, PA need, board partition). Invoke when changing block order, board partitioning, keying strategy, or any insertion-loss/level assumption, or when running calculations/rf_level_plan.py.
---

# RF system architecture and level plan

## Purpose / when to invoke
- Defining or revising the chain: `ADF4351 + ref → BPF → RF switch/envelope → optional PA → final LPF → fixed power-setting (if needed) → 50 Ω antenna port → dipole` (V2.0.3).
- Deciding keying location (RF switch vs synthesizer enable), PA need, or board split.
- Any update to insertion-loss or power assumptions in `design_parameters.json`.

## Required inputs and authoritative sources
- `calculations/design_parameters.json` (`rf_chain_assumptions`, `synthesizer.rf_output_power_setting_dBm`, `carrier.*`).
- ADF4351 datasheet entry in `research/datasheet_register.csv` (output power vs setting, tolerance).
- `reports/keying_trade_study.md`, `requirements/interface_control_document.md`.

## Procedure
1. Draw the block diagram with every node labelled N0..Nk and its reference plane (connector, pad, or SMA).
2. Build the RF interface table (V2.0.8): connector, pin, reference plane, direction, frequency range, max power, DC bias present, expected level.
3. Run `py calculations/rf_level_plan.py`: cascade P_node = P_source − ΣIL (+ G_PA). Evaluate nominal, minimum and maximum cases using tolerance from the JSON.
4. Check worst-case maximum antenna-port power ≤ +10 dBm under all tolerances (supply, temperature, unit, mismatch). Check nominal ≥ the PROPOSED setpoint `antenna_port_target_dBm`.
5. If nominal < setpoint: record shortfall; candidates are lower-loss filters, higher ADF4351 setting, or a PA (hand off to `rf-pa-and-switch`). If max > +10 dBm: add fixed attenuation before the antenna port.
6. Keep the LPF as the final RF filter before the antenna port. Document the reason for every ordering decision.
7. Every board-to-board RF transition appears in the loss budget; minimize them.
8. Keying trade study: compare RF-switch gating with shaped envelope against PLL enable/disable (lock time, frequency transients, splatter, key-off leakage). Do not assume PLL power-down meets ~5 ms shaping.

## Key equations (units)
- P(dBm) = 10·log10(P/1 mW); cascade: P_out(dBm) = P_in(dBm) + ΣG(dB) − ΣIL(dB).
- Mismatch loss ML(dB) = −10·log10(1 − |Γ|²); |Γ| = (SWR−1)/(SWR+1).
- Failure modes: mixing dBm and dB; forgetting tolerance stack-up direction (max power uses min losses); treating ASSUMED IL as measured; putting attenuation after the LPF without rechecking harmonics; double-counting connector loss.

## Tools / outputs
- `calculations/rf_level_plan.py` → its output under `calculations/output/`; `reports/keying_trade_study.md`; ICD table in `requirements/interface_control_document.md`.
- Regression: `py tools/run_regression.py` after any JSON change.

## Acceptance criteria / OPEN-BLOCKED
- Level plan CALCULATED only while IL values are ASSUMED; becomes SIMULATED/MEASURED as filter/switch evidence arrives.
- OPEN-BLOCKED: R-06 compliance until antenna-port power is MEASURED at a defined plane; PA decision until ADF4351 output is confirmed from datasheet and measurement.

## Safety / escalation
- Never plan a configuration that can exceed +10 dBm at the antenna port. Changing block order away from "LPF last", removing the BPF, or changing synthesizer/MCU needs owner/TA approval.

## Master Brief links
[Brief](../../../CubeSat_CW_Transmitter_Claude_Code_Brief_V2.1.md): sections 4, V2.0.3, V2.0.7, V2.0.8, V2.1.2 B, V2.1.2 F.

## Self-review checklist
- [ ] Every node has a reference plane and status label.
- [ ] Max-power case uses max source + min losses; result ≤ +10 dBm.
- [ ] Losses come from JSON (no hard-coded numbers).
- [ ] Keying decision documented with rejected alternative.
- [ ] LPF is last RF filter.

## Worked check (M1) — CALCULATED with ASSUMED losses
Source setting +5 dBm (PROPOSED); IL: BPF 3.0 + switch 1.0 + LPF 1.0 + interconnect 0.5 = 5.5 dB → nominal antenna-port power **−0.5 dBm**, i.e. 6.5 dB below the +6 dBm PROPOSED setpoint. Upper bound with +3 dB source tolerance and zero loss = +8 dBm (≤ +10 dBm). With a PA sized to reach +6 dBm, `rf_level_plan.py` gives worst case +12 dBm (+3 dB source, −1 dB loss tolerance, +2 dB PA gain spread) → **exceeds +10 dBm**, so the setpoint must be ≤ +4 dBm or the tolerance calibrated out with a fixed pad. Conclusion: PA/level decision OPEN pending datasheet and measured losses.
