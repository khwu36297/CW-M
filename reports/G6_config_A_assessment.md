# G6 assessment under Configuration A (DR-005: bench supply only, battery path DNP)

Date: 2026-12-16, **updated 2026-12-17** (DR-010, DR-011, ECR-015, ECR-016). Requested in Message 5 ("prepare Configuration A and assess the achievable G6 status") and Message 13. Basis: `reports/G6_design_review.md` (blockers B1–B4, checklist) and `reports/schematic_review_G6.md` S0.3. Status words: PASS / PASS WITH CONDITIONS / BLOCKED / NOT APPLICABLE.

## 1. G6 blockers

| ID | Blocker (G6 review §3) | Battery path | **Configuration A** | Evidence / what closes it |
|---|---|---|---|---|
| B1 | Li-ion cell protection (RK-20) | BLOCKED | **NOT APPLICABLE** | BH1, F1, F2, Q_REV2, R_QREV2 are DNP (`netlist_spec.DR005_DNP`, `(dnp yes)`, netlist check enforces the set). Battery operation stays BLOCKED until a protected cell or a verified protection IC is sourced |
| B2 | UVLO hysteresis (35 mV typ, 15 mV worst; SNVS003G p.5) | BLOCKED | **PASS WITH CONDITIONS (G6-B4 condition 1 met, 2026-12-17)** | Bench range: setpoint 4.0 V, allowed **3.8–4.2 V at the board**, no PTC/fuse in the bench leads (owner Messages 21–23, Q-G6-1). Justification against the LP3470 threshold (3.08 V ±1.5 % → 3.126 V max; hysteresis 15 mV worst): WO-C1 (`simulation/power/run_wo_c1_uvlo.py`, path = leads + Q_REV1 + Q_OV1 at actual Vgs + hot Rds; boost soft-start surge 1.2–1.6 A + key-down step; surge window at 1 µs step, converged ≤ 0.51 mV at 0.5 µs) gives no restart cycling and a surge minimum ≥ 3.282 V (strict, LP3470 t_PD not credited) for leads ≤ 0.2 Ω. Strict lead limit R* = 0.28 / 0.42 / 0.56 Ω at 3.8 / 4.0 / 4.2 V (`run_wo_c1_limits.py`). **TP-0 primary check:** key-down J_BENCH1 voltage ≥ 3.73 / 3.90 / 4.07 V (drop ≤ 0.07 V), which keeps the loop ≤ R*/1.5. Not covered: a 0.25 Ω PTC would cycle at 3.8–4.0 V (none fitted). Battery: DR-007 backlog |
| B3 | BOM reconciliation (46 TBD) | — | **PASS** | Closed 2026-12-16; now `bom/bom_from_schematic.md` 72 lines after ECR-016 (2026-12-17), ES-only audit PASS (`tools/gen_bom.py`, regression step `bom_check`). Remaining TBD only on DNP parts (BH1, F1) and A_MCU1 (RK-34) |
| B4 | Owner approval of G6 | — | **APPROVED (DR-015, 2026-12-17)** | Conditional approval Messages 20/21; conditions 1–3 and the Message 24 checks met (§3) |

## 2. Checklist (Master Brief V2.1.8, "Before schematic freeze") under Configuration A

