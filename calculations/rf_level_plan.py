"""Preliminary RF level plan and PA-necessity screen (R-06).

Chain: ADF4351 RFOUT -> BPF -> RF switch -> [PA?] -> LPF -> [fixed pad] -> antenna port.
All losses are ASSUMED allowances from design_parameters.json until filters/switch
are simulated and measured. ADF4351 output power setting is a programmable nominal;
its unit-to-unit/temperature tolerance is an ASSUMED allowance until confirmed.

Policy: the antenna-port power must NEVER exceed +10 dBm in the worst case
(max source + min loss + max PA gain). A design setpoint below the limit is used.

Run:  py calculations/rf_level_plan.py
"""
from __future__ import annotations

import json

from params import P, ensure_output_dir, revision


def chain_loss_dB() -> float:
    a = "rf_chain_assumptions"
    return sum(P(a, k) for k in ("bpf_il_dB", "switch_il_dB", "lpf_il_dB", "interconnect_il_dB"))


def level_plan(src_nominal_dBm: float, src_tol_dB: float, loss_dB: float, loss_tol_dB: float,
               target_dBm: float, limit_dBm: float) -> dict:
    if src_tol_dB < 0 or loss_tol_dB < 0 or loss_dB < 0:
        raise ValueError("tolerances and losses must be >= 0")
    nominal_no_pa = src_nominal_dBm - loss_dB
    gain_needed = target_dBm - nominal_no_pa
    worst_max_no_pa = src_nominal_dBm + src_tol_dB - max(0.0, loss_dB - loss_tol_dB)
    res = {
        "source_nominal_dBm": src_nominal_dBm,
        "chain_loss_nominal_dB": loss_dB,
        "antenna_port_no_PA_nominal_dBm": nominal_no_pa,
        "antenna_port_no_PA_min_dBm": nominal_no_pa - src_tol_dB - loss_tol_dB,
        "antenna_port_no_PA_max_dBm": worst_max_no_pa,
        "target_dBm": target_dBm,
        "net_gain_needed_for_target_dB": gain_needed,
        "pa_needed_to_reach_target": gain_needed > 0,
    }
    if gain_needed > 0:
        # A PA of gain G with a fixed pad of A dB after it: choose G-A = gain_needed.
        # Max-power guard: worst-case output with +PA gain tolerance must be <= limit.
        pa_gain_tol = 2.0  # ASSUMED +/- dB small-signal gain spread (device/temperature)
        worst = worst_max_no_pa + gain_needed + pa_gain_tol
        res.update(pa_gain_tolerance_ASSUMED_dB=pa_gain_tol,
                   antenna_port_with_PA_worst_max_dBm=worst,
                   worst_case_within_limit=worst <= limit_dBm,
                   headroom_to_limit_dB=limit_dBm - worst)
    else:
        res.update(worst_case_within_limit=worst_max_no_pa <= limit_dBm)
    return res


def main() -> dict:
    a = "rf_chain_assumptions"
    lim = P("carrier", "max_antenna_port_power_dBm")
    tgt = P(a, "antenna_port_target_dBm")
    loss = chain_loss_dB()
    cases = {}
    for setting in (-4, -1, 2, 5):
        cases[f"ADF4351 setting {setting:+d} dBm"] = level_plan(
            setting, P(a, "adf4351_output_tolerance_dB"), loss, 1.0, tgt, lim)
    result = {"status": "CALCULATED with ASSUMED losses/tolerances - PA decision OPEN",
              "parameter_revision": revision(), "limit_dBm": lim, "target_dBm": tgt,
              "cases": cases,
              "interpretation": ("Without a PA the antenna-port power is roughly source minus ~5.5 dB of "
                                 "assumed chain loss. Whether that is acceptable depends on the 500 m link "
                                 "budget (Appendix C TBS) and on the TA's view of the PA rubric item.")}
    out = ensure_output_dir() / "rf_level_plan.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    for k, v in cases.items():
        extra = (f", PA net gain {v['net_gain_needed_for_target_dB']:.1f} dB, worst-case "
                 f"{v.get('antenna_port_with_PA_worst_max_dBm', v['antenna_port_no_PA_max_dBm']):.1f} dBm")
        print(f"{k}: no-PA nominal {v['antenna_port_no_PA_nominal_dBm']:.1f} dBm "
              f"(min {v['antenna_port_no_PA_min_dBm']:.1f}, max {v['antenna_port_no_PA_max_dBm']:.1f})" + extra)
    print(f"Wrote {out}")
    return result


if __name__ == "__main__":
    main()
