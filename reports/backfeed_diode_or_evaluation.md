# Back-feed protection independent of S1: evaluation only (NOT applied)

Date: 2026-12-16. Requested by the owner in Message 8 (item 4) and Message 10 ("evaluate and document only; do not apply (deferred under DR-005)"). Branch `wip/design-freeze`.

**Status: EVALUATED, NOT APPLIED. DEFERRED under DR-005 (owner decision, Message 11 item 5, 2026-12-16).**

**Owner rule (recorded verbatim):** "If the battery path is reinstated, UVLO hysteresis (G6-B2) must be fixed BEFORE adding diode-OR, because the diode drop collapse at boost shutdown worsens motorboating."

Labels: values read from datasheets are cited by page; losses and thresholds are **CALCULATED** from those values; readings from typical curves are **ESTIMATED (typical curve)**. Nothing here is simulated or measured.

## 1. Problem

- S1 (JIALONG SS-23-832C, ES 0047-0004-3) selects BENCH / OFF / BATT. The drawing (DS-16) does not state break-before-make, so a bench supply could briefly or permanently feed the battery through the switch.
- Finding **S1-F1** (`reports/schematic_review_G6.md` §7.4): the current placeholder footprint numbers its pads across the rows. With a real switch, OFF would connect BENCH to VIN_SYS and BENCH would also connect the battery. This must be fixed by a custom footprint whatever is decided here.
- Goal: make "no back-feed between the sources" independent of the switch.

## 2. Options and ES availability

| Option | ES part | Status |
|---|---|---|
| A. Schottky diode-OR, one diode per source, cathodes on VIN_SYS | **Vishay SS14-E3/5AT**, ES 0135-0285-5, SMA, 40 V / 1 A; 38,310 pcs, 2.83 THB (5+) (`bom/es_stock_check_2026-12-16.md` row "Schottky SS14 (alt)") | Evaluated below |
| A'. Same with LGE SS14 | ES 0204-0007-4 (402,736 pcs) | Not evaluated: no LGE datasheet in the MANIFEST; Vishay is the exact-MPN document we hold |
| B. Ideal-diode controller (e.g. TI LM66100) | **Not on ES** ("Product categories not found", `bom/es_availability.md` line 62) | Procurement conflict: not usable under the ES-only rule. Not substituted |
| C. Discrete ideal diode (P-FET + comparator) | Parts exist at ES (AO3401) but the circuit is new and unverified | Not evaluated (architecture change, higher risk) |

