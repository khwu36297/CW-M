"""RF keying switch (double-pi, 5x 1N4148W) - circuit simulation with independent simulators.

Status of outputs: SIMULATED (qucsator_rf 26.2.0 / ngspice-47) with ASSUMED or third-party
model cards - see reports/rf_switch_simulation.md for provenance. Nothing here is MEASURED.

Parts
  (a) qucsator_rf small-signal S-parameters, ON and OFF state, diode corners best/nominal/worst.
      Each diode is the SAME linear model as calculations/rf_switch.py:
      Rb + jwLs + (Rj(I) || Cj), Rj = K / I_mA**x; the same RFC, DC-block and topology element
      order (element list rs.TOPOLOGIES['PI2']). -> same-model check of the Python ABCD cascade.
  (b) ngspice large-signal (transient + FFT) with SPICE junction-diode cards:
      b1  harness check: single series diode, quasi-static card (TT=0, CJ0=0) with the Python
          nominal Is/n/Rb -> must reproduce rf_switch.qs_series();
      b2  single series diode, charge storage: ASSUMED TT 2/4/10/20 ns and the TI 1N4148 card;
      b3  full double-pi with the physical DC bias network (ideal current sinks standing in for the
          steering pair, 4.7 k pull-ups, RFCs, DC blocks) at bias points along the ramp + OFF.
  (c) ngspice transient of the envelope driver: PWM (AVR fast-PWM, pre-distorted table) ->
      RC-RC -> level shift -> NPN steering pair (MMBT2222A, Diodes Inc. card from the Qucs-S
      Transistors.lib) -> 1N4148 diode strings, plus DC operating points with three NPN cards.

Revision S0.2 (ES re-tune, reports/switch_pa_es_retune.md): ES-stocked driver values (rf_switch.DRIVER),
560 nH LQW2BASR56J00L chokes, and the shunt reverse-bias network (V_SH = V_A - 2 x 1N4148W, A' island).
Part (b) runs the ON state with both the P0.1 bias (shunts at 0 V) and the P0.2 bias (shunts reverse-
biased) so the varactor-H2 improvement is shown with the same diode card and currents.

Run from repo root:  py simulation/rf_switch/run_rf_switch.py
Tool paths: env CW_NGSPICE, CW_QUCSATOR, CW_NGSPICE_EXAMPLES, CW_QUCS_LIB (defaults: ~/tools/...).
Exit code 2 = BLOCKED.
"""
from __future__ import annotations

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
import rf_switch as rs  # noqa: E402  (CALCULATED reference model)

NET_DIR = HERE / "netlists"
RES_DIR = HERE / "results"
RAW_DIR = RES_DIR / "raw"

HOME = Path.home()
NGSPICE = Path(os.environ.get("CW_NGSPICE", HOME / "tools/ngspice-47/Spice64/bin/ngspice_con.exe"))
QUCSATOR = Path(os.environ.get("CW_QUCSATOR", HOME / "tools/qucs-s-26.2.0/bin/qucsator_rf.exe"))
NG_EXAMPLES = Path(os.environ.get("CW_NGSPICE_EXAMPLES", HOME / "tools/ngspice-47/Spice64/examples"))
QUCS_LIB = Path(os.environ.get("CW_QUCS_LIB", HOME / "tools/qucs-s-26.2.0/share/qucs-s/library/Transistors.lib"))

F0 = float(rs.F0)
T0 = 1.0 / F0
Z0 = 50.0
P_SW_NOM_dBm = -1.5     # rf_switch.py: 5 - BPF 3 - interconnect 0.5 - pad 3 (available power at switch)
P_SW_MAX_dBm = 2.5      # rf_switch.py worst (ADF tol +3, losses -1)
LPF_REJ_2F0_dB = 37.1   # LPF-C7 realistic rejection at 2f0 (calculations/output/filter_synthesis.json, CALCULATED)
H2_TARGET_AFTER_LPF_dBc = -46.0
RAMP_PTS_mA = (0.3, 1.0, 3.0, 10.0, 15.0, 18.0, 20.0, 21.0, 22.0, 23.0, 24.0)   # series-diode current along the ramp

# --------------------------------------------------------------------------- model cards
TI_LIB_REL = "p-to-n-examples/TLC555.LIB"
TI_1N4148_CARD = ("IS=1N N=1.7 BV=75 IBV=5U RS=2M CJO=4P VJ=750M M=330M FC=500M TT=25.9N "
                  "EG=1.11 XTI=3 KF=0 AF=1")          # verbatim from TLC555.LIB, .MODEL D_1N4148_1
PN2222_REL = "tclspice/tcl-testbench1/PN2222.mod"
PN2222_CARD = ("Is=14.34f Xti=3 Eg=1.11 Vaf=74.03 Bf=255.9 Ne=1.307 Ise=14.34f Ikf=.2847 Xtb=1.5 "
               "Br=6.092 Nc=2 Isc=0 Ikr=0 Rc=1 Cjc=7.306p Mjc=.3416 Vjc=.75 Fc=.5 Cje=22.01p "
               "Mje=.377 Vje=.75 Tr=46.91n Tf=411.1p Itf=.6 Vtf=1.7 Xtf=3 Rb=10")   # verbatim (Fairchild)
DN = rs.DIODE_1N4148W["nominal"]

# Qucs _BJT property order (Qucs-S component bjt): checked against the library's 2N3904 entry, which is the
# familiar IS=1.4e-14 BF=300 VAF=100 IKF=0.025 ISE=3e-13 NE=1.5 BR=7.5 RC=2.4 CJE=4.5p CJC=3.5p TF=0.4n TR=21n card.
QUCS_BJT_ORDER = ["Type", "IS", "NF", "NR", "IKF", "IKR", "VAF", "VAR", "ISE", "NE", "ISC", "NC", "BF", "BR",
                  "RBM", "IRB", "RC", "RE", "RB", "CJE", "VJE", "MJE", "CJC", "VJC", "MJC", "XCJC", "CJS", "VJS",
                  "MJS", "FC", "TF", "XTF", "VTF", "ITF", "TR"]


def qucs_lib_card(name: str) -> dict:
    """SPICE NPN card transcribed at run time from the Qucs-S Transistors.lib entry <Component name>."""
    if not QUCS_LIB.exists():
        raise Blocked(f"Qucs-S Transistors.lib not found at {QUCS_LIB} (set CW_QUCS_LIB)")
    txt = QUCS_LIB.read_text(errors="ignore")
    m = re.search(rf"<Component {re.escape(name)}>(.*?)</Component>", txt, re.S)
    if not m:
        raise RuntimeError(f"{name} not in {QUCS_LIB}")
    desc = re.search(r"<Description>(.*?)</Description>", m.group(1), re.S).group(1)
    vals = re.findall(r'"([^"]*)"', re.search(r"<_BJT[^>]*>", m.group(1)).group(0))
    p = dict(zip(QUCS_BJT_ORDER, vals))
    if p.pop("Type") != "npn":
        raise RuntimeError(f"{name} is not NPN")
    keep = {k: v for k, v in p.items() if k not in ("RBM", "IRB", "XCJC", "CJS", "VJS", "MJS") and v not in ("0", "0.0")}
    return {"card": " ".join(f"{k}={v}" for k, v in keep.items()), "description": " ".join(desc.split()),
            "params": p}


NPN_CARDS = {"MMBT2222A_DiodesInc_QucsLib": "MMBT2222A", "MMBT3904_DiodesInc_QucsLib": "MMBT3904"}


def npn_card(key: str) -> str:
    return PN2222_CARD if key == "PN2222_Fairchild" else qucs_lib_card(NPN_CARDS[key])["card"]


NPN_MAIN = "MMBT2222A_DiodesInc_QucsLib"     # ES: onsemi MMBT2222ALT1G (0235-0237-0); same type, other vendor card


def assumed_card(tt: float, cj: float = DN["Cj"], rs_: float = DN["Rb"]) -> str:
    return (f"IS={DN['Is']:g} N={DN['n']:g} RS={rs_:g} CJO={cj:g} VJ=0.75 M=0.33 FC=0.5 "
            f"TT={tt:g} BV=75 IBV=5u")


DIODE_CARDS = {
    "QS_harness_ASSUMED": assumed_card(0.0, cj=0.0),           # = rf_switch.qs_series model
    "TT2n_ASSUMED": assumed_card(2e-9),
    "TT4n_ASSUMED": assumed_card(4e-9),
    "TT10n_ASSUMED": assumed_card(10e-9),
    "TT20n_ASSUMED": assumed_card(20e-9),
    "TI_1N4148_TLC555LIB": TI_1N4148_CARD,
}

# physical RFC for the large-signal netlists: L + DCR, parallel Rp giving Q at f0, Cp for the SRF
# (P0.2: Murata LQW2BASR56J00L 560 nH, SRF 270 MHz, DCR 1.9 ohm per ES listing, Q 25 ASSUMED)
RFC_DCR_ASSUMED = rs.PASSIVE["rfc_dcr"]
L_RFC = rs.PASSIVE["L_rfc"]
CP_RFC = 1 / ((2 * math.pi * rs.PASSIVE["rfc_srf"]) ** 2 * L_RFC)
RP_RFC = (2 * math.pi * F0 * L_RFC) * rs.PASSIVE["rfc_Q"]


class Blocked(RuntimeError):
    pass


