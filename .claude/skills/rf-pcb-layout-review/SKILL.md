---
name: rf-pcb-layout-review
description: Reviews RF PCB layouts - stack-up from real material data, 50-ohm trace calculation, ground return and via stitching/fencing, connector launches, PLL/TCXO isolation from digital and switching noise, decoupling placement, DRC and 3D checks. Invoke before routing RF boards, after any stack-up or trace-geometry change, and before PCB release (gate G7).
---

# RF PCB layout review

## Purpose / when to invoke
- Defining stack-up and 50 Ω geometry for PLL, RF conditioning and filter/antenna boards.
- Layout review before G7 / before fabrication release.
- After any substrate, thickness, copper weight or process change (triggers regression).

## Required inputs and authoritative sources
- Actual substrate material, thickness, copper weight and εr at frequency from the laminate datasheet (OPEN until ES-listed board is chosen; V2.1.11).
- Demonstrated process capability from `pcb-cnc-etch-fabrication` (min trace/space, isolation gap).
- Schematic review record, footprints verified against manufacturer drawings.

## Procedure
1. Stack-up: record material, h, t, εr (source + frequency), soldermask; no default FR-4 value without a source.
2. 50 Ω: compute microstrip / grounded CPW width with a recognized calculator or field solver; record inputs and result; check that the process can hold the width/gap tolerance. Prefer GCPW only if the gap is manufacturable.
3. Ground: continuous plane under RF; stitching vias along RF traces and around filter sections (spacing ≤ λ/20 at the highest frequency of concern, 10th harmonic); no plane slots under RF or SPI return paths.
4. Placement: BPF right after ADF4351 output; LPF last before antenna connector; short RF paths; filter sections isolated to limit input-output coupling (bypassing rejection).
5. Isolation: PLL loop filter, VTUNE and TCXO away from Nano clocks, SPI and switching regulators; keep-outs documented.
6. Decoupling: smallest cap closest to pin, short via to ground; avoid thermal relief on RF ground pads.
7. Connector launch: footprint per connector drawing; transition geometry documented.
8. DRC with process-specific rules; unconnected nets; 3D/mechanical clearance; board-to-board connector pinouts and polarity.

## Key equations (units)
- Guided wavelength λ_g = c / (f·√ε_eff) [m]; stitching pitch ≤ λ_g/20.
- Via inductance must be included in filter shunt elements (estimate with a cited formula, then verify).
- Failure modes: width chosen as "looks 50 Ω"; εr assumed; via fence gaps; LPF input/output traces running parallel (coupling kills stopband); isolation gap from milling creating CPW instead of microstrip.

## Tools / outputs
- KiCad DRC/3D — **KiCad NOT installed → DRC/3D BLOCKED**. openEMS NOT installed → EM verification BLOCKED; use test coupons + VNA when hardware exists.
- Python (numpy) for impedance estimates labelled CALCULATED with formula source.
- Outputs: `hardware/<board>/review/`, stack-up table in `requirements/interface_control_document.md`.

## Acceptance criteria / OPEN-BLOCKED
- All V2.1.8 "Before PCB release" items ticked with evidence; DRC clean or exceptions approved.
- OPEN-BLOCKED: unknown substrate data; process capability not demonstrated; KiCad/EM tools absent.

## Safety / escalation
- No Gerbers/CNC/etch outputs released without owner sign-off (G8). If in-house process cannot hold RF geometry, report it; do not relax the design silently.

## Master Brief links
[Brief](../../../CubeSat_CW_Transmitter_Claude_Code_Brief_V2.1.md): sections 9.2, V2.0.9, V2.0.11 (regression), V2.1.2 H, V2.1.8.

## Self-review checklist
- [ ] Stack-up values sourced.
- [ ] 50 Ω calculation inputs recorded and manufacturable.
- [ ] Stitching pitch checked vs λ_g/20 at 1468.5 MHz.
- [ ] PLL/TCXO isolated from digital/switching noise.
- [ ] DRC run or BLOCKED recorded.

## Worked check (M1) — CALCULATED, labelled sample input
Sample (ASSUMED, not a material spec): εr = 4.5, h = 1.6 mm. Hammerstad/Wheeler synthesis → w/h ≈ 1.88 → **w ≈ 3.0 mm** for 50 Ω microstrip, ε_eff ≈ 3.39. At 1468.5 MHz λ_g ≈ 0.111 m → stitching pitch ≤ **≈ 5.5 mm**. Must be recomputed with real laminate data.
