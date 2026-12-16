"""WO-C6 + WO-C7 / RK-31: second harmonic at J_ANT during the keying ramp, rerun with real models.

Chain simulated as one circuit (ngspice-47 transient + FFT, quasi-static along the envelope):
    50 ohm source -> double-pi 1N4148W switch (P0.2 bias network) -> 2SC3355 PA -> LPF-C7 -> 50 ohm J_ANT
The switch-generated H2 and the PA-generated H2 therefore add with the phases of the models (coherent sum),
and the PA sees the real LPF input impedance at 2f0.

Models and their sources (see README.md for the full table):
  * LPF-C7 inductors LQW18AN56NG00 and all 560 nH chokes LQW2BASR56J00: equivalent circuits FITTED to the Murata
    S-parameter files (research/models/murata/*.s2p, Murata PIM API). The fit error at f0, 2f0 and 3f0 is reported
    and the fitted LPF is cross-checked against an S2P-based cascade (scikit-rf).
  * Choke corner "minSRF": the ES-listing SRF of 270 MHz (the minimum), Q 25 (the previous ASSUMED model).
  * LPF capacitors (KEMET C0603C180J5GACTU, Walsin 0603N330J500CT): C + ESR + ESL, ESR/ESL ASSUMED with corners
    (no vendor S2P in the repo, see research/datasheets/MANIFEST.md); pad C and ground-return L ASSUMED with corners.
  * 1N4148W: Diotec DS-05 (version 2026-06-12, p.2): CT typ. 2 pF at VR = 0 V; trr < 4 ns at IF = 10 mA -> IR = 10 mA
    -> 1 mA, i.e. TT <= trr / ln(20) = 1.34 ns in the charge-control model. Sweep TT {0.3, 1.34, 4} ns x CJO {1, 2, 4} pF,
    plus the TI 1N4148 vendor card (TLC555.LIB, TT 25.9 ns, CJO 4 pF) as a bounding card outside DS-05.
  * 2SC3355: no citable vendor SPICE/S2P model exists (searched again 2026-12-16), so the CONCEPTUAL Gummel-Poon cards
    of simulation/amplifier/run_pa.py are used (nominal and Ic_min). Because the PA phase is therefore uncertain, the
    pass/fail uses the larger of the coherent chain result and the in-phase (magnitude-sum) bound
    |switch H2 through a linear PA| + |PA-generated H2|.
  * Monte Carlo (2000 runs, seed 20261216) of the linear LPF tolerances (L +/-2 % G-grade, C +/-5 %, ESR/ESL/pad/
    ground-L ranges) on the S2P-based cascade; the 99th-percentile loss of 2f0 rejection is added to the worst case.

Pass: H2 at J_ANT <= -46 dBc (relative to the full-ON carrier at J_ANT) at every ramp point, every corner.
Run from the repo root:  py simulation/rf_chain/run_rf_chain.py     (exit 0 PASS, 1 FAIL, 2 BLOCKED)
Status of every number: SIMULATED on the models above. NOT MEASURED.
"""
from __future__ import annotations

import concurrent.futures as cf
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "calculations"))
sys.path.insert(0, str(ROOT / "simulation" / "rf_switch"))
sys.path.insert(0, str(ROOT / "simulation" / "amplifier"))
import rf_switch as rs            # noqa: E402
import pa_study as pa             # noqa: E402
import run_rf_switch as rsw       # noqa: E402
import run_pa as rpa              # noqa: E402

NET_DIR = HERE / "netlists"
RES_DIR = HERE / "results"
RAW_DIR = RES_DIR / "raw"
MUR = ROOT / "research" / "models" / "murata"
S2P_L56 = MUR / "LQW18AN56NG00.s2p"
S2P_L560 = MUR / "LQW2BASR56J00.s2p"

F0 = rsw.F0
T0 = 1.0 / F0
HARM = tuple(k * F0 for k in range(1, 6))      # f0 .. 5f0
NH = 5
SPEC_ALL_dBc = -40.0   # R-08 limit for every harmonic/spur
CEIL_dB = 60.0         # filter_synthesis ASSUMPTIONS credible_rejection_ceiling_dB
LIMIT_dBc = -46.0
P_SW = {"nom": rsw.P_SW_NOM_dBm, "worst": rsw.P_SW_MAX_dBm}   # available power at the switch input
N_MC = 2000
SEED = 20261216
D = pa.DESIGN

# ----------------------------------------------------------------------------- diode cards
# DS-05 p.2 note 1: trr < 4 ns measured IF = 10 mA, switched to IR = 10 mA, recovery read at IR = 1 mA.
# Charge-control (SPICE TT) model, forward charge Q0 = IF*TT:
#  (a) storage-time form  ts = TT*ln(1 + IF/IR) = TT*ln 2   -> trr ~ ts gives TT <= 4 ns / ln 2  = 5.77 ns
#  (b) exponential-tail form  trr = TT*ln((IF + IR)/Irr) = TT*ln 20 -> TT <= 4 ns / ln 20 = 1.34 ns
# The two published forms bracket TT_max in [1.34, 5.77] ns. The sweep spans 0 (quasi-static, most rectifier-like,
# the expected worst end for H2) .. 5.77 ns, plus the TI card (25.9 ns, far beyond DS-05) as a PIN-like bound.
TT_DS05_MAX = 4e-9 / math.log(20.0)      # 1.335 ns, form (b)
TT_DS05_MAX_A = 4e-9 / math.log(2.0)     # 5.77 ns, form (a)
DIODES = {f"TT{tt * 1e9:.2f}n_CJ{cj * 1e12:g}p": rsw.assumed_card(tt, cj=cj)
          for tt in (0.0, 0.3e-9, TT_DS05_MAX, TT_DS05_MAX_A) for cj in (1e-12, 2e-12, 4e-12)}
# Sensitivity outside DS-05 (added after the C7 baseline showed H2 rising with TT up to 5.77 ns while the TI card at
# 25.9 ns was better): TT 10 ns, so the peak between 5.77 and 25.9 ns is not missed.
DIODES["TT10.00n_CJ1p_outsideDS05"] = rsw.assumed_card(10e-9, cj=1e-12)
DIODES["TI_1N4148_TLC555LIB"] = rsw.TI_1N4148_CARD