def sha256(p: Path) -> str | None:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def tool_versions() -> dict:
    out = {}
    if NGSPICE.exists():
        r = subprocess.run([str(NGSPICE), "-v"], capture_output=True, text=True, timeout=60)
        m = re.search(r"ngspice-\S+", r.stdout + r.stderr)
        out["ngspice"] = {"path": str(NGSPICE), "version": m.group(0) if m else "unknown"}
    else:
        out["ngspice"] = {"path": str(NGSPICE), "version": None, "status": "MISSING"}
    if QUCSATOR.exists():
        r = subprocess.run([str(QUCSATOR), "-v"], capture_output=True, text=True, timeout=60)
        m = re.search(r"\d+\.\d+\.\d+", r.stdout + r.stderr)
        out["qucsator_rf"] = {"path": str(QUCSATOR), "version": (m.group(0) if m else "unknown"),
                              "distribution": "Qucs-S 26.2.0 (folder qucs-s-26.2.0); 'qucsator_rf -v' reports Qucsator "
                                              + (m.group(0) if m else "?")}
    else:
        out["qucsator_rf"] = {"path": str(QUCSATOR), "version": None, "status": "MISSING"}
    return out


def model_provenance() -> dict:
    ti = NG_EXAMPLES / TI_LIB_REL
    pn = NG_EXAMPLES / PN2222_REL
    ti_ok = ti.exists() and "D_1N4148_1" in ti.read_text(errors="ignore")
    pn_ok = pn.exists() and "PN2222" in pn.read_text(errors="ignore")
    return {
        "TI_1N4148_TLC555LIB": {
            "source": f"ngspice-47 examples/{TI_LIB_REL}, subckt 1N4148 / .MODEL D_1N4148_1, inside the Texas "
                      "Instruments TLC555 PSpice macromodel (header: (C) 2011 TI, Analog eLab Design Center, "
                      "13JUN2011, model version 1.0)",
            "file_sha256": sha256(ti), "found": ti_ok, "card": TI_1N4148_CARD,
            "caveat": "Generic 1N4148 (DO-35) card used by TI inside a 555 model; not a Diotec 1N4148W "
                      "(SOD-123) vendor model; RS=2 mOhm is unphysical - package Ls/Rb added externally"},
        "ASSUMED cards": {
            "source": "ASSUMED - Is, N, RS from rf_switch.DIODE_1N4148W['nominal']; CJO=2 pF, VJ 0.75, M 0.33; "
                      "TT range 2-20 ns per rf_switch.TAU_1N4148_ASSUMED_s", "cards": DIODE_CARDS},
        "PN2222_Fairchild": {
            "source": f"ngspice-47 examples/{PN2222_REL} (comment: 'Fairchild pid=19 case=TO92 88-09-07 bam')",
            "file_sha256": sha256(pn), "found": pn_ok, "card": PN2222_CARD,
            "caveat": "P0.1 stand-in; kept in S0.2 as a sensitivity card for the DC operating point only"},
        **{k: {"source": f"Qucs-S 26.2.0 share/qucs-s/library/Transistors.lib, <Component {n}> "
                         "(Qucs _BJT property order mapped to SPICE GP names by run_rf_switch.QUCS_BJT_ORDER)",
               "file_sha256": sha256(QUCS_LIB), "found": QUCS_LIB.exists(),
               **({"description": qucs_lib_card(n)["description"], "card": qucs_lib_card(n)["card"]} if QUCS_LIB.exists() else {}),
               "caveat": ("Diodes Inc. MMBT-series card contributed to the Qucs library; the ES part is the onsemi "
                          "(or Diotec) device of the same type - not that vendor's own model")}
           for k, n in NPN_CARDS.items()},
        "passives": {"RFC_large_signal": {"part": "Murata LQW2BASR56J00L (ES 0160-0958-7)", "L": L_RFC,
                                          "DCR_ohm_ES_listing": RFC_DCR_ASSUMED,
                                          f"Rp_ohm(Q={rs.PASSIVE['rfc_Q']:g}@f0, ASSUMED)": RP_RFC,
                                          f"Cp_F(SRF {rs.PASSIVE['rfc_srf'] / 1e6:g} MHz, ES listing)": CP_RFC},
                     "DC_block": "1 nF + 0.6 nH ESL (rf_switch.PASSIVE)", "diode_package_Ls_H": DN["Ls"]},
    }


def run_tool(cmd: list[str], cwd: Path, timeout=300) -> str:
    r = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, timeout=timeout)
    txt = r.stdout + r.stderr
    if r.returncode != 0:
        raise RuntimeError(f"{cmd[0]} failed ({r.returncode}):\n{txt[-2000:]}")
    return txt


def ngspice(netlist: Path, cwd: Path = RAW_DIR) -> str:
    if not NGSPICE.exists():
        raise Blocked(f"ngspice not found at {NGSPICE} (set CW_NGSPICE)")
    cwd.mkdir(parents=True, exist_ok=True)
    src = netlist.read_text()
    # The first transient step occasionally fails ("timestep too small" within the first ps) for these
    # stiff diode/inductor networks; retry with a different initial step (tstep only sets the first step and
    # the print grid - TMAX is unchanged). The netlist that converged is the one left on disk.
    variants = [None, "1e-12", "3e-13", "3e-12", "1e-14"]
    for v in variants:
        if v is not None:
            netlist.write_text(re.sub(r"^tran \S+", f"tran {v}", src, flags=re.M))
        txt = run_tool([str(NGSPICE), "-b", str(netlist)], cwd)
        if not re.search(r"(?i)(timestep too small|transient op failed|analysis failed)", txt):
            return txt
    raise RuntimeError(f"ngspice convergence problem in {netlist.name}:\n{txt[-1500:]}")


def read_wrdata(path: Path) -> dict:
    lines = path.read_text().splitlines()
    names = lines[0].split()
    data = np.loadtxt(lines[1:], ndmin=2)
    return {n: data[:, i] for i, n in enumerate(names)}


def harmonics(t, v, f0=F0, n_per=40, t_end=None, nh=4, spp=256):
    """Complex harmonic amplitudes (peak) of v over the last n_per carrier periods (resampled)."""
    t_end = t[-1] if t_end is None else t_end
    tt = t_end - n_per / f0 + np.arange(n_per * spp) / (spp * f0)
    vv = np.interp(tt, t, v)
    c = np.fft.rfft(vv) / len(vv) * 2
    return np.array([c[0] / 2] + [c[k * n_per] for k in range(1, nh + 1)])


def db(x):
    return 20 * np.log10(np.maximum(np.abs(x), 1e-30))


def emf(p_dBm):
    return math.sqrt(8 * Z0 * 1e-3 * 10 ** (p_dBm / 10))


def fmt(x, n=1):
    return f"{x:.{n}f}"


# =========================================================================== (a) qucsator
def _q(v):
    return f"{v:.9g}"


class QNet:
    def __init__(self):
        self.lines, self.k = [], 0

    def nid(self):
        self.k += 1
        return f"n{self.k}"

    def add(self, kind, a, b, **kw):
        self.k += 1
        args = " ".join(f'{k}="{_q(v)}"' for k, v in kw.items())
        self.lines.append(f"{kind}:{kind}{self.k} {a} {b} {args}")

    def cap_blk(self, a, b):     # rs.cap_z: 1/(jwC) + jw*ESL
        m = self.nid(); self.add("C", a, m, C=rs.PASSIVE["C_blk"]); self.add("L", m, b, L=rs.PASSIVE["C_esl"])

    def rfc(self, a, b):         # rs.rfc_z: (rs + jwL) || Cp,  rs = w0 L / Q (fixed)
        m = self.nid()
        L = rs.PASSIVE["L_rfc"]
        self.add("L", a, m, L=L); self.add("R", m, b, R=rs.W0 * L / rs.PASSIVE["rfc_Q"])
        self.add("C", a, b, C=1 / ((2 * np.pi * rs.PASSIVE["rfc_srf"]) ** 2 * L))

    def diode(self, a, b, i_mA, d):   # rs.diode_z: Rb + jwLs + (Rj || Cj)
        m1, m2 = self.nid(), self.nid()
        self.add("R", a, m1, R=d["Rb"]); self.add("L", m1, m2, L=d["Ls"]); self.add("C", m2, b, C=d["Cj"])
        if i_mA > 0:
            self.add("R", m2, b, R=d["K"] / i_mA ** d["x"])


def qucs_netlist(topo: str, i_ser: float, i_sh_tot: float, d: dict, freqs) -> str:
    t = rs.TOPOLOGIES[topo]
    q = QNet()
    # shunt diode current after the pull-up share, and reverse-bias Cj (same helper as the Python model)
    i_sh_a, d_sh = rs.shunt_diode_params(i_sh_tot / t["n_sh"], d)
    i_sh, d_sh = float(i_sh_a), dict(d_sh, Cj=float(d_sh["Cj"]))
    node = q.nid()
    q.lines.append(f'Pac:P1 pin gnd Num="1" Z="50 Ohm" P="-30 dBm" f="{_q(F0)}" Temp="26.85"')
    q.cap_blk("pin", node)
    for kind, nr in t["elems"]:
        if kind == "ser":
            nxt = q.nid(); q.diode(node, nxt, i_ser, d); node = nxt
        elif kind == "sh":
            m = q.nid(); q.diode(node, m, i_sh, d_sh); q.cap_blk(m, "gnd")
        else:
            for _ in range(nr):
                q.rfc(node, "gnd")
    q.cap_blk(node, "pout")
    q.lines.append(f'Pac:P2 pout gnd Num="2" Z="50 Ohm" P="-30 dBm" f="{_q(F0)}" Temp="26.85"')
    vals = "; ".join(_q(f) for f in freqs)
    q.lines.append(f'.SP:SP1 Type="list" Values="[{vals}]" Noise="no" NoiseIP="1" NoiseOP="2" '
                   'saveCVs="no" saveAll="no"')
    hdr = (f"# double-pi 1N4148W switch, same linear model as calculations/rf_switch.py\n"
           f"# topology {topo}, I_series {i_ser:.6g} mA, I_shunt_total {i_sh_tot:.6g} mA (diode {i_sh:.4g} mA each, "
           f"Cj_sh {d_sh['Cj']:.4g} F), diode {d}\n")
    return hdr + "\n".join(q.lines) + "\n"


