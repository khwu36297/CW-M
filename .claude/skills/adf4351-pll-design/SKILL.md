---
name: adf4351-pll-design
description: ADF4351 frequency plan, frequency-error budget, R0-R5 register generation, spur/integer-boundary review and loop-filter gating. Invoke when touching calculations/frequency_plan.py or adf4351_registers.py, the reference/TCXO choice, charge-pump/RSET/Kvco values, loop-filter components, or lock-detect behaviour.
---

# ADF4351 PLL and frequency synthesis

## Purpose / when to invoke
- Any change to f_ref, R counter, doubler/div2, INT/FRAC/MOD, output divider, Icp, RSET, Kvco or output power.
- Generating or reviewing register words R0–R5, write order, MUXOUT/lock detect.
- Loop-filter design or review, spur analysis, integer-N alternative studies.

## Required inputs and authoritative sources
- `calculations/design_parameters.json` → `synthesizer`, `tcxo_budget_assumptions`, `carrier`.
- Official ADF4351 datasheet (exact revision recorded in `research/source_register.md`) and official ADI loop-filter guidance / ADIsimPLL.
- Exact TCXO datasheet (not yet selected: OPEN).

## Procedure
1. Frequency plan: f_VCO = f_RF × D; f_PFD = f_ref × (1+doubler)/(R × (1+div2)); N = f_VCO / f_PFD = INT + FRAC/MOD. Check INT/FRAC/MOD bounds, prescaler, f_PFD max and VCO range **from the datasheet**, not memory.
2. Run `py calculations/frequency_plan.py` and `py calculations/adf4351_registers.py`. Confirm the regenerated f_RF equals 146.850000 MHz exactly (error 0 Hz) and print the bit-field table plus hex words.
3. Independently re-derive each register word by hand or second implementation; compare with any official programming example. Pytest must cover bit fields, bounds, invalid inputs.
4. Verify write order (R5 → R0), mute-till-lock, band-select clock divider (≤ datasheet limit), phase-detector polarity for the chosen passive filter, feedback select, output enable/power.
5. Frequency-error budget: sum TCXO initial, temperature, supply/load, ageing, reflow, plus instrument uncertainty (worst-case linear sum and RSS). Must be ≤ ±1 kHz with margin.
6. Spur review: list reference spurs (f0 ± n·f_PFD/D after divider as applicable), fractional spurs, and integer-boundary spurs; classify each as in-band, OOB (≤ ±12.5 kHz) or spurious domain.
7. Integer-N alternatives: evaluate only with a real ES-available reference and datasheet-legal PFD; compare phase noise, spurs, loop bandwidth, availability. Do not switch because the arithmetic is tidy.
8. Loop filter: use official topology and ADIsimPLL (targets 20 kHz BW, 60° PM are PROPOSED). Then independent hand check and Monte Carlo on R/C, Kvco, Icp.

## Key equations (units)
- Δf(Hz) = f_RF(Hz) × ε(ppm) × 1e-6.
- Kvco in MHz/V, Icp in mA, BW in Hz, PM in degrees; f_PFD in Hz.
- Failure modes: assuming 5.1 kΩ RSET gives exactly 2.50 mA; using Kvco 40 MHz/V (ASSUMED-UNVERIFIED); feedback "divided" vs "fundamental" mismatch changing N; forgetting band-select clock limit; generic SPICE loop filter presented as ADI-equivalent.

## Tools / outputs
- `calculations/frequency_plan.py`, `calculations/adf4351_registers.py`, `calculations/tests/`, `py -m pytest calculations/tests -q`, `py tools/run_regression.py`.
- Outputs: register table/hex under `calculations/output/`, `simulation/pll/` (native ADIsimPLL files when available).

## Acceptance criteria / OPEN-BLOCKED
- Frequency arithmetic and registers: CALCULATED once tests pass and independent check agrees.
- **ADIsimPLL is NOT installed** → loop filter, phase noise, lock time are **OPEN-BLOCKED for fabrication**. No R/C values may be marked approved. A home-built model is a cross-check only.
- R-02 stays OPEN until MEASURED.

## Safety / escalation
- Changing the synthesizer IC, reference frequency, or the 146.850000 MHz carrier needs owner approval (V2.1.9). 5 V Nano lines must not drive ADF4351 inputs without verified level translation.

## Master Brief links
[Brief](../../../CubeSat_CW_Transmitter_Claude_Code_Brief_V2.1.md): sections 5, 6.1, V2.0.4, V2.0.6 (close-in spurs), V2.1.2 C, V2.0.18.

## Self-review checklist
- [ ] Every limit used is cited to a datasheet page, not memory.
- [ ] Hex words reproduced independently.
- [ ] Error budget includes instrument uncertainty.
- [ ] Integer-boundary and fractional spurs listed with classification.
- [ ] Loop filter labelled BLOCKED while ADIsimPLL unavailable.

## Worked check (M1) — CALCULATED
Baseline P0.2 (ECR-003): 32 MHz TCXO, R = 2 → f_PFD = 16 MHz, N = 146.85 = 146 + 17/20; integer boundary 147 × 16 = 2352 MHz is 2.4 MHz from the VCO → **±150 kHz** at the output. Former 25 MHz example for comparison: D = 16 → f_VCO = 2349.6 MHz; f_PFD = 25 MHz → N = 93.984 = 93 + 123/125 → f_RF = 93.984 × 25 / 16 = **146.850000 MHz** (0 Hz arithmetic error). ±0.5 ppm → ±73.4 Hz. Integer boundary: 94 × 25 = 2350 MHz is 400 kHz from f_VCO → appears ≈ **25 kHz** from the carrier after ÷16, outside ±12.5 kHz, so it is a spurious-domain emission that must be ≤ −40 dBc (close-in RBW measurement required).

**Update 2026-12-16 (ECR-005/006):** the baseline reference path is now RDIV2 = 1, R = 1, which gives the same 16 MHz PFD with a 50 % duty reference. R2 = 0x19004E42. Always build the plan with `frequency_plan.plan_from_parameters()`. Loop filter from ADIsimPLL V5.90 (Kvco 30.46 MHz/V, I_CP 2.5 mA): C1 4.7 nF, C2 150 nF, C3 680 pF, R2 240 Ω, R3 1.6 kΩ. Check it with `py simulation/pll/compare_adisimpll.py`.