# ----------------------------------------------------------------------------- passive corners (ASSUMED ranges)
CAP = {"nom": dict(esr=0.2, esl=0.6e-9), "lo": dict(esr=0.1, esl=0.4e-9), "hi": dict(esr=0.6, esl=1.0e-9)}
LAYOUT = {"nom": dict(lg=0.5e-9, cpad=0.15e-12), "lo": dict(lg=0.3e-9, cpad=0.10e-12), "hi": dict(lg=1.0e-9, cpad=0.30e-12)}
# LPF variants. C7 = original LPF-C7 (baseline, FAILS RK-31 at the layout corner); C7E = ECR-012 elliptic section:
# middle series arm L4 -> LQW18AN33NJ10D || 9.0 pF (zero at 2f0), end shunt caps 18 -> 27 pF
# (simulation/rf_chain/lpf_elliptic_design.py). Select with env CW_LPF (default = the design value C7E).
LPF_VARIANTS = {
    "C7": {"caps_pF": (18.0, 33.0, 33.0, 18.0), "arms": ("L56", "L56", "L56")},
    "C7E": {"caps_pF": (27.0, 33.0, 33.0, 27.0), "arms": ("L56", "TANK", "L56"), "tank_L": "L33", "tank_C_pF": 9.0},
}
LPF = os.environ.get("CW_LPF", "C7E")
S2P_L33 = MUR / "LQW18AN33NJ10.s2p"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# ============================================================================= inductor models
def s2p_z(path: Path):
    """Series-mode Murata S2P -> Z(f) = 2 Z0 (1 - S21) / S21."""
    import skrf as rf
    n = rf.Network(str(path))
    s21 = n.s[:, 1, 0]
    return n.f, 2 * 50.0 * (1 - s21) / s21


def z_interp(f, z, ft):
    lf = np.log(f)
    return np.interp(np.log(ft), lf, z.real) + 1j * np.interp(np.log(ft), lf, z.imag)


def z_eq(p, f):
    """Equivalent circuit used in SPICE: (Rs + jwL) || Cp || Rp."""
    rs_, l, cp, rp = p
    w = 2 * np.pi * np.asarray(f)
    y = 1 / (rs_ + 1j * w * l) + 1j * w * cp + 1 / rp
    return 1 / y


def fit_inductor(path: Path, fit_freqs=HARM, freqs=HARM) -> dict:
    """Fit Rs, L, Cp, Rp to the Murata S2P at fit_freqs (relative complex error, least squares, log params);
    the error is reported at freqs (f0..5f0). The 560 nH choke is fitted at f0..3f0 only: a 4-element circuit
    cannot follow it above its SRF (440 MHz) and a 5-point fit degenerates (Rs -> 0)."""
    from scipy.optimize import least_squares
    f, z = s2p_z(path)
    zt = z_interp(f, z, np.array(freqs))
    zf = z_interp(f, z, np.array(fit_freqs))
    l0 = zt[0].imag / (2 * np.pi * freqs[0])
    srf_i = np.where(np.diff(np.sign(z.imag)) < 0)[0]
    srf = float(f[srf_i[0]]) if len(srf_i) else 10e9
    x0 = np.log([zt[0].real, l0, 1 / ((2 * np.pi * srf) ** 2 * l0), 1e5])

    def res(x):
        e = (z_eq(np.exp(x), fit_freqs) - zf) / np.abs(zf)
        return np.concatenate([e.real, e.imag])

    r = least_squares(res, x0, xtol=1e-14, ftol=1e-14, max_nfev=20000)
    p = np.exp(r.x)
    band = (f >= 50e6) & (f <= 600e6)
    err_h = np.abs(z_eq(p, freqs) - zt) / np.abs(zt)
    err_b = np.abs(z_eq(p, f[band]) - z[band]) / np.abs(z[band])
    return {"file": str(path.relative_to(ROOT)).replace("\\", "/"), "sha256": sha256(path),
            "fit_freqs_MHz": [float(x / 1e6) for x in fit_freqs],
            "Rs_ohm": p[0], "L_H": p[1], "Cp_F": p[2], "Rp_ohm": p[3],
            "SRF_s2p_MHz": srf / 1e6, "SRF_fit_MHz": 1 / (2 * np.pi * math.sqrt(p[1] * p[2])) / 1e6,
            "Z_s2p_at_f0_2f0_3f0": [[float(v.real), float(v.imag)] for v in zt],
            "rel_err_at_f0_2f0_3f0": [float(e) for e in err_h],
            "rel_err_max_50_600MHz": float(err_b.max()),
            "Q_s2p_at_f0_2f0": [float(zt[0].imag / zt[0].real), float(zt[1].imag / zt[1].real)]}


def choke_minsrf() -> dict:
    """Previous ASSUMED model (ES listing: SRF 270 MHz = minimum; Q 25; DCR 1.9 ohm) as the low-SRF corner."""
    return {"source": "ES listing SRF 270 MHz (min), DCR 1.9 ohm; Q 25 ASSUMED (rf_switch.PASSIVE)",
            "L_H": rsw.L_RFC, "Cp_F": rsw.CP_RFC, "Rs_ohm": rsw.RFC_DCR_ASSUMED, "Rp_ohm": rsw.RP_RFC}


def rfc_subckt(m: dict) -> str:
    return (f".subckt RFC 1 2\nL1 1 x {m['L_H']:.6g}\nR1 x 2 {m['Rs_ohm']:.6g}\nRp 1 2 {m['Rp_ohm']:.6g}\n"
            f"C1 1 2 {m['Cp_F']:.6g}\n.ends RFC\n")


# ============================================================================= LPF (Python, S2P-based and fitted)
def _abcd_series(z):
    o, i = np.ones_like(z), np.zeros_like(z)
    return np.array([[o, z], [i, o]])


def _abcd_shunt(y):
    o, i = np.ones_like(y), np.zeros_like(y)
    return np.array([[o, i], [y, o]])


def _mul(a, b):
    return np.einsum("ij...,jk...->ik...", a, b)


def lpf_arm_z(f, arm: str, zl: dict, esl: float, dl: float = 0.0, dct: float = 0.0):
    """Series-arm impedance: 'L56' = the 56 nH inductor; 'TANK' = elliptic section L_t || (C_t + ESL)."""
    if arm == "L56":
        return zl["L56"] * (1 + dl)
    v = LPF_VARIANTS[LPF]
    w = 2 * np.pi * np.asarray(f, float)
    ct = (v["tank_C_pF"] + dct) * 1e-12
    return 1 / (1 / (zl[v["tank_L"]] * (1 + dl)) + 1 / (1j * w * esl + 1 / (1j * w * ct)))


