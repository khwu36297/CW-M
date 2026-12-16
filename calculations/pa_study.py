"""PA design study (scored block) and resolution of the R-06 over-power finding.

Status of every number produced here: CALCULATED (analytical / lumped nodal model).
Nothing is SIMULATED (no circuit simulator installed) and nothing is MEASURED.

Contents
  1. PA necessity from the level plan (re-uses rf_level_plan.level_plan).
  2. Level-setting scheme that keeps the antenna port <= +10 dBm in the worst case:
     ADF4351 programmed at its MAXIMUM setting (+5 dBm) so a firmware fault cannot raise
     the source, a select-on-test fixed pad, a low-gain resistor-defined PA, and an
     arithmetic (not RSS) worst-case stack-up including measurement uncertainty.
  3. Class-A 2SC3355 stage: DC bias over ASSUMED hFE / VBE spread, dissipation, thermal.
  4. CONCEPTUAL small-signal S-parameters from a hybrid-pi model with ASSUMED parameters
     (no 2SC3355 S-parameter file has been read) -> Rollet K, |Delta|, mu over 1 MHz-3 GHz,
     with parameter corners, for (a) a bare common-emitter stage and (b) the proposed
     resistive-feedback stage with base stabilising resistor.
  5. Compression / back-off (class-A current and voltage limits) and a quasi-static
     harmonic estimate (exponential junction with emitter degeneration) - conceptual.

The UTC 2SC3355 datasheet was downloaded but could not be read in this environment (no
PDF text tool). Every device parameter below is therefore ASSUMED and must be replaced by
datasheet values (hFE class, PC, Tj, VCEO, Cre, fT conditions, package/theta_JA) and by a
measured or vendor S2P before any stability claim is made.

Run:  py calculations/pa_study.py   (writes output/pa_study.json, pa_stability.png,
                                     pa_feedback_conceptual.s2p)
"""
from __future__ import annotations

import itertools
import json
import math

import numpy as np
import skrf as rf

import rf_level_plan as rlp
from params import P, ensure_output_dir, revision

Z0 = 50.0
VT = 0.025852                       # thermal voltage at 300 K (V)
F0 = P("carrier", "f_carrier_Hz")

# --------------------------------------------------------------------------- assumptions
# Device: 2SC3355G-AL3-R (UTC), ES 028201204. NONE of these values were read from a datasheet.
DEVICE_ASSUMED = {
    "beta":   {"nominal": 120.0, "range": (50.0, 250.0), "status": "ASSUMED - read hFE class from UTC datasheet"},
    "fT_Hz":  {"nominal": 5.0e9, "range": (3.0e9, 7.0e9),
               "status": "ASSUMED - ES listing quotes ~7 GHz; bias conditions unknown"},
    "Cmu_F":  {"nominal": 0.6e-12, "range": (0.4e-12, 1.0e-12), "status": "ASSUMED (Cre) - read datasheet"},
    "rb_ohm": {"nominal": 10.0, "range": (5.0, 20.0), "status": "ASSUMED"},
    "Le_H":   {"nominal": 1.0e-9, "range": (0.5e-9, 1.5e-9), "status": "ASSUMED package + ground via"},
    "Lb_H":   {"nominal": 0.8e-9, "range": (0.8e-9, 0.8e-9), "status": "ASSUMED package lead"},
    "VA_V":   {"nominal": 30.0, "range": (30.0, 30.0), "status": "ASSUMED Early voltage"},
    "VBE_V":  {"nominal": 0.75, "range": (0.70, 0.80), "status": "ASSUMED at ~30 mA, 25 C"},
    "Vce_sat_rf_V": {"nominal": 0.4, "range": (0.2, 0.6), "status": "ASSUMED RF knee voltage"},
    "theta_JA_C_per_W": {"nominal": 625.0, "range": (400.0, 833.0),
                         "status": "ASSUMED small SMD package (AL3 code believed SOT-323 - CONFIRM)"},
    "Tj_max_C": {"nominal": 150.0, "range": (150.0, 150.0), "status": "ASSUMED - read datasheet"},
    "PC_max_W": {"nominal": 0.15, "range": (0.10, 0.20), "status": "ASSUMED - read datasheet (package dependent)"},
}


def dev(key: str, which: str = "nominal") -> float:
    d = DEVICE_ASSUMED[key]
    if which == "nominal":
        return d["nominal"]
    return d["range"][0] if which == "min" else d["range"][1]


