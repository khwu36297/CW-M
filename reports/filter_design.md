# Source-cleanup BPF and final harmonic LPF: design report (M1)

> **Superseded BPF 2026-12-16 (ECR-008):** the BPF is now **BPF-ES** (33 nH; 18/22/6.8 pF), because ES has no 27 nH or 24 pF parts. See [bpf_es_redesign.md](bpf_es_redesign.md). The LPF-C7 below is unchanged and ES-verified.

> **Update 2026-12-16:** the designs are now also **SIMULATED** in qucsator (Qucs-S 26.2.0). See [filter_simulation.md](filter_simulation.md). The same-model results agree to < 1e-11 dB. The BPF's H7 notch and its 1.45 GHz parasitic pass-band are **layout-sensitive**, so do not credit BPF rejection above about H5: the LPF must carry H6–H10. The header statement below that "no simulator is installed" is superseded.

**Document status: PROPOSED design with CALCULATED evidence only.** No circuit or EM simulator is installed, so no result in this report is SIMULATED. No hardware exists, so nothing is MEASURED. R-08 stays **OPEN**: compliance can only be shown by the Appendix B measurement.

| Item | Status |
|---|---|
| Topology, order and element values | PROPOSED |
| S-parameters, IL, rejection, Monte Carlo | CALCULATED (lumped ABCD network algebra, cross-checked with scikit-rf 2.3.0 cascade, max deviation < 1e-12 dB) |
| Inductor Q, SRF, capacitor ESR/ESL, pad/via parasitics | ASSUMED (no datasheet or S2P data read yet) |
| Source harmonic spectrum (input to R_n) | ILLUSTRATIVE (App. B.3 ideal square wave plus ASSUMED −20 dBc even harmonics, from `harmonic_rejection.py`) |
| Per-value ES availability | ES value availability not checked |
| R-08 (spurious ≤ −40 dBc) | OPEN, pending measurement |

Reproduce with `cd calculations; py filter_synthesis.py` (about 5 s). Tests: `py -m pytest calculations/tests -q -p no:anyio`.
Outputs are in `calculations/output/`:
- `filter_synthesis.json`: all candidates, the pair screening and the proposed design
- `filter_montecarlo.json`
- `filter_{bpf,lpf,cascade}_{ideal,realistic}.s2p`, covering 1 MHz to 1600 MHz in 1 MHz steps
- `filter_{bpf,lpf,cascade}_wideband.png`, `filter_passband_candidates.png` and `filter_cascade_montecarlo.png`

Parameter revision: P0.2 (2026-12-15).

---

## 1. Requirements used

Chain position (Brief 4.2, 7.1, 7.2, V2.0.6): ADF4351 → **BPF** → RF switch → [PA?] → **LPF** → antenna port. The LPF stays the last RF filter.

The required relative rejection is R_n = L_src(n) − (−46 dBc). This is the PROPOSED design target with 6 dB of margin to the −40 dBc SPECIFIED limit. The values come from `harmonic_rejection.py`:

| n | f (MHz) | Source level (dBc) | Source basis | R_n (dB) |
|---|---|---|---|---|
| 2 | 293.70 | −20.0 | ASSUMED placeholder | 26.0 |
| 3 | 440.55 | −9.54 | ideal square wave | 36.46 |
| 4 | 587.40 | −20.0 | ASSUMED | 26.0 |
| 5 | 734.25 | −13.98 | ideal square wave | 32.02 |
| 6 | 881.10 | −20.0 | ASSUMED | 26.0 |
| 7 | 1027.95 | −16.90 | ideal square wave | 29.10 |
| 8 | 1174.80 | −20.0 | ASSUMED | 26.0 |
| 9 | 1321.65 | −19.08 | ideal square wave | 26.92 |
| 10 | 1468.50 | −20.0 | ASSUMED | 26.0 |

Insertion-loss budget (ASSUMED in `design_parameters.json`): BPF 3 dB and LPF 1 dB, so 4 dB combined.

## 2. Models and assumptions

All parameters below are ASSUMED. They are recorded in `ASSUMPTIONS` in the script and written into the JSON output.

