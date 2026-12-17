"""RK-30 (WO-C1 first item, owner Message 17 item 1): bead / LDO-input resonance with DC-bias-derated capacitors.

The RF rail filter is FB1 (BLM18PG121SN1D) -> 5V0_RFLDO with C_RFI1 10 uF + C_RFI2 100 nF + damping branch
C_DAMP1 47 uF in series with R_DAMP1 0.15 ohm.

Inputs (research/murata_dc_bias_simsurfing_notes.md, Murata SimSurfing, typical):
  C_DAMP1 GRM32ER61C476ME15L at 5 V: -41.8 %  -> 27.4 uF nominal; x0.80 x0.85 -> 18.6 uF worst-low; x1.20 x1.05 -> 34.5
  C_RFI1  GRM21BR61C106KE15L at 5 V: -52.0 %  -> 4.8 uF nominal;  x0.90 x0.85 -> 3.7 uF;           x1.10 x1.05 -> 5.5
  FB1 = the Murata SPICE netlist of BLM18PG121SN1 (research/models/murata/BLM18PG121SN1.cir, 0 A, 1 MHz-3 GHz;
  low-frequency L = L1+L2+L3 = 0.87 uH, confirmed by the Murata S2P: Z(1 MHz) = 0.47 + j5.44 ohm).
  Bead DC bias: Murata publishes no impedance-vs-DC-current data for this part (JENF243A-0003 spec and product page
  checked 2026-12-17). The rail current is 113.5 mA = 5.7 % of the 2 A rating; the inductances of the model are scaled
  by k = 1.0 / 0.7 / 0.35 (ASSUMED corners; 0.35 is a deliberately wide lower bound). Below 1 MHz the model is an
  extrapolation of the vendor fit (its stated range starts at 1 MHz).
The old model (run_power_sim.py before this change) used 47 uF, 10 uF, a 1 uH bead and no damping branch.

Method: ngspice AC with the run_power_sim.py rail netlist (boost Rout/Cout, bead L||R + DCR, LDO behavioural PSRR)
plus the damping branch. For every corner (L x C set) and ES resistor value: peak of |boost -> LDO input| (vin) and
|boost -> VCO supply| (vco) between 5 kHz and 2 MHz. Analytic optimum for an R-Cd parallel damping leg
(Erickson & Maksimovic, "Fundamentals of Power Electronics", 2nd ed., sec. 10.4.2): n = Cd/C, R0 = sqrt(L/C),
R_opt = R0 sqrt((2+n)(4+3n) / (2 n^2 (4+n))).

Pass (RK-30, owner Messages 17/18): with the chosen R at every corner
  (a) peaking boost -> LDO input <= 6 dB (Q <= 2: no ringing that could take the LDO input near dropout; the LDL1117
      is stable for its OUTPUT capacitor range, DS-03, so the input-filter limit used here is this peaking bound);
  (b) within 1 dB of the best ES resistor at that corner;
  (c) VCO-supply peak not above the undamped filter's. (First draft asked for >= 6 dB of improvement; that is
      impossible where the undamped filter peaks only 2.5-3.7 dB (bead k = 0.35 corners), so it was ill-posed. The
      improvement is reported per corner instead: see "vco_improvement_dB" in the result file.)
  (d) WO-C2 ripple -> spur budget: the 1 MHz boost ripple (50 mVpp typical, 150 mVpp worst) at the ADF4351 supply gives
      an FM spur <= -46 dBc (typical) and <= -40 dBc (worst) with Kpush = 10 MHz/V (run_power_sim.py rule).
Run:  py simulation/power/run_rk30_damping.py   -> simulation/power/results/rk30_damping.json  (exit 0 PASS / 1 FAIL / 2 BLOCKED)
Status: SIMULATED (behavioural rail model; capacitor values from typical vendor curves + tolerance). NOT MEASURED.
"""
from __future__ import annotations

import itertools
import json
import math
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_power_sim as ps  # noqa: E402

R_CHOSEN = 0.15
R_ES = (0.10, 0.15, 0.22, 0.30, 0.47)            # ES-listed low-ohm values (research/datasheet_notes_batch2.md 6b)
CAPS = {"nom": (4.8e-6, 27.4e-6), "lo": (3.7e-6, 18.6e-6), "hi": (5.5e-6, 34.5e-6)}   # (C_RFI1, C_DAMP1) effective
BEAD_K = {"0A": 1.0, "k0.7": 0.7, "k0.35": 0.35}   # DC-bias scaling of the bead model inductances (ASSUMED)
BEAD_CIR = HERE.parents[1] / "research" / "models" / "murata" / "BLM18PG121SN1.cir"

