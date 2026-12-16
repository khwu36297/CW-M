# RF power-rail simulation (ngspice 47, behavioral)

Revision 2026-12-16. Runner: `simulation/power/run_power_sim.py`, with tests in `simulation/power/test_power_sim.py` (part of `tools/run_regression.py`). Netlists are in `simulation/power/netlists/`; raw logs and JSON are in `simulation/power/results/`.

**Status: SIMULATED (ngspice 47) with a BEHAVIORAL model.**
- No vendor SPICE models exist here for the MCP1642B-50 boost or the LDL1117S33R LDO, and their datasheets are not read yet.
- Therefore **every regulator, bead and VCO-pushing parameter is ASSUMED** (listed in `PARAMS` in the runner and in the JSON).
- The results show orders of magnitude and design sensitivities. They are not regulator performance.
- R-12 and the supply part of R-08 stay OPEN until measured (TP-0).

## Model

```
MCP1642B (5 V, 1 MHz ripple, Rout 0.1 Ω, 22 µF)
 → BLM18PG121SN1D bead (1 µH ∥ 120 Ω, 50 mΩ)
 → Cin 10 µF + 100 nF
 → LDL1117 core (3.3 V, 0.35 V dropout, PSRR 65 dB DC → 35 dB above 50 kHz, Rout 30 mΩ)
 → Cout 10 µF
 → 4 × 100 nF at the ADF4351
 → 113.5 mA load
```

Key-down load step on 5 V: 60 mA (switch bias + PA LDO) with a 10 µs edge, a deliberately fast worst case.

## Results

| Question | Result | Check |
|---|---|---|
| Boost ripple → VCO supply transfer | **−111.7 dB at 1 MHz**; −50 dB at 100 kHz | — |
| 3V3 ripple at the VCO (steady state) | **0.10 µV p-p** for 50 mV p-p of boost ripple; 0.31 µV p-p for 150 mV p-p | AC and transient agree within 6 dB ✓ |
| Supply-pushing spur at ±1 MHz (Kpush 10 MHz/V, ASSUMED upper bound) | **−157.5 dBc** typical; **−148 dBc** worst | ≤ −46 dBc ✓ (huge margin) |
| Key-down step | 5V0 dips 6.2 mV; 3V3 at the VCO dips 0.04 mV → **≤ 25 Hz** output frequency transient (loop corrects in about 8.5 µs) | < 1 kHz ✓ |
| Start-up (1 ms soft-start) | 3V3 rises **monotonically**, peaks at 3.295 V, settles at 3.294 V | Epson TCXO monotonic-rise requirement ✓; ≤ 3.6 V ✓ |

## Finding: ferrite-bead / LDO-input resonance at ≈ 52 kHz

The bead inductance and the 10 µF LDO input capacitor resonate at **52.5 kHz**. There the 5 V → VCO transfer peaks at **−32 dB**, compared with −112 dB at 1 MHz. Two things lie close to that frequency:
- the PLL loop bandwidth (18.7 kHz), which gives little suppression there;
- possible boost light-load (PFM) bursts or other low-frequency noise.

So energy on 5 V near 50 kHz would reach the VCO much more easily.

Damping options were checked with the same model (ad-hoc runs, recorded here):

| Variant | Resonance peak | Transfer at 1 MHz |
|---|---|---|
| Baseline (Cin ESR 10 mΩ) | −32.2 dB @ 52.5 kHz | −111.7 dB |
| Raise Cin ESR to 0.3 Ω | −39.3 dB | **−87.7 dB** (loses 24 dB) ✗ |
| Raise Cin ESR to 1.0 Ω | −40.2 dB | **−78.1 dB** (loses 34 dB) ✗ |
| Parallel damping branch 22 µF + 0.3 Ω | −41.3 dB | −112.0 dB |
| Parallel damping branch 47 µF + 0.3 Ω | −42.3 dB | −112.0 dB |
| **Parallel damping branch 47 µF + 0.15 Ω** | **−45.2 dB** (13 dB better) | **−112.3 dB** |

**Recommendation (PROPOSED):** keep the low-ESR ceramic Cin and add a **47 µF capacitor in series with about 0.15 Ω** across the LDO input. The optimum damping resistance is about √(L/C) ≈ 0.3 Ω. ES availability of a suitable 47 µF part and resistor still has to be checked. This becomes part of the schematic.

## Limitations
- Behavioral LDO: a two-segment PSRR curve with no load-dependent PSRR, noise density or dropout dynamics. Replace it with LDL1117 datasheet curves or a vendor model.
- Ideal boost: a triangle-wave ripple source. Switching spikes and ringing are not modelled, and these usually dominate at tens of MHz. Layout and radiated coupling into the RF and reference paths are not modelled (RK-19).
- VCO pushing is unknown for the ADF4351. The 1–10 MHz/V range is ASSUMED; even at 10 MHz/V the spurs are below −140 dBc.
- Nothing is MEASURED. TP-0 must measure 5V0 and 3V3_RF ripple (1 MHz and 50 kHz regions) and the close-in spectrum.