| Item | Status | Evidence |
|---|---|---|
| Exact MPN or explicit TBD | PASS WITH CONDITIONS | ES-only audit PASS; A_MCU1 depends on RK-34 |
| Symbol pins = datasheet | **PASS WITH CONDITIONS** | Pin matrix **92 PASS / 85 PASS WITH CONDITIONS / 0 BLOCKED** (177 rows, 2026-12-17). S1: owner accepted DS-16 (DR-010), condition TP-IN IN-3 continuity test before soldering. New OVP parts (ECR-016) read from exact-MPN documents: MMTL431A R(1) K(2) A(3) on a project symbol (the KiCad TL431DBZ symbol has K=1/REF=2 and is not used), BZX84B10 A(1)/K(3), MMBT3906 B(1) E(2) C(3). AO3401 (now also Q_OV1), 1N4148W, Nano owner-confirmed (Message 12) |
| Power, EP, NC pins | PASS | Critical nets CN-1, CN-2, CN-7 (21/21 PASS on the exported netlist, incl. the ECR-016 OVP check) |
| Logic-level compatibility | PASS | WO-B17; CN-11 to CN-13 |
| Safe reset and boot states | PASS WITH CONDITIONS | WO-B15 table; firmware `.init3` (ECR-010) and RF safe-start (ECR-011); scope check TP-0 step 5 NOT RUN |
| RF path and 50 Ω reference planes | PASS WITH CONDITIONS | CN-8, CN-9 (49.9 Ω terminations, DS-01 p.14); RF1 level to measure; π pad select-on-test |
| BPF, PA, switch, LPF present | PASS | unchanged |
| TCXO → REFin | PASS WITH CONDITIONS | CN-3; measure at bring-up |
| Test points | PASS | 31 pads + JP_5V1 |
| Protection and battery | NOT APPLICABLE (battery DNP); bench path PASS WITH CONDITIONS | Q_REV1 reverse protection (WO-B13, TP-IN IN-1) with \|Vgs\| clamp D_GREV1; **overvoltage cut-off Q_OV1 + MMTL431A (ECR-016, owner Q-C1 Option B)**: trip 4.95–5.25 V worst case (sim 5.07 V), hot-plug 5.5–12 V keeps VIN_SYS ≤ 1 mV (SIMULATED, `simulation/power/run_bench_ovp.py`); protected range −12 … +12 V; RF safety rules in TP-0 |
| Connector polarity | PASS WITH CONDITIONS | Bench terminal ED350V-02P is not keyed (keyed XH not at ES); reverse polarity to −12 V is absorbed by Q_REV1 (simulated). Owner Q-B4 accepted with conditions (DR-011): silkscreen LR-01, TP-0 step 0 |
| No modules; single MCU (R-10) | PASS | Owner decision DR-014 (2026-12-17): the Arduino Nano is permitted. Source wording (Design Instruction v1.0, 2026-11-28): R-10 "Only one MCU shall be used, and no prohibited modules (Section 2)"; §2 item 1 prohibits "ready-made RF modules"; §2 item 3: "General-purpose ICs … and one MCU development board are allowed"; §5.1 lists "One MCU development board (e.g. Arduino, …)". One Nano; ADF4351 bare IC (ECR-002) |
| Footprints | PASS WITH CONDITIONS (G7) | Project footprints from manufacturer drawings: S1 (DS-16), L_BOOST1 (DS-25), J_BENCH1 (DS-26). Still placeholder: **J_ANT1** (Samtec edge-mount pattern; the 7087-SJ7501 "Recommended P.C.B Layout", DS-17, is to be drawn at the start of Phase D); DNP parts BH1/F1/F2 |
| ERC | PASS | 0 errors, 4 documented warnings (unchanged after ECR-016) |

## 3. Achievable G6 status under Configuration A

**G6 can reach PASS WITH CONDITIONS under Configuration A once these are done:**
1. ~~S1 contact sequence~~ **Done 2026-12-17:** the owner accepted DS-16 for G6 (DR-010); the continuity test moved to incoming inspection (TP-IN IN-3).
2. WO-C1 shows no UVLO restart cycling on bench supply (Phase C).
3. Bench overvoltage protection decided and applied (Q-C1 → ECR-016, 2026-12-17).
4. Owner approval (B4): **APPROVED — G6 = PASS WITH CONDITIONS for Configuration A, recorded 2026-12-17 (DR-015)**: conditional approval of Messages 20/21; condition 1 met with the range chosen in Messages 22/23 (3.8–4.2 V) and the Message 24 checks (TP-0 key-down terminal-voltage criterion; surge minimum converged < 5 mV when the step is halved); condition 2 met (Q_OV1 on 2.4–2.6 ms, boost EN 202.4–202.7 ms after plug-in; slow ramp 0→12→0 V: VIN_SYS max 5.09 V, single cut-off 5.16 V, single reconnect 4.92 V, recovery to 4.0 V; one boost restart near 3.5 V on the slow ramp up, noted in TP-0); condition 3 met (documents).

Conditions that remain after G6 (carried to G7 and bring-up): J_ANT1 footprint, OVP bench verification (TP-0 step 0a), RK-30 ripple check (TP-0 step 2), decoupling placement, scope check of the reset states, RF1 level measurement, REFin measurement, incoming inspection TP-IN, RK-34 board choice.

**Battery operation remains BLOCKED** (B1 and B2; RK-20; DR-007 rule).