| Parameter | Value | Note |
|---|---|---|
| Inductor unloaded Q at 146.85 MHz | **35** | Conservative assumed value for Murata LQW18AN 0603. **This is not a datasheet figure.** Read Q(f) from the Murata datasheet or S2P for each chosen value. |
| Q frequency law | R_s ∝ √f | Skin-effect-like behaviour |
| Inductor parallel C (sets SRF) | 0.15 pF | Gives an ASSUMED SRF of 2.5 GHz for 27 nH and 1.74 GHz for 56 nH. **This is not a datasheet SRF.** |
| Capacitor ESR | 0.2 Ω | C0G 0603 |
| Capacitor ESL | 0.6 nH | 0603 body |
| Ground return per shunt part (pad + vias) | 0.5 nH | Depends on layout and via count |
| Pad capacitance per circuit node | 0.15 pF | Depends on stack-up |
| Credible rejection ceiling | 60 dB | Lumped models ignore layout and radiated coupling, ground currents and connector leakage. Calculated values above 60 dB are **not credited** when margins are computed. Raw values are still reported. |
| Terminations | 50 Ω resistive | The ADF4351 output, switch and antenna impedances are not modelled. |

**Value snapping.**
- Inductors use E12 values from 2.2 nH to 470 nH, assumed to exist in the LQW18AN series. Confirm each MPN in the Murata catalogue.
- Capacitors use E24 values from 0.5 pF to 1000 pF, C0G, Samsung CL10C.
- The script searches every floor/ceil combination of the neighbouring preferred values. It keeps the combination with the smallest worst-case realistic-model loss over f0 ± 6 %, so the snapped design is re-centred with the parasitics included.

**Monte Carlo.**
- Seed **20261215**, **1000** runs, uniform and independent distributions.
- L ±5 %.
- C ±0.25 pF when C ≤ 10 pF, otherwise ±5 %.
- Q uniform from 0.8×35 to 1.2×35 for each inductor.
- Yield means every R_n is met (with the 60 dB ceiling applied) **and** the IL is within budget.

## 3. Topology comparison

All figures are CALCULATED with snapped values and the realistic (ASSUMED-parasitic) model. Standalone Monte Carlo uses 500 runs and the same seed. Sensitivity is the worst one-at-a-time ±5 % change of a single element.

### 3.1 LPF candidates (shunt-C-first ladders, so the fewest inductors)

| Candidate | Parts L/C | IL @ f0 (dB) | MC IL p99 (dB) | Rej H2 / H3 (dB) | LPF alone meets all R_n (MC yield) | Sensitivity ΔIL / ΔRej (dB) | Comment |
|---|---|---|---|---|---|---|---|
| LPF-B5: Butterworth N5, fc 200 MHz | 2/3 | 0.53 | 0.68 | 15.1 / 36.2 | 0 % | 0.09 / 0.75 | Insufficient at H2 and H3 (the SKILL worked check is confirmed) |
| LPF-B7: Butterworth N7, fc 200 MHz | 3/4 | 0.57 | 0.67 | 22.4 / 51.3 | 0 % | 0.02 / 0.76 | Fails H2 when used alone |
| LPF-C5: Chebyshev 0.1 dB N5, 180 MHz | 2/3 | 0.57 | 0.69 | 25.9 / 50.8 | 45 % | 0.02 / 0.75 | H2 is marginal when used alone |
| LPF-C7L: Chebyshev 0.1 dB N7, 180 MHz | 3/4 | 0.99 | 1.21 | 43.5 / 79.1 | 41 % (fails IL) | 0.09 / 0.72 | Exceeds the 1 dB IL budget at Q = 35 |
| **LPF-C7: Chebyshev 0.1 dB N7, 200 MHz** | 3/4 | **0.76** | **0.91** | **37.1 / 72.9** | **100 %** (min margin 8.1 dB) | 0.03 / 0.75 | **PROPOSED** |
| LPF-E5: elliptic-type N5 (C-L‖C-C-L‖C-C), zeros at 320 and 470 MHz | 2/5 | 0.73 | 0.94 | 43.8 / 69.3 | 44 % | 0.10 / 2.39 | The stop-band collapses at H9 and H10 (44.9 / 25.8 dB) because the trap capacitors and shunt-C ESL/ground L act as a high-pass path. Its notches are also the most tolerance-sensitive. |

LPF-E5 is a numerically optimised Cauer-form ladder with fixed zeros. It is not a closed-form elliptic synthesis.

### 3.2 BPF candidates (directly after the ADF4351)

