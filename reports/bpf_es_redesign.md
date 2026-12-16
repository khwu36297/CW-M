# BPF-ES: source-cleanup BPF redesigned with ES-stocked parts only

**Document status.** The design values are CALCULATED with `calculations/filter_synthesis.py` and SIMULATED with qucsator_rf (`Qucsator 1.0.8`, Qucs-S 26.2.0) via `simulation/filters/run_filter_sims.py`. Both use the same ASSUMED component models (inductor Q0 = 35 with a √f law, Cp 0.15 pF, ESR 0.2 Ω, ESL 0.6 nH, ground-return L 0.5 nH, pad C 0.15 pF). The layout-aware variant also uses an ASSUMED FR-4 substrate and ASSUMED geometry. The harmonic requirements R_n are ILLUSTRATIVE, taken from `harmonic_rejection.py`. Nothing here is MEASURED, and **R-08 stays OPEN**. The design is PROPOSED: `design_parameters.json` and `bom/bom.csv` have **not** been changed (see §9 for the proposed rows).

**Why.** BPF-T3W (3 × 27 nH ∥ 24 pF, couplings 22/10/10/22 pF) cannot be bought under the ES-only rule. ES lists no 27 nH inductor in any series, and no 24 pF capacitor in any brand (`bom/es_stock_check_2026-12-16.md` §B, gaps 5 and 6). BPF-T3W is kept in the code as a SUPERSEDED comparison candidate.

**Reproduce** (from `C:\CW`):
- `cd calculations; py filter_synthesis.py`. Takes about 5 s. Writes `calculations/output/filter_*.json/.s2p/.png`.
- `py simulation/filters/run_filter_sims.py`. Takes about 80 s; deterministic, seed 20261215. To re-simulate the superseded design, set `CW_BPF=BPF-T3W`; its output goes to `results_BPF-T3W/`, so the BPF-ES evidence is not overwritten.
- `py -m pytest calculations/tests/test_filter_synthesis.py simulation/filters -q -p no:anyio`. 57 tests pass.

---

## 1. Design rules (unchanged from the BPF-T3W/LPF-C7 study)

- The chain runs ADF4351 → **BPF** → switch → [PA] → LPF-C7. LPF-C7 is unchanged: 18p / 56n / 33p / 56n / 33p / 56n / 18p, and every LPF part is already ES-stocked.
- Harmonics must meet the −46 dBc design target at H2–H10. Credited rejection is capped at the ASSUMED 60 dB ceiling.
- **New explicit crediting policy.** BPF rejection is credited only at H2–H5. At H6–H10 the margin uses the **LPF alone**, nominal and Monte Carlo worst case (`BPF_CREDIT_MAX_HARMONIC = 5`). The reason is filter_simulation.md §5: the BPF's high-harmonic stop-band moves by tens of dB with layout.
- BPF IL budget is ≤ 3 dB at the Monte Carlo maximum (`rf_chain_assumptions.bpf_il_dB`). The cascade budget is 4 dB. S11 should be ≤ −15 dB at 146.85 MHz.
- The tolerance model, Q spread and seed are the same as before:
  - L ±5 %
  - C ±0.25 pF when C ≤ 10 pF, otherwise ±5 %
  - Q0 × U(0.8, 1.2)
  - all uniform and independent
  - seed 20261215; 1000 runs in the calculation, 200 in the simulator

## 2. What ES stocks: evidence

Pages were fetched on 2026-12-16. Stock is the total real-time stock (Ratchaphruek + Ban Mo) and **will go stale**, so re-check before ordering. **D** means a product detail page was fetched; **L** means a listing row only. The snapper is offered only parts with stock ≥ 1000. The tables are `ES_LQW18AN` and `ES_C0G_0603` in `filter_synthesis.py`.

**Inductors.** Source: `af.asp?keyword=LQW18AN&catc=020004001`, 10 items, all Murata LQW18AN 0603 wire-wound.

