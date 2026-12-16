"""Source-cleanup BPF and final harmonic LPF synthesis - CALCULATED lumped models.

Status of every result produced here: CALCULATED (analytical ABCD / scikit-rf network
algebra on lumped-element models). The circuit-simulator cross-check (qucsator_rf) lives in
simulation/filters/run_filter_sims.py. NOT MEASURED.

Proposed BPF: BPF-ES (2026-12-16) - every part ES-stocked (ES_LQW18AN / ES_C0G_0603 tables);
BPF-T3W (27 nH / 24 pF, not stocked at ES) is kept as a SUPERSEDED comparison candidate. Realistic models use ASSUMED inductor Q/SRF, capacitor ESR/ESL and pad/via
parasitics (see ASSUMPTIONS); exact values must come from the Murata LQW18AN datasheet /
S2P and Samsung CL10C data for the chosen part numbers, and from the real layout.

Chain context (Master Brief 4.2 / 7.1 / 7.2 / V2.0.6):
    ADF4351 RFOUT -> BPF (this file) -> RF switch -> [PA?] -> LPF (this file) -> antenna port
The cascade computed here connects BPF directly to LPF (switch/PA/interconnect omitted).

Harmonic requirements are taken from harmonic_rejection.py (ILLUSTRATIVE source spectrum,
App. B.3 ideal square wave + ASSUMED -20 dBc even harmonics) - not the measured ADF4351.

Run:  cd calculations; py filter_synthesis.py
Outputs: calculations/output/filter_synthesis.json, filter_montecarlo.json,
         filter_*_ideal.s2p / filter_*_realistic.s2p, filter_*.png
"""
from __future__ import annotations

import itertools
import json
import math
from dataclasses import dataclass, field

import numpy as np

import harmonic_rejection as hr
from params import P, ensure_output_dir, meta, revision

Z0 = 50.0
TWO_PI = 2 * math.pi

# --------------------------------------------------------------------------------------
# Assumptions (all ASSUMED - replace with datasheet/S2P/layout data)
# --------------------------------------------------------------------------------------
ASSUMPTIONS = {
    "inductor_Q_at_f0": {"value": 35.0, "status": "ASSUMED",
                         "note": "Conservative unloaded Q of Murata LQW18AN 0603 wire-wound at 146.85 MHz. "
                                 "NOT a datasheet figure - read Q(f) from the Murata datasheet/S2P of the chosen value."},
    "inductor_Q_freq_law": {"value": "R_s(f) = w0*L/Q0*sqrt(f/f0)", "status": "ASSUMED",
                            "note": "Skin-effect-like series resistance; Q rises ~sqrt(f) below SRF."},
    "inductor_parallel_C_pF": {"value": 0.15, "status": "ASSUMED",
                               "note": "Inter-winding capacitance used to model SRF = 1/(2*pi*sqrt(L*Cp)). "
                                       "NOT a datasheet SRF - confirm from Murata data for each value."},
    "cap_ESR_ohm": {"value": 0.2, "status": "ASSUMED", "note": "C0G 0603 ESR at VHF, frequency-independent."},
    "cap_ESL_nH": {"value": 0.6, "status": "ASSUMED", "note": "0603 MLCC body ESL."},
    "shunt_ground_L_nH": {"value": 0.5, "status": "ASSUMED",
                          "note": "Ground return (pad + vias) in series with every shunt component."},
    "node_pad_C_pF": {"value": 0.15, "status": "ASSUMED",
                      "note": "Pad/trace capacitance to ground at every circuit node (depends on stack-up)."},
    "credible_rejection_ceiling_dB": {"value": 60.0, "status": "ASSUMED",
                                      "note": "Lumped models ignore layout/radiative coupling, ground currents and "
                                              "connector leakage; calculated rejection above this is not credited "
                                              "when computing margins (raw values still reported)."},
    "terminations": {"value": "50 ohm resistive both ports", "status": "ASSUMED",
                     "note": "ADF4351 output, switch and antenna are not 50 ohm exactly; mismatch not modelled."},
}

CEIL = ASSUMPTIONS["credible_rejection_ceiling_dB"]["value"]

# Monte Carlo tolerance model (task definition)
MC_DEFAULT_RUNS = 1000
MC_DEFAULT_SEED = 20261215
MC_L_TOL = 0.05          # +/-5 % uniform (LQW18AN 'J' tolerance; 'G' = 2 % is available for some values)
MC_C_TOL_REL = 0.05      # +/-5 % uniform for C > 10 pF
MC_C_TOL_ABS_pF = 0.25   # +/-0.25 pF uniform for C <= 10 pF
MC_Q_SPREAD = 0.20       # Q0 uniform in [0.8, 1.2] x nominal, independent per inductor

# Preferred values.  LQW18AN: script uses the E12 decade values 2.2 nH..470 nH, assumed to
# exist in the LQW18AN 0603 series (confirm each MPN in the Murata catalogue before BOM entry).
E12 = (1.0, 1.2, 1.5, 1.8, 2.2, 2.7, 3.3, 3.9, 4.7, 5.6, 6.8, 8.2)
E24 = (1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0, 3.3, 3.6, 3.9, 4.3, 4.7, 5.1,
       5.6, 6.2, 6.8, 7.5, 8.2, 9.1)
LQW18AN_NH = tuple(sorted(round(v * d, 2) for d in (1, 10, 100) for v in E12 if 2.2 <= v * d <= 470))
CL10C_PF = tuple(sorted({round(v * d, 2) for d in (1, 10, 100) for v in E24 if 0.5 <= v * d <= 1000}
                        | {0.5, 0.75}))

ES_NOTE = ("ES value availability not checked (bom/es_availability.md only records that the Murata "
           "LQW18AN series and Samsung CL10C series are listed with 'several values'; no per-value check)")