def lpf_s21(f, zl_list, caps, esr, esl, lg, cpad, zs=50.0, zl=50.0, s11=False):
    """Shunt-C-first ladder C1 - Z2 - C3 - Z4 - C5 - Z6 - C7; every node has pad C; shunt caps have ground L.
    zl_list: three series-arm impedance arrays; caps: four values. Returns S21 (and S11 if asked)."""
    f = np.asarray(f, float)
    w = 2 * np.pi * f
    ypad = 1j * w * cpad

    def ycap(c):
        return 1 / (esr + 1j * w * (esl + lg) + 1 / (1j * w * c)) + ypad

    m = _abcd_shunt(ycap(caps[0]))
    for k in range(3):
        m = _mul(m, _abcd_series(zl_list[k]))
        m = _mul(m, _abcd_shunt(ycap(caps[k + 1])))
    a, b, c, d = m[0, 0], m[0, 1], m[1, 0], m[1, 1]
    den = a * zl + b + c * zs * zl + d * zs
    s21 = 2 * math.sqrt(zs * zl) / den
    return (s21, (a * zl + b - c * zs * zl - d * zs) / den) if s11 else s21


def s2p_table(f):
    out = {}
    for key, p in (("L56", S2P_L56), ("L33", S2P_L33)):
        fs, zs = s2p_z(p)
        out[key] = z_interp(fs, zs, f)
    return out


def fit_table(fits: dict, f):
    return {k: z_eq((v["Rs_ohm"], v["L_H"], v["Cp_F"], v["Rp_ohm"]), f) for k, v in fits.items()}


def lpf_arms(f, zl, esl, dls=(0, 0, 0), dct=0.0):
    return [lpf_arm_z(f, a, zl, esl, dls[k], dct) for k, a in enumerate(LPF_VARIANTS[LPF]["arms"])]


def lpf_tables(fits: dict) -> dict:
    f = np.array(HARM)
    caps = lpf_caps()
    out = {"variant": LPF, "definition": LPF_VARIANTS[LPF]}
    ss = {}
    for lab, zl in (("S2P", s2p_table(f)), ("fit", fit_table(fits, f))):
        s, s11 = lpf_s21(f, lpf_arms(f, zl, CAP["nom"]["esl"]), caps, CAP["nom"]["esr"], CAP["nom"]["esl"],
                         LAYOUT["nom"]["lg"], LAYOUT["nom"]["cpad"], s11=True)
        ss[lab] = s
        out[lab] = {"S21_dB": [float(20 * np.log10(abs(x))) for x in s],
                    "S21_phase_deg": [float(np.degrees(np.angle(x))) for x in s],
                    "RL_f0_dB": float(-20 * np.log10(abs(s11[0]))),
                    "rej_rel_f0_dB_H2..H5": [float(20 * np.log10(abs(s[0]) / abs(x))) for x in s[1:]],
                    "rej_2f0_rel_f0_dB": float(20 * np.log10(abs(s[0]) / abs(s[1]))),
                    "rej_3f0_rel_f0_dB": float(20 * np.log10(abs(s[0]) / abs(s[2])))}
    # group delay at f0 (Message 16 item 3: re-run C9 if it changes), from the S2P model
    fd = np.array([F0 * 0.999, F0 * 1.001])
    sd = lpf_s21(fd, lpf_arms(fd, s2p_table(fd), CAP["nom"]["esl"]), caps, CAP["nom"]["esr"], CAP["nom"]["esl"],
                 LAYOUT["nom"]["lg"], LAYOUT["nom"]["cpad"])
    out["group_delay_f0_ns"] = float(-np.diff(np.unwrap(np.angle(sd)))[0] / (2 * np.pi * (fd[1] - fd[0])) * 1e9)
    # fit error of the whole LPF (fitted inductor circuits vs S2P inductors), |S21| dB and phase, f0..5f0
    out["fit_error_vs_S2P"] = [{"harmonic": k + 1, "f_MHz": float(f[k] / 1e6),
                                "dS21_dB": float(20 * np.log10(abs(ss["fit"][k]) / abs(ss["S2P"][k]))),
                                "dphase_deg": float(np.degrees(np.angle(ss["fit"][k] / ss["S2P"][k])))}
                               for k in range(len(f))]
    out["fit_error_max_abs_dB_H2..H5"] = float(max(abs(e["dS21_dB"]) for e in out["fit_error_vs_S2P"][1:]))
    out["fit_error_rule"] = "If > 1 dB at any harmonic, the fitted LPF must not be used (Message 15 item 4)"
    corners = {}
    zs2p = s2p_table(f)
    for ck, cv in CAP.items():
        for lk, lv in LAYOUT.items():
            s = lpf_s21(f, lpf_arms(f, zs2p, cv["esl"]), caps, cv["esr"], cv["esl"], lv["lg"], lv["cpad"])
            corners[f"cap_{ck}/layout_{lk}"] = [float(20 * np.log10(abs(s[0]) / abs(x))) for x in s[1:]]
    out["corners_rej_H2..H5_rel_f0_S2P"] = corners
    out["fit_vs_S2P_dB_at_2f0"] = out["fit"]["rej_2f0_rel_f0_dB"] - out["S2P"]["rej_2f0_rel_f0_dB"]
    return out


def lpf_caps():
    return [c * 1e-12 for c in LPF_VARIANTS[LPF]["caps_pF"]]


