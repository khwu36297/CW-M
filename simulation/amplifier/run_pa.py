"""2SC3355 shunt-series feedback PA - circuit simulation in ngspice-47.

Status of outputs: SIMULATED (ngspice-47) with a CONCEPTUAL device model. No 2SC3355 SPICE or S2P model
with a citable source was found (ngspice-47 examples searched; web search found no vendor card), so:
  (a) small-signal: the SAME linear hybrid-pi model as calculations/pa_study.amp_sparams() written as a
      native SPICE netlist (R, L, C, VCCS) and solved with the ngspice `.sp` analysis (50 ohm ports)
      over 100 kHz - 3 GHz, nominal and all 32 x 2 ASSUMED corners -> gain, S11, S22, K, mu vs Python;
  (b) large-signal: a Gummel-Poon card labelled CONCEPTUAL, with IS/BF/VAF/RB/RE/CJC/TF fitted to
      pa_study's ASSUMED beta, VBE, fT, Cmu, rb, VA (no IKF/ISE/XTF - real roll-off unknown).
      DC bias point, `.sp` of the linearised GP stage (K, mu), and transient at 146.85 MHz with FFT:
      gain compression (P1dB), H2/H3 at the level-scheme drive, Ic/Vce/dissipation, worst-case output.

Run from repo root:  py simulation/amplifier/run_pa.py
Tool path: env CW_NGSPICE (default ~/tools/ngspice-47/...). Exit code 2 = BLOCKED.
"""
from __future__ import annotations

import itertools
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
import pa_study as pa  # noqa: E402  (CALCULATED reference model)

NET_DIR = HERE / "netlists"
RES_DIR = HERE / "results"
RAW_DIR = RES_DIR / "raw"
NGSPICE = Path(os.environ.get("CW_NGSPICE", Path.home() / "tools/ngspice-47/Spice64/bin/ngspice_con.exe"))

F0 = float(pa.F0)
T0 = 1 / F0
Z0 = 50.0
VT = pa.VT
TEMP_C = 300.0 - 273.15          # pa_study uses VT at 300 K
D = pa.DESIGN
LPF = {"IL_dB": 0.759, "rej_2f0_dB": 37.1, "rej_3f0_dB": 72.9, "credible_ceiling_dB": 60.0,
       "source": "calculations/output/filter_synthesis.json, LPF-C7 realistic_snapped (CALCULATED)"}
SPUR_TARGET_dBc = -46.0
G_NOM_dB = float(20 * np.log10(abs(pa.amp_sparams(np.array([F0]), pa.bias_spread()["nominal"]["Ic_A"])[0, 1, 0])))
SW_IL_dB = 0.82       # switch IL used by the level scheme (P0.1 report value; P0.2 code-255 IL 0.68 nom / 0.98 worst)
RFC_DCR_ASSUMED = D.get("rfc_dcr_ohm", 1.0)     # S0.2: LQW2BASR56J00L DCR 1.9 ohm (ES listing)


class Blocked(RuntimeError):
    pass


def run_tool(cmd, cwd, timeout=300):
    r = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"{cmd[0]} failed ({r.returncode}):\n{(r.stdout + r.stderr)[-2000:]}")
    return r.stdout + r.stderr


def ngspice(netlist: Path, cwd: Path = RAW_DIR) -> str:
    if not NGSPICE.exists():
        raise Blocked(f"ngspice not found at {NGSPICE} (set CW_NGSPICE)")
    cwd.mkdir(parents=True, exist_ok=True)
    src = netlist.read_text()
    for v in (None, "1e-11", "3e-12", "3e-11"):      # first-step retry (see rf_switch runner)
        if v is not None:
            netlist.write_text(re.sub(r"^tran \S+", f"tran {v}", src, flags=re.M))
        txt = run_tool([str(NGSPICE), "-b", str(netlist)], cwd)
        if not re.search(r"(?i)(timestep too small|transient op failed|analysis failed)", txt):
            return txt
    raise RuntimeError(f"ngspice convergence problem in {netlist.name}:\n{txt[-1500:]}")


def ngspice_version() -> str | None:
    if not NGSPICE.exists():
        return None
    r = subprocess.run([str(NGSPICE), "-v"], capture_output=True, text=True, timeout=60)
    m = re.search(r"ngspice-\S+", r.stdout + r.stderr)
    return m.group(0) if m else "unknown"


def read_wrdata(path: Path) -> dict:
    lines = path.read_text().splitlines()
    names = lines[0].split()
    data = np.loadtxt(lines[1:], ndmin=2)
    return {n: data[:, i] for i, n in enumerate(names)}


def read_sp(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """wrdata of S_1_1 S_2_1 S_1_2 S_2_2 (no vecnames): f, re, im triples."""
    lines = path.read_text().splitlines()
    if lines and re.search(r"[A-Za-z]", lines[0].replace("e+", "").replace("e-", "")):
        lines = lines[1:]                       # header from 'set wr_vecnames'
    a = np.loadtxt(lines, ndmin=2)
    f = a[:, 0]
    single = a.shape[1] == 9                    # 'set wr_singlescale': f, (re, im) x 4
    s = np.zeros((len(f), 2, 2), complex)
    for k, (i, j) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1))):
        c = 1 + 2 * k if single else 3 * k + 1
        s[:, i, j] = a[:, c] + 1j * a[:, c + 1]
    return f, s