def parse_qucs(path: Path) -> dict:
    txt = path.read_text()
    out = {}
    for m in re.finditer(r"<(indep|dep) (\S+)[^>]*>(.*?)</\1>", txt, re.S):
        vals = []
        for tok in m.group(3).split():
            mm = re.match(r"^([+-]?[0-9.]+(?:[eE][+-]?\d+)?)([+-])j(.+)$", tok)
            if mm:
                im = float(mm.group(3))
                vals.append(complex(float(mm.group(1)), im if mm.group(2) == "+" else -im))
            else:
                vals.append(complex(float(tok), 0.0))
        out[m.group(2)] = np.array(vals)
    return out


def part_a(results: dict) -> dict:
    if not QUCSATOR.exists():
        raise Blocked(f"qucsator_rf not found at {QUCSATOR} (set CW_QUCSATOR)")
    f_grid = np.linspace(10e6, 1.5e9, 300)             # same grid as the Python .s2p files
    freqs = np.unique(np.concatenate([f_grid, [F0, 2 * F0, 3 * F0]]))
    i1, i2 = rs.steering(np.array([rs.v_ctl_of_code(0), rs.v_ctl_of_code(255)]))
    states = {"on": (float(i1[1]), float(i2[1])), "off": (float(i1[0]), float(i2[0]))}
    out = {"states_mA": states, "corners": {}}
    curves = {}
    for corner, d in rs.DIODE_1N4148W.items():
        out["corners"][corner] = {}
        for st, (a, b) in states.items():
            name = f"switch_PI2_{st}_{corner}"
            net = NET_DIR / f"{name}.net"
            net.write_text(qucs_netlist("PI2", a, b, d, freqs))
            dat = RAW_DIR / f"{name}.dat"
            run_tool([str(QUCSATOR), "-i", str(net), "-o", str(dat)], RAW_DIR)
            q = parse_qucs(dat)
            f = q["frequency"].real
            sq = {"S21": q["S[2,1]"], "S11": q["S[1,1]"], "S22": q["S[2,2]"], "S12": q["S[1,2]"]}
            sp = rs.chain_s(rs.element_abcds("PI2", a, b, d, f))
            i0 = int(np.argmin(abs(f - F0)))
            rec = {}
            for k in ("S21", "S11", "S22"):
                rec[k] = {"qucsator_dB": float(db(sq[k][i0])), "python_dB": float(db(sp[k][i0])),
                          "max_abs_diff_dB_10MHz_1p5GHz": float(np.max(np.abs(db(sq[k]) - db(sp[k])))),
                          "max_complex_diff": float(np.max(np.abs(sq[k] - sp[k])))}
            rec["reciprocity_max_|S21-S12|"] = float(np.max(np.abs(sq["S21"] - sq["S12"])))
            rec["passivity_min_1-|S11|^2-|S21|^2"] = float(np.min(1 - abs(sq["S11"]) ** 2 - abs(sq["S21"]) ** 2))
            out["corners"][corner][st] = rec
            curves[(corner, st)] = (f, sq, sp)
    # Touchstone check against the Python .s2p (nominal)
    try:
        import skrf
        for st in ("on", "off"):
            p = ROOT / "calculations/output" / f"rf_switch_PI2_{st}.s2p"
            if p.exists():
                n = skrf.Network(str(p))
                f, sq, _ = curves[("nominal", st)]
                s21q = np.interp(n.f, f, db(sq["S21"]))
                out[f"s2p_file_check_{st}_max_abs_diff_S21_dB"] = float(np.max(np.abs(s21q - db(n.s[:, 1, 0]))))
    except Exception as e:  # pragma: no cover
        out["s2p_file_check_error"] = str(e)
    results["_curves_a"] = curves
    return out


# =========================================================================== (b) ngspice large signal
def diode_model_lines(name: str, card: str, ls: float, mname="DMOD") -> str:
    """Diode + package: series Ls and, for the TI card (RS = 2 mOhm), the Python nominal Rb externally."""
    rb = DN["Rb"] if "RS=2M" in card else 0.0
    rline = f"Rpk x y {rb:g}\n" if rb > 0 else "Vpk x y DC 0\n"
    return (f".model {mname} D({card})\n"
            f".subckt DIO a k\nL1 a x {ls:g}\nRLd a x 1k\n{rline}D1 y k {mname}\n.ends DIO\n")


TRAN_OPTS = ".options reltol=1e-5 vntol=1e-9 itl4=200\n"


def single_diode_netlist(tag: str, card: str, i_dc_mA: float, p_dBm: float, ls: float = 0.0,
                         tstop=1.0e-6) -> str:
    """Series diode between 50 ohm source and 50 ohm load, DC forced by ideal current source and sink
    (= rf_switch.qs_series 'choke-fed bias'); 1 nF couplings (|Z| 1.1 ohm @ f0)."""
    E = emf(p_dBm)
    return (f"* single series diode harness: {tag}, Idc {i_dc_mA} mA, Pavail {p_dBm} dBm\n"
            f"Vs src 0 DC 0 AC 1 SIN(0 {E:.9g} {F0:.9g})\nRs src p1 50\nC1 p1 a 1n\n"
            f"Ibias 0 a DC {i_dc_mA * 1e-3:.9g}\nXD a k DIO\nIsink k 0 DC {i_dc_mA * 1e-3:.9g}\n"
            f"Rref k 0 10Meg\nC2 k p2 1n\nRL p2 0 50\n" + diode_model_lines(tag, card, max(ls, 1e-15)) + TRAN_OPTS +
            f".control\nset wr_singlescale\nset wr_vecnames\noption numdgt=12\n"
            f"save v(p2)\ntran 1e-13 {tstop:.6g} 0 {T0 / 200:.6g}\nwrdata {tag}.txt v(p2)\nquit\n.endc\n.end\n")


def run_single(tag, card, i_mA, p_dBm, ls=0.0):
    net = NET_DIR / f"single_{tag}.cir"
    net.write_text(single_diode_netlist(tag, card, i_mA, p_dBm, ls))
    ngspice(net)
    w = read_wrdata(RAW_DIR / f"{tag}.txt")
    c = harmonics(w["time"], w["v(p2)"])
    c_prev = harmonics(w["time"], w["v(p2)"], t_end=w["time"][-1] - 40 * T0)
    E = emf(p_dBm)
    return {"I_dc_mA": i_mA, "P_dBm": p_dBm, "IL_fund_dB": float(20 * np.log10((E / 2) / abs(c[1]))),
            "H2_dBc": float(db(c[2] / c[1])), "H3_dBc": float(db(c[3] / c[1])),
            "settling_dH1_dB": float(db(c[1]) - db(c_prev[1])),
            "settling_dH2_dB": float(db(c[2]) - db(c_prev[2]))}