| nH | MPN | ES P/N | Tol. | Stock | Src | Notes |
|---|---|---|---|---|---|---|
| 2.2 | LQW18AN2N2D10D | 0160-1063-9 | ±0.5 nH | 10,051 | L | |
| 10 | LQW18AN10NJ00D | 0160-1064-1 | ±5 % | 16,754 | L | |
| 11 | LQW18AN11NG00D | 0160-1066-5 | ±2 % | 11,210 | L | |
| **33** | **LQW18AN33NJ10D** | **0160-1065-3** | ±5 % | **13,071** | **D** | 550 mA, DCR 0.132 Ω max, SRF 2.5 GHz. Q not listed by ES. 2.34 THB (5–9), 2.02 THB (10+) |
| 47 | LQW18AN47NG00D | 0160-1120-5 | ±2 % | 6,676 | D | 380 mA, DCR 0.29 Ω, SRF 2.6 GHz |
| 56 | LQW18AN56NG00D | 0160-1354-1 | ±2 % | 2,670 | D | |
| 33 / 8.7 (other P/Ns) | LQW18AN33NJ00D, LQW18AN8N7D00D | 0160-1534-2, 1674-0140-6, 0160-1536-6, 1674-0142-1 | | **0** | L | Excluded |

**C0G 0603 capacitors.** Sources: `af.asp?keyword=CL10C|0603N|C0603C|GRM188&catc=020001001`, plus the 12-16 stock check.

| pF | MPN (Mfr) | ES P/N | Tol. | Stock | Src |
|---|---|---|---|---|---|
| 2.7 | CL10C2R7CB8NNNC (Samsung) | 0082-0271-9 | ±0.25 pF | 13,575 | L |
| 3.3 | CL10C3R3BB8NNNC (Samsung) | 0082-0256-3 | ±0.1 pF | 15,036 | L |
| 3.9 | CL10C3R9BB8NNNC (Samsung) | 0082-0270-7 | ±0.1 pF | 10,203 | L |
| 4.7 | CL10C4R7BB8NNNC (Samsung) | 0082-0261-6 | ±0.1 pF | 9,620 | L |
| 5.0 | GRM1885C1H5R0CA01D (Murata) | 0160-0272-3 | ±0.25 pF | 28,800 | L |
| **6.8** | **CC0603CRNPO0BN6R8 (Yageo)**, 100 V | **0151-0840-3** | ±0.25 pF | **25,916** | **D**. 0.11 THB; MOQ 100, in multiples of 100 |
| 9.0 | CC0603CRNPO9BN9R0 (Yageo) | 0151-0855-6 | ±0.25 pF | 6,407 | L |
| 10 | CL10C100JB8NNNC (Samsung) | 0082-0168-1 | ±5 % | 19,701 | D |
| 12 | C0603C120J5GACTU (KEMET) | 0306-0172-8 | ±5 % | 11,593 | L |
| 16 | 0603N160J500CT (Walsin) | 0328-0243-2 | ±5 % | 2,700 | L |
| **18** | **C0603C180J5GACTU (KEMET)** | **0306-0077-8** | ±5 % | **7,812** | **D** |
| 20 | CL10C200JB8NNNC (Samsung) | 0082-0155-8 | ±5 % | 28,822 | L |
| **22** | **CL10C220JB8NNNC (Samsung)** | **0082-0200-6** | ±5 % | **27,909** | **D** |
| 27 | 0603N270J500CT (Walsin) | 0328-0173-7 | ±5 % | 12,814 | D |
| 30 | 0603N300J500CT (Walsin) | 0328-0204-2 | ±5 % | 31,796 | L |
| 33 | 0603N330J500CT (Walsin) | 0328-0211-9 | ±5 % | 22,827 | D |

Excluded because of stock: 47 pF CL10C470 (2 pcs), 30 pF CL10C300 (0), 12 pF CL10C120 (200), 33 pF 0603N330J500LT (18), 6.8 pF GRM1885C2A6R8 (95). Values ES does not stock in C0G 0603 include 15, 24 and 39 pF.

## 3. Synthesis and ES snapping method