# PROPOSED stage values (E-series). Vcc_PA from a dedicated 3.3 V LDO (ES-listed LDL1117S33R).
DESIGN = {
    "Vcc_V": 3.3,
    "R1_ohm": 680.0,       # base divider, top
    "R2_ohm": 1000.0,      # base divider, bottom
    "RE1_ohm": 12.0,       # unbypassed (RF degeneration, sets gain with Rf)
    "RE2_ohm": 22.0,       # bypassed by CE
    "CE_F": 10e-9,
    "Rf_ohm": 160.0,       # shunt feedback collector->base (DC-blocked by Cf); 150 + 10 ohm in series (no 160 at ES)
    "Cf_F": 1e-9,
    "Rstab_ohm": 10.0,     # series base stabilising resistor
    "Cin_F": 1e-9,
    "Cout_F": 1e-9,
    "C_esl_H": 0.6e-9,
    # collector RF choke, P0.2: Murata LQW2BASR56J00L (ES 0160-0958-7) 560 nH +/-5 %, SRF 270 MHz, 230 mA,
    # DCR 1.9 ohm (ES listing); Q at f0 ASSUMED 25. The 470 nH LQW18AN-class part assumed in P0.1 is not at ES.
    "L_rfc_H": 560e-9,
    "rfc_Q": 25.0,
    "rfc_srf_Hz": 270e6,
    "rfc_dcr_ohm": 1.9,
    "rfc_rating_A": 0.230,
    "R_rfc_series_ohm": 10.0,   # series damping resistor at the RFC cold end (LF stability)
}
DESIGN_P01 = dict(DESIGN, L_rfc_H=470e-9, rfc_Q=30.0, rfc_srf_Hz=600e6, rfc_dcr_ohm=0.0)   # superseded choke

# ES-stocked parts of the PA stage (bom/es_stock_check_2026-12-16.md (S) / listing pages fetched 2026-12-16 (F))
ES_PARTS_PA = [
    # refdes, qty, function, value, MPN (Mfr), ES P/N, stock, evidence
    ("Q_PA", 1, "RF NPN", "2SC3355", "2SC3355G-AL3-R (UTC)", "0282-0120-4", 12558, "es_availability"),
    ("L_PA", 1, "collector RFC", "560 nH", "LQW2BASR56J00L (Murata)", "0160-0958-7", 3601, "S"),
    ("R_PA1", 1, "base divider top", "680 ohm 1 % 0603", "0603WAF6800T5E (Royalohm)", "0150-3281-2", 32465, "F"),
    ("R_PA2", 1, "base divider bottom", "1.0 k 1 % 0603", "0603WAF1001T5E (Royalohm)", "0150-2454-3", 238100, "S"),
    ("R_PAE1", 1, "unbypassed emitter", "12 ohm 1 % 0603", "0603WAF120JT5E (Royalohm)", "0150-3869-6", 5070, "F"),
    ("R_PAE2", 1, "bypassed emitter", "22 ohm 1 % 0603", "0603WAF220JT5E (Royalohm)", "0150-3053-6", 15412, "S"),
    ("R_PAF1", 1, "feedback part 1 (Rf = 150 + 10)", "150 ohm 1 % 0603", "0603WAF1500T5E (Royalohm)", "0150-3209-4", 13999, "S"),
    ("R_PAF2, R_PASTAB, R_PADAMP", 3, "feedback part 2; base stabiliser; RFC damping", "10 ohm 1 % 0603",
     "0603WAF100JT5E (Royalohm)", "0150-2826-7", 28739, "F"),
    ("C_PAIN, C_PAOUT, C_PAF", 3, "DC blocks / feedback C", "1 nF C0G 0805", "0805N102J500CT (Walsin)", "0328-0182-8", 34963, "S"),
    ("C_PAE", 1, "emitter bypass", "10 nF X7R 0603", "CL10B103KB8NNNC (Samsung)", "0082-0223-8", 142262, "S"),
    ("C_PAD1", 1, "RF decoupling", "100 pF C0G 0603", "0603N101J500CT (Walsin)", "0328-0164-6", 16401, "F"),
    ("C_PAD2", 1, "decoupling", "100 nF X7R 0603", "0603B104K500CT (Walsin)", "0328-0024-9", 28444, "F"),
    ("C_PAD3", 1, "bulk decoupling (10 uF not in stock: CL21A106KAYNNNE 0 pcs)", "1 uF X7R 0805",
     "CL21B105KBFNNNE (Samsung)", "0082-0165-2", 39782, "S"),
]


def rfc_check(d: dict | None = None, ic_A: float | None = None) -> dict:
    """Collector choke: SRF margin, impedance at f0 / harmonics, current margin."""
    d = DESIGN if d is None else d
    lr = d["L_rfc_H"]
    cp = 1 / ((2 * np.pi * d["rfc_srf_Hz"]) ** 2 * lr)
    rq = 2 * np.pi * F0 * lr / d["rfc_Q"]
    z = {f"{k}f0": complex(1 / (1 / (rq + 2j * np.pi * k * F0 * lr) + 2j * np.pi * k * F0 * cp)) for k in (1, 2, 3)}
    out = {"L_H": lr, "SRF_Hz": d["rfc_srf_Hz"], "f0_over_SRF": F0 / d["rfc_srf_Hz"],
           "|Z|_ohm": {k: abs(v) for k, v in z.items()}, "R_par_equiv_ohm_f0": 1 / (1 / z["1f0"]).real,
           "Z_vs_RL_eff_ratio_f0": abs(z["1f0"]) / 34.0}
    if ic_A is not None and "rfc_rating_A" in d:
        out.update({"I_dc_A": ic_A, "rating_A": d["rfc_rating_A"], "current_margin_x": d["rfc_rating_A"] / ic_A})
    return out