def lpf_monte_carlo(n=N_MC, seed=SEED) -> dict:
    """Relative 2f0 rejection spread with the S2P inductors (Z scaled by the L tolerance), ES tolerances:
    56 nH +-2 % (G), 33 nH +-5 % (J), C >= 10 pF +-5 % (J), 9.0 pF +-0.25 pF (C)."""
    rng = np.random.default_rng(seed)
    f = np.array(HARM[:2])
    z0 = s2p_table(f)
    v = LPF_VARIANTS[LPF]
    caps0 = lpf_caps()
    nom = lpf_s21(f, lpf_arms(f, z0, CAP["nom"]["esl"]), caps0, CAP["nom"]["esr"], CAP["nom"]["esl"],
                  LAYOUT["nom"]["lg"], LAYOUT["nom"]["cpad"])
    rej_nom = 20 * np.log10(abs(nom[0]) / abs(nom[1]))
    rej = np.empty(n)
    il = np.empty(n)
    for i in range(n):
        dls = [rng.uniform(-1, 1) * (0.05 if (a == "TANK" and v.get("tank_L") == "L33") else 0.02) for a in v["arms"]]
        dct = rng.uniform(-0.25, 0.25)
        caps = [c * (1 + rng.uniform(-0.05, 0.05)) for c in caps0]
        esl = rng.uniform(0.4e-9, 1.0e-9)
        s = lpf_s21(f, lpf_arms(f, z0, esl, dls, dct), caps, rng.uniform(0.1, 0.6), esl,
                    rng.uniform(0.3e-9, 1.0e-9), rng.uniform(0.1e-12, 0.3e-12))
        rej[i] = 20 * np.log10(abs(s[0]) / abs(s[1]))
        il[i] = -20 * np.log10(abs(s[0]))
    d = rej - rej_nom
    return {"runs": n, "seed": seed, "variant": LPF, "rej_2f0_nominal_dB": float(rej_nom),
            "rej_2f0_min_dB": float(rej.min()), "rej_2f0_p1_dB": float(np.percentile(rej, 1)),
            "rej_2f0_p5_dB": float(np.percentile(rej, 5)),
            "delta_p1_dB": float(np.percentile(d, 1)), "delta_min_dB": float(d.min()),
            "IL_f0_max_dB": float(il.max()), "IL_f0_p99_dB": float(np.percentile(il, 99)),
            "IL_f0_median_dB": float(np.median(il)),
            "ranges": "L x(1+-2 %) (56 nH G) / x(1+-5 %) (33 nH J) on the S2P Z; C +-5 %; tank C +-0.25 pF; ESR 0.1-0.6 ohm; "
                      "ESL 0.4-1.0 nH; ground L 0.3-1.0 nH; pad C 0.1-0.3 pF (uniform)"}


# ============================================================================= netlists
def _ind_subckt(name, p):
    return (f".subckt {name} 1 2\nL1 1 x {p['L_H']:.6g}\nR1 x 2 {p['Rs_ohm']:.6g}\nRp 1 2 {p['Rp_ohm']:.6g}\n"
            f"C1 1 2 {p['Cp_F']:.6g}\n.ends {name}\n")


def lpf_spice(fits: dict, cap: dict, lay: dict, nin: str = "lpfin", nout: str = "jant") -> str:
    v = LPF_VARIANTS[LPF]
    nodes = [nin, "lpf2", "lpf3", nout]
    s = ""
    for k, (nd, c) in enumerate(zip(nodes, lpf_caps())):
        s += (f"CLP{k} {nd} lc{k}a {c:.6g}\nRLP{k} lc{k}a lc{k}b {cap['esr']:.6g}\nLLP{k} lc{k}b 0 {cap['esl'] + lay['lg']:.6g}\n"
              f"CPAD{k} {nd} 0 {lay['cpad']:.6g}\n")
    for k, arm in enumerate(v["arms"]):
        if arm == "L56":
            s += f"XL56_{k} {nodes[k]} {nodes[k + 1]} L56\n"
        else:
            s += (f"XLT_{k} {nodes[k]} {nodes[k + 1]} {v['tank_L']}\nCT_{k} {nodes[k]} ct{k}m {v['tank_C_pF'] * 1e-12:.6g}\n"
                  f"LCT_{k} ct{k}m {nodes[k + 1]} {cap['esl']:.6g}\n")
    s += _ind_subckt("L56", fits["L56"])
    if "tank_L" in v:
        s += _ind_subckt(v["tank_L"], fits[v["tank_L"]])
    return s


def pa_spice(card: dict | None, nin: str, nout: str) -> str:
    """2SC3355 feedback PA (same topology/values as run_pa.gp_netlist), nodes prefixed 'q'. card None = linear
    hybrid-pi (pa_study ASSUMED small-signal values, no DC bias) for the 'switch H2 through a linear PA' bound."""
    dv = {k: v["nominal"] for k, v in pa.DEVICE_ASSUMED.items()}
    esl = D["C_esl_H"]

    def zc(name, a, b, c):
        return f"C{name} {a} {name}_m {c:g}\nL{name} {name}_m {b} {esl:g}\n"

    s = (f"VCCQ qvcc 0 DC {D['Vcc_V']}\nRrfcsQ qvcc qxs {D['R_rfc_series_ohm']}\nCdec1Q qxs 0 100n\nCdec2Q qxs 0 100p\n"
         f"XRFCQ qxs qc RFC\n" + zc("inQ", nin, "qbx", D["Cin_F"]) + f"RstabQ qbx qb {D['Rstab_ohm']}\n")
    if card is not None:
        s += (f"R1Q qvcc qb {D['R1_ohm']}\nR2Q qb 0 {D['R2_ohm']}\nLbQ qb qbint {dv['Lb_H']:g}\nQ1Q qc qbint qeint QCONC\n"
              f"LeQ qeint qe {dv['Le_H']:g}\n.model QCONC NPN({rpa.card_str(card)})\n")
    else:
        hp = pa.hybrid_pi() if hasattr(pa, "hybrid_pi") else None
        gm = pa.bias_spread()["nominal"]["Ic_A"] / pa.VT
        beta = dv["beta"]
        rpi = beta / gm
        cpi = gm / (2 * math.pi * dv["fT_Hz"]) - dv["Cmu_F"]
        ro = dv["VA_V"] / pa.bias_spread()["nominal"]["Ic_A"]
        rth = 1 / (1 / D["R1_ohm"] + 1 / D["R2_ohm"])
        s += (f"RthQ qb 0 {rth:.6g}\nRbbQ qb qbl {dv['rb_ohm']}\nLbbQ qbl qbint {dv['Lb_H']:g}\n"
              f"RpiQ qbint qeint {rpi:.6g}\nCpiQ qbint qeint {cpi:.6g}\nCmuQ qbint qc {dv['Cmu_F']:g}\n"
              f"RoQ qc qeint {ro:.6g}\nGmQ qc qeint qbint qeint {gm:.6g}\nReeQ qeint qel 0.2\nLeQ qel qe {dv['Le_H']:g}\n")
        del hp
    s += (f"RE1Q qe qx {D['RE1_ohm']}\nRE2Q qx 0 {D['RE2_ohm']}\n" + zc("ceQ", "qx", "0", D["CE_F"]) +
          f"RfQ qc qfx {D['Rf_ohm']}\n" + zc("fQ", "qfx", "qbx", D["Cf_F"]) + zc("outQ", "qc", nout, D["Cout_F"]))
    return s


