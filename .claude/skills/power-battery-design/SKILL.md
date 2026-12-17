---
name: power-battery-design
description: Designs and reviews the hybrid power system (bench supply plus protected 1-cell 18650) - power tree, rail current budget, regulator topology, protection, UVLO, back-feed prevention, ripple/PSRR and thermal checks. Invoke when selecting regulators or protection, computing current/runtime for R-12, or reviewing battery safety and RF supply noise.
---

# Power and battery design

## Purpose / when to invoke
- Building the power tree and per-rail current budget (idle, PLL lock, key-down, worst-case TX, startup, fault).
- Choosing regulators (LDO, buck, boost, buck-boost), protection, switch-over between bench and battery.
- Estimating runtime or reporting idle/TX current (R-12).

## Required inputs and authoritative sources
- Exact datasheets of every load (Nano board variant, ADF4351, TCXO, level shifter, switch, PA) and of the 18650 cell and protection IC — from `research/datasheet_register.csv`. Exact Nano variant and cell are OPEN (V2.0.18).
- `bom/bom.csv` (generated from the schematic by `tools/gen_bom.py`, ECR-023) for which parts are fitted; `design_parameters.json` for any rail assumptions.

## Procedure
1. List rails required by datasheets (5 V Nano rail or documented alternative; clean low-noise rail(s) for ADF4351/TCXO; separate PA rail only if a PA is installed).
2. Per rail: typical and max current per operating state, startup surge, duty cycle. No regulator selection before this table exists.
3. Input range: use the cell datasheet min cutoff to max charge voltage. A single cell cannot directly supply a regulated 5 V rail; check whether buck, boost or buck-boost is needed across the full range.
4. For each regulator: dropout/headroom at min input, P_diss, θ_JA thermal rise, quiescent current, PSRR at relevant frequencies, switching frequency and its harmonics vs 146.85 MHz and PLL loop bandwidth.
5. Protection: overcharge/overdischarge/overcurrent/short (protected cell or protection circuit), reverse polarity, fuse/current limit, UVLO and safe shutdown, connector polarity and retention.
6. Source selection: prevent back-feed between bench and battery (ideal diode/OR-ing or mechanical interlock). Charging is external unless a verified charger design is in scope.
7. Layout notes for `rf-pcb-layout-review`: separate RF/PLL supply domain, bulk + local decoupling, return-current paths.
8. Runtime only from datasheet-backed or MEASURED currents with stated usable-capacity derating.

## Key equations (units)
- LDO: P_diss(W) = (V_in − V_out)·I_load + V_in·I_q; T_j = T_a + P_diss·θ_JA.
- Switcher input current: I_in = V_out·I_out / (η·V_in).
- Runtime(h) = C_usable(Ah) / I_avg(A); I_avg = Σ I_state·duty_state.
- Failure modes: LDO dropout near end of discharge; Nano VIN path assumed valid on one cell; switcher spurs inside PLL loop BW or near carrier; back-feeding the bench supply; generic TP4056-style board assumed suitable.

## Tools / outputs
- Python for budgets (`calculations/` power budget script when created); ngspice/LTspice NOT installed → transient/ripple/startup simulation BLOCKED; state this.
- Outputs: power tree in `requirements/interface_control_document.md`, budget tables under `calculations/output/`, risks in `requirements/risk_fmea_register.md`.

## Acceptance criteria / OPEN-BLOCKED
- Every rail meets headroom at min battery voltage, thermal limits with margin, and noise requirements of loads.
- OPEN-BLOCKED: any load current without datasheet; ripple/startup without simulation or measurement; R-12 until idle and TX current MEASURED in both bench and battery modes.

## Safety / escalation
- Battery disconnected until power path verified (V2.1.8). Current-limited bench supply for first power. Li-ion charging only with a verified solution. Escalate any thermal or protection doubt to the lab supervisor.

## Master Brief links
[Brief](../../../CubeSat_CW_Transmitter_Claude_Code_Brief_V2.1.md): sections 6.2, V2.0.5, V2.1.2 E, V2.1.8 (before first power), 11.1.

## Self-review checklist
- [ ] Current table exists per rail and per state, with sources.
- [ ] Full cell voltage range analysed; no direct cell-to-5 V assumption.
- [ ] Back-feed, reverse polarity, UVLO addressed.
- [ ] Switcher frequency spur plan checked.
- [ ] Runtime labelled with its evidence status.

## Worked check (M1) — CALCULATED, labelled sample input
Sample (not datasheet values): 3.3 V LDO, I_load = 100 mA. At V_in = 4.2 V → P_diss ≈ (4.2 − 3.3)·0.1 = **0.09 W** (ignoring I_q). At V_in = 3.0 V headroom = −0.3 V → LDO **cannot regulate**: an LDO from one cell fails near end of discharge unless the cell cutoff and dropout are shown to leave headroom. Status: OPEN until real cell/regulator datasheets are used.
