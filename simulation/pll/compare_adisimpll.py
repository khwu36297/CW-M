"""Independent check of an ADIsimPLL loop-filter design (Master Brief s5.5 step 7).

Reads simulation/pll/adisimpll_result.json (filled in from ADIsimPLL V5.90), rebuilds the
open-loop gain from the ADIsimPLL component values with the independent equations in
calculations/pll_loop_filter.py, and compares:
  * ADIsimPLL-reported BW / PM  vs  independent recomputation (gate: BW within 10 %, PM within 3 deg)
  * ADIsimPLL components        vs  the earlier cross-check values
  * Monte Carlo on the ADIsimPLL values (gate: PM min >= 45 deg)

Exit codes: 0 = all gates pass, 1 = a gate fails, 2 = no ADIsimPLL result file yet (BLOCKED).

Run from repo root:  py simulation/pll/compare_adisimpll.py [path/to/result.json]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "calculations"))

import pll_loop_filter as lf  # noqa: E402
from frequency_plan import plan  # noqa: E402
from params import P  # noqa: E402

HERE = Path(__file__).resolve().parent
CROSSCHECK = {"C1": 5.6e-9, "C2": 150e-9, "C3": 1.2e-9, "R2": 180.0, "R3": 820.0}
BW_TOL = 0.10
PM_TOL_DEG = 3.0
PM_MC_MIN_DEG = 45.0


def load_components(res: dict) -> dict:
    c = res["components_rounded"]
    missing = [k for k, v in c.items() if v is None]
    if missing:
        raise ValueError(f"components missing in result file: {missing}")
    return {"C1": c["C1_nF"] * 1e-9, "C2": c["C2_nF"] * 1e-9, "C3": c["C3_nF"] * 1e-9,
            "R2": float(c["R2_ohm"]), "R3": float(c["R3_ohm"])}


def compare(res: dict, mc_runs: int = 2000) -> dict:
    s = res.get("settings_used", {})
    fp = plan(P("carrier", "f_carrier_Hz"), P("synthesizer", "f_ref_Hz"),
              r_counter=P("synthesizer", "r_counter"), output_divider=P("synthesizer", "output_divider"),
              mod=P("synthesizer", "mod"))
    icp = (s.get("Icp_mA") or P("synthesizer", "charge_pump_current_mA")) * 1e-3
    kvco = (s.get("Kvco_MHz_per_V") or P("synthesizer", "kvco_MHz_per_V")) * 1e6
    comp = load_components(res)
    m = lf.loop_metrics(comp, icp, kvco, fp.N)
    rep = res.get("reported_after_rounding", {})
    bw_rep = rep.get("loop_bandwidth_kHz")
    pm_rep = rep.get("phase_margin_deg")
    gates = {}
    if bw_rep is not None:
        gates["bw_within_10pct"] = abs(m["crossover_Hz"] / (bw_rep * 1e3) - 1) <= BW_TOL
    if pm_rep is not None:
        gates["pm_within_3deg"] = abs(m["phase_margin_deg"] - pm_rep) <= PM_TOL_DEG
    mc = lf.monte_carlo(comp, icp, kvco, fp.N, runs=mc_runs)
    gates["mc_pm_min_ge_45deg"] = mc["pm_min_deg"] >= PM_MC_MIN_DEG
    ratio = {k: comp[k] / CROSSCHECK[k] for k in comp}
    offs = {"fractional_800kHz_at_VCO": fp.f_pfd_Hz / fp.MOD,
            "integer_boundary_2.4MHz_at_VCO": 2.4e6, "reference_16MHz": fp.f_pfd_Hz}
    return {
        "status": "SIMULATED (ADIsimPLL V5.90) + independent CALCULATED check",
        "inputs_used": {"Icp_A": icp, "Kvco_Hz_per_V": kvco, "N": fp.N, "f_pfd_Hz": fp.f_pfd_Hz},
        "adisimpll_components": comp,
        "adisimpll_reported": {"bw_kHz": bw_rep, "pm_deg": pm_rep},
        "independent_recompute": {"bw_kHz": m["crossover_Hz"] / 1e3, "pm_deg": m["phase_margin_deg"],
                                  "closed_loop_3dB_kHz": m["closed_loop_3dB_Hz"] / 1e3,
                                  "peaking_dB": m["peaking_dB"]},
        "ratio_to_crosscheck_values": ratio,
        "open_loop_gain_at_offsets_dB": {k: lf.spur_attenuation_dB(comp, icp, kvco, fp.N, v) for k, v in offs.items()},
        "monte_carlo": mc,
        "gates": gates,
        "all_gates_pass": all(gates.values()) and len(gates) == 3,
        "remaining_for_fabrication": ["Exact MPNs confirmed on ES", "Epson TCXO phase noise entered (else ASSUMED)",
                                      "Low-voltage-coefficient dielectric for C2"],
    }


def main(argv: list[str]) -> int:
    path = Path(argv[1]) if len(argv) > 1 else HERE / "adisimpll_result.json"
    if not path.exists():
        print(f"BLOCKED: {path} not found - run ADIsimPLL per simulation/pll/ADIsimPLL_entry_sheet.md "
              f"and fill in a copy of adisimpll_result_TEMPLATE.json")
        return 2
    res = json.loads(path.read_text(encoding="utf-8"))
    out = compare(res)
    (HERE / "comparison.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    r, i = out["adisimpll_reported"], out["independent_recompute"]
    print(f"ADIsimPLL: BW {r['bw_kHz']} kHz, PM {r['pm_deg']} deg | independent: BW {i['bw_kHz']:.2f} kHz, "
          f"PM {i['pm_deg']:.1f} deg")
    print("Ratio to cross-check:", {k: round(v, 2) for k, v in out["ratio_to_crosscheck_values"].items()})
    print(f"Monte Carlo PM min {out['monte_carlo']['pm_min_deg']:.1f} deg; gates {out['gates']}")
    print("ALL GATES PASS" if out["all_gates_pass"] else "GATE FAILURE / INCOMPLETE - see comparison.json")
    return 0 if out["all_gates_pass"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