def pi2_netlist(tag: str, card: str, i_ser_sink: float, i_sh_each: float, p_dBm: float, mode: str,
                tstop=2.0e-6, shunt_card: str | None = None, bias: str = "P02",
                vsh_ic: float | None = None) -> str:
    """Physical double-pi with DC bias network. Currents in A.
    bias 'P01': report section 4.1 (all anode feeds from V_A, shunts at 0 V in key-ON).
    bias 'P02': shunt anode nodes A, M, B fed from V_SH = V_A - 2 x 1N4148W (1.0 k bleed, 1 nF + 10 nF
    bypass); series string fed from V_A at a new A' island (1 nF block A -> A'); cathode pull-ups to V_A
    -> the OFF shunts are reverse-biased by about 1.3 V in key-ON."""
    E = emf(p_dBm)
    p02 = bias == "P02"
    feed = "vsh" if p02 else "va"
    sh = ""
    for k, nd in (("2", "a"), ("3", "m"), ("5", "b")):
        sh += (f"XD{k} {nd} k{k} {'DIOS' if shunt_card else 'DIO'}\nXCb{k} k{k} 0 CBLK\nRbal{k} k{k} s{k} 22\nVamS{k} s{k} s{k}x DC 0\n"
               f"Ish{k} s{k}x 0 DC {i_sh_each:.9g}\nRpu{k} va k{k} {rs.DRIVER['R_pu']:g}\n")
    # dropper diodes: plain junctions (no package L - they only carry DC and are bypassed)
    vsh_net = (f"DV1 va vs1 DMOD\nDV2 vs1 vsh DMOD\nRbleed vsh 0 {rs.DRIVER['R_bleed']:g}\nCvsh1 vsh 0 1n\nCvsh2 vsh 0 10n\n"
               if p02 else "")
    # .ic at the operating-point value of V_SH: without it the first transient step fails ("timestep too small")
    if p02 and vsh_ic is not None:
        vsh_net += f".ic v(vsh)={vsh_ic:.9g}\n"
    a1 = "a1" if p02 else "a"
    island = f"XCa a a1 CBLK\nXRFA2 va a1 RFC\n" if p02 else ""
    ctl = {
        "op": "op\nprint i(vamd1) i(vamd4) i(vams2) v(a) v(mp) v(bp) v(q1) v(k2) v(vsh)\n".replace(" v(vsh)", " v(vsh)" if p02 else ""),
        "ac": (f"op\nprint i(vamd1) i(vamd4) i(vams2)\nac lin 1 {F0:.9g} {F0:.9g}\nwrdata ac_{tag}.txt v(p2) v(p1)\n"),
        "full": (f"op\nprint i(vamd1) i(vamd4) i(vams2) v(a) v(mp) v(bp) v(q1) v(k2) v(k3) v(m)\n"
                 f"ac lin 1 {F0:.9g} {F0:.9g}\nwrdata ac_{tag}.txt v(p2) v(p1)\n"
                 f"save v(p2) i(vamd1) i(vamd4)\ntran 1e-13 {tstop:.6g} 0 {T0 / 200:.6g}\nwrdata tr_{tag}.txt v(p2) i(vamd1) i(vamd4)\n"),
    }[mode]
    return (f"* double-pi 1N4148W switch, large signal: {tag}\n"
            f"* Pavail {p_dBm} dBm at switch input, series sink {i_ser_sink * 1e3:.4g} mA, shunt sinks {i_sh_each * 1e3:.4g} mA each\n"
            f"* bias network {bias}\n"
            f"VA va 0 DC 5\n{vsh_net}Vs src 0 DC 0 AC 1 SIN(0 {E:.9g} {F0:.9g})\nRs src p1 50\nXCin p1 a CBLK\n"
            f"XRFA {feed} a RFC\n{sh}{island}"
            f"VamD1 {a1} a1d DC 0\nXD1 a1d mp DIO\nRpuI va mp 4.7k\nXCm1 mp m CBLK\nXRFST mp mpp RFC\n"
            f"XRFM {feed} m RFC\nXCm2 m mpp CBLK\nVamD4 mpp mpp1 DC 0\nXD4 mpp1 bp DIO\nRpuB va bp 4.7k\n"
            f"XCb bp b CBLK\nXRFQ bp q1 RFC\nIser q1 0 DC {i_ser_sink:.9g}\nRrefq q1 0 10Meg\nXRFB {feed} b RFC\n"
            f"XCout b p2 CBLK\nRL p2 0 50\n"
            f".subckt CBLK 1 2\nL1 1 x {rs.PASSIVE['C_esl']:g}\nRLd 1 x 1k\nC1 x 2 {rs.PASSIVE['C_blk']:g}\n.ends CBLK\n"
            f".subckt RFC 1 2\nL1 1 x {L_RFC:g}\nR1 x 2 {RFC_DCR_ASSUMED:g}\nRp 1 2 {RP_RFC:.6g}\nC1 1 2 {CP_RFC:.6g}\n.ends RFC\n"
            + diode_model_lines(tag, card, DN["Ls"])
            + (diode_model_lines(tag, shunt_card, DN["Ls"], "DMODS").replace("DIO a k", "DIOS a k").replace("ends DIO", "ends DIOS")
               if shunt_card else "") + TRAN_OPTS +
            f".control\nset wr_singlescale\nset wr_vecnames\noption numdgt=12\n{ctl}quit\n.endc\n.end\n")


def _op_values(txt: str) -> dict:
    return {m.group(1).lower(): float(m.group(2)) for m in re.finditer(r"^\s*(\S+)\s*=\s*([-+0-9.eE]+)\s*$", txt, re.M)}


def run_pi2(tag, card, i_ser_mA, i_sh_tot_mA, p_dBm, shunt_card=None, bias="P02"):
    """Sets the sinks so that the D1 current equals i_ser_mA (pull-up currents compensated by one op pass)."""
    i_sh_each = i_sh_tot_mA / 3 * 1e-3
    sink = i_ser_mA * 1e-3
    net = NET_DIR / f"pi2_{tag}.cir"
    for _ in range(2):
        net.write_text(pi2_netlist(tag, card, sink, i_sh_each, p_dBm, "op", shunt_card=shunt_card, bias=bias))
        ov = _op_values(ngspice(net))
        vsh_ic = ov.get("v(vsh)")
        d1 = ov.get("i(vamd1)", 0.0)
        if i_ser_mA > 0.05:
            sink += i_ser_mA * 1e-3 - d1
    net.write_text(pi2_netlist(tag, card, sink, i_sh_each, p_dBm, "full", shunt_card=shunt_card, bias=bias, vsh_ic=vsh_ic))
    txt = ngspice(net)
    ov = _op_values(txt)
    # wrdata of complex AC vectors: columns frequency, re, im per vector
    lines = (RAW_DIR / f"ac_{tag}.txt").read_text().split("\n")[1].split()
    vals = [float(x) for x in lines]
    s21_ac = 2 * complex(vals[1], vals[2])
    s11_ac = 2 * complex(vals[3], vals[4]) - 1
    w = read_wrdata(RAW_DIR / f"tr_{tag}.txt")
    c = harmonics(w["time"], w["v(p2)"])
    cp = harmonics(w["time"], w["v(p2)"], t_end=w["time"][-1] - 40 * T0)
    E = emf(p_dBm)
    n_last = w["time"] > w["time"][-1] - 40 * T0
    return {"bias": bias, "P_dBm": p_dBm, "I_D1_target_mA": i_ser_mA,
            "shunt_D2_bias_V_k2_minus_a": ov.get("v(k2)", float("nan")) - ov.get("v(a)", float("nan")),
            "shunt_D3_bias_V_k3_minus_m": ov.get("v(k3)", float("nan")) - ov.get("v(m)", float("nan")), "I_shunt_total_target_mA": i_sh_tot_mA,
            "series_sink_mA": sink * 1e3,
            "I_D1_op_mA": ov.get("i(vamd1)", float("nan")) * 1e3, "I_D4_op_mA": ov.get("i(vamd4)", float("nan")) * 1e3,
            "I_D1_avg_tran_mA": float(np.mean(w["i(vamd1)"][n_last]) * 1e3),
            "I_shunt_each_op_mA": ov.get("i(vams2)", float("nan")) * 1e3,
            "S21_smallsignal_ac_dB": float(db(s21_ac)), "S11_smallsignal_ac_dB": float(db(s11_ac)),
            "S21_fund_large_signal_dB": float(-20 * np.log10((E / 2) / abs(c[1]))),
            "H2_dBc": float(db(c[2] / c[1])), "H3_dBc": float(db(c[3] / c[1])),
            "H2_rel_on_carrier_dB": None,
            "settling_dH1_dB": float(db(c[1]) - db(cp[1])), "settling_dH2_dB": float(db(c[2]) - db(cp[2]))}


def ac_point(tag, card, i_ser_mA, i_sh_tot_mA):
    """SPICE small-signal (.ac, linearised at the DC point incl. diffusion capacitance) S21 at f0."""
    i_sh_each = i_sh_tot_mA / 3 * 1e-3
    sink = i_ser_mA * 1e-3
    net = NET_DIR / "ac_curve" / f"{tag}.cir"
    net.parent.mkdir(exist_ok=True)
    for _ in range(2):
        net.write_text(pi2_netlist(tag, card, sink, i_sh_each, P_SW_NOM_dBm, "op"))
        ov = _op_values(ngspice(net))
        if i_ser_mA > 0.05:
            sink += i_ser_mA * 1e-3 - ov.get("i(vamd1)", 0.0)
    net.write_text(pi2_netlist(tag, card, sink, i_sh_each, P_SW_NOM_dBm, "ac"))
    ov = _op_values(ngspice(net))
    vals = [float(x) for x in (RAW_DIR / f"ac_{tag}.txt").read_text().split("\n")[1].split()]
    return {"I_D1_mA": ov.get("i(vamd1)", 0.0) * 1e3, "I_D4_mA": ov.get("i(vamd4)", 0.0) * 1e3,
            "I_ser_target_mA": i_ser_mA, "I_sh_total_target_mA": i_sh_tot_mA,
            "S21_dB": float(db(2 * complex(vals[1], vals[2])))}


def ac_curves() -> dict:
    """|S21|(f0) along the Python steering line (PWM code 0..255) for the TI card and the TT=4 ns card."""
    codes = np.unique(np.concatenate([np.linspace(0, 255, 18).round(), [200, 215, 225, 235, 245, 250]])).astype(int)
    v = rs.v_ctl_of_code(codes)
    i1, i2 = rs.steering(v)
    out = {}
    for card in ("TI_1N4148_TLC555LIB", "TT4n_ASSUMED"):
        rows = [ac_point(f"{card}_code{c}", DIODE_CARDS[card], float(a), float(b)) for c, a, b in zip(codes, i1, i2)]
        for r_, c in zip(rows, codes):
            r_["code"] = int(c)
            r_["python_S21_dB"] = float(db(rs.chain_s(rs.element_abcds("PI2", r_["I_ser_target_mA"], r_["I_sh_total_target_mA"], DN, F0))["S21"]))
        out[card] = rows
    return out


def i_sh_for_series(i_ser_mA: float) -> float:
    v = np.linspace(1.0, 4.0, 30001)
    a, b = rs.steering(v)
    return float(np.interp(i_ser_mA, a, b))