| Candidate | Parts L/C | IL @ f0 (dB) | MC IL max (dB) | IL ≤ 3 dB yield | Rej H2 / H3 (dB) | Sensitivity ΔIL (dB) | Comment |
|---|---|---|---|---|---|---|---|
| BPF-T2: 2-pole Butterworth top-C, FBW 15 %, 27 nH | 2/5 | 2.71 | 4.05 | 55 % | 24.1 / 29.2 | 0.30 | Narrow band with Q = 35 gives too much IL. Tolerance can detune it outside budget. |
| BPF-T3: 3-pole Chebyshev 0.1 dB top-C, FBW 15 % | 3/7 | 2.84 | 4.33 | 48 % | 32.9 / 41.1 | 0.39 | Same problem as BPF-T2 |
| **BPF-T3W: 3-pole Chebyshev 0.1 dB top-C, FBW 25 %, 27 nH** | 3/7 | **1.78** | **2.42** | **100 %** | **22.7 / 30.9** | 0.21 | **PROPOSED** |
| BPF-LB3: 3-pole Butterworth LP→BP ladder, FBW 25 % | 3/3 | 2.94 | 5.59 | 22 % | 55.4 / 89.4 | 0.42 | The series arm needs **434 nH and 2.7 pF**. That is outside sensible LQW18AN values, with an SRF inside the harmonic band and very high tolerance sensitivity. Rejected (not snapped). |

**Why top-C with a wide fractional bandwidth.**
- The IL from finite Q scales as about 4.343·Σg/(FBW·Q_u). With an ASSUMED Q_u of 35, a 15 % FBW already uses the entire 3 dB budget, and ±5 % L/C tolerances detune the response enough to push about half of the units over budget.
- A 25 % FBW gives 1.8 dB nominal IL and 2.4 dB worst-case IL.
- **The BPF cannot reject close-in synthesizer products:**
  - PFD offsets ±16 MHz: ≤ 1 dB
  - 160 MHz (5 × 32 MHz reference): 0.1 dB
  - 144 MHz (9 × 16 MHz MCU clock): 0 dB
  - Integer-boundary spur at +150 kHz: 0 dB

  None of these could be rejected by any practical LC BPF of this kind at Q ≈ 35. They must be handled at the source: PLL plan, loop filter, layout, shielding and clock choice. They must be measured separately (Brief V2.0.6).
- The BPF is useful for low-side products: about 58 dB at f0/2 (73.4 MHz) and 13 dB at f0 − 32 MHz.
- It adds 20–40 dB at H2–H5, so the harmonic margin does not depend on the LPF alone.

### 3.3 Combined pair screening

Cascade Monte Carlo, 1000 runs. Yield means every R_n is met with the ceiling applied and the cascade IL is ≤ 4 dB.

| Pair | IL @ f0 (dB) | MC IL max (dB) | MC min margin (dB) | Yield |
|---|---|---|---|---|
| T3W + B5 | 2.32 | 3.36 | 14.3 | 100 % |
| T3W + B7 | 2.34 | 3.32 | 17.8 | 100 % |
| T3W + C5 | 2.40 | 3.40 | 23.4 | 100 % |
| **T3W + C7** | **2.52** | **3.48** | **23.5** | **100 %** |
| T3W + E5 | 2.49 | 3.35 | −7.6 | 13.5 % |
| T2 / T3 + any LPF | 3.26–3.99 | 4.9–6.3 | — | 32–90 % (fails IL) |

**Choice of LPF-C7 over LPF-C5.** LPF-C5 also passes when it is paired with the BPF, and it uses two fewer parts. LPF-C7 is still PROPOSED because the LPF must be able to meet the requirements **on its own** if a PA is fitted. In that case PA-generated harmonics never pass through the BPF; the PA decision is OPEN. LPF-C7 alone meets every R_n in 100 % of Monte Carlo runs with at least 8.1 dB of margin. LPF-C5 alone does so in only 45 % of runs, and fails at H2.

## 4. PROPOSED designs and element values

### 4.1 BPF-T3W: 3-pole Chebyshev 0.1 dB, capacitively coupled shunt resonators, 50 Ω

Ideal (unsnapped) J-inverter values (Matthaei ch. 8; end-coupling equivalent C absorbed into the resonators):
- L = 27 nH
- C01 = C34 = 21.09 pF
- C12 = C23 = 10.00 pF
- C_R1 = C_R3 = 22.67 pF
- C_R2 = 23.51 pF

These values are CALCULATED-ideal.

Snapped PROPOSED values:

```
 RF IN (ADF4351 RFOUT, 50 ohm)
   o──┤C01 22p├──┬──┤C12 10p├──┬──┤C23 10p├──┬──┤C34 22p├──o RF OUT (to RF switch)
                 │             │             │
              L1 27n ║ C1 24p  L2 27n ║ C2 24p  L3 27n ║ C3 24p      (each L and C to GND
                 │             │             │                      with its own via pair)
                GND           GND           GND
```

