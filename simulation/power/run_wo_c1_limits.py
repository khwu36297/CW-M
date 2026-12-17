"""WO-C1 follow-up (owner Messages 23/24): convergence, strict lead-resistance limit R*(Vset) and the practical TP-0
key-down terminal-voltage criterion, before G6-B4 is recorded.

1. Convergence of the boost-enable surge minimum (the fast event): fine runs at 1 and 0.5 us max step
   (`run_wo_c1_uvlo.surge_min`). Pass: change < 5 mV at every allowed corner (3.8/4.0/4.2 V x 0.1/0.2 ohm) and at the
   0.3 ohm reference. (Earlier 5-20 us runs were not converged: lead L x C_BIN rings with a ~15 us period.)
2. R*(Vset): largest lead-loop resistance (no PTC) whose fine-step surge minimum stays >= V_RTH(max) 3.126 V
   (strict: the LP3470 t_PD filter is not credited). Linear interpolation between sweep points 0.1 ohm apart.
3. TP-0 criterion (Message 24 item 1): key-down terminal voltage at J_BENCH1 >= V_min_board(Vset)
   = Vset - I_kd(Vset) x R*(Vset) / 1.5 (margin factor 1.5), rounded UP to 0.01 V; Vset = the supply setting measured
   at J_BENCH1 with the board idle (boost running, key up). The smallest allowed drop is also given as one rule.
Run:  py simulation/power/run_wo_c1_limits.py -> simulation/power/results/wo_c1_limits.json (exit 0 PASS / 1 FAIL)
Status: SIMULATED (models of run_wo_c1_uvlo.py). NOT MEASURED.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_wo_c1_uvlo as c1  # noqa: E402

MARGIN = 1.5
SWEEP = (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0)


def i_keydown(vset: float, rl: float) -> float:
    src = f"VSUP src 0 PWL(0 0 10m 0 10.05m {vset} 2 {vset})"
    m = "meas tran iin_kd avg i(VSUP) from=0.508 to=0.555\nmeas tran vterm_kd min v(jin) from=0.5 to=0.62"
    r = c1.ovp.ngspice(c1.build(src, rl, 0.0, 0.62, 20e-6, m, step=10e-6), "ikd")
    return abs(r["iin_kd"]), r["vterm_kd"]


def main() -> int:
    conv = []
    for v, rl in [(3.8, 0.1), (3.8, 0.2), (4.0, 0.1), (4.0, 0.2), (4.2, 0.1), (4.2, 0.2), (3.8, 0.3)]:
        a, b = c1.surge_min(v, rl, 0.0, 1e-6), c1.surge_min(v, rl, 0.0, 0.5e-6)
        conv.append({"Vset": v, "Rlead": rl, "vmin_1us": a, "vmin_0p5us": b, "delta_mV": (b - a) * 1e3})
    conv_ok = all(abs(x["delta_mV"]) < 5.0 for x in conv)

    limits = {}
    for v in c1.SETPOINTS:
        pts = []
        for rl in SWEEP:
            pts.append((rl, c1.surge_min(v, rl, 0.0)))
            if pts[-1][1] < c1.VRTH:
                break
        (r0, v0), (r1, v1) = pts[-2], pts[-1]
        rstar = r0 + (v0 - c1.VRTH) * (r1 - r0) / (v0 - v1) if v1 < c1.VRTH else None
        ikd, vterm = i_keydown(v, 0.2)
        limits[f"{v}"] = {"surge_min_by_R": pts, "R_star_ohm": rstar, "i_keydown_A": ikd,
                          "vterm_keydown_at_0.2ohm_V": vterm}
    vmin_board = {v: math.ceil((float(v) - l["i_keydown_A"] * l["R_star_ohm"] / MARGIN) * 100) / 100 for v, l in limits.items()}
    dv = {v: round(float(v) - vmin_board[v], 3) for v in limits}
    implied = {v: (float(v) - vmin_board[v]) / limits[v]["i_keydown_A"] for v in limits}
    checks = {"surge_convergence_lt_5mV": conv_ok,
              "allowed_leads_0.2_below_Rstar": all(l["R_star_ohm"] > 0.2 for l in limits.values()),
              "criterion_keeps_R_below_Rstar_over_margin": all(implied[v] <= limits[v]["R_star_ohm"] / MARGIN + 1e-6 for v in limits)}
    out = {"status": "SIMULATED (models of run_wo_c1_uvlo.py, fine-step surge window); NOT MEASURED",
           "convergence": conv, "lead_limits": limits, "margin_factor": MARGIN, "V_min_board_keydown_V": vmin_board,
           "max_keydown_drop_V": dv, "setpoint_independent_drop_rule_V": min(dv.values()),
           "implied_max_loop_ohm_at_setpoint": implied,
           "margin_factor_of_0.2ohm_reference": {v: l["R_star_ohm"] / 0.2 for v, l in limits.items()},
           "note": "The 0.2 ohm loop is a reference only (margin factor 1.42 at 3.8 V); the 1.5 margin is enforced by the "
                   "primary TP-0 key-down terminal-voltage criterion V_min_board.",
           "checks": checks, "PASS": all(checks.values())}
    c1.ps.RES.mkdir(exist_ok=True)
    (c1.ps.RES / "wo_c1_limits.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    for x in conv:
        print(f"conv {x['Vset']} V R {x['Rlead']}: {x['vmin_1us']:.4f} / {x['vmin_0p5us']:.4f} V (d {x['delta_mV']:.2f} mV)")
    for v, l in limits.items():
        print(f"Vset {v}: R* {l['R_star_ohm']:.3f} ohm, I_kd {l['i_keydown_A']:.3f} A, V_min_board {vmin_board[v]:.2f} V "
              f"(max drop {dv[v]:.3f} V, implied R {implied[v]:.3f} ohm)")
    print("CHECKS", checks, "PASS" if out["PASS"] else "FAIL")
    return 0 if out["PASS"] else 1


if __name__ == "__main__":
    sys.exit(main())
