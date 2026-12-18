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

**Update 2026-12-16:** the reference noise has been entered (run 3, Point/Floor model fitted to the Epson chart). Phase-noise predictions are now SIMULATED with typical datasheet reference noise. Reference spurs are still not modelled.

## 6. Re-run with the real reference phase noise (added 2026-12-16)

The first runs left reference noise out: the report's "Ref" column showed "--". Enter the Epson TG2520SMN noise profile at **32 MHz** as a custom reference. Open the **Reference** node in the left tree; it is set to `custom`. Enter these points:

| Offset | dBc/Hz (32 MHz, typical, read from the chart on datasheet p.10) |
|---|---|
| 1 Hz | −63 |
| 10 Hz | −92 |
| 100 Hz | −117 |
| 1 kHz | −139 |
| 10 kHz | −156 |
| 100 kHz | −161 |
| 1 MHz | −162 |

Expected effect (CALCULATED: reference noise scaled to the 146.85 MHz output is the TCXO value + 20·log10(146.85/32) = +13.2 dB):
- At 100 Hz offset the output noise becomes reference-dominated, about −104 dBc/Hz instead of −111.5.
- At 1 kHz the TCXO contributes about −126 dBc/Hz against a total of −112.5, so the total changes very little.
- Above the loop bandwidth nothing changes.

The loop-filter component values must not change. Paste the new report so it can be saved as `adisimpll_report_run3_refnoise.txt`.

## Run 4 (requested, owner manual run; Message 29 item 2): snapped ES loop-filter values

ADIsimPLL V5.90 is GUI-only (cannot be scripted). Open `adf4351_146p85_32MHz.pll` (run 3 setup, TCXO noise kept),
switch the loop filter to "fixed components" (do not re-synthesise) and enter the ES values that are on the
schematic (design_parameters.json loop_filter, ECR-007):

| ADIsimPLL name | Project name | Value |
|---|---|---|
| C1 | C1 (C_LF11 ‖ C_LF12) | 4.4 nF |
| C2 | C2 (C_LF21 ‖ C_LF22) | 147 nF |
| R1 | R2 (R_LF2) | 232 Ω |
| R2 | R3 (R_LF3) | 1.62 kΩ |
| C3 | C3 (C_LF3) | 680 pF |

Record: loop bandwidth, phase margin, phase-noise table (100 Hz … 1 MHz), lock time to 1 kHz / 10 Hz (same
146.84 → 146.86 MHz transient). Save as `adisimpll_report_run4_es.txt` + the .pll. Independent prediction to compare
(`es_loop_check.json`): 18.71 kHz / 61.1°; phase noise within +0.6 dB of run 3; lock time about the same as run 3
(the linear model gives 66 vs 64 µs to 1 kHz for ES vs run-2 values; its absolute value does not match ADIsimPLL).