def part_b(results: dict) -> dict:
    out = {}
    # b1 harness: Python quasi-static model vs ngspice with identical diode equation
    b1 = []
    for i in (20.0, 10.0, 3.0, 1.0):
        sim = run_single(f"qs_{i:g}mA", DIODE_CARDS["QS_harness_ASSUMED"], i, P_SW_NOM_dBm)
        py = rs.qs_series(i, P_SW_NOM_dBm, DN, n=2048)
        b1.append({"I_dc_mA": i, "ngspice": sim, "python_qs_series": py,
                   "dIL_dB": sim["IL_fund_dB"] - py["IL_fund_dB"], "dH2_dB": sim["H2_dBc"] - py["H2_dBc"],
                   "dH3_dB": sim["H3_dBc"] - py["H3_dBc"]})
    out["b1_harness_quasistatic_same_model"] = b1
    # b2 charge storage, single series diode
    b2 = {}
    for card in ("TT2n_ASSUMED", "TT4n_ASSUMED", "TT10n_ASSUMED", "TT20n_ASSUMED", "TI_1N4148_TLC555LIB"):
        b2[card] = [run_single(f"{card}_{i:g}mA", DIODE_CARDS[card], i, P_SW_NOM_dBm)
                    for i in (20.0, 10.0, 3.0, 1.0, 0.3)]
    out["b2_single_series_diode_charge_storage"] = b2
    out["python_qs_series_reference"] = [rs.qs_series(i, P_SW_NOM_dBm, DN) for i in (20.0, 10.0, 3.0, 1.0, 0.3)]
    # b3 full double pi along the ramp
    i_on, i_sh_on = rs.steering(np.array([rs.v_ctl_of_code(255)]))
    i_off, i_sh_off = rs.steering(np.array([rs.v_ctl_of_code(0)]))
    # dense near the top of the ramp, where the shunts turn off and the ramp H2 peaks (S0.2)
    pts = [(x, i_sh_for_series(x)) for x in RAMP_PTS_mA] + [(float(i_on[0]), float(i_sh_on[0]))]
    b3 = {}
    for card in ("TI_1N4148_TLC555LIB", "TT4n_ASSUMED"):
        rows = []
        for i_s, i_h in pts:
            r = run_pi2(f"{card}_ser{i_s:.3g}mA", DIODE_CARDS[card], i_s, i_h, P_SW_NOM_dBm)
            r["python_smallsignal_S21_dB"] = float(db(rs.chain_s(rs.element_abcds("PI2", i_s, i_h, DN, F0))["S21"]))
            rows.append(r)
        off = run_pi2(f"{card}_OFF", DIODE_CARDS[card], float(i_off[0]), float(i_sh_off[0]), P_SW_NOM_dBm)
        off["python_smallsignal_S21_dB"] = float(db(rs.chain_s(rs.element_abcds("PI2", float(i_off[0]), float(i_sh_off[0]), DN, F0))["S21"]))
        on = rows[-1]
        for r in rows:
            r["H2_rel_on_carrier_dB"] = r["H2_dBc"] + r["S21_fund_large_signal_dB"] - on["S21_fund_large_signal_dB"]
        b3[card] = {"ramp": rows, "off": off, "worst_ramp_H2_rel_on_dBc": max(r["H2_rel_on_carrier_dB"] for r in rows[:-1])}
    b3["TI_worst_level_+2.5dBm_on"] = run_pi2("TI_1N4148_TLC555LIB_on_p2p5", DIODE_CARDS["TI_1N4148_TLC555LIB"],
                                              float(i_on[0]), float(i_sh_on[0]), P_SW_MAX_dBm)
    out["b3_double_pi_large_signal"] = b3
    # b6 reverse-bias comparison: same cards, same ON currents, P0.1 bias network (shunts at 0 V)
    b6 = {}
    for card in ("TI_1N4148_TLC555LIB", "TT4n_ASSUMED"):
        for lvl, p in (("nom", P_SW_NOM_dBm), ("max", P_SW_MAX_dBm)):
            p01 = run_pi2(f"{card}_on_{lvl}_P01", DIODE_CARDS[card], float(i_on[0]), float(i_sh_on[0]), p, bias="P01")
            p02 = (b3[card]["ramp"][-1] if lvl == "nom" else
                   b3["TI_worst_level_+2.5dBm_on"] if card.startswith("TI") else
                   run_pi2(f"{card}_on_max", DIODE_CARDS[card], float(i_on[0]), float(i_sh_on[0]), p))
            b6[f"{card} @ {p:+.1f} dBm"] = {
                "P01_shunts_0V": {k: p01[k] for k in ("S21_fund_large_signal_dB", "H2_dBc", "H3_dBc", "shunt_D2_bias_V_k2_minus_a")},
                "P02_reverse_biased": {k: p02[k] for k in ("S21_fund_large_signal_dB", "H2_dBc", "H3_dBc", "shunt_D2_bias_V_k2_minus_a")},
                "H2_improvement_dB": p01["H2_dBc"] - p02["H2_dBc"], "H3_improvement_dB": p01["H3_dBc"] - p02["H3_dBc"],
                "H2_after_LPF_P02_dBc": p02["H2_dBc"] - LPF_REJ_2F0_dB}
    # ramp comparison: the same steering points with the P0.1 bias network (shunts at 0 V in key-ON)
    for card in ("TI_1N4148_TLC555LIB", "TT4n_ASSUMED"):
        on01 = run_pi2(f"{card}_on_nom_P01", DIODE_CARDS[card], float(i_on[0]), float(i_sh_on[0]), P_SW_NOM_dBm, bias="P01")
        rel01 = {}
        for i_s, i_h in pts[:-1]:
            if i_s < 10.0:
                continue
            x = run_pi2(f"{card}_ser{i_s:.3g}mA_P01", DIODE_CARDS[card], i_s, i_h, P_SW_NOM_dBm, bias="P01")
            rel01[f"{i_s:g}"] = x["H2_dBc"] + x["S21_fund_large_signal_dB"] - on01["S21_fund_large_signal_dB"]
        rel02 = {f"{r['I_D1_target_mA']:g}": r["H2_rel_on_carrier_dB"] for r in b3[card]["ramp"][:-1]
                 if r["I_D1_target_mA"] >= 10.0}
        b6[f"{card} ramp H2 rel ON carrier (I_series mA)"] = {"P01": rel01, "P02": rel02,
                                                             "worst_P01": max(rel01.values()), "worst_P02": max(rel02.values())}
    out["b6_reverse_bias_comparison_on"] = b6
    out["b5_spice_smallsignal_attenuation_curve"] = results["_ac"] = ac_curves()
    # b4 diagnostic: ON state with the OFF shunt diodes' junction capacitance removed (CJO=0, else TI card)
    # -> isolates the varactor (C_j(V)) contribution of the OFF shunt diodes to H2/H3, for both bias networks
    diag_card = TI_1N4148_CARD.replace("CJO=4P", "CJO=0")
    out["b4_diagnostic_on_shunt_CJO0"] = {
        bias: run_pi2(f"DIAG_TI_on_shuntCJO0_{bias}", DIODE_CARDS["TI_1N4148_TLC555LIB"], float(i_on[0]),
                      float(i_sh_on[0]), P_SW_NOM_dBm, shunt_card=diag_card, bias=bias) for bias in ("P01", "P02")}
    out["steering_points_mA"] = pts
    return out


# =========================================================================== (c) envelope driver
DRV = rs.DRIVER


def pwm_pwl(codes_per_tick: list[tuple[float, float, int]], t_stop: float, tr=10e-9) -> str:
    """codes_per_tick: list of (t_start, t_end, code). AVR fast PWM non-inverting: high for (code+1)/256."""
    tp = 1 / DRV["pwm_hz"]
    n = int(round(t_stop / tp))
    pts = [(0.0, 0.0)]
    vh = DRV["V5"]

    def code_at(t):
        for a, b, c in codes_per_tick:
            if a <= t < b:
                return c
        return 0

    level = 0.0
    for k in range(n):
        t = k * tp
        c = code_at(t + 1e-12)
        th = tp if c >= 255 else (c + 1) / 256 * tp
        if level == 0.0:
            pts += [(t, 0.0), (t + tr, vh)]
        if th < tp:
            pts += [(t + th, vh), (t + th + tr, 0.0)]
            level = 0.0
        else:
            level = vh
    pts.append((t_stop, level))
    # drop duplicate times
    out, last = [], -1.0
    for t, v in pts:
        if t > last:
            out.append((t, v)); last = t
    body = " ".join(f"{t:.9g} {v:g}" for t, v in out)
    # wrap long lines
    toks = body.split(" ")
    lines, cur = [], []
    for i in range(0, len(toks), 2):
        cur += toks[i:i + 2]
        if len(cur) >= 16:
            lines.append(" ".join(cur)); cur = []
    if cur:
        lines.append(" ".join(cur))
    return "VPWM pwm 0 PWL(" + "\n+ ".join(lines) + ")\n"


