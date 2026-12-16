"""RK-31 fix (DR-008 item 2, owner Message 16 item 3): LPF-C7 with one series arm converted to an elliptic (Cauer)
section L_t || C_t whose transmission zero sits at 2f0 = 293.7 MHz. ES-stocked parts only, vendor S2P inductors.

Search (discrete, ES values only):
  * tank position: series arm L2, L4 or L6 of LPF-C7 (shunt-C first: C1 L2 C3 L4 C5 L6 C7);
  * tank inductor: LQW18AN47NG00D (+-2 %) or LQW18AN56NG00D (+-2 %) or LQW18AN33NJ10D (+-5 %) - Murata S2P;
  * tank capacitor: one or two ES C0G 0603 parts in parallel (2.7 ... 12 pF);
  * the four shunt capacitors: ES C0G 0603 values 10 ... 33 pF.
Model: inductors = Murata S2P (Z interpolated, Z x (1 + dL) for tolerance); capacitors C + ESR + ESL; every shunt
part has a ground-return L; pad C at every node; tank capacitor has its own ESL. Parasitic corners and ranges are the
ones used in run_rf_chain.py (ASSUMED; no layout exists yet).

Screening (nominal parts, all 9 parasitic corners): IL(f0) <= 1.0 dB, RL(f0) >= 15 dB, rejection(2f0) maximal at the
worst corner. Then Monte Carlo (5000 runs, ES tolerances, parasitics uniform over the full corner range) for the
best candidates: yield of rejection(2f0) >= required value. The required value comes from the chain simulation
(H2 at the LPF input, worst over cards/corners) + 46 dB.

Run: py simulation/rf_chain/lpf_elliptic_design.py [REQUIRED_REJ_dB]     -> results/lpf_elliptic_design.json
Status: CALCULATED on vendor S2P + ASSUMED parasitics. NOT MEASURED.
"""
from __future__ import annotations

import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_rf_chain as rc  # noqa: E402

F = np.array(rc.HARM)          # f0..5f0
F0 = F[0]
MUR = rc.MUR
# ES inductors (bom/es_stock_check, reports/bpf_es_redesign.md): MPN, S2P, tolerance, ES P/N
L_PARTS = {
    "L47": dict(mpn="LQW18AN47NG00D", s2p=MUR / "LQW18AN47NG00.s2p", tol=0.02, es="0160-1120-5"),
    "L56": dict(mpn="LQW18AN56NG00D", s2p=MUR / "LQW18AN56NG00.s2p", tol=0.02, es="0160-1354-1"),
    "L33": dict(mpn="LQW18AN33NJ10D", s2p=MUR / "LQW18AN33NJ10.s2p", tol=0.05, es="0160-1065-3"),
}
# ES C0G 0603 capacitors: value pF -> (MPN, ES P/N, tolerance: ('abs', pF) or ('rel', fraction))
C_PARTS = {
    2.7: ("CL10C2R7CB8NNNC", "0082-0271-9", ("abs", 0.25)), 3.3: ("CL10C3R3BB8NNNC", "0082-0256-3", ("abs", 0.1)),
    3.9: ("CL10C3R9BB8NNNC", "0082-0270-7", ("abs", 0.1)), 4.7: ("CL10C4R7BB8NNNC", "0082-0261-6", ("abs", 0.1)),
    5.0: ("GRM1885C1H5R0CA01D", "0160-0272-3", ("abs", 0.25)), 6.8: ("CC0603CRNPO0BN6R8", "0151-0840-3", ("abs", 0.25)),
    9.0: ("CC0603CRNPO9BN9R0", "0151-0855-6", ("abs", 0.25)), 10.0: ("CL10C100JB8NNNC", "0082-0168-1", ("rel", 0.05)),
    12.0: ("C0603C120J5GACTU", "0306-0172-8", ("rel", 0.05)), 16.0: ("0603N160J500CT", "0328-0243-2", ("rel", 0.05)),
    18.0: ("C0603C180J5GACTU", "0306-0077-8", ("rel", 0.05)), 20.0: ("CL10C200JB8NNNC", "0082-0155-8", ("rel", 0.05)),
    22.0: ("CL10C220JB8NNNC", "0082-0200-6", ("rel", 0.05)), 27.0: ("0603N270J500CT", "0328-0173-7", ("rel", 0.05)),
    33.0: ("0603N330J500CT", "0328-0211-9", ("rel", 0.05)),
}
TANK_C = [2.7, 3.3, 3.9, 4.7, 5.0, 6.8, 9.0, 10.0, 12.0]
SHUNT_C = [10.0, 12.0, 16.0, 18.0, 20.0, 22.0, 27.0, 33.0]
CORNERS = [(cv, lv) for cv in rc.CAP.values() for lv in rc.LAYOUT.values()]


def zl_table():
    out = {}
    for k, p in L_PARTS.items():
        f, z = rc.s2p_z(p["s2p"])
        out[k] = rc.z_interp(f, z, F)
    return out


ZL = zl_table()


