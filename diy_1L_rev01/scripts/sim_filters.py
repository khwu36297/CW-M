"""BPF + LPF: choose E12 capacitors / coil values with THT parasitics, verify in ngspice.

Outputs: sim/filters.json, sim/plots/bpf.svg|png, sim/plots/lpf.svg|png
"""
from __future__ import annotations

import itertools
import json
import math
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import design as D
import spice

ROOT = Path(__file__).resolve().parents[1]
PLOTS = ROOT / "sim" / "plots"
PLOTS.mkdir(parents=True, exist_ok=True)
P = D.PAR
COL = ["#257de0", "#f47230", "#00b894"]


# ------------------------------------------------------------------ MNA helper
def mna_s21(elems, nodes, f):
    """elems: list of (kind, n1, n2, value[, extra]) kinds R/L/C/Lr(L with series R)/Cs (C+ESR+Lser).
    Port 1 = node 'in' through 50 ohm source, port 2 = node 'out' with 50 ohm load.
    Returns S21, S11 arrays."""
    idx = {n: i for i, n in enumerate(nodes)}
    N = len(nodes)
    s21 = np.zeros(len(f), complex)
    s11 = np.zeros(len(f), complex)
    for k, fr in enumerate(f):
        w = 2 * math.pi * fr
        Y = np.zeros((N, N), complex)

        def add(a, b, y):
            if a != "0":
                Y[idx[a], idx[a]] += y
            if b != "0":
                Y[idx[b], idx[b]] += y
            if a != "0" and b != "0":
                Y[idx[a], idx[b]] -= y
                Y[idx[b], idx[a]] -= y
        for e in elems:
            kind, a, b, v = e[:4]
            if kind == "R":
                z = v
            elif kind == "L":          # air coil: L, Q, parallel C
                q, cp = e[4]
                zl = 1j * w * v + w * v / q
                y = 1 / zl + 1j * w * cp
                add(a, b, y)
                continue
            elif kind == "C":          # C0G disc: C + ESR + lead L
                ls = e[4]
                z = 1 / (1j * w * v) + P["ESR_C0G"] + 1j * w * ls
            add(a, b, 1 / z)
        add("in", "0", 1 / D.Z0)
        add("out", "0", 1 / D.Z0)
        I = np.zeros(N, complex)
        I[idx["in"]] = 1 / D.Z0  # 1 V source behind 50 ohm (Norton)
        V = np.linalg.solve(Y, I)
        vin, vout = V[idx["in"]], V[idx["out"]]
        s21[k] = 2 * vout
        s11[k] = 2 * vin - 1
    return s21, s11


COIL = (P["Q_aircoil"], P["C_aircoil"])


def bpf_elems(ca, c1, c2, ck, l1, l2):
    ls, lser = P["L_lead_shunt_C"], P["L_lead_series_C"]
    return [
        ("C", "in", "n1", ca, lser),
        ("C", "n1", "0", c1, ls), ("L", "n1", "0", l1, COIL),
        ("C", "n1", "n2", ck, lser),
        ("C", "n2", "0", c2, ls), ("L", "n2", "0", l2, COIL),
        ("C", "n2", "n3", ck, lser),
        ("C", "n3", "0", c1, ls), ("L", "n3", "0", l1, COIL),
        ("C", "n3", "out", ca, lser),
    ], ["in", "n1", "n2", "n3", "out"]


def tune_bpf():
    """For each E12 combination near the ideal, solve the coil values (adjustable on the bench)
    that put the response on 146.85 MHz, score by passband return loss + IL."""
    f = np.linspace(D.F0 - 2.5e6, D.F0 + 2.5e6, 41)
    best = None
    ca_c = [v * 1e-12 for v in (5.6, 6.8, 8.2)]
    c_c = [v * 1e-12 for v in (33, 39, 47)]
    ck_c = [v * 1e-12 for v in (1.8, 2.2, 2.7)]
    for ca, c1, c2, ck in itertools.product(ca_c, c_c, c_c, ck_c):
        # coils: grid search around resonance of node C (effective)
        def ceff(c):
            ls = P["L_lead_shunt_C"]
            return c / (1 - D.W0 ** 2 * ls * c)
        l1_0 = 1 / (D.W0 ** 2 * (ceff(c1) + ck + ca * 0.9))
        l2_0 = 1 / (D.W0 ** 2 * (ceff(c2) + 2 * ck))
        for s1 in np.linspace(0.94, 1.06, 13):
            for s2 in np.linspace(0.94, 1.06, 13):
                el, nd = bpf_elems(ca, c1, c2, ck, l1_0 * s1, l2_0 * s2)
                s21, s11 = mna_s21(el, nd, f)
                rl = -20 * np.log10(np.abs(s11).max())
                il = -20 * np.log10(np.abs(s21).min())
                score = il - 0.15 * min(rl, 20)
                if best is None or score < best[0]:
                    best = (score, dict(Ca=ca, C1=c1, C2=c2, Ck=ck, L1=l1_0 * s1, L2=l2_0 * s2,
                                        rl=rl, il=il))
    return best[1]