CTRL = """.control
ac dec 200 5k 2meg
meas ac pk_vin max vdb(vin) from=5e3 to=2e6
meas ac pk_vco max vdb(vco) from=5e3 to=2e6
meas ac h1m find vdb(vco) at=1e6
quit
.endc
"""


def r_opt(L, C, Cd):
    n = Cd / C
    return math.sqrt(L / C) * math.sqrt((2 + n) * (4 + 3 * n) / (2 * n * n * (4 + n)))


def bead_subckt(k: float) -> str:
    """Murata BLM18PG121SN1 netlist with every inductance scaled by k (DC-bias corner)."""
    lines = []
    for ln in BEAD_CIR.read_text().splitlines():
        m = re.match(r"^(L\d+\s+\S+\s+\S+\s+)([-+0-9.eE]+)\s*$", ln)
        lines.append(f"{m.group(1)}{float(m.group(2)) * k:.6g}" if m else ln)
    return "\n".join(l for l in lines if not l.startswith("*")) + "\n"


def bead_L0() -> float:
    return sum(float(m.group(1)) for m in re.finditer(r"^L\d+\s+\S+\s+\S+\s+([-+0-9.eE]+)", BEAD_CIR.read_text(), re.M))


def run_case(k, C, Cd, Rd, cout=None):
    """AC run of the run_power_sim.py rail netlist with this corner's C_RFI1, C_DAMP1, R_DAMP1 and bead scale k.
    Rd None = no damping branch (CDMP/RDMP removed). cout: boost output C (default: run_power_sim value)."""
    keys = ("ldo_cin_F", "damp_C_F", "damp_R_ohm", "boost_cout_F")
    old = {k_: ps.PARAMS[k_] for k_ in keys}
    ps.PARAMS["ldo_cin_F"] = (C, "RK-30 corner")
    ps.PARAMS["damp_C_F"] = (Cd, "RK-30 corner")
    ps.PARAMS["damp_R_ohm"] = (Rd if Rd is not None else 1.0, "RK-30 corner")
    if cout is not None:
        ps.PARAMS["boost_cout_F"] = (cout, "RK-30 corner")
    try:
        net = ps.netlist("ac")
    finally:
        ps.PARAMS.update(old)
    assert ps.bead_model() in net and "CDMP vin dmid" in net, "run_power_sim netlist layout changed"
    net = net.replace(ps.bead_model(), bead_subckt(k))
    if Rd is None:
        net = "\n".join(l for l in net.split("\n") if not l.startswith(("CDMP ", "RDMP ", "RDMPE "))) 
    net = net.replace(".end\n", CTRL + ".end\n")
    ps.NETS.mkdir(exist_ok=True)
    f = ps.NETS / "rk30_case.cir"
    f.write_text(net, encoding="utf-8")
    r = subprocess.run([str(ps.NGSPICE), "-b", str(f)], capture_output=True, text=True, timeout=300)
    log = r.stdout + r.stderr
    v = {m.group(1): (float(m.group(2)), float(m.group(3)))
         for m in re.finditer(r"^\s*(pk_\w+)\s*=\s*([-+0-9.eE]+)\s+at=\s*([-+0-9.eE]+)", log, re.MULTILINE)}
    h = re.search(r"^\s*h1m\s*=\s*([-+0-9.eE]+)", log, re.M)
    if set(v) != {"pk_vin", "pk_vco"} or not h:
        raise RuntimeError("ngspice failed:\n" + log[-2000:])
    h1m = float(h.group(1))
    vpk = lambda vpp: vpp / 2 * 8 / math.pi ** 2 * 10 ** (h1m / 20)   # triangle fundamental at the VCO supply
    kmax = ps.p("vco_pushing_Hz_per_V")[1]
    return {"vin_peak_dB": v["pk_vin"][0], "vin_peak_f_kHz": v["pk_vin"][1] / 1e3,
            "vco_peak_dB": v["pk_vco"][0], "vco_peak_f_kHz": v["pk_vco"][1] / 1e3, "vco_1MHz_dB": h1m,
            "spur_typ_dBc": ps.spur_dBc(vpk(ps.p("boost_ripple_pp_V")), kmax, ps.p("boost_fsw_Hz")),
            "spur_worst_dBc": ps.spur_dBc(vpk(ps.p("boost_ripple_pp_worst_V")), kmax, ps.p("boost_fsw_Hz"))}