Datasheet: **DS-22** Vishay SS12–SS16, document 88746, revision 23-Apr-2020 (`research/datasheets/vishay_ss12-ss16_88746.pdf`, https://www.vishay.com/docs/88746/ss12.pdf).

Proposed placement (not applied): D_BENCH from VIN_BENCH_P to S1 contact 1/5, D_BAT from VBAT_PROT to S1 contact 4/8, so the sources can only meet at the diode cathodes even if S1 bridges both.

## 3. Forward drop at maximum load

Load current (`reports/power_tree_trade_study.md` §"Worst battery current"): **485 mA at 3.0 V** (617 mA at a 2.5 V cutoff); typical key-down **291 mA at 3.6 V**.

| Source | Condition | VF |
|---|---|---|
| DS-22 p.2, Electrical Characteristics | SS14, IF = 1.0 A, TA = 25 °C, pulse test | **≤ 0.50 V (guaranteed max)** |
| DS-22 p.3, Fig. 3 (typical) | IF ≈ 0.5 A, TJ = 25 °C | ≈ 0.37 V (ESTIMATED) |
| DS-22 p.3, Fig. 3 (typical) | IF ≈ 0.5 A, TJ = −40 °C | ≈ 0.47 V (ESTIMATED) |
| Scaled max at −40 °C | typical × (0.50 / 0.42 at 1 A, 25 °C) | ≈ 0.57 V (ESTIMATED, no guaranteed value) |

Design value used below: **0.50 V** (guaranteed bound at 25 °C, since our current is below 1 A) and 0.57 V as a cold estimate.

## 4. Effect on UVLO thresholds (G6-B2)

U_UVLO1 (LP3470M5-3.08) senses **VIN_SYS**, which would be after the diode. Threshold 3.08 V ±1 %, hysteresis 35 mV typ (15–65 mV) (DS-07 SNVS003G p.5).

| Item | Without diode | With SS14 (CALCULATED) |
|---|---|---|
| Cell voltage at UVLO trip, under load | ≈ 3.08 V + path drop | **3.58 V** (0.50 V) to 3.65 V (0.57 V, cold) |
| Usable cell range | down to ≈ 3.1 V | down to ≈ 3.6 V: a large part of the cell capacity is lost |
| **Restart cycling (B2)** | Cell internal resistance already lifts the voltage when the boost stops | **Worse.** When UVLO trips, the boost stops and the diode current falls to µA. VF falls from ≈ 0.45 V to below 0.1 V (Fig. 3), so VIN_SYS jumps by ≈ 0.35 V, about 10 × the 35 mV hysteresis. The boost restarts, the current returns, VIN_SYS falls again: **motorboating** |

Conclusion: a diode-OR **cannot** be added without also fixing B2: either sense the UVLO on the cell side of D_BAT, or add external hysteresis larger than the diode-plus-cell-resistance recovery (WO-C1 must then include the diode in the model).

## 5. Effect on the MCP1642B minimum input voltage

MCP1642B-50: "Minimum Input Voltage After Start-Up" 0.5 V typ for the -50 version, start-up 0.65 V typ (DS-02 DS20005253A p.1 and the Electrical Characteristics table p.3). VIN_SYS stays above the UVLO threshold of 3.08 V while running, so the boost minimum input is **not** the limit; the UVLO is. The higher input current at lower VIN_SYS stays within "IOUT > 800 mA @ 3.3 V VIN, 5.0 V VOUT" (DS-02 p.1). EN logic high is 75 % of VIN (DS-02 p.5); EN is pulled up to VIN_SYS, so it is unaffected.

## 6. Power loss and temperature (CALCULATED)

Boost input power held at the worst case 3.0 V × 485 mA = 1.455 W:

| Case | Diode current | Diode loss | Share of input power | Junction rise (RθJA 88 °C/W, DS-22 p.2, 5 × 5 mm pads) |
|---|---|---|---|---|
| Worst: VIN_SYS at UVLO 3.08 V, VF 0.50 V | 472 mA | **236 mW** | 14.0 % | +21 °C |
| Worst, cold estimate VF 0.57 V | 472 mA | 269 mW | 15.6 % | +24 °C |
| Typical key-down, 3.6 V cell, VF 0.34 V (Fig. 3) | 321 mA | 109 mW | 9.4 % | +10 °C |

All within IF(AV) 1.0 A (DS-22 p.1). Runtime (R-12) falls roughly in proportion to the lost capacity in §4 and the 9–16 % loss here; R-12 would need re-computing.

Reverse leakage into the cell when the bench is connected: VR ≤ 5.5 V − 3.0 V = 2.5 V, about 6 % of VRRM. DS-22 Fig. 4 (typical) gives ≈ 2.5 µA at 25 °C and ≈ 0.1 mA at 75 °C at 10 % of rated VR; the guaranteed maximum is 0.2 mA at rated VR, 25 °C (p.2). This is a small uncontrolled charge current. It does not replace cell protection.

## 7. Effect on the G6 blockers

| Blocker | Effect |
|---|---|
| **G6-B1** (Li-ion cell protection, RK-20) | **None.** A diode-OR is not over-charge, over-discharge or short-circuit protection. B1 stays BLOCKED until a protected 18650 or a verified protection IC is sourced |
| **G6-B2** (UVLO hysteresis) | **Worse** (§4). B2 must be solved together with any diode-OR |
| S1 break-before-make (pin matrix) | **Removed as a safety dependency.** The S1 rows would still need the custom footprint (S1-F1) and a continuity check, but back-feed would no longer depend on the switch |
| Bench path under Configuration A | A diode would cost 0.37–0.50 V; the bench can simply be set higher (VIN ≤ 5.5 V, DS-02). Not needed while the battery is DNP |

## 8. Recommendation (for the owner's decision; nothing applied)

1. Under DR-005 (battery DNP) there is no second source, so no back-feed path exists: **defer** the diode-OR. Fix S1-F1 (custom footprint) in any case.
2. If the battery path is reinstated (TA answer to question 10a, or the owner reverses DR-005): use 2 × Vishay SS14-E3/5AT (ES 0135-0285-5) **and** move the UVLO sense to the cell side of D_BAT or add external hysteresis, then re-run WO-C1 with the diode in the model and re-compute R-12.
3. An ideal-diode controller would avoid most of the loss and the B2 interaction, but none is stocked at ES (procurement conflict). Not substituted.

**Owner decision (Message 11): deferred under DR-005.** Nothing here enters the schematic unless the battery path is reinstated, and then only after G6-B2 is fixed.
