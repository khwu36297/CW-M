"""WO-C1 follow-up (owner Messages 23/24): lead-resistance limit, the practical TP-0 terminal-voltage criterion and
time-step convergence, before G6-B4 is recorded.

1. Convergence: the worst passing allowed case (3.8 V, 0.2 ohm leads, no PTC) and the 0.3 ohm reference case are run
   with max time step 20 / 10 / 5 us. Pass: the minimum VIN_SYS changes by < 5 mV when the step is halved
   (10 -> 5 us), and the cycling verdict does not change.
2. Lead-resistance limit R*(Vset): largest loop resistance (no PTC) without restart cycling at 3.8 / 4.0 / 4.2 V
   (sweep 0.2 ... 1.2 ohm, max step 10 us).
3. TP-0 criterion (owner Message 24 item 1): during key-down at full PA drive the voltage at the J_BENCH1 terminals
   (node "jin", board side of the leads) must be >= V_min_board. With I_kd the simulated key-down input current, a
   measured terminal voltage V_kd implies a loop resistance R = (Vset - V_kd) / I_kd. V_min_board is chosen so that
   R <= R*(Vset) / 1.5 (margin factor 1.5) at every allowed set-point:
       V_min_board = max over Vset of [Vset - I_kd(Vset) x R*(Vset) / 1.5], rounded up to 0.01 V.
Run:  py simulation/power/run_wo_c1_limits.py -> simulation/power/results/wo_c1_limits.json (exit 0 PASS / 1 FAIL)
Status: SIMULATED (same models as run_wo_c1_uvlo.py). NOT MEASURED.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_wo_c1_uvlo as c1  # noqa: E402

SWEEP = (0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0, 1.2)
MARGIN = 1.5
EXTRA = """
meas tran vterm_kd min v(jin) from=0.5 to=1.5
meas tran iin_kd avg i(VSUP) from=0.508 to=0.555"""


def run(vset: float, rl: float, maxstep: float) -> dict:
    src = f"VSUP src 0 PWL(0 0 10m 0 10.05m {vset} 2 {vset})"
    m = c1.MEAS.replace("VQOV", f"{0.9 * vset}").replace("TFROM", "0.25") + EXTRA
    r = c1.ovp.ngspice(c1.build(src, rl, 0.0, 1.5, maxstep, m, step=min(maxstep, 10e-6)), "c1lim")
    return {"Vset": vset, "Rlead": rl, "maxstep_us": maxstep * 1e6, "vin_sys_min_V": r.get("vmin_run"),
            "cycling": ("en_up2" in r) or ("en_dn1" in r), "vterm_keydown_min_V": r.get("vterm_kd"),
            "i_keydown_A": abs(r.get("iin_kd", float("nan")))}


def main() -> int:
    conv = [run(3.8, rl, ms) for rl in (0.2, 0.3) for ms in (20e-6, 10e-6, 5e-6)]

    def delta(rl):
        a = {x["maxstep_us"]: x for x in conv if x["Rlead"] == rl}
        return {"d_20_10_mV": (a[10.0]["vin_sys_min_V"] - a[20.0]["vin_sys_min_V"]) * 1e3,
                "d_10_5_mV": (a[5.0]["vin_sys_min_V"] - a[10.0]["vin_sys_min_V"]) * 1e3,
                "verdict_stable": len({x["cycling"] for x in a.values()}) == 1}
    conv_sum = {f"R{rl}": delta(rl) for rl in (0.2, 0.3)}
    conv_ok = all(abs(v["d_10_5_mV"]) < 5.0 and v["verdict_stable"] for v in conv_sum.values())

    limits = {}
    for vset in c1.SETPOINTS:
        rows = []
        for rl in SWEEP:
            r_ = run(vset, rl, 10e-6)
            rows.append(r_)
            if r_["cycling"]:
                break
        ok = [x for x in rows if not x["cycling"]]
        rstar = ok[-1]["Rlead"] if ok else None
        limits[f"{vset}"] = {"R_star_ohm": rstar, "first_cycling_ohm": rows[-1]["Rlead"] if rows[-1]["cycling"] else f"> {SWEEP[-1]}",
                             "i_keydown_A": ok[-1]["i_keydown_A"] if ok else None, "rows": rows}
    vmin = max(float(v) - lim["i_keydown_A"] * lim["R_star_ohm"] / MARGIN for v, lim in limits.items())
    vmin_board = math.ceil(vmin * 100) / 100
    # what the criterion means at each set-point: implied max loop resistance
    implied = {v: (float(v) - vmin_board) / lim["i_keydown_A"] for v, lim in limits.items()}
    checks = {"convergence_lt_5mV_and_stable": conv_ok,
              "allowed_setup_inside_limit": all(lim["R_star_ohm"] is not None and lim["R_star_ohm"] >= 0.2 for lim in limits.values()),
              "criterion_keeps_R_below_Rstar_over_margin": all(implied[v] <= limits[v]["R_star_ohm"] / MARGIN + 1e-9 for v in limits)}
    out = {"status": "SIMULATED (models of run_wo_c1_uvlo.py); NOT MEASURED", "convergence_runs": conv,
           "convergence": conv_sum, "lead_limits": limits, "margin_factor": MARGIN,
           "V_min_board_keydown_V": vmin_board, "implied_max_loop_ohm_at_setpoint": implied,
           "checks": checks, "PASS": all(checks.values())}
    c1.ps.RES.mkdir(exist_ok=True)
    (c1.ps.RES / "wo_c1_limits.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    for x in conv:
        print(f"conv 3.8 V R {x['Rlead']} step {x['maxstep_us']:.0f} us: VIN_SYS min {x['vin_sys_min_V']:.4f} V cycling {x['cycling']}")
    print("convergence", conv_sum)
    for v, lim in limits.items():
        print(f"Vset {v}: R* {lim['R_star_ohm']} ohm (first cycling {lim['first_cycling_ohm']}), I_kd {lim['i_keydown_A']:.3f} A")
    print(f"V_min_board (key-down, at J_BENCH1) = {vmin_board:.2f} V; implied max loop R: "
          + ", ".join(f"{v} V -> {r_:.2f} ohm" for v, r_ in implied.items()))
    print("CHECKS", checks, "PASS" if out["PASS"] else "FAIL")
    return 0 if out["PASS"] else 1


if __name__ == "__main__":
    sys.exit(main())