def harmonics(t, v, n_per=40, t_end=None, nh=4, spp=256):
    t_end = t[-1] if t_end is None else t_end
    tt = t_end - n_per / F0 + np.arange(n_per * spp) / (spp * F0)
    c = np.fft.rfft(np.interp(tt, t, v)) / (n_per * spp) * 2
    return np.array([c[0] / 2] + [c[k * n_per] for k in range(1, nh + 1)])


def db(x):
    return 20 * np.log10(np.maximum(np.abs(x), 1e-30))


def dbm_from_vpk(v):
    return 10 * np.log10(np.abs(v) ** 2 / (2 * Z0) / 1e-3)


# =========================================================================== (a) hybrid-pi .sp
def zc_lines(name, a, b, C):
    return f"C{name} {a} {name}_m {C:g}\nL{name} {name}_m {b} {D['C_esl_H']:g}\n"


def hybrid_pi_netlist(tag: str, ic: float, dv: dict, d: dict, topology="feedback",
                      sweep="dec 50 1e5 3e9") -> str:
    """Element-for-element transcription of pa_study.amp_sparams (nodes in, out, bx, b, bi, ei, e, x, c)."""
    bare = topology == "bare"
    gm = max(ic, 1e-12) / VT
    rpi = dv["beta"] / gm
    cpi = max(gm / (2 * np.pi * dv["fT_Hz"]) - dv["Cmu_F"], 0.05e-12)
    ro = dv["VA_V"] / max(ic, 1e-12)
    rth = d["R1_ohm"] * d["R2_ohm"] / (d["R1_ohm"] + d["R2_ohm"])
    lr = d["L_rfc_H"]
    cp = 1 / ((2 * np.pi * d["rfc_srf_Hz"]) ** 2 * lr)
    rq = 2 * np.pi * F0 * lr / d["rfc_Q"]
    s = (f"* CONCEPTUAL hybrid-pi 2SC3355 stage ({topology}), Ic={ic * 1e3:.4g} mA, {tag}\n"
         f"* dv={ {k: float(v) for k, v in dv.items() if k in ('beta', 'fT_Hz', 'Cmu_F', 'rb_ohm', 'Le_H', 'Lb_H', 'VA_V')} }\n"
         "V1 in 0 dc 0 ac 1 portnum 1 z0 50\nV2 out 0 dc 0 ac 0 portnum 2 z0 50\n"
         + zc_lines("in", "in", "bx", d["Cin_F"]) +
         f"Rstab bx b {1e-3 if bare else d['Rstab_ohm']:g}\nRth b 0 {rth:.9g}\n"
         f"Rbb b bl {dv['rb_ohm']:g}\nLbb bl bi {dv['Lb_H']:g}\n"
         f"Rpi bi ei {rpi:.9g}\nCpi bi ei {cpi:.9g}\nCmu bi c {dv['Cmu_F']:g}\nRo c ei {ro:.9g}\n"
         f"Gm c ei bi ei {gm:.9g}\n"
         f"Ree ei el 0.2\nLee el e {dv['Le_H']:g}\n"
         f"RE1 e x {1e-3 if bare else d['RE1_ohm']:g}\nRE2 x 0 {d['RE2_ohm']:g}\n" + zc_lines("ce", "x", "0", d["CE_F"]) +
         ("" if bare else f"Rf c fx {d['Rf_ohm']:g}\n" + zc_lines("f", "fx", "bx", d["Cf_F"])) +
         f"Lrfc c r1 {lr:g}\nRq r1 r2 {rq:.9g}\nCp c r2 {cp:.9g}\nRdamp r2 0 {d['R_rfc_series_ohm'] if d['R_rfc_series_ohm'] > 0 else 1e-6:g}\n"
         + zc_lines("out", "c", "out", d["Cout_F"]) +
         f".sp {sweep} 0\n.control\nrun\nwrdata sp_{tag}.txt S_1_1 S_2_1 S_1_2 S_2_2\nquit\n.endc\n.end\n")
    return s


def run_hybrid(tag, ic, dv, d=None, topology="feedback", sweep="dec 50 1e5 3e9", keep=True):
    d = dict(D) | (d or {})
    dvf = {k: v["nominal"] for k, v in pa.DEVICE_ASSUMED.items()} | (dv or {})
    net = (NET_DIR if keep else NET_DIR / "corners") / f"hpi_{tag}.cir"
    net.parent.mkdir(parents=True, exist_ok=True)
    net.write_text(hybrid_pi_netlist(tag, ic, dvf, d, topology, sweep))
    ngspice(net)
    return read_sp(RAW_DIR / f"sp_{tag}.txt")


