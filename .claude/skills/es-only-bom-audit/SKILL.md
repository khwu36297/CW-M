---
name: es-only-bom-audit
description: Audits bom/bom.csv (generated from the schematic, ECR-023) and bom/es_availability.md against the Electronic Source Thailand (ES) only procurement rule - exact MPN, package, datasheet, dated listing evidence, prohibited-module and single-MCU checks, and substitution control. Invoke when adding or changing any purchased part, before G3/G8, or when a part's ES availability is questioned.
---

# ES-only BOM audit

## Purpose / when to invoke
- Adding/changing a BOM line or substitute.
- Before component-selection gate (G3) and BOM freeze (G8).
- Checking R-10 (one MCU, no prohibited modules) at BOM level.

## Required inputs and authoritative sources
- `bom/bom.csv` (generated from the schematic by `tools/gen_bom.py`, ECR-023), `bom/es_availability.md`, `research/datasheet_register.csv`, `research/source_register.md`.
- ES product pages (only source for availability); manufacturer datasheets (only source for electrical truth).

## Procedure
1. Schema check: columns RefDes, Qty, Description, Manufacturer, MPN, Value/rating, Package, Voltage/current/frequency, Datasheet, ES product page, ES status, Unit price, Design status, Notes.
2. For each line: exact MPN and package; datasheet URL + revision in datasheet register.
3. ES evidence: exact product URL (not a category or search page), displayed MPN, package, stock text, price only if visible, date checked. If the page cannot be accessed or is ambiguous → `ES availability unverified`.
4. Match: ES listing MPN/package equals BOM MPN/package exactly; a similar part or module is not a match.
5. Prohibited check: no SA818, DRA818, Si4463, CC1101, AX5043, HC-12, LoRa modules, HackRF/PlutoSDR, handheld radios, or any RF module; exactly one MCU (Nano); ADF4351 as IC not a module.
6. Substitutes: require datasheet comparison, footprint/thermal/RF review, re-run of affected calcs/sims, owner approval → log via `engineering-change-review`.
7. If ES lacks an item: propose only (a) an ES-confirmed alternative, (b) redesign, or (c) owner decision on policy. Never another supplier.
8. Reconcile BOM ↔ schematic netlist (RefDes, qty, values).

## Common failure modes
- Inferring stock from search snippets or old results; category page used as proof.
- Marketplace description used for ratings; invented part numbers.
- Breakout/module board silently replacing an IC (e.g. ADF4351 module).
- Price/stock copied without date.

## Tools / outputs
- pandas script check of `bom/bom.csv` (generated from the schematic by `tools/gen_bom.py`, ECR-023) (allowed status values: Verified / unavailable / unclear / not checked; design status Proposed / approved / fitted).
- Browsing ES requires network access; if unavailable, all statuses stay `not checked` / unverified.
- Outputs: `bom/bom.csv` (generated from the schematic by `tools/gen_bom.py`, ECR-023), `bom/es_availability.md` (evidence table with dates).

## Acceptance criteria / OPEN-BLOCKED
- Approved procurement BOM includes only lines with ES status Verified on a stated date, exact MPN, datasheet.
- OPEN-BLOCKED: any critical part (ADF4351, TCXO, Nano, regulators, level shifter, RF passives, SMA, attenuators, 18650) unverified.

## Safety / escalation
- Claude never purchases or commits funds; purchases and any procurement-policy change need owner approval (V2.1.9). Never enter payment or account data.

## Master Brief links
[Brief](../../../CubeSat_CW_Transmitter_Claude_Code_Brief_V2.1.md): sections 2.1, 12, V2.0.10, V2.1.2 M, V2.1.6.

## Self-review checklist
- [ ] No part number or stock invented; every claim has URL + date.
- [ ] MPN/package exact match.
- [ ] Prohibited/one-MCU check done.
- [ ] Unverified items excluded from approved BOM.
- [ ] Substitutions logged and approved.

## Worked check (M1) — labelled sample input
Sample line: `U2, 1, Frequency synthesizer, Analog Devices, MPN=TBD, Package=TBD, ES page=—, ES status=not checked`. Audit result: **OPEN-BLOCKED** — excluded from approved BOM; G3 cannot pass for the PLL board. A line "ADF4351 module board" would **FAIL** R-10/scope (module, not IC).
