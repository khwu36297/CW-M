# simulation/rf_chain — RK-31 real-model re-run (WO-C6 + WO-C7)

One command: `py simulation/rf_chain/run_rf_chain.py` (about 15 min, 12 parallel ngspice runs; exit 0 PASS, 1 FAIL,
2 BLOCKED). Optional per-point cache for design iterations: `CW_RFCHAIN_CACHE=1` (the regression runs without it).
Tests: `py -m pytest simulation/rf_chain`. Results: `results/rf_chain_sim.json`, `results/rf_chain_h2_ramp.png`,
representative netlists `results/example_*.cir` (`netlists/` is regenerated and git-ignored).
Fix design (DR-008 item 2): `py simulation/rf_chain/lpf_elliptic_design.py <required 2f0 rejection dB>`.

LPF variant: env `CW_LPF` = `C7E` (default, ECR-012) or `C7` (baseline).

Status of every number: **SIMULATED / CALCULATED on the models below. NOT MEASURED.**

## What is simulated

One ngspice-47 circuit, quasi-static along the keying envelope (each point a steady-state transient + FFT over the
last 40 carrier periods; settling checked against the 40 periods before):

`50 Ω source (−1.5 / +2.5 dBm available) → double-π 1N4148W switch with the P0.2 bias network → 2SC3355 PA
(feedback stage, bias network, choke) → LPF-C7 → 50 Ω J_ANT`

Because the switch and the PA sit in the same circuit, the switch H2 and the PA H2 add with the model phases
(coherent sum), and the PA sees the real LPF input impedance at every harmonic. H2…H5 are reported at J_ANT relative
to the full-ON carrier at J_ANT.

## Models and sources

| Block | Model | Source | Status |
|---|---|---|---|
| LPF-C7 inductors (3 × LQW18AN56NG00D) | (Rs + jωL) ∥ Cp ∥ Rp fitted to the S2P at f0…5f0 | Murata PIM API S2P (`research/models/murata/LQW18AN56NG00.s2p`, SHA-256 bb224c22…) | Vendor typical data |
| Chokes (7 × LQW2BASR56J00L) | same circuit, fitted at f0…3f0 (typ. SRF 440 MHz ≈ 3f0) | Murata PIM API S2P (`LQW2BASR56J00.s2p`, downloaded 2026-12-16, SHA-256 c4e2600c…) | Vendor typical data |
| Choke low-SRF corner | 560 nH, SRF 270 MHz, Q 25, DCR 1.9 Ω | ES listing (SRF min), Q ASSUMED | Corner |
| LPF capacitors (KEMET C0603C180J5GACTU, Walsin 0603N330J500CT) | C + ESR + ESL; ESR 0.1/0.2/0.6 Ω, ESL 0.4/0.6/1.0 nH | No vendor S2P in the repo | ASSUMED corners |
| Layout | ground-return L 0.3/0.5/1.0 nH per shunt part, pad C 0.1/0.15/0.3 pF per node | No layout yet | ASSUMED corners |
| 1N4148W | SPICE diode, TT × CJO grid (below) + TI 1N4148 card | Diotec DS-05 v2026-06-12 p.2; TI TLC555.LIB | Bounded sweep |
| 2SC3355 | Gummel-Poon card derived in `simulation/amplifier/run_pa.py` (nominal, Ic_min) | No citable vendor model (searched 2026-12-16) | CONCEPTUAL → in-phase bound used |

### 1N4148W transit time (Message 15 item 3)

DS-05 p.2 note 1: trr < 4 ns, measured with IF = 10 mA switched to IR = 10 mA, recovery read at IR = 1 mA. With the
SPICE charge-control model (Q0 = IF·TT) two published trr→TT forms give:

- storage-time form, ts = TT·ln(1 + IF/IR) = TT·ln 2 → TT ≤ 4 ns / ln 2 = **5.77 ns**;
- exponential-tail form, trr = TT·ln((IF + IR)/Irr) = TT·ln 20 → TT ≤ 4 ns / ln 20 = **1.34 ns**.

The sweep is TT ∈ {0 (quasi-static), 0.3, 1.34, 5.77} ns × CJO ∈ {1, 2, 4} pF (DS-05 CT typ. 2 pF at 0 V). It covers both
forms and the short-TT end, where the diode acts most like a fast rectifier (expected worst for H2). The TI card
(TT 25.9 ns, CJO 4 pF) is outside DS-05 and is the most PIN-like case (expected best for H2); it is reported but is not
taken as representative (Message 16 item 2).

### PA phase

The PA card is CONCEPTUAL, so the phase of its H2 relative to the switch H2 is not trustworthy. The pass value is
the larger of the coherent chain result and the in-phase bound |switch H2 through a linear PA| + |PA-only H2|.

## Pass criterion

H2…H5 at J_ANT ≤ −46 dBc (design target; R-08 limit −40 dBc) at every ramp point, every card, every corner. LPF
rejection is evaluated at the layout-degraded corner (capacitor ESR/ESL low, ground L low, pad C low: 33.1 dB at 2f0 for
LPF-C7) as the pass/fail corner (Message 16 item 1). The LPF Monte Carlo P1 rejection loss is added. For H3…H5 the LPF
is credited with at most 60 dB (credible-rejection ceiling, `calculations/filter_synthesis.py`).

## Fit accuracy (Message 15 item 4)

LPF built from the fitted inductor circuit vs the same LPF built from the S2P directly: |ΔS21| ≤ 0.07 dB and
|Δphase| ≤ 0.53° at f0…5f0 (rule: > 1 dB → do not use the fit). Single-inductor |ΔZ|/|Z|: LQW18AN56NG00 < 0.4 % at
f0…5f0; LQW2BASR56J00 0.7 / 1.0 / 0.04 % at f0 / 2f0 / 3f0 (7 % / 18 % at 4f0 / 5f0, where it only sits in a bias feed).

## Results

LPF-C7 (baseline, `CW_LPF=C7`, `results/rf_chain_sim_C7_baseline.json`): H2 −43.0 dBc **FAIL**. LPF-C7E (ECR-012, default, `results/rf_chain_sim.json`): H2 −73.8 dBc, H3/H4/H5 −85.7/−96.0/−96.2 dBc **PASS**. Details: `reports/rk31_real_model_rerun.md`.
