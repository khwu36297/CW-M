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

## Independent cross-check 2: ideal BPF-ES in ngspice 47 (2026-12-16)

Netlist: `bpf_es_ideal.cir`. Ideal L and C: 3 × 33 nH; 18 pF end-coupling, 18/22/18 pF resonators, 6.8 pF internal coupling; 50 Ω terminations.

| Quantity | ngspice ideal | `reports/bpf_es_redesign.md` (realistic, Q 35 + parasitics) |
|---|---|---|
| S21 at 146.85 MHz | −0.001 dB (lossless) | −1.99 dB (finite Q) |
| 3 dB band | 129.3–174.6 MHz | 129.0–170.9 MHz |
| H2 293.7 MHz | −23.7 dB | −23.8 dB |
| H3 440.55 MHz | −29.1 dB | −30.7 dB |
| H4 / H5 | −31.8 / −33.8 dB | −36.4 / −43.3 dB (capacitor ESL adds rejection) |

**Conclusion:** the topology and values agree.
- **H2:** within 0.1 dB.
- **Upper band edge:** about 3.7 MHz lower in the realistic model, as expected from finite Q.
- **H4–H5:** the realistic model credits 5–10 dB more than the ideal network, because of the ESL notch. The LPF alone supplies ≥ 81 dB there (ideal), so the cascade margin does not depend on this.

Status: **SIMULATED** (ngspice 47), ideal model.