def part_a() -> dict:
    bs = pa.bias_spread()
    ic_nom = bs["nominal"]["Ic_A"]
    f, s = run_hybrid("nominal_feedback", ic_nom, {})
    sp = pa.amp_sparams(f, ic_nom)
    st, stp = pa.stability(s), pa.stability(sp)
    f1, s1 = run_hybrid("nominal_feedback_f0", ic_nom, {}, sweep=f"lin 1 {F0:.9g} {F0:.9g}")
    sp1 = pa.amp_sparams(np.array([F0]), ic_nom)
    at_f0 = {}
    for name, (i, j) in {"S21": (1, 0), "S11": (0, 0), "S22": (1, 1), "S12": (0, 1)}.items():
        at_f0[name] = {"ngspice_dB": float(db(s1[0, i, j])), "python_dB": float(db(sp1[0, i, j]))}
    st1, stp1 = pa.stability(s1), pa.stability(sp1)
    at_f0["K"] = {"ngspice": float(st1["K"][0]), "python": float(stp1["K"][0])}
    at_f0["mu"] = {"ngspice": float(st1["mu"][0]), "python": float(stp1["mu"][0])}
    band = f >= 1e6
    wide = {"max_abs_dS_dB_1MHz_3GHz": {n: float(np.max(np.abs(db(s[band, i, j]) - db(sp[band, i, j]))))
                                       for n, (i, j) in {"S21": (1, 0), "S11": (0, 0), "S22": (1, 1), "S12": (0, 1)}.items()},
            "max_complex_diff": float(np.max(np.abs(s[band] - sp[band]))),
            "K_min_1MHz_3GHz": {"ngspice": float(np.min(st["K"][band])), "python": float(np.min(stp["K"][band]))},
            "mu_min_1MHz_3GHz": {"ngspice": float(np.min(st["mu"][band])), "python": float(np.min(stp["mu"][band]))},
            "mu_min_10MHz_3GHz": {"ngspice": float(np.min(st["mu"][f >= 10e6])), "python": float(np.min(stp["mu"][f >= 10e6]))}}
    # corners (32 device corners x Ic min/max), feedback stage; plus bare CE nominal
    kmin, mumin, mu10 = np.inf, np.inf, np.inf
    g0 = []
    for ic in (bs["Ic_min_A"], bs["Ic_max_A"]):
        for k, c in enumerate(pa.corner_sets()):
            tag = f"corner_{'icmin' if ic == bs['Ic_min_A'] else 'icmax'}_{k:02d}"
            fc, sc = run_hybrid(tag, ic, c, keep=False, sweep="dec 30 1e5 3e9")
            stc = pa.stability(sc)
            kmin = min(kmin, float(np.min(stc["K"])))
            mumin = min(mumin, float(np.min(stc["mu"])))
            mu10 = min(mu10, float(np.min(stc["mu"][fc >= 10e6])))
            g0.append(float(db(np.interp(F0, fc, np.abs(sc[:, 1, 0])))))
    py_corner = pa.stability_study(np.logspace(5, np.log10(3e9), 450), (bs["Ic_min_A"], bs["Ic_max_A"]),
                                   {"feedback": ("feedback", {})})["feedback"]
    fb, sb = run_hybrid("nominal_bare", ic_nom, {}, topology="bare")
    stb = pa.stability(sb)
    return {"Ic_nominal_A": ic_nom, "at_f0_nominal": at_f0, "wideband_nominal": wide,
            "corners_feedback": {"ngspice": {"K_min": kmin, "mu_min": mumin, "mu_min_10MHz_3GHz": mu10,
                                             "S21_f0_range_dB": [min(g0), max(g0)]},
                                 "python": {"K_min": py_corner["K_min"], "mu_min": py_corner["mu_min"],
                                            "mu_min_10MHz_3GHz": py_corner["mu_min_10MHz_3GHz"],
                                            "S21_f0_range_dB": list(py_corner["S21_at_f0_dB_range"])}},
            "bare_CE_nominal_ngspice": {"K_min": float(np.min(stb["K"])), "mu_min": float(np.min(stb["mu"]))},
            "_curves": (f, s, sp)}


# =========================================================================== (b) Gummel-Poon
def gp_card(beta: float, vbe: float, ic: float, vcb: float) -> dict:
    """CONCEPTUAL Gummel-Poon parameters matched to pa_study ASSUMED small-signal values at the bias point."""
    dv = {k: v["nominal"] for k, v in pa.DEVICE_ASSUMED.items()}
    vaf = dv["VA_V"]
    is_ = ic / (math.exp(vbe / VT) * (1 + vcb / vaf))
    mjc, vjc = 0.33, 0.75
    cjc = dv["Cmu_F"] * (1 + vcb / vjc) ** mjc            # so that Cmu(Vcb) = 0.6 pF
    cje, vje, mje, fc = 1.5e-12, 0.8, 0.4, 0.5
    v = vbe
    cje_fwd = cje / (1 - fc) ** (1 + mje) * (1 - fc * (1 + mje) + mje * v / vje) if v > fc * vje else cje / (1 - v / vje) ** mje
    gm = ic / VT
    tf = (gm / (2 * math.pi * dv["fT_Hz"]) - dv["Cmu_F"] - cje_fwd) / gm
    return {"IS": is_, "BF": beta, "NF": 1.0, "VAF": vaf, "BR": 1.0, "RB": dv["rb_ohm"], "RE": 0.2, "RC": 1.0,
            "CJE": cje, "VJE": vje, "MJE": mje, "CJC": cjc, "VJC": vjc, "MJC": mjc, "FC": fc, "TF": tf, "TR": 1e-9}


