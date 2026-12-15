# Independent cross-check: ideal LPF-C7 in ngspice 47 (main agent, 2026-12-15)

Purpose: give the filter calculation a check from a third tool. It shares no code with `calculations/filter_synthesis.py` (Python/scikit-rf) or the Qucs-S runs in `simulation/filters/`.

Netlist: `lpf_c7_ideal.cir`. It uses ideal L and C with E-series values: 18 pF – 56 nH – 33 pF – 56 nH – 33 pF – 56 nH – 18 pF, between 50 Ω terminations. S21 is taken as 2·V(out).

Run:

```powershell
C:\Users\ACER\tools\ngspice-47\Spice64\bin\ngspice_con.exe -b simulation\crosscheck\lpf_c7_ideal.cir
```

| Frequency | ngspice 47 S21 | Python ideal model S21 (nearest grid point) |
|---|---|---|
| 146.85 MHz | −0.0001 dB | −0.000 dB (147.0 MHz) |
| 293.70 MHz (H2) | −31.63 dB | −31.72 dB (294.0 MHz) |
| 440.55 MHz (H3) | −62.09 dB | −62.16 dB (441.0 MHz) |
| 587.40 MHz (H4) | −81.25 dB | −81.20 dB (587.0 MHz) |

**Result:** the two tools agree within 0.1 dB. The remaining difference is explained by the Python model's frequency grid, which is about 0.3–0.45 MHz off the harmonic frequencies. Status: **SIMULATED** (ngspice 47) for the ideal model only. Lossy and parasitic effects are covered by `reports/filter_simulation.md`.