1. **Ideal synthesis.** Use `bpf_top_c()`: 3-pole Chebyshev 0.1 dB, J-inverter top-C coupling, the same function as BPF-T3W. Each candidate uses an ES-stocked L_res, with a seed FBW of 22 %.
2. **ES snapping** with `snap_es_top_c()`:
   - The network is kept symmetric (C01 = C34, C_R1 = C_R3, C12 = C23).
   - For each of the four capacitor values, the 2 ES-stocked values on each side of the ideal value are tried: 4⁴ = 256 combinations on the realistic model.
   - **Feasible** means S11(f0) ≤ −20 dB, and relative rejection ≥ 22.2 dB at H2 and ≥ 30.4 dB at H3. These are BPF-T3W's realistic 22.7 / 30.9 dB minus 0.5 dB, so the new BPF is at least as selective where the BPF is credited.
   - Among feasible combinations, the worst loss over f0 ± 3 % is minimised. `snap_info.constraints_met` records whether the rule was met.
   - The result is robust. Seeds of FBW 18 %, 20 %, 22 % and 25 % with 33 nH all snap to the same 18 / 18 / 6.8 / 22 pF set.
3. **Wider exhaustive scan (cross-check, scratch).** All 16⁴ single-part combinations were tried with 33, 47 and 56 nH, with S11 ≤ −15 dB, H2 ≥ 22.5 dB and H3 ≥ 30.5 dB:
   - 33 nH: 58 feasible combinations.
   - 47 nH: 6 feasible; the best has IL 2.52 dB.
   - 56 nH: 1 feasible; IL 2.39 dB.

   The best 33 nH set is again 18 / 18 / 6.8 / 22 pF. Parallel or series capacitor pairs were **not needed**.

## 4. Candidate comparison (CALCULATED, realistic model; `filter_synthesis.json` → `candidates` / `pair_screening`)

| Candidate | Values (Ce / L∥C_end / Cm / L∥C_mid), pF and nH | ES-stockable | IL f0 (dB) | S11 f0 (dB) | Rej H2 / H3 / H4 / H5 (dB) | BPF MC IL max, 500 runs (dB) | ±5 % worst ΔIL (dB) | +LPF-C7: cascade IL, MC 1000 IL max, yield | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| BPF-T3W (superseded) | 22 / 27∥24 / 10 / 27∥24 | **No** (27 nH, 24 pF) | 1.777 | −18.0 | 22.7 / 30.9 / 37.9 / 47.3 | 2.42 | 0.21 | 2.52, 3.48, 100 % | Not buyable |
| **BPF-ES** | **18 / 33∥18 / 6.8 / 33∥22** | **Yes** | **1.986** | **−39.2** | **23.8 / 30.7 / 36.4 / 43.3** | **2.79** | **0.12** | **2.75, 3.70, 100 %** | **Chosen** |
| BPF-ES47 | 18 / 47∥9 / 9 / 47∥12 | Yes | 1.167 | −20.7 | 12.5 / 16.9 / 19.9 / 22.8 | 1.45 | 0.08 | 1.92, 2.36, 100 % | Rule not met (H2/H3 far below T3W): little cleanup value |
| BPF-ES56 | 10 / 56∥10 / 3.9 / 56∥16 | Yes | 2.351 | −27.7 | 26.9 / 30.4 / 33.1 / 36.5 | 3.45 | 0.28 | 3.12, 4.16, 99.1 % | MC IL above the 3 dB BPF budget; more tolerance-sensitive (3.9 pF ±0.25 pF couplings) |

Other scanned 33 nH sets with lower nominal IL (for example 33 / 27 / 10 / 20 pF, IL 1.82 dB) had S11 of only about −17 dB nominal, worse Monte Carlo S11, or band asymmetry. Their worst loss over f0 ± 3 % was higher (≥ 2.6 dB, against 2.12 dB for BPF-ES).

## 5. Chosen design: BPF-ES

Topology: series C01, then shunt (L∥C) resonator R1, series C12, resonator R2, series C23, resonator R3, series C34.