def card_str(p: dict) -> str:
    return " ".join(f"{k}={v:.6g}" for k, v in p.items())


def gp_netlist(tag: str, card: dict, mode: str, p_dBm: float = -30.0, tstop=5e-6) -> str:
    dv = {k: v["nominal"] for k, v in pa.DEVICE_ASSUMED.items()}
    lr = D["L_rfc_H"]
    cp = 1 / ((2 * np.pi * D["rfc_srf_Hz"]) ** 2 * lr)
    rp = 2 * np.pi * F0 * lr * D["rfc_Q"]
    E = math.sqrt(8 * Z0 * 1e-3 * 10 ** (p_dBm / 10))
    if mode == "sp":
        src = "V1 in 0 dc 0 ac 1 portnum 1 z0 50\nV2 out 0 dc 0 ac 0 portnum 2 z0 50\n"
        ctl = ("op\nprint @q1[ic] @q1[ib] v(c) v(eint) v(bint)\n"
               f"sp dec 50 1e6 3e9\nwrdata sp_{tag}.txt S_1_1 S_2_1 S_1_2 S_2_2\n"
               f"sp lin 1 {F0:.9g} {F0:.9g}\nwrdata spf0_{tag}.txt S_1_1 S_2_1 S_1_2 S_2_2\n")
    else:
        src = f"Vs src 0 dc 0 SIN(0 {E:.9g} {F0:.9g})\nRs src in 50\nRL out 0 50\n"
        ctl = ("save v(out) v(c) v(eint) v(bint) i(vcc) @q1[ic] @q1[ib]\n"
               f"tran {T0 / 128:.6g} {tstop:.6g} 0 {T0 / 128:.6g}\n"
               f"wrdata tr_{tag}.txt v(out) v(c) v(eint) v(bint) i(vcc) @q1[ic] @q1[ib]\n")
    return (f"* 2SC3355 feedback PA, CONCEPTUAL Gummel-Poon card (ASSUMED parameters), {tag}\n"
            f"* Pavail {p_dBm} dBm (tran)\n"
            f"VCC vcc 0 DC {D['Vcc_V']}\nRrfcs vcc xs {D['R_rfc_series_ohm']}\nCdec1 xs 0 100n\nCdec2 xs 0 100p\n"
            f"Lrfc xs r1 {lr:g}\nRdcr r1 c {RFC_DCR_ASSUMED}\nRp xs c {rp:.6g}\nCp xs c {cp:.6g}\n"
            f"R1 vcc b {D['R1_ohm']}\nR2 b 0 {D['R2_ohm']}\n" + src +
            zc_lines("in", "in", "bx", D["Cin_F"]) + f"Rstab bx b {D['Rstab_ohm']}\n"
            f"Lb b bint {dv['Lb_H']:g}\nQ1 c bint eint QCONC\nLe eint e {dv['Le_H']:g}\n"
            f"RE1 e x {D['RE1_ohm']}\nRE2 x 0 {D['RE2_ohm']}\n" + zc_lines("ce", "x", "0", D["CE_F"]) +
            f"Rf c fx {D['Rf_ohm']}\n" + zc_lines("f", "fx", "bx", D["Cf_F"]) + zc_lines("out", "c", "out", D["Cout_F"]) +
            f".model QCONC NPN({card_str(card)})\n"
            f".options temp={TEMP_C:.4f} tnom={TEMP_C:.4f} reltol=1e-5 vntol=1e-9\n"
            f".control\nset wr_singlescale\nset wr_vecnames\noption numdgt=10\n{ctl}quit\n.endc\n.end\n")


def _op(txt):
    return {m.group(1).lower(): float(m.group(2)) for m in re.finditer(r"^\s*(\S+)\s*=\s*([-+0-9.eE]+)\s*$", txt, re.M)}


