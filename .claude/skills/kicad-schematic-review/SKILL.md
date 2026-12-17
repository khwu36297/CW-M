---
name: kicad-schematic-review
description: Reviews schematics before freeze - symbol pin-to-datasheet mapping, footprints, power/no-connect/exposed pads, logic-level compatibility, safe reset states, 50-ohm reference planes, test points and ERC. Invoke before any schematic freeze (gate G6), after adding or substituting a part, or when checking that the schematic matches the BOM and ICD.
---

# KiCad schematic review

## Purpose / when to invoke
- Schematic capture complete for a board, before layout (G6).
- After any symbol/footprint/part substitution.
- Reconciling schematic, `bom/bom.csv` (generated from the schematic by `tools/gen_bom.py`, ECR-023) and `requirements/interface_control_document.md`.

## Required inputs and authoritative sources
- Native KiCad project under `hardware/<board>/`.
- Exact datasheets (pinout, package drawing) from `research/datasheet_register.csv`.
- `bom/bom.csv` (generated from the schematic by `tools/gen_bom.py`, ECR-023) (MPN or explicit TBD), ICD connector pinouts, `reports/engineering_review_M1.md`.

## Procedure (explicit checks; V2.1.8 "Before schematic freeze")
1. Every component has exact MPN or is explicitly TBD; TBD parts block freeze for that block.
2. Symbol pin numbers/names match the datasheet pinout for the exact package; exposed/thermal pads connected per datasheet; NC pins really NC.
3. Power pins: every supply pin has a rail and local decoupling; rail voltages match regulator outputs and part ratings.
4. Logic levels: Nano 5 V outputs → ADF4351 CLK/DATA/LE/CE only via verified level translation; MUXOUT/LD back to Nano checked for VIH.
5. Reset/boot: RF enable and switch control default to OFF (pull-downs/pull-ups) during reset, bootloader, programming and fault.
6. RF path: 50 Ω reference planes annotated; BPF, RF switch, PA (study/footprint), LPF present in correct order; LPF last.
7. Test points for each rail, SPI lines, lock detect, RF nodes (with pad for SMA or U.FL where planned).
8. Protection, battery connector polarity, fuse, reverse-polarity element present.
9. Prohibited-module check (R-10): no RF modules, single MCU.
10. Run ERC; resolve or document every error/warning with justification.
11. Netlist ↔ BOM reconciliation (RefDes, qty, values).

## Common failure modes
- Generic library symbol whose pin order differs from the package; footprint for wrong package variant.
- Floating CE/PDBRF lines during Nano reset → uncontrolled RF.
- Decoupling shown on schematic but wrong value class for RF frequencies.
- Power flags masking real ERC errors.

## Tools / outputs
- KiCad (`kicad-cli sch erc`) — **KiCad is NOT installed**: ERC, netlist export and review are BLOCKED; a review of a drawing/text netlist may be done but labelled "manual, ERC not run".
- Outputs: `hardware/<board>/review/erc_report.*`, schematic review record in `reports/`.

## Acceptance criteria / OPEN-BLOCKED
- ERC clean or each exception documented and approved; all checklist items ticked with evidence.
- OPEN-BLOCKED: KiCad absent; any part TBD in a critical block; datasheet pinout not obtained.

## Safety / escalation
- Schematic freeze and any deviation from checklist need owner approval. Do not proceed to layout (G7) with open critical ERC errors.

## Master Brief links
[Brief](../../../CubeSat_CW_Transmitter_Claude_Code_Brief_V2.1.md): sections 6.1, 9.2, V2.0.9, V2.0.16 (G6), V2.1.2 H, V2.1.8.

## Self-review checklist
- [ ] Pin map checked against package drawing for every IC.
- [ ] Safe default states for all RF-enable lines.
- [ ] Level translation verified from datasheet VIH/VIL/abs-max.
- [ ] ERC run (or BLOCKED recorded).
- [ ] Schematic, BOM and ICD agree.

## Worked check (M1) — sample review item
Labelled sample: Nano D13 (SPI SCK, 5 V) wired directly to ADF4351 CLK. Result: **FAIL / BLOCKED** — level compatibility unverified against ADF4351 datasheet input limits; requires translator per V2.0.14/6.1. Second check: ERC status for all boards = **BLOCKED (KiCad not installed, audit 2026-12-15)**.
