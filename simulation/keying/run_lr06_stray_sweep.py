"""LR-06 study (follow-up of WO-C8): key-off versus a stray capacitance that bypasses the RF keying switch, and the
second isolation mechanism of WO-B16 (ADF4351 RF output disable during key-off).

1. SPICE sweep (ngspice-47, .ac at f0): the full double-pi (simulation/rf_switch pi2_netlist, P0.2 bias network) at the
   SIMULATED C8 key-off and key-on bias (results/c8_c9_envelope.json), with a capacitor C_s from the switch input
   port node to the output port node, both ports 50 ohm, C_s = 0.01 ... 0.3 pF. Cards: TT4n (ASSUMED, design) and
   TI 1N4148. The qucsator worst diode corner (rf_switch_sim.json) is combined with the bypass path as an in-phase
   magnitude sum (upper bound). key-off(C_s) = S21_off(C_s) - S21_on(C_s), dBc.
2. Crossing: C_s where key-off reaches -50 dBc (limit) and -56 dBc (6 dB margin), by bisection on the SPICE netlist.
3. Realistic stray estimate: 2-D quasi-static finite-difference solution (Laplace, own solver) of two coplanar 50-ohm
   microstrips on the ASSUMED generic FR-4 (er 4.5, h 1.6 mm, solid bottom ground, as reports/filter_simulation.md),
   with and without a grounded (via-fenced) guard strip between them -> mutual capacitance per mm; the solver is
   checked against the microstrip Z0 (Hammerstad-Jensen). Layout assumption (stated, not measured): <= 5 mm of
   exposure between the switch input-side and output-side copper (LR-06 forbids parallel runs).
4. Second mechanism: ADF4351 R4 DB5 = 0 (RF output disabled) during key-off. ADF4351 Rev. B Table 1 (p. 4):
   "Level of Signal with RF Mute Enabled" -40 dBm typ, against the +5 dBm output setting -> 45 dB (ASSUMED typ;
   no min given). It acts at the source, so it also covers every stray path after the ADF4351 (including C_s).

Run:  py simulation/keying/run_lr06_stray_sweep.py        (~2 min, ngspice runs sequential)
Writes simulation/keying/results/lr06_stray_sweep.json (+ .png). Exit 0 = ran; status in JSON.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import run_c8_c9_envelope as c9  # noqa: E402

rsw = c9.rsw
OUT = c9.RES / "lr06_stray_sweep.json"
C_SWEEP_pF = [0.01, 0.015, 0.02, 0.03, 0.05, 0.07, 0.1, 0.15, 0.2, 0.3]
CARDS = ("TT4n_ASSUMED", "TI_1N4148_TLC555LIB")
ADF_MUTE_dB = 5.0 - (-40.0)          # +5 dBm setting vs "Level of Signal with RF Mute Enabled" -40 dBm typ
SUB = {"er": 4.5, "h_mm": 1.6}       # ASSUMED generic FR-4, same as reports/filter_simulation.md
EXPOSURE_MM = 5.0                    # ASSUMED worst exposure length between input- and output-side copper


# ----------------------------------------------------------------------------- 1/2 SPICE sweep
def s21_with_stray(tag, card, i_ser_mA, i_sh_mA, c_pF) -> float:
    orig_net, orig_ng = rsw.pi2_netlist, rsw.ngspice

    def net(*a, **k):
        n = orig_net(*a, **k)
        return n.replace(".subckt CBLK", f"Cstray p1 p2 {c_pF * 1e-12:.6g}\n.subckt CBLK", 1) if c_pF > 0 else n

    rsw.pi2_netlist = net
    rsw.ngspice = lambda n, cwd=None: orig_ng(n, cwd=c9.RAW)
    save = (rsw.NET_DIR, rsw.RAW_DIR)
    rsw.NET_DIR, rsw.RAW_DIR = c9.NET, c9.RAW
    c9.RAW.mkdir(parents=True, exist_ok=True)
    try:
        return rsw.ac_point(tag, rsw.DIODE_CARDS[card], i_ser_mA, i_sh_mA)["S21_dB"]
    finally:
        rsw.pi2_netlist, rsw.ngspice = orig_net, orig_ng
        rsw.NET_DIR, rsw.RAW_DIR = save


def key_off(card, bias, c_pF) -> float:
    on = s21_with_stray(f"lr06_{card}_on", card, bias["I_series_on_mA"], max(bias["I_shunt_total_on_mA"], 0.0), c_pF)
    off = s21_with_stray(f"lr06_{card}_off", card, max(bias["I_series_off_mA"], 0.0), bias["I_shunt_total_off_mA"], c_pF)
    return off - on


def bypass_s21(c_pF) -> complex:
    """Series C between two 50-ohm ports alone: S21 = 2 Z0 / (2 Z0 + 1/(jwC))."""
    z = 1 / (2j * math.pi * rsw.F0 * c_pF * 1e-12)
    return 100.0 / (100.0 + z)


def worst_corner_bound(c_pF, qw) -> float:
    s_off = 10 ** (-qw["isolation_dB"] / 20)
    s_on = 10 ** (-qw["IL_on_dB"] / 20)
    return 20 * math.log10(s_off + abs(bypass_s21(c_pF))) - 20 * math.log10(s_on)


def crossing(f, level, lo=0.001, hi=1.0, it=18) -> float:
    if f(hi) < level:
        return float("inf")
    for _ in range(it):
        mid = math.sqrt(lo * hi)
        lo, hi = (mid, hi) if f(mid) < level else (lo, mid)
    return math.sqrt(lo * hi)


# ----------------------------------------------------------------------------- 3 2-D field estimate
def laplace_2d(conductors, er, h, width=40.0, height=12.0, d=0.1):
    """conductors: list of (x0, x1, volts) thin strips at y = h. Bottom plane y = 0 and the box are 0 V.
    Returns the charge per unit length (pF/m) on each conductor (finite-volume, eps averaged on faces)."""
    nx, ny = int(round(width / d)) + 1, int(round(height / d)) + 1
    jh = int(round(h / d))
    eps_cell = np.ones((ny - 1, nx - 1))
    eps_cell[:jh, :] = er                                   # cells below the strip plane are substrate
    V = np.zeros((ny, nx))
    fixed = np.zeros((ny, nx), bool)
    fixed[0, :] = fixed[-1, :] = fixed[:, 0] = fixed[:, -1] = True
    owner = -np.ones((ny, nx), int)
    xs = np.arange(nx) * d - width / 2
    for k, (x0, x1, v) in enumerate(conductors):
        m = (xs >= x0 - 1e-9) & (xs <= x1 + 1e-9)
        fixed[jh, m], V[jh, m], owner[jh, m] = True, v, k
    # face permittivities (average of the two cells sharing the face)
    pad = np.pad(eps_cell, 1, mode="edge")
    ex = 0.5 * (pad[:-1, 1:-1] + pad[1:, 1:-1])            # horizontal faces between (j,i)-(j,i+1): (ny, nx-1)
    ey = 0.5 * (pad[1:-1, :-1] + pad[1:-1, 1:])            # vertical faces between (j,i)-(j+1,i): (ny-1, nx)
    idx = -np.ones((ny, nx), int)
    free = ~fixed
    idx[free] = np.arange(free.sum())
    rows, cols, vals = [], [], []
    b = np.zeros(free.sum())
    J, I = np.nonzero(free)
    diag = np.zeros(len(J))
    for dj, di in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        if dj == 0:
            w = ex[J, np.minimum(I, I + di)]
        else:
            w = ey[np.minimum(J, J + dj), I]
        jn, in_ = J + dj, I + di
        diag += w
        nb_free = free[jn, in_]
        rows.append(idx[J, I][nb_free]); cols.append(idx[jn, in_][nb_free]); vals.append(-w[nb_free])
        b[idx[J, I][~nb_free]] += w[~nb_free] * V[jn, in_][~nb_free]
    rows.append(idx[J, I]); cols.append(idx[J, I]); vals.append(diag)
    A = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(len(J), len(J)))
    V[free] = spla.spsolve(A, b)
    eps0 = 8.854e-12
    q = np.zeros(len(conductors))
    for j, i in zip(*np.nonzero(owner >= 0)):
        tot = 0.0
        for dj, di in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            w = ex[j, min(i, i + di)] if dj == 0 else ey[min(j, j + dj), i]
            tot += w * (V[j, i] - V[j + dj, i + di])
        q[owner[j, i]] += eps0 * tot                          # C/m (dx = dy cancels in 2-D)
    return q * 1e12                                         # pF/m


def microstrip_check(w):
    c = laplace_2d([(-w / 2, w / 2, 1.0)], SUB["er"], SUB["h_mm"])[0]
    c0 = laplace_2d([(-w / 2, w / 2, 1.0)], 1.0, SUB["h_mm"])[0]
    z_fd = 1 / (2.998e8 * math.sqrt(c * c0) * 1e-12)
    u, er = w / SUB["h_mm"], SUB["er"]                      # Hammerstad-Jensen
    a = 1 + math.log((u ** 4 + (u / 52) ** 2) / (u ** 4 + 0.432)) / 49 + math.log(1 + (u / 18.1) ** 3) / 18.7
    bb = 0.564 * ((er - 0.9) / (er + 3)) ** 0.053
    ee = (er + 1) / 2 + (er - 1) / 2 * (1 + 10 / u) ** (-a * bb)
    f = 6 + (2 * math.pi - 6) * math.exp(-(30.666 / u) ** 0.7528)
    z_hj = 60 / math.sqrt(ee) * math.log(f / u + math.sqrt(1 + (2 / u) ** 2))
    return {"w_mm": w, "Z0_fd_ohm": z_fd, "Z0_hammerstad_ohm": z_hj, "agree_within_3pct": abs(z_fd / z_hj - 1) < 0.03}


def mutual_pf_per_mm(w, gap, guard_mm=0.0, d=0.1):
    x1 = gap / 2
    cond = [(-x1 - w, -x1, 1.0), (x1, x1 + w, 0.0)]
    if guard_mm:
        cond.append((-guard_mm / 2, guard_mm / 2, 0.0))
    q = laplace_2d(cond, SUB["er"], SUB["h_mm"], d=d)
    return -q[1] * 1e-3                                     # pF/m -> pF/mm


# ----------------------------------------------------------------------------- main
def main() -> int:
    c8 = json.loads((c9.RES / "c8_c9_envelope.json").read_text(encoding="utf-8"))["c8_key_off"]
    bias, qw = c8["bias"], c8["qucsator_worst_corner"]
    out = {"status": "SIMULATED (ngspice-47 .ac + own 2-D electrostatic FD); ASSUMED substrate and layout exposure; "
                     "NOT MEASURED", "f0_Hz": rsw.F0, "bias_from": "simulation/keying/results/c8_c9_envelope.json",
           "c_sweep_pF": C_SWEEP_pF, "sweep": {}, "crossing_pF": {}}
    for card in CARDS:
        out["sweep"][card] = [key_off(card, bias, c) for c in C_SWEEP_pF]
        out["crossing_pF"][card] = {lvl: crossing(lambda c: key_off(card, bias, c), lvl) for lvl in (-50.0, -56.0)}
        print(card, ["%.1f" % v for v in out["sweep"][card]], out["crossing_pF"][card])
    out["sweep"]["qucsator_worst_bound"] = [worst_corner_bound(c, qw) for c in C_SWEEP_pF]
    out["crossing_pF"]["qucsator_worst_bound"] = {lvl: crossing(lambda c: worst_corner_bound(c, qw), lvl)
                                                  for lvl in (-50.0, -56.0)}
    c50 = min(v[-50.0] for v in out["crossing_pF"].values())
    c56 = min(v[-56.0] for v in out["crossing_pF"].values())
    out["C_s_at_-50dBc_worst_pF"], out["C_s_at_-56dBc_worst_pF"] = c50, c56
    # 3. realistic stray estimate
    w50 = 2.9
    chk = microstrip_check(w50)
    est = {}
    for gap in (2.0, 5.0, 10.0):
        est[f"gap{gap:g}mm"] = {"no_guard_pF_per_mm": mutual_pf_per_mm(w50, gap)}
        if gap >= 5.0:
            est[f"gap{gap:g}mm"]["guard1mm_pF_per_mm"] = mutual_pf_per_mm(w50, gap, guard_mm=1.0)
    fine = mutual_pf_per_mm(w50, 5.0, guard_mm=1.0, d=0.05)          # grid convergence (halved cell)
    est["grid_convergence_gap5_guard"] = {"d0.1mm": est["gap5mm"]["guard1mm_pF_per_mm"], "d0.05mm": fine,
                                          "rel_change": fine / est["gap5mm"]["guard1mm_pF_per_mm"] - 1}
    real = max(est["gap5mm"]["guard1mm_pF_per_mm"], fine) * EXPOSURE_MM
    real_noguard = est["gap5mm"]["no_guard_pF_per_mm"] * EXPOSURE_MM
    out["field_estimate"] = {"substrate": SUB, "w_50ohm_mm": w50, "solver_check": chk, "mutual": est,
                             "layout_assumption": f"<= {EXPOSURE_MM} mm exposure at >= 5 mm spacing with a grounded, "
                                                  "via-fenced 1 mm guard strip (LR-06); 2-layer FR-4, solid bottom ground",
                             "C_s_realistic_pF": real, "C_s_without_guard_pF": real_noguard,
                             "note": "2-D per-unit-length x exposure length: end effects, component bodies and "
                                     "through-air coupling of RFC chokes are not included (order-of-magnitude)."}
    out["margin_realistic_dB"] = 20 * math.log10(c50 / real)
    # 4. second mechanism
    out["second_mechanism"] = {
        "method": "ADF4351 R4 DB5 = 0 (existing safe R4 word 0x00C8241C) during key-off; DB5 = 1 (0x00C8243C) "
                  "before the next rise ramp",
        "mute_attenuation_dB_ASSUMED_typ": ADF_MUTE_dB,
        "source": "ADF4351 Data Sheet Rev. B, Table 1 p. 4 'Level of Signal with RF Mute Enabled' -40 dBm typ; "
                  "R4 DB5 description p. 21",
        "key_off_with_mute_dBc": {k: [v - ADF_MUTE_dB for v in vals] for k, vals in out["sweep"].items()},
        "C_s_at_-50dBc_with_mute_pF": min(crossing(lambda c: worst_corner_bound(c, qw) - ADF_MUTE_dB, -50.0, hi=100.0),
                                          100.0)}
    out["pass_limit_at_realistic_C"] = bool(real < c50)
    out["pass_6dB_margin_at_realistic_C"] = bool(real < c56)
    OUT.write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(7, 4.2))
        for k, v in out["sweep"].items():
            ax.semilogx(C_SWEEP_pF, v, "o-", label=k)
        ax.semilogx(C_SWEEP_pF, out["second_mechanism"]["key_off_with_mute_dBc"]["qucsator_worst_bound"], "k--",
                    label="worst bound + ADF4351 mute (45 dB typ)")
        ax.axhline(-50, color="r", lw=1)
        ax.axvline(real, color="g", ls=":", label=f"realistic estimate {real * 1e3:.1f} fF")
        ax.set_xlabel("stray C, switch input -> output (pF)"); ax.set_ylabel("key-off (dBc)")
        ax.set_title("LR-06: key-off vs switch bypass capacitance (SIMULATED)")
        ax.grid(True, which="both", alpha=0.3); ax.legend(fontsize=7)
        fig.tight_layout(); fig.savefig(OUT.with_suffix(".png"), dpi=110); plt.close(fig)
    except ImportError:
        pass
    print(f"C_s at -50 dBc (worst) {c50 * 1e3:.1f} fF; at -56 dBc {c56 * 1e3:.1f} fF; realistic estimate "
          f"{real * 1e3:.2f} fF (no guard {real_noguard * 1e3:.2f} fF); solver Z0 {chk['Z0_fd_ohm']:.1f} vs HJ "
          f"{chk['Z0_hammerstad_ohm']:.1f} ohm\nwrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
