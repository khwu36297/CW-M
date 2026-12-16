# ADIsimPLL V5.90 — design entry sheet (ADF4351, 146.850 MHz CW)

Program: `C:\Program Files (x86)\Applied Radio Labs\ADIsimPLL Ver 5.90\bin\SimPLL_AD.exe`. The help file `ADIsimPLL.chm` is in the same folder.

Every value below comes from `calculations/design_parameters.json` (revision P0.3). Use these values only. If ADIsimPLL forces a different value, write down what it used in the results file.

## 1. New design (File → New / design wizard)

| Wizard field | Enter | Source / note |
|---|---|---|
| PLL chip | **ADF4351** | SPECIFIED |
| Output frequency | **146.85 MHz** (single frequency; min = max = 146.85 MHz) | SPECIFIED |
| Output divider / VCO | VCO 2349.6 MHz, RF divider **÷16**, feedback **fundamental** (from the VCO) | ECR-003 |
| Reference frequency | **32 MHz** | Epson TG2520SMN, ES 005701398 |
| Reference doubler / ÷2 | **off / off** | |
| R counter | **2** → PFD **16 MHz** | |
| Mode | **Fractional-N**, MOD = **20** (INT 146, FRAC 17) | Prescaler 4/5 |
| Channel spacing (if asked) | 800 kHz at the VCO (= f_PFD/MOD), i.e. 50 kHz at the output | |
| Loop filter type | **Passive, 3rd order** (3-pole: C1, R2-C2, R3-C3) | Same topology as the cross-check |
| Charge-pump current | **2.50 mA** (RSET 5.1 kΩ, current-setting code 7) | Confirm the code in ADIsimPLL's chip panel |
| Loop bandwidth | **20 kHz** | PROPOSED |
| Phase margin | **60°** | PROPOSED |
| Kvco | Leave the **ADF4351 built-in model** value. **Record what it uses** at 2349.6 MHz | The datasheet excerpt says 40 MHz/V; this is a check |
| Reference phase noise | Not yet known: the Epson datasheet is unread. Use ADIsimPLL's default or a generic TCXO and **record it as ASSUMED** | OPEN |
| Noise / spur mode | Low-noise mode (R2 DB30:29 = 00), as in the register image | |

## 2. Optimise / component values
1. Let ADIsimPLL compute the ideal values, then use its **"Round to standard values"** option. Pick E12 for capacitors and E24 for resistors if asked.
2. After rounding, check that BW ≥ 18 kHz and PM ≥ 55°.

## 3. What to save (into `C:\CW\simulation\pll\`)
- [ ] The native project file: **File → Save As → `adf4351_146p85_32MHz.pll`**
- [ ] The report: **Report / Print → PDF**, saved as `adisimpll_report.pdf` (or copy the Report tab text into `adisimpll_report.txt`)
- [ ] Screenshots or exports: open-loop gain/phase, closed-loop response, phase-noise plot, frequency-settling (lock time) plot
- [ ] Fill in **`adisimpll_result.json`** (copy it from `adisimpll_result_TEMPLATE.json`) with:
  - C1, C2, C3, R2, R3 (rounded values)
  - BW and PM after rounding
  - the Kvco and I_CP ADIsimPLL used
  - integrated phase noise / jitter if shown
  - the predicted reference and fractional spur levels, if shown
  - lock time to 1 kHz (if shown)

## 4. Then run the comparison (main agent or you)

```powershell
py simulation/pll/compare_adisimpll.py
```

This script:
- rebuilds the open-loop gain from ADIsimPLL's component values with the independent equations in `calculations/pll_loop_filter.py`;
- checks that BW and PM agree with ADIsimPLL within 10 %;
- compares against the cross-check values (5.6 nF / 150 nF / 1.2 nF / 180 Ω / 820 Ω);
- runs a Monte Carlo on the ADIsimPLL values;
- writes `simulation/pll/comparison.json`.

## 5. Gate rule
The loop filter is unblocked for schematic and fabrication only when all of these hold:
1. The ADIsimPLL project and report are saved.
2. The independent check agrees within 10 % on BW and within 3° on PM.
3. The Monte Carlo PM minimum is ≥ 45°.
4. The exact parts (MPNs) are confirmed on ES.

Until the Epson TCXO datasheet is read, the phase-noise and spur predictions stay **SIMULATED with ASSUMED reference noise**.