| Ref | Value | Part family | ES |
|---|---|---|---|
| L1, L2, L3 | 27 nH | Murata LQW18AN27N… 0603 wire-wound. Exact suffix and tolerance (J ±5 % or G ±2 %) to be confirmed. | ES value availability not checked |
| C1, C2, C3 | 24 pF | Samsung CL10C240J… C0G 0603 | ES value availability not checked |
| C01, C34 | 22 pF | Samsung CL10C220J… C0G 0603 | ES value availability not checked |
| C12, C23 | 10 pF | Samsung CL10C100C… C0G 0603, ±0.25 pF | ES value availability not checked |

`bom/es_availability.md` only records that the LQW18AN and CL10C series are listed with "several values". MPNs are to be fixed through `es-only-bom-audit`.

Realistic-model CALCULATED results:
- IL at f0: **1.78 dB**
- RL at f0: 18 dB
- 3 dB band: 124.7–177.2 MHz; the geometric centre is 148.7 MHz. The response is asymmetric, as expected for top-C coupling, with a slower high-side roll-off.
- Ideal (lossless) snapped design: IL 0.04 dB and S11 −20 dB at 147 MHz. Snapping detunes the ideal reflection zero slightly.

### 4.2 LPF-C7: 7th-order Chebyshev 0.1 dB, ripple edge 200 MHz, shunt-C first, 50 Ω

Ideal values:
- C1 = C7 = 18.80 pF
- L2 = L6 = 56.61 nH
- C3 = C5 = 33.37 pF
- L4 = 62.60 nH

These values are CALCULATED-ideal.

Snapped PROPOSED values (all three inductors share one value):

```
 from RF switch / PA                                                  to ANTENNA PORT (SMA)
   o────┬───┤L2 56n├───┬───┤L4 56n├───┬───┤L6 56n├───┬────o
        │              │              │              │
      C1 18p         C3 33p         C5 33p         C7 18p
        │              │              │              │
       GND            GND            GND            GND      (short, multiple vias at each)
```

| Ref | Value | Part family | ES |
|---|---|---|---|
| L2, L4, L6 | 56 nH | Murata LQW18AN56N… 0603. ASSUMED SRF is about 1.74 GHz; confirm from the datasheet. | ES value availability not checked |
| C3, C5 | 33 pF | Samsung CL10C330J… C0G 0603 | ES value availability not checked |
| C1, C7 | 18 pF | Samsung CL10C180J… C0G 0603 | ES value availability not checked |

Realistic-model CALCULATED results:
- IL at f0: **0.76 dB**
- 3 dB edge: 206.7 MHz
- Cascade RL at f0: 19 dB

Power handling: at most +10 dBm (10 mW) at the antenna port, so the current and voltage stress on 0603 parts is negligible. Still confirm the rated current from the datasheet.

## 5. Results against requirements (BPF-T3W + LPF-C7, direct cascade)

All values are CALCULATED. "Credited" applies the 60 dB ASSUMED ceiling. Margin = credited value − R_n. MC worst is over 1000 runs with seed 20261215.

| n | f (MHz) | R_n (dB) | BPF alone (dB) | LPF alone (dB) | Cascade ideal-snapped (dB) | Cascade realistic, raw (dB) | Credited (dB) | Margin, nominal (dB) | MC worst raw (dB) | Margin, MC worst (dB) |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | 293.70 | 26.0 | 22.7 | 37.1 | 59.6 | 65.6 | 60 | **+34.0** | 62.2 | **+34.0** |
| 3 | 440.55 | 36.46 | 30.9 | 72.9 | 94.7 | 107.1 | 60 | **+23.5** | 104.1 | **+23.5** |
| 4 | 587.40 | 26.0 | 37.9 | 102.1 | 115.1 | 140.2 | 60 | +34.0 | 136.7 | +34.0 |
| 5 | 734.25 | 32.02 | 47.3 | 136.0 | 130.0 | 179.9 | 60 | +28.0 | 174.2 | +28.0 |
| 6 | 881.10 | 26.0 | 66.5 | 168.2 | 141.7 | 226.7 | 60 | +34.0 | 216.2 | +34.0 |
| 7 | 1027.95 | 29.10 | 76.9 | 169.6 | 151.5 | 230.5 | 60 | +30.9 | 218.3 | +30.9 |
| 8 | 1174.80 | 26.0 | 25.2 | 184.3 | 159.8 | 192.0 | 60 | +34.0 | 182.6 | +34.0 |
| 9 | 1321.65 | 26.92 | 13.9 | 164.8 | 167.2 | 167.6 | 60 | +33.1 | 162.8 | +33.1 |
| 10 | 1468.50 | 26.0 | 3.0 | 164.6 | 173.7 | 162.3 | 60 | +34.0 | 156.8 | +34.0 |