| Ref | Value | MPN | Manufacturer | ES P/N | Stock (2026-12-16) | Qty |
|---|---|---|---|---|---|---|
| C01, C34 (end coupling) | 18 pF C0G ±5 % 50 V 0603 | C0603C180J5GACTU | KEMET | 0306-0077-8 | 7,812 (D) | 2 |
| R1, R3 capacitor | 18 pF C0G ±5 % 50 V 0603 | C0603C180J5GACTU | KEMET | 0306-0077-8 | | 2 |
| R2 capacitor | 22 pF C0G ±5 % 50 V 0603 | CL10C220JB8NNNC | Samsung | 0082-0200-6 | 27,909 (D) | 1 |
| C12, C23 (internal coupling) | 6.8 pF C0G ±0.25 pF 100 V 0603 | CC0603CRNPO0BN6R8 | Yageo | 0151-0840-3 | 25,916 (D) | 2 |
| R1, R2, R3 inductor | 33 nH ±5 % 0603 wire-wound | LQW18AN33NJ10D | Murata | 0160-1065-3 | 13,071 (D) | 3 |

That is 10 parts: 3 inductors and 7 capacitors, the same count as BPF-T3W. It uses 3 distinct capacitor MPNs. Combined with LPF-C7 (which uses 18 pF KEMET, 33 pF Walsin 0603N330J500CT and 56 nH LQW18AN56NG00D), the two filters together need **2 inductor MPNs and 4 capacitor MPNs**, all stocked at ES.

Resonator frequencies: the end resonators (33 nH with 18 pF plus the absorbed coupling) and the middle one (33 nH with 22 pF plus 2 × 6.8 pF) are tuned by the synthesis and snapping. In the ideal snapped network, IL at f0 is 0.002 dB in cascade, so there is no gross mistuning.

## 6. Calculated against simulated (qucsator_rf, Qucsator 1.0.8)

### 6.1 BPF-ES alone and the cascade, nominal

"same" is the same-model netlist, element by element identical to Python. "constR" uses native parts only, with a constant R_s. "layout" uses ASSUMED FR-4 microstrip, MTEE/MCROSS junctions and 2 × MVIA per shunt part.

| Metric | BPF calc | BPF sim same | BPF sim constR | BPF sim layout | Cascade calc | Cascade sim same | Cascade sim layout |
|---|---|---|---|---|---|---|---|
| IL at f0 (dB) | 1.986 | 1.986 | 1.986 | 2.011 | 2.747 | 2.747 | 2.813 |
| S11 at f0 (dB) | −39.2 | −39.2 | −39.2 | −33.4 | −33.0 | −33.0 | −25.5 |
| 3 dB edges (MHz) | 129.05 / 170.88 | 129.05 / 170.88 | 129.37 / 171.13 | 127.16 / 167.05 | 128.66 / 173.45 | 128.66 / 173.45 | 126.78 / 169.40 |
| Max IL, 140–155 MHz (dB) | 2.24 | 2.24 | 2.29 | 2.31 | 2.95 | 2.95 | 3.16 |
| Rejection H2 (dB) | 23.8 | 23.8 | 23.8 | 24.1 | 66.7 | 66.7 | 68.7 |
| H3 | 30.7 | 30.7 | 30.7 | 30.7 | 107.7 | 107.7 | 107.5 |
| H4 | 36.4 | 36.4 | 36.4 | 36.7 | 139.9 | 139.9 | 135.2 |
| H5 | 43.3 | 43.3 | 43.3 | 45.4 | 177.7 | 177.7 | 191.9 |
| H6–H10, BPF only (not credited) | 54.5 / 84.9 / 72.8 / 29.5 / 15.8 | same | same | 68.7 / 56.9 / **11.7** / 23.8 / 25.5 | | | |