def ladder(f, zser, cshunt, esr, esl, lg, cpad, zs=50.0, zl=50.0):
    """Shunt-C-first ladder. zser: 3 series-arm impedance arrays; cshunt: 4 shunt C (F). Returns S21, S11 arrays."""
    w = 2 * np.pi * f

    def ycap(c):
        return 1 / (esr + 1j * w * (esl + lg) + 1 / (1j * w * c)) + 1j * w * cpad

    m = rc._abcd_shunt(ycap(cshunt[0]))
    for k in range(3):
        m = rc._mul(m, rc._abcd_series(zser[k]))
        m = rc._mul(m, rc._abcd_shunt(ycap(cshunt[k + 1])))
    a, b, c, d = m[0, 0], m[0, 1], m[1, 0], m[1, 1]
    den = a * zl + b + c * zs * zl + d * zs
    s21 = 2 * math.sqrt(zs * zl) / den
    s11 = (a * zl + b - c * zs * zl - d * zs) / den
    return s21, s11


def tank_z(f, zl, ct_list, esl, cpad):
    """L || (sum of C_t, each with its own ESL); the pad C of the extra pads is ignored (they sit on the arm nodes)."""
    w = 2 * np.pi * f
    yc = sum(1 / (1j * w * esl + 1 / (1j * w * c)) for c in ct_list)
    return 1 / (1 / zl + yc)


def evaluate(design, corner, dl=None, dc=None):
    """design: dict(pos, Lt, ct (list pF), cs (4 pF)). Returns metrics at f0..5f0."""
    cv, lv = corner
    dl = dl or [0, 0, 0]
    dc = dc or {}
    zser = []
    for k in range(3):
        if k == design["pos"]:
            zl = ZL[design["Lt"]] * (1 + dl[k])
            ct = [(c + dc.get(("t", i), 0.0)) * 1e-12 for i, c in enumerate(design["ct"])]
            zser.append(tank_z(F, zl, ct, cv["esl"], lv["cpad"]))
        else:
            zser.append(ZL["L56"] * (1 + dl[k]))
    cs = [(c + dc.get(("s", i), 0.0)) * 1e-12 for i, c in enumerate(design["cs"])]
    s21, s11 = ladder(F, zser, cs, cv["esr"], cv["esl"], lv["lg"], lv["cpad"])
    il = -20 * np.log10(abs(s21[0]))
    return {"IL_f0_dB": float(il), "RL_f0_dB": float(-20 * np.log10(abs(s11[0]))),
            "rej_rel_f0_dB": [float(20 * np.log10(abs(s21[0]) / abs(x))) for x in s21[1:]]}


def _metrics_grid(pos, lt, ct, cs_grid, corner):
    """Vectorised over all shunt-capacitor combinations: IL(f0), RL(f0), rejection(2f0) arrays (N,)."""
    cv, lv = corner
    f = F[:2]
    w = 2 * np.pi * f
    zser = []
    for k in range(3):
        if k == pos:
            zser.append(tank_z(f, ZL[lt][:2], [c * 1e-12 for c in ct], cv["esl"], lv["cpad"]))
        else:
            zser.append(ZL["L56"][:2])
    c = cs_grid[:, :, None] * 1e-12                                     # (N, 4, 1)
    y = 1 / (cv["esr"] + 1j * w * (cv["esl"] + lv["lg"]) + 1 / (1j * w * c)) + 1j * w * lv["cpad"]   # (N, 4, 2)
    one = np.ones_like(y[:, 0, :])
    zero = np.zeros_like(one)
    m = np.array([[one, zero], [y[:, 0, :], one]])
    for k in range(3):
        zs = np.broadcast_to(zser[k], one.shape)
        m = rc._mul(m, np.array([[one, zs], [zero, one]]))
        m = rc._mul(m, np.array([[one, zero], [y[:, k + 1, :], one]]))
    a, b, cc, d = m[0, 0], m[0, 1], m[1, 0], m[1, 1]
    den = a * 50 + b + cc * 2500 + d * 50
    s21 = 100 / den
    s11 = (a * 50 + b - cc * 2500 - d * 50) / den
    return (-20 * np.log10(abs(s21[:, 0])), -20 * np.log10(abs(s11[:, 0])),
            20 * np.log10(abs(s21[:, 0]) / abs(s21[:, 1])))


CS_GRID = np.array(list(itertools.product(SHUNT_C, repeat=4)))