def main() -> int:
    if not ps.NGSPICE.exists():
        print(f"BLOCKED: ngspice not found at {ps.NGSPICE}")
        return 2
    rows, ok = [], True
    old = run_case(1.0, 10e-6, 47e-6, R_CHOSEN, cout=20e-6)
    old_nodamp = run_case(1.0, 10e-6, 47e-6, None, cout=20e-6)
    L0 = bead_L0()
    for (lk, kb), (ck, (C, Cd)) in itertools.product(BEAD_K.items(), CAPS.items()):
        L = L0 * kb
        res = {"no_damping": run_case(kb, C, Cd, None)}
        for R in R_ES:
            res[f"R{R:.2f}"] = run_case(kb, C, Cd, R)
        best = min(R_ES, key=lambda R: res[f"R{R:.2f}"]["vin_peak_dB"])
        ch = res[f"R{R_CHOSEN:.2f}"]
        f_res = 1 / (2 * math.pi * math.sqrt(L * C))
        row = {"L_uH": L * 1e6, "C_RFI1_eff_uF": C * 1e6, "C_DAMP1_eff_uF": Cd * 1e6, "corner": f"bead {lk} / C {ck}",
               "f_LC_undamped_kHz": f_res / 1e3, "R_opt_analytic_ohm": r_opt(L, C, Cd), "best_ES_R_ohm": best,
               "results": res,
               "pass_vin_peak_le_6dB": ch["vin_peak_dB"] <= 6.0,
               "pass_within_1dB_of_best": ch["vin_peak_dB"] - res[f"R{best:.2f}"]["vin_peak_dB"] <= 1.0,
               "f_bead_CRFI1_kHz": f_res / 1e3, "f_bead_Ctotal_kHz": 1 / (2 * math.pi * math.sqrt(L * (C + Cd))) / 1e3,
               "vco_improvement_dB": res["no_damping"]["vco_peak_dB"] - ch["vco_peak_dB"],
               "pass_vco_not_worse_than_undamped": res["no_damping"]["vco_peak_dB"] - ch["vco_peak_dB"] >= 0.0,
               "pass_spur_budget": ch["spur_typ_dBc"] <= -46.0 and ch["spur_worst_dBc"] <= -40.0}
        row["pass"] = all(row[k_] for k_ in ("pass_vin_peak_le_6dB", "pass_within_1dB_of_best",
                                             "pass_vco_not_worse_than_undamped", "pass_spur_budget"))
        ok &= row["pass"]
        rows.append(row)
    out = {"status": "SIMULATED (ngspice, behavioural rail model from run_power_sim.py; DC-bias-derated capacitors from "
                     "Murata SimSurfing typical curves + tolerance + X5R limit; bead L from SimSurfing |X| at 1 MHz). NOT MEASURED",
           "inputs": "research/murata_dc_bias_simsurfing_notes.md; research/models/murata/BLM18PG121SN1.cir", "bead_L0_uH": L0 * 1e6, "bead_dc_bias_k": BEAD_K, "R_chosen_ohm": R_CHOSEN, "R_ES_values_ohm": R_ES,
           "underated_caps_47u_10u_murata_bead": {"with_0.15": old, "no_damping": old_nodamp}, "corners": rows,
           "R_opt_range_ohm": [min(r["R_opt_analytic_ohm"] for r in rows), max(r["R_opt_analytic_ohm"] for r in rows)],
           "worst_vin_peak_dB_with_chosen_R": max(r["results"][f"R{R_CHOSEN:.2f}"]["vin_peak_dB"] for r in rows),
           "PASS": bool(ok)}
    ps.RES.mkdir(exist_ok=True)
    (ps.RES / "rk30_damping.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"un-derated caps (47u/10u, Murata bead, 0.15 ohm): vin peak {old['vin_peak_dB']:.1f} dB @ {old['vin_peak_f_kHz']:.0f} kHz; "
          f"undamped {old_nodamp['vin_peak_dB']:.1f} dB")
    for r in rows:
        c = r["results"][f"R{R_CHOSEN:.2f}"]
        print(f"{r['corner']:20s} fLC {r['f_LC_undamped_kHz']:6.1f} kHz  Ropt {r['R_opt_analytic_ohm']:.3f}  best ES {r['best_ES_R_ohm']:.2f}"
              f"  vin pk {c['vin_peak_dB']:5.2f} dB @ {c['vin_peak_f_kHz']:5.0f} kHz (undamped {r['results']['no_damping']['vin_peak_dB']:5.1f})"
              f"  vco pk {c['vco_peak_dB']:6.1f} dB  spur {c['spur_typ_dBc']:.0f}/{c['spur_worst_dBc']:.0f} dBc  {'PASS' if r['pass'] else 'FAIL'}")
    print(f"R_opt range {out['R_opt_range_ohm'][0]:.3f}-{out['R_opt_range_ohm'][1]:.3f} ohm -> {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
