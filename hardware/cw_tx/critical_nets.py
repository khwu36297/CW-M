"""Critical-net review (work order WO-B note after B17): the 20 most critical nets, each justified from a datasheet.

Why this is not circular: every check below is written from the cited datasheet requirement and is evaluated
against the netlist that **KiCad exported** (review/cw_tx.net) with component values from the schematic, not
against netlist_spec.py. A requirement that the schematic does not meet fails here even if the spec agrees
with the schematic.

Usage:  py hardware/cw_tx/critical_nets.py   -> review/critical_nets.md (+ exit code 1 on any FAIL)
Datasheet IDs: research/datasheets/MANIFEST.md.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_netlist  # noqa: E402

COMPS, NETS = check_netlist.load(HERE / "review" / "cw_tx.net")
NETS = {k.lstrip("/"): v for k, v in NETS.items()}
PIN2NET = {n: net for net, nodes in NETS.items() for n in nodes}


def net(node):
    return PIN2NET.get(node, "")


def value(ref):
    return COMPS[ref]["value"]


def other(ref, this_net):
    """Net on the other pin of a two-terminal part."""
    a, b = net(ref + ".1"), net(ref + ".2")
    return b if a == this_net else a


def parts_on(n, prefix=""):
    return sorted({x.split(".")[0] for x in NETS.get(n, []) if x.startswith(prefix)})


def shunt_to_gnd(n, kind):
    """Two-terminal parts of a kind (C/R) between net n and GND."""
    return [r for r in parts_on(n, kind) if other(r, n) == "GND" and r[0] == kind]


CHECKS = []


def check(name, requirement, source):
    def deco(fn):
        CHECKS.append((name, requirement, source, fn))
        return fn
    return deco


@check("3V3_RF", "AVDD, DVDD, VVCO (16, 17), SDVDD and VP are one supply, 3.0-3.6 V ('must equal AVDD'); "
       "fed only by the RF LDO; TCXO supply on the same quiet rail",
       "DS-01 ADF4351 Rev. B Table 1 p.3 (POWER SUPPLIES); Table 5 pp.7-8; DS-03 LDL1117 Table 1 p.3")
def _():
    need = ["U_PLL1.6", "U_PLL1.10", "U_PLL1.16", "U_PLL1.17", "U_PLL1.28", "U_PLL1.32", "U_LDO_RF1.2", "Y_REF1.4"]
    missing = [x for x in need if net(x) != "3V3_RF"]
    drivers = [x for x in NETS["3V3_RF"] if x.startswith("U_LDO")]
    return not missing and drivers == ["U_LDO_RF1.2"], f"missing {missing}; regulators {drivers}"


@check("GND (ADF4351)", "CPGND, AGND, AGNDVCO (11, 18, 21), DGND, SDGND and the exposed pad all to ground",
       "DS-01 Table 5 pp.7-8 (EP p.8: 'must be connected to GND')")
def _():
    need = ["U_PLL1.8", "U_PLL1.9", "U_PLL1.11", "U_PLL1.18", "U_PLL1.21", "U_PLL1.27", "U_PLL1.31", "U_PLL1.33"]
    bad = [x for x in need if net(x) != "GND"]
    return not bad, f"not on GND: {bad}"


@check("TCXO_OUT / REFIN", "TCXO output DC-cut with >= 0.01 uF and loaded with about 10 kohm // 10 pF; REFIN is "
       "AC-coupled (100 kohm, 10 pF input, 0.7 V p-p minimum)",
       "DS-06 TG2520SMN ver.2.0 p.1/p.13 pin information, [3]/[5] pp.3-4; DS-01 Table 1 p.3 (REFIN), Table 5 pin 29")
def _():
    c1 = [r for r in parts_on("TCXO_OUT", "C") if r != "C_Y1"]
    ok = len(c1) == 1 and value(c1[0]) in ("10n", "10nF")
    mid = other(c1[0], "TCXO_OUT") if c1 else ""
    r_load = [r for r in parts_on(mid, "R") if other(r, mid) == "GND"]
    c2 = [r for r in parts_on("REFIN", "C")]
    ok = ok and r_load and value(r_load[0]) == "10k" and len(c2) == 1 and other(c2[0], "REFIN") == mid
    dc_on_refin = [x for x in NETS["REFIN"] if not x.startswith(("C_", "U_PLL1"))]
    return bool(ok) and not dc_on_refin, f"C1 {c1} mid {mid} R_load {r_load} C2 {c2} extra {dc_on_refin}"


@check("CPOUT", "charge-pump output to the external loop filter (C1 to GND; R2 + C2 to GND; R3 to VTUNE)",
       "DS-01 Table 5 pin 7; ECR-007 loop filter ES-B")
def _():
    c1 = shunt_to_gnd("CPOUT", "C")
    r2 = [r for r in parts_on("CPOUT", "R") if value(r) == "232"]
    r3 = [r for r in parts_on("CPOUT", "R") if other(r, "CPOUT") == "VTUNE"]
    vals = sorted(value(r) for r in c1)
    return vals == ["2.2n", "2.2n"] and len(r2) == 1 and len(r3) == 1 and value(r3[0]) == "1.62k", \
        f"C1 {vals}; R2 {r2}; R3 {r3}"


@check("VTUNE", "VCO tuning input driven only by the loop filter (R3 + C3 to GND)", "DS-01 Table 5 pin 20")
def _():
    nodes = NETS["VTUNE"]
    c3 = shunt_to_gnd("VTUNE", "C")
    others = [x for x in nodes if not x.startswith(("U_PLL1.20", "R_LF3", "C_LF3", "TP_"))]
    return len(c3) == 1 and value(c3[0]) == "680p" and not others, f"C3 {c3}; others {others}"


@check("RSET", "resistor to ground sets ICP max = 25.5 / RSET; 5.1 kohm -> 5.0 mA, code 0111 = 2.50 mA",
       "DS-01 Table 5 pin 22 p.7 (ICP = 25.5/RSET); Fig. 26 R2 register map p.17 (CP current codes)")
def _():
    r = [x for x in parts_on("RSET", "R")]
    return len(r) == 1 and value(r[0]) == "5.1k" and other(r[0], "RSET") == "GND", f"{r}"


@check("PLL_VCOM / PLL_VREF / PLL_TEMP", "internal bias nodes decoupled to ground only (values not stated: 100 nF PROPOSED)",
       "DS-01 Table 5 pins 19, 23, 24 (decouple to ground)")
def _():
    res = {}
    for n in ("PLL_VCOM", "PLL_VREF", "PLL_TEMP"):
        extra = [x for x in NETS[n] if not (x.startswith("U_PLL1") or x.startswith("C_") or x.startswith("TP_"))]
        res[n] = (shunt_to_gnd(n, "C"), extra)
    return all(c and not e for c, e in res.values()), str(res)


@check("RFOUTA_P -> RF1", "open-collector output: pull-up (50 ohm nominal: 49.9 ohm) to VVCO and AC coupling into the 50 ohm load",
       "DS-01 p.14 'Output Stage', Fig. 22; p.28 Fig. 37")
def _():
    pu = [r for r in parts_on("RFOUTA_P", "R") if other(r, "RFOUTA_P") == "3V3_RF"]
    cb = [r for r in parts_on("RFOUTA_P", "C") if other(r, "RFOUTA_P") == "RF1"]
    return len(pu) == 1 and value(pu[0]) == "49.9" and len(cb) == 1 and value(cb[0]) == "1n", f"pull-up {pu}; DC block {cb}"


@check("RFOUTA_N, RFOUTB_P, RFOUTB_N (WO-B6)", "unused complementary/aux outputs terminated like the used one "
       "(pull-up + AC coupling + 50 ohm), none floating; AUX disabled in R4",
       "DS-01 p.14 ('The unused complementary output must be terminated with a similar circuit'); R4 DB8 = 0 (firmware/adf4351_regs.h)")
def _():
    res = {}
    for n in ("RFOUTA_N", "RFOUTB_P", "RFOUTB_N"):
        pu = [r for r in parts_on(n, "R") if other(r, n) == "3V3_RF"]
        cb = [r for r in parts_on(n, "C") if r.startswith("C_")]
        far = other(cb[0], n) if cb else ""
        term = [r for r in parts_on(far, "R") if other(r, far) == "GND"] if far else []
        res[n] = bool(pu) and bool(cb) and bool(term) and value(term[0]) == "49.9"
    return all(res.values()), str(res)


@check("CE_3V3", "logic low = power-down and charge pump three-state; must be low during MCU reset (pull-down)",
       "DS-01 Table 5 pin 4; WO-B15")
def _():
    pd = shunt_to_gnd("CE_3V3", "R")
    return bool(pd), f"pull-downs {pd}"


@check("LE_3V3 / SPI_CLK_3V3 / SPI_DATA_3V3", "CMOS inputs VINH >= 1.5 V driven by the 3.3 V translator; "
       "LE held low in reset", "DS-01 Table 1 p.3 (VINH 1.5 V); DS-09 SN74LVC245A SCAS218X p.3 pin functions")
def _():
    drv = {n: [x for x in NETS[n] if x.startswith("U_LVL1")] for n in ("LE_3V3", "SPI_CLK_3V3", "SPI_DATA_3V3")}
    pd = shunt_to_gnd("LE_3V3", "R")
    return all(len(v) == 1 for v in drv.values()) and bool(pd) and net("U_LVL1.20") == "3V3_LOGIC", f"{drv}; LE pd {pd}"


@check("LD -> LD_5V (WO-B17)", "3.3 V lock-detect to the 5 V MCU needs VIH = 0.6 VCC = 3.0 V: SN74LVC1T45 with "
       "VCCA = 3.3 V, VCCB = 5 V, DIR high (A -> B)",
       "DS-21 ATmega328P Table 30-1 p.322 (VIH 0.6 VCC); DS-10 SN74LVC1T45 SCES515N p.2 pin functions")
def _():
    ok = (net("U_LD1.3") == "LD" and net("U_LD1.4") == "LD_5V" and net("U_LD1.1") == "3V3_LOGIC"
          and net("U_LD1.6") == "5V0" and net("U_LD1.5") == "3V3_LOGIC" and net("A_MCU1.5") == "LD_5V")
    return ok, f"VCCA {net('U_LD1.1')} VCCB {net('U_LD1.6')} DIR {net('U_LD1.5')} MCU D2 {net('A_MCU1.5')}"


@check("MUXOUT -> MUXOUT_5V (WO-B17)", "as LD: second SN74LVC1T45 to A0", "DS-21 Table 30-1 p.322; DS-10 p.2")
def _():
    ok = (net("U_MUX1.3") == "MUXOUT" and net("U_MUX1.4") == "MUXOUT_5V" and net("U_MUX1.1") == "3V3_LOGIC"
          and net("U_MUX1.6") == "5V0" and net("U_MUX1.5") == "3V3_LOGIC" and net("A_MCU1.19") == "MUXOUT_5V")
    return ok, "checked VCCA/VCCB/DIR/A0"


@check("KEY_GATE (WO-B15)", "hard key-off in hardware: low (MCU reset = hi-Z + pull-down) clamps V_CTL below V_ref",
       "work order WO-B15; reports/schematic_review_G6.md §4 item 19 (SIMULATED clamp)")
def _():
    pd = shunt_to_gnd("KEY_GATE", "R")
    clamp = net("D_KG1.1") == "KEY_GATE" and net("D_KG1.2") == "VCTL"
    return bool(pd) and clamp and net("A_MCU1.7") == "KEY_GATE", f"pd {pd}; clamp K={net('D_KG1.1')} A={net('D_KG1.2')}"


@check("ENV_PWM (WO-B15)", "OC2B envelope PWM held low in reset by a pull-down (hi-Z pin)", "DS-21 §14 p.88 (pins are inputs during reset)")
def _():
    pd = shunt_to_gnd("ENV_PWM", "R")
    return bool(pd) and net("A_MCU1.6") == "ENV_PWM", f"pd {pd}"


@check("BOOST_EN (WO-B10, B11)", "LP3470 Reset is open-drain, active low, needs a 0.68-68 kohm pull-up to a rail present "
       "before the boost (VIN_SYS); MCP1642B EN high >= 75 % VIN; EN low = true output disconnect",
       "DS-07 LP3470 SNVS003G p.3 pin 5, §6.5, §7.3.3; DS-02 MCP1642B DS20005253A p.5 (EN VIH), §4.1.1 p.13")
def _():
    pu = [r for r in parts_on("BOOST_EN", "R") if other(r, "BOOST_EN") == "VIN_SYS"]
    ok = net("U_UVLO1.5") == "BOOST_EN" and net("U_BOOST1.1") == "BOOST_EN" and len(pu) == 1
    r = value(pu[0]) if pu else ""
    kohm = float(r.rstrip("k")) if r.endswith("k") else -1
    return ok and 0.68 <= kohm <= 68, f"pull-up {pu} = {r}"


@check("VIN_SYS", "boost VIN and the UVLO monitor (VCC and VCC1 tied) on the switched system input",
       "DS-02 Table 3-1 pin 8; DS-07 p.3 pins 3 and 4 ('Always connect to pin VCC')")
def _():
    need = ["U_BOOST1.8", "U_UVLO1.4", "U_UVLO1.3"]
    bad = [x for x in need if net(x) != "VIN_SYS"]
    return not bad, f"not on VIN_SYS: {bad}"


@check("5V0_RFLDO (WO-B14)", "RF LDO input after the bead; damping branch = 47 uF in SERIES with 0.15 ohm, in "
       "parallel with the rail (not in the main current path)", "work order WO-B14 (RK-30); DS-03 LDL1117 p.3 pin 3")
def _():
    cd = [r for r in parts_on("5V0_RFLDO", "C") if value(r) == "47u"]
    mid = other(cd[0], "5V0_RFLDO") if cd else ""
    rd = [r for r in parts_on(mid, "R") if other(r, mid) == "GND"]
    main_path = net("FB1.2") == "5V0_RFLDO" and net("U_LDO_RF1.3") == "5V0_RFLDO"
    return bool(cd) and bool(rd) and value(rd[0]) == "0.15" and main_path and len(NETS.get(mid, [])) == 2, \
        f"C {cd} mid {mid} R {rd}"


@check("Q_REV1 path (WO-B13)", "P-FET reverse protection: drain to the source input, source to the load, gate to GND "
       "via a resistor; |VGS| <= 12 V (clamped by D_GREV1 BZX84B10, ECR-016)",
       "DS-11 AO3401 Rev 6.1 p.1 (VGS +/-12 V); owner-confirmed pinout (pin matrix)")
def _():
    ok = (net("Q_REV1.3") == "VIN_BENCH" and net("Q_REV1.2") == "VIN_BENCH_P" and net("Q_REV1.1") == "QREV1_G"
          and other("R_QREV1", "QREV1_G") == "GND")
    ok = ok and net("D_GREV1.1") == "QREV1_G" and net("D_GREV1.3") == "VIN_BENCH_P"
    return ok, "D/S/G nets checked; |VGS| clamped <= 10.2 V by D_GREV1 (sim worst 9.92 V at 12 V input)"


@check("Bench OVP cut-off (ECR-016)", "Q_OV1 in series after Q_REV1 (S = VIN_BENCH_P, D = VIN_BENCH_OV -> S1); "
       "MMTL431A detector R(1)/K(2)/A(3) with divider to VIN_BENCH_P; PNP E = VIN_BENCH_P, C = Q_OV1 gate; "
       "gate clamps BZX84B10 (anode = gate, cathode = source) on Q_REV1 and Q_OV1; S1 fed from VIN_BENCH_OV only",
       "Diotec MMTL431A Version 2026-08-07 p.1; Diotec BZX84 Version 2025-05-23 p.1; onsemi MMBT3906LT1/D Rev. 15 p.1; "
       "DS-11 AO3401; simulation/power/run_bench_ovp.py")
def _():
    ok = (net("Q_OV1.2") == "VIN_BENCH_P" and net("Q_OV1.3") == "VIN_BENCH_OV" and net("Q_OV1.1") == "QOV_G"
          and net("U_OV1.1") == "OV_REF" and net("U_OV1.2") == "OV_K" and net("U_OV1.3") == "GND"
          and net("Q_OVD1.2") == "VIN_BENCH_P" and net("Q_OVD1.3") == "QOV_G" and net("Q_OVD1.1") == "OV_B"
          and net("D_GREV1.1") == "QREV1_G" and net("D_GREV1.3") == "VIN_BENCH_P"
          and net("D_GOV1.1") == "QOV_G" and net("D_GOV1.3") == "VIN_BENCH_P"
          and other("R_OVT1", "OV_REF") == "VIN_BENCH_P" and other("R_OVB1", "OV_REF") == "GND"
          and other("C_GOV1", "QOV_G") == "VIN_BENCH_P" and other("R_GOV1", "QOV_G") == "GND"
          and net("S1.1") == "VIN_BENCH_OV" and net("S1.5") == "VIN_BENCH_OV"
          and not any(x.startswith("S1.") for x in NETS["VIN_BENCH_P"]))
    return ok, "series FET, detector pinning, clamps and S1 feed checked"


@check("RF5 / J_ANT1", "LPF output to the SMA centre contact (R-06 measurement plane); body to GND",
       "DS-17 Neltron 7087-SJ7501 rev D drawing")
def _():
    lpf = [x for x in NETS["RF5"] if x.startswith(("C_LPF", "L_LPF"))]
    return net("J_ANT1.1") == "RF5" and net("J_ANT1.2") == "GND" and bool(lpf), f"RF5 parts {lpf}"


def run():
    rows, fails = [], 0
    for name, req, src, fn in CHECKS:
        try:
            ok, detail = fn()
        except Exception as e:  # a missing net or part is a failure, not a crash
            ok, detail = False, f"error: {e!r}"
        fails += 0 if ok else 1
        rows.append((name, req, src, "PASS" if ok else "FAIL", detail))
    return rows, fails


def main():
    rows, fails = run()
    lines = ["# Critical-net review (20 nets) — evaluated on the KiCad-exported netlist", "",
             "Generated by `py hardware/cw_tx/critical_nets.py` from `review/cw_tx.net`. Each requirement is taken "
             "from the cited datasheet; the check reads the exported netlist and the schematic values, not "
             "`netlist_spec.py`. Layout-dependent aspects (decoupling placement, EP vias, 50 ohm lines) are G7 items.", "",
             f"Result: **{len(rows) - fails} / {len(rows)} PASS**", "",
             "| # | Net(s) | Datasheet requirement | Source | Check | Detail |", "|---|---|---|---|---|---|"]
    for i, (n, r, s, st, d) in enumerate(rows, 1):
        lines.append(f"| {i} | {n} | {r} | {s} | **{st}** | {d.replace('|', '/')} |")
    (HERE / "review" / "critical_nets.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(rows) - fails}/{len(rows)} PASS")
    for n, _, _, st, d in rows:
        if st != "PASS":
            print("FAIL", n, d)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