def driver_netlist(tag: str, schedule, t_stop: float, tmax=0.25e-6, npn: str = NPN_MAIN,
                   vpwm_dc: float | None = None) -> str:
    """P0.2 driver + switch DC network (RF parts omitted: DC/envelope only). vpwm_dc -> DC operating point."""
    d = DRV
    src = pwm_pwl(schedule, t_stop) if vpwm_dc is None else f"VPWM pwm 0 DC {vpwm_dc:g}\n"
    ops = ("v(vctl) v(vref) v(q1c) v(e1) v(q2c) v(e2) v(tail) v(vsh) v(a) v(k2) v(k3) v(m) i(v5) i(vpwm) "
           "@q1[ic] @q2[ic] @q1[ib] @d.xd1.d1[id] @d.xd2.d1[id] @d.xd3.d1[id] @d.xd4.d1[id] @d.xd5.d1[id]")
    if vpwm_dc is None:
        ctl = ("save v(vctl) i(v5) i(vpwm) v(q1c) v(e1) v(q2c) v(e2) v(k2) v(a) @q1[ic] @q2[ic] @d.xd1.d1[id] "
               "@d.xd2.d1[id] @d.xd3.d1[id] @d.xd4.d1[id] @d.xd5.d1[id]\n"
               f"tran {tmax:.4g} {t_stop:.6g} 0 {tmax:.4g}\n"
               f"wrdata drv_{tag}.txt v(vctl) @q1[ic] @q2[ic] i(v5) v(q1c) v(e1) v(q2c) v(e2) v(k2) v(a) i(vpwm)\n"
               "wrdata drvd_" + tag + ".txt @d.xd1.d1[id] @d.xd2.d1[id] @d.xd3.d1[id] @d.xd4.d1[id] @d.xd5.d1[id]\n")
    else:
        ctl = f"op\nprint {ops}\n"
    return (f"* envelope driver P0.2: PWM -> RC-RC -> level shift -> NPN steering pair ({npn}) -> 1N4148 strings ({tag})\n"
            + src +
            f"V5 v5 0 DC {d['V5']}\nR1 pwm n1 {d['R1']}\nC1 n1 0 {d['C1']}\nRa n1 vctl {d['Ra']}\nC2 vctl 0 {d['C2']}\n"
            f"Rb v5 vctl {d['Rb']}\nRc vctl 0 {d['Rc']}\n"
            f"Rr1 v5 vref {d['Rr1']:g}\nRr2 vref 0 {d['Rr2']:g}\n"
            f"Q1 q1c vctl e1 QNPN\nQ2 q2c vref e2 QNPN\nRe1 e1 tail {d['Re']}\nRe2 e2 tail {d['Re']}\nRT tail 0 {d['RT']}\n"
            # V_SH = V_A - 2 x 1N4148W, bleed to GND (feeds the shunt anode nodes A, M, B through their RFCs)
            f"XDV1 v5 vs1 DIO\nXDV2 vs1 vsh DIO\nRbleed vsh 0 {d['R_bleed']:g}\nCvsh vsh 0 10n\n"
            # series string: V_A -> RFC(DCR) -> A' island -> D1 -> M' -> stacking choke -> D4 -> B' -> RFC -> Q1
            f"RrfA1 v5 a1 {RFC_DCR_ASSUMED}\nXD1 a1 mp DIO\nRst mp mpp {RFC_DCR_ASSUMED}\nRpuI v5 mp {d['R_pu']:g}\n"
            f"XD4 mpp bp DIO\nRpuB v5 bp {d['R_pu']:g}\nRrfQ bp q1c {RFC_DCR_ASSUMED}\n"
            # shunt diodes D2 (node A), D3 (node M), D5 (node B), anodes fed from V_SH; ballasts to Q2
            f"RrfA vsh a {RFC_DCR_ASSUMED}\nXD2 a k2 DIO\nRpu2 v5 k2 {d['R_pu']:g}\nRb2 k2 q2c 22\n"
            f"RrfM vsh m {RFC_DCR_ASSUMED}\nXD3 m k3 DIO\nRpu3 v5 k3 {d['R_pu']:g}\nRb3 k3 q2c 22\n"
            f"RrfB vsh b {RFC_DCR_ASSUMED}\nXD5 b k5 DIO\nRpu5 v5 k5 {d['R_pu']:g}\nRb5 k5 q2c22 22\nVAMsh5 q2c22 q2c DC 0\n"
            f".model QNPN NPN({npn_card(npn)})\n" + diode_model_lines("TI", TI_1N4148_CARD, DN["Ls"]) +
            ".options reltol=1e-4\n"
            f".control\nset wr_singlescale\nset wr_vecnames\noption numdgt=9\n{ctl}"
            "quit\n.endc\n.end\n")


def driver_op(npn: str, code: int) -> dict:
    """DC operating point of the driver at a steady PWM code (average PWM voltage as a DC source)."""
    tag = f"op_{npn}_code{code}"
    net = NET_DIR / f"driver_{tag}.cir"
    v = DRV["V5"] * (min(code + 1, 256) / 256 if code < 255 else 1.0) if code > 0 else 0.0
    net.write_text(driver_netlist(tag, [], 0.0, npn=npn, vpwm_dc=v))
    o = _op_values(ngspice(net))
    g = lambda k: o.get(k, float("nan"))
    i_sh = (g("@d.xd2.d1[id]") + g("@d.xd3.d1[id]") + g("@d.xd5.d1[id]")) * 1e3
    return {"npn_card": npn, "code": code, "V_pwm_avg_V": v, "V_ctl_V": g("v(vctl)"), "V_ref_V": g("v(vref)"),
            "I_D1_mA": g("@d.xd1.d1[id]") * 1e3, "I_D4_mA": g("@d.xd4.d1[id]") * 1e3, "I_shunt_diodes_total_mA": i_sh,
            "Ic_Q1_mA": g("@q1[ic]") * 1e3, "Ic_Q2_mA": g("@q2[ic]") * 1e3,
            "Vce_Q1_V": g("v(q1c)") - g("v(e1)"), "Vce_Q2_V": g("v(q2c)") - g("v(e2)"),
            "P_Q1_mW": g("@q1[ic]") * (g("v(q1c)") - g("v(e1)")) * 1e3,
            "V_SH_V": g("v(vsh)"), "shunt_D2_bias_V": g("v(k2)") - g("v(a)"), "shunt_D3_bias_V": g("v(k3)") - g("v(m)"),
            "I_5V_rail_mA": -g("i(v5)") * 1e3, "I_pwm_pin_mA": -g("i(vpwm)") * 1e3,
            "I_total_from_5V_incl_pwm_pin_mA": (-g("i(v5)") - g("i(vpwm)")) * 1e3}