# Level-plan inputs. Losses are the ASSUMED allowances of design_parameters.json except the
# switch loss, which comes from rf_switch.py (CALCULATED, nominal 1N4148W model) when available.
LEVEL_ASSUMED = {
    "adf4351_setting_dBm": 5.0,           # PROPOSED: maximum programmable setting (fault-proof)
    "adf4351_tol_dB": P("rf_chain_assumptions", "adf4351_output_tolerance_dB"),
    "bpf_il_dB": P("rf_chain_assumptions", "bpf_il_dB"),
    "interconnect_il_dB": P("rf_chain_assumptions", "interconnect_il_dB"),
    "lpf_il_dB": P("rf_chain_assumptions", "lpf_il_dB"),
    "passive_loss_tol_dB": 1.0,           # same +/-1 dB as rf_level_plan.py
    "pad_resistor_tol_dB": 0.3,           # ASSUMED (1 % resistors + layout)
    "pa_gain_tol_dB": 1.0,                # ASSUMED for resistor-defined feedback gain (checked vs corners)
    "meas_uncertainty_dB": 1.0,           # ASSUMED power-meter/attenuator uncertainty U (R-06 criterion P+U<=10)
    # residual terms after select-on-test calibration at room temperature (ASSUMED)
    "cal_src_temp_drift_dB": 1.5,
    "cal_pa_gain_drift_dB": 0.5,
    "cal_passive_drift_dB": 0.2,
    "cal_pad_step_dB": 0.5,               # half of a 1 dB pad step
}


# --------------------------------------------------------------------------- 1. necessity
def necessity() -> dict:
    a = "rf_chain_assumptions"
    loss = rlp.chain_loss_dB()
    lim = P("carrier", "max_antenna_port_power_dBm")
    out = {}
    for tgt in (P(a, "antenna_port_target_dBm"), 3.0):
        r = rlp.level_plan(5.0, P(a, "adf4351_output_tolerance_dB"), loss, 1.0, tgt, lim)
        out[f"target {tgt:+.0f} dBm, ADF4351 +5 dBm"] = {
            "net_gain_needed_dB": r["net_gain_needed_for_target_dB"],
            "no_PA_nominal_dBm": r["antenna_port_no_PA_nominal_dBm"],
            "no_PA_worst_max_dBm": r["antenna_port_no_PA_max_dBm"],
            "worst_case_within_limit": r["worst_case_within_limit"],
        }
    return out


# --------------------------------------------------------------------------- 2. level scheme
def pi_pad(att_dB: float, z0: float = Z0) -> tuple[float, float]:
    """Matched pi attenuator: (R_shunt, R_series) in ohm."""
    if att_dB <= 0:
        raise ValueError("attenuation must be > 0 dB")
    k = 10 ** (att_dB / 20)
    return z0 * (k + 1) / (k - 1), z0 * (k * k - 1) / (2 * k)


def max_nominal_setpoint(limit_dBm: float, upper_tolerances_dB: list[float], u_meas_dB: float) -> float:
    """Highest nominal antenna-port setpoint whose arithmetic worst case + U stays <= limit."""
    if any(t < 0 for t in upper_tolerances_dB) or u_meas_dB < 0:
        raise ValueError("tolerances must be >= 0")
    return limit_dBm - u_meas_dB - sum(upper_tolerances_dB)