def screen():
    rows = []
    nom = (rc.CAP["nom"], rc.LAYOUT["nom"])
    for pos, lt in itertools.product(range(3), L_PARTS):
        cts = [[c] for c in TANK_C] + [[a, b] for a, b in itertools.combinations_with_replacement(TANK_C[:7], 2)]
        for ct in cts:
            il, rl, rej = _metrics_grid(pos, lt, ct, CS_GRID, nom)
            ok = (il <= 1.0) & (rl >= 15.0) & (rej >= 40.0)
            if not ok.any():
                continue
            worst = np.min([_metrics_grid(pos, lt, ct, CS_GRID[ok], c)[2] for c in CORNERS], axis=0)
            for cs, wv in zip(CS_GRID[ok], worst):
                d = {"pos": pos, "Lt": lt, "ct": ct, "cs": [float(x) for x in cs]}
                rows.append({**d, "worst_corner_rej_2f0_dB": float(wv)})
    rows.sort(key=lambda r: (-round(r["worst_corner_rej_2f0_dB"], 1), len(r["ct"])))
    for r in rows[:200]:
        r["nominal"] = evaluate(r, (rc.CAP["nom"], rc.LAYOUT["nom"]))
    rows = rows[:200]
    rows.sort(key=lambda r: (-round(r["worst_corner_rej_2f0_dB"], 0), len(r["ct"]), r["nominal"]["IL_f0_dB"]))
    return rows


def ctol(c):
    kind, v = C_PARTS[c][2]
    return v if kind == "abs" else v * c


def monte_carlo(design, n=5000, seed=20261216, corner=None):
    rng = np.random.default_rng(seed)
    rej, il, rl, rej_h = np.empty(n), np.empty(n), np.empty(n), np.empty((n, 3))
    for i in range(n):
        dl = [rng.uniform(-1, 1) * (L_PARTS[design["Lt"]]["tol"] if k == design["pos"] else 0.02) for k in range(3)]
        dc = {("t", j): rng.uniform(-1, 1) * ctol(c) for j, c in enumerate(design["ct"])}
        dc.update({("s", j): rng.uniform(-1, 1) * ctol(c) for j, c in enumerate(design["cs"])})
        if corner is None:
            cv = dict(esr=rng.uniform(0.1, 0.6), esl=rng.uniform(0.4e-9, 1.0e-9))
            lv = dict(lg=rng.uniform(0.3e-9, 1.0e-9), cpad=rng.uniform(0.1e-12, 0.3e-12))
        else:
            cv, lv = corner
        r = evaluate(design, (cv, lv), dl, dc)
        rej[i], il[i], rl[i] = r["rej_rel_f0_dB"][0], r["IL_f0_dB"], r["RL_f0_dB"]
        rej_h[i] = r["rej_rel_f0_dB"][1:]
    return {"runs": n, "seed": seed, "rej_2f0_p5_dB": float(np.percentile(rej, 5)), "rej_2f0_min_dB": float(rej.min()),
            "rej_2f0_median_dB": float(np.median(rej)), "IL_f0_p95_dB": float(np.percentile(il, 95)),
            "IL_f0_max_dB": float(il.max()), "RL_f0_p5_dB": float(np.percentile(rl, 5)),
            "rej_H3_H5_min_dB": [float(x) for x in rej_h.min(axis=0)], "_rej": rej}


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    req = float(argv[0]) if argv else None
    rows = screen()
    top = rows[:12]
    base = {"pos": 1, "Lt": "L56", "ct": [], "cs": [18.0, 33.0, 33.0, 18.0]}
    out = {"status": "CALCULATED (Murata S2P inductors, ASSUMED C/parasitic models); NOT MEASURED",
           "required_rej_2f0_dB": req, "screened": len(rows), "baseline_LPF_C7": {}, "candidates": []}
    zser = [ZL["L56"]] * 3
    for c in CORNERS:
        s21, s11 = ladder(F, zser, [x * 1e-12 for x in base["cs"]], c[0]["esr"], c[0]["esl"], c[1]["lg"], c[1]["cpad"])
        out["baseline_LPF_C7"].setdefault("rej_2f0_by_corner_dB", []).append(float(20 * np.log10(abs(s21[0]) / abs(s21[1]))))
    for d in top:
        worst_c = min(CORNERS, key=lambda c: evaluate(d, c)["rej_rel_f0_dB"][0])
        mc_all = monte_carlo(d)
        mc_wc = monte_carlo(d, n=3000, corner=worst_c)
        rej = mc_wc.pop("_rej")
        mc_all.pop("_rej")
        cand = {**{k: d[k] for k in ("pos", "Lt", "ct", "cs")}, "nominal": d["nominal"],
                "worst_corner": {"cap": worst_c[0], "layout": worst_c[1]},
                "worst_corner_rej_2f0_dB": d["worst_corner_rej_2f0_dB"],
                "mc_parasitics_random": mc_all, "mc_at_worst_corner": mc_wc}
        if req is not None:
            cand["yield_at_worst_corner"] = float(np.mean(rej >= req))
        out["candidates"].append(cand)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "lpf_elliptic_design.json").write_text(json.dumps(out, indent=1, default=float))
    for c in out["candidates"][:8]:
        print(c["pos"], c["Lt"], c["ct"], c["cs"], round(c["nominal"]["IL_f0_dB"], 2), round(c["nominal"]["RL_f0_dB"], 1),
              round(c["worst_corner_rej_2f0_dB"], 1), round(c["mc_at_worst_corner"]["rej_2f0_p5_dB"], 1),
              c.get("yield_at_worst_corner"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
