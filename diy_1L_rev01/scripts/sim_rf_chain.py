"""MOD2 RF chain: PIN switch bias/IL/isolation, Q1/Q2 DC + Rollett K, large-signal output,
harmonics at the antenna port, CW envelope / OBW.  ngspice-47 with surrogate transistor models.

Transistor models are SURROGATE Gummel-Poon models fitted to datasheet headline numbers
(2N5109: fT ~1.2 GHz, Cob <=3.5 pF, hFE 40-120; MRF4427: ~1 W class, fT ~1.5 GHz assumed).
They are not vendor models: every RF number from them is SIMULATED (surrogate) only.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import design as D
import spice
from sim_filters import style, COL

ROOT = Path(__file__).resolve().parents[1]
PLOTS = ROOT / "sim" / "plots"
P = D.PAR

MODELS = """
.model Q2N5109 NPN(IS=2e-14 BF=80 VAF=60 IKF=0.35 ISE=5e-14 NE=1.6 BR=4 RB=8 RBM=3 RE=0.35 RC=1.2
+ CJE=9p VJE=0.75 MJE=0.35 CJC=3.2p VJC=0.6 MJC=0.4 TF=0.115n XTF=2 ITF=0.4 VTF=10 TR=5n)
.model QMRF4427 NPN(IS=1e-13 BF=50 VAF=50 IKF=0.8 ISE=2e-13 NE=1.6 BR=4 RB=3 RBM=1 RE=0.15 RC=0.6
+ CJE=35p VJE=0.75 MJE=0.35 CJC=9p VJC=0.6 MJC=0.4 TF=0.18n XTF=2 ITF=1 VTF=10 TR=8n)
* QMRF4427 name kept; parameters = 2SC1970 surrogate (fT ~ 700 MHz, Cob ~ 9 pF, 1 W at 175 MHz class)
.model Q2N3904 NPN(IS=6.734f XTI=3 EG=1.11 VAF=74.03 BF=416.4 NE=1.259 ISE=6.734f IKF=66.78m
+ XTB=1.5 BR=.7371 NC=2 ISC=0 IKR=0 RC=1 CJC=3.638p MJC=.3085 VJC=.75 FC=.5 CJE=4.493p MJE=.2593
+ VJE=.75 TR=239.5n TF=301.2p ITF=.4 VTF=4 XTF=2 RB=10)
.model DPIN D(IS=2.52n N=1.752 RS=0.568 CJO=4p M=0.4 VJ=0.75 TT=20n BV=100 IBV=100u)  ; 1N4148 (onsemi-like)
.model DZ62 D(IS=1e-12 N=1.5 RS=1 BV=6.2 IBV=5m)
"""

V = {  # MOD2 values (PROPOSED unless noted)
    "Ca": 8.2e-12, "C1": 33e-12, "C2": 33e-12, "Ck": 2.2e-12,
    "RFC": P["RFC_L"], "R_pullup": 10e3, "R_emit_drv": 220.0, "R_z": 220.0,
    "Rb1": 1200.0, "Rb2": 100.0, "Re1": 8.2, "Rdec1": 10.0,
    "pad_shunt": 150.0, "pad_series": 39.0,
    "Rbias2": 1800.0, "Rtrim2": 190.0, "Re2": 10.0, "Rdec2": 4.7,
    "R_base_ser": 10.0, "R_base_sh": 47.0, "R_fb": 330.0, "R_coll_ser": 10.0,
}


def rfc(name, a, b):
    """0.47 uH molded RFC with SRF 450 MHz and Q 30."""
    L = P["RFC_L"]
    c = 1 / ((2 * math.pi * P["RFC_SRF"]) ** 2 * L)
    r = D.W0 * L / P["RFC_Q"]
    return f"LF{name} {a} f{name}m {L}\nRF{name} f{name}m {b} {r:.3f}\nCF{name} {a} {b} {c:.3e}\n"


def capl(name, a, b, c, l=None):
    l = P["L_lead_shunt_C"] if l is None else l
    return f"C{name} {a} c{name}m {c}\nLC{name} c{name}m {b} {l}\n"


def resl(name, a, b, r, l=None):
    l = P["L_lead_R"] if l is None else l
    return f"R{name} {a} r{name}m {r}\nLR{name} r{name}m {b} {l}\n"


# ------------------------------------------------------------------ PIN switch
def switch_net(vctl_on, vctl_off, d1_ac=None, d2_ac=None):
    """Switch between BPF output node 'swin' and Q1 input 'swout'. If d*_ac given, diodes are
    replaced by linear models for AC analysis (R for ON, C||R for OFF)."""
    n = ""
    n += "V12 v12 0 12\n"
    n += resl("Z", "v12", "vmid", V["R_z"]) + "DZ 0 vmid DZ62\n"
    n += capl("MID1", "vmid", "0", 100e-9) + capl("MID2", "vmid", "0", 1e-9)
    n += capl("BLK1", "swin", "swa", 1e-9, P["L_lead_series_C"])
    n += rfc("204", "swa", "abias") + resl("201", "abias", "v12", V["R_pullup"])
    n += capl("208", "abias", "0", 1e-9)
    n += rfc("205", "swb", "vmid")
    if d1_ac is None:
        n += "D201 swb swa DPIN\nD202 swb swc DPIN\n"
    else:
        n += d1_ac.format(a="swb", k="swa", n="1") + d2_ac.format(a="swb", k="swc", n="2")
    n += capl("211", "swc", "0", 1e-9) + resl("204b", "swc", "v12", V["R_pullup"])
    n += f"VC1 ctl1 0 {vctl_on}\nVC2 ctl2 0 {vctl_off}\n"
    n += "R217 ctl1 b3 2k\nQ203 abias b3 e3 Q2N3904\nR202 e3 0 {}\n".format(V["R_emit_drv"])
    n += "R219 ctl2 b4 2k\nQ204 swc b4 e4 Q2N3904\nR206 e4 0 {}\n".format(V["R_emit_drv"])
    n += capl("BLK2", "swb", "swout", 1e-9, P["L_lead_series_C"])
    return n


PIN_ON = "RD{n}a {a} {n}x 3.9\nLD{n} {n}x {k} 4n\n"           # 1N4148: rd 2.3 + RS 0.6 + ~1 ohm @10 mA, DO-35 lead L
PIN_OFF = "CD{n}a {a} {n}x 1.6p\nRD{n}p {a} {n}x 100k\nLD{n} {n}x {k} 4n\n"   # 1N4148 Cj at -5.8 V


def sim_switch():
    out = {}
    for state, (v1, v2) in {"ON": (3.10, 0.0), "OFF": (0.0, 3.10)}.items():
        net = switch_net(v1, v2) + "VS swin 0 0\nRL swout 0 50\n" + MODELS
        r = spice.run(f"sw_dc_{state}", net, ["i(VS)", "v(swa)", "v(swb)", "v(swc)", "v(vmid)",
                                              "v(e3)", "v(e4)"], ".op")
        # .op with wrdata gives a single point; use device currents via collector currents
        out[state] = {"V_swa": float(r["v(swa)"][0]) if r["v(swa)"].ndim else float(r["v(swa)"]),
                      "V_swb": float(np.atleast_1d(r["v(swb)"])[0]),
                      "V_swc": float(np.atleast_1d(r["v(swc)"])[0]),
                      "V_mid": float(np.atleast_1d(r["v(vmid)"])[0]),
                      "Ic_Q203_mA": float(np.atleast_1d(r["v(e3)"])[0] / V["R_emit_drv"] * 1e3),
                      "Ic_Q204_mA": float(np.atleast_1d(r["v(e4)"])[0] / V["R_emit_drv"] * 1e3)}
    # AC: IL (ON) and isolation (OFF), 50 ohm ports
    ac = {}
    for state, (d1, d2) in {"ON": (PIN_ON, PIN_OFF), "OFF": (PIN_OFF, PIN_ON)}.items():
        net = (switch_net(3.1 if state == "ON" else 0, 0 if state == "ON" else 3.1, d1, d2)
               + "VS src 0 dc 0 ac 2\nRS src swin 50\nRL swout 0 50\n" + MODELS)
        r = spice.run(f"sw_ac_{state}", net, ["v(swout)", "v(swin)"],
                      ".ac lin 801 50meg 450meg", complex_out=True)
        f = r["x"]
        j = np.argmin(abs(f - D.F0))
        ac[state] = {"f": f, "s21": r["v(swout)"], "s11": r["v(swin)"] - 1,
                     "S21_dB": float(20 * np.log10(abs(r["v(swout)"][j]))),
                     "S11_dB": float(20 * np.log10(abs(r["v(swin)"][j] - 1)))}
    out["IL_ON_dB"] = -ac["ON"]["S21_dB"]
    out["RL_ON_dB"] = -ac["ON"]["S11_dB"]
    out["ISO_OFF_dB"] = -ac["OFF"]["S21_dB"]
    # drive curve: diode current vs control voltage (DC sweep)
    net = switch_net(0, 0) .replace("VC1 ctl1 0 0", "VC1 ctl1 0 0") + "VS swin 0 0\nRL swout 0 50\n" + MODELS
    r = spice.run("sw_sweep", net, ["v(e3)"], ".dc VC1 0 3.3 0.05")
    out["sweep"] = {"vctl": r["x"].tolist(), "Ic_Q203_mA": (r["v(e3)"] / V["R_emit_drv"] * 1e3).tolist()}
    return out, ac


# ------------------------------------------------------------------ amplifier stages
def q1_stage(port_in="p1", port_out="p2"):
    n = "V15 v15 0 15\n"
    n += resl("210", "v15", "v15f", V["Rdec1"]) + capl("213", "v15f", "0", 100e-9) + capl("214", "v15f", "0", 1e-9)
    n += capl("212", port_in, "q1b", 1e-9, P["L_lead_series_C"])
    n += resl("207", "v15", "q1b", V["Rb1"]) + resl("208", "q1b", "0", V["Rb2"])
    lt = P["L_lead_TO39"]
    n += f"LB1 q1b q1bi {lt}\nLC1 q1c q1ci {lt}\nLE1 q1e q1ei {lt}\nQ201 q1ci q1bi q1ei Q2N5109\n"
    n += resl("209", "q1e", "0", V["Re1"], 2e-9)
    n += rfc("206", "q1c", "v15f")
    n += capl("215", "q1c", "padi", 1e-9, P["L_lead_series_C"])
    n += resl("211", "padi", "0", V["pad_shunt"]) + resl("212", "padi", "pado", V["pad_series"])
    n += resl("213", "pado", "0", V["pad_shunt"])
    n += f"Rpo pado {port_out} 1e-3\n"
    return n


def q2_stage(cin, lin, cout, lout, port_in="p1", port_out="p2", rtrim=None):
    rtrim = V["Rtrim2"] if rtrim is None else rtrim
    lp = P["L_lead_DIP_pin"]
    n = "V12 v12 0 12\n"
    n += f"Rpi {port_in} q2in 1e-3\n"
    n += capl("216", "q2in", "0", cin)
    n += f"L207 q2in l207m {lin}\nR207q l207m q2bb {D.W0*lin/P['Q_aircoil']:.4f}\n"
    n += capl("217", "q2bb", "q2bs", 1e-9, P["L_lead_series_C"])
    # stabilisation (found by K/mu search, sim/rf_chain.json): base series R, base shunt RC,
    # collector->base RC feedback, collector series R, extra emitter bypass
    n += resl("SB", "q2bs", "q2b", V["R_base_ser"])
    n += resl("SH", "q2b", "shm", V["R_base_sh"]) + capl("SH", "shm", "0", 1e-9)
    n += resl("FB", "q2c", "fbm", V["R_fb"]) + capl("FB", "fbm", "q2b", 1e-9, P["L_lead_series_C"])
    n += resl("214", "v12", "q2bias", V["Rbias2"]) + resl("RV", "q2bias", "0", rtrim)
    n += capl("218", "q2bias", "0", 100e-9)
    n += rfc("208", "q2b", "q2bias")
    # DIP adapter: 2 base pins, 2 collector pins, 4 emitter pins in parallel
    n += f"LB2 q2b q2bi 5n\nLC2 q2c q2ci 5n\nLE2 q2e q2ei 4n\nQ202 q2ci q2bi q2ei QMRF4427\n"
    n += resl("215", "q2e", "0", V["Re2"], 2e-9)
    n += capl("219", "q2e", "0", 1e-9) + capl("220", "q2e", "0", 1e-9) + capl("221", "q2e", "0", 100e-12)
    n += capl("EB", "q2e", "0", 100e-9)
    n += resl("216", "v12", "v12f", V["Rdec2"]) + capl("222", "v12f", "0", 100e-9) + capl("223", "v12f", "0", 1e-9)
    n += rfc("209", "q2c", "v12f")
    n += resl("CS", "q2c", "q2cs", V["R_coll_ser"])
    n += capl("225", "q2cs", "0", cout)
    n += f"L210 q2cs l210m {lout}\nR210q l210m q2m {D.W0*lout/P['Q_aircoil']:.4f}\n"
    n += capl("226", "q2m", port_out, 1e-9, P["L_lead_series_C"])
    return n


def sparams(name, stage, f1=10e6, f2=1.6e9):
    """Two AC runs -> S11 S21 S12 S22 (50 ohm)."""
    fwd = stage + "VS s1 0 dc 0 ac 2\nRS s1 p1 50\nRL p2 0 50\n" + MODELS
    rev = stage + "VS s2 0 dc 0 ac 2\nRS s2 p2 50\nRL p1 0 50\n" + MODELS
    a = spice.run(name + "_f", fwd, ["v(p1)", "v(p2)"], f".ac dec 200 {f1} {f2}", complex_out=True)
    b = spice.run(name + "_r", rev, ["v(p2)", "v(p1)"], f".ac dec 200 {f1} {f2}", complex_out=True)
    S11, S21 = a["v(p1)"] - 1, a["v(p2)"]
    S22, S12 = b["v(p2)"] - 1, b["v(p1)"]
    det = S11 * S22 - S12 * S21
    K = (1 - abs(S11) ** 2 - abs(S22) ** 2 + abs(det) ** 2) / (2 * abs(S12 * S21))
    mu = (1 - abs(S11) ** 2) / (abs(S22 - np.conj(S11) * det) + abs(S12 * S21))
    return a["x"], S11, S21, S12, S22, K, mu


def op_point(name, stage, probes):
    net = stage + "RS0 p1 0 50\nRL0 p2 0 50\n" + MODELS
    r = spice.run(name, net, probes, ".op")
    return {p: float(np.atleast_1d(r[p])[0]) for p in probes}


def tune_q2_input():
    best = None
    for cin in [c * 1e-12 for c in (15, 18, 22, 27, 33, 39, 47, 56, 68)]:
        for lin in np.arange(10e-9, 80e-9, 5e-9):
            st = q2_stage(cin, lin, 6.8e-12, 100e-9)
            net = st + "VS s1 0 dc 0 ac 2\nRS s1 p1 50\nRL p2 0 50\n" + MODELS
            r = spice.run("q2_tune_in", net, ["v(p1)"], f".ac lin 1 {D.F0} {D.F0}", complex_out=True)
            rl = -20 * np.log10(abs(r["v(p1)"][0] - 1))
            if best is None or rl > best[0]:
                best = (rl, cin, lin)
    return best


def tune_q2_output(cin, lin):
    """Pick E12 shunt C + coil L for maximum large-signal output (transient, +8 dBm drive)."""
    best = None
    for cout in [c * 1e-12 for c in (3.3, 4.7, 5.6, 6.8, 8.2, 10, 12)]:
        for lout in np.arange(60e-9, 161e-9, 20e-9):
            p, _ = large_signal(cin, lin, cout, lout, pin_dbm=8.0, tstop=120e-9, name="q2_tune_out")
            if best is None or p > best[0]:
                best = (p, cout, lout)
    return best


def large_signal(cin, lin, cout, lout, pin_dbm, tstop=200e-9, name="q2_ls", full=False):
    """Sine source (50 ohm) into the Q2 stage; returns output fundamental power (dBm) and harmonics (dBc)."""
    va = math.sqrt(2 * 50 * 10 ** (pin_dbm / 10) / 1e3) * 2   # open-circuit amplitude
    st = q2_stage(cin, lin, cout, lout)
    net = st + f"VS s1 0 dc 0 sin(0 {va:.4f} {D.F0})\nRS s1 p1 50\nRL p2 0 50\n" + MODELS
    T = 1 / D.F0
    nper = 10
    tstart = tstop - nper * T
    step = T / 128
    r = spice.run(name, net, ["v(p2)", "i(V12)"],
                  f".tran {step:.4e} {tstop:.4e} {tstart:.4e} {step:.4e}")
    t, v = r["x"], r["v(p2)"]
    tu = np.linspace(tstart, tstart + nper * T, nper * 128, endpoint=False)
    vu = np.interp(tu, t, v)
    sp = np.fft.rfft(vu) / len(vu) * 2
    harm = [abs(sp[nper * h]) for h in range(1, 11)]
    p1 = 10 * np.log10(harm[0] ** 2 / 2 / 50 * 1e3)
    dbc = [20 * np.log10(h / harm[0] + 1e-15) for h in harm]
    if full:
        idc = -float(np.mean(np.interp(tu, t, r["i(V12)"])))
        return p1, dbc, idc
    return p1, dbc


def chain_large_signal(cin, lin, cout, lout, pin_dbm):
    """Switch(ON) -> Q1 -> pad -> Q2 large-signal: output fundamental and harmonics."""
    va = math.sqrt(2 * 50 * 10 ** (pin_dbm / 10) / 1e3) * 2
    sw = switch_net(3.1, 0.0)
    q1 = q1_stage("swout", "q2p")
    q2 = q2_stage(cin, lin, cout, lout, "q2p", "p2").replace("V12 v12 0 12\n", "")
    net = (sw + q1 + q2 + f"VS s1 0 dc 0 sin(0 {va:.4f} {D.F0})\nRS s1 swin 50\nRL p2 0 50\n" + MODELS)
    T = 1 / D.F0
    nper, tstop = 10, 300e-9
    tstart = tstop - nper * T
    step = T / 128
    r = spice.run("chain_ls", net, ["v(p2)", "v(q1c)", "i(V12)", "i(V15)"],
                  f".tran {step:.4e} {tstop:.4e} {tstart:.4e} {step:.4e}")
    t, v = r["x"], r["v(p2)"]
    tu = np.linspace(tstart, tstart + nper * T, nper * 128, endpoint=False)
    vu = np.interp(tu, t, v)
    sp = np.fft.rfft(vu) / len(vu) * 2
    harm = [abs(sp[nper * h]) for h in range(1, 11)]
    p1 = 10 * np.log10(harm[0] ** 2 / 2 / 50 * 1e3)
    dbc = [20 * np.log10(h / harm[0] + 1e-15) for h in harm]
    return p1, dbc, tu, vu, -float(np.mean(r["i(V12)"])), -float(np.mean(r["i(V15)"]))


# ------------------------------------------------------------------ envelope / OBW
VMAX = 3.3 * 0.94   # PWM full scale after the 2x RC filter (firmware caps duty at 94 %)


def static_amp(u, ic_curve):
    """RF voltage transfer of the series-shunt PIN switch vs control u (0..1);
    ON channel = u*VMAX, OFF channel = (1-u)*VMAX.  1N4148 r = 1 ohm + 45.5 mV / I (n=1.75)."""
    def idiode(v):
        return np.clip(np.interp(v, ic_curve["vctl"], ic_curve["Ic_Q203_mA"]) - 0.66, 0, None)
    rs = 1.0 + 0.0455 / np.maximum(idiode(u * VMAX) * 1e-3, 1e-7)
    rsh = 1.0 + 0.0455 / np.maximum(idiode((1 - u) * VMAX) * 1e-3, 1e-7)
    zsh = rsh * 50 / (rsh + 50)
    return 2 * zsh / (50 + rs + zsh)


def make_lut(ic_curve, n=64):
    """Pre-distorted LUT: u[k] such that the RF amplitude follows a raised cosine."""
    uu = np.linspace(0, 1, 2001)
    aa = static_amp(uu, ic_curve)
    aa = (aa - aa[0]) / (aa[-1] - aa[0])
    aa = np.maximum.accumulate(aa)
    target = 0.5 - 0.5 * np.cos(np.pi * np.arange(n + 1) / n)
    return np.interp(target, aa + np.arange(len(aa)) * 1e-12, uu)


def envelope_and_obw(ic_curve, t_ramp=8.5e-3):
    """20 WPM 'DE INSTED HELLO K'; LUT ramp (t_ramp full, 10-90 % ~ 0.59 t_ramp) ->
    PWM duty -> 2x RC 1k/100n -> simulated driver curve -> PIN switch -> RF amplitude."""
    fs = 100e3
    dot = 0.060
    code = {"D": "-..", "E": ".", "I": "..", "N": "-.", "S": "...", "T": "-", "H": "....",
            "L": ".-..", "O": "---", "K": "-.-"}
    seq = []
    for word in "DE INSTED HELLO K".split():
        for ci, ch in enumerate(word):
            for si, s in enumerate(code[ch]):
                seq.append((1, 1 if s == "." else 3))
                if si < len(code[ch]) - 1:
                    seq.append((0, 1))
            if ci < len(word) - 1:
                seq.append((0, 3))
        seq.append((0, 7))
    key = np.concatenate([np.full(int(round(n * dot * fs)), k, float) for k, n in seq])
    lut = make_lut(ic_curve)
    nr = int(t_ramp * fs)
    ramp = np.interp(np.arange(nr) / nr * (len(lut) - 1), np.arange(len(lut)), lut)
    u = key.copy()
    edges = np.flatnonzero(np.diff(np.r_[0, key]))
    for e in edges:
        seg = ramp if key[e] > 0.5 else ramp[::-1]
        end = min(e + nr, len(u))
        u[e:end] = seg[:end - e]
    a = 1 / (fs * 1e-4 + 1)

    def rc2(x):
        y1 = np.zeros_like(x)
        y2 = np.zeros_like(x)
        for k in range(1, len(x)):
            y1[k] = y1[k - 1] + a * (x[k] - y1[k - 1])
            y2[k] = y2[k - 1] + a * (y1[k] - y2[k - 1])
        return y2
    von = rc2(u * VMAX) / VMAX
    amp = static_amp(von, ic_curve)
    amp = (amp - amp.min()) / (amp.max() - amp.min())
    t = np.arange(len(amp)) / fs
    e0 = edges[0]
    seg = amp[e0:e0 + int(0.03 * fs)]
    t10 = np.argmax(seg > 0.1) / fs
    t90 = np.argmax(seg > 0.9) / fs
    win = np.hanning(len(amp))
    spec = np.abs(np.fft.fftshift(np.fft.fft(amp * win))) ** 2
    fr = np.fft.fftshift(np.fft.fftfreq(len(amp), 1 / fs))
    c = np.cumsum(spec) / spec.sum()
    obw = fr[np.searchsorted(c, 0.995)] - fr[np.searchsorted(c, 0.005)]
    return {"rise_10_90_ms": (t90 - t10) * 1e3, "OBW99_Hz": float(obw), "t": t, "amp": amp,
            "fr": fr, "spec_db": 10 * np.log10(spec / spec.max() + 1e-20), "lut": lut}


def main():
    res = {"models": "SURROGATE Gummel-Poon (see sim_rf_chain.py header) - not vendor models"}
    sw, swac = sim_switch()
    res["pin_switch"] = {k: v for k, v in sw.items() if k != "sweep"}
    # amplifier
    q1 = q1_stage()
    res["q1_op"] = op_point("q1_op", q1, ["v(q1e)", "v(q1b)", "v(q1c)"])
    res["q1_op"]["Ie_mA"] = res["q1_op"]["v(q1e)"] / V["Re1"] * 1e3
    f, S11, S21, S12, S22, K, mu = sparams("q1_sp", q1)
    j = np.argmin(abs(f - D.F0))
    res["q1_stage"] = {"S21_dB_f0": float(20 * np.log10(abs(S21[j]))),
                       "S11_dB_f0": float(20 * np.log10(abs(S11[j]))),
                       "S22_dB_f0": float(20 * np.log10(abs(S22[j]))),
                       "K_min_10M_1G6": float(K.min()), "f_Kmin_MHz": float(f[np.argmin(K)] / 1e6),
                       "mu_min": float(mu.min())}
    rl, cin, lin = tune_q2_input()
    res["q2_input_match"] = {"C216_pF": cin * 1e12, "L207_nH": lin * 1e9, "RL_dB": float(rl)}
    pbest, cout, lout = tune_q2_output(cin, lin)
    res["q2_output_match"] = {"C225_pF": cout * 1e12, "L210_nH": lout * 1e9,
                              "Pout_at_8dBm_in": float(pbest)}
    q2 = q2_stage(cin, lin, cout, lout)
    res["q2_op"] = op_point("q2_op", q2, ["v(q2e)", "v(q2b)", "v(q2c)", "v(q2bias)"])
    res["q2_op"]["Ie_mA"] = res["q2_op"]["v(q2e)"] / V["Re2"] * 1e3
    f2, T11, T21, T12, T22, K2, mu2 = sparams("q2_sp", q2)
    j = np.argmin(abs(f2 - D.F0))
    res["q2_stage"] = {"S21_dB_f0": float(20 * np.log10(abs(T21[j]))),
                       "S11_dB_f0": float(20 * np.log10(abs(T11[j]))),
                       "S22_dB_f0": float(20 * np.log10(abs(T22[j]))),
                       "K_min_10M_1G6": float(K2.min()), "f_Kmin_MHz": float(f2[np.argmin(K2)] / 1e6),
                       "mu_min": float(mu2.min())}
    # trimmer -> idle current
    idle = []
    for rv in (0, 20, 40, 60, 70, 80, 90, 100):     # R_fixed 120 ohm + RV201 100 ohm trimmer
        o = op_point("q2_trim", q2_stage(cin, lin, cout, lout, rtrim=120 + rv), ["v(q2e)"])
        idle.append({"RV201_set_ohm": rv, "R_bottom_ohm": 120 + rv, "Ie_mA": o["v(q2e)"] / V["Re2"] * 1e3})
    res["q2_trim_curve"] = idle
    # full chain large signal with Si5351 ~ +8 dBm after BPF IL -> ~ +5 dBm at switch input
    filt = json.loads((ROOT / "sim" / "filters.json").read_text())
    p_clk = 8.0
    pin = p_clk - filt["bpf"]["IL_f0_dB"]
    p_out, dbc, tu, vu, i12, i15 = chain_large_signal(cin, lin, cout, lout, pin)
    lpf_h = {h["n"]: h["real_dB"] for h in filt["lpf"]["harmonics"]}
    # practical cap: layout coupling limits LPF stop-band to ~70 dB (assumed, not simulated)
    cap = 70.0
    ant = []
    for n, d in enumerate(dbc, start=1):
        rej = min(lpf_h[n], cap) if n > 1 else lpf_h[1]
        ant.append({"n": n, "PA_out_dBc": round(d, 1), "LPF_rej_dB_used": round(rej, 1),
                    "at_antenna_dBc": round(d - (rej - lpf_h[1]), 1) if n > 1 else 0.0})
    p_ant = p_out - 30.0 - lpf_h[1]
    res["chain"] = {"Si5351_CLK0_dBm_assumed": p_clk, "switch_in_dBm": round(pin, 2),
                    "PA_out_dBm": round(float(p_out), 2), "after_30dB_pad_dBm": round(float(p_out - 30), 2),
                    "antenna_port_dBm": round(float(p_ant), 2),
                    "I_12V_mA": round(i12 * 1e3, 1), "I_15V_mA": round(i15 * 1e3, 1),
                    "harmonics": ant,
                    "note": "LPF stop-band capped at 70 dB for coupling/ground (ASSUMED); measure on VNA"}
    env = envelope_and_obw(sw["sweep"])
    res["envelope"] = {"rise_10_90_ms": round(env["rise_10_90_ms"], 2), "OBW99_Hz": round(env["OBW99_Hz"], 1),
                       "lut_u_64": [round(float(x), 4) for x in env["lut"]], "t_ramp_ms": 8.5,
                       "method": "pre-distorted LUT -> raised-cosine RF envelope 8.5 ms (10-90 ~5 ms), 2x RC 1k/100n, simulated driver curve, "
                                 "PIN Rs(I) law; Python model on top of the ngspice DC sweep"}
    (ROOT / "sim" / "rf_chain.json").write_text(json.dumps(res, indent=2))

    # ---------------- plots
    fig, ax = plt.subplots(figsize=(7.5, 3.4), dpi=130)
    for st, c in (("ON", COL[0]), ("OFF", COL[1])):
        ax.plot(swac[st]["f"] / 1e6, 20 * np.log10(abs(swac[st]["s21"])), color=c, lw=2, label=f"S21 {st}")
    ax.axvline(D.F0 / 1e6, color="#999999", lw=1, ls="--")
    ax.legend(frameon=False)
    style(ax, "PIN series-shunt switch (MA4P203-54 linear model) — S21", "MHz", "dB")
    fig.tight_layout()
    [fig.savefig(PLOTS / f"pin_switch.{e}") for e in ("svg", "png")]
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.5, 3.4), dpi=130)
    ax.semilogx(f / 1e6, K, color=COL[0], lw=2, label="Q1 stage K")
    ax.semilogx(f2 / 1e6, K2, color=COL[1], lw=2, label="Q2 stage K")
    ax.axhline(1, color="#ec4647", lw=1, ls="--")
    ax.set_ylim(0, 12)
    ax.legend(frameon=False)
    style(ax, "Rollett stability factor K (surrogate models), 10 MHz–1.6 GHz", "MHz", "K")
    fig.tight_layout()
    [fig.savefig(PLOTS / f"stability.{e}") for e in ("svg", "png")]
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.5, 3.0), dpi=130)
    m = (env["t"] > 0) & (env["t"] < 1.2)
    ax.plot(env["t"][m] * 1e3, env["amp"][m], color=COL[0], lw=1.5)
    style(ax, f"RF envelope 'DE' — 10–90 % rise {env['rise_10_90_ms']:.2f} ms (pre-distorted LUT)", "ms", "relative amplitude")
    fig.tight_layout()
    [fig.savefig(PLOTS / f"envelope.{e}") for e in ("svg", "png")]
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.5, 3.0), dpi=130)
    m = abs(env["fr"]) < 1500
    ax.plot(env["fr"][m], env["spec_db"][m], color=COL[0], lw=1)
    ax.set_ylim(-100, 3)
    style(ax, f"Keyed spectrum around carrier — OBW99 ≈ {env['OBW99_Hz']:.0f} Hz (limit 5 kHz)",
          "offset from carrier (Hz)", "dB")
    fig.tight_layout()
    [fig.savefig(PLOTS / f"spectrum.{e}") for e in ("svg", "png")]
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.5, 3.0), dpi=130)
    ax.plot((tu - tu[0]) * 1e9, vu, color=COL[0], lw=1.5)
    style(ax, f"PA output into 50 Ω (before 30 dB pad): {p_out:.1f} dBm", "ns", "V")
    fig.tight_layout()
    [fig.savefig(PLOTS / f"pa_output.{e}") for e in ("svg", "png")]
    plt.close(fig)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