def level_scheme(switch_il_dB: float, pa_gain_dB: float, setpoint_dBm: float = 3.0,
                 L: dict | None = None) -> dict:
    """Chain: ADF4351(+5) -> BPF -> interconnect -> trim pad -> RF switch -> PA -> LPF -> J_ANT."""
    L = dict(LEVEL_ASSUMED if L is None else L)
    lim = P("carrier", "max_antenna_port_power_dBm")
    src = L["adf4351_setting_dBm"]
    fixed_loss = L["bpf_il_dB"] + L["interconnect_il_dB"] + switch_il_dB + L["lpf_il_dB"]
    pad = src - fixed_loss + pa_gain_dB - setpoint_dBm          # pad needed for the setpoint
    if pad < 0:
        raise ValueError("PA gain too low for the requested setpoint")
    up = [L["adf4351_tol_dB"], L["passive_loss_tol_dB"], L["pa_gain_tol_dB"], L["pad_resistor_tol_dB"]]
    worst_max = setpoint_dBm + sum(up)
    worst_min = setpoint_dBm - sum(up)
    cal = [L["cal_src_temp_drift_dB"], L["cal_pa_gain_drift_dB"], L["cal_passive_drift_dB"],
           L["pad_resistor_tol_dB"], L["cal_pad_step_dB"], L["meas_uncertainty_dB"]]
    return {
        "chain": "ADF4351 -> BPF -> interconnect -> select-on-test pi pad -> RF switch -> PA -> LPF -> J_ANT",
        "adf4351_setting_dBm": src,
        "why_max_setting": ("+5 dBm is the highest programmable ADF4351 level, so no firmware/register fault "
                            "can raise the source above the value the stack-up already assumes."),
        "setpoint_dBm": setpoint_dBm,
        "fixed_losses_dB": fixed_loss,
        "pa_gain_nominal_dB": pa_gain_dB,
        "pad_nominal_dB": pad,
        "pad_pi_values_ohm": dict(zip(("R_shunt", "R_series"), pi_pad(max(pad, 0.5)))),
        "level_at_switch_input_dBm": src - L["bpf_il_dB"] - L["interconnect_il_dB"] - pad,
        "level_at_pa_output_dBm": setpoint_dBm + L["lpf_il_dB"],
        "upper_tolerances_dB": dict(zip(("adf4351", "passive_losses", "pa_gain", "pad"), up)),
        "worst_case_max_dBm_arithmetic": worst_max,
        "worst_case_max_plus_U_dBm": worst_max + L["meas_uncertainty_dB"],
        "worst_case_min_dBm": worst_min,
        "within_limit": worst_max + L["meas_uncertainty_dB"] <= lim,
        "max_allowed_setpoint_uncalibrated_dBm": max_nominal_setpoint(lim, up, L["meas_uncertainty_dB"]),
        "max_allowed_setpoint_after_select_on_test_dBm": max_nominal_setpoint(lim, cal, L["meas_uncertainty_dB"]),
        "no_PA_alternative": {
            "nominal_dBm": src - fixed_loss,
            "worst_max_dBm": src - fixed_loss + L["adf4351_tol_dB"] + L["passive_loss_tol_dB"],
        },
    }


# --------------------------------------------------------------------------- 3. bias / thermal
def bias_point(beta: float, vbe: float, d: dict = DESIGN) -> dict:
    vth = d["Vcc_V"] * d["R2_ohm"] / (d["R1_ohm"] + d["R2_ohm"])
    rth = d["R1_ohm"] * d["R2_ohm"] / (d["R1_ohm"] + d["R2_ohm"])
    re = d["RE1_ohm"] + d["RE2_ohm"]
    ib = (vth - vbe) / (rth + (beta + 1) * re)
    if ib <= 0:
        raise ValueError("transistor cut off")
    ic = beta * ib
    ve = (beta + 1) * ib * re
    vce = d["Vcc_V"] - (d["R_rfc_series_ohm"] + d.get("rfc_dcr_ohm", 0.0)) * ic - ve
    return {"Ic_A": ic, "Ib_A": ib, "VE_V": ve, "VB_V": ve + vbe, "Vce_V": vce,
            "P_transistor_W": vce * ic, "I_divider_A": d["Vcc_V"] / (d["R1_ohm"] + d["R2_ohm"]),
            "saturated": vce < 0.5}


def bias_spread(d: dict = DESIGN) -> dict:
    pts = [bias_point(b, v, d) for b in DEVICE_ASSUMED["beta"]["range"] + (dev("beta"),)
           for v in DEVICE_ASSUMED["VBE_V"]["range"] + (dev("VBE_V"),)]
    ics = [p["Ic_A"] for p in pts]
    pmax = max(p["P_transistor_W"] for p in pts)
    ta = 50.0  # ASSUMED maximum ambient (lab bench / enclosure)
    th = DEVICE_ASSUMED["theta_JA_C_per_W"]["range"][1]
    return {"nominal": bias_point(dev("beta"), dev("VBE_V"), d),
            "Ic_min_A": min(ics), "Ic_max_A": max(ics),
            "P_transistor_max_W": pmax,
            "Ta_max_C_ASSUMED": ta,
            "Tj_worst_C": ta + pmax * th,
            "Tj_nominal_25C": 25.0 + bias_point(dev("beta"), dev("VBE_V"), d)["P_transistor_W"] * dev("theta_JA_C_per_W"),
            "PC_margin_vs_lowest_assumed_rating": dev("PC_max_W", "min") - pmax}


# --------------------------------------------------------------------------- 4. conceptual S-parameters
def _stamp(Y, i, j, y):
    """Admittance y between nodes i and j (-1 = ground)."""
    if i >= 0:
        Y[:, i, i] += y
    if j >= 0:
        Y[:, j, j] += y
    if i >= 0 and j >= 0:
        Y[:, i, j] -= y
        Y[:, j, i] -= y