All values in the table are relative rejection: dB more than the loss at f0.

Raw values above about 60–70 dB come from the lumped model. **Do not quote them as achievable.** Real isolation is limited by coupling around the filter and by the analyser's dynamic range.

### Insertion loss at f0 against the ASSUMED budget

| | Nominal | MC mean | MC p99 | MC max | Budget | Status |
|---|---|---|---|---|---|---|
| BPF | 1.78 dB | 1.86 | 2.32 | 2.57 | 3.0 | Within budget (CALCULATED) |
| LPF | 0.76 dB | 0.78 | 0.90 | 0.96 | 1.0 | Within budget, but by only 0.04 dB worst case (CALCULATED) |
| Cascade | 2.52 dB | 2.63 | 3.11 | 3.48 | 4.0 | Within budget (CALCULATED) |

Over 140–155 MHz the maximum cascade IL is 2.63 dB.

**Cascade Monte Carlo yield: 100 % (1000/1000, seed 20261215).** The BPF alone and the LPF alone are each also at 100 % against their own IL budget.

**Dependence on the dominant assumption (inductor Q at f0):**

| Q | 20 | 25 | 30 | 35 | 40 | 50 | 60 |
|---|---|---|---|---|---|---|---|
| BPF IL (dB) | 2.89 | 2.37 | 2.02 | 1.78 | 1.59 | 1.33 | 1.16 |
| LPF IL (dB) | 1.23 | 1.01 | 0.86 | 0.76 | 0.68 | 0.57 | 0.49 |

The LPF exceeds its 1 dB allowance if the real Q is below about 25 at 147 MHz. Check this first when the Murata data is read.

## 6. Stop-band limits from SRF and parasitics (CALCULATED, ASSUMED parasitics)

- **BPF.** Each shunt capacitor's ESL plus ground L (0.6 + 0.5 nH) series-resonates near 1 GHz. That produces a deep but fragile notch near H7 (the 109 dB raw value). Above it the shunt branches turn inductive and the series coupling capacitors pass the signal, so a **parasitic pass-band forms around 1.45 GHz (only 3 dB of rejection at H10)**. The minimum realistic BPF attenuation above 2f0 is 4.5 dB, against 22 dB for the ideal model. The BPF therefore cannot be relied on above about 1.1 GHz, and the LPF must cover H8–H10. It does so in this model.
- **LPF.**
  - The shunt-capacitor ESL/ground L resonances (about 0.83 GHz for 33 pF and 1.1 GHz for 18 pF) and the inductor SRF (ASSUMED 1.74 GHz) make the modelled stop-band deeper than the ideal one up to 1.6 GHz.
  - Above the inductor SRF the series arms become capacitive and attenuation will fall. The ADF4351 **VCO fundamental at 2349.6 MHz**, which leaks through the output divider, lies beyond the SRF. It is outside the 1.6 GHz sweep of this lumped model and is **not assessed**. Measure it, and add an EM/S2P-based check.
  - The minimum realistic LPF attenuation above 2f0 is 38 dB, at 2f0 itself.
- **Elliptic-type LPF (rejected).** The trap capacitors (2.2–4.7 pF) bypass the series inductors at UHF, which limits H10 to about 26 dB raw (20 dB MC worst).
- **Layout.** Ground-via inductance is the single largest parasitic driver. Give each shunt part its own short via pair close to the pad. Do not run a shared ground trace.

## 7. Limitations

1. Every result is CALCULATED from lumped models. Q, SRF, ESR, ESL and pad/via values are ASSUMED. Replace them with Murata LQW18AN S2P or datasheet data and with CL10C data. Using vendor S2P blocks in scikit-rf is the next step, and the result would still be CALCULATED.
2. Input to R_n: the harmonic levels are ILLUSTRATIVE, not ADF4351 data. Two points matter:
   - The ADF4351 output (divider /16, open-collector output stage) may have stronger even harmonics than the −20 dBc placeholder.
   - Divider products such as VCO/8 and VCO/4 coincide with H2 and H4.

   Rerun with datasheet or measured spectra.