def part_c(results: dict) -> dict:
    # P0.2 LUT re-derived from the Python nominal curve of the re-tuned driver (still to be calibrated on hardware)
    calc_lut = rs.predistortion_table(rs.transfer_vs_vctl("PI2", DN)).tolist()
    lut = calc_lut
    tick = 1 / DRV["tick_hz"]
    T = DRV["ramp_ticks"] * tick
    (t1, t2), = [(0.010, 0.030)]
    t_stop = 0.040
    sched = []
    for j in range(20):
        sched.append((t1 - T / 2 + j * tick, t1 - T / 2 + (j + 1) * tick, lut[j]))
        sched.append((t2 - T / 2 + j * tick, t2 - T / 2 + (j + 1) * tick, lut[19 - j]))
    sched.append((t1 + T / 2, t2 - T / 2, 255))
    net = NET_DIR / "driver_dot60wpm.cir"
    net.write_text(driver_netlist("dot60wpm", sched, t_stop))
    t_run = time.time()
    ngspice(net)
    t_run = time.time() - t_run
    w = read_wrdata(RAW_DIR / "drv_dot60wpm.txt")
    wd = read_wrdata(RAW_DIR / "drvd_dot60wpm.txt")
    t = w["time"]
    names = list(wd.keys())
    i_d1 = wd[names[1]] * 1e3
    i_d4 = wd[names[4]] * 1e3
    i_sh = (wd[names[2]] + wd[names[3]] + wd[names[5]]) * 1e3
    # RF amplitude through the Python small-signal attenuator (nominal diodes) driven by SIMULATED currents
    i_ser = np.clip(0.5 * (i_d1 + i_d4), 0, None)
    a = np.abs(rs.chain_s(rs.element_abcds("PI2", i_ser, np.clip(i_sh, 0, None), DN, F0, sh_is_diode_current=True))["S21"])
    on_mask = (t > 0.018) & (t < 0.022)
    a_on = float(np.mean(a[on_mask]))
    an = a / a_on
    # uniform resample for edge metrics
    fs = 200_000.0
    tu = np.arange(0, t_stop, 1 / fs)
    au = np.interp(tu, t, an)
    em = rs.edge_metrics(tu, au, [(t1, t2)], fs)
    iu = np.interp(tu, t, i_ser) / np.mean(i_ser[on_mask])
    em_i = rs.edge_metrics(tu, iu, [(t1, t2)], fs)
    # same simulated currents mapped through the SPICE (.ac) attenuation curves of part (b5)
    env_spice, a_spice = {}, {}
    for card, rows in results.get("_ac", {}).items():
        xs = np.log10(np.maximum(np.array([r_["I_D1_mA"] for r_ in rows]), 1e-7))
        ys = 10 ** (np.array([r_["S21_dB"] for r_ in rows]) / 20)
        o = np.argsort(xs)
        ac_ = np.interp(np.log10(np.maximum(i_ser, 1e-7)), xs[o], ys[o])
        ac_ = ac_ / np.mean(ac_[on_mask])
        a_spice[card] = ac_
        env_spice[card] = rs.edge_metrics(tu, np.interp(tu, t, ac_), [(t1, t2)], fs)
    # Python reference (same LUT, nominal diodes)
    curve = rs.transfer_vs_vctl("PI2", DN)
    on, tt = rs.key_edges(None, 60, single_dot=True)
    tp, ap = rs.envelope_chain(on, tt, np.array(lut), curve, fs)
    em_py = rs.edge_metrics(tp, ap, on, fs)
    # static points
    off_mask = (t > 0.002) & (t < 0.0074)
    static = {"V_ctl_off_V": float(np.mean(w["v(vctl)"][off_mask])), "V_ctl_on_V": float(np.mean(w["v(vctl)"][on_mask])),
              "I_series_D1_off_mA": float(np.mean(i_d1[off_mask])), "I_series_D1_on_mA": float(np.mean(i_d1[on_mask])),
              "I_series_D4_on_mA": float(np.mean(i_d4[on_mask])),
              "I_shunt_total_off_mA": float(np.mean(i_sh[off_mask])), "I_shunt_total_on_mA": float(np.mean(i_sh[on_mask])),
              "I_supply_5V_off_mA": float(-np.mean(w["i(v5)"][off_mask]) * 1e3),
              "I_supply_5V_on_mA": float(-np.mean(w["i(v5)"][on_mask]) * 1e3),
              "I_supply_5V_min_max_mA": [float(-np.max(w["i(v5)"]) * 1e3), float(-np.min(w["i(v5)"]) * 1e3)],
              "Vce_Q1_on_min_V": float(np.min((w["v(q1c)"] - w["v(e1)"])[on_mask])),
              "Vce_Q2_off_min_V": float(np.min((w["v(q2c)"] - w["v(e2)"])[off_mask])),
              "Vce_Q1_min_whole_dot_V": float(np.min(w["v(q1c)"] - w["v(e1)"])),
              "shunt_D2_bias_on_V": float(np.mean((w["v(k2)"] - w["v(a)"])[on_mask])),
              "I_pwm_pin_on_mA": float(-np.mean(w["i(vpwm)"][on_mask]) * 1e3),
              "I_supply_5V_step_mA": float(-(np.mean(w["i(v5)"][on_mask]) - np.mean(w["i(v5)"][off_mask])) * 1e3),
              "I_supply_incl_pwm_pin_step_mA": float(-(np.mean((w["i(v5)"] + w["i(vpwm)"])[on_mask])
                                                       - np.mean((w["i(v5)"] + w["i(vpwm)"])[off_mask])) * 1e3),
              "key_off_S21_rel_on_dB": float(db(np.mean(an[off_mask])))}
    i1c, i2c = rs.steering(np.array([rs.v_ctl_of_code(0), rs.v_ctl_of_code(255)]))
    py_static = {"V_ctl_off_V": float(rs.v_ctl_of_code(0)), "V_ctl_on_V": float(rs.v_ctl_of_code(255)),
                 "I_series_off_mA": float(i1c[0]), "I_series_on_mA": float(i1c[1]),
                 "I_shunt_total_off_mA": float(i2c[0]), "I_shunt_total_on_mA": float(i2c[1])}
    # PWM ripple at a steady code (worst code per Python = 222)
    code_r = int(rs.pwm_ripple_sidebands(curve)["at_code"])
    net2 = NET_DIR / "driver_ripple_steady.cir"
    net2.write_text(driver_netlist("ripple", [(0.0, 0.012, code_r)], 0.012, tmax=0.1e-6))
    ngspice(net2)
    w2 = read_wrdata(RAW_DIR / "drv_ripple.txt")
    wd2 = read_wrdata(RAW_DIR / "drvd_ripple.txt")
    n2 = list(wd2.keys())
    t2v = w2["time"]
    tp_pwm = 1 / DRV["pwm_hz"]
    nper = 50
    tt2 = t2v[-1] - nper * tp_pwm + np.arange(nper * 512) * tp_pwm / 512
    i_s2 = np.interp(tt2, t2v, 0.5 * (wd2[n2[1]] + wd2[n2[4]]) * 1e3)
    i_h2 = np.interp(tt2, t2v, (wd2[n2[2]] + wd2[n2[3]] + wd2[n2[5]]) * 1e3)
    a2 = np.abs(rs.chain_s(rs.element_abcds("PI2", np.clip(i_s2, 0, None), np.clip(i_h2, 0, None), DN, F0,
                                             sh_is_diode_current=True))["S21"])
    c = np.fft.rfft(a2) / len(a2) * 2
    sb = 0.5 * abs(c[nper]) / a_on
    vc = np.interp(tt2, t2v, w2["v(vctl)"])
    cv = np.fft.rfft(vc) / len(vc) * 2
    ripple = {"code": code_r, "V_ctl_ripple_62k5_Vpk": float(abs(cv[nper])),
              "sideband_62k5_dBc": float(db(sb)),
              "python_worst_sideband_dBc": float(rs.pwm_ripple_sidebands(curve)["worst_sideband_dBc"]),
              "python_V_ctl_ripple_Vpk": float((2 * DRV["V5"] / np.pi) * abs(np.sin(np.pi * code_r / 256)) *
                                               rs.filter_metrics()["H_pwm_abs"])}
    # DC operating points at code 0 / 255 with three NPN cards (headroom and current sensitivity)
    ops = {f"{npn} code{cd}": driver_op(npn, cd) for npn in (NPN_MAIN, "MMBT3904_DiodesInc_QucsLib", "PN2222_Fairchild")
           for cd in (0, 255)}
    py_ops = {f"code{cd}": rs.driver_static(cd) for cd in (0, 255)}
    results["_curves_c"] = {"t": t, "an": an, "i_ser": i_ser, "i_sh": i_sh, "vctl": w["v(vctl)"], "tp": tp, "ap": ap, "a_spice": a_spice}
    return {"lut_used": lut, "lut_python_recomputed": calc_lut, "run_time_s": t_run,
            "edge_metrics_rf_amplitude_sim": em, "edge_metrics_series_current_sim": em_i,
            "edge_metrics_python_envelope_chain": em_py,
            "edge_metrics_rf_amplitude_sim_currents_spice_ac_curve": env_spice, "static_sim": static, "static_python": py_static,
            "pwm_ripple": ripple, "dc_operating_points_sim": ops, "dc_operating_points_python": py_ops,
            "note": "RF amplitude = |S21| of the Python small-signal attenuator (nominal ASSUMED diodes) evaluated "
                    "with the SIMULATED diode currents (hybrid). AVR PWM high time (code+1)/256 (Python: code/255)."}


# =========================================================================== report helpers
def plots(results, a, b, c):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    for st, ls in (("on", "-"), ("off", "-")):
        f, sq, sp = results["_curves_a"][("nominal", st)]
        ax[0 if st == "on" else 1].plot(f / 1e6, db(sq["S21"]), label="S21 qucsator")
        ax[0 if st == "on" else 1].plot(f / 1e6, db(sp["S21"]), "--", label="S21 Python")
        ax[0 if st == "on" else 1].plot(f / 1e6, db(sq["S11"]), label="S11 qucsator")
        ax[0 if st == "on" else 1].plot(f / 1e6, db(sp["S11"]), ":", label="S11 Python")
    for i, st in enumerate(("ON", "OFF")):
        ax[i].axvline(F0 / 1e6, color="k", lw=0.5); ax[i].grid(alpha=0.3); ax[i].legend(fontsize=7)
        ax[i].set_xlabel("MHz"); ax[i].set_ylabel("dB")
        ax[i].set_title(f"SIMULATED qucsator_rf vs CALCULATED: PI2 {st}, nominal ASSUMED diodes", fontsize=8)
    fig.tight_layout(); fig.savefig(RES_DIR / "switch_sparams_qucsator_vs_python.png", dpi=120); plt.close(fig)

    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    py = b["python_qs_series_reference"]
    ax[0].semilogx([p["I_dc_mA"] for p in py], [p["H2_dBc"] for p in py], "k--o", label="Python quasi-static")
    for card, rows in b["b2_single_series_diode_charge_storage"].items():
        ax[0].semilogx([r["I_dc_mA"] for r in rows], [r["H2_dBc"] for r in rows], "-o", ms=3, label=card)
    ax[0].set_title("H2, single series diode, -1.5 dBm (ngspice-47)", fontsize=8)
    for card, d in b["b3_double_pi_large_signal"].items():
        if "ramp" in d:
            rr = d["ramp"]
            ax[1].semilogx([r["I_D1_target_mA"] for r in rr], [r["H2_dBc"] for r in rr], "-o", label=f"H2 {card}")
            ax[1].semilogx([r["I_D1_target_mA"] for r in rr], [r["H3_dBc"] for r in rr], ":s", label=f"H3 {card}")
    ax[1].set_title("double-pi along the ramp, -1.5 dBm (ngspice-47)", fontsize=8)
    for x in ax:
        x.set_xlabel("series diode current (mA)"); x.set_ylabel("dBc"); x.grid(alpha=0.3); x.legend(fontsize=6)
    fig.tight_layout(); fig.savefig(RES_DIR / "switch_harmonics_vs_bias.png", dpi=120); plt.close(fig)

    cc = results["_curves_c"]
    fig, ax = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
    ax[0].plot(cc["t"] * 1e3, cc["i_ser"], label="series diode current (sim)")
    ax[0].plot(cc["t"] * 1e3, cc["i_sh"], label="shunt total (sim)")
    ax[0].set_ylabel("mA"); ax[0].grid(alpha=0.3); ax[0].legend(fontsize=7)
    ax[0].set_title("SIMULATED ngspice-47 envelope driver P0.2 (MMBT2222A Diodes Inc. + TI 1N4148 cards), 60 WPM dot", fontsize=8)
    ax[1].plot(cc["t"] * 1e3, cc["an"], label="RF amplitude (sim currents -> Python attenuator)")
    ax[1].plot(cc["tp"] * 1e3, cc["ap"], "--", label="Python envelope_chain (CALCULATED)")
    for card, a_ in cc["a_spice"].items():
        ax[1].plot(cc["t"] * 1e3, a_, lw=0.8, label=f"sim currents -> SPICE .ac curve ({card})")
    ax[1].set_xlabel("ms"); ax[1].set_ylabel("rel. amplitude"); ax[1].grid(alpha=0.3); ax[1].legend(fontsize=7)
    fig.tight_layout(); fig.savefig(RES_DIR / "switch_envelope_driver.png", dpi=120); plt.close(fig)


