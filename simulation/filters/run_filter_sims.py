"""Proposed BPF / LPF-C7 circuit simulation (BPF = filter_synthesis.PROPOSED_BPF, i.e. the ES-stocked
BPF-ES since 2026-12-16; the superseded BPF-T3W can be re-run with env CW_BPF=BPF-T3W) in Qucs-S's RF engine (qucsator_rf) and comparison with
the CALCULATED Python lumped model (calculations/filter_synthesis.py).

Status of every simulator number produced here: SIMULATED (qucsator_rf, bundled with Qucs-S 26.2.0)
on ASSUMED component models (the same ASSUMED Q / SRF / ESR / ESL / ground-L / pad-C values used by
filter_synthesis.py) and, for the layout-aware variant, an ASSUMED FR-4 substrate and ASSUMED trace
geometry. NOT MEASURED.

Variants (netlists written to simulation/filters/netlists/):
  ideal      - lossless L/C, snapped values. Topology/port/parser check (must match Python to ~1e-9 dB).
  same       - "same-model": replicates filter_synthesis.realistic_model() element by element:
               inductor = (R_s(f) + L) || Cp, with R_s(f) = w0*L/Q0*sqrt(f/f0) realised as a
               frequency-dependent RF equation-defined device (RFEDD, Y-type 2-port, F = frequency);
               capacitor = C + ESR + ESL; every shunt part has its own ground-return L; pad C at the
               input node and after every series element (two pads at the BPF->LPF junction, exactly
               as Python's ABCD cascade does).
  constR     - native-components-only: as "same" but R_s is a plain resistor equal to w0*L/Q0
               (exact at f0, sqrt(n) too small at harmonic n). Quantifies the Q-law model difference.
  layout     - layout-aware: "same" component models but the lumped ground-L and pad-C are replaced by
               microstrip interconnect (MLIN / MSTEP / MTEE / MCROSS) and MVIA vias on an ASSUMED FR-4
               substrate; plus a sensitivity sweep of trace length, width and via count.

Monte Carlo: 200 runs, seed 20261215, the same tolerance spreads and draw order as
filter_synthesis.monte_carlo(); the netlist is rewritten per run; Python is evaluated on the identical
200 samples so the comparison is run-by-run.

Run (from repo root):  py simulation/filters/run_filter_sims.py      (~1-2 min)
Simulator path: env CW_QUCSATOR, default C:/Users/ACER/tools/qucs-s-26.2.0/bin/qucsator_rf.exe.
If the simulator is missing the script prints BLOCKED and exits with code 2.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CALC = ROOT / "calculations"
if str(CALC) not in sys.path:
    sys.path.insert(0, str(CALC))

import filter_synthesis as fs  # noqa: E402  (read-only use of the CALCULATED model)
import harmonic_rejection as hr  # noqa: E402
from params import P, revision  # noqa: E402

DEFAULT_QUCSATOR = Path(r"C:\Users\ACER\tools\qucs-s-26.2.0\bin\qucsator_rf.exe")
NETDIR, RAWDIR, RESDIR = HERE / "netlists", HERE / "raw", HERE / "results"
Z0 = 50.0
F0 = P("carrier", "f_carrier_Hz")
NH = P("carrier", "harmonics_to_check")
CEIL = fs.CEIL
MC_RUNS = 200
MC_SEED = fs.MC_DEFAULT_SEED

# ASSUMED substrate / layout (layout-aware variant only)
SUBST = {"er": 4.5, "h_mm": 1.6, "t_um": 35.0, "tand": 0.02, "rho": 0.022e-6, "D": 0.15e-6,
         "status": "ASSUMED (generic 2-layer FR-4; replace with the fabricator's / measured stack-up)"}
SUBST_LINE = ('SUBST:Sub1 er="4.5" h="1.6 mm" t="35 um" tand="0.02" rho="0.022e-6" D="0.15e-6"')


@dataclass(frozen=True)
class Geom:
    """ASSUMED layout geometry (mm). W50 = 3.0 mm verified in qucsator to give |S11| < -45 dB at f0
    for a 100 mm line on the ASSUMED substrate (see results JSON 'layout_geometry_checks')."""
    W50: float = 3.0       # 50-ohm feed width
    feed: float = 2.0      # 50-ohm feed length at each filter port
    Wi: float = 0.9        # interconnect width inside the filter (= 0603 pad width)
    seg: float = 2.5       # trace length between adjacent junctions (excl. component body)
    stub: float = 1.0      # junction -> shunt-part pad
    gpad: float = 0.6      # shunt-part ground pad -> via
    nvia: int = 2          # vias per shunt part (parallel, mutual coupling ignored)
    Dvia: float = 0.3      # via drill diameter
    link: float = 10.0     # 50-ohm line BPF -> LPF in the layout-aware cascade


GEOM0 = Geom()
LAYOUT_CASES = {
    "nominal (seg 2.5 mm, W 0.9 mm, 2 vias)": GEOM0,
    "seg 1.0 mm": replace(GEOM0, seg=1.0),
    "seg 4.0 mm": replace(GEOM0, seg=4.0),
    "1 via per part": replace(GEOM0, nvia=1),
    "3 vias per part": replace(GEOM0, nvia=3),
    "W 3.0 mm (50-ohm width) traces": replace(GEOM0, Wi=3.0),
}


# --------------------------------------------------------------------------------------
# Simulator access
# --------------------------------------------------------------------------------------
class SimulatorMissing(RuntimeError):
    pass


def qucsator_path() -> Path:
    return Path(os.environ.get("CW_QUCSATOR", str(DEFAULT_QUCSATOR)))


def qucsator_version(exe: Path) -> str:
    r = subprocess.run([str(exe), "-v"], capture_output=True, text=True, timeout=60)
    m = re.search(r"Qucsator\s+(\S+)", r.stdout + r.stderr)
    return m.group(0) if m else "unknown"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


_UNUM = r"(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?|inf|nan"
_CPLX = re.compile(rf"^([+-]?(?:{_UNUM}))(?:([+-])j({_UNUM}))?$")


def parse_value(tok: str) -> complex:
    """Parse one qucsator dataset value: '+1.0e+00', '+a+jb' or '+a-jb'."""
    m = _CPLX.match(tok.strip())
    if not m:
        raise ValueError(f"cannot parse qucsator value {tok!r}")
    re_part = float(m.group(1))
    if m.group(2) is None:
        return complex(re_part, 0.0)
    im = float(m.group(3))
    return complex(re_part, -im if m.group(2) == "-" else im)


def parse_dat(text: str) -> dict[str, np.ndarray]:
    """Parse a Qucs dataset (<indep ...> / <dep ...> blocks) into name -> complex array."""
    out: dict[str, np.ndarray] = {}
    for m in re.finditer(r"<(indep|dep)\s+(\S+)[^>]*>\s*(.*?)\s*</\1>", text, re.S):
        vals = [parse_value(t) for t in m.group(3).split()]
        out[m.group(2)] = np.array(vals, dtype=complex)
    if not out:
        raise ValueError("no data blocks found in dataset")
    return out


# qucsator warns when the strip thickness is < 3 skin depths (low-frequency points, f < ~40 MHz for
# 35 um copper): its microstrip conductor-loss formula is then approximate. Accepted and recorded.
KNOWN_WARNING = re.compile(r"conductor loss calculation invalid for line height")
WARNINGS_SEEN: dict[str, int] = {}


def run_netlist(netlist: str, exe: Path, workdir: Path, name: str, keep_dat: Path | None = None,
                timeout: float = 300) -> dict[str, np.ndarray]:
    if not exe.exists():
        raise SimulatorMissing(str(exe))
    workdir.mkdir(parents=True, exist_ok=True)
    net, dat = workdir / f"{name}.net", workdir / f"{name}.dat"
    net.write_text(netlist, encoding="ascii")
    if dat.exists():
        dat.unlink()
    r = subprocess.run([str(exe), "-i", str(net), "-o", str(dat)], capture_output=True, text=True,
                       timeout=timeout)
    log = r.stdout + r.stderr
    bad = [ln for ln in log.splitlines() if re.search(r"error|warning", ln, re.I)
           and not KNOWN_WARNING.search(ln)]
    n_known = sum(1 for ln in log.splitlines() if KNOWN_WARNING.search(ln))
    if n_known:
        key = re.sub(r"_\d+$", "", name)
        WARNINGS_SEEN[key] = max(WARNINGS_SEEN.get(key, 0), n_known)
    if r.returncode != 0 or not dat.exists() or bad:
        raise RuntimeError(f"qucsator failed for {name} (rc={r.returncode}): {bad or log[-2000:]}")
    text = dat.read_text()
    if keep_dat is not None:
        keep_dat.write_text(text)
    return parse_dat(text)


def sim_sparams(netlist: str, exe: Path, workdir: Path, name: str, keep_dat: Path | None = None):
    d = run_netlist(netlist, exe, workdir, name, keep_dat)
    f = d["frequency"].real
    order = np.argsort(f)
    g = lambda k: d[k][order]  # noqa: E731
    return f[order], (g("S[1,1]"), g("S[2,1]"), g("S[1,2]"), g("S[2,2]"))


# --------------------------------------------------------------------------------------
# Netlist generation
# --------------------------------------------------------------------------------------
def _fmt(v: float, unit: str, scale: float) -> str:
    return f"{v / scale:.12g} {unit}"


class Netlist:
    def __init__(self, title: str):
        self.lines = [f"# {title}"]
        self.eqns: list[str] = []
        self._n = 0
        self.uses_ms = False

    def node(self, p: str = "n") -> str:
        self._n += 1
        return f"{p}{self._n}"

    def add(self, s: str):
        self.lines.append(s)

    # ---- primitive parts -------------------------------------------------------------
    def L(self, tag, a, b, L):
        self.add(f'L:{tag} {a} {b} L="{_fmt(L, "nH", 1e-9)}"')

    def C(self, tag, a, b, C):
        self.add(f'C:{tag} {a} {b} C="{_fmt(C, "pF", 1e-12)}"')

    def R(self, tag, a, b, R):
        self.add(f'R:{tag} {a} {b} R="{R:.12g} Ohm" Temp="26.85" Tc1="0.0" Tc2="0.0" Tnom="26.85"')

    def R_f(self, tag, a, b, R0, f0):
        """Series resistor R(f) = R0*sqrt(f/f0) as a Y-type RFEDD 2-port (floating admittance)."""
        self.add(f'RFEDD:{tag} {a} {b} Type="Y" duringDC="open" P11="{tag}.P11" P12="{tag}.P12" '
                 f'P21="{tag}.P12" P22="{tag}.P11"')
        expr = f"{R0:.15g}*sqrt(F/{f0:.15g})"
        self.eqns.append(f'Eqn:Eq{tag} {tag}.P11="1/({expr})" {tag}.P12="-1/({expr})" Export="no"')

    def mlin(self, tag, a, b, W, L):
        self.uses_ms = True
        self.add(f'MLIN:{tag} {a} {b} Subst="Sub1" W="{W:.6g} mm" L="{L:.6g} mm" Model="Hammerstad" '
                 f'DispModel="Kirschning" Temp="26.85"')

    def mstep(self, tag, a, b, W1, W2):
        self.uses_ms = True
        self.add(f'MSTEP:{tag} {a} {b} Subst="Sub1" W1="{W1:.6g} mm" W2="{W2:.6g} mm" '
                 f'MSDispModel="Kirschning" MSModel="Hammerstad"')

    def mtee(self, tag, a, b, c, W):
        self.uses_ms = True
        self.add(f'MTEE:{tag} {a} {b} {c} Subst="Sub1" W1="{W:.6g} mm" W2="{W:.6g} mm" W3="{W:.6g} mm" '
                 f'MSDispModel="Kirschning" MSModel="Hammerstad" Temp="26.85"')

    def mcross(self, tag, a, b, c, d, W):
        """Ports a/c are the through arms (verified: S21 = S41 != S31 for equal widths)."""
        self.uses_ms = True
        self.add(f'MCROSS:{tag} {a} {b} {c} {d} Subst="Sub1" W1="{W:.6g} mm" W2="{W:.6g} mm" '
                 f'W3="{W:.6g} mm" W4="{W:.6g} mm" MSDispModel="Kirschning" MSModel="Hammerstad"')

    def mvia(self, tag, a, D):
        self.uses_ms = True
        self.add(f'MVIA:{tag} {a} gnd Subst="Sub1" D="{D:.6g} mm" Temp="26.85"')

    # ---- realistic component models (filter_synthesis._zl / _zc) ---------------------
    def inductor(self, tag, a, b, L, q, m: fs.Model, rmode: str):
        if m.ideal:
            self.L(tag, a, b, L)
            return
        mid = self.node()
        r0 = fs.TWO_PI * m.f0_Hz * L / q
        if rmode == "rfedd":
            self.R_f(f"RS_{tag}", a, mid, r0, m.f0_Hz)
        elif rmode == "const":
            self.R(f"RS_{tag}", a, mid, r0)
        else:
            raise ValueError(rmode)
        self.L(tag, mid, b, L)
        if m.Lp_C > 0:
            self.C(f"CP_{tag}", a, b, m.Lp_C)

    def capacitor(self, tag, a, b, C, m: fs.Model):
        if m.ideal:
            self.C(tag, a, b, C)
            return
        x, y = self.node(), self.node()
        self.C(tag, a, x, C)
        self.R(f"ESR_{tag}", x, y, m.esr)
        self.L(f"ESL_{tag}", y, b, m.esl)

    def text(self, ports: tuple[str, str], freqs_Hz: np.ndarray) -> str:
        vals = ";".join(f"{v:.10g}" for v in freqs_Hz)
        hdr = [self.lines[0]]
        if self.uses_ms:
            hdr.append(SUBST_LINE)
        hdr += [f'Pac:P1 {ports[0]} gnd Num="1" Z="50 Ohm" P="0 dBm" f="1 GHz" Temp="26.85"',
                f'Pac:P2 {ports[1]} gnd Num="2" Z="50 Ohm" P="0 dBm" f="1 GHz" Temp="26.85"']
        body = self.lines[1:] + self.eqns
        sp = (f'.SP:SP1 Type="list" Values="[{vals}]" Noise="no" NoiseIP="1" NoiseOP="2" '
              f'saveCVs="no" saveAll="no"')
        return "\n".join(hdr + body + [sp]) + "\n"


def _apply_override(e: dict, ov: dict | None, q0: float):
    o = (ov or {}).get(e["ref"], {})
    ee = {**e, **{k: float(np.ravel(v)[0]) if np.ndim(v) else float(v) for k, v in o.items() if k != "Q"}}
    q = float(np.ravel(o["Q"])[0]) if "Q" in o else q0
    return ee, q


def _parts(e: dict) -> list[tuple[str, str, float]]:
    """Physical parts of an element: [(suffix, 'L'|'C', value)]."""
    c = e["comp"]
    if c == "L":
        return [("", "L", e["L"])]
    if c == "C":
        return [("", "C", e["C"])]
    if c in ("LCser", "LCpar"):
        return [("_L", "L", e["L"]), ("_C", "C", e["C"])]
    raise ValueError(f"unknown component type {c!r}")


def _emit_part(net: Netlist, tag, kind, val, a, b, m, q, rmode):
    if kind == "L":
        net.inductor(tag, a, b, val, q, m, rmode)
    else:
        net.capacitor(tag, a, b, val, m)


def emit_lumped(net: Netlist, els: list[dict], start: str, m: fs.Model, prefix: str, rmode: str = "rfedd",
                ov: dict | None = None) -> str:
    """Lumped ladder exactly mirroring filter_synthesis.abcd(): pad C at the start node and after every
    series element; each shunt part with its own ground-return L. Returns the output node."""
    def pad(node):
        if not m.ideal and m.c_pad > 0:
            net.C(f"CPAD_{prefix}{node}", node, "gnd", m.c_pad)

    node = start
    pad(node)
    for e in els:
        ee, q = _apply_override(e, ov, m.Q0)
        tag = f"{prefix}{e['ref']}"
        parts = _parts(ee)
        if e["kind"] == "series":
            new = net.node()
            if ee["comp"] == "LCser":
                mid = net.node()
                _emit_part(net, tag + parts[0][0], parts[0][1], parts[0][2], node, mid, m, q, rmode)
                _emit_part(net, tag + parts[1][0], parts[1][1], parts[1][2], mid, new, m, q, rmode)
            else:  # L, C, or LCpar (parts in parallel between the same nodes)
                for suf, kind, val in parts:
                    _emit_part(net, tag + suf, kind, val, node, new, m, q, rmode)
            node = new
            pad(node)
        else:
            def to_gnd(t):
                if m.ideal or m.l_gnd <= 0:
                    return "gnd"
                g = net.node("g")
                net.L(f"LG_{t}", g, "gnd", m.l_gnd)
                return g
            if ee["comp"] == "LCpar":           # each part has its own ground return
                for suf, kind, val in parts:
                    _emit_part(net, tag + suf, kind, val, node, to_gnd(tag + suf), m, q, rmode)
            elif ee["comp"] == "LCser":
                mid = net.node()
                _emit_part(net, tag + "_L", "L", ee["L"], node, mid, m, q, rmode)
                _emit_part(net, tag + "_C", "C", ee["C"], mid, to_gnd(tag), m, q, rmode)
            else:
                _emit_part(net, tag, parts[0][1], parts[0][2], node, to_gnd(tag), m, q, rmode)
    return node


def emit_layout(net: Netlist, els: list[dict], start: str, m: fs.Model, prefix: str, g: Geom,
                rmode: str = "rfedd", ov: dict | None = None) -> str:
    """Layout-aware ladder: 50-ohm feed -> step -> junctions (MTEE for one shunt part, MCROSS for two)
    joined by Wi-wide traces of total length g.seg around each series part; every shunt part sits at
    the end of a g.stub trace and returns to ground through a g.gpad trace and g.nvia MVIA vias.
    The component models are those of `m` with ground-L and pad-C removed (replaced by geometry)."""
    mm = replace(m, l_gnd=0.0, c_pad=0.0)
    # Group into junctions separated by series elements.
    juncs: list[list[dict]] = [[]]
    series: list[dict] = []
    for e in els:
        if e["kind"] == "series":
            series.append(e)
            juncs.append([])
        else:
            juncs[-1].append(e)
    a = net.node()
    net.mlin(f"FEEDI_{prefix}", start, a, g.W50, g.feed)
    cur = net.node()
    if abs(g.W50 - g.Wi) > 1e-9:
        net.mstep(f"STI_{prefix}", a, cur, g.W50, g.Wi)
    else:
        cur = a

    def shunt_branch(j_node, e, suf, kind, val, q):
        tag = f"{prefix}{e['ref']}{suf}"
        p = net.node()
        net.mlin(f"STUB_{tag}", j_node, p, g.Wi, g.stub)
        gp = net.node("g")
        _emit_part(net, tag, kind, val, p, gp, mm, q, rmode)
        v = net.node("v")
        net.mlin(f"GPAD_{tag}", gp, v, g.Wi, g.gpad)
        for k in range(g.nvia):
            net.mvia(f"VIA_{tag}_{k}", v, g.Dvia)

    def junction(k, cur_node, last: bool):
        shunts = []
        for e in juncs[k]:
            ee, q = _apply_override(e, ov, m.Q0)
            if ee["comp"] == "LCpar":
                shunts += [(e, suf, kind, val, q) for suf, kind, val in _parts(ee)]
            elif ee["comp"] in ("L", "C"):
                shunts += [(e, "", _parts(ee)[0][1], _parts(ee)[0][2], q)]
            else:
                raise ValueError("layout emitter supports shunt L, C, LCpar")
        if not shunts:
            return cur_node
        out = net.node()
        if len(shunts) == 1:
            br = net.node()
            net.mtee(f"TEE_{prefix}{k}", cur_node, out, br, g.Wi)
            shunt_branch(br, *shunts[0])
        elif len(shunts) == 2:
            b1, b2 = net.node(), net.node()
            net.mcross(f"X_{prefix}{k}", cur_node, b1, out, b2, g.Wi)
            shunt_branch(b1, *shunts[0])
            shunt_branch(b2, *shunts[1])
        else:
            raise ValueError("max two shunt parts per junction")
        return out

    cur = junction(0, cur, last=False)
    for k, e in enumerate(series, start=1):
        ee, q = _apply_override(e, ov, m.Q0)
        tag = f"{prefix}{e['ref']}"
        x1, x2 = net.node(), net.node()
        net.mlin(f"TRA_{tag}", cur, x1, g.Wi, g.seg / 2)
        if ee["comp"] in ("L", "C", "LCpar"):
            for suf, kind, val in _parts(ee):
                _emit_part(net, tag + suf, kind, val, x1, x2, mm, q, rmode)
        else:
            mid = net.node()
            _emit_part(net, tag + "_L", "L", ee["L"], x1, mid, mm, q, rmode)
            _emit_part(net, tag + "_C", "C", ee["C"], mid, x2, mm, q, rmode)
        y = net.node()
        net.mlin(f"TRB_{tag}", x2, y, g.Wi, g.seg / 2)
        cur = junction(k, y, last=k == len(series))
    b = net.node()
    if abs(g.W50 - g.Wi) > 1e-9:
        net.mstep(f"STO_{prefix}", cur, b, g.Wi, g.W50)
    else:
        b = cur
    out = net.node()
    net.mlin(f"FEEDO_{prefix}", b, out, g.W50, g.feed)
    return out


def build(variant: str, which: str, B: list[dict], L: list[dict], freqs: np.ndarray, geom: Geom = GEOM0,
          ov: dict | None = None, title_extra: str = "") -> str:
    """variant in {ideal, same, constR, layout}; which in {bpf, lpf, cascade}."""
    m = fs.IDEAL if variant == "ideal" else fs.realistic_model(F0)
    rmode = "const" if variant == "constR" else "rfedd"
    title = (f"CW CubeSat {which.upper()} - variant '{variant}' - generated by simulation/filters/"
             f"run_filter_sims.py {title_extra}").strip()
    net = Netlist(title)
    nets = {"bpf": [("B_", B)], "lpf": [("L_", L)], "cascade": [("B_", B), ("L_", L)]}[which]
    node = "in"
    for i, (pre, els) in enumerate(nets):
        if variant == "layout":
            if i > 0:
                nxt = net.node()
                net.mlin("LINK_BL", node, nxt, geom.W50, geom.link)
                node = nxt
            node = emit_layout(net, els, node, m, pre, geom, rmode, ov)
        else:
            node = emit_lumped(net, els, node, m, pre, rmode, ov)
    return net.text(("in", node), freqs)


# --------------------------------------------------------------------------------------
# Python (CALCULATED) reference and metrics
# --------------------------------------------------------------------------------------
def design() -> tuple[list[dict], list[dict]]:
    """Snapped PROPOSED element lists, regenerated with filter_synthesis (deterministic)."""
    real = fs.realistic_model(F0)
    lpfs, bpfs = fs.candidates(F0)
    B = next(c for c in bpfs if c.name == bpf_name())
    L = next(c for c in lpfs if c.name == fs.PROPOSED_LPF)
    return fs.snap_candidate(B, F0, real), fs.snap_candidate(L, F0, real)


def bpf_name() -> str:
    """BPF under test: filter_synthesis.PROPOSED_BPF unless overridden by env CW_BPF (e.g. BPF-T3W)."""
    return os.environ.get("CW_BPF", fs.PROPOSED_BPF)


def calc_s(which: str, B, L, f, model: fs.Model, ov=None):
    nets = {"bpf": [(B, model)], "lpf": [(L, model)], "cascade": [(B, model), (L, model)]}[which]
    return fs.cascade_s(nets, f, ov)


def freq_grid() -> np.ndarray:
    f = np.concatenate([np.arange(1, 3001) * 1e6,           # 1 MHz .. 3 GHz, 1 MHz steps
                        np.round(np.arange(100e6, 260e6 + 1, 0.05e6)),  # 50 kHz pass-band detail
                        np.arange(1, 21) * F0])              # exact f0 .. 20 f0 (16 f0 = VCO 2349.6 MHz)
    return np.unique(np.round(f, 3))


def requirements() -> tuple[dict[int, float], dict[int, float]]:
    src = {}
    for n in range(2, NH + 1):
        lvl = hr.ideal_square_wave_dBc(n)
        src[n] = lvl if lvl is not None else hr.EVEN_HARMONIC_ASSUMED_dBc
    return (hr.required_rejection(src, P("carrier", "spurious_design_target_dBc")),
            hr.required_rejection(src, P("carrier", "spurious_limit_dBc")))


def db(x):
    return 20 * np.log10(np.maximum(np.abs(x), 1e-300))


def _at(f, x, f_target):
    i = int(np.argmin(np.abs(f - f_target)))
    if abs(f[i] - f_target) > 1.0:
        raise ValueError(f"{f_target} Hz not on grid")
    return x[i]


def _cross(f, l, i0, step, thr):
    i = i0
    while 0 < i < len(f) - 1 and l[i] < thr:
        i += step
    j = i - step
    return float(f[j] + (thr - l[j]) * (f[i] - f[j]) / (l[i] - l[j]))


def metrics(which: str, f: np.ndarray, s) -> dict:
    s11, s21 = s[0], s[1]
    loss = -db(s21)
    il = float(_at(f, loss, F0))
    out = {"IL_f0_dB": il, "S11_f0_dB": float(_at(f, db(s11), F0)),
           "rejection_dB": {n: float(_at(f, loss, n * F0)) - il for n in range(2, NH + 1)}}
    pb = (f >= 100e6) & (f <= 260e6)
    fp, lp = f[pb], loss[pb]
    if which == "lpf":
        thr = loss[0] + 3.0
        idx = np.nonzero(loss >= thr)[0]
        i = int(idx[0])
        out["edge_3dB_MHz"] = {"upper": float(f[i - 1] + (thr - loss[i - 1]) * (f[i] - f[i - 1])
                                             / (loss[i] - loss[i - 1])) / 1e6}
    else:
        i0 = int(np.argmin(lp))
        thr = lp[i0] + 3.0
        out["edge_3dB_MHz"] = {"lower": _cross(fp, lp, i0, -1, thr) / 1e6,
                               "upper": _cross(fp, lp, i0, +1, thr) / 1e6}
    band = (f >= 140e6) & (f <= 155e6)
    out["IL_max_140_155MHz_dB"] = float(np.max(loss[band]))
    hi16 = (f >= 2 * F0) & (f <= 1600e6)
    hi30 = (f >= 2 * F0) & (f <= 3000e6)
    out["min_atten_2f0_to_1600MHz_dB"] = float(np.min(loss[hi16]))
    out["min_atten_2f0_to_3000MHz_dB"] = float(np.min(loss[hi30]))
    out["f_of_min_atten_2f0_to_3000MHz_MHz"] = float(f[hi30][np.argmin(loss[hi30])] / 1e6)
    out["atten_VCO_2349.6MHz_rel_dB"] = float(_at(f, loss, 16 * F0)) - il
    return out


def passivity(s) -> dict:
    s11, s21, s12, s22 = s
    diss1 = 1 - np.abs(s11) ** 2 - np.abs(s21) ** 2
    diss2 = 1 - np.abs(s22) ** 2 - np.abs(s12) ** 2
    return {"min_dissipated_fraction": float(min(diss1.min(), diss2.min())),
            "max_reciprocity_error": float(np.max(np.abs(s12 - s21)))}


def compare(f, s_calc, s_sim, m_calc, m_sim, which) -> dict:
    d21 = np.abs(db(s_sim[1]) - db(s_calc[1]))
    if which == "lpf":
        pb = (f >= 1e6) & (f <= 200e6)
    else:
        pb = (f >= 125e6) & (f <= 177e6)
    harm = {}
    for n in range(2, NH + 1):
        rc, rs = m_calc["rejection_dB"][n], m_sim["rejection_dB"][n]
        harm[n] = {"calc": rc, "sim": rs, "abs_diff": abs(rs - rc), "assessed": rc < CEIL,
                   "ok": (abs(rs - rc) < 1.0) if rc < CEIL else None}
    vis = db(s_calc[1]) > -100
    return {"passband_range_MHz": [float(f[pb][0] / 1e6), float(f[pb][-1] / 1e6)],
            "max_abs_dS21_passband_dB": float(d21[pb].max()),
            "passband_ok_lt_0.05dB": bool(d21[pb].max() < 0.05),
            "max_abs_dS21_where_S21_gt_-100dB": float(d21[vis].max()),
            "max_abs_dS11_passband_dB": float(np.abs(db(s_sim[0]) - db(s_calc[0]))[pb].max()),
            "harmonics": harm,
            "harmonics_ok_lt_1dB_where_rej_lt_60dB": all(v["ok"] for v in harm.values() if v["assessed"])}


def margins(rej: dict, req: dict) -> dict:
    return {n: min(rej[n], CEIL) - req[n] for n in req}


# --------------------------------------------------------------------------------------
# Monte Carlo
# --------------------------------------------------------------------------------------
def mc_overrides(B, L, n_runs: int, seed: int) -> dict:
    """Identical draw order / distributions to filter_synthesis.monte_carlo() for nets [(B, real), (L, real)]."""
    real = fs.realistic_model(F0)
    rng = np.random.default_rng(seed)
    ov = {}
    for els, m in ((B, real), (L, real)):
        for e in els:
            d = {}
            if "L" in e:
                d["L"] = e["L"] * (1 + rng.uniform(-fs.MC_L_TOL, fs.MC_L_TOL, (n_runs, 1)))
                d["Q"] = m.Q0 * (1 + rng.uniform(-fs.MC_Q_SPREAD, fs.MC_Q_SPREAD, (n_runs, 1)))
            if "C" in e:
                c = e["C"]
                tol = fs.MC_C_TOL_ABS_pF * 1e-12 if c <= 10e-12 else fs.MC_C_TOL_REL * c
                d["C"] = c + rng.uniform(-tol, tol, (n_runs, 1))
            if e["ref"] in ov:
                raise ValueError(f"duplicate reference {e['ref']}")
            ov[e["ref"]] = d
    return ov


def run_ov(ov: dict, i: int) -> dict:
    return {ref: {k: float(v[i, 0]) for k, v in d.items()} for ref, d in ov.items()}


def monte_carlo(B, L, exe: Path, work: Path, req: dict, req_lim: dict, variant: str = "same",
                n_runs: int = MC_RUNS, seed: int = MC_SEED, workers: int = 8,
                which: str = "cascade") -> tuple[dict, list[dict]]:
    """which = 'cascade' (default) or 'bpf': the BPF alone evaluated on the BPF part of the SAME cascade
    draws (so its samples are those of filter_synthesis.monte_carlo() on the cascade); budget = bpf_il_dB."""
    if which not in ("cascade", "bpf"):
        raise ValueError("which must be 'cascade' or 'bpf'")
    real = fs.realistic_model(F0)
    budget = P("rf_chain_assumptions", "bpf_il_dB") + P("rf_chain_assumptions", "lpf_il_dB")
    if which == "bpf":
        budget = P("rf_chain_assumptions", "bpf_il_dB")
    ov = mc_overrides(B, L, n_runs, seed)
    nets_c = [(B, real), (L, real)] if which == "cascade" else [(B, real)]
    fpts = np.array([n * F0 for n in range(1, NH + 1)])
    # Python on the identical samples (vectorised) and consistency with fs.monte_carlo()
    pc = fs.il_and_rejection(nets_c, F0, req, ov)
    il_c = np.ravel(pc["il"])
    ref = fs.monte_carlo([(B, real), (L, real)], F0, req, n_runs=n_runs, seed=seed, il_limit_dB=budget)
    il_casc = np.ravel(fs.il_and_rejection([(B, real), (L, real)], F0, req, ov)["il"])
    if abs(ref["il_dB"]["mean"] - float(np.mean(il_casc))) > 1e-9:
        raise RuntimeError("Monte Carlo sample replication does not match filter_synthesis.monte_carlo()")

    def one(i):
        net = build(variant, which, B, L, fpts, ov=run_ov(ov, i), title_extra=f"MC run {i} seed {seed}")
        if i == 0:
            (NETDIR / f"{which}_{variant}_mc_run0.net").write_text(net, encoding="ascii")
        f, s = sim_sparams(net, exe, work, f"mc_{which}_{variant}_{i:04d}")
        loss = -db(s[1])
        return {"run": i, "IL_sim": float(loss[0]), "rej_sim": {n: float(loss[n - 1] - loss[0]) for n in req}}

    with ThreadPoolExecutor(max_workers=workers) as px:
        rows = list(px.map(one, range(n_runs)))
    il_s = np.array([r["IL_sim"] for r in rows])
    rej_s = {n: np.array([r["rej_sim"][n] for r in rows]) for n in req}
    rej_c = {n: np.ravel(pc["rej"][n]) for n in req}
    for i, r in enumerate(rows):
        r["IL_calc"] = float(il_c[i])
        r["rej_calc"] = {n: float(rej_c[n][i]) for n in req}

    def stats(il, rej):
        marg = np.stack([np.minimum(rej[n], CEIL) - req[n] for n in sorted(req)], 1)
        marg_l = np.stack([np.minimum(rej[n], CEIL) - req_lim[n] for n in sorted(req)], 1)
        il_ok = il <= budget
        ok = il_ok & np.all(marg >= 0, 1)
        return {"IL_dB": {"mean": float(il.mean()), "p99": float(np.percentile(il, 99)), "max": float(il.max()),
                          "min": float(il.min())},
                "IL_yield_le_budget": float(il_ok.mean()),
                "yield_IL_and_all_Rn_target": float(ok.mean()),
                "yield_all_Rn_limit_-40dBc": float(np.all(marg_l >= 0, 1).mean()),
                "min_rejection_raw_dB": {n: float(rej[n].min()) for n in sorted(req)},
                "min_margin_target_dB": {n: float(marg[:, i].min()) for i, n in enumerate(sorted(req))},
                "min_margin_limit_dB": {n: float(marg_l[:, i].min()) for i, n in enumerate(sorted(req))}}

    dil = il_s - il_c
    summary = {"variant": variant, "network": which, "runs": n_runs, "seed": seed, "IL_budget_dB": budget,
               "sim": stats(il_s, rej_s), "calc_same_samples": stats(il_c, rej_c),
               "per_run_IL_diff_dB": {"max_abs": float(np.max(np.abs(dil))), "mean": float(np.mean(dil))},
               "per_run_rej_diff_max_abs_dB_where_calc_lt_60": {
                   n: (float(np.max(np.abs(rej_s[n] - rej_c[n])[rej_c[n] < CEIL]))
                       if np.any(rej_c[n] < CEIL) else None) for n in req},
               "replicates_filter_synthesis_draws": True}
    return summary, rows


# --------------------------------------------------------------------------------------
# Output helpers
# --------------------------------------------------------------------------------------
def write_s2p(path: Path, f, s, comment: str):
    import skrf as rf
    s_mat = np.stack([np.stack([s[0], s[2]], -1), np.stack([s[1], s[3]], -1)], -2)
    ntw = rf.Network(frequency=rf.Frequency.from_f(f, unit="Hz"), s=s_mat, z0=Z0, name=path.stem)
    ntw.comments = comment
    ntw.write_touchstone(filename=path.stem, dir=str(path.parent), skrf_comment=False)


def _r(x, k=4):
    if isinstance(x, dict):
        return {str(a): _r(b, k) for a, b in x.items()}
    if isinstance(x, (list, tuple)):
        return [_r(v, k) for v in x]
    if isinstance(x, (float, np.floating)):
        x = float(x)
        if x != 0 and abs(x) < 10 ** -(k - 1):   # keep tiny agreement figures visible
            return float(f"{x:.3e}")
        return round(x, k)
    return x


def pct(a, b):
    return abs(a - b) / abs(a) * 100 if a != 0 else float("nan")


def plots(f, curves: dict, req, res_dir: Path, mc_rows: list[dict]):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fm = f / 1e6
    for which in ("bpf", "lpf", "cascade"):
        c = curves[which]
        fig, axs = plt.subplots(2, 1, figsize=(10, 8), height_ratios=[3, 1.3], sharex=True)
        ax = axs[0]
        ax.plot(fm, db(c["calc"][1]), color="0.2", lw=2.2, label="S21 CALCULATED (Python realistic model)")
        ax.plot(fm, db(c["same"][1]), "--", color="C0", lw=1.2, label="S21 SIMULATED same-model (qucsator)")
        ax.plot(fm, db(c["constR"][1]), ":", color="C2", lw=1.2, label="S21 SIMULATED constant-R (native parts)")
        ax.plot(fm, db(c["layout"][1]), color="C3", lw=1.0, label="S21 SIMULATED layout-aware (ASSUMED FR-4)")
        ax.plot(fm, db(c["same"][0]), color="C1", lw=0.8, label="S11 SIMULATED same-model")
        if which == "cascade":
            il = -float(_at(f, db(c["calc"][1]), F0))
            for n, r in req.items():
                ax.plot(n * F0 / 1e6, -(il + r), "rv")
            ax.plot([], [], "rv", label="requirement IL + R_n (-46 dBc target)")
            ax.axhline(-(il + CEIL), color="r", ls=":", lw=0.8, label="credited ceiling IL + 60 dB (ASSUMED)")
        for n in range(1, 17):
            ax.axvline(n * F0 / 1e6, color="0.88", lw=0.6, zorder=0)
        ax.set_ylim(-160, 3)
        ax.set_ylabel("dB")
        ax.grid(alpha=0.3)
        ax.legend(loc="lower left", fontsize=7)
        ax.set_title(f"{which.upper()} - CALCULATED vs SIMULATED (qucsator_rf, Qucs-S 26.2.0), ASSUMED models")
        ax2 = axs[1]
        ax2.plot(fm, db(c["same"][1]) - db(c["calc"][1]), color="C0", label="same-model - calc")
        ax2.plot(fm, db(c["constR"][1]) - db(c["calc"][1]), color="C2", label="constant-R - calc")
        ax2.set_ylim(-3, 3)
        ax2.set_ylabel("dS21 (dB)")
        ax2.set_xlabel("Frequency (MHz)")
        ax2.grid(alpha=0.3)
        ax2.legend(fontsize=7)
        ax2.set_xlim(0, 3000)
        fig.tight_layout()
        fig.savefig(res_dir / f"overlay_{which}_wideband.png", dpi=110)
        plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 5))
    sel = (f >= 100e6) & (f <= 260e6)
    for which, col in (("bpf", "C0"), ("lpf", "C1"), ("cascade", "C2")):
        c = curves[which]
        ax.plot(fm[sel], db(c["calc"][1])[sel], color=col, lw=2.2, alpha=0.5, label=f"{which} calc")
        ax.plot(fm[sel], db(c["same"][1])[sel], "--", color=col, lw=1, label=f"{which} sim same-model")
        ax.plot(fm[sel], db(c["layout"][1])[sel], ":", color=col, lw=1.2, label=f"{which} sim layout-aware")
    ax.axvline(F0 / 1e6, color="k", lw=0.7)
    ax.set_ylim(-12, 0.5)
    ax.set_xlabel("Frequency (MHz)")
    ax.set_ylabel("S21 (dB)")
    ax.set_title("Pass-band detail - CALCULATED vs SIMULATED (qucsator_rf), ASSUMED models")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=7, ncol=3)
    fig.tight_layout()
    fig.savefig(res_dir / "overlay_passband.png", dpi=110)
    plt.close(fig)

    if mc_rows:
        fig, axs = plt.subplots(1, 2, figsize=(11, 4.5))
        ilc = np.array([r["IL_calc"] for r in mc_rows])
        ils = np.array([r["IL_sim"] for r in mc_rows])
        axs[0].plot(ilc, ils, ".", ms=4)
        lo, hi = min(ilc.min(), ils.min()), max(ilc.max(), ils.max())
        axs[0].plot([lo, hi], [lo, hi], "k-", lw=0.6)
        axs[0].set_xlabel("IL @ f0 CALCULATED (dB)")
        axs[0].set_ylabel("IL @ f0 SIMULATED (dB)")
        axs[0].set_title(f"Cascade MC, {len(mc_rows)} runs, seed {MC_SEED}")
        axs[0].grid(alpha=0.3)
        axs[1].hist(ils, bins=20, color="C0", alpha=0.7, label="SIMULATED")
        axs[1].hist(ilc, bins=20, histtype="step", color="k", label="CALCULATED (same samples)")
        axs[1].axvline(P("rf_chain_assumptions", "bpf_il_dB") + P("rf_chain_assumptions", "lpf_il_dB"),
                       color="r", ls="--", label="IL budget 4 dB (ASSUMED)")
        axs[1].set_xlabel("Cascade IL @ 146.85 MHz (dB)")
        axs[1].legend(fontsize=8)
        axs[1].grid(alpha=0.3)
        fig.tight_layout()
        fig.savefig(res_dir / "montecarlo_cascade_il.png", dpi=110)
        plt.close(fig)


# --------------------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------------------
def layout_checks(exe: Path, work: Path) -> dict:
    """Extract Z0 of the ASSUMED microstrip widths and the MVIA inductance from qucsator itself."""
    out = {}
    fpts = np.array([F0])
    for W in (GEOM0.W50, GEOM0.Wi):
        net = Netlist(f"Z0 check W={W} mm")
        net.mlin("MS1", "in", "out", W, 20.0)
        f, s = sim_sparams(net.text(("in", "out"), fpts), exe, work, f"z0_{W}")
        s11, s21, s12, s22 = (x[0] for x in s)
        A = ((1 + s11) * (1 - s22) + s12 * s21) / (2 * s21)
        Bp = Z0 * ((1 + s11) * (1 + s22) - s12 * s21) / (2 * s21)
        Cp = ((1 - s11) * (1 - s22) - s12 * s21) / (2 * s21 * Z0)
        out[f"Z0_W{W}mm_ohm"] = float(np.sqrt(Bp / Cp).real)
    net = Netlist("MVIA inductance check")
    net.mvia("V1", "in", GEOM0.Dvia)
    net.R("R0", "in", "out", 1e-9)
    f, s = sim_sparams(net.text(("in", "out"), fpts), exe, work, "via")
    s21 = s[1][0]
    zsh = Z0 * s21 / (2 * (1 - s21))
    out["MVIA_D0.3mm_h1.6mm_L_nH"] = float(zsh.imag / (fs.TWO_PI * F0) * 1e9)
    out["MVIA_D0.3mm_h1.6mm_R_ohm"] = float(zsh.real)
    return out


def main() -> int:
    exe = qucsator_path()
    if not exe.exists():
        print(f"BLOCKED: qucsator_rf not found at {exe}. Install Qucs-S 26.2.0 or set CW_QUCSATOR. "
              "No SIMULATED filter results produced.")
        return 2
    global NETDIR, RAWDIR, RESDIR
    if bpf_name() != fs.PROPOSED_BPF:   # keep the proposed design's evidence intact
        sfx = "_" + bpf_name()
        NETDIR, RAWDIR, RESDIR = (HERE / f"netlists{sfx}", HERE / f"raw{sfx}", HERE / f"results{sfx}")
    for d in (NETDIR, RAWDIR, RESDIR):
        d.mkdir(parents=True, exist_ok=True)
    version = qucsator_version(exe)
    B, L = design()
    req, req_lim = requirements()
    f = freq_grid()
    real = fs.realistic_model(F0)

    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        geo_checks = layout_checks(exe, work)
        curves, results, compar, passv = {}, {}, {}, {}
        csv_rows = []
        for which in ("bpf", "lpf", "cascade"):
            sc = calc_s(which, B, L, f, real)
            sci = calc_s(which, B, L, f, fs.IDEAL)
            curves[which] = {"calc": sc}
            results[which] = {"calc": metrics(which, f, sc), "calc_ideal": metrics(which, f, sci)}
            for variant in ("ideal", "same", "constR", "layout"):
                net = build(variant, which, B, L, f)
                (NETDIR / f"{which}_{variant}.net").write_text(net, encoding="ascii")
                fq, s = sim_sparams(net, exe, work, f"{which}_{variant}",
                                    keep_dat=RAWDIR / f"{which}_{variant}.dat")
                if not np.allclose(fq, f, rtol=0, atol=1.0):
                    raise RuntimeError("frequency grid mismatch")
                curves[which][variant] = s
                results[which][variant] = metrics(which, f, s)
                passv[f"{which}_{variant}"] = passivity(s)
                write_s2p(RESDIR / f"sim_{which}_{variant}.s2p", f, s,
                          f"SIMULATED {version} (Qucs-S 26.2.0), variant {variant}, ASSUMED component models; "
                          f"netlist simulation/filters/netlists/{which}_{variant}.net")
            compar[which] = {
                "ideal_vs_calc_ideal": compare(f, sci, curves[which]["ideal"], results[which]["calc_ideal"],
                                               results[which]["ideal"], which),
                "same_vs_calc": compare(f, sc, curves[which]["same"], results[which]["calc"],
                                        results[which]["same"], which),
                "constR_vs_calc": compare(f, sc, curves[which]["constR"], results[which]["calc"],
                                          results[which]["constR"], which),
                "layout_vs_calc": compare(f, sc, curves[which]["layout"], results[which]["calc"],
                                          results[which]["layout"], which),
            }
            # CSV rows: calc vs each simulated variant
            mc_ = results[which]["calc"]
            def rows_for(metric, cval, getter):
                for variant in ("same", "constR", "layout"):
                    sv = getter(results[which][variant])
                    csv_rows.append([which, metric, variant, round(cval, 4), round(sv, 4),
                                     round(sv - cval, 4), round(pct(cval, sv), 3)])
            rows_for("IL_f0_dB", mc_["IL_f0_dB"], lambda r: r["IL_f0_dB"])
            rows_for("S11_f0_dB", mc_["S11_f0_dB"], lambda r: r["S11_f0_dB"])
            for k in mc_["edge_3dB_MHz"]:
                rows_for(f"edge_3dB_{k}_MHz", mc_["edge_3dB_MHz"][k], lambda r, k=k: r["edge_3dB_MHz"][k])
            for n in range(2, NH + 1):
                rows_for(f"rejection_H{n}_dB", mc_["rejection_dB"][n], lambda r, n=n: r["rejection_dB"][n])
            rows_for("min_atten_2f0_to_3000MHz_dB", mc_["min_atten_2f0_to_3000MHz_dB"],
                     lambda r: r["min_atten_2f0_to_3000MHz_dB"])
            rows_for("atten_VCO_2349.6MHz_rel_dB", mc_["atten_VCO_2349.6MHz_rel_dB"],
                     lambda r: r["atten_VCO_2349.6MHz_rel_dB"])

        # Cross-check against the CALCULATED Touchstone artefacts on their own 1 MHz grid
        import skrf as rf
        s2p_check = {}
        for which in ("bpf", "lpf", "cascade"):
            p = CALC / "output" / f"filter_{which}_realistic.s2p"
            if p.exists():
                n = rf.Network(str(p))
                fc = n.f
                mask = np.isin(np.round(f), np.round(fc))
                sim21 = curves[which]["same"][1][mask]
                cal21 = n.s[:, 1, 0][np.isin(np.round(fc), np.round(f[mask]))]
                vis = db(cal21) > -100
                s2p_check[which] = {"file": str(p.relative_to(ROOT)),
                                    "max_abs_dS21_dB_where_gt_-100dB": float(np.max(np.abs(db(sim21) - db(cal21))[vis]))}
            else:
                s2p_check[which] = {"file": str(p.relative_to(ROOT)), "status": "missing - run filter_synthesis.py"}

        # Layout sensitivity sweep
        sens = {}
        fs_sens = f[(f <= 3000e6)]
        for case, g in LAYOUT_CASES.items():
            sens[case] = {"geometry": g.__dict__}
            for which in ("bpf", "lpf", "cascade"):
                net = build("layout", which, B, L, fs_sens, geom=g, title_extra=f"[{case}]")
                _, s = sim_sparams(net, exe, work, f"sens_{which}_{len(sens)}")
                mt = metrics(which, fs_sens, s)
                sens[case][which] = {"IL_f0_dB": mt["IL_f0_dB"], "S11_f0_dB": mt["S11_f0_dB"],
                                     "edge_3dB_MHz": mt["edge_3dB_MHz"], "rejection_dB": mt["rejection_dB"],
                                     "min_atten_2f0_to_3000MHz_dB": mt["min_atten_2f0_to_3000MHz_dB"],
                                     "f_of_min_atten_MHz": mt["f_of_min_atten_2f0_to_3000MHz_MHz"],
                                     "atten_VCO_rel_dB": mt["atten_VCO_2349.6MHz_rel_dB"]}
                if which == "cascade":
                    mg = margins(mt["rejection_dB"], req)
                    sens[case]["cascade"]["min_margin_target_dB"] = min(mg.values())
                    sens[case]["cascade"]["all_Rn_met_target"] = all(v >= 0 for v in mg.values())

        # Monte Carlo (same-model cascade, and layout-aware nominal geometry)
        mc_same, mc_rows = monte_carlo(B, L, exe, work, req, req_lim, "same")
        mc_lay, mc_rows_lay = monte_carlo(B, L, exe, work, req, req_lim, "layout")
        # BPF alone on the BPF part of the same draws: checks the BPF IL budget (rejection fields are
        # BPF-alone values vs the cascade R_n and are informative only).
        mc_bpf_same, _ = monte_carlo(B, L, exe, work, req, req_lim, "same", which="bpf")
        mc_bpf_lay, _ = monte_carlo(B, L, exe, work, req, req_lim, "layout", which="bpf")

    with (RESDIR / "montecarlo_runs.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["variant", "run", "IL_calc_dB", "IL_sim_dB"] + [f"rejH{n}_calc_dB" for n in req]
                   + [f"rejH{n}_sim_dB" for n in req])
        for variant, rows in (("same", mc_rows), ("layout", mc_rows_lay)):
            for r in rows:
                w.writerow([variant, r["run"], round(r["IL_calc"], 5), round(r["IL_sim"], 5)]
                           + [round(r["rej_calc"][n], 3) for n in req] + [round(r["rej_sim"][n], 3) for n in req])

    with (RESDIR / "comparison_calc_vs_sim.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["filter", "metric", "sim_variant", "calc", "sim", "sim_minus_calc", "pct_diff"])
        w.writerows(csv_rows)

    # Requirement assessment (cascade)
    assess = {}
    for variant in ("calc", "same", "constR", "layout"):
        rej = results["cascade"][variant]["rejection_dB"]
        mt, ml = margins(rej, req), margins(rej, req_lim)
        assess[variant] = {"margin_target_-46dBc_dB": mt, "margin_limit_-40dBc_dB": ml,
                           "min_margin_target_dB": min(mt.values()), "min_margin_limit_dB": min(ml.values()),
                           "all_met_target": all(v >= 0 for v in mt.values()),
                           "all_met_limit": all(v >= 0 for v in ml.values())}

    same_ok = all(compar[w]["same_vs_calc"]["passband_ok_lt_0.05dB"] and
                  compar[w]["same_vs_calc"]["harmonics_ok_lt_1dB_where_rej_lt_60dB"] for w in compar)
    summary = {
        "status": "SIMULATED (qucsator_rf from Qucs-S 26.2.0) on ASSUMED component models; layout variant on "
                  "ASSUMED FR-4 substrate/geometry. Requirement inputs ILLUSTRATIVE (harmonic_rejection.py). "
                  "NOT MEASURED.",
        "tool": {"package": "Qucs-S 26.2.0", "engine": "qucsator_rf", "self_reported_version": version,
                 "path": str(exe), "sha256": sha256(exe), "analysis": "linear S-parameter (.SP, list sweep)",
                 "port_impedance_ohm": Z0},
        "parameter_revision": revision(),
        "python_model": "calculations/filter_synthesis.py realistic_model(); ASSUMPTIONS copied below",
        "assumptions": fs.ASSUMPTIONS,
        "substrate_ASSUMED": SUBST,
        "layout_geometry_ASSUMED_mm": GEOM0.__dict__,
        "layout_geometry_checks": geo_checks,
        "frequency_grid": {"points": int(len(f)), "description": "1-3000 MHz @ 1 MHz + 100-260 MHz @ 50 kHz + "
                                                                  "n*146.85 MHz, n = 1..20"},
        "designs": {"BPF": bpf_name(), "LPF": fs.PROPOSED_LPF, "superseded_BPF": fs.SUPERSEDED_BPF},
        "elements": {"BPF": fs.describe(B), "LPF": fs.describe(L)},
        "harmonic_requirements_target_dB": req, "harmonic_requirements_limit_dB": req_lim,
        "results": results,
        "comparison": compar,
        "same_model_agreement_ok": same_ok,
        "calc_s2p_crosscheck": s2p_check,
        "passivity_reciprocity": passv,
        "requirement_assessment_cascade": assess,
        "layout_sensitivity": sens,
        "monte_carlo": {"same_model": mc_same, "layout_aware": mc_lay,
                        "bpf_alone_same_model": mc_bpf_same, "bpf_alone_layout_aware": mc_bpf_lay},
        "netlists": sorted(p.name for p in NETDIR.glob("*.net")),
        "accepted_simulator_warnings": {"pattern": KNOWN_WARNING.pattern,
                                        "max_count_per_netlist": dict(sorted(WARNINGS_SEEN.items()))},
    }
    (RESDIR / "filter_sim_summary.json").write_text(json.dumps(_r(summary), indent=2), encoding="utf-8")
    plots(f, curves, req, RESDIR, mc_rows)

    # Console summary
    print(f"{version} at {exe}; BPF {bpf_name()} + {fs.PROPOSED_LPF}")
    for which in ("bpf", "lpf", "cascade"):
        c, s, k, lo = (results[which][v] for v in ("calc", "same", "constR", "layout"))
        print(f"{which.upper():8s} IL f0 calc {c['IL_f0_dB']:.3f} | same {s['IL_f0_dB']:.3f} | constR "
              f"{k['IL_f0_dB']:.3f} | layout {lo['IL_f0_dB']:.3f} dB;  max|dS21| passband same-model "
              f"{compar[which]['same_vs_calc']['max_abs_dS21_passband_dB']:.2e} dB")
    for n in range(2, NH + 1):
        r = results["cascade"]
        print(f"H{n:<2} need {req[n]:5.2f}  calc {r['calc']['rejection_dB'][n]:7.1f}  same "
              f"{r['same']['rejection_dB'][n]:7.1f}  constR {r['constR']['rejection_dB'][n]:7.1f}  layout "
              f"{r['layout']['rejection_dB'][n]:7.1f}")
    for nm, mc in (("bpf same", mc_bpf_same), ("bpf layout", mc_bpf_lay)):
        print(f"MC {nm}: IL yield (<= {mc['IL_budget_dB']} dB) {mc['sim']['IL_yield_le_budget'] * 100:.1f} %, "
              f"IL mean/p99/max {mc['sim']['IL_dB']['mean']:.3f}/{mc['sim']['IL_dB']['p99']:.3f}/"
              f"{mc['sim']['IL_dB']['max']:.3f} dB")
    for nm, mc in (("same", mc_same), ("layout", mc_lay)):
        print(f"MC {nm}: IL yield {mc['sim']['IL_yield_le_budget'] * 100:.1f} %, overall yield "
              f"{mc['sim']['yield_IL_and_all_Rn_target'] * 100:.1f} %, IL max {mc['sim']['IL_dB']['max']:.3f} dB, "
              f"min margin {min(mc['sim']['min_margin_target_dB'].values()):.1f} dB")
    print(f"same-model agreement OK: {same_ok}")
    print(f"Wrote {RESDIR}")
    return 0 if same_ok else 1


if __name__ == "__main__":
    sys.exit(main())