# --------------------------------------------------------------------------------------
# Electronic Source Thailand (ES) stocked values - the ONLY permitted supplier.
# Evidence: bom/es_stock_check_2026-12-16.md (D = detail page, L = listing row) and the
# ES listings/detail pages re-fetched 2026-12-16 for the BPF-ES redesign
# (reports/bpf_es_redesign.md s2): af.asp?keyword=LQW18AN&catc=020004001,
# af.asp?keyword=CL10C|0603N|C0603C|GRM188&catc=020001001, detail.asp?Prod=015108403/016010653/016011205.
# Stock is total real-time stock on the check date and WILL go stale - re-check before ordering.
# Only parts with stock >= 1000 are offered to the snapper (values with stock 0/2/18/200 excluded).
# --------------------------------------------------------------------------------------
ES_CHECK_DATE = "2026-12-16"
ES_LQW18AN = {  # nH -> part (Murata LQW18AN 0603 wire-wound, non-magnetic core)
    2.2: {"mpn": "LQW18AN2N2D10D", "es_pn": "0160-1063-9", "tol": "+/-0.5 nH", "stock": 10051, "src": "L"},
    10.0: {"mpn": "LQW18AN10NJ00D", "es_pn": "0160-1064-1", "tol": "+/-5 %", "stock": 16754, "src": "L"},
    11.0: {"mpn": "LQW18AN11NG00D", "es_pn": "0160-1066-5", "tol": "+/-2 %", "stock": 11210, "src": "L"},
    33.0: {"mpn": "LQW18AN33NJ10D", "es_pn": "0160-1065-3", "tol": "+/-5 %", "stock": 13071, "src": "D",
           "note": "550 mA, DCR 0.132 ohm max, SRF 2.5 GHz (ES page); Q not listed"},
    47.0: {"mpn": "LQW18AN47NG00D", "es_pn": "0160-1120-5", "tol": "+/-2 %", "stock": 6676, "src": "D",
           "note": "380 mA, DCR 0.29 ohm max, SRF 2.6 GHz (ES page)"},
    56.0: {"mpn": "LQW18AN56NG00D", "es_pn": "0160-1354-1", "tol": "+/-2 %", "stock": 2670, "src": "D",
           "note": "360 mA, DCR 0.35 ohm max, SRF 2.4 GHz (ES page)"},
}
ES_C0G_0603 = {  # pF -> part (C0G/NP0, 0603, >= 50 V)
    2.7: {"mpn": "CL10C2R7CB8NNNC", "mfr": "Samsung", "es_pn": "0082-0271-9", "tol": "+/-0.25 pF", "stock": 13575, "src": "L"},
    3.3: {"mpn": "CL10C3R3BB8NNNC", "mfr": "Samsung", "es_pn": "0082-0256-3", "tol": "+/-0.1 pF", "stock": 15036, "src": "L"},
    3.9: {"mpn": "CL10C3R9BB8NNNC", "mfr": "Samsung", "es_pn": "0082-0270-7", "tol": "+/-0.1 pF", "stock": 10203, "src": "L"},
    4.7: {"mpn": "CL10C4R7BB8NNNC", "mfr": "Samsung", "es_pn": "0082-0261-6", "tol": "+/-0.1 pF", "stock": 9620, "src": "L"},
    5.0: {"mpn": "GRM1885C1H5R0CA01D", "mfr": "Murata", "es_pn": "0160-0272-3", "tol": "+/-0.25 pF", "stock": 28800, "src": "L"},
    6.8: {"mpn": "CC0603CRNPO0BN6R8", "mfr": "Yageo", "es_pn": "0151-0840-3", "tol": "+/-0.25 pF", "stock": 25916, "src": "D",
          "note": "100 V; MOQ 100, multiples of 100"},
    9.0: {"mpn": "CC0603CRNPO9BN9R0", "mfr": "Yageo", "es_pn": "0151-0855-6", "tol": "+/-0.25 pF", "stock": 6407, "src": "L"},
    10.0: {"mpn": "CL10C100JB8NNNC", "mfr": "Samsung", "es_pn": "0082-0168-1", "tol": "+/-5 %", "stock": 19701, "src": "D"},
    12.0: {"mpn": "C0603C120J5GACTU", "mfr": "KEMET", "es_pn": "0306-0172-8", "tol": "+/-5 %", "stock": 11593, "src": "L"},
    16.0: {"mpn": "0603N160J500CT", "mfr": "Walsin", "es_pn": "0328-0243-2", "tol": "+/-5 %", "stock": 2700, "src": "L"},
    18.0: {"mpn": "C0603C180J5GACTU", "mfr": "KEMET", "es_pn": "0306-0077-8", "tol": "+/-5 %", "stock": 7812, "src": "D"},
    20.0: {"mpn": "CL10C200JB8NNNC", "mfr": "Samsung", "es_pn": "0082-0155-8", "tol": "+/-5 %", "stock": 28822, "src": "L"},
    22.0: {"mpn": "CL10C220JB8NNNC", "mfr": "Samsung", "es_pn": "0082-0200-6", "tol": "+/-5 %", "stock": 27909, "src": "D"},
    27.0: {"mpn": "0603N270J500CT", "mfr": "Walsin", "es_pn": "0328-0173-7", "tol": "+/-5 %", "stock": 12814, "src": "D"},
    30.0: {"mpn": "0603N300J500CT", "mfr": "Walsin", "es_pn": "0328-0204-2", "tol": "+/-5 %", "stock": 31796, "src": "L"},
    33.0: {"mpn": "0603N330J500CT", "mfr": "Walsin", "es_pn": "0328-0211-9", "tol": "+/-5 %", "stock": 22827, "src": "D"},
}
ES_LQW18AN_NH = tuple(sorted(ES_LQW18AN))
ES_C0G_PF = tuple(sorted(ES_C0G_0603))


# --------------------------------------------------------------------------------------
# Prototype synthesis
# --------------------------------------------------------------------------------------
def butterworth_g(n: int) -> list[float]:
    """g0..g_{n+1} for a maximally flat low-pass prototype (g0 = g_{n+1} = 1)."""
    if not isinstance(n, int) or n < 1:
        raise ValueError("order must be an integer >= 1")
    return [1.0] + [2 * math.sin((2 * k - 1) * math.pi / (2 * n)) for k in range(1, n + 1)] + [1.0]


def chebyshev_g(n: int, ripple_dB: float) -> list[float]:
    """g0..g_{n+1} for an equal-ripple prototype (Matthaei, Young & Jones eq. 4.05-2)."""
    if not isinstance(n, int) or n < 1:
        raise ValueError("order must be an integer >= 1")
    if not (ripple_dB > 0) or ripple_dB > 3.0:
        raise ValueError("ripple must be in (0, 3] dB")
    beta = math.log(1 / math.tanh(ripple_dB / 17.37))
    gam = math.sinh(beta / (2 * n))
    a = [math.sin((2 * k - 1) * math.pi / (2 * n)) for k in range(1, n + 1)]
    b = [gam ** 2 + math.sin(k * math.pi / n) ** 2 for k in range(1, n + 1)]
    g = [2 * a[0] / gam]
    for k in range(2, n + 1):
        g.append(4 * a[k - 2] * a[k - 1] / (b[k - 2] * g[-1]))
    gl = 1.0 if n % 2 else 1 / math.tanh(beta / 4) ** 2
    return [1.0] + g + [gl]


def lpf_ladder(g: list[float], fc_Hz: float, z0: float = Z0) -> list[dict]:
    """Shunt-C-first ladder (minimum-inductor form) from prototype g-values."""
    if fc_Hz <= 0 or z0 <= 0:
        raise ValueError("cut-off and impedance must be > 0")
    n = len(g) - 2
    if n < 1:
        raise ValueError("need at least one element")
    if abs(g[-1] - 1.0) > 1e-9:
        raise ValueError("only equally terminated prototypes (odd-order Chebyshev, Butterworth) supported")
    wc = TWO_PI * fc_Hz
    els = []
    for k in range(1, n + 1):
        if k % 2:
            els.append({"ref": f"C{k}", "kind": "shunt", "comp": "C", "C": g[k] / (wc * z0)})
        else:
            els.append({"ref": f"L{k}", "kind": "series", "comp": "L", "L": g[k] * z0 / wc})
    return els