def write_csv(a, b, c):
    rows = ["block,quantity,condition,calculated,simulated,abs_diff,pct_diff,tool"]

    def add(q, cond, calc, sim, tool):
        d = sim - calc
        pct = abs(d) / abs(calc) * 100 if calc else float("nan")
        rows.append(f"switch,{q},{cond},{calc:.4f},{sim:.4f},{d:.4f},{pct:.2f},{tool}")
    for corner, r in a["corners"].items():
        for st in ("on", "off"):
            for k in ("S21", "S11"):
                add(f"{k}_dB", f"{st} {corner}", r[st][k]["python_dB"], r[st][k]["qucsator_dB"], "qucsator_rf")
    for r in b["b1_harness_quasistatic_same_model"]:
        for k in ("IL_fund_dB", "H2_dBc", "H3_dBc"):
            add(k, f"QS harness {r['I_dc_mA']:g} mA", r["python_qs_series"][k], r["ngspice"][k], "ngspice")
    for card, d in b["b3_double_pi_large_signal"].items():
        if "ramp" not in d:
            continue
        for r in d["ramp"]:
            add("S21_fund_dB", f"PI2 {card} {r['I_D1_target_mA']:.3g} mA", r["python_smallsignal_S21_dB"],
                r["S21_fund_large_signal_dB"], "ngspice")
        add("S21_off_dB", f"PI2 {card} OFF", d["off"]["python_smallsignal_S21_dB"], d["off"]["S21_fund_large_signal_dB"], "ngspice")
    add("rise_10_90_ms", "60 WPM dot", c["edge_metrics_python_envelope_chain"]["rise_10_90_ms"],
        c["edge_metrics_rf_amplitude_sim"]["rise_10_90_ms"], "ngspice+python")
    add("rise_50_delay_ms", "60 WPM dot", c["edge_metrics_python_envelope_chain"]["rise_50_delay_ms"],
        c["edge_metrics_rf_amplitude_sim"]["rise_50_delay_ms"], "ngspice+python")
    (RES_DIR / "rf_switch_comparison.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")


def main() -> int:
    NET_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    missing = [n for n, p in (("ngspice", NGSPICE), ("qucsator_rf", QUCSATOR)) if not p.exists()]
    if missing:
        print(f"BLOCKED: simulator(s) missing: {missing}. Set CW_NGSPICE / CW_QUCSATOR. No results written.")
        return 2
    t0 = time.time()
    results: dict = {}
    a = part_a(results); print(f"(a) qucsator done {time.time() - t0:.1f} s")
    b = part_b(results); print(f"(b) ngspice large-signal done {time.time() - t0:.1f} s")
    c = part_c(results); print(f"(c) envelope driver done {time.time() - t0:.1f} s")
    plots(results, a, b, c)
    write_csv(a, b, c)
    on = b["b3_double_pi_large_signal"]["TI_1N4148_TLC555LIB"]["ramp"][-1]
    off = b["b3_double_pi_large_signal"]["TI_1N4148_TLC555LIB"]["off"]
    on4 = b["b3_double_pi_large_signal"]["TT4n_ASSUMED"]["ramp"][-1]
    off4 = b["b3_double_pi_large_signal"]["TT4n_ASSUMED"]["off"]
    summary = {
        "IL_on_dB_qucsator_nominal": -a["corners"]["nominal"]["on"]["S21"]["qucsator_dB"],
        "IL_on_dB_qucsator_worst": -a["corners"]["worst"]["on"]["S21"]["qucsator_dB"],
        "isolation_dB_qucsator_nominal": -a["corners"]["nominal"]["off"]["S21"]["qucsator_dB"],
        "isolation_dB_qucsator_worst": -a["corners"]["worst"]["off"]["S21"]["qucsator_dB"],
        "IL_on_dB_ngspice_TI": -on["S21_fund_large_signal_dB"], "IL_on_dB_ngspice_TT4n": -on4["S21_fund_large_signal_dB"],
        "isolation_dB_ngspice_TI": -off["S21_fund_large_signal_dB"], "isolation_dB_ngspice_TT4n": -off4["S21_fund_large_signal_dB"],
        "H2_on_dBc_TI": on["H2_dBc"], "H3_on_dBc_TI": on["H3_dBc"],
        "rise_10_90_ms_sim": c["edge_metrics_rf_amplitude_sim"]["rise_10_90_ms"],
        "targets": {"IL_on_max_dB": 1.1, "isolation_min_dB": 50.0, "isolation_design_dB": 56.0,
                    "key_off_max_dBc": -50.0, "H2_after_LPF_max_dBc": H2_TARGET_AFTER_LPF_dBc,
                    "Vce_Q1_on_min_V": 1.5, "rise_10_90_ms_python_ideal_rc": 2.95},
    }
    b6 = b["b6_reverse_bias_comparison_on"]
    st = c["static_sim"]
    ops = c["dc_operating_points_sim"]
    h2_p02 = [v["P02_reverse_biased"]["H2_dBc"] for k, v in b6.items() if "P01_shunts_0V" in v]
    worst_ramp = max(b["b3_double_pi_large_signal"][k]["worst_ramp_H2_rel_on_dBc"] for k in ("TI_1N4148_TLC555LIB", "TT4n_ASSUMED"))
    summary.update({
        "H2_on_dBc_TI_P01_shunts_0V": b6[f"TI_1N4148_TLC555LIB @ {P_SW_NOM_dBm:+.1f} dBm"]["P01_shunts_0V"]["H2_dBc"],
        "H2_on_dBc_TI_P02_reverse_biased": b6[f"TI_1N4148_TLC555LIB @ {P_SW_NOM_dBm:+.1f} dBm"]["P02_reverse_biased"]["H2_dBc"],
        "H2_improvement_dB": {k: v["H2_improvement_dB"] for k, v in b6.items() if "H2_improvement_dB" in v},
        "H2_worst_on_P02_dBc": max(h2_p02), "H2_worst_on_after_LPF_P02_dBc": max(h2_p02) - LPF_REJ_2F0_dB,
        "H2_worst_ramp_rel_on_P02_dBc": worst_ramp,
        "H2_worst_ramp_rel_on_P01_same_points_dBc": max(v["worst_P01"] for v in b6.values() if "worst_P01" in v), "H2_worst_ramp_after_LPF_P02_dBc": worst_ramp - LPF_REJ_2F0_dB,
        "shunt_reverse_bias_on_V_sim": st["shunt_D2_bias_on_V"],
        "Vce_Q1_on_min_V_tran": st["Vce_Q1_on_min_V"],
        "Vce_Q1_on_V_all_cards": {k: v["Vce_Q1_V"] for k, v in ops.items() if k.endswith("code255")},
        "I_series_on_mA_all_cards": {k: v["I_D1_mA"] for k, v in ops.items() if k.endswith("code255")},
        "supply_step_5V_mA": st["I_supply_5V_step_mA"], "supply_step_incl_pwm_pin_mA": st["I_supply_incl_pwm_pin_step_mA"],
        "key_off_dBc_envelope_python_attenuator": st["key_off_S21_rel_on_dB"],
        "key_off_dBc_ngspice_TI_with_60dB_floor": float(rs.with_floor_db(off["S21_fund_large_signal_dB"]
                                                                         - on["S21_fund_large_signal_dB"])),
        "pwm_sideband_dBc": c["pwm_ripple"]["sideband_62k5_dBc"],
    })
    s = summary
    summary["pass"] = {
        "IL_le_1p1dB_qucsator_worst": s["IL_on_dB_qucsator_worst"] <= 1.1,
        "IL_le_1p1dB_ngspice_TI": s["IL_on_dB_ngspice_TI"] <= 1.1,
        "isolation_ge_50dB_qucsator_worst": s["isolation_dB_qucsator_worst"] >= 50,
        "isolation_ge_50dB_ngspice_TI": s["isolation_dB_ngspice_TI"] >= 50,
        "isolation_ge_50dB_ngspice_TT4n": s["isolation_dB_ngspice_TT4n"] >= 50,
        "key_off_le_-50dBc": max(s["key_off_dBc_envelope_python_attenuator"], s["key_off_dBc_ngspice_TI_with_60dB_floor"]) <= -50,
        "H2_after_LPF_le_-46dBc_on_and_ramp": max(s["H2_worst_on_after_LPF_P02_dBc"], s["H2_worst_ramp_after_LPF_P02_dBc"]) <= -46,
        "H2_on_improved_by_reverse_bias": all(v > 0 for v in s["H2_improvement_dB"].values()),
        "Vce_Q1_ge_1p5V_all_cards": min(s["Vce_Q1_on_V_all_cards"].values()) >= 1.5 and s["Vce_Q1_on_min_V_tran"] >= 1.5,
        "pwm_sideband_le_-46dBc": s["pwm_sideband_dBc"] <= -46,
        "rise_within_0p3ms_of_python": bool(abs(s["rise_10_90_ms_sim"] - c["edge_metrics_python_envelope_chain"]["rise_10_90_ms"]) < 0.3),
    }
    summary["pass"] = {k: bool(v) for k, v in summary["pass"].items()}
    out = {"status": "SIMULATED (qucsator_rf / ngspice-47) with ASSUMED and third-party generic model cards; "
                     "NOT MEASURED. Not a 1N4148W vendor model.",
           "tool_versions": tool_versions(), "model_provenance": model_provenance(),
           "rf_level_at_switch_dBm": {"nominal": P_SW_NOM_dBm, "worst": P_SW_MAX_dBm},
           "summary": summary, "a_qucsator_smallsignal": a, "b_ngspice_large_signal": b, "c_envelope_driver": c,
           "runtime_s": time.time() - t0}
    (RES_DIR / "rf_switch_sim.json").write_text(json.dumps(out, indent=2, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)),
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
