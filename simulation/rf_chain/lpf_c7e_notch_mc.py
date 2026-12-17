"""LPF-C7E notch robustness (owner review after ECR-012, item 1).

Questions answered:
  * Are the Monte Carlo tolerances the ones of the exact part codes? Source: the dated ES listings
    (bom/es_stock_check_2026-12-16.md, reports/bpf_es_redesign.md tables, tools/es_lookup.py 2026-12-16); the vendor
    datasheets are not stored locally (research/datasheets/MANIFEST.md coverage gaps), so the letter decoding below is
    consistent with, not verified against, the vendor part-number tables:
      LQW18AN33NJ10D  33 nH +-5 % ("J")      LQW18AN56NG00D  56 nH +-2 % ("G")
      CC0603CRNPO9BN9R0  9.0 pF +-0.25 pF (Yageo CC tolerance letter "C")
      0603N270J500CT / 0603N330J500CT (Walsin)  27 / 33 pF +-5 % ("J")
  * Pad-to-pad / layout stray capacitance in PARALLEL with the 9.0 pF tank capacitor (not modelled before: the
    earlier model put pad C only from each node to ground). Range +0 ... +0.5 pF (owner: +0.2 ... +0.5 pF). It has no
    ESL (distributed fringe), so it pulls the notch down.
  * Notch frequency spread and the minimum 2f0 rejection with these corners; H2 at J_ANT against -46 dBc.

Method (same element models as lpf_elliptic_design.py / run_rf_chain.py): Murata S2P for the inductors (Z scaled by
1 + dL), capacitors C + ESR + ESL, ground-return L and node pad C on the shunt parts. Notch = frequency of min |S21|
on a 0.05 MHz grid 230 ... 360 MHz.
  A. Deterministic corners: stray {0, 0.2, 0.5} pF x L_t {-5, 0, +5} % x C_t {-0.25, 0, +0.25} pF x the 9 parasitic
     corners x the other parts {all low, nominal, all high} (L56 +-2 %, C +-5 %).
  B. Monte Carlo, all tolerances uniform over their full code range, parasitics uniform, stray uniform 0 ... 0.5 pF.
  C. Monte Carlo with the stray fixed at +0.5 pF and the parasitics at the corner that is worst for 2f0 rejection.
H2 at J_ANT = H2 at the LPF input (chain simulation, results/rf_chain_sim.json: stage-1 ceiling value + 60 dB)
              - min(rejection, 60 dB credible ceiling). Pass: <= -46 dBc (unchanged).

Run:  py simulation/rf_chain/lpf_c7e_notch_mc.py     -> results/lpf_c7e_notch_mc.json  (exit 0 PASS, 1 FAIL)
Status: CALCULATED on vendor S2P + ASSUMED parasitics (no layout yet). NOT MEASURED.
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lpf_elliptic_design as ed  # noqa: E402
import run_rf_chain as rc  # noqa: E402

LIMIT_dBc = -46.0
STRAY_pF = (0.0, 0.2, 0.5)
N_MC = 5000
N_MC_WC = 3000
SEED = 20261217
DESIGN = {"pos": 1, "Lt": "L33", "ct": [9.0], "cs": [27.0, 33.0, 33.0, 27.0]}   # LPF-C7E (ECR-012)
TOL = {"L56": 0.02, "L33": ed.L_PARTS["L33"]["tol"], "Ct_abs_pF": 0.25, "Cs_rel": 0.05}

FN = np.arange(230e6, 360e6 + 1, 0.05e6)                 # notch search grid
FE = np.concatenate([np.array(rc.HARM), FN])             # f0..5f0 then the grid
ZL = {k: rc.z_interp(*rc.s2p_z(p["s2p"]), FE) for k, p in ed.L_PARTS.items() if k in ("L33", "L56")}


def evaluate(dl_t=0.0, dct=0.0, stray=0.0, dl_o=(0.0, 0.0), dcs=(0.0, 0.0, 0.0, 0.0), cv=None, lv=None):
    cv = cv or rc.CAP["nom"]
    lv = lv or rc.LAYOUT["nom"]
    w = 2 * np.pi * FE
    zt = ZL["L33"] * (1 + dl_t)
    ct = (DESIGN["ct"][0] + dct) * 1e-12
    yt = 1 / zt + 1 / (1j * w * cv["esl"] + 1 / (1j * w * ct)) + 1j * w * stray * 1e-12
    zser = [ZL["L56"] * (1 + dl_o[0]), 1 / yt, ZL["L56"] * (1 + dl_o[1])]
    cs = [c * (1 + d) * 1e-12 for c, d in zip(DESIGN["cs"], dcs)]
    s21, s11 = ed.ladder(FE, zser, cs, cv["esr"], cv["esl"], lv["lg"], lv["cpad"])
    a = np.abs(s21)
    k = 5 + int(np.argmin(a[5:]))
    return {"notch_MHz": float(FE[k] / 1e6), "rej_2f0_dB": float(20 * np.log10(a[0] / a[1])),
            "rej_H3_H5_dB": [float(20 * np.log10(a[0] / a[i])) for i in (2, 3, 4)],
            "IL_f0_dB": float(-20 * np.log10(a[0])), "RL_f0_dB": float(-20 * np.log10(abs(s11[0])))}


def h2_lpf_in_dBc() -> float:
    d = json.loads((HERE / "results" / "rf_chain_sim.json").read_text())
    assert d["lpf_variant"] == "C7E"
    return d["stage1"]["worst_by_harmonic_with_60dB_LPF_ceiling_dBc"]["H2"] + rc.CEIL_dB


def stats(x):
    x = np.asarray(x)
    return {"min": float(x.min()), "p1": float(np.percentile(x, 1)), "p5": float(np.percentile(x, 5)),
            "median": float(np.median(x)), "p99": float(np.percentile(x, 99)), "max": float(x.max())}


def main() -> int:
    h2in = h2_lpf_in_dBc()
    req = h2in - LIMIT_dBc                     # rejection needed for H2 <= -46 dBc at J_ANT
    nom = evaluate()

    # A. deterministic corners
    corners = list(itertools.product(rc.CAP.items(), rc.LAYOUT.items()))
    rowsA = []
    for s, sl, sc, (ck, cv), (lk, lv), o in itertools.product(STRAY_pF, (-1, 0, 1), (-1, 0, 1), rc.CAP.items(),
                                                              rc.LAYOUT.items(), (-1, 0, 1)):
        r = evaluate(sl * TOL["L33"], sc * TOL["Ct_abs_pF"], s, (o * TOL["L56"],) * 2, (o * TOL["Cs_rel"],) * 4, cv, lv)
        rowsA.append({"stray_pF": s, "Lt": sl, "Ct": sc, "cap": ck, "layout": lk, "others": o, **r})
    byS = {}
    for s in STRAY_pF:
        rr = [r for r in rowsA if r["stray_pF"] == s]
        byS[f"{s:.1f}"] = {"notch_MHz_min": min(r["notch_MHz"] for r in rr), "notch_MHz_max": max(r["notch_MHz"] for r in rr),
                           "rej_2f0_min_dB": min(r["rej_2f0_dB"] for r in rr),
                           "IL_f0_max_dB": max(r["IL_f0_dB"] for r in rr)}
    worstA = min(rowsA, key=lambda r: r["rej_2f0_dB"])
    nominal_stray = {f"{s:.1f}": evaluate(stray=s) for s in STRAY_pF}

    # B / C. Monte Carlo
    rng = np.random.default_rng(SEED)
    u = lambda: rng.uniform(-1, 1)  # noqa: E731

    def draw(stray=None, cv=None, lv=None):
        if cv is None:
            cv = dict(esr=rng.uniform(0.1, 0.6), esl=rng.uniform(0.4e-9, 1.0e-9))
            lv = dict(lg=rng.uniform(0.3e-9, 1.0e-9), cpad=rng.uniform(0.1e-12, 0.3e-12))
        s = rng.uniform(0.0, 0.5) if stray is None else stray
        return evaluate(u() * TOL["L33"], u() * TOL["Ct_abs_pF"], s, (u() * TOL["L56"], u() * TOL["L56"]),
                        tuple(u() * TOL["Cs_rel"] for _ in range(4)), cv, lv)

    mcB = [draw() for _ in range(N_MC)]
    wc = min(corners, key=lambda c: evaluate(stray=0.5, cv=c[0][1], lv=c[1][1])["rej_2f0_dB"])
    mcC = [draw(0.5, wc[0][1], wc[1][1]) for _ in range(N_MC_WC)]

    def mc_summary(mc):
        rej = np.array([r["rej_2f0_dB"] for r in mc])
        return {"runs": len(mc), "notch_MHz": stats([r["notch_MHz"] for r in mc]), "rej_2f0_dB": stats(rej),
                "rej_H3_H5_min_dB": [float(min(r["rej_H3_H5_dB"][i] for r in mc)) for i in range(3)],
                "IL_f0_dB": stats([r["IL_f0_dB"] for r in mc]), "RL_f0_dB": stats([r["RL_f0_dB"] for r in mc]),
                "yield_rej_ge_required": float(np.mean(rej >= req)),
                "worst_H2_J_ANT_dBc": float(h2in - min(rej.min(), rc.CEIL_dB))}

    B, C = mc_summary(mcB), mc_summary(mcC)
    worst_rej = min(worstA["rej_2f0_dB"], B["rej_2f0_dB"]["min"], C["rej_2f0_dB"]["min"])
    h2_worst = h2in - min(worst_rej, rc.CEIL_dB)
    ok = bool(h2_worst <= LIMIT_dBc and B["yield_rej_ge_required"] >= 0.95 and C["yield_rej_ge_required"] >= 0.95)
    out = {
        "status": "CALCULATED (Murata S2P inductors, ASSUMED capacitor/layout parasitics incl. stray across the tank); "
                  "NOT MEASURED",
        "design": DESIGN, "tolerances_from_part_codes": {
            "LQW18AN33NJ10D": "J = +-5 %", "LQW18AN56NG00D": "G = +-2 %",
            "CC0603CRNPO9BN9R0": "C = +-0.25 pF (Yageo CC series tolerance letter)",
            "source": "ES listings 2026-12-16 (bom/es_stock_check_2026-12-16.md, reports/bpf_es_redesign.md); vendor datasheets not stored",
            "0603N270J500CT / 0603N330J500CT": "J = +-5 %", "used": TOL},
        "stray_across_tank_pF": {"corners": STRAY_pF, "MC_range": [0.0, 0.5]},
        "H2_at_LPF_input_dBc": h2in, "required_rej_2f0_dB": req, "limit_dBc": LIMIT_dBc,
        "nominal": nom, "nominal_vs_stray": nominal_stray,
        "A_corners": {"count": len(rowsA), "by_stray": byS, "worst": worstA},
        "B_MC_all_random": B,
        "C_MC_stray0.5_at_worst_parasitic_corner": {"corner": {"cap": wc[0][0], "layout": wc[1][0]}, **C},
        "worst_rej_2f0_dB": worst_rej, "worst_H2_J_ANT_dBc": h2_worst,
        "margin_dB": LIMIT_dBc - h2_worst, "PASS": ok,
    }
    (HERE / "results" / "lpf_c7e_notch_mc.json").write_text(json.dumps(out, indent=1))
    print(f"H2 at LPF input {h2in:.1f} dBc -> required 2f0 rejection {req:.1f} dB")
    print(f"nominal notch {nom['notch_MHz']:.2f} MHz, rej2f0 {nom['rej_2f0_dB']:.1f} dB")
    for s, v in byS.items():
        print(f"stray {s} pF corners: notch {v['notch_MHz_min']:.1f}..{v['notch_MHz_max']:.1f} MHz, "
              f"rej2f0 min {v['rej_2f0_min_dB']:.1f} dB, IL max {v['IL_f0_max_dB']:.2f} dB")
    for name, m in (("MC random", B), ("MC stray 0.5 @ worst corner", C)):
        print(f"{name}: notch {m['notch_MHz']['min']:.1f}..{m['notch_MHz']['max']:.1f} MHz, rej2f0 min "
              f"{m['rej_2f0_dB']['min']:.1f} / p1 {m['rej_2f0_dB']['p1']:.1f} dB, yield {m['yield_rej_ge_required']:.3f}, "
              f"IL max {m['IL_f0_dB']['max']:.2f} dB")
    print(f"worst H2 at J_ANT {h2_worst:.1f} dBc (limit {LIMIT_dBc}) -> {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
