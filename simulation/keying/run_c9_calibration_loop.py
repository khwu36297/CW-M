"""C9 model-spread / calibration-loop study (ECR-018): is the envelope-LUT method robust to the switch model?

For each switch model (TT4n = design model, TI, PY; see run_c8_c9_envelope.py) this script
  1. derives the steady-state |S21|(code) curve exactly as a measured calibration would give it,
  2. pre-distorts a 34-tick LUT from that curve (firmware/tools/envelope_calibration.py, the same code that
     gen_headers uses for the MEASURED file),
  3. evaluates the LUT through the PWM -> driver transient (ngspice, tmax and tmax/2) against ALL models.
Diagonal = "calibrated on the switch that is fitted" (what TP-1A calibration achieves); off-diagonal = a LUT
used on a switch it was not calibrated for (what happens without RK-23 calibration).

Run:  py simulation/keying/run_c9_calibration_loop.py   (~10 min, ngspice runs sequential)
Writes simulation/keying/results/c9_calibration_loop.json. Exit 0 = ran; status in JSON.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "firmware" / "tools"))
import derive_sim_switch_curve as dc  # noqa: E402
import envelope_calibration as ec  # noqa: E402
import run_c8_c9_envelope as c9  # noqa: E402

MODELS = ("TT4n", "TI", "PY")
N_TICKS = 34


def main() -> int:
    out = {"status": "SIMULATED (ngspice-47 + Python); model-spread study, NOT MEASURED", "ramp_ticks": N_TICKS,
           "criteria": c9.CRIT, "luts": {}, "matrix": {}}
    for cal in MODELS:
        rows = [(c, round(s, 2)) for c, s in dc.curve_rows(cal)]   # same 0.01 dB rounding as the CSV file
        lut = ec.predistorted_table(N_TICKS, rows)
        out["luts"][cal] = lut
        r = c9.evaluate(lut, f"calloop_{cal}", plot=False)
        out["matrix"][cal] = {"convergence": {"max_dV_CTL_mV": r["convergence"]["max_dV_CTL_mV"],
                                              "converged": r["convergence"]["converged"]},
                              "on_model": {m: {"rise_10_90_ms": d["edges"]["rise_10_90_ms"],
                                               "fall_90_10_ms": d["edges"]["fall_90_10_ms"],
                                               "timing_error_pct": d["edges"]["timing_error_rel_dot"] * 100,
                                               "obw99_worst_Hz": d["spectrum"]["obw99_worst_Hz"],
                                               "pass_all": all(d["pass"].values())}
                                           for m, d in r["models"].items()}}
        for m, d in out["matrix"][cal]["on_model"].items():
            print(f"LUT from {cal:4s} on {m:4s}: rise {d['rise_10_90_ms']:.2f} fall {d['fall_90_10_ms']:.2f} ms, "
                  f"timing {d['timing_error_pct']:+.2f} %, OBW99 {d['obw99_worst_Hz']:.0f} Hz, pass {d['pass_all']}")
    diag = [out["matrix"][m]["on_model"][m]["pass_all"] for m in MODELS]
    out["calibrated_diagonal_all_pass"] = all(diag)
    out["all_converged"] = all(out["matrix"][m]["convergence"]["converged"] for m in MODELS)
    out["uncalibrated_off_diagonal_failures"] = sum(not out["matrix"][c]["on_model"][m]["pass_all"]
                                                    for c in MODELS for m in MODELS if c != m)
    fn = c9.RES / "c9_calibration_loop.json"
    fn.write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
    print(f"diagonal (calibrated) all pass: {out['calibrated_diagonal_all_pass']}; converged: {out['all_converged']}")
    print(f"wrote {fn.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