def switch_text(card: str, i_ser_sink: float, i_sh_each: float, p_dBm: float, vsh_ic, mode: str) -> str:
    """run_rf_switch.pi2_netlist (P0.2 bias) with the RL load and control block cut off."""
    t = rsw.pi2_netlist("x", card, i_ser_sink, i_sh_each, p_dBm, "op", bias="P02", vsh_ic=vsh_ic)
    head, _, _ = t.partition(".control\n")
    if mode == "clean":   # PA-only bound: no diodes; ideal 50 ohm source straight into the PA input node
        return f"Vs src 0 DC 0 SIN(0 {rsw.emf(p_dBm):.9g} {F0:.9g})\nRs src p2 50\n"
    assert "XCout b p2 CBLK\nRL p2 0 50\n" in head
    head = head.replace("RL p2 0 50\n", "")
    head = re.sub(r"\.subckt RFC 1 2\n.*?\.ends RFC\n", "", head, flags=re.S)
    return head.split("\n", 3)[3] if head.startswith("*") else head


def chain_netlist(tag, card, sink, ish, p_dBm, vsh_ic, choke, pa_card, l56, cap, lay, analysis, mode="chain") -> str:
    sw = switch_text(card, sink, ish, p_dBm, vsh_ic, mode)
    body = (f"* RF chain {tag}: switch -> PA -> LPF-C7 -> J_ANT 50 ohm\n" + sw + pa_spice(pa_card, "p2", "lpfin") +
            lpf_spice(l56, cap, lay) + "RLANT jant 0 50\nRBLEEDP2 p2 0 1e6\n" + rfc_subckt(choke))
    if "subckt CBLK" not in body:
        body += (f".subckt CBLK 1 2\nL1 1 x {rs.PASSIVE['C_esl']:g}\nRLd 1 x 1k\nC1 x 2 {rs.PASSIVE['C_blk']:g}\n.ends CBLK\n")
    if analysis == "op":
        ctl = "op\nprint i(vamd1) v(vsh)\n" if mode == "chain" else "op\n"
    else:
        ctl = (f"save v(jant) v(p2) v(lpfin)\ntran 1e-13 3e-6 0 {T0 / 200:.6g}\n"
               f"wrdata tr_{tag}.txt v(jant) v(p2) v(lpfin)\n")
    return body + rsw.TRAN_OPTS + f".control\nset wr_singlescale\nset wr_vecnames\noption numdgt=12\n{ctl}quit\n.endc\n.end\n"


NGSPICE = rsw.NGSPICE


def ngspice(net: Path) -> str:
    src = net.read_text()
    # retries: other first steps (tstep only sets the first step / print grid), then Gear integration.
    # (A 1e-14 first step is NOT used: it sets a 3e8-point print grid, 9 GB.)
    for v in (None, "1e-12", "3e-13", "3e-12", "gear", "gear3e-12"):
        if v == "gear" or v == "gear3e-12":
            s2 = src.replace(".options reltol", ".options method=gear reltol")
            if v == "gear3e-12":
                s2 = re.sub(r"^tran \S+", "tran 3e-12", s2, flags=re.M)
            net.write_text(s2)
        elif v is not None:
            net.write_text(re.sub(r"^tran \S+", f"tran {v}", src, flags=re.M))
        r = subprocess.run([str(NGSPICE), "-b", str(net)], cwd=str(RAW_DIR), capture_output=True, text=True, timeout=900)
        txt = r.stdout + r.stderr
        if r.returncode != 0:
            raise RuntimeError(f"ngspice failed on {net.name}:\n{txt[-1500:]}")
        if not re.search(r"(?i)(timestep too small|transient op failed|analysis failed)", txt):
            return txt
    raise RuntimeError(f"ngspice convergence problem in {net.name}:\n{txt[-1500:]}")


def _job_key(job: dict) -> str:
    j = {k: v for k, v in job.items() if k not in ("tag", "meta")}
    return hashlib.sha256((json.dumps(j, sort_keys=True, default=float) + Path(__file__).read_text(encoding="utf-8")
                           + Path(rsw.__file__).read_text(encoding="utf-8")).encode()).hexdigest()[:24]


def run_point(job: dict) -> dict:
    """Wrapper: optional cache (env CW_RFCHAIN_CACHE=1, keyed on the job and on this script and run_rf_switch.py)
    and failure capture (a point that does not converge is reported, never silently dropped)."""
    cache = RAW_DIR / "cache" / f"{_job_key(job)}.json" if os.environ.get("CW_RFCHAIN_CACHE") == "1" else None
    if cache is not None and cache.exists():
        r = json.loads(cache.read_text())
        r["tag"] = job["tag"]
        return r
    try:
        r = _run_point(job)
    except Exception as e:     # noqa: BLE001  - reported as a FAILED point in the results
        return {"tag": job["tag"], "I_D1_mA": job["i_ser_mA"], "failed": str(e)[-600:]}
    if cache is not None:
        cache.parent.mkdir(exist_ok=True)
        cache.write_text(json.dumps(r))
    return r


def _run_point(job: dict) -> dict:
    """One quasi-static ramp point: calibrate the series sink so I(D1) = target, then transient + FFT."""
    tag = job["tag"]
    net = NET_DIR / f"{tag}.cir"
    i_ser, i_sh_each, p = job["i_ser_mA"], job["i_sh_tot_mA"] / 3 * 1e-3, job["p_dBm"]
    sink, vsh_ic = i_ser * 1e-3, None
    args = (job["choke"], job["pa_card"], job["l56"], job["cap"], job["lay"])
    if job["mode"] == "chain":
        for _ in range(2):
            net.write_text(chain_netlist(tag, job["card"], sink, i_sh_each, p, None, *args, analysis="op"))
            ov = rsw._op_values(ngspice(net))
            vsh_ic = ov.get("v(vsh)")
            if i_ser > 0.05:
                sink += i_ser * 1e-3 - ov.get("i(vamd1)", 0.0)
    net.write_text(chain_netlist(tag, job["card"], sink, i_sh_each, p, vsh_ic, *args, analysis="tran", mode=job["mode"]))
    ngspice(net)
    w = rsw.read_wrdata(RAW_DIR / f"tr_{tag}.txt")
    out = {"tag": tag, "I_D1_mA": i_ser}
    for node in ("jant", "p2", "lpfin"):
        c = rsw.harmonics(w["time"], w[f"v({node})"], nh=NH)
        cp = rsw.harmonics(w["time"], w[f"v({node})"], t_end=w["time"][-1] - 40 * T0, nh=NH)
        out[node] = {**{f"H{k}": [float(c[k].real), float(c[k].imag)] for k in range(1, NH + 1)},
                     "settle_dH1_dB": float(rsw.db(c[1]) - rsw.db(cp[1])), "settle_dH2_dB": float(rsw.db(c[2]) - rsw.db(cp[2]))}
    (RAW_DIR / f"tr_{tag}.txt").unlink(missing_ok=True)    # raw transients are large; results keep the phasors
    return out