def run_tran(tag, card, p_dBm):
    net = NET_DIR / "tran" / f"gp_{tag}.cir"
    net.parent.mkdir(exist_ok=True)
    net.write_text(gp_netlist(tag, card, "tran", p_dBm))
    ngspice(net)
    w = read_wrdata(RAW_DIR / f"tr_{tag}.txt")
    t = w["time"]
    c = harmonics(t, w["v(out)"])
    cp = harmonics(t, w["v(out)"], t_end=t[-1] - 100 * T0)
    m = t > t[-1] - 40 * T0
    tu = np.linspace(t[-1] - 40 * T0, t[-1], 40 * 256, endpoint=False)
    ic = np.interp(tu, t, w["@q1[ic]"]); ib = np.interp(tu, t, w["@q1[ib]"])
    vce = np.interp(tu, t, w["v(c)"] - w["v(eint)"]); vbe = np.interp(tu, t, w["v(bint)"] - w["v(eint)"])
    p_out = float(dbm_from_vpk(c[1]))
    return {"Pin_avail_dBm": p_dBm, "Pout_dBm": p_out, "gain_dB": p_out - p_dBm,
            "H2_dBc": float(db(c[2] / c[1])), "H3_dBc": float(db(c[3] / c[1])), "H4_dBc": float(db(c[4] / c[1])),
            "Ic_avg_mA": float(np.mean(ic) * 1e3), "Vce_avg_V": float(np.mean(vce)), "Vce_min_V": float(np.min(vce)),
            "Vce_max_V": float(np.max(vce)), "Ic_min_mA": float(np.min(ic) * 1e3),
            "P_transistor_mW": float(np.mean(ic * vce + ib * vbe) * 1e3),
            "I_supply_mA": float(-np.mean(np.interp(tu, t, w["i(vcc)"])) * 1e3),
            "settling_dPout_dB": float(db(c[1]) - db(cp[1])), "settling_dH2_dB": float(db(c[2]) - db(cp[2]))}


def part_b(level: dict) -> dict:
    bs = pa.bias_spread()
    nom = bs["nominal"]
    vcb_nom = nom["Vce_V"] - pa.dev("VBE_V")
    cards = {"nominal": gp_card(pa.dev("beta"), pa.dev("VBE_V"), nom["Ic_A"], vcb_nom)}
    bmin = pa.bias_point(50.0, 0.80)
    cards["Ic_min (beta 50, VBE 0.80)"] = gp_card(50.0, 0.80, bmin["Ic_A"], bmin["Vce_V"] - 0.80)
    out = {"cards_CONCEPTUAL": cards, "python_bias": {"nominal": nom, "Ic_min": bmin}}
    for name, card in cards.items():
        tag = "nom" if name == "nominal" else "icmin"
        net = NET_DIR / f"gp_sp_{tag}.cir"
        net.write_text(gp_netlist(tag, card, "sp"))
        ov = _op(ngspice(net))
        f, s = read_sp(RAW_DIR / f"sp_{tag}.txt")
        _, s0 = read_sp(RAW_DIR / f"spf0_{tag}.txt")
        st = pa.stability(s)
        st0 = pa.stability(s0)
        ic = ov.get("@q1[ic]", float("nan"))
        vce = ov.get("v(c)", float("nan")) - ov.get("v(eint)", float("nan"))
        rec = {"dc_op": {"Ic_mA": ic * 1e3, "Ib_mA": ov.get("@q1[ib]", float("nan")) * 1e3, "Vce_V": vce,
                         "VBE_int_V": ov.get("v(bint)", float("nan")) - ov.get("v(eint)", float("nan")),
                         "P_transistor_mW": ic * vce * 1e3},
               "sp_at_f0": {"S21_dB": float(db(s0[0, 1, 0])), "S11_dB": float(db(s0[0, 0, 0])),
                            "S22_dB": float(db(s0[0, 1, 1])), "S12_dB": float(db(s0[0, 0, 1])),
                            "K": float(st0["K"][0]), "mu": float(st0["mu"][0])},
               "K_min_1MHz_3GHz": float(np.min(st["K"])), "mu_min_1MHz_3GHz": float(np.min(st["mu"])),
               "f_at_mu_min_Hz": float(f[int(np.argmin(st["mu"]))])}
        levels = sorted(set([-25.0, -20.0, -15.0, -10.0, -6.0, -4.0, -2.0, 0.0, 2.0, 4.0, 6.0, 8.0, 10.0, 12.0]
                            + [round(level["pa_in_nominal_dBm"], 2), -1.0, round(level["pa_in_worst_dBm"], 2)]))
        if name != "nominal":
            levels = sorted(set([-25.0, -10.0, -4.0, 0.0, 2.0, 4.0, 6.0, 8.0, 10.0, 12.0,
                                 round(level["pa_in_nominal_dBm"], 2), round(level["pa_in_worst_dBm"], 2)]))
        sweep = [run_tran(f"{tag}_{p:+.2f}dBm".replace("+", "p").replace("-", "m"), card, p) for p in levels]
        g0 = sweep[0]["gain_dB"]
        pin = np.array([r_["Pin_avail_dBm"] for r_ in sweep])
        gain = np.array([r_["gain_dB"] for r_ in sweep])
        comp = g0 - gain
        p1 = None
        idx = np.where(comp >= 1.0)[0]
        if len(idx):
            i = idx[0]
            x0, x1, y0, y1 = pin[i - 1], pin[i], comp[i - 1], comp[i]
            pin1 = x0 + (1.0 - y0) / (y1 - y0) * (x1 - x0)
            p1 = {"Pin_1dB_dBm": float(pin1), "Pout_1dB_dBm": float(pin1 + g0 - 1.0)}
        by = {r_["Pin_avail_dBm"]: r_ for r_ in sweep}
        rec.update({"sweep": sweep, "small_signal_gain_tran_dB": g0, "P1dB": p1,
                    "Psat_at_+12dBm_in_dBm": by[12.0]["Pout_dBm"],
                    "at_level_scheme_nominal": by[round(level["pa_in_nominal_dBm"], 2)],
                    "at_level_scheme_worst_max": by[round(level["pa_in_worst_dBm"], 2)]})
        if -1.0 in by:
            rec["at_minus1dBm"] = by[-1.0]
        out[name] = rec
    return out


