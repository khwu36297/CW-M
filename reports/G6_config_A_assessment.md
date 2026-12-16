# G6 assessment under Configuration A (DR-005: bench supply only, battery path DNP)

Date: 2026-12-16. Requested in Message 5 ("prepare Configuration A and assess the achievable G6 status") and Message 13. Basis: `reports/G6_design_review.md` (blockers B1–B4, checklist) and `reports/schematic_review_G6.md` S0.3. Status words: PASS / PASS WITH CONDITIONS / BLOCKED / NOT APPLICABLE.

## 1. G6 blockers

| ID | Blocker (G6 review §3) | Battery path | **Configuration A** | Evidence / what closes it |
|---|---|---|---|---|
| B1 | Li-ion cell protection (RK-20) | BLOCKED | **NOT APPLICABLE** | BH1, F1, F2, Q_REV2, R_QREV2 are DNP (`netlist_spec.DR005_DNP`, `(dnp yes)`, netlist check enforces the set). Battery operation stays BLOCKED until a protected cell or a verified protection IC is sourced |
| B2 | UVLO hysteresis (35 mV typ, SNVS003G p.5) | BLOCKED | **PASS WITH CONDITIONS** | With a bench supply the source impedance is the lead resistance only. Condition: bench set to 3.7–4.2 V at the board (TP-0 additions), well above the 3.08 V threshold; WO-C1 must show no restart cycling with the lead resistance and the PA load step. If the battery returns, B2 must be fixed first (DR-007) |
| B3 | BOM reconciliation (46 TBD) | — | **PASS** | Closed 2026-12-16: `bom/bom_from_schematic.md`, 65 lines, ES-only audit PASS (`tools/gen_bom.py`, regression step `bom_check`). Remaining TBD only on DNP parts (BH1, F1) and A_MCU1 (RK-34) |
| B4 | Owner approval of G6 | — | **BLOCKED (owner action)** | After the items in §3 |

## 2. Checklist (Master Brief V2.1.8, "Before schematic freeze") under Configuration A

| Item | Status | Evidence |
|---|---|---|
| Exact MPN or explicit TBD | PASS WITH CONDITIONS | ES-only audit PASS; A_MCU1 depends on RK-34 |
| Symbol pins = datasheet | **BLOCKED (S1 only)** | Pin matrix 80 PASS / 74 PASS WITH CONDITIONS / 8 BLOCKED. AO3401, 1N4148W, Nano owner-confirmed (Message 12). S1: contact numbering is project-defined; needs a continuity test of a sample (TP-IN IN-3). S1-F1 footprint fixed and tested per position |
| Power, EP, NC pins | PASS | Critical nets CN-1, CN-2, CN-7 (20/20 PASS on the exported netlist) |
| Logic-level compatibility | PASS | WO-B17; CN-11 to CN-13 |
| Safe reset and boot states | PASS WITH CONDITIONS | WO-B15 table; firmware `.init3` (ECR-010) and RF safe-start (ECR-011); scope check TP-0 step 5 NOT RUN |
| RF path and 50 Ω reference planes | PASS WITH CONDITIONS | CN-8, CN-9 (49.9 Ω terminations, DS-01 p.14); RF1 level to measure; π pad select-on-test |
| BPF, PA, switch, LPF present | PASS | unchanged |
| TCXO → REFin | PASS WITH CONDITIONS | CN-3; measure at bring-up |
| Test points | PASS | 31 pads + JP_5V1 |
| Protection and battery | NOT APPLICABLE (battery DNP); bench path PASS WITH CONDITIONS | Q_REV1 reverse protection (WO-B13, TP-IN IN-1); RF safety rules in TP-0 |
| Connector polarity | PASS WITH CONDITIONS | Bench terminal ED350V-02P is not keyed (keyed XH not at ES); reverse polarity is absorbed by Q_REV1 (VGS ≤ 5.5 V < 12 V). Owner question Q-B4 |
| No modules; single MCU (R-10) | PASS | unchanged |
| Footprints | PASS WITH CONDITIONS (G7) | Project footprints from manufacturer drawings: S1 (DS-16), L_BOOST1 (DS-25), J_BENCH1 (DS-26). Still placeholder: **J_ANT1** (Samtec edge-mount pattern; the 7087-SJ7501 "Recommended P.C.B Layout", DS-17, is to be drawn at the start of Phase D); DNP parts BH1/F1/F2 |
| ERC | PASS | 0 errors, 4 documented warnings |

## 3. Achievable G6 status under Configuration A

**G6 can reach PASS WITH CONDITIONS under Configuration A once these are done:**
1. S1 contact sequence confirmed on a sample (TP-IN IN-3). This needs a physical switch; nothing may be purchased, so it depends on lab stock (owner action). Alternative: the owner accepts the DS-16 CIRCUIT view as sufficient for G6 and moves the continuity test to incoming inspection (Q-B2).
2. WO-C1 shows no UVLO restart cycling on bench supply (Phase C).
3. Owner approval (B4).

Conditions that remain after G6 (carried to G7 and bring-up): J_ANT1 footprint, decoupling placement, scope check of the reset states, RF1 level measurement, REFin measurement, incoming inspection TP-IN, RK-34 board choice.

**Battery operation remains BLOCKED** (B1 and B2; RK-20; DR-007 rule).