_ISH_CACHE: dict = {}


def i_sh(i_ser_mA: float) -> float:
    """Cached run_rf_switch.i_sh_for_series (about 0.6 s per call; the same ramp points recur for every card)."""
    k = round(i_ser_mA, 9)
    if k not in _ISH_CACHE:
        _ISH_CACHE[k] = rsw.i_sh_for_series(i_ser_mA)
    return _ISH_CACHE[k]


def cplx(v):
    return complex(v[0], v[1])


def ramp_points() -> tuple[list[float], float, float]:
    i_on, i_sh_on = rs.steering(rs.v_ctl_of_code(np.array([255])))
    i_on, i_sh_on = float(np.asarray(i_on).ravel()[0]), float(np.asarray(i_sh_on).ravel()[0])
    low = list(np.geomspace(0.3, 10.0, 8))
    high = list(np.linspace(10.0, i_on, 27)[1:-1])
    return [float(x) for x in low + high], i_on, i_sh_on


def p_dbm(v):      # peak volts on 50 ohm -> dBm
    return 10 * math.log10(abs(v) ** 2 / (2 * 50) / 1e-3)


# ============================================================================= main
def main() -> int:
    if not NGSPICE.exists():
        print(f"BLOCKED: ngspice not found at {NGSPICE}")
        return 2
    for p in (NET_DIR, RAW_DIR):
        p.mkdir(parents=True, exist_ok=True)
    for old in NET_DIR.glob("*.cir"):
        old.unlink()
    t_start = time.time()
    l56 = {"L56": fit_inductor(S2P_L56), "L33": fit_inductor(S2P_L33)}
    l560 = fit_inductor(S2P_L560, fit_freqs=HARM[:3])
    chokes = {"murata_typ": l560, "minSRF_270MHz": choke_minsrf()}
    lpf = lpf_tables(l56)
    mc = lpf_monte_carlo()
    bs = pa.bias_spread()
    nom = bs["nominal"]
    cards = {"nominal": rpa.gp_card(pa.dev("beta"), pa.dev("VBE_V"), nom["Ic_A"], nom["Vce_V"] - pa.dev("VBE_V"))}
    bmin = pa.bias_point(50.0, 0.80)
    cards["Ic_min"] = rpa.gp_card(50.0, 0.80, bmin["Ic_A"], bmin["Vce_V"] - 0.80)
    pts, i_on, i_sh_on = ramp_points()
    all_pts = pts + [i_on]

    def job(tag, card_key, i_ser, p_key, choke="murata_typ", pa_key="nominal", cap="nom", lay="nom", mode="chain"):
        return {"tag": tag, "card": DIODES[card_key], "i_ser_mA": i_ser,
                "i_sh_tot_mA": i_sh_on if i_ser >= i_on - 1e-9 else i_sh(i_ser),
                "p_dBm": P_SW[p_key], "choke": chokes[choke], "pa_card": None if pa_key == "linear" else cards[pa_key],
                "l56": l56, "cap": CAP[cap], "lay": LAYOUT[lay], "mode": mode,
                "meta": dict(card=card_key, p=p_key, choke=choke, pa=pa_key, cap=cap, lay=lay, mode=mode)}

    jobs = []
    # stage 1: every diode card, the full ramp (>= 32 points + ON), worst level, nominal passives / PA
    for ck in DIODES:
        for k, i in enumerate(all_pts):
            jobs.append(job(f"s1_{ck}_{k:02d}", ck, i, "worst"))
    # nominal level for the DS-05 nominal card and the TI card
    for ck in (f"TT{TT_DS05_MAX * 1e9:.2f}n_CJ2p", "TI_1N4148_TLC555LIB"):
        for k, i in enumerate(all_pts):
            jobs.append(job(f"s1n_{ck}_{k:02d}", ck, i, "nom"))
    results = run_jobs(jobs)
    stage1 = summarise(results, jobs)

    # stage 2: corners around the worst point of the worst card
    worst_card = max(stage1["per_card_worst"], key=lambda k: stage1["per_card_worst"][k]["H2_rel_on_dBc"])
    kw = stage1["per_card_worst"][worst_card]["index"]
    near = list(range(len(pts)))    # every corner runs the whole ramp (H3..H5 may peak elsewhere than H2)
    jobs2 = []
    corner_set = [("minSRF_270MHz", "nominal", "nom", "nom"), ("murata_typ", "Ic_min", "nom", "nom"),
                  ("murata_typ", "nominal", "hi", "hi"), ("murata_typ", "nominal", "lo", "lo"),
                  ("minSRF_270MHz", "Ic_min", "hi", "hi")]
    for ci, (ch, pk, cp_, ly) in enumerate(corner_set):
        for k in near + [len(pts)]:
            jobs2.append(job(f"s2_c{ci}_{k:02d}", worst_card, all_pts[k], "worst", ch, pk, cp_, ly))
    # stage 3: in-phase bound at the worst point (switch H2 through a linear PA; PA-only from a clean source)
    for k in (kw, len(pts)):
        jobs2.append(job(f"s3_lin_{k:02d}", worst_card, all_pts[k], "worst", pa_key="linear"))
    res2 = run_jobs(jobs2)
    # PA-only: clean source at the same fundamental as the PA input in the chain at the worst point
    r_kw = next(r for r in results if r["tag"] == f"s1_{worst_card}_{kw:02d}")
    r_on = next(r for r in results if r["tag"] == f"s1_{worst_card}_{len(pts):02d}")
    v_in = abs(cplx(r_kw["p2"]["H1"]))
    # available power that gives the same |V(p2)|: PA input is ~50 ohm, so E = 2 |V| (approximate, reported)
    p_clean = p_dbm(v_in)  # available power of a 50 ohm source whose open-circuit EMF is 2 |V|
    pa_only = run_jobs([{**job("s3_paonly", worst_card, all_pts[kw], "worst", mode="clean"), "p_dBm": p_clean}])[0]
    corners = corner_summary(res2, jobs2, results, worst_card, kw, len(pts))
    h1_on = abs(cplx(r_on["jant"]["H1"]))
    lin_kw = next(r for r in res2 if r["tag"] == f"s3_lin_{kw:02d}")
    lin_on = next(r for r in res2 if r["tag"] == f"s3_lin_{len(pts):02d}")
    # linear-PA chain has a different gain: normalise the switch-only H2 to its own ON carrier
    sw_part = abs(cplx(lin_kw["jant"]["H2"])) / abs(cplx(lin_on["jant"]["H1"]))
    pa_part = abs(cplx(pa_only["jant"]["H2"])) / abs(cplx(pa_only["jant"]["H1"])) * \
        abs(cplx(r_kw["jant"]["H1"])) / h1_on
    bound = {"point_I_D1_mA": all_pts[kw], "card": worst_card,
             "switch_H2_through_linear_PA_rel_on_dBc": float(rsw.db(sw_part)),
             "PA_only_H2_rel_on_dBc": float(rsw.db(pa_part)),
             "PA_only_source_dBm": p_clean,
             "in_phase_bound_dBc": float(rsw.db(sw_part + pa_part)),
             "coherent_chain_dBc": stage1["per_card_worst"][worst_card]["H2_rel_on_dBc"]}
    worst_nonlinear = max(bound["in_phase_bound_dBc"], bound["coherent_chain_dBc"], corners["worst_dBc"])
    lpf_fit_pen = max(0.0, -lpf["fit_vs_S2P_dB_at_2f0"])    # fitted LPF rejects more than the S2P cascade -> penalty
    final = worst_nonlinear + lpf_fit_pen - mc["delta_p1_dB"]
    summary = {
        "final_worst_H2_at_J_ANT_dBc": final, "limit_dBc": LIMIT_dBc, "margin_dB": LIMIT_dBc - final,
        "composition": {"worst_nonlinear_dBc (max of coherent stage1, corners, in-phase bound)": worst_nonlinear,
                        "LPF fit vs S2P penalty dB": lpf_fit_pen, "LPF Monte Carlo P1 rejection loss dB": -mc["delta_p1_dB"]},
        "worst_card": worst_card, "worst_point_I_D1_mA": all_pts[kw], "ramp_points": len(pts),
        "ON_carrier_J_ANT_dBm_worst_level": p_dbm(h1_on),
        "PASS": bool(final <= LIMIT_dBc), "failed_points": FAILED, "LPF_variant": LPF,
        "LPF_IL_f0_dB_S2P_nominal": -lpf["S2P"]["S21_dB"][0], "LPF_RL_f0_dB_S2P_nominal": lpf["S2P"]["RL_f0_dB"],
        "LPF_IL_f0_MC_max_dB": mc["IL_f0_max_dB"], "LPF_group_delay_f0_ns": lpf["group_delay_f0_ns"]}
    # every harmonic H2..H5 (Message 15 item 2): worst over stage 1 (all cards, both levels) and all corners
    # (both choke SRF corners), plus the LPF fit error at that harmonic when the fitted LPF rejects more than the S2P.
    fe = {e["harmonic"]: e["dS21_dB"] for e in lpf["fit_error_vs_S2P"]}
    harm = {}
    for h in range(2, NH + 1):
        v = max(stage1["worst_by_harmonic_all_cards_levels_dBc"][f"H{h}"], corners["worst_by_harmonic_dBc"][f"H{h}"])
        v += max(0.0, -fe[h])
        if h == 2:
            v = max(v, final)
        v = max(v, stage1["worst_by_harmonic_with_60dB_LPF_ceiling_dBc"][f"H{h}"])
        harm[f"H{h}"] = {"worst_dBc": v, "vs_-40_dBc_spec": "PASS" if v <= SPEC_ALL_dBc else "FAIL",
                         "vs_-46_dBc_target": "PASS" if v <= LIMIT_dBc else "FAIL", "LPF_fit_error_dB": fe[h]}
    summary["harmonics_J_ANT"] = harm
    summary["LPF_fit_valid (|error| <= 1 dB at 2f0..5f0)"] = bool(lpf["fit_error_max_abs_dB_H2..H5"] <= 1.0)
    summary["PASS"] = bool(not FAILED and summary["PASS"] and all(x["vs_-46_dBc_target"] == "PASS" for x in harm.values())
                           and summary["LPF_fit_valid (|error| <= 1 dB at 2f0..5f0)"])
    out = {"status": "SIMULATED (ngspice-47 chain transient + scikit-rf S2P cascade); NOT MEASURED",
           "run_utc": time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()), "runtime_s": round(time.time() - t_start, 1),
           "lpf_variant": LPF, "models": {"LPF_inductor_fits (LQW18AN56NG00, LQW18AN33NJ10)": l56, "LQW2BASR56J00_fit": l560, "choke_minSRF": chokes["minSRF_270MHz"],
                      "diode_cards": DIODES, "TT_DS05_max_s (form b, ln 20)": TT_DS05_MAX, "TT_DS05_max_s (form a, ln 2)": TT_DS05_MAX_A, "PA_cards_CONCEPTUAL": cards,
                      "cap_corners_ASSUMED": CAP, "layout_corners_ASSUMED": LAYOUT,
                      "levels_dBm_at_switch": P_SW},
           "lpf": lpf, "lpf_monte_carlo": mc, "stage1": stage1, "stage2_corners": corners, "in_phase_bound": bound,
           "summary": summary}
    RES_DIR.mkdir(exist_ok=True)
    keep_examples(worst_card, kw, len(pts))
    (RES_DIR / "rf_chain_sim.json").write_text(json.dumps(out, indent=1, default=float))
    plot(stage1, out)
    print(json.dumps(summary, indent=1))
    if FAILED:
        print(f"BLOCKED: {len(FAILED)} points did not converge (listed in failed_points)")
        return 2
    return 0 if summary["PASS"] else 1