**Same-model agreement (implementation check).**
- Maximum |ΔS21| in the pass-band: 1.9e-12 dB (BPF), 9.4e-13 dB (LPF), 2.0e-12 dB (cascade).
- Maximum |ΔS11|: ≤ 8.6e-12 dB.
- At harmonics: < 1e-12 dB.
- Ideal variants agree to ≤ 7e-14 dB.
- Against the CALCULATED `.s2p` files: ≤ 1.9e-12 dB.
- Passivity holds (minimum dissipated fraction ≥ −1.4e-14) and reciprocity holds (≤ 1e-11).
- **PASS**: `same_model_agreement_ok = true`. The only accepted warning is the known low-frequency microstrip conductor-loss warning.

**constR.** The 3 dB edges move by ≤ 0.33 MHz, the pass-band ΔS21 is ≤ 0.20 dB at the edges, and the harmonics are unchanged. This is the same conclusion as filter_simulation.md §4.

**Close-in, cascade relative attenuation (CALCULATED).** BPF-ES is a little narrower, so it rejects nearby products slightly better.

| Product | BPF-T3W (dB) | BPF-ES (dB) |
|---|---|---|
| f0 − 32 MHz | 13.4 | 19.0 |
| 128 MHz | 1.2 | 3.5 |
| f0 ± 16 MHz PFD | 0.2 / 0.7 | 0.8 / 1.8 |
| 144 MHz | 0 | 0.1 |

f0/2 is 63.1 dB. Neither BPF helps with PLL spurs within a few MHz of the carrier.

### 6.2 Cascade harmonic margins: BPF-ES + LPF-C7 against the −46 dBc target

Margin = min(rejection, 60) − R_n. Under the crediting policy, H6–H10 use the LPF alone.

| n | f (MHz) | R_n (dB) | BPF-ES | LPF-C7 | Cascade calc = sim same | Cascade sim layout | Credited (policy) | Margin nominal | Margin MC worst, calc 1000 runs (H6–H10: LPF-alone MC) | Margin sim MC worst (same / layout, 200 runs) |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | 293.70 | 26.00 | 23.8 | 37.1 | 66.7 | 68.7 | 60 | +34.0 | +34.0 | +34.0 / +34.0 |
| 3 | 440.55 | 36.46 | 30.7 | 72.9 | 107.7 | 107.5 | 60 | **+23.5** | **+23.5** | **+23.5 / +23.5** |
| 4 | 587.40 | 26.00 | 36.4 | 102.1 | 139.9 | 135.2 | 60 | +34.0 | +34.0 | +34.0 / +34.0 |
| 5 | 734.25 | 32.02 | 43.3 | 136.0 | 177.7 | 191.9 | 60 | +28.0 | +28.0 | +28.0 / +28.0 |
| 6 | 881.10 | 26.00 | (54.5) | 168.2 | 217.4 | 224.0 | 60 (LPF) | +34.0 | +34.0 | +34.0 |
| 7 | 1027.95 | 29.10 | (84.9) | 169.6 | 244.0 | 251.5 | 60 (LPF) | +30.9 | +30.9 | +30.9 |
| 8 | 1174.80 | 26.00 | (72.8) | 184.3 | 234.9 | 171.7 | 60 (LPF) | +34.0 | +34.0 | +34.0 |
| 9 | 1321.65 | 26.92 | (29.5) | 164.8 | 179.1 | 179.0 | 60 (LPF) | +33.1 | +33.1 | +33.1 |
| 10 | 1468.50 | 26.00 | (15.8) | 164.6 | 169.3 | 184.2 | 60 (LPF) | +34.0 | +34.0 | +34.0 |

- **Result.** The −46 dBc target is met at H2–H10 with a minimum margin of **+23.5 dB** (H3). Against the −40 dBc limit the minimum is +29.5 dB. This holds nominal, under Monte Carlo, with the BPF crediting policy, and in every layout case.
- All margins are ceiling-limited, as they were with BPF-T3W.
- The worst raw cascade value under Monte Carlo is 63.4 dB at H2 (calc, 1000 runs). In the simulator it is 63.5 dB (same) and 65.5 dB (layout).
- The LPF alone meets every R_n (LPF H2 37.1 dB against 26.0 dB). The cascade requirement therefore does not depend on the BPF stop-band, which is unchanged from the T3W design basis.

