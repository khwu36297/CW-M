# RK-30: LDO-input damping with DC-bias-derated parts (WO-C1 first item; owner Messages 17 and 18)

Status: **PASS WITH CONDITIONS (SIMULATED)**.
- Run: `py simulation/power/run_rk30_damping.py` → `simulation/power/results/rk30_damping.json`
- Regression step: `sim_rk30_damping`
- Tests: `simulation/power/test_power_sim.py`

## 1. Inputs

All values come from vendor data. Details and the reading method are in `research/murata_dc_bias_simsurfing_notes.md`.

| Part | Data | Value used |
|---|---|---|
| C_DAMP1 GRM32ER61C476ME15L 47 µF X5R 1210 | SimSurfing C–DC bias, 25 °C: **−41.8 % at 5 V** | 27.4 µF nominal; corners 18.6 / 34.5 µF (±20 % tolerance, X5R ±15 % temperature limit) |
| C_RFI1 GRM21BR61C106KE15L 10 µF X5R 0805 | SimSurfing: **−52.0 % at 5 V** | 4.8 µF nominal; corners 3.7 / 5.5 µF |
| C_BOUT1/3 (same part, 2 × 10 µF) | same curve | 9.6 µF (was 20 µF in `run_power_sim.py`) |
| FB1 BLM18PG121SN1D | Murata SPICE netlist + S2P (0 A): low-frequency L **0.87 µH**, DCR 0.04 Ω | the Murata subcircuit itself |
| FB1 under DC current | **Not published by Murata** (JENF243A-0003 spec, product page and SPICE model checked) | inductances × 1.0 / 0.7 / 0.35 (ASSUMED corners; rail current 113.5 mA = 5.7 % of the 2 A rating) |

Correction: the earlier statement "bead L ≈ 0.5 µH" was a chart-reading error. It is superseded by the Murata
model value, 0.87 µH.

## 2. Results (9 corners: bead k × capacitor set)

| Corner | Bead + C_RFI1 resonance (undamped L-C) | Peaking at LDO input, undamped | Peaking with 0.15 Ω | Analytic R_opt | 1 MHz ripple → spur, typical / worst |
|---|---|---|---|---|---|
| bead 0 A, C nom | 77.8 kHz | +8.7 dB | −0.02 dB | 0.216 Ω | −155 / −146 dBc |
| bead 0 A, C lo | 88.6 kHz | +9.8 dB | **+0.33 dB** (worst) | 0.263 Ω | −153 / −144 dBc |
| bead 0 A, C hi | 72.7 kHz | +8.2 dB | −0.09 dB | 0.192 Ω | −156 / −147 dBc |
| bead ×0.7, C nom / lo / hi | 87–106 kHz | +6.6 … +8.2 dB | ≤ −0.01 dB | 0.161–0.220 Ω | ≤ −150 / −141 dBc |
| bead ×0.35, C nom / lo / hi | 123–150 kHz | +3.5 … +5.1 dB | ≤ −0.07 dB | 0.114–0.156 Ω | ≤ −144 / −135 dBc |

- The ~100 kHz bead + C_RFI1 resonance (owner estimate) lies inside the sweep (73–150 kHz over the corners). The
  damping branch removes it at every corner: peaking ≤ +0.33 dB, against +3.5 … +9.8 dB undamped.
- **0.15 Ω stays.**
  - It lies inside the analytic optimum range 0.114–0.263 Ω (Erickson & Maksimović §10.4.2, R–C_d parallel damping).
  - At every corner its peaking is within 1 dB of the best ES value (0.10, 0.15, 0.22, 0.30, 0.47 Ω).
  - So no change of value is needed under DR-008.
- Ripple at the ADF4351 supply against the WO-C2 budget (FM spur at ±1 MHz with K_push = 10 MHz/V):
  - typical ≤ −144 dBc against −46 dBc;
  - worst ≤ −135 dBc against −40 dBc.
- The main rail model `run_power_sim.py` now uses the Murata bead, the derated capacitors and the damping branch.
  All 7 of its checks pass:
  - spur typical −157 / worst −148 dBc;
  - keying step 3V3 dip 0.03 mV (≤ 19 Hz);
  - start-up monotonic, 3.295 V maximum.

**Pass criteria and one correction.**
- Criteria used:
  - (a) peaking ≤ 6 dB (Q ≤ 2);
  - (b) within 1 dB of the best ES resistor;
  - (c) VCO-supply peak not above the undamped one;
  - (d) the spur budget.
- The LDL1117 stability depends on its output capacitor (DS-03), not on the input filter. So the input-side limit is
  the peaking bound (a).
- My first draft of (c) required ≥ 6 dB of improvement. That cannot be met where the undamped filter peaks only
  3.5 dB (bead ×0.35). It was ill-posed and was replaced before any result was accepted. The improvement at the VCO
  supply is reported per corner instead: 6.2–10.2 dB.

## 3. Conditions (why not PASS)

- Bead impedance under DC current is ASSUMED (wide ×0.35 corner). Confirm the 5V0_RFLDO ripple and step response in
  TP-0 step 2 (oscilloscope, 20 MHz bandwidth).
- The DC-bias curves are Murata typical data, not guaranteed limits; the worst cases add tolerance and the X5R class
  limit.
- The Murata bead model starts at 1 MHz; below that it is extrapolated.
- The regulator models are behavioural (`run_power_sim.py` header).

## 4. R_DAMP1 stock (owner Message 17 item 2)

- KRL2012E-C-R150-F-T5: 40 pcs at ES.
- ES alternate with the same value and rating: **2 × ROHM LTR18EZPFLR300** in parallel = 0.15 Ω, 2 W.
  - 0.30 Ω ±1 %, 1 W, 1206; ES 0176-0655-2; 5,502 pcs on 2026-12-17; MOQ 10.
  - Recorded in `bom/bom.csv`, `netlist_spec.py` (and the generated BOM), and layout requirement LR-03.