def elliptic_type_lpf(fz_Hz: tuple[float, ...], f_pass_Hz: float, n: int = 5, z0: float = Z0,
                      seed_ripple_dB: float = 0.1) -> list[dict]:
    """Cauer-type ladder C1-(L2||C2)-C3-(L4||C4)-C5 with transmission zeros fixed at fz_Hz.

    Not a closed-form elliptic synthesis: element values are numerically optimized (ideal
    lossless model, Nelder-Mead, deterministic start from the Chebyshev prototype) for
    minimum max|S11| over DC..f_pass with the zeros held at the requested frequencies.
    """
    from scipy.optimize import minimize

    if n != 5 or len(fz_Hz) != 2:
        raise ValueError("only the 5th-order, 2-zero form is implemented")
    if min(fz_Hz) <= f_pass_Hz or f_pass_Hz <= 0:
        raise ValueError("zeros must lie above the pass-band edge")
    g = chebyshev_g(5, seed_ripple_dB)
    x0 = np.log(np.array([g[1], g[2], g[3], g[4], g[5]]))
    wp = TWO_PI * f_pass_Hz
    f = np.linspace(f_pass_Hz / 40, f_pass_Hz, 60)

    def build(x):
        gg = np.exp(x)
        els = []
        for k in range(5):
            if k % 2 == 0:
                els.append({"ref": f"C{k + 1}", "kind": "shunt", "comp": "C", "C": gg[k] / (wp * z0)})
            else:
                L = gg[k] * z0 / wp
                wz = TWO_PI * fz_Hz[k // 2]
                els.append({"ref": f"T{k + 1}", "kind": "series", "comp": "LCpar", "L": L,
                            "C": 1 / (wz ** 2 * L)})
        return els

    def cost(x):
        s11 = np.abs(sparams(build(x), f, IDEAL)[0])
        return float(np.max(s11))

    res = minimize(cost, x0, method="Nelder-Mead", options={"xatol": 1e-6, "fatol": 1e-8, "maxiter": 4000})
    els = build(res.x)
    return els


def bpf_top_c(g: list[float], f0_Hz: float, fbw: float, L_res_H: float, z0: float = Z0) -> list[dict]:
    """Capacitively (top-C) coupled shunt-resonator BPF using J-inverters (Matthaei ch. 8).

    End couplings are series capacitors whose shunt-equivalent capacitance is absorbed into
    the end resonators; internal J-inverters are series capacitors J/w0.
    """
    if not (0 < fbw < 1):
        raise ValueError("fractional bandwidth must be in (0, 1)")
    if f0_Hz <= 0 or L_res_H <= 0 or z0 <= 0:
        raise ValueError("f0, L and z0 must be > 0")
    n = len(g) - 2
    if n < 1:
        raise ValueError("need at least one resonator")
    w0 = TWO_PI * f0_Hz
    c_res = 1 / (w0 ** 2 * L_res_H)
    b = w0 * c_res
    g0, gl = 1 / z0, 1 / z0
    J = [math.sqrt(g0 * b * fbw / (g[0] * g[1]))]
    J += [fbw * b / math.sqrt(g[k] * g[k + 1]) for k in range(1, n)]
    J += [math.sqrt(gl * b * fbw / (g[n] * g[n + 1]))]
    cc, c_abs = [], []
    for k, j in enumerate(J):
        if k in (0, n):
            if j / g0 >= 1:
                raise ValueError("end coupling not realizable (J/G0 >= 1): widen L_res or reduce FBW")
            c = j / (w0 * math.sqrt(1 - (j * z0) ** 2))
            cc.append(c)
            c_abs.append(c / (1 + (w0 * c * z0) ** 2))
        else:
            cc.append(j / w0)
            c_abs.append(j / w0)
    els = [{"ref": "C01", "kind": "series", "comp": "C", "C": cc[0]}]
    for k in range(1, n + 1):
        ck = c_res - c_abs[k - 1] - c_abs[k]
        if ck <= 0:
            raise ValueError(f"resonator {k} capacitance negative: reduce L_res or FBW")
        els.append({"ref": f"R{k}", "kind": "shunt", "comp": "LCpar", "L": L_res_H, "C": ck})
        els.append({"ref": f"C{k}{k + 1}", "kind": "series", "comp": "C", "C": cc[k]})
    return els


def bpf_lp_to_bp(g: list[float], f0_Hz: float, fbw: float, z0: float = Z0) -> list[dict]:
    """Classical low-pass-to-band-pass ladder (shunt parallel-LC / series series-LC)."""
    if not (0 < fbw < 1) or f0_Hz <= 0:
        raise ValueError("bad f0/FBW")
    w0 = TWO_PI * f0_Hz
    els = []
    for k in range(1, len(g) - 1):
        if k % 2:
            els.append({"ref": f"P{k}", "kind": "shunt", "comp": "LCpar", "L": fbw * z0 / (w0 * g[k]),
                        "C": g[k] / (w0 * fbw * z0)})
        else:
            els.append({"ref": f"S{k}", "kind": "series", "comp": "LCser", "L": g[k] * z0 / (w0 * fbw),
                        "C": fbw / (w0 * g[k] * z0)})
    return els


# --------------------------------------------------------------------------------------
# Component models and ABCD network evaluation (vectorized over Monte Carlo samples)
# --------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Model:
    ideal: bool
    Q0: float = 35.0
    f0_Hz: float = 146.85e6
    Lp_C: float = 0.15e-12
    esr: float = 0.2
    esl: float = 0.6e-9
    l_gnd: float = 0.5e-9
    c_pad: float = 0.15e-12

    def __post_init__(self):
        if not self.ideal and (self.Q0 <= 0 or self.f0_Hz <= 0):
            raise ValueError("Q0 and f0 must be > 0")


IDEAL = Model(ideal=True)


def realistic_model(f0_Hz: float) -> Model:
    a = ASSUMPTIONS
    return Model(ideal=False, Q0=a["inductor_Q_at_f0"]["value"], f0_Hz=f0_Hz,
                 Lp_C=a["inductor_parallel_C_pF"]["value"] * 1e-12, esr=a["cap_ESR_ohm"]["value"],
                 esl=a["cap_ESL_nH"]["value"] * 1e-9, l_gnd=a["shunt_ground_L_nH"]["value"] * 1e-9,
                 c_pad=a["node_pad_C_pF"]["value"] * 1e-12)


def _zl(w, L, m: Model, q):
    if m.ideal:
        return 1j * w * L
    w0 = TWO_PI * m.f0_Hz
    zs = w0 * L / q * np.sqrt(w / w0) + 1j * w * L
    return zs / (1 + 1j * w * m.Lp_C * zs) if m.Lp_C > 0 else zs


def _zc(w, C, m: Model):
    z = 1 / (1j * w * C)
    return z if m.ideal else z + m.esr + 1j * w * m.esl


def _shunt_y(e: dict, w, m: Model, q):
    """Admittance of a shunt element (avoids 1/0 at exact ideal resonance)."""
    gnd = 0 if m.ideal else 1j * w * m.l_gnd
    if e["comp"] == "LCpar":
        return 1 / (_zl(w, e["L"], m, q) + gnd) + 1 / (_zc(w, e["C"], m) + gnd)
    return 1 / _branch(e, w, m, q)


def _branch(e: dict, w, m: Model, q):
    """Impedance of the element (shunt elements include ground-return L)."""
    gnd = 0 if (m.ideal or e["kind"] != "shunt") else 1j * w * m.l_gnd
    c = e["comp"]
    if c == "L":
        return _zl(w, e["L"], m, q) + gnd
    if c == "C":
        return _zc(w, e["C"], m) + gnd
    if c == "LCser":
        return _zl(w, e["L"], m, q) + _zc(w, e["C"], m) + gnd
    if c == "LCpar":
        if e["kind"] == "shunt":  # each part has its own ground return
            return 1 / (1 / (_zl(w, e["L"], m, q) + gnd) + 1 / (_zc(w, e["C"], m) + gnd))
        return 1 / (1 / _zl(w, e["L"], m, q) + 1 / _zc(w, e["C"], m))
    raise ValueError(f"unknown component type {c!r}")


def abcd(elements: list[dict], f_Hz, m: Model = IDEAL, overrides: dict | None = None):
    """Return ABCD arrays. `overrides` maps ref -> dict of arrays (MC values, key 'Q' for Q0)."""
    f = np.asarray(f_Hz, dtype=float)
    if np.any(f <= 0):
        raise ValueError("frequencies must be > 0")
    if not elements:
        raise ValueError("empty network")
    w = TWO_PI * f
    one = np.ones(np.broadcast_shapes(w.shape, *[np.shape(v) for o in (overrides or {}).values()
                                                    for v in o.values()]), dtype=complex)
    A, B, C, D = one.copy(), 0 * one, 0 * one, one.copy()

    def series(z):
        nonlocal A, B, C, D
        B = A * z + B
        D = C * z + D

    def shunt(y):
        nonlocal A, B, C, D
        A = A + B * y
        C = C + D * y

    pad = (lambda: shunt(1j * w * m.c_pad)) if not m.ideal and m.c_pad > 0 else (lambda: None)
    pad()
    for e in elements:
        ov = (overrides or {}).get(e["ref"], {})
        ee = {**e, **{k: v for k, v in ov.items() if k != "Q"}}
        q = ov.get("Q", m.Q0)
        if e["kind"] == "series":
            series(_branch(ee, w, m, q))
            pad()
        else:
            shunt(_shunt_y(ee, w, m, q))
    return A, B, C, D


def abcd_to_s(A, B, C, D, z0: float = Z0):
    den = A + B / z0 + C * z0 + D
    s11 = (A + B / z0 - C * z0 - D) / den
    s21 = 2 / den
    s12 = 2 * (A * D - B * C) / den
    s22 = (-A + B / z0 - C * z0 + D) / den
    return s11, s21, s12, s22


def sparams(elements, f_Hz, m: Model = IDEAL, overrides=None):
    return abcd_to_s(*abcd(elements, f_Hz, m, overrides))


def cascade_s(nets: list[tuple], f_Hz, overrides=None):
    """nets = [(elements, model), ...] connected in order."""
    tot = None
    for els, m in nets:
        a = abcd(els, f_Hz, m, overrides)
        if tot is None:
            tot = a
        else:
            A1, B1, C1, D1 = tot
            A2, B2, C2, D2 = a
            tot = (A1 * A2 + B1 * C2, A1 * B2 + B1 * D2, C1 * A2 + D1 * C2, C1 * B2 + D1 * D2)
    return abcd_to_s(*tot)


def db(x):
    return 20 * np.log10(np.maximum(np.abs(x), 1e-15))


# --------------------------------------------------------------------------------------
# Snapping to preferred values
# --------------------------------------------------------------------------------------
def neighbours(x: float, series: tuple) -> tuple[float, float]:
    if x <= 0:
        raise ValueError("value must be > 0")
    arr = np.asarray(series)
    if x <= arr[0]:
        return (arr[0], arr[0])
    if x >= arr[-1]:
        return (arr[-1], arr[-1])
    i = int(np.searchsorted(arr, x))
    return (float(arr[i - 1]), float(arr[i]))


def nearest(x: float, series: tuple) -> float:
    lo, hi = neighbours(x, series)
    return lo if abs(math.log(x / lo)) <= abs(math.log(hi / x)) else hi


def snap(elements: list[dict], f0_Hz: float, model: Model, band_frac: float = 0.06) -> list[dict]:
    """Snap L/C to LQW18AN / CL10C values; exhaustive floor/ceil search over all values
    (2^k combinations) minimizing the worst realistic-model loss over f0*(1 +/- band_frac)."""
    choices = []
    for e in elements:
        for key, ser, scale in (("L", LQW18AN_NH, 1e-9), ("C", CL10C_PF, 1e-12)):
            if key in e:
                lo, hi = neighbours(e[key] / scale, ser)
                choices.append((e["ref"], key, sorted({lo * scale, hi * scale})))
    if len(choices) > 14:
        raise ValueError("too many elements for exhaustive snapping")
    f = f0_Hz * np.linspace(1 - band_frac, 1 + band_frac, 9)
    best, best_cost = None, np.inf
    for combo in itertools.product(*[c[2] for c in choices]):
        els = [dict(e) for e in elements]
        idx = {e["ref"]: e for e in els}
        for (ref, key, _), v in zip(choices, combo):
            idx[ref][key] = v
        _, s21, _, _ = sparams(els, f, model)
        cost = float(np.max(-db(s21)))
        if cost < best_cost - 1e-12:
            best, best_cost = els, cost
    return best


# Selection rule for the ES-value snapper (BPF-ES redesign, reports/bpf_es_redesign.md s3):
# keep at least the superseded BPF-T3W realistic stop-band at H2/H3 (22.7 / 30.9 dB) minus 0.5 dB,
# a good match at the carrier, and minimise the worst loss over f0 +/- 3 %.
ES_SNAP_MIN_REJ_dB = {2: 22.2, 3: 30.4}
ES_SNAP_S11_MAX_dB = -20.0
ES_SNAP_BAND_FRAC = 0.03
ES_SNAP_NEIGHBOURS = 2


def es_neighbours(x: float, series: tuple, k: int = ES_SNAP_NEIGHBOURS) -> list[float]:
    """Up to k stocked values below and k at/above x (x in the series' unit)."""
    if x <= 0:
        raise ValueError("value must be > 0")
    if k < 1:
        raise ValueError("k must be >= 1")
    arr = list(series)
    i = int(np.searchsorted(np.asarray(arr), x))
    return arr[max(0, i - k):i + k]


def snap_es_top_c(elements: list[dict], f0_Hz: float, model: Model,
                  min_rej_dB: dict | None = None, s11_max_dB: float = ES_SNAP_S11_MAX_dB,
                  band_frac: float = ES_SNAP_BAND_FRAC) -> tuple[list[dict], dict]:
    """Snap a symmetric 3-resonator top-C BPF (bpf_top_c output) to ES-stocked parts only.

    Inductors: nearest ES_LQW18AN value (must equal the design L).  Capacitors: exhaustive search over
    the ES_SNAP_NEIGHBOURS stocked C0G values each side of the ideal value, keeping the network
    symmetric (C01=C34, R1.C=R3.C, C12=C23) - 4^4 = 256 combinations.  Feasible = S11(f0) <= s11_max_dB and
    relative rejection >= min_rej_dB at the listed harmonics (realistic model).  Among feasible combos the
    worst loss over f0*(1 +/- band_frac) is minimised; if none is feasible, the combo with the best
    S11-feasible (else overall) cost is returned and info['constraints_met'] is False.
    """
    if len(elements) != 7 or [e["ref"] for e in elements] != ["C01", "R1", "C12", "R2", "C23", "R3", "C34"]:
        raise ValueError("snap_es_top_c supports the 3-resonator top-C topology only")
    min_rej_dB = ES_SNAP_MIN_REJ_dB if min_rej_dB is None else min_rej_dB
    L_nh = elements[1]["L"] * 1e9
    if not any(abs(L_nh - v) < 1e-6 for v in ES_LQW18AN_NH):
        raise ValueError(f"L_res {L_nh:g} nH is not an ES-stocked LQW18AN value")
    pos = {"Ce": (0, 6), "C1": (1, 5), "Cm": (2, 4), "C2": (3,)}
    choices = {k: es_neighbours(elements[v[0]]["C"] * 1e12, ES_C0G_PF) for k, v in pos.items()}
    ns = sorted(min_rej_dB)
    f = np.array([f0_Hz * (1 - band_frac), f0_Hz, f0_Hz * (1 + band_frac)] + [n * f0_Hz for n in ns])
    rows = []
    for combo in itertools.product(*choices.values()):
        els = [dict(e) for e in elements]
        for (k, idx), v in zip(pos.items(), combo):
            for i in idx:
                els[i]["C"] = v * 1e-12
        s11, s21, _, _ = sparams(els, f, model)
        loss = -db(s21)
        rej = {n: float(loss[3 + j] - loss[1]) for j, n in enumerate(ns)}
        rl_ok = float(db(s11)[1]) <= s11_max_dB
        ok = rl_ok and all(rej[n] >= min_rej_dB[n] for n in ns)
        rows.append((not ok, not rl_ok, float(np.max(loss[:3])), combo, els, rej, float(db(s11)[1])))
    rows.sort(key=lambda r: (r[0], r[1], r[2]))
    best = rows[0]
    info = {"choices_pF": choices, "combinations": len(rows), "constraints_met": not best[0],
            "selected_pF": dict(zip(pos, best[3])), "worst_loss_band_dB": round(best[2], 3),
            "S11_f0_dB": round(best[6], 1), "rejection_dB": {n: round(v, 1) for n, v in best[5].items()},
            "rule": {"min_rej_dB": min_rej_dB, "s11_max_dB": s11_max_dB, "band_frac": band_frac}}
    return best[4], info


def es_part(kind: str, value: float) -> dict | None:
    """ES stock record for an L (nH) or C (pF) value, or None if not an ES-stocked value."""
    table = ES_LQW18AN if kind == "L" else ES_C0G_0603
    for v, rec in table.items():
        if abs(v - value) < 1e-6:
            return rec
    return None


# --------------------------------------------------------------------------------------
# Analysis helpers
# --------------------------------------------------------------------------------------
def harmonic_requirements() -> dict[int, float]:
    """Required relative rejection R_n (dB) per harmonic from harmonic_rejection.py's model."""
    nmax = P("carrier", "harmonics_to_check")
    src = {}
    for n in range(2, nmax + 1):
        lvl = hr.ideal_square_wave_dBc(n)
        src[n] = lvl if lvl is not None else hr.EVEN_HARMONIC_ASSUMED_dBc
    return hr.required_rejection(src, P("carrier", "spurious_design_target_dBc"))


def il_and_rejection(nets, f0, req, overrides=None) -> dict:
    """Carrier IL and relative rejection (dB more than at f0) at each harmonic."""
    ns = sorted(req)
    f = np.array([f0] + [n * f0 for n in ns])
    s11, s21, _, _ = cascade_s(nets, f, overrides)
    l = -db(s21)
    il = l[..., 0]
    rej = {n: l[..., i + 1] - il for i, n in enumerate(ns)}
    return {"il": il, "rl": -db(s11[..., 0]), "rej": rej}


def monte_carlo(nets, f0, req, n_runs: int = MC_DEFAULT_RUNS, seed: int = MC_DEFAULT_SEED,
                il_limit_dB: float | None = None) -> dict:
    """Uniform-tolerance Monte Carlo over all L, C and inductor Q values of the cascade."""
    if n_runs < 1:
        raise ValueError("n_runs must be >= 1")
    rng = np.random.default_rng(seed)
    ov = {}
    for els, m in nets:
        for e in els:
            d = {}
            if "L" in e:
                d["L"] = e["L"] * (1 + rng.uniform(-MC_L_TOL, MC_L_TOL, (n_runs, 1)))
                d["Q"] = m.Q0 * (1 + rng.uniform(-MC_Q_SPREAD, MC_Q_SPREAD, (n_runs, 1)))
            if "C" in e:
                c = e["C"]
                tol = MC_C_TOL_ABS_pF * 1e-12 if c <= 10e-12 else MC_C_TOL_REL * c
                d["C"] = c + rng.uniform(-tol, tol, (n_runs, 1))
            if e["ref"] in ov:
                raise ValueError(f"duplicate reference {e['ref']} in cascade")
            ov[e["ref"]] = d
    r = il_and_rejection(nets, f0, req, ov)
    il = r["il"][:, 0] if r["il"].ndim > 1 else r["il"]
    margins = np.stack([np.minimum(np.ravel(r["rej"][n]), CEIL) - req[n] for n in sorted(req)], axis=1)
    ok = np.all(margins >= 0, axis=1)
    if il_limit_dB is not None:
        ok &= il <= il_limit_dB
    return {
        "seed": seed, "runs": n_runs,
        "il_dB": {"mean": float(np.mean(il)), "p99": float(np.percentile(il, 99)),
                  "max": float(np.max(il)), "min": float(np.min(il))},
        "il_limit_dB": il_limit_dB,
        "min_margin_per_harmonic_dB": {int(n): float(np.min(margins[:, i])) for i, n in enumerate(sorted(req))},
        "min_rejection_per_harmonic_dB": {int(n): float(np.min(np.ravel(r["rej"][n]))) for n in sorted(req)},
        "yield": float(np.mean(ok)),
        "_il_samples": il,
    }


def sensitivity(els, m, f0, req, step=0.05) -> dict:
    """One-at-a-time +/-step change of each L/C: worst change of carrier IL and of credited
    (ceiling-limited) relative rejection at any harmonic."""
    base = il_and_rejection([(els, m)], f0, req)
    out = {}
    for e in els:
        for key in ("L", "C"):
            if key not in e:
                continue
            worst_il, worst_rej = 0.0, 0.0
            for s in (-step, step):
                ov = {e["ref"]: {key: e[key] * (1 + s)}}
                r = il_and_rejection([(els, m)], f0, req, ov)
                worst_il = max(worst_il, abs(float(r["il"]) - float(base["il"])))
                worst_rej = max(worst_rej, max(abs(min(float(r["rej"][n]), CEIL) - min(float(base["rej"][n]), CEIL))
                                               for n in req))
            out[f"{e['ref']}.{key}"] = {"dIL_dB": round(worst_il, 3), "dRej_max_dB": round(worst_rej, 2)}
    return out


def band_edges_3dB(els, m: Model, f0: float) -> tuple[float, float]:
    """Lower/upper frequencies (MHz) where |S21| is 3 dB below its peak (peak searched near f0)."""
    f = np.linspace(f0 / 4, f0 * 4, 20001)
    l = -db(sparams(els, f, m)[1])
    i0 = int(np.argmin(l))
    thr = l[i0] + 3.0
    lo = i0
    while lo > 0 and l[lo] < thr:
        lo -= 1
    hi = i0
    while hi < len(f) - 1 and l[hi] < thr:
        hi += 1
    if lo == 0 or hi == len(f) - 1:
        raise ValueError("3 dB band edge outside search range")
    return (round(float(f[lo] / 1e6), 2), round(float(f[hi] / 1e6), 2))


def lpf_edge_3dB(els, m: Model, f_start: float = 1e6, f_stop: float = 1e9) -> float:
    """Frequency (MHz) where low-pass |S21| first falls 3 dB below its low-frequency value."""
    f = np.linspace(f_start, f_stop, 100001)
    l = -db(sparams(els, f, m)[1])
    idx = np.nonzero(l >= l[0] + 3.0)[0]
    if idx.size == 0:
        raise ValueError("no 3 dB edge in range")
    i = int(idx[0])
    # linear interpolation between the two bracketing points
    x0, x1, y0, y1 = f[i - 1], f[i], l[i - 1], l[i]
    return float((x0 + (l[0] + 3.0 - y0) * (x1 - x0) / (y1 - y0)) / 1e6)


def describe(els: list[dict]) -> list[dict]:
    rows = []
    for e in els:
        r = {"ref": e["ref"], "kind": e["kind"], "comp": e["comp"]}
        if "L" in e:
            r["L_nH"] = round(e["L"] * 1e9, 3)
            r["SRF_ASSUMED_MHz"] = round(1 / (TWO_PI * math.sqrt(e["L"] * ASSUMPTIONS["inductor_parallel_C_pF"]["value"] * 1e-12)) / 1e6)
        if "C" in e:
            r["C_pF"] = round(e["C"] * 1e12, 3)
        rows.append(r)
    return rows


def bom_lines(els: list[dict]) -> list[str]:
    out = []
    for e in els:
        for key, unit, scale in (("L", "nH", 1e9), ("C", "pF", 1e12)):
            if key not in e:
                continue
            rec = es_part(key, e[key] * scale)
            if rec is None:
                break
            out.append(f"{e['ref']}-{key}: {e[key] * scale:g} {unit}, {rec.get('mfr', 'Murata')} {rec['mpn']} "
                       f"({rec['tol']}; 0603) - ES P/N {rec['es_pn']}, stock {rec['stock']} on {ES_CHECK_DATE} "
                       f"({'detail page' if rec['src'] == 'D' else 'listing'})")
        else:
            continue
        out = [x for x in out if not x.startswith(f"{e['ref']}-")]
        if "L" in e:
            v = e["L"] * 1e9
            if v < 10:
                code = f"{int(v)}N{int(round((v - int(v)) * 10))}"
            elif v < 100:
                code = f"{int(round(v))}N"
            else:
                code = f"R{int(round(v / 10)):02d}"
            out.append(f"{e['ref']}-L: {v:g} nH, Murata LQW18AN{code}xxxx (0603 wire-wound; tolerance/packaging suffix "
                       f"and exact MPN to be confirmed in Murata catalogue) - {ES_NOTE}")
        if "C" in e:
            out.append(f"{e['ref']}-C: {e['C'] * 1e12:g} pF C0G/NP0 0603, Samsung CL10C series (50 V; tolerance "
                       f"{'C (+/-0.25 pF)' if e['C'] <= 10e-12 else 'J (+/-5 %)'}) - {ES_NOTE}")
    return out


# --------------------------------------------------------------------------------------
# Candidate definitions
# --------------------------------------------------------------------------------------
@dataclass
class Candidate:
    name: str
    family: str
    description: str
    ideal_els: list[dict]
    snapped: bool = True
    note: str = ""
    els: list[dict] = field(default_factory=list)
    snapper: str = "e24"          # "e24" = snap() to LQW18AN E12 / CL10C E24; "es" = snap_es_top_c()
    snap_info: dict = field(default_factory=dict)
    superseded: str = ""


def snap_candidate(c: Candidate, f0: float, model: Model) -> list[dict]:
    """Snapped element list of a candidate (also stores snap_info for ES-snapped candidates)."""
    if not c.snapped:
        return [dict(e) for e in c.ideal_els]
    if c.snapper == "es":
        els, c.snap_info = snap_es_top_c(c.ideal_els, f0, model)
        return els
    return snap(c.ideal_els, f0, model)


def candidates(f0: float) -> tuple[list[Candidate], list[Candidate]]:
    lpfs = [
        Candidate("LPF-B5", "LPF", "5th-order Butterworth, fc(3 dB) = 200 MHz, shunt-C first",
                  lpf_ladder(butterworth_g(5), 200e6)),
        Candidate("LPF-B7", "LPF", "7th-order Butterworth, fc(3 dB) = 200 MHz, shunt-C first",
                  lpf_ladder(butterworth_g(7), 200e6)),
        Candidate("LPF-C5", "LPF", "5th-order Chebyshev 0.1 dB, ripple edge 180 MHz, shunt-C first",
                  lpf_ladder(chebyshev_g(5, 0.1), 180e6)),
        Candidate("LPF-C7L", "LPF", "7th-order Chebyshev 0.1 dB, ripple edge 180 MHz, shunt-C first",
                  lpf_ladder(chebyshev_g(7, 0.1), 180e6)),
        Candidate("LPF-C7", "LPF", "7th-order Chebyshev 0.1 dB, ripple edge 200 MHz, shunt-C first",
                  lpf_ladder(chebyshev_g(7, 0.1), 200e6)),
        Candidate("LPF-E5", "LPF", "5th-order elliptic-type (Cauer form C-L||C-C-L||C-C), zeros at 320/470 MHz, "
                                   "optimized for max|S11| over DC..175 MHz",
                  elliptic_type_lpf((320e6, 470e6), 175e6)),
    ]
    bpfs = [
        Candidate("BPF-T2", "BPF", "2-pole Butterworth top-C coupled, FBW 15 % (22 MHz), L_res 27 nH",
                  bpf_top_c(butterworth_g(2), f0, 0.15, 27e-9)),
        Candidate("BPF-T3", "BPF", "3-pole Chebyshev 0.1 dB top-C coupled, FBW 15 % (22 MHz), L_res 27 nH",
                  bpf_top_c(chebyshev_g(3, 0.1), f0, 0.15, 27e-9)),
        Candidate("BPF-T3W", "BPF", "3-pole Chebyshev 0.1 dB top-C coupled, FBW 25 % (37 MHz), L_res 27 nH",
                  bpf_top_c(chebyshev_g(3, 0.1), f0, 0.25, 27e-9),
                  superseded="SUPERSEDED by BPF-ES (2026-12-16): 27 nH and 24 pF are not stocked at ES "
                             "(bom/es_stock_check_2026-12-16.md); kept for comparison only."),
        Candidate("BPF-ES", "BPF", "3-pole Chebyshev 0.1 dB top-C coupled, seed FBW 22 %, L_res 33 nH "
                                   "(LQW18AN33NJ10D), capacitors snapped to ES-stocked C0G 0603 values",
                  bpf_top_c(chebyshev_g(3, 0.1), f0, 0.22, 33e-9), snapper="es"),
        Candidate("BPF-ES47", "BPF", "3-pole Chebyshev 0.1 dB top-C coupled, seed FBW 22 %, L_res 47 nH "
                                     "(LQW18AN47NG00D), ES-snapped",
                  bpf_top_c(chebyshev_g(3, 0.1), f0, 0.22, 47e-9), snapper="es"),
        Candidate("BPF-ES56", "BPF", "3-pole Chebyshev 0.1 dB top-C coupled, seed FBW 22 %, L_res 56 nH "
                                     "(LQW18AN56NG00D), ES-snapped",
                  bpf_top_c(chebyshev_g(3, 0.1), f0, 0.22, 56e-9), snapper="es"),
        Candidate("BPF-LB3", "BPF", "3-pole Butterworth LP->BP ladder (shunt-LC / series-LC / shunt-LC), FBW 25 %",
                  bpf_lp_to_bp(butterworth_g(3), f0, 0.25), snapped=False,
                  note="Not snapped: series-arm L is far above sensible LQW18AN values (SRF inside harmonic band); "
                       "shown only to justify rejecting this topology."),
    ]
    return lpfs, bpfs


PROPOSED_LPF = "LPF-C7"
PROPOSED_BPF = "BPF-ES"          # was BPF-T3W (superseded 2026-12-16, not ES-stockable)
SUPERSEDED_BPF = "BPF-T3W"
BPF_CREDIT_MAX_HARMONIC = 5      # BPF rejection above H5 is layout-sensitive (filter_simulation.md s5)


# --------------------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------------------
def _write_s2p(name, f, s, comment, out):
    import skrf as rf

    s_mat = np.stack([np.stack([s[0], s[2]], -1), np.stack([s[1], s[3]], -1)], -2)
    ntw = rf.Network(frequency=rf.Frequency.from_f(f, unit="Hz"), s=s_mat, z0=Z0, name=name)
    ntw.comments = comment
    ntw.write_touchstone(filename=name, dir=str(out), skrf_comment=False)
    return f"{name}.s2p"


def main(n_runs: int = MC_DEFAULT_RUNS, seed: int = MC_DEFAULT_SEED, make_plots: bool = True) -> dict:
    f0 = P("carrier", "f_carrier_Hz")
    req = harmonic_requirements()
    out = ensure_output_dir()
    real = realistic_model(f0)
    il_budget = {"BPF": P("rf_chain_assumptions", "bpf_il_dB"), "LPF": P("rf_chain_assumptions", "lpf_il_dB")}
    f = np.arange(1e6, 1600e6 + 1, 1e6)

    lpfs, bpfs = candidates(f0)
    for c in lpfs + bpfs:
        c.els = snap_candidate(c, f0, real)

    def summary(c: Candidate) -> dict:
        ri = il_and_rejection([(c.ideal_els, IDEAL)], f0, req)
        rr = il_and_rejection([(c.els, real)], f0, req)
        n_l = sum(1 for e in c.els if "L" in e)
        n_c = sum(1 for e in c.els if "C" in e)
        s = sensitivity(c.els, real, f0, req)
        mc = monte_carlo([(c.els, real)], f0, {k: 0.0 for k in req}, n_runs=min(n_runs, 500), seed=seed,
                         il_limit_dB=il_budget[c.family])
        mc_req = monte_carlo([(c.els, real)], f0, req, n_runs=min(n_runs, 500), seed=seed,
                             il_limit_dB=il_budget[c.family])
        return {
            "name": c.name, "description": c.description, "note": c.note, "superseded": c.superseded,
            "snapper": c.snapper, "es_snap_info": c.snap_info,
            "all_parts_ES_stocked": all((("L" not in e) or es_part("L", e["L"] * 1e9) is not None) and
                                        (("C" not in e) or es_part("C", e["C"] * 1e12) is not None)
                                        for e in c.els) if c.snapped else False,
            "elements_ideal": describe(c.ideal_els), "elements_snapped": describe(c.els),
            "parts": {"inductors": n_l, "capacitors": n_c},
            "ideal": {"IL_f0_dB": round(float(ri["il"]), 3),
                      "rejection_dB": {n: round(float(v), 1) for n, v in ri["rej"].items()}},
            "realistic_snapped": {"IL_f0_dB": round(float(rr["il"]), 3), "RL_f0_dB": round(float(rr["rl"]), 1),
                                  "rejection_dB": {n: round(float(v), 1) for n, v in rr["rej"].items()}},
            "sensitivity_pm5pct": {"worst_dIL_dB": max(v["dIL_dB"] for v in s.values()),
                                   "worst_dRej_dB": max(v["dRej_max_dB"] for v in s.values()), "per_element": s},
            "mc_standalone": {"seed": seed, "runs": mc["runs"], "il_max_dB": round(mc["il_dB"]["max"], 3),
                              "il_p99_dB": round(mc["il_dB"]["p99"], 3),
                              "min_rejection_dB": {n: round(v, 1) for n, v in mc["min_rejection_per_harmonic_dB"].items()},
                              "yield_IL_within_budget": mc["yield"],
                              "yield_alone_meets_all_R_n_and_IL_budget": mc_req["yield"],
                              "min_margin_alone_dB": round(min(mc_req["min_margin_per_harmonic_dB"].values()), 1)},
        }

    cand_summary = {c.name: summary(c) for c in lpfs + bpfs}

    # Combined screening: every snapped BPF x LPF pair, realistic nominal + Monte Carlo
    pairs = {}
    for b in [x for x in bpfs if x.snapped]:
        for l in lpfs:
            nets = [(b.els, real), (l.els, real)]
            r = il_and_rejection(nets, f0, req)
            mc = monte_carlo(nets, f0, req, n_runs=n_runs, seed=seed, il_limit_dB=il_budget["BPF"] + il_budget["LPF"])
            pairs[f"{b.name}+{l.name}"] = {
                "IL_f0_dB": round(float(r["il"]), 3),
                "min_margin_nominal_dB": round(min(min(float(r["rej"][n]), CEIL) - req[n] for n in req), 1),
                "mc_yield": mc["yield"], "mc_il_max_dB": round(mc["il_dB"]["max"], 3),
                "mc_min_margin_dB": round(min(mc["min_margin_per_harmonic_dB"].values()), 1),
            }

    B = next(c for c in bpfs if c.name == PROPOSED_BPF)
    L = next(c for c in lpfs if c.name == PROPOSED_LPF)
    nets_real = [(B.els, real), (L.els, real)]
    nets_ideal_snapped = [(B.els, IDEAL), (L.els, IDEAL)]
    nom = il_and_rejection(nets_real, f0, req)
    nom_b = il_and_rejection([(B.els, real)], f0, req)
    nom_l = il_and_rejection([(L.els, real)], f0, req)
    nom_i = il_and_rejection(nets_ideal_snapped, f0, req)
    mc = monte_carlo(nets_real, f0, req, n_runs=n_runs, seed=seed,
                     il_limit_dB=il_budget["BPF"] + il_budget["LPF"])
    il_samples = mc.pop("_il_samples")
    mc_b = monte_carlo([(B.els, real)], f0, {k: 0.0 for k in req}, n_runs=n_runs, seed=seed,
                       il_limit_dB=il_budget["BPF"])
    mc_l = monte_carlo([(L.els, real)], f0, {k: 0.0 for k in req}, n_runs=n_runs, seed=seed,
                       il_limit_dB=il_budget["LPF"])
    for d in (mc_b, mc_l):
        d.pop("_il_samples")
    table = []
    for n in sorted(req):
        table.append({"n": n, "f_MHz": round(n * f0 / 1e6, 2), "required_dB": round(req[n], 2),
                      "BPF_dB": round(float(nom_b["rej"][n]), 1), "LPF_dB": round(float(nom_l["rej"][n]), 1),
                      "combined_ideal_snapped_dB": round(float(nom_i["rej"][n]), 1),
                      "combined_realistic_dB": round(float(nom["rej"][n]), 1),
                      "combined_credited_dB": round(min(float(nom["rej"][n]), CEIL), 1),
                      "margin_nominal_dB": round(min(float(nom["rej"][n]), CEIL) - req[n], 1),
                      "combined_MC_worst_dB": round(mc["min_rejection_per_harmonic_dB"][n], 1),
                      "margin_MC_worst_dB": round(mc["min_margin_per_harmonic_dB"][n], 1)})
        # Crediting policy: BPF rejection not credited above H5 -> LPF alone carries H6..H10.
        if n <= BPF_CREDIT_MAX_HARMONIC:
            pol_nom, pol_mc = float(nom["rej"][n]), mc["min_rejection_per_harmonic_dB"][n]
        else:
            pol_nom, pol_mc = float(nom_l["rej"][n]), mc_l["min_rejection_per_harmonic_dB"][n]
        table[-1].update({"credited_policy_dB": round(min(pol_nom, CEIL), 1),
                          "margin_policy_nominal_dB": round(min(pol_nom, CEIL) - req[n], 1),
                          "margin_policy_MC_worst_dB": round(min(pol_mc, CEIL) - req[n], 1)})

    # Wideband sweeps and stop-band limit inspection
    sb = sparams(B.els, f, real); sbi = sparams(B.els, f, IDEAL)
    sl = sparams(L.els, f, real); sli = sparams(L.els, f, IDEAL)
    sc = cascade_s(nets_real, f); sci = cascade_s(nets_ideal_snapped, f)
    hi = f >= 2 * f0
    lim = {
        "BPF_realistic_min_atten_above_2f0_dB": round(float(np.min(-db(sb[1])[hi])), 1),
        "BPF_ideal_min_atten_above_2f0_dB": round(float(np.min(-db(sbi[1])[hi])), 1),
        "LPF_realistic_min_atten_above_2f0_dB": round(float(np.min(-db(sl[1])[hi])), 1),
        "LPF_realistic_atten_at_1600MHz_dB": round(float(-db(sl[1])[-1]), 1),
        "LPF_ideal_atten_at_1600MHz_dB": round(float(-db(sli[1])[-1]), 1),
        "cascade_realistic_min_atten_above_2f0_dB": round(float(np.min(-db(sc[1])[hi])), 1),
    }
    # Close-in products (reference/PFD/MCU-clock related) - BPF+LPF attenuation relative to carrier
    close_in_f = {"f0 - 32 MHz (ref offset)": f0 - 32e6, "128 MHz (4 x 32 MHz ref)": 128e6,
                  "144 MHz (9 x 16 MHz PFD / MCU clock)": 144e6, "160 MHz (5 x 32 MHz ref)": 160e6,
                  "f0 + 16 MHz (PFD offset)": f0 + 16e6, "f0 - 16 MHz (PFD offset)": f0 - 16e6,
                  "f0 + 150 kHz (integer-boundary spur)": f0 + 150e3,
                  "73.425 MHz (f0/2 sub-harmonic)": f0 / 2}
    cf = np.array(list(close_in_f.values()))
    s21f0 = float(-db(cascade_s(nets_real, np.array([f0]))[1])[0])
    ci = -db(cascade_s(nets_real, cf)[1]) - s21f0
    close_in = {k: round(float(v), 1) for k, v in zip(close_in_f, ci)}
    # Pass-band detail
    fp = np.linspace(100e6, 200e6, 1001)
    sp = cascade_s(nets_real, fp)
    bpf_3dB = band_edges_3dB(B.els, real, f0)
    bpf_center = round(math.sqrt(bpf_3dB[0] * bpf_3dB[1]), 2)
    lpf_3dB = round(lpf_edge_3dB(L.els, real), 1)
    # IL sensitivity to the dominant assumption (inductor Q)
    il_vs_q = {}
    for q in (20, 25, 30, 35, 40, 50, 60):
        mq = Model(**{**real.__dict__, "Q0": float(q)})
        il_vs_q[q] = {"BPF": round(float(il_and_rejection([(B.els, mq)], f0, req)["il"]), 2),
                      "LPF": round(float(il_and_rejection([(L.els, mq)], f0, req)["il"]), 2)}

    # Touchstone files
    s2p = []
    hdr = "CALCULATED lumped model (not SIMULATED, not MEASURED); see filter_synthesis.py / reports/filter_design.md"
    s2p.append(_write_s2p("filter_bpf_ideal", f, sbi, hdr + "; IDEAL lossless, snapped values", out))
    s2p.append(_write_s2p("filter_bpf_realistic", f, sb, hdr + "; REALISTIC with ASSUMED Q/SRF/ESR/ESL/pads", out))
    s2p.append(_write_s2p("filter_lpf_ideal", f, sli, hdr + "; IDEAL lossless, snapped values", out))
    s2p.append(_write_s2p("filter_lpf_realistic", f, sl, hdr + "; REALISTIC with ASSUMED Q/SRF/ESR/ESL/pads", out))
    s2p.append(_write_s2p("filter_cascade_realistic", f, sc, hdr + "; BPF->LPF REALISTIC direct cascade", out))
    s2p.append(_write_s2p("filter_cascade_ideal", f, sci, hdr + "; BPF->LPF IDEAL direct cascade", out))

    # scikit-rf cross-check of the cascade
    import skrf as rf
    nb = rf.Network(out / "filter_bpf_realistic.s2p")
    nl = rf.Network(out / "filter_lpf_realistic.s2p")
    skrf_casc = nb ** nl
    xcheck = float(np.max(np.abs(db(skrf_casc.s[:, 1, 0]) - db(sc[1]))))

    result = {
        "status": "CALCULATED (lumped ABCD models; realistic parasitics ASSUMED). NOT MEASURED (circuit simulation: "
                  "simulation/filters/run_filter_sims.py). "
                  "Requirement inputs ILLUSTRATIVE (harmonic_rejection.py).",
        "parameter_revision": revision(),
        "spurious_design_target_dBc": meta("carrier", "spurious_design_target_dBc"),
        "assumptions": ASSUMPTIONS,
        "monte_carlo_model": {"runs": n_runs, "seed": seed, "L_tol_uniform": MC_L_TOL,
                              "C_tol_uniform": f"+/-{MC_C_TOL_ABS_pF} pF (C<=10 pF) else +/-{MC_C_TOL_REL * 100:g} %",
                              "Q_spread_uniform": MC_Q_SPREAD, "distribution": "uniform, independent"},
        "harmonic_requirements_dB": {n: round(v, 2) for n, v in req.items()},
        "il_budget_assumed_dB": il_budget,
        "candidates": cand_summary,
        "pair_screening": pairs,
        "proposed": {
            "status": "PROPOSED (CALCULATED evidence only)",
            "BPF": PROPOSED_BPF, "LPF": PROPOSED_LPF,
            "BPF_elements": describe(B.els), "LPF_elements": describe(L.els),
            "bom_lines": bom_lines(B.els) + bom_lines(L.els),
            "IL_f0_dB": {"BPF_realistic": round(float(nom_b["il"]), 3), "LPF_realistic": round(float(nom_l["il"]), 3),
                         "cascade_realistic": round(float(nom["il"]), 3),
                         "cascade_ideal_snapped": round(float(nom_i["il"]), 3)},
            "RL_f0_cascade_dB": round(float(nom["rl"]), 1),
            "BPF_3dB_band_MHz": bpf_3dB, "BPF_3dB_geometric_centre_MHz": bpf_center,
            "LPF_3dB_edge_MHz": lpf_3dB,
            "IL_vs_assumed_Q_dB": il_vs_q,
            "cascade_passband_IL_140_155MHz_max_dB": round(float(np.max(-db(sp[1])[(fp >= 140e6) & (fp <= 155e6)])), 3),
            "harmonic_table": table,
            "all_harmonics_met_nominal": all(r["margin_nominal_dB"] >= 0 for r in table),
            "all_harmonics_met_MC_worst": all(r["margin_MC_worst_dB"] >= 0 for r in table),
            "credit_policy": f"BPF rejection credited at H2..H{BPF_CREDIT_MAX_HARMONIC} only; H{BPF_CREDIT_MAX_HARMONIC + 1}.."
                             f"H{max(req)} use the LPF alone (MC: LPF-alone worst case)",
            "all_harmonics_met_policy_nominal": all(r["margin_policy_nominal_dB"] >= 0 for r in table),
            "all_harmonics_met_policy_MC_worst": all(r["margin_policy_MC_worst_dB"] >= 0 for r in table),
            "BPF_superseded": SUPERSEDED_BPF,
            "BPF_MC_alone": {"il_max_dB": round(mc_b["il_dB"]["max"], 3), "il_p99_dB": round(mc_b["il_dB"]["p99"], 3),
                             "il_mean_dB": round(mc_b["il_dB"]["mean"], 3),
                             "yield_IL_within_budget": mc_b["yield"]},
            "BPF_es_snap_info": B.snap_info,
            "stopband_limits": lim,
            "close_in_relative_attenuation_dB": close_in,
            "skrf_cascade_crosscheck_max_dev_dB": xcheck,
        },
        "touchstone_files": s2p,
    }
    mc_out = {"status": "CALCULATED Monte Carlo on ASSUMED realistic models",
              "seed": seed, "runs": n_runs, "cascade": mc, "BPF_alone": mc_b, "LPF_alone": mc_l,
              "il_hist_counts": np.histogram(il_samples, bins=20)[0].tolist(),
              "il_hist_edges_dB": [round(x, 3) for x in np.histogram(il_samples, bins=20)[1]]}
    (out / "filter_synthesis.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (out / "filter_montecarlo.json").write_text(json.dumps(mc_out, indent=2), encoding="utf-8")

    if make_plots:
        _plots(out, f, f0, req, (sbi, sb), (sli, sl), (sci, sc), B, L, real, n_runs, seed, lpfs, bpfs)

    print(f"Proposed: {PROPOSED_BPF} + {PROPOSED_LPF}  (CALCULATED)")
    print(f"IL @ f0: BPF {float(nom_b['il']):.2f} dB, LPF {float(nom_l['il']):.2f} dB, cascade {float(nom['il']):.2f} dB")
    for r in table:
        print(f"H{r['n']:>2} {r['f_MHz']:>8} MHz need {r['required_dB']:>5} dB  calc {r['combined_realistic_dB']:>6} "
              f"credited {r['combined_credited_dB']:>5} "
              f"(margin {r['margin_nominal_dB']:>5})  MC worst {r['combined_MC_worst_dB']:>6} (margin {r['margin_MC_worst_dB']:>5})")
    print(f"Crediting policy (no BPF credit above H{BPF_CREDIT_MAX_HARMONIC}): nominal "
          f"{result['proposed']['all_harmonics_met_policy_nominal']}, MC worst "
          f"{result['proposed']['all_harmonics_met_policy_MC_worst']}")
    print(f"MC (seed {seed}, {n_runs} runs): yield {mc['yield'] * 100:.1f} %, IL max {mc['il_dB']['max']:.2f} dB")
    print(f"skrf cross-check max deviation {xcheck:.2e} dB")
    print(f"Wrote {out / 'filter_synthesis.json'}")
    return result


def _plots(out, f, f0, req, bpf, lpf, casc, B, L, real, n_runs, seed, lpfs, bpfs):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fm = f / 1e6
    for name, (si, sr) in (("bpf", bpf), ("lpf", lpf), ("cascade", casc)):
        fig, ax = plt.subplots(figsize=(9, 5))
        ax.plot(fm, db(si[1]), "--", color="0.5", label="S21 ideal (snapped values)")
        ax.plot(fm, db(sr[1]), color="C0", label="S21 realistic (ASSUMED parasitics)")
        ax.plot(fm, db(sr[0]), color="C1", lw=0.8, label="S11 realistic")
        if name == "cascade":
            il = -db(cascade_s([(B.els, real), (L.els, real)], np.array([f0]))[1])[0]
            for n, r in req.items():
                ax.plot(n * f0 / 1e6, -(il + r), "rv")
            ax.plot([], [], "rv", label="requirement (IL + R_n), -46 dBc target")
            ax.axhline(-(il + CEIL), color="r", ls=":", lw=0.8,
                       label=f"credited ceiling (IL + {CEIL:g} dB, ASSUMED)")
        for n in range(1, 11):
            ax.axvline(n * f0 / 1e6, color="0.85", lw=0.6, zorder=0)
        ax.set_ylim(-120, 3)
        ax.set_xlim(0, 1600)
        ax.set_xlabel("Frequency (MHz)")
        ax.set_ylabel("dB")
        ax.set_title(f"{name.upper()} - CALCULATED lumped model ({PROPOSED_BPF if name == 'bpf' else PROPOSED_LPF if name == 'lpf' else PROPOSED_BPF + ' + ' + PROPOSED_LPF})")
        ax.grid(alpha=0.3)
        ax.legend(loc="lower left", fontsize=8)
        fig.tight_layout()
        fig.savefig(out / f"filter_{name}_wideband.png", dpi=110)
        plt.close(fig)

    fp = np.linspace(100e6, 200e6, 801)
    fig, ax = plt.subplots(figsize=(9, 5))
    for c in [x for x in bpfs if x.snapped]:
        ax.plot(fp / 1e6, db(sparams(c.els, fp, real)[1]), label=f"{c.name} realistic")
    for c in lpfs:
        ax.plot(fp / 1e6, db(sparams(c.els, fp, real)[1]), ":", label=f"{c.name} realistic")
    ax.axvline(f0 / 1e6, color="k", lw=0.8)
    ax.set_ylim(-10, 0.5)
    ax.set_xlabel("Frequency (MHz)")
    ax.set_ylabel("S21 (dB)")
    ax.set_title("Pass-band detail, all candidates (CALCULATED, ASSUMED parasitics)")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(out / "filter_passband_candidates.png", dpi=110)
    plt.close(fig)

    # Monte Carlo overlay (subset of traces for plotting speed)
    rng = np.random.default_rng(seed)
    nplot = min(100, n_runs)
    ov = {}
    for els, m in ((B.els, real), (L.els, real)):
        for e in els:
            d = {}
            if "L" in e:
                d["L"] = e["L"] * (1 + rng.uniform(-MC_L_TOL, MC_L_TOL, (n_runs, 1)))
                d["Q"] = m.Q0 * (1 + rng.uniform(-MC_Q_SPREAD, MC_Q_SPREAD, (n_runs, 1)))
            if "C" in e:
                c = e["C"]
                tol = MC_C_TOL_ABS_pF * 1e-12 if c <= 10e-12 else MC_C_TOL_REL * c
                d["C"] = c + rng.uniform(-tol, tol, (n_runs, 1))
            ov[e["ref"]] = {k: v[:nplot] for k, v in d.items()}
    fs = np.linspace(5e6, 1600e6, 800)
    s = cascade_s([(B.els, real), (L.els, real)], fs, ov)
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.plot(fs / 1e6, db(s[1]).T, color="C0", alpha=0.08)
    ax.set_ylim(-120, 3)
    ax.set_xlabel("Frequency (MHz)")
    ax.set_ylabel("S21 (dB)")
    ax.set_title(f"Cascade Monte Carlo, first {nplot} of {n_runs} runs (seed {seed}) - CALCULATED")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "filter_cascade_montecarlo.png", dpi=110)
    plt.close(fig)


if __name__ == "__main__":
    main()
