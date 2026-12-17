# Bench input overvoltage: evaluation only, not applied (owner Message 18 item 1)

Status: **CALCULATED from datasheets; nothing changed in the schematic.** This is a safety-related design change
(DR-008, "STOP and ask"), so it waits for the owner's decision (question Q-C1, end of this file).

## 1. What breaks first when the bench supply is set too high

Under Configuration A (DR-005) the bench path is:
J_BENCH1 → Q_REV1 (reverse-polarity P-FET) → VIN_BENCH_P → S1 → VIN_SYS.
VIN_SYS feeds the boost converter and the UVLO. There is no fuse or PTC in the bench path; F1/F2 are on the battery
side and are DNP.

| Device on the path | Net | Absolute maximum | Source |
|---|---|---|---|
| **LP3470 UVLO (U_UVLO1)** | VIN_SYS | **VCC 6 V** | DS-07 SNVS003G §6.1 p.4 |
| MCP1642B-50 boost (U_BOOST1) | VIN_SYS | EN, FB, VIN, VSW, VOUT – GND +6.5 V | DS-02 DS20005253A p.3 |
| ATmega328P (Nano, through JP_5V1) | 5V0 | maximum operating voltage 6.0 V | DS-21 DS40002061B p.308 |
| Q_REV1 AO3401 | bench input | V_GS ±12 V, V_DS −30 V | DS-11 Rev 6.1 p.1 |

Normal operation: setpoint 4.0 V, allowed 3.8–4.2 V at the board (owner Messages 21/22; was 3.0–4.2 V when this evaluation was written). The 5.0 V boost output also passes a higher input through to its output: with
VIN above VOUT, 5V0 follows VIN. So a 5 V bench setting is still inside every absolute maximum, but outside the
operating range. A **6 V setting already exceeds the LP3470**, and a **12 V setting exceeds every part on VIN_SYS
and 5V0**, and sits at the Q_REV1 V_GS limit.

## 2. Option A: zener clamp + PTC at VIN_BENCH_P (crowbar)

Parts at ES (dated lookups 2026-12-17, `tools/es_lookup.py`):

| Part | ES P/N | Stock | Key data (datasheet) |
|---|---|---|---|
| 1N5339B, 5.6 V 5 W zener, DO-15 | 0353-0103-7 | 895 | onsemi 1N5333B/D Rev. 19 (07/2024) p.2: V_Z 5.32 / 5.6 / 5.88 V at I_ZT 220 mA, Z_ZT 1 Ω, I_R 1 µA at V_R 2 V, ΔV_Z 0.25 V, I_ZM 865 mA; p.1: P_D 5 W at T_L 25 °C (3/8 in leads), derate 40 mW/°C; surge 13.4 A (8.3 ms) |
| BZT52C5V6, SOD-123 | 2162-0003-6 | **9** | too few, and too small for the fault power |
| MF-MSMF050-2 PTC, 1812 | 0141-0346-8 | 6,094 | Bourns MF-MSMF datasheet: V_max 15 V, I_max 100 A, I_hold 0.50 A, I_trip 1.00 A, R1max 1.0 Ω, trip ≤ 0.15 s at 8.0 A, P_d 0.8 W |

Not found at ES as exact part numbers: 1N5338B (5.1 V), SMAJ5.0A / SMBJ5.0A (TVS), BZT52C5V1, BZX84C/MMSZ series
(exact-MPN search only; a category search may still find them).

**Clamp voltage against the limits.** Bench current limit 0.49 A (TP-0), which goes into the zener:
V_clamp ≤ 5.88 + 1 Ω × (0.49 − 0.22) A = **6.15 V**, or 6.4 V with ΔV_Z when the zener is hot.

| Limit | Value | Margin at the clamp voltage |
|---|---|---|
| MCP1642B abs-max | 6.5 V | 0.1–0.35 V |
| **LP3470 abs-max** | **6 V** | **exceeded by up to 0.4 V → does not protect** |
| ATmega328P (5V0 pass-through) | 6.0 V | exceeded |
| Max operating input | 4.2 V | must not conduct: the 5.32 V minimum V_Z clears 4.2 V by 1.1 V |

**Leakage at 4.2 V.** Not specified: the datasheet gives I_R 1 µA only at 2 V, and 4.2 V is 79 % of the minimum
V_Z. Expected µA to tens of µA; it would have to be measured at incoming inspection. Negligible against the ~0.3 A
load.

**Fault current and PTC trip.**
- At 12 V with a 0.49 A current limit, the PTC (I_hold 0.50 A, I_trip 1.00 A) does **not** trip. The zener then
  dissipates 0.49 A × ~6 V ≈ 3 W continuously. That is within 5 W only with cool leads (40 mW/°C derating:
  about 3 W at T_L 75 °C), so it runs hot and is marginal.
- With a high or unset current limit (≥ 2 A), the zener voltage rises to 5.88 + 1.78 ≈ 7.7 V before the PTC
  trips. That exceeds every limit above. The trip time at 2 A is not in the excerpt (it is on the time-to-trip
  curve); it is ≤ 0.15 s only at 8 A.
- The PTC V_max of 15 V caps the protected range at 15 V.