def spice_bpf(v):
    ls, lser, esr = P["L_lead_shunt_C"], P["L_lead_series_C"], P["ESR_C0G"]
    q, cp = COIL
    lines = ["V1 src 0 dc 0 ac 2", "RS src in 50", "RL out 0 50"]
    n = 0

    def cap(a, b, c, l):
        nonlocal n
        n += 1
        return [f"C{n} {a} x{n}a {c:.4e}", f"RE{n} x{n}a x{n}b {esr}", f"LE{n} x{n}b {b} {l:.4e}"]

    def coil(a, b, L):
        nonlocal n
        n += 1
        r = D.W0 * L / q
        return [f"L{n} {a} y{n} {L:.4e}", f"RL{n} y{n} {b} {r:.4f}", f"CP{n} {a} {b} {cp:.3e}"]
    lines += cap("in", "n1", v["Ca"], lser)
    lines += cap("n1", "0", v["C1"], ls) + coil("n1", "0", v["L1"])
    lines += cap("n1", "n2", v["Ck"], lser)
    lines += cap("n2", "0", v["C2"], ls) + coil("n2", "0", v["L2"])
    lines += cap("n2", "n3", v["Ck"], lser)
    lines += cap("n3", "0", v["C1"], ls) + coil("n3", "0", v["L1"])
    lines += cap("n3", "out", v["Ca"], lser)
    lines += ["Rin_probe in inp 1e-6"]
    r = spice.run("bpf", "\n".join(lines), ["v(out)", "v(in)"], ".ac lin 2001 50meg 600meg",
                  complex_out=True)
    s21 = r["v(out)"]
    s11 = 2 * r["v(in)"] / 2 - 1  # source amplitude 2 V: v(in)=1+S11
    return r["x"], s21, s11


def lpf_choose():
    """E12 shunt caps whose effective C (with lead L) at f0 is closest to the Butterworth ideal."""
    out = []
    for kind, val in D.LPF_IDEAL:
        if kind == "C":
            ls = P["L_lead_shunt_C"]
            cands = [c * 1e-12 for c in D.e12_values(1, 100)]
            best = min(cands, key=lambda c: abs(c / (1 - D.W0 ** 2 * ls * c) - val))
            out.append(("C", val, best, best / (1 - D.W0 ** 2 * ls * best)))
        else:
            out.append(("L", val, val, val))
    return out


def spice_lpf(sel):
    ls, lser, esr = P["L_lead_shunt_C"], P["L_lead_series_C"], P["ESR_C0G"]
    q, cp = COIL
    lines = ["V1 src 0 dc 0 ac 2", "RS src in 50", "RL out 0 50"]
    node = "in"
    for i, (kind, ideal, chosen, _) in enumerate(sel, start=1):
        if kind == "L":
            nxt = "out" if i == len(sel) else f"m{i}"
            r = D.W0 * chosen / q
            lines += [f"L{i} {node} y{i} {chosen:.4e}", f"RL{i} y{i} {nxt} {r:.4f}",
                      f"CP{i} {node} {nxt} {cp:.3e}"]
            node = nxt
        else:
            lines += [f"C{i} {node} x{i}a {chosen:.4e}", f"RE{i} x{i}a x{i}b {esr}",
                      f"LE{i} x{i}b 0 {ls:.4e}"]
    r = spice.run("lpf", "\n".join(lines), ["v(out)", "v(in)"], ".ac lin 3001 10meg 1600meg",
                  complex_out=True)
    return r["x"], r["v(out)"], r["v(in)"] - 1


def spice_lpf_ideal():
    lines = ["V1 src 0 dc 0 ac 2", "RS src in 50", "RL out 0 50"]
    node = "in"
    for i, (kind, val) in enumerate(D.LPF_IDEAL, start=1):
        if kind == "L":
            nxt = "out" if i == 9 else f"m{i}"
            lines.append(f"L{i} {node} {nxt} {val:.5e}")
            node = nxt
        else:
            lines.append(f"C{i} {node} 0 {val:.5e}")
    r = spice.run("lpf_ideal", "\n".join(lines), ["v(out)"], ".ac lin 3001 10meg 1600meg",
                  complex_out=True)
    return r["x"], r["v(out)"]


def style(ax, title, xl, yl):
    ax.set_title(title, loc="left", fontsize=11, color="#191919")
    ax.set_xlabel(xl, color="#666666")
    ax.set_ylabel(yl, color="#666666")
    ax.grid(True, color="#e6e6e6", lw=0.6)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#999999")
    ax.tick_params(colors="#666666")