3. The cascade connects the BPF directly to the LPF. The RF switch, an optional PA (which generates its own harmonics after the BPF), interconnect, SMA launches and source/load mismatch are not included.
4. No EM coupling between parts, no enclosure or shielding, and no board-material loss are modelled. Hence the 60 dB credited ceiling.
5. Close-in spurs (reference, PFD and integer-boundary) are essentially **not attenuated** by these filters. This is outside the filters' capability and is an R-07/R-08 source-side item.
6. The Monte Carlo uses uniform independent tolerances. It does not include temperature, ageing, assembly or parasitic spread.
7. The LQW18AN value list (E12, 2.2–470 nH) is assumed. Confirm each part number exists.

## 8. VNA measurement plan (needed before any VERIFIED claim)

1. **Fixtures.** Build each filter on its own coupon, with 50 Ω CPWG or microstrip and SMA end-launch connectors (ES-listed Neltron 7087-SJ7501 or GTK). Also build a **thru** coupon of identical line length, plus open, short and load (or a 2× thru) for de-embedding to the filter pads.
2. **Calibration.** Do a full 2-port SOLT calibration at the coaxial reference plane, with port extension or 2×-thru de-embedding to the component reference plane. Report which reference plane each trace uses, and compare model and measurement only at the same plane.
3. **Sweep.** Cover at least 1 MHz to 3 GHz (≥ 1.4685 GHz is required; 3 GHz covers the 2.35 GHz VCO leakage and the LPF beyond its SRF). Use ≥ 1601 points, IFBW ≤ 1 kHz for stop-band dynamic range, and port power about −10 dBm.
4. **Close-in sweep.** Measure 120–175 MHz with 10 kHz steps to capture IL at 146.85 MHz, ripple and the 3 dB edges.
5. **Records.** Record S11, S21, S12 and S22 as Touchstone files. Also record the noise floor and isolation (load–load) trace, the instrument model, the calibration kit and the uncertainty.
6. **Comparisons.**
   - Overlay three data sets: ideal (`filter_*_ideal.s2p`), realistic (`filter_*_realistic.s2p`) and measured.
   - Tabulate IL at f0 and the rejection at H2–H10 against R_n.
   - Fit the measured response to back-extract the effective Q and ground L, then update `ASSUMPTIONS`.
7. **Conducted check.** Measure the BPF + switch + LPF cascade on the VNA. Then run the full TX conducted spectrum per Appendix B: 30 dB attenuator, RBW 100 kHz / 1 MHz, and the +10 dB analyser-attenuation overload check. R-08 can move to VERIFIED (by test) only after that.

## 9. Proposed updates to shared files (not made here; owner and `engineering-change-review` decision)

- `design_parameters.json → rf_chain_assumptions`:
  - `bpf_il_dB` 3.0 → keep 3.0 as the allowance, and add a note: "CALCULATED 1.78 dB nominal, 2.57 dB MC max (Q = 35 ASSUMED), filter_design.md".
  - `lpf_il_dB` 1.0 → keep 1.0, and add a note: "CALCULATED 0.76 dB nominal, 0.96 dB MC max; exceeds 1.0 dB if Q < ~25".
  - Status stays ASSUMED until measured, with CALCULATED support.
  - Optionally tighten the level plan to 2.5 dB / 1.0 dB only after the vendor S2P check.
- Add a new parameter block `filters` holding the PROPOSED topologies and element values, with status PROPOSED.
- **RTM (`requirements/requirements_matrix.csv`):**
  - R-08: add evidence "filter_design.md / filter_synthesis.py: CALCULATED cascade meets −46 dBc target at H2–H10 with ≥ 23.5 dB credited margin (MC worst, ILLUSTRATIVE source spectrum)". Status stays **OPEN** pending the source spectrum and measurement.
  - Add a note that close-in spurs are not filter-mitigated.
- **Assumptions register:** add every ASSUMPTIONS entry, including Q = 35, Cp = 0.15 pF, ESR, ESL, ground L, pad C and the 60 dB ceiling.
- **Risk register:** add these entries.
  - LPF IL is sensitive to inductor Q.
  - The BPF has a parasitic pass-band near 1.45 GHz.
  - VCO leakage at 2.35 GHz has not been assessed.
  - Close-in reference and PFD spurs are not filterable.
- **BOM:** run an `es-only-bom-audit` per value: LQW18AN 27N and 56N; CL10C 10p, 18p, 22p, 24p and 33p.