def _at_pout(sweep, pout, key):
    x = np.array([r_["Pout_dBm"] for r_ in sweep]); y = np.array([r_[key] for r_ in sweep])
    o = np.argsort(x)
    return float(np.interp(pout, x[o], y[o]))


def level_inputs() -> dict:
    sc = pa.level_scheme(SW_IL_dB, G_NOM_dB, 3.0)
    pa_out_nom = sc["level_at_pa_output_dBm"]
    up = sc["upper_tolerances_dB"]
    pa_in_nom = pa_out_nom - G_NOM_dB
    pa_in_worst = pa_in_nom + up["adf4351"] + up["passive_losses"] + up["pad"]
    return {"pa_out_nominal_dBm": pa_out_nom, "pa_in_nominal_dBm": pa_in_nom, "pa_in_worst_dBm": pa_in_worst,
            "J_ANT_worst_max_level_scheme_dBm": sc["worst_case_max_dBm_arithmetic"],
            "lpf_IL_level_scheme_dB": pa.LEVEL_ASSUMED["lpf_il_dB"],
            "pa_gain_nominal_dB": G_NOM_dB, "switch_IL_dB": SW_IL_dB,
            "note": "PA input = setpoint + LPF IL allowance (design_parameters lpf_il_dB; 1.5 dB since ECR-013) - nominal gain; worst = + ADF 3 + passive 1 + pad 0.3 dB"}


# =========================================================================== output
def plots(a, b):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    f, s, sp = a["_curves"]
    st, stp = pa.stability(s), pa.stability(sp)
    fig, ax = plt.subplots(2, 1, figsize=(8, 7), sharex=True)
    for (i, j), n in (((1, 0), "S21"), ((0, 0), "S11"), ((1, 1), "S22")):
        ax[0].semilogx(f / 1e6, db(s[:, i, j]), label=f"{n} ngspice .sp")
        ax[0].semilogx(f / 1e6, db(sp[:, i, j]), "--", lw=0.8, label=f"{n} Python")
    ax[0].set_ylabel("dB"); ax[0].grid(alpha=0.3); ax[0].legend(fontsize=7)
    ax[0].set_title("SIMULATED ngspice-47 .sp vs CALCULATED: CONCEPTUAL hybrid-pi 2SC3355 feedback stage", fontsize=8)
    ax[1].semilogx(f / 1e6, st["K"], label="K ngspice"); ax[1].semilogx(f / 1e6, stp["K"], "--", lw=0.8, label="K Python")
    ax[1].semilogx(f / 1e6, st["mu"], label="mu ngspice"); ax[1].semilogx(f / 1e6, stp["mu"], "--", lw=0.8, label="mu Python")
    ax[1].axhline(1, color="r", lw=0.6); ax[1].set_ylim(0, 5); ax[1].set_xlabel("MHz"); ax[1].grid(alpha=0.3); ax[1].legend(fontsize=7)
    for x in ax:
        x.axvline(F0 / 1e6, color="k", lw=0.5, ls=":")
    fig.tight_layout(); fig.savefig(RES_DIR / "pa_smallsignal_ngspice_vs_python.png", dpi=120); plt.close(fig)

    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    for name in ("nominal", "Ic_min (beta 50, VBE 0.80)"):
        sw = b[name]["sweep"]
        pin = [r["Pin_avail_dBm"] for r in sw]
        ax[0].plot(pin, [r["Pout_dBm"] for r in sw], "-o", ms=3, label=f"Pout {name}")
        ax[0].plot(pin, [r["gain_dB"] for r in sw], ":", label=f"gain {name}")
        ax[1].plot(pin, [r["H2_dBc"] for r in sw], "-o", ms=3, label=f"H2 {name}")
        ax[1].plot(pin, [r["H3_dBc"] for r in sw], "-s", ms=3, label=f"H3 {name}")
    ax[0].set_title("SIMULATED ngspice-47, CONCEPTUAL Gummel-Poon card", fontsize=8)
    ax[1].set_title("harmonics at PA output (before LPF)", fontsize=8)
    for x in ax:
        x.set_xlabel("available input power (dBm)"); x.grid(alpha=0.3); x.legend(fontsize=7)
    ax[0].set_ylabel("dBm / dB"); ax[1].set_ylabel("dBc")
    fig.tight_layout(); fig.savefig(RES_DIR / "pa_large_signal_sweep.png", dpi=120); plt.close(fig)