def main():
    res = {}
    # ---------------- BPF
    v = tune_bpf()
    f, s21, s11 = spice_bpf(v)
    db21 = 20 * np.log10(np.abs(s21))
    db11 = 20 * np.log10(np.abs(s11) + 1e-12)
    i0 = np.argmin(abs(f - D.F0))
    pk = db21.max()
    above = f[db21 > pk - 3]
    turns = {k: D.wheeler_turns(v[k]) for k in ("L1", "L2")}
    res["bpf"] = {
        "status": "SIMULATED (ngspice-47, lead L %.1f nH, coil Q %d, ESR %.2f ohm)" % (
            P["L_lead_shunt_C"] * 1e9, P["Q_aircoil"], P["ESR_C0G"]),
        "Ca_Cb_pF": v["Ca"] * 1e12, "C1_C3_pF": v["C1"] * 1e12, "C2_pF": v["C2"] * 1e12,
        "Ck_pF": v["Ck"] * 1e12, "L1_L3_nH": v["L1"] * 1e9, "L2_nH": v["L2"] * 1e9,
        "turns_L1": turns["L1"][0], "turns_L2": turns["L2"][0],
        "IL_f0_dB": float(-db21[i0]), "RL_f0_dB": float(-db11[i0]),
        "BW3_MHz": float((above.max() - above.min()) / 1e6),
        "f_lo3_MHz": float(above.min() / 1e6), "f_hi3_MHz": float(above.max() / 1e6),
        "rej_2f0_dB": float(-db21[np.argmin(abs(f - 2 * D.F0))]),
        "rej_25MHz_mult": {},
        "ideal_RevA_note": "RevA 12 pF/97.88 nH needs Ck=0.55 pF; changed to Cnode 47 pF (Ck 2.2 pF)",
    }
    for m in (0.5, 0.75):
        res["bpf"]["rej_25MHz_mult"][f"{m*D.F0/1e6:.1f}MHz"] = float(-db21[np.argmin(abs(f - m * D.F0))])
    fig, ax = plt.subplots(figsize=(7.5, 3.6), dpi=130)
    ax.plot(f / 1e6, db21, color=COL[0], lw=2, label="S21")
    ax.plot(f / 1e6, db11, color=COL[1], lw=2, label="S11")
    ax.axvline(D.F0 / 1e6, color="#999999", lw=1, ls="--")
    ax.text(D.F0 / 1e6 + 3, -55, "146.85 MHz", color="#666666", fontsize=8)
    ax.set_ylim(-70, 2)
    ax.legend(frameon=False, loc="lower right")
    style(ax, "BPF 3-pole (E12 C0G + air coils, THT parasitics) — ngspice", "MHz", "dB")
    fig.tight_layout()
    for ext in ("svg", "png"):
        fig.savefig(PLOTS / f"bpf.{ext}")
    plt.close(fig)

    # ---------------- LPF
    sel = lpf_choose()
    f, s21, s11 = spice_lpf(sel)
    fi, s21i = spice_lpf_ideal()
    db = 20 * np.log10(np.abs(s21))
    dbi = 20 * np.log10(np.abs(s21i))
    db11 = 20 * np.log10(np.abs(s11) + 1e-12)
    harm = []
    for h in range(1, 11):
        j = np.argmin(abs(f - h * D.F0))
        harm.append({"n": h, "f_MHz": round(h * D.F0 / 1e6, 2), "real_dB": round(float(-db[j]), 2),
                     "ideal_dB": round(float(-dbi[j]), 2)})
    res["lpf"] = {
        "status": "SIMULATED (ngspice-47, lead L %.1f nH, coil Q %d)" % (P["L_lead_shunt_C"] * 1e9,
                                                                    P["Q_aircoil"]),
        "elements": [{"kind": k, "ideal": round(i * (1e9 if k == "L" else 1e12), 2),
                      "chosen": round(c * (1e9 if k == "L" else 1e12), 2),
                      "effective_at_f0": round(e * (1e9 if k == "L" else 1e12), 2),
                      "unit": "nH" if k == "L" else "pF",
                      "turns": D.wheeler_turns(c)[0] if k == "L" else None}
                     for k, i, c, e in sel],
        "RL_f0_dB": float(-db11[np.argmin(abs(f - D.F0))]),
        "harmonics": harm,
    }
    fig, ax = plt.subplots(figsize=(7.5, 3.6), dpi=130)
    ax.plot(fi / 1e6, dbi, color=COL[2], lw=2, label="ideal (RevA values)")
    ax.plot(f / 1e6, db, color=COL[0], lw=2, label="E12 + THT parasitics")
    for h in range(1, 11):
        ax.axvline(h * D.F0 / 1e6, color="#cccccc", lw=0.8, ls=":")
    ax.axhline(-40, color="#f47230", lw=1, ls="--")
    ax.text(1200, -37, "−40 dB", color="#666666", fontsize=8)
    ax.set_ylim(-180, 5)
    ax.legend(frameon=False, loc="lower left")
    style(ax, "LPF 9-pole Butterworth fc 170 MHz — S21 to 10th harmonic", "MHz", "dB")
    fig.tight_layout()
    for ext in ("svg", "png"):
        fig.savefig(PLOTS / f"lpf.{ext}")
    plt.close(fig)

    (ROOT / "sim").mkdir(exist_ok=True)
    (ROOT / "sim" / "filters.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
