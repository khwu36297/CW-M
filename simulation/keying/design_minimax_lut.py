"""Minimax design of the DEFAULT (uncalibrated) envelope LUT across the three switch models (ECR-018 follow-up, ECR-020).

Problem: the ECR-018 LUT was pre-distorted from ONE switch model (TT4n) and fails on the other two (PY: 3.8 ms,
+5.6 %; TI: 3.0 ms, -7.0 %). Until the RK-23 hardware calibration exists, the firmware should carry the LUT whose
WORST case over the plausible switch models is best:

    J(LUT) = max over m in {TT4n, TI, PY} of max( |rise_m - 5.0| / 0.5 , |fall_m - 5.0| / 0.5 , |timing_m| / 1 % )

J <= 1 means every model meets DR-014 (rise/fall 4.5-5.5 ms, timing +/-1 %).

Method (two stages, both reproducible with this one command):
  1. SURROGATE (fast, used only for the search; agrees with ngspice within 0.03 ms / 0.04 % on the archived
     calibration-loop LUTs, recorded in the output): Wiener model of the envelope driver
       per-tick PWM average  ->  exact linear R1/C1/Ra/C2/Rb/Rc network (state space, unloaded, normalised to its
       DC gain)  ->  static map v_avg -> (I_D1, I_D4, I_shunt) from the ngspice DC sweep of the full driver
       (derive_sim_switch_curve.dc_sweep, MMBT2222A + 1N4148 strings, KEY_GATE high)  ->  |S21| per model
       (run_c8_c9_envelope.amplitudes: PY Python attenuator, TT4n / TI SPICE .ac curves).
     CHOSEN: free-form monotone LUT, code(tau) = PCHIP through K knots, scipy differential_evolution (fixed seeds,
     multi-start) per ramp length in N_OPTIONS, rounded and polished +/-1 per tick; lowest J wins.
     Reference (not used): the smooth family (raised cosine pre-distorted against a geometric blend of the three
     model curves): its 50 % points differ per model, so its worst case is far worse (recorded in the output).
  2. VERIFICATION (authoritative): run_c8_c9_envelope.evaluate() - the full ngspice transient with the real AVR
     PWM edges and the D_KG1 clamp at tmax and tmax/2 (time-step convergence) for all three models. Only the
     ngspice figures are reported as results; the surrogate's agreement with ngspice is recorded as a check.

Run:  py simulation/keying/design_minimax_lut.py [--check]
Writes firmware/calibration/envelope_lut_minimax_SIMULATED.json (the LUT gen_headers uses when no MEASURED
calibration exists). --check re-runs stage 1 and compares the LUT with the committed file (exit 1 if stale).
Stage 2 is run by run_c8_c9_envelope.py on the firmware table (regression step sim_c8_c9_envelope).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.linalg import expm
from scipy.optimize import differential_evolution
from scipy.signal import lfilter, ss2tf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import derive_sim_switch_curve as dc  # noqa: E402
import run_c8_c9_envelope as c9  # noqa: E402

OUT = ROOT / "firmware" / "calibration" / "envelope_lut_minimax_SIMULATED.json"
MODELS = ("TT4n", "TI", "PY")
N_OPTIONS = (36, 40, 44)            # ramp ticks (9 / 10 / 11 ms total)
SEEDS = (20261217, 1, 2)            # multi-start: the landscape is non-smooth (max of crossing times)
K_KNOTS = 9
SEED = 20261217
SUB = 16                            # surrogate samples per 0.25 ms tick (15.6 us ~ one PWM period)
RISE_NOM, RISE_TOL, TIMING_TOL = 5.0, 0.5, 0.01
# No smoothness constraint: a static per-tick step proxy (tried: <= 0.08 of full) forces J from 1.3 to 3.6-5.2,
# because matching all three models' 50 % points needs a steep middle section. The driver RC-RC (tau ~0.7 ms)
# smooths those steps; the spectrum is checked where it matters, by C9 in ngspice (OBW99 <= 5 kHz).


# ----------------------------------------------------------------------------- surrogate
class Surrogate:
    def __init__(self):
        s = dc.dc_sweep()
        v = np.asarray(s["v"])
        dr = {k: np.asarray(s[k]) for k in ("i_d1", "i_d4", "i_sh")}
        amps = c9.amplitudes(dr)
        self.v = v
        self.amp = {}
        for m in MODELS:
            a = np.abs(amps[m])
            self.amp[m] = a / a[-1]                      # normalised to the fully-on (v = 5 V) value
        d = c9.rsw.DRV
        R1, C1, Ra, C2, Rb, Rc = (float(d[k]) for k in ("R1", "C1", "Ra", "C2", "Rb", "Rc"))
        # states x = [v_n1, v_ctl]; inputs u = [v_pwm, V5]
        A = np.array([[-(1 / R1 + 1 / Ra) / C1, 1 / (Ra * C1)],
                      [1 / (Ra * C2), -(1 / Ra + 1 / Rb + 1 / Rc) / C2]])
        B = np.array([[1 / (R1 * C1), 0.0], [0.0, 1 / (Rb * C2)]])
        dt = c9.TICK / SUB
        M = expm(np.block([[A, B], [np.zeros((2, 4))]]) * dt)
        Ad, Bd, self.dt = M[:2, :2], M[:2, 2:], dt
        xs = -np.linalg.solve(A, B)                     # DC: x = xs @ u
        self.g_pwm, self.off = xs[1, 0], xs[1, 1] * float(d["V5"])
        self.V5 = float(d["V5"])
        # deviation from the u_pwm = 0 equilibrium is LTI in u_pwm: z[k+1] = Ad z + Bd[:,0] u, v_ctl = off + z[1]
        self.b, self.a = ss2tf(Ad, Bd[:, :1], np.array([[0.0, 1.0]]), np.zeros((1, 1)))
        self.b = self.b[0]

    def v_eff(self, code_ticks: np.ndarray) -> np.ndarray:
        """Unloaded network output mapped back to an equivalent DC PWM-average voltage (Wiener input)."""
        c = np.asarray(code_ticks, float)
        u = np.where(c <= 0, 0.0, np.where(c >= 255, self.V5, self.V5 * (c + 1) / 256))
        u = np.repeat(u, SUB)
        z = lfilter(self.b, self.a, u)                   # ZOH-exact discrete network, starts at equilibrium
        return z / self.g_pwm

    def metrics(self, lut) -> dict:
        code, _gate = c9.dot_codes([float(x) for x in lut])
        ve = self.v_eff(code)
        t = np.arange(len(ve)) * self.dt            # y[k] = network state at k*dt (strictly proper)
        out = {}
        for m in MODELS:
            a = np.interp(ve, self.v, self.amp[m])
            e = c9.rs.edge_metrics(t, a, [(c9.T1, c9.T2)], 1 / self.dt)
            out[m] = {"rise_10_90_ms": e["rise_10_90_ms"], "fall_90_10_ms": e["fall_90_10_ms"],
                      "timing_error_pct": e["element_length_error_ms"] / (c9.UNIT * 1e3) * 100}
        return out


def cost(met: dict) -> float:
    """Objective J (the owner's minimax): worst normalised rise/fall/timing deviation over the models."""
    return max(max(abs(d["rise_10_90_ms"] - RISE_NOM) / RISE_TOL, abs(d["fall_90_10_ms"] - RISE_NOM) / RISE_TOL,
                   abs(d["timing_error_pct"]) / (TIMING_TOL * 100)) for d in met.values())


def jump(sur: "Surrogate", lut) -> float:
    """Largest static amplitude step between consecutive ticks (0 -> lut[0] ... lut[-1] -> full) over the models."""
    c = np.concatenate([[0.0], np.asarray(lut, float), [255.0]])
    v = np.where(c <= 0, 0.0, np.where(c >= 255, sur.V5, sur.V5 * (c + 1) / 256))
    return max(float(np.max(np.abs(np.diff(np.interp(v, sur.v, sur.amp[m]))))) for m in MODELS)


def penalised(sur: "Surrogate", lut) -> float:
    return cost(sur.metrics(lut))


def lut_from_params(p: np.ndarray, n: int) -> np.ndarray:
    """p = [c_first, c_last, w_1..w_K-1]: knot codes = c_first + cumulative normalised increments (monotone)."""
    c0, c1 = p[0], max(p[1], p[0] + 1)
    w = np.abs(p[2:]) + 1e-6
    knots = c0 + (c1 - c0) * np.concatenate([[0.0], np.cumsum(w) / np.sum(w)])
    tau = np.linspace(0, 1, K_KNOTS)
    f = PchipInterpolator(tau, knots)
    return np.clip(f((np.arange(n) + 0.5) / n), 1, 254)


def design(sur: Surrogate, n: int, seed: int = SEED) -> tuple[list[int], float]:
    bounds = [(20, 180), (200, 254)] + [(0.0, 1.0)] * (K_KNOTS - 1)
    r = differential_evolution(lambda p: penalised(sur, lut_from_params(p, n)), bounds, seed=seed,
                               maxiter=200, popsize=15, tol=1e-8, polish=False, updating="deferred", workers=1)
    lut = [int(round(x)) for x in lut_from_params(r.x, n)]
    best = penalised(sur, lut)
    improved = True
    while improved:                                      # integer polish: +/-1 per tick, keep monotone
        improved = False
        for k in range(n):
            for d in (-1, 1):
                cand = lut.copy()
                cand[k] += d
                if not 1 <= cand[k] <= 254 or any(b < a for a, b in zip(cand, cand[1:])):
                    continue
                j = penalised(sur, cand)
                if j < best - 1e-9:
                    lut, best, improved = cand, j, True
    return lut, cost(sur.metrics(lut))


def static_amp(sur: "Surrogate", m: str, codes) -> np.ndarray:
    c = np.asarray(codes, float)
    v = np.where(c <= 0, 0.0, np.where(c >= 255, sur.V5, sur.V5 * (c + 1) / 256))
    return np.interp(v, sur.v, sur.amp[m])


def blend_lut(sur: "Surrogate", w: tuple[float, float, float], n: int) -> list[int]:
    """Smooth family: raised-cosine pre-distortion (envelope_calibration.predistorted_table, the same code as the
    calibrated path) against the geometric blend a_w(c) = prod_m a_m(c)^w_m of the three model curves."""
    sys.path.insert(0, str(ROOT / "firmware" / "tools"))
    import envelope_calibration as ec
    codes = np.arange(256)
    lg = sum(wi * np.log(np.maximum(static_amp(sur, m, codes), 1e-9)) for wi, m in zip(w, MODELS))
    rows = [(int(c), float(20 * lg[c] / math.log(10))) for c in codes]
    return ec.predistorted_table(n, rows)


def design_blend(sur: "Surrogate") -> dict:
    """Minimax over the blend weights (simplex grid, step 0.05) and the ramp length (even N, 34..48)."""
    best = None
    grid = [(a / 20, b / 20, (20 - a - b) / 20) for a in range(21) for b in range(21 - a)]
    for n in range(34, 49, 2):
        for w in grid:
            lut = blend_lut(sur, w, n)
            j = cost(sur.metrics(lut))
            if best is None or j < best["J_surrogate"] - 1e-12:
                best = {"lut": lut, "J_surrogate": j, "weights": dict(zip(MODELS, w)), "ramp_ticks": n}
    best["surrogate"] = sur.metrics(best["lut"])
    best["max_amplitude_step"] = jump(sur, best["lut"])
    return best


def run_design() -> dict:
    sur = Surrogate()
    blend = design_blend(sur)
    print(f"SMOOTH (blend) N={blend['ramp_ticks']} w={blend['weights']}: J={blend['J_surrogate']:.3f} step "
          f"{blend['max_amplitude_step']:.3f}  " + "  ".join(
              f"{m} {d['rise_10_90_ms']:.2f}/{d['fall_90_10_ms']:.2f} ms {d['timing_error_pct']:+.2f}%"
              for m, d in blend["surrogate"].items()))
    cands = {}
    for n in N_OPTIONS:
        for sd in SEEDS:
            lut, j = design(sur, n, sd)
            if n not in cands or j < cands[n]["J_surrogate"] - 1e-12:
                cands[n] = {"lut": lut, "J_surrogate": j, "seed": sd, "max_amplitude_step": jump(sur, lut),
                            "surrogate": sur.metrics(lut)}
        print(f"N={n}: J={j:.3f} step {cands[n]['max_amplitude_step']:.3f}  " + "  ".join(
            f"{m} {d['rise_10_90_ms']:.2f}/{d['fall_90_10_ms']:.2f} ms {d['timing_error_pct']:+.2f}%"
            for m, d in cands[n]["surrogate"].items()))
    jmin = min(c["J_surrogate"] for c in cands.values())
    n_best = min(n for n, c in cands.items() if c["J_surrogate"] <= jmin + 1e-12)
    # surrogate fidelity: the ECR-018 TT4n LUT, whose ngspice results are archived in c9_calibration_loop.json
    loop = json.loads((c9.RES / "c9_calibration_loop.json").read_text(encoding="utf-8"))
    fid = {}
    for cal in MODELS:
        s = sur.metrics(loop["luts"][cal])
        fid[cal] = {m: {"d_rise_ms": s[m]["rise_10_90_ms"] - loop["matrix"][cal]["on_model"][m]["rise_10_90_ms"],
                        "d_timing_pct": s[m]["timing_error_pct"] - loop["matrix"][cal]["on_model"][m]["timing_error_pct"]}
                    for m in MODELS}
    return {"status": "SIMULATED design (surrogate search); verify with run_c8_c9_envelope.py (ngspice). UNCALIBRATED: "
                      "RK-23 hardware calibration replaces this table.",
            "objective": "minimise max_m max(|rise-5|/0.5, |fall-5|/0.5, |timing|/1 %) over m in TT4n, TI, PY",
            "models": list(MODELS), "n_options": list(N_OPTIONS), "k_knots": K_KNOTS, "seed": SEED,
            "constraint": "none in the search; OBW99 <= 5 kHz verified by C9 (ngspice) on the chosen LUT",
            "family": "FREE-FORM monotone LUT: PCHIP through K knots, differential evolution (multi-start seeds "
                      "SEEDS) per ramp length, integer +/-1 polish; the lowest J over N_OPTIONS is chosen",
            "chosen_ramp_ticks": n_best, "lut": cands[n_best]["lut"], "J_surrogate": cands[n_best]["J_surrogate"],
            "max_amplitude_step": cands[n_best]["max_amplitude_step"], "surrogate_metrics": cands[n_best]["surrogate"],
            "candidates": {str(n): c for n, c in cands.items()},
            "smooth_family_reference": {
                "note": "raised cosine pre-distorted against a geometric blend of the three model curves (weights "
                        "simplex 0.05, N 34..48): smooth codes, but the 50 % points of the models then fall at "
                        "different times -> much worse worst case. NOT used.",
                **{k: blend[k] for k in ("J_surrogate", "weights", "ramp_ticks", "max_amplitude_step", "lut")}},
            "surrogate_fidelity_vs_ngspice": fid}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    res = run_design()
    if a.check:
        old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
        ok = old.get("lut") == res["lut"]
        print("envelope_lut_minimax_SIMULATED.json", "up to date" if ok else "STALE")
        return 0 if ok else 1
    OUT.write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    print(f"chosen N={res['chosen_ramp_ticks']} J={res['J_surrogate']:.3f} LUT={res['lut']}\n"
          f"smooth family J={res['smooth_family_reference']['J_surrogate']:.3f}\nwrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