def amp_sparams(f: np.ndarray, ic: float, dv: dict | None = None, d: dict | None = None,
                topology: str = "feedback") -> np.ndarray:
    """CONCEPTUAL 2-port S-parameters (z0 = 50) of a 2SC3355 stage from a hybrid-pi model.

    topology 'feedback': proposed stage (Rstab, base divider, RE1 unbypassed, RE2//CE, Rf+Cf,
    RFC + series damping R, DC blocks).  'bare': same bias network but RE fully bypassed,
    no Rf, no Rstab (to show why stabilisation is needed).
    Nodes: 0 in, 1 out, 2 bx, 3 b, 4 bi, 5 ei, 6 e, 7 x, 8 c."""
    dv = {k: v["nominal"] for k, v in DEVICE_ASSUMED.items()} | (dv or {})
    d = dict(DESIGN) | (d or {})
    w = 2 * np.pi * np.asarray(f, float)
    jw = 1j * w
    n = len(w)
    Y = np.zeros((n, 9, 9), complex)
    gm = max(ic, 1e-12) / VT
    rpi = dv["beta"] / gm
    cpi = max(gm / (2 * np.pi * dv["fT_Hz"]) - dv["Cmu_F"], 0.05e-12)
    ro = dv["VA_V"] / max(ic, 1e-12)
    zc = lambda C: 1 / (jw * C) + jw * d["C_esl_H"]
    _stamp(Y, 0, 2, 1 / zc(d["Cin_F"]))
    bare = topology == "bare"
    _stamp(Y, 2, 3, 1 / (1e-3 if bare else d["Rstab_ohm"]))
    rth = d["R1_ohm"] * d["R2_ohm"] / (d["R1_ohm"] + d["R2_ohm"])
    _stamp(Y, 3, -1, 1 / rth)
    _stamp(Y, 3, 4, 1 / (dv["rb_ohm"] + jw * dv["Lb_H"]))
    _stamp(Y, 4, 5, 1 / rpi + jw * cpi)
    _stamp(Y, 4, 8, jw * dv["Cmu_F"])
    _stamp(Y, 8, 5, 1 / ro)
    Y[:, 8, 4] += gm
    Y[:, 8, 5] -= gm
    Y[:, 5, 4] -= gm
    Y[:, 5, 5] += gm
    _stamp(Y, 5, 6, 1 / (0.2 + jw * dv["Le_H"]))
    _stamp(Y, 6, 7, 1 / (1e-3 if bare else d["RE1_ohm"]))
    _stamp(Y, 7, -1, 1 / d["RE2_ohm"] + 1 / zc(d["CE_F"]))
    if not bare:
        _stamp(Y, 8, 2, 1 / (d["Rf_ohm"] + zc(d["Cf_F"])))
    lr = d["L_rfc_H"]
    cp = 1 / ((2 * np.pi * d["rfc_srf_Hz"]) ** 2 * lr)
    rq = 2 * np.pi * F0 * lr / d["rfc_Q"]
    z_rfc = 1 / (1 / (rq + jw * lr) + jw * cp) + d["R_rfc_series_ohm"]   # cold end bypassed to ground
    _stamp(Y, 8, -1, 1 / z_rfc)
    _stamp(Y, 8, 1, 1 / zc(d["Cout_F"]))
    ext, inn = [0, 1], list(range(2, 9))
    Yee = Y[:, ext][:, :, ext]
    Yei = Y[:, ext][:, :, inn]
    Yie = Y[:, inn][:, :, ext]
    Yii = Y[:, inn][:, :, inn]
    Y2 = Yee - Yei @ np.linalg.solve(Yii, Yie)
    return rf.network.y2s(Y2, Z0)


def stability(s: np.ndarray) -> dict:
    s11, s12, s21, s22 = s[:, 0, 0], s[:, 0, 1], s[:, 1, 0], s[:, 1, 1]
    delta = s11 * s22 - s12 * s21
    k = (1 - abs(s11) ** 2 - abs(s22) ** 2 + abs(delta) ** 2) / (2 * abs(s12 * s21))
    mu = (1 - abs(s11) ** 2) / (abs(s22 - delta * np.conj(s11)) + abs(s12 * s21))
    mu2 = (1 - abs(s22) ** 2) / (abs(s11 - delta * np.conj(s22)) + abs(s12 * s21))
    return {"K": k, "delta": abs(delta), "mu": mu, "mu_prime": mu2}


def corner_sets():
    keys = ["beta", "fT_Hz", "Cmu_F", "Le_H", "rb_ohm"]
    for combo in itertools.product(*[DEVICE_ASSUMED[k]["range"] for k in keys]):
        yield dict(zip(keys, combo))