def write_csv(a, b):
    rows = ["block,quantity,condition,calculated,simulated,abs_diff,pct_diff,tool"]

    def add(q, cond, calc, sim):
        d = sim - calc
        rows.append(f"pa,{q},{cond},{calc:.4f},{sim:.4f},{d:.4f},{abs(d) / abs(calc) * 100 if calc else float('nan'):.2f},ngspice-47")
    for k in ("S21", "S11", "S22", "S12"):
        add(f"{k}_dB", "f0 hybrid-pi nominal", a["at_f0_nominal"][k]["python_dB"], a["at_f0_nominal"][k]["ngspice_dB"])
    add("K", "f0 hybrid-pi nominal", a["at_f0_nominal"]["K"]["python"], a["at_f0_nominal"]["K"]["ngspice"])
    add("mu", "f0 hybrid-pi nominal", a["at_f0_nominal"]["mu"]["python"], a["at_f0_nominal"]["mu"]["ngspice"])
    c = a["corners_feedback"]
    add("K_min", "64 corners 100kHz-3GHz", c["python"]["K_min"], c["ngspice"]["K_min"])
    add("mu_min_10MHz_3GHz", "64 corners", c["python"]["mu_min_10MHz_3GHz"], c["ngspice"]["mu_min_10MHz_3GHz"])
    n = b["nominal"]
    pb = b["python_bias"]["nominal"]
    add("Ic_mA", "DC nominal GP", pb["Ic_A"] * 1e3, n["dc_op"]["Ic_mA"])
    add("Vce_V", "DC nominal GP", pb["Vce_V"], n["dc_op"]["Vce_V"])
    add("P_transistor_mW", "DC nominal GP", pb["P_transistor_W"] * 1e3, n["dc_op"]["P_transistor_mW"])
    add("S21_dB", "f0 GP linearised .sp", 6.87, n["sp_at_f0"]["S21_dB"])
    add("gain_dB", "tran -25 dBm GP", 6.87, n["small_signal_gain_tran_dB"])
    (RES_DIR / "pa_comparison.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")


