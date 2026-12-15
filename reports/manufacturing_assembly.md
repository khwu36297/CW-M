# Manufacturing, assembly, inspection and rework (preliminary)

Revision P0.2, 2026-12-15. **No fabrication files may be released before gates G6–G8** (Master Brief V2.0.16).

## 1. Fabrication route per board (PROPOSED, to be decided after coupon tests)

| Board | Content | Candidate route | Rationale / risk |
|---|---|---|---|
| Control / power | Nano socket, translator, regulators | CNC isolation milling or etching | Low-frequency board; geometry is not critical |
| PLL | ADF4351 LFCSP-32 (0.5 mm pitch, exposed pad), TCXO, loop filter | **Risky in-house.** The 0.5 mm pitch and a soldered exposed pad with a via array need fine features and plated vias | Consider a professionally fabricated 2-layer board. This would need an owner decision because ES supplies no PCB service |
| RF chain (BPF, switch, PA, LPF) | 0603 L/C, SMA | CNC or etching; the Manhattan style allowed by course s2 is an alternative | 50 Ω line width depends on the measured substrate |
| Antenna | Dipole + feed | Mechanical | — |

**Materials gap:** ES lists no copper-clad FR-4 and no ferric chloride (`bom/es_availability.md` E-5). The owner must decide how to source them.

## 2. Process capability (to be MEASURED, not assumed)

Mill and/or etch a test coupon with:
- trace/space ladders of 0.15–0.5 mm;
- isolation-gap ladders;
- drill sizes of 0.6–1.0 mm;
- a 50 Ω microstrip sample, measured on the VNA;
- an LFCSP-32 footprint trial.

Measure widths with a microscope or calipers and record the results in `pcb_fabrication/<route>/capability.md`. The rule profiles must then be derived from those measurements.

## 3. Chemical-etching safety (course s10.3)
- Etch only in the designated area, wearing gloves and eye protection.
- Dispose of used etchant as chemical waste. **Never pour it down the drain.**
- Inspect for undercut, shorts and opens. Measure trace width against the design.

## 4. Assembly order
1. **Power board.** Run TP-0 steps 1–3 with no ICs fitted.
2. **Nano board.** Fit it in its socket and check the reset-state outputs (TP-0 step 5).
3. **PLL board.**
   - Solder the ADF4351 exposed pad (hot air or a reflow plate), and fit the TCXO and loop filter.
   - Check rails before inserting the Nano.
   - Write registers with RF disabled and confirm lock.
4. **RF chain.** Before connecting a source, measure each filter on the VNA as a standalone block.
5. **Integration.** Run TP-1A in conducted mode only, into a 50 Ω load or the rated attenuator chain.

## 5. Inspection checklist
- Polarity of every polarised part.
- Orientation of the pin-1 marks.
- No solder bridges on the LFCSP: inspect under a microscope and check continuity of adjacent pins.
- Exposed-pad ground continuity.
- SMA launch ground continuity.
- Insulation between rails.

## 6. Rework rules
After any rework of an RF block, re-measure it on the VNA. After any component substitution, raise an ECR and rerun the regression.