def stability_study(f: np.ndarray, ics: tuple[float, ...], variants: dict | None = None) -> dict:
    """Minimum K / mu over all ASSUMED device corners and bias extremes for each variant."""
    variants = variants or {"bare": ("bare", {}), "feedback": ("feedback", {})}
    res = {}
    for name, (topo, dover) in variants.items():
        kmin, mumin, worst, g0, mu10 = np.inf, np.inf, None, [], np.inf
        band = f >= 10e6
        for ic in ics:
            for c in corner_sets():
                s = amp_sparams(f, ic, c, d=dover, topology=topo)
                st = stability(s)
                i = int(np.argmin(st["mu"]))
                if st["mu"][i] < mumin:
                    mumin, worst = float(st["mu"][i]), {"f_Hz": float(f[i]), "Ic_A": ic,
                                                         **{k: float(v) for k, v in c.items()}}
                kmin = min(kmin, float(np.min(st["K"])))
                mu10 = min(mu10, float(np.min(st["mu"][band])))
                s0 = amp_sparams(np.array([F0]), ic, c, d=dover, topology=topo)
                g0.append(20 * np.log10(abs(s0[0, 1, 0])))
        res[name] = {"K_min": kmin, "mu_min": mumin, "mu_min_10MHz_3GHz": mu10, "worst_corner": worst,
                     "unconditionally_stable_all_corners": mumin > 1.0,
                     "S21_at_f0_dB_range": (min(g0), max(g0))}
    return res


# --------------------------------------------------------------------------- 5. compression / harmonics
def class_a_limits(ic: float, vce: float, rf_ohm: float, gain_v: float, vsat: float) -> dict:
    """Linear (onset-of-clipping) output into 50 ohm: min(current-limited, voltage-limited)."""
    rf_eff = rf_ohm / (1 + 1 / gain_v)
    rl_eff = 1 / (1 / Z0 + 1 / rf_eff)
    v_i = ic * rl_eff
    v_v = vce - vsat
    vpk = min(v_i, v_v)
    p = vpk ** 2 / (2 * Z0)
    return {"RL_eff_ohm": rl_eff, "Vpk_current_limit_V": v_i, "Vpk_voltage_limit_V": v_v,
            "P_clip_onset_dBm": 10 * np.log10(p / 1e-3),
            "limited_by": "current" if v_i < v_v else "voltage"}


def quasi_static_harmonics(ic_q: float, ic1_target: float, re_ohm: float, n_h: int = 5) -> dict:
    """Degenerated exponential junction: v_in = VT ln(ic/Is) + ic*RE (alpha=1, no reactances).
    Drive amplitude found so the fundamental collector current equals ic1_target. CONCEPTUAL."""
    N = 1024
    th = 2 * np.pi * np.arange(N) / N
    vbe_q = VT * np.log(ic_q / 1e-14)
    v0 = vbe_q + ic_q * re_ohm

    def ic_of(vin):
        # solve VT ln(i/Is) + i*RE = vin  ->  i = (VT/RE) W(Is RE/VT exp(vin/VT))
        from scipy.special import wrightomega
        return (VT / re_ohm) * np.real(wrightomega(np.log(1e-14 * re_ohm / VT) + vin / VT))

    lo, hi = 0.0, 5.0
    for _ in range(80):
        a = 0.5 * (lo + hi)
        i = ic_of(v0 + a * np.sin(th))
        c = np.fft.rfft(i) / N * 2
        if abs(c[1]) < ic1_target:
            lo = a
        else:
            hi = a
    i = ic_of(v0 + a * np.sin(th))
    c = np.fft.rfft(i) / N * 2
    return {f"H{k}_dBc": float(20 * np.log10(abs(c[k]) / abs(c[1]) + 1e-15)) for k in range(2, n_h + 1)} | {
        "drive_Vpk": a, "Ic_avg_A": float(np.mean(i))}