def main() -> int:
    if not NGSPICE.exists():
        print(f"BLOCKED: ngspice missing at {NGSPICE}. Set CW_NGSPICE. No results written.")
        return 2
    for p in (NET_DIR, RAW_DIR):
        p.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    level = level_inputs()
    a = part_a(); print(f"(a) small-signal done {time.time() - t0:.1f} s")
    b = part_b(level); print(f"(b) large-signal done {time.time() - t0:.1f} s")
    plots(a, b)
    write_csv(a, b)
    n, m = b["nominal"], b["Ic_min (beta 50, VBE 0.80)"]
    worst_pa_out = max(n["at_level_scheme_worst_max"]["Pout_dBm"], m["at_level_scheme_worst_max"]["Pout_dBm"])
    psat = max(n["Psat_at_+12dBm_in_dBm"], m["Psat_at_+12dBm_in_dBm"])
    h_nom = n["at_level_scheme_nominal"]
    h_wc = [r for r in (n["at_level_scheme_worst_max"], m["at_level_scheme_worst_max"])]
    after = lambda r, k, rej: r[k] - min(rej, LPF["credible_ceiling_dB"])
    summary = {
        "small_signal_hybrid_pi_S21_f0_dB": a["at_f0_nominal"]["S21"]["ngspice_dB"],
        "K_min_corners_ngspice": a["corners_feedback"]["ngspice"]["K_min"],
        "mu_min_10MHz_3GHz_corners_ngspice": a["corners_feedback"]["ngspice"]["mu_min_10MHz_3GHz"],
        "GP_S21_f0_dB": n["sp_at_f0"]["S21_dB"], "GP_K_min": min(n["K_min_1MHz_3GHz"], m["K_min_1MHz_3GHz"]),
        "GP_mu_min": min(n["mu_min_1MHz_3GHz"], m["mu_min_1MHz_3GHz"]),
        "GP_Ic_mA": n["dc_op"]["Ic_mA"], "GP_Vce_V": n["dc_op"]["Vce_V"], "GP_P_transistor_mW": n["dc_op"]["P_transistor_mW"],
        "P1dB_out_dBm_nominal": (n["P1dB"] or {}).get("Pout_1dB_dBm"),
        "P1dB_out_dBm_Ic_min": (m["P1dB"] or {}).get("Pout_1dB_dBm"),
        "H2_dBc_nominal_drive": h_nom["H2_dBc"], "H3_dBc_nominal_drive": h_nom["H3_dBc"],
        "H2_after_LPF_dBc_nominal": after(h_nom, "H2_dBc", LPF["rej_2f0_dB"]),
        "H3_after_LPF_dBc_nominal": after(h_nom, "H3_dBc", LPF["rej_3f0_dB"]),
        "H2_after_LPF_dBc_worst": max(after(r, "H2_dBc", LPF["rej_2f0_dB"]) for r in h_wc),
        "H3_after_LPF_dBc_worst": max(after(r, "H3_dBc", LPF["rej_3f0_dB"]) for r in h_wc),
        "PA_out_at_worst_drive_dBm": worst_pa_out,
        "J_ANT_at_worst_drive_dBm (LPF 0.759 dB)": worst_pa_out - LPF["IL_dB"],
        "J_ANT_at_worst_drive_dBm (LPF IL allowance)": worst_pa_out - pa.LEVEL_ASSUMED["lpf_il_dB"],
        "Psat_PA_out_dBm (+12 dBm in)": psat, "J_ANT_absolute_cap_dBm": psat - LPF["IL_dB"],
        # stricter: add the excess gain of the highest-gain hybrid-pi corner over nominal (small-signal, conservative)
        "J_ANT_worst_incl_max_corner_gain_dBm": worst_pa_out - LPF["IL_dB"]
                                                 + max(0.0, a["corners_feedback"]["ngspice"]["S21_f0_range_dB"][1] - G_NOM_dB),
        "level_scheme": level,
        "matched_output_comparison_vs_python_quasistatic": {
            "nominal @ PA out 4.0 dBm": {"H2_sim": _at_pout(n["sweep"], 4.0, "H2_dBc"), "H3_sim": _at_pout(n["sweep"], 4.0, "H3_dBc"),
                                         "H2_python": -42.5, "H3_python": -59.4},
            "Ic_min @ PA out 9.3 dBm": {"H2_sim": _at_pout(m["sweep"], 9.3, "H2_dBc"), "H3_sim": _at_pout(m["sweep"], 9.3, "H3_dBc"),
                                        "H2_python": -30.0, "H3_python": -38.6},
            "python_source": "calculations/output/pa_study.json harmonics_quasi_static_CONCEPTUAL"},
    }
    summary["pass"] = {
        "K_gt_1_all_corners": summary["K_min_corners_ngspice"] > 1,
        "mu_gt_1_10MHz_3GHz_all_corners": summary["mu_min_10MHz_3GHz_corners_ngspice"] > 1,
        "GP_K_mu_gt_1": summary["GP_K_min"] > 1 and summary["GP_mu_min"] > 1,
        "gain_within_1dB_of_6p9": abs(summary["GP_S21_f0_dB"] - 6.87) <= 1.0,
        "harmonics_after_LPF_le_-46dBc_worst": max(summary["H2_after_LPF_dBc_worst"], summary["H3_after_LPF_dBc_worst"]) <= SPUR_TARGET_dBc,
        "J_ANT_worst_le_8p3dBm_level_scheme": summary["J_ANT_at_worst_drive_dBm (LPF 0.759 dB)"] <= 8.3 + 1e-9,
        "J_ANT_worst_plus_U_le_10dBm": summary["J_ANT_at_worst_drive_dBm (LPF 0.759 dB)"] + 1.0 <= 10.0,
        "J_ANT_worst_plus_corner_gain_plus_U_le_10dBm": summary["J_ANT_worst_incl_max_corner_gain_dBm"] + 1.0 <= 10.0,
    }
    summary["pass"] = {k: bool(v) for k, v in summary["pass"].items()}
    a.pop("_curves")
    out = {"status": "SIMULATED (ngspice-47) with a CONCEPTUAL device model (ASSUMED hybrid-pi / ASSUMED Gummel-Poon "
                     "card); NOT a 2SC3355 vendor model; NOT MEASURED",
           "tool_versions": {"ngspice": {"path": str(NGSPICE), "version": ngspice_version()}},
           "model_provenance": {
               "hybrid_pi": "calculations/pa_study.py DEVICE_ASSUMED / DESIGN (ASSUMED) transcribed element-for-element",
               "gummel_poon": "CONCEPTUAL card derived in run_pa.gp_card() from the same ASSUMED beta, VBE, fT, Cmu, rb, VA; "
                              "CJE 1.5 pF/VJE 0.8/MJE 0.4, MJC 0.33/VJC 0.75, TR 1 ns, RC 1 ohm are further ASSUMPTIONS; "
                              "no IKF/ISE/ITF/XTF (high-injection, low-current beta and fT roll-off not modelled)",
               "search": "No 2SC3355 model in ngspice-47 examples (grep); web search 2026-12-16 found no citable vendor "
                         "SPICE card (NEC/Renesas/CEL NE856 datasheet pages could not be fetched)",
               "passives": {"RFC_large_signal": (f"Murata LQW2BASR56J00L (ES 0160-0958-7): {D['L_rfc_H'] * 1e9:.0f} nH, DCR {RFC_DCR_ASSUMED} ohm "
                                                   f"(ES listing), SRF {D['rfc_srf_Hz'] / 1e6:.0f} MHz (ES listing), Rp for Q={D['rfc_Q']:g} @ f0 (ASSUMED)"),
                            "decoupling": "100 nF + 100 pF at the RFC cold end (10 uF omitted: only affects < 100 kHz, keeps tran short)"},
               "LPF": LPF},
           "summary": summary, "a_smallsignal_hybrid_pi": a, "b_large_signal_gummel_poon": b,
           "runtime_s": time.time() - t0}
    (RES_DIR / "pa_sim.json").write_text(json.dumps(out, indent=2, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)),
                                         encoding="utf-8")
    print(json.dumps(summary, indent=2, default=float))
    print(f"total {time.time() - t0:.1f} s")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Blocked as e:
        print(f"BLOCKED: {e}")
        sys.exit(2)