def keep_examples(card: str, kw: int, kon: int) -> list[str]:
    """Copy representative netlists (worst H2 point, ON point, min-SRF corner) to results/ (netlists/ is git-ignored)."""
    import shutil
    kept = []
    for src, dst in ((f"s1_{card}_{kw:02d}.cir", "example_worst_H2_point.cir"),
                     (f"s1_{card}_{kon:02d}.cir", "example_ON_point.cir"),
                     (f"s2_c0_{kw:02d}.cir", "example_minSRF_choke_corner.cir")):
        if (NET_DIR / src).exists():
            shutil.copyfile(NET_DIR / src, RES_DIR / dst)
            kept.append(dst)
    return kept


def run_jobs(jobs: list[dict]) -> list[dict]:
    n = max(1, min(int(os.environ.get("CW_JOBS", os.cpu_count() or 4)), 12))
    with cf.ThreadPoolExecutor(n) as ex:
        res = list(ex.map(run_point, jobs))
    for r, j in zip(res, jobs):
        r["meta"] = j["meta"]
        if "failed" in r:
            FAILED.append({"tag": r["tag"], "error": r["failed"]})
    return [r for r in res if "failed" not in r]


FAILED: list = []


def summarise(results, jobs) -> dict:
    groups: dict = {}
    for r in results:
        key = ("nom" if r["tag"].startswith("s1n_") else "worst", r["meta"]["card"])
        groups.setdefault(key, []).append(r)
    per = {}
    rows = {}
    for (lvl, ck), rr in groups.items():
        rr.sort(key=lambda r: r["tag"])
        on = rr[-1]
        h1_on = abs(cplx(on["jant"]["H1"]))
        h1_on_in = abs(cplx(on["p2"]["H1"]))
        h1_on_lpf = abs(cplx(on["lpfin"]["H1"]))
        tab = [{"I_D1_mA": r["I_D1_mA"],
                "H2_J_ANT_rel_on_dBc": float(rsw.db(abs(cplx(r["jant"]["H2"])) / h1_on)),
                **{f"H{k}_J_ANT_rel_on_dBc": float(rsw.db(abs(cplx(r["jant"][f"H{k}"])) / h1_on)) for k in range(3, NH + 1)},
                "fund_J_ANT_rel_on_dB": float(rsw.db(abs(cplx(r["jant"]["H1"])) / h1_on)),
                "H2_PA_in_rel_on_dBc": float(rsw.db(abs(cplx(r["p2"]["H2"])) / h1_on_in)),
                # LPF credited with at most the 60 dB credible-rejection ceiling (filter_synthesis ASSUMPTIONS)
                **{f"H{k}_ceiling60_rel_on_dBc": float(rsw.db(abs(cplx(r["lpfin"][f"H{k}"])) / h1_on_lpf) - CEIL_dB)
                   for k in range(2, NH + 1)},
                "settle_dH2_dB": r["jant"]["settle_dH2_dB"]} for r in rr]
        rows[f"{lvl}/{ck}"] = tab
        if lvl == "worst":
            k = int(np.argmax([t["H2_J_ANT_rel_on_dBc"] for t in tab]))
            per[ck] = {"H2_rel_on_dBc": tab[k]["H2_J_ANT_rel_on_dBc"], "index": k, "I_D1_mA": tab[k]["I_D1_mA"],
                       "H2_PA_in_rel_on_dBc_at_that_point": tab[k]["H2_PA_in_rel_on_dBc"],
                       "ON_J_ANT_dBm": p_dbm(h1_on), "ON_H2_dBc": tab[-1]["H2_J_ANT_rel_on_dBc"],
                       "max_abs_settle_dH2_dB": float(max(abs(t["settle_dH2_dB"]) for t in tab)),
                       **{f"worst_H{h}_rel_on_dBc": float(max(t[f"H{h}_J_ANT_rel_on_dBc"] for t in tab))
                          for h in range(3, NH + 1)}}
    worst_h = {f"H{h}": float(max(t[f"H{h}_J_ANT_rel_on_dBc"] for tab in rows.values() for t in tab))
               for h in range(2, NH + 1)}
    worst_c = {f"H{h}": float(max(t[f"H{h}_ceiling60_rel_on_dBc"] for tab in rows.values() for t in tab))
               for h in range(2, NH + 1)}
    return {"rows": rows, "per_card_worst": per, "worst_by_harmonic_all_cards_levels_dBc": worst_h,
            "worst_by_harmonic_with_60dB_LPF_ceiling_dBc": worst_c}