## 7. Monte Carlo

Seed 20261215. Tolerances are as in §1.

| Quantity | BPF-T3W (prev.) | **BPF-ES** |
|---|---|---|
| BPF alone, calc 1000 runs: IL mean / p99 / max (dB) | – / 2.32 / 2.57 | **2.11 / 2.58 / 2.71** |
| BPF alone, sim same-model 200 runs (BPF part of the cascade draws): mean / p99 / max | – | **2.10 / 2.50 / 2.70** (per-run \|sim − calc\| ≤ 2.5e-11 dB) |
| BPF alone, sim layout-aware 200 runs: mean / p99 / max | – | **2.13 / 2.53 / 2.81** |
| BPF IL yield, ≤ 3 dB | 100 % | **100 %**, in all three |
| BPF S11 at f0, calc 1000 runs: worst / 95th percentile (dB) | −8.4 / −11.2 | −9.3 / −13.0 |
| Cascade calc 1000 runs: IL mean / p99 / max, yield (IL ≤ 4 dB and all R_n) | – / – / 3.48, 100 % | 2.89 / 3.42 / **3.70, 100 %** |
| Cascade sim same 200 runs: IL max, yield | 3.19, 100 % | **3.62, 100 %** |
| Cascade sim layout 200 runs: IL max, yield | 3.18, 100 % | **3.73, 100 %** |

- The nominal S11 of −39 dB is far better than −15 dB.
- Under Monte Carlo, S11 at f0 can degrade to about −9 dB. That happens with 3–5 % detuning of the narrower resonators; the 95th percentile is −13 dB. This is still better than BPF-T3W's −8.4 / −11.2 dB.
- If S11 ≤ −15 dB must hold over tolerance, a final VNA check or trimming is needed. Using ±2 % inductors would also help, but ES stocks 33 nH only at ±5 %.

## 8. Layout sensitivity (SIMULATED, ASSUMED FR-4 and geometry; same sweep as filter_simulation.md §5.1)

| Case | BPF IL (dB) | BPF S11 (dB) | BPF edges (MHz) | BPF H2 / H3 / H4 / H5 (dB) | BPF worst H6–H10 (dB, not credited) | Cascade IL (dB) | Cascade min raw H2–H10 (dB) | Cascade min margin |
|---|---|---|---|---|---|---|---|---|
| Nominal (seg 2.5 mm, W 0.9 mm, 2 vias) | 2.011 | −33.4 | 127.2 / 167.0 | 24.1 / 30.7 / 36.7 / 45.4 | 11.7 (H8) | 2.813 | 68.7 | +23.5 |
| seg 1.0 mm | 2.006 | −35.5 | 127.4 / 167.5 | 24.4 / 31.4 / 38.0 / 47.5 | 5.0 (H9) | 2.794 | 68.4 | +23.5 |
| seg 4.0 mm | 2.017 | −31.5 | 126.9 / 166.6 | 23.8 / 30.0 / 35.5 / 43.0 | 32.1 (H10) | 2.835 | 68.9 | +23.5 |
| 1 via per part | 2.017 | −31.0 | 126.5 / 165.9 | 24.6 / 31.8 / 39.3 / 52.6 | 11.5 (H8) | 2.826 | 70.3 | +23.5 |
| 3 vias per part | 2.010 | −34.1 | 127.4 / 167.4 | 23.9 / 30.4 / 36.0 / 43.5 | 18.5 (H8) | 2.809 | 68.1 | +23.5 |
| W 3.0 mm traces | 2.027 | −35.5 | 127.0 / 166.5 | 24.4 / 30.8 / 36.2 / 43.1 | 20.6 (H9) | 2.831 | 68.9 | +23.5 |

- The pass-band is robust: IL varies by ≤ 0.04 dB and S11 stays ≤ −31 dB.
- The band shifts down by 2–4 MHz, as it did for T3W. f0 stays ≥ 19 MHz from either edge.
- The BPF's credited H2–H5 rejection varies by ≤ 1.6 dB at H2/H3.
- Above H5 the BPF stop-band again moves by tens of dB, down to 5 dB at H9 for the 1 mm segment case. This confirms the no-credit policy above H5: the LPF carries H6–H10.