# --------------------------------------------------------------------------- main
def main(make_plot: bool = True) -> dict:
    out_dir = ensure_output_dir()
    f = np.logspace(5, np.log10(3e9), 450)
    bs = bias_spread()
    ic_nom = bs["nominal"]["Ic_A"]
    ics = (bs["Ic_min_A"], bs["Ic_max_A"])
    s_nom = amp_sparams(f, ic_nom)
    st_nom = stability(s_nom)
    i0 = int(np.argmin(abs(f - F0)))
    s0 = amp_sparams(np.array([F0]), ic_nom)[0]
    g_nom = 20 * np.log10(abs(s0[1, 0]))
    stab = stability_study(f, ics, {
        "bare": ("bare", {}),
        "feedback, no Rstab, no RFC damping R": ("feedback", {"Rstab_ohm": 1e-3, "R_rfc_series_ohm": 0.0}),
        "feedback, no Rstab": ("feedback", {"Rstab_ohm": 1e-3}),
        "feedback": ("feedback", {})})
    g_lo, g_hi = stab["feedback"]["S21_at_f0_dB_range"]
    gain_tol_computed = max(g_hi - g_nom, g_nom - g_lo)

    # switch insertion loss from rf_switch (imported lazily: rf_switch imports this module)
    try:
        import rf_switch
        sw_il = rf_switch.proposed_switch_metrics()["IL_on_dB_nominal"]
        sw_src = "rf_switch.py CALCULATED (nominal 1N4148W model)"
    except Exception:  # pragma: no cover - fall back to the shared allowance
        sw_il, sw_src = P("rf_chain_assumptions", "switch_il_dB"), "design_parameters.json ASSUMED"
    L = dict(LEVEL_ASSUMED)
    L["pa_gain_tol_dB"] = max(L["pa_gain_tol_dB"], math.ceil(gain_tol_computed * 10) / 10)
    scheme = level_scheme(sw_il, g_nom, 3.0, L)

    av = 10 ** (g_nom / 20) * 1.0          # |collector/base| voltage gain ~ |S21| for the matched stage
    lim = {lbl: class_a_limits(ic, bias_point(b, v)["Vce_V"], DESIGN["Rf_ohm"], av, dev("Vce_sat_rf_V", "max"))
           for lbl, ic, b, v in (("nominal", ic_nom, dev("beta"), dev("VBE_V")),
                                 ("Ic_min", bs["Ic_min_A"], 50.0, 0.80))}
    p_pa_out = scheme["level_at_pa_output_dBm"]
    p_pa_max = p_pa_out + sum(scheme["upper_tolerances_dB"].values())
    vpk_nom = math.sqrt(2 * Z0 * 1e-3 * 10 ** (p_pa_out / 10))
    ic1 = vpk_nom / lim["nominal"]["RL_eff_ohm"]
    harm = {"nominal": quasi_static_harmonics(ic_nom, ic1, DESIGN["RE1_ohm"] + 0.5),
            "worst (Ic_min, PA out +max tol)": quasi_static_harmonics(
                bs["Ic_min_A"], math.sqrt(2 * Z0 * 1e-3 * 10 ** (p_pa_max / 10)) / lim["Ic_min"]["RL_eff_ohm"],
                DESIGN["RE1_ohm"] + 0.5)}
    tgt = P("carrier", "spurious_design_target_dBc")
    harm_req = {k: {h: max(0.0, v - tgt) for h, v in r.items() if h.startswith("H")} for k, r in harm.items()}

    ntw = rf.Network(frequency=rf.Frequency.from_f(f, unit="Hz"), s=s_nom, z0=Z0,
                     name="pa_feedback_conceptual")
    ntw.write_touchstone("pa_feedback_conceptual", dir=str(out_dir))
    k_skrf = np.asarray(ntw.stability).ravel()

    result = {
        "status": ("CALCULATED - conceptual hybrid-pi model with ASSUMED 2SC3355 parameters; "
                   "NOT SIMULATED, NOT MEASURED; no vendor S2P/nonlinear model available"),
        "parameter_revision": revision(),
        "device": "2SC3355G-AL3-R (UTC), ES 028201204 - datasheet downloaded but NOT read (no PDF tool)",
        "device_assumptions": {k: {"nominal": v["nominal"], "range": v["range"], "status": v["status"]}
                               for k, v in DEVICE_ASSUMED.items()},
        "design_PROPOSED": DESIGN,
        "necessity": necessity(),
        "bias": bs,
        "small_signal_at_f0_nominal": {
            "S21_dB": g_nom, "S11_dB": float(20 * np.log10(abs(s0[0, 0]))),
            "S22_dB": float(20 * np.log10(abs(s0[1, 1]))), "S12_dB": float(20 * np.log10(abs(s0[0, 1]))),
            "K": float(st_nom["K"][i0]), "mu": float(st_nom["mu"][i0])},
        "stability_1MHz_3GHz": stab,
        "K_crosscheck_skrf_max_abs_diff": float(np.max(abs(k_skrf - st_nom["K"]))),
        "gain_tolerance_computed_dB": gain_tol_computed,
        "switch_il_used_dB": sw_il, "switch_il_source": sw_src,
        "level_scheme": scheme,
        "compression": {"class_A_limits": lim, "pa_output_nominal_dBm": p_pa_out,
                        "pa_output_worst_dBm": p_pa_max,
                        "backoff_nominal_dB": lim["nominal"]["P_clip_onset_dBm"] - p_pa_out,
                        "backoff_worst_dB": lim["Ic_min"]["P_clip_onset_dBm"] - p_pa_max},
        "harmonics_quasi_static_CONCEPTUAL": harm,
        "lpf_rejection_needed_for_-46dBc_dB": harm_req,
        "rfc_check": rfc_check(DESIGN, bs["Ic_max_A"]),
        "P01_470nH_comparison": {
            "S21_dB": float(20 * np.log10(abs(amp_sparams(np.array([F0]), ic_nom, d=DESIGN_P01)[0, 1, 0]))),
            "S11_dB": float(20 * np.log10(abs(amp_sparams(np.array([F0]), ic_nom, d=DESIGN_P01)[0, 0, 0]))),
            "S22_dB": float(20 * np.log10(abs(amp_sparams(np.array([F0]), ic_nom, d=DESIGN_P01)[0, 1, 1]))),
            "stability": stability_study(f, ics, {"feedback": ("feedback", DESIGN_P01)})["feedback"]},
        "es_parts": ES_PARTS_PA,
    }
    (out_dir / "pa_study.json").write_text(json.dumps(result, indent=2, default=float), encoding="utf-8")

    if make_plot:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(2, 1, figsize=(8, 7), sharex=True)
        for topo, ls in (("bare", "--"), ("feedback", "-")):
            st = stability(amp_sparams(f, ic_nom, topology=topo))
            ax[0].semilogx(f / 1e6, st["mu"], ls, label=f"mu, {topo}")
            ax[0].semilogx(f / 1e6, st["K"], ls, lw=0.8, label=f"K, {topo}")
            s = amp_sparams(f, ic_nom, topology=topo)
            ax[1].semilogx(f / 1e6, 20 * np.log10(abs(s[:, 1, 0])), ls, label=f"S21 {topo}")
            if topo == "feedback":
                ax[1].semilogx(f / 1e6, 20 * np.log10(abs(s[:, 0, 0])), ls, lw=0.8, label="S11 feedback")
                ax[1].semilogx(f / 1e6, 20 * np.log10(abs(s[:, 1, 1])), ls, lw=0.8, label="S22 feedback")
        ax[0].axhline(1, color="r", lw=0.8)
        ax[0].set_ylim(0, 5); ax[0].set_ylabel("K, mu"); ax[0].legend(fontsize=7); ax[0].grid(alpha=0.3)
        ax[0].set_title("CONCEPTUAL 2SC3355 stage (ASSUMED hybrid-pi), nominal corner - not a device model")
        for a_ in ax:
            a_.axvline(F0 / 1e6, color="k", lw=0.6, ls=":")
        ax[1].set_ylabel("dB"); ax[1].set_xlabel("MHz"); ax[1].legend(fontsize=7); ax[1].grid(alpha=0.3)
        fig.tight_layout(); fig.savefig(out_dir / "pa_stability.png", dpi=130); plt.close(fig)

    print(f"Bias: Ic nominal {ic_nom*1e3:.1f} mA (range {bs['Ic_min_A']*1e3:.1f}-{bs['Ic_max_A']*1e3:.1f}), "
          f"Pdiss max {bs['P_transistor_max_W']*1e3:.0f} mW, Tj worst {bs['Tj_worst_C']:.0f} C")
    print(f"S21 @ f0 {g_nom:.2f} dB (corners {g_lo:.2f}..{g_hi:.2f}); "
          f"S11 {result['small_signal_at_f0_nominal']['S11_dB']:.1f} dB, S22 {result['small_signal_at_f0_nominal']['S22_dB']:.1f} dB")
    for t, v in stab.items():
        print(f"{t:9s}: K_min {v['K_min']:.3f}  mu_min {v['mu_min']:.3f} (>=10 MHz {v['mu_min_10MHz_3GHz']:.3f})  worst {v['worst_corner']}")
    print(f"Level scheme: pad {scheme['pad_nominal_dB']:.2f} dB, worst max {scheme['worst_case_max_dBm_arithmetic']:.2f} dBm "
          f"(+U {scheme['worst_case_max_plus_U_dBm']:.2f}), max setpoint uncal {scheme['max_allowed_setpoint_uncalibrated_dBm']:.2f}, "
          f"after trim {scheme['max_allowed_setpoint_after_select_on_test_dBm']:.2f}")
    print(f"Back-off nominal {result['compression']['backoff_nominal_dB']:.1f} dB, worst {result['compression']['backoff_worst_dB']:.1f} dB")
    print("Harmonics:", {k: {h: round(x, 1) for h, x in v.items() if h.startswith('H')} for k, v in harm.items()})
    rc = result["rfc_check"]
    print(f"RFC 560 nH: f0/SRF {rc['f0_over_SRF']:.2f}, |Z| f0/2f0/3f0 "
          f"{rc['|Z|_ohm']['1f0']:.0f}/{rc['|Z|_ohm']['2f0']:.0f}/{rc['|Z|_ohm']['3f0']:.0f} ohm, current margin "
          f"{rc['current_margin_x']:.1f}x; P0.1 470 nH S21 {result['P01_470nH_comparison']['S21_dB']:.2f} dB")
    return result


if __name__ == "__main__":
    main()