**Conclusion for option A:** a 5.6 V clamp cannot keep VIN_SYS below the 6 V LP3470 limit. A 5.1 V class zener
could (≤ 5.36 V + 0.375 V ≈ 5.74 V at 0.49 A), but none was found at ES. A clamp alone also cannot cope with an
unlimited supply. Option A only helps together with the TP-0 current limit.

## 3. Option B: series overvoltage cut-off (no dissipation)

A second AO3401 in series after Q_REV1, controlled by an MMBT2222A and a zener divider. Both transistors are already
ES-stocked parts in this BOM. When V_IN exceeds V_Z + V_BE (about 4.3 V + 0.65 V ≈ 4.9 V with a 4.3 V zener), the
NPN pulls the P-FET gate to its source and opens the path.
- Nothing downstream sees the fault.
- It works up to the Q_REV1 / AO3401 V_GS limit of 12 V. Adding a gate zener (≈ 10 V) on both FETs extends it to
  the 30 V V_DS rating.
- Normal-operation loss: one extra R_DS(on) (< 85 mΩ at V_GS −2.5 V, DS-11), about 25 mV at 0.3 A.

Open:
- a 4.3 V (or similar) zener in SOD-123/SOT-23 at ES (not yet found by exact MPN);
- threshold accuracy (zener ±5 %, V_BE temperature drift);
- a turn-off speed check (simulation) before it can be proposed.

## 4. Option C: procedure only (current state)

TP-0 step 0 (DR-011) sets and checks the voltage and current limit before connecting. This relies on the operator
only.

## 5. Applied now (documentation level, as instructed)

Silkscreen requirement (now "**SET 4.0 V (3.8–4.2 V) — PROTECTED −12…+12 V ONLY**") plus "+ / −" at J_BENCH1 is added to
`hardware/cw_tx/layout_requirements.md` (Phase D input; LR-01).

## Q-C1 (owner decision, batched)

Which bench overvoltage protection should be fitted?
- (A) zener + PTC — not sufficient for the LP3470 with the parts found;
- (B) series cut-off with a P-FET, NPN and zener — recommended; needs an ES zener search and a simulation before it
  goes into the schematic;
- (C) procedure only (TP-0 step 0).

Recommendation: **B** (search and simulate under DR-008 once approved), keeping C in any case.

## 6. Owner decision and implementation (2026-12-17, Message 19 → ECR-016)

The owner approved Option B in principle, with conditions. The values were chosen and checked as follows.
Simulation: `py simulation/power/run_bench_ovp.py` → `simulation/power/results/bench_ovp.json`.

| Condition | Result | Status |
|---|---|---|
| 1. Trip window around 5.0 V | Diotec MMTL431A precision reference instead of a zener knee. Worst case 4.95–5.25 V: V_REF ±0.5 % plus 17 mV drift, I_REF ≤ 6.5 µA, resistors ±1 %, and the simulated offset of the TL431's gradual turn-on. Simulated trip 5.07 V, release 4.79 V (hysteresis R_OVH1). No trip at 4.3 V (4.2 V plus 0.1 V allowance); cut-off at least 0.75 V below the 6.0 V LP3470 limit | PASS (SIMULATED) |
| 2. Hot-plug at 5.5 / 6 / 9 / 12 V | 32 cases: cable 0.3 and 3 µH, edge 50 ns and 1 µs, 4.8 and 10 µF downstream. Peak VIN_SYS ≤ 1 mV in every case: C_GOV1 holds Q_OV1 off until the detector has decided. The upstream node rings to 20.1 V at 12 V with 3 µH leads | PASS (SIMULATED) |
| 3. \|Vgs\| of both AO3401 | BZX84B10 clamps on Q_REV1 (new D_GREV1) and Q_OV1. Worst \|Vgs\| 9.92 V against the 12 V rating (DS-11). V_DS ≤ 20.1 V against 30 V | PASS (SIMULATED) |
| 4. Protected range | **−12 V … +12 V.** Above +12 V: at 20 V the cable ringing gives 30.6 V V_DS (above the 30 V rating), and R_OVK1 dissipation rises above the 0603 rating near 17 V. Not protected. Stated in TP-0 step 0a and on the silkscreen (LR-01) | Applied |
| 5. ES parts, ECR, schematic, BOM, tests | MMTL431A ES 1998-0162-8, MMBT3906LT1G ES 0235-0223-4, BZX84B10 ES 1998-0157-5, plus resistors/capacitor already stocked. ECR-016. Schematic, netlist and ERC (0 errors), pin matrix 92/85/0, critical nets 21/21, BOM ES-only PASS. Tests and regression step `sim_bench_ovp` added | Done |

**Design findings recorded honestly:**
- The KiCad TL431DBZ symbol (K=1, REF=2, A=3) does not match the ES part's Diotec pinning (R=1, K=2, A=3). A
  project symbol is used instead.
- The first bias choice (R_OVBE1 10k) tripped falsely from about 3.6 V, because the TL431 conducts 66–150 µA below
  V_REF. It was found in simulation and fixed (1k) before acceptance.

**Models:**
- MMTL431A: Diotec vendor SPICE.
- AO3401: VDMOS fit to DS-11 (ASSUMED; AOS publishes no model on its product page).
- MMBT3906: standard 2N3906 Gummel-Poon (ASSUMED representative).
- BZX84B10: diode fit to the datasheet (ASSUMED).

Bench verification: TP-0 step 0a.
