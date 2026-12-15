---
name: pcb-cnc-etch-fabrication
description: Establishes in-house CNC isolation-milling and chemical-etching rule profiles from measured coupon capability, prepares and inspects toolpaths/artwork, and defines post-fabrication inspection. Invoke when choosing a fabrication route per board, creating CNC or etch outputs, analysing test coupons, or preparing a fabrication package for owner approval.
---

# PCB fabrication: CNC milling and chemical etching

## Purpose / when to invoke
- Comparing CNC vs etching for each board (control board vs RF boards may differ).
- Generating/inspecting isolation toolpaths or etch artwork (only after G7 review and toward G8).
- Measuring coupons and turning them into design-rule profiles.

## Required inputs and authoritative sources
- Machine/process specifications from the owner, or MEASURED coupon results (no invented capability).
- Copper-clad material datasheet (ES-listed; via `es-only-bom-audit`).
- Reviewed layout (`rf-pcb-layout-review`) and required RF geometry.

## Procedure
1. Coupon: design a test coupon with trace widths, gaps, pads, drills, a 50 Ω line + through-line for VNA, and an isolation-gap ladder.
2. Fabricate (human task) and MEASURE: trace width, gap, undercut (etch), burrs (CNC), copper thickness, drill registration, continuity/isolation. Record with photos and instrument.
3. Build separate rule profiles `cnc` and `etch` (min trace, min space, isolation gap, annular ring, drill sizes, tolerances). Store with evidence links.
4. Compare to layout needs: if a profile cannot hold RF width/gap tolerance, mark that route unsuitable for that board.
5. CNC: tool type/diameter, V-bit angle, depth of cut, runout; compute effective isolation width; generate preview; inspect every toolpath for unisolated nets.
6. Etch: artwork polarity/mirroring, scale check (print a ruler), compensation for undercut; resist process notes; safe handling and disposal of etchant per lab rules.
7. Post-fab inspection: shorts/opens (continuity), trace widths vs design, pad integrity, via/ground-stitch continuity, flatness.
8. Package: revision, checksum (e.g. `certutil -hashfile <file> SHA256`), inspection record, owner approval line.

## Key equations (units)
- V-bit cut width at depth d: w = w_tip + 2·d·tan(θ/2) [mm].
- Etch: final width ≈ artwork width − 2·undercut (measured per side) [mm].
- Failure modes: depth variation from board warp → width variation → impedance error; copper burrs shorting gaps; mirrored etch artwork; assuming both methods suit RF boards; unmeasured "minimum trace" from the internet.

## Tools / outputs
- KiCad Gerber/drill export — **KiCad NOT installed → output generation BLOCKED**. CAM/toolpath software: not audited → record as OPEN. Gerber viewer inspection required before release.
- Outputs (only after sign-off): `pcb_fabrication/gerber/`, `drill/`, `cnc/`, `etching/`; coupon data in `test/raw_data/`.

## Acceptance criteria / OPEN-BLOCKED
- Profile is valid only with MEASURED coupon evidence; fabrication package complete with checksum and inspection.
- OPEN-BLOCKED: no coupon data; no owner approval (G8); toolchain missing.

## Safety / escalation
- Etchant and milling dust: follow lab PPE, ventilation, disposal rules; humans perform fabrication. Never send files to fabrication without G8 owner approval (V2.1.9).

## Master Brief links
[Brief](../../../CubeSat_CW_Transmitter_Claude_Code_Brief_V2.1.md): sections 9.1, 9.3, V2.0.9 (CNC vs etching), V2.1.2 H, V2.1.8.

## Self-review checklist
- [ ] Rule profiles reference measured coupons.
- [ ] Each board assigned a route with justification.
- [ ] Toolpath/artwork previews inspected.
- [ ] Checksums and revision recorded.
- [ ] Owner approval captured before release.

## Worked check (M1) — CALCULATED, labelled sample input
Sample tool (not a measured spec): 30° V-bit, 0.1 mm tip, 0.1 mm depth → w = 0.1 + 2·0.1·tan(15°) ≈ **0.154 mm** isolation. A ±0.05 mm depth error changes the cut width by ≈ ±0.027 mm (2·0.05·tan 15°) — compare to the 50 Ω gap tolerance before choosing CNC for RF boards. Status: sample only; capability OPEN.