## 9. What changed compared with BPF-T3W

| Item | BPF-T3W | BPF-ES |
|---|---|---|
| L_res | 27 nH (no ES part) | 33 nH LQW18AN33NJ10D (ES) |
| Resonator C (end / middle) | 24 / 24 pF (no ES part) | 18 / 22 pF (ES) |
| Couplings (end / internal) | 22 / 10 pF | 18 / 6.8 pF |
| Equivalent bandwidth (3 dB, realistic) | 124.7–177.2 MHz (52.5 MHz) | 129.0–170.9 MHz (41.8 MHz), centre 148.5 MHz |
| IL at f0 / MC max (calc) | 1.78 / 2.57 dB | 1.99 / 2.71 dB (+0.21 dB nominal) |
| S11 at f0 | −18.0 dB | −39.2 dB |
| H2 / H3 / H4 / H5 rejection | 22.7 / 30.9 / 37.9 / 47.3 dB | 23.8 / 30.7 / 36.4 / 43.3 dB |
| ±5 % single-element worst ΔIL | 0.21 dB | 0.12 dB |
| Cascade IL nominal / MC max | 2.52 / 3.48 dB | 2.75 / 3.70 dB (within the 4 dB ASSUMED budget) |
| Cascade min margin to −46 dBc | +23.5 dB (H3, ceiling) | +23.5 dB (H3, ceiling) |

The cost of the change is about 0.2 dB more carrier loss. Under Monte Carlo the cascade has about 0.3 dB less headroom to the 4 dB budget.

**Proposed BOM row** (14 columns, matching `bom/bom.csv`; not applied). Prices are the ES first break, THB ex-VAT, 2026-12-16:

```
BPF,1 set,BPF-ES 3-pole top-C Chebyshev (3x 33 nH; 4x 18 pF [C01 C34 R1 R3]; 1x 22 pF [R2]; 2x 6.8 pF [C12 C23]),Murata / KEMET / Samsung / Yageo,LQW18AN33NJ10D (x3) / C0603C180J5GACTU (x4) / CL10C220JB8NNNC (x1) / CC0603CRNPO0BN6R8 (x2),33 nH +/-5 %; 18 pF +/-5 %; 22 pF +/-5 %; 6.8 pF +/-0.25 pF,0603,C0G 50 V (6.8 pF 100 V); L 550 mA SRF 2.5 GHz,TBD (Murata LQW18AN / KEMET / Samsung CL10C / Yageo CC datasheets not yet read),https://www.es.co.th/detail.asp?Prod=016010653 ; Prod=030600778 ; Prod=008202006 ; Prod=015108403,VERIFIED-LISTED (0160-1065-3 13071 / 0306-0077-8 7812 / 0082-0200-6 27909 / 0151-0840-3 25916 pcs; 2026-12-16),2.34 / 0.34 / 0.22 / 0.11 (MOQ 100),Proposed (CALCULATED + SIMULATED qucsator 1.0.8) - supersedes BPF-T3W,IL 1.99 dB nominal / 2.71 dB MC max; S11 -39 dB; reports/bpf_es_redesign.md; Q/SRF ASSUMED until Murata S2P read
```

If the BOM keeps one row per MPN, split it into BPF-L (3×), BPF-C18 (4×), BPF-C22 (1×) and BPF-C6p8 (2×).

**Proposed `design_parameters.json` changes** (not applied; route through `engineering-change-review` as an ECR):
- `rf_chain_assumptions.bpf_il_dB.source`: "Allowance kept; BPF-ES CALCULATED 1.99 dB nominal / 2.71 dB MC max (1000 runs), SIMULATED qucsator 2.70 dB (same) / 2.81 dB (layout) MC max (200 runs) (reports/bpf_es_redesign.md)". The value stays 3.0.
- New block `filters.bpf`, labelled PROPOSED:
  - `design` "BPF-ES"
  - `topology` "3-pole Chebyshev 0.1 dB top-C"
  - `L_res_nH` 33
  - `C_end_coupling_pF` 18
  - `C_res_end_pF` 18
  - `C_res_mid_pF` 22
  - `C_internal_coupling_pF` 6.8
  - `passband_3dB_MHz` [129.0, 170.9]
  - `superseded` "BPF-T3W (27 nH / 24 pF not at ES)"