def corner_summary(res2, jobs2, stage1_results, card, kw, kon) -> dict:
    out = {}
    worst = -999.0
    by = {}
    for r in res2:
        m = re.match(r"s2_c(\d+)_(\d+)", r["tag"])
        if m:
            by.setdefault(int(m.group(1)), {})[int(m.group(2))] = r
    for ci, d in by.items():
        on = d[kon]
        h1 = abs(cplx(on["jant"]["H1"]))
        vals = {k: float(rsw.db(abs(cplx(r["jant"]["H2"])) / h1)) for k, r in d.items() if k != kon}
        hk = {f"H{h}": float(max(rsw.db(abs(cplx(r["jant"][f"H{h}"])) / h1) for r in d.values()))
              for h in range(2, NH + 1)}
        meta = on["meta"]
        out[f"choke={meta['choke']}, PA={meta['pa']}, cap={meta['cap']}, layout={meta['lay']}"] = {
            "H2_rel_on_dBc_by_point": vals, "worst_dBc": max(vals.values()), "ON_J_ANT_dBm": p_dbm(h1),
            "worst_by_harmonic_dBc": hk}
        worst = max(worst, max(vals.values()))
        for h, v in hk.items():
            out.setdefault("worst_by_harmonic_dBc", {})[h] = max(out.get("worst_by_harmonic_dBc", {}).get(h, -999.0), v)
    out["worst_dBc"] = worst
    return out


def plot(stage1, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.5))
    for key, tab in stage1["rows"].items():
        x = [t["I_D1_mA"] for t in tab]
        ax[0].plot(x, [t["H2_J_ANT_rel_on_dBc"] for t in tab], ".-", lw=0.8, ms=3, label=key)
        ax[1].plot(x, [t["H2_PA_in_rel_on_dBc"] for t in tab], ".-", lw=0.8, ms=3)
    ax[0].axhline(LIMIT_dBc, color="r", ls="--", label="-46 dBc")
    ax[0].set_title("H2 at J_ANT rel. full-ON carrier (chain, coherent)", fontsize=9)
    ax[1].set_title("H2 at PA input (switch output) rel. ON", fontsize=9)
    for a in ax:
        a.set_xlabel("series diode current I_D1 (mA)")
        a.set_ylabel("dBc")
        a.grid(alpha=0.3)
    ax[0].legend(fontsize=5, ncol=2)
    fig.suptitle(f"RK-31 real-model re-run (SIMULATED, ngspice-47) - final worst "
                 f"{out['summary']['final_worst_H2_at_J_ANT_dBc']:.1f} dBc", fontsize=10)
    fig.tight_layout()
    fig.savefig(RES_DIR / "rf_chain_h2_ramp.png", dpi=130)


if __name__ == "__main__":
    sys.exit(main())