- Optionally `filters.bpf_credit_max_harmonic` 5, ASSUMED/PROPOSED, so that the crediting policy is a parameter.

## 10. Status labels and limitations

| Claim | Status |
|---|---|
| ES stock of the 4 chosen MPNs | VERIFIED-LISTED (detail pages, 2026-12-16), will go stale |
| BPF-ES element values and responses | CALCULATED (Python ABCD) and SIMULATED (qucsator_rf 1.0.8, Qucs-S 26.2.0), identical to 1e-11 dB on the same ASSUMED models |
| Layout-aware figures | SIMULATED, ASSUMED FR-4 and geometry, circuit-level microstrip (not EM) |
| Cascade meets −46 dBc at H2–H10 | SIMULATED/CALCULATED with ILLUSTRATIVE R_n. R-08 OPEN until MEASURED per App. B |

Limitations:
1. **Q and SRF are ASSUMED.** The model uses Q0 = 35 and Cp 0.15 pF for all inductors. ES gives no Q for LQW18AN33NJ10D. The "10" suffix variant has a lower DCR (0.132 Ω) than the "00" part, which suggests Q at least as good, but this is unverified. IL sensitivity: Q 25 gives 2.70 dB; Q 30 gives 2.28 dB; Q 20 gives 3.31 dB, which is over the budget. Read Murata's S2P or Q(f) curve for LQW18AN33NJ10D and re-run with an `SPfile` block. The 6.8 pF Yageo and the KEMET/Samsung parts likewise have no vendor ESR/ESL data in the model yet.
2. **MC S11 can reach −9 dB** at extreme tolerance corners (§7). Plan a VNA S11 check of the assembled BPF. A trim option exists: swap R2's 22 pF for 20 pF or 27 pF, both ES-stocked.
3. **Not modelled.** Terminations are ideal 50 Ω; the ADF4351 output network, switch and PA mismatch are not modelled. The Monte Carlo excludes temperature, assembly spread and geometry (geometry is covered by the separate sweep). The 60 dB credited ceiling is ASSUMED.
4. **Datasheets.** Datasheets for the four MPNs are not yet entered in `research/datasheet_register.csv`. ES links to a generic `CHIP-INDUCTOR.PDF` and `CC-NP0-16-250V.PDF`.
5. **The superseded-design report is now historical.** `reports/filter_simulation.md` describes BPF-T3W, and its numbers are no longer what `simulation/filters/results/` contains. Regenerate them with `CW_BPF=BPF-T3W` (written to `results_BPF-T3W/`). Updating that report and `filter_design.md` to point here is left to the caller.

## Update 2026-12-16: real inductor Q from Murata S-parameters

Q at 146.85 MHz, extracted from Murata `.s2p` files (series-mode fixture) and checked independently by the main agent:
- **LQW18AN33NJ10D: Q 45.5** (L 32.5 nH)
- **LQW18AN56NG00D: Q 35.8** (L 54.6 nH)

Details are in `research/murata_lqw18an_q_notes.md`.

| Filter | IL at Q 35 (assumed) | IL at design Q | IL at typical Q |
|---|---|---|---|
| BPF-ES | 1.99 dB | **1.69 dB** (Q 42) | 1.57 dB (Q 45.5) |
| LPF-C7 | 0.76 dB | **0.74 dB** (Q 35.8) | — |

The Q-sensitivity risk (Q 20 → 3.31 dB) does not apply: both parts exceed their datasheet Q minimum (42 @ 250 MHz and 38 @ 200 MHz). Monte Carlo and rejection results above used Q 35 and are therefore slightly conservative.
