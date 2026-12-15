"""Half-wave dipole design for the student antenna (R-11, Master Brief 7.5 / V2.0.8).

STATUS OF ALL RESULTS: CALCULATED (analytical). No EM solver is installed, so nothing
here is SIMULATED and nothing here verifies R-11. R-11 is verified only by a MEASURED,
calibrated VNA SWR <= 2.0 at 146.850 MHz.

Model
-----
* Self impedance: induced-EMF (Carter) method, thin centre-fed dipole of total length L
  and conductor radius a with an assumed sinusoidal current distribution
  (Balanis, Antenna Theory, 3rd ed., eqs. 8.60a/8.61a), referred from the current
  maximum to the input terminals by 1/sin^2(kL/2). Si/Ci from scipy.special.sici.
  Known limits: the sinusoidal-current assumption ignores the feed-gap capacitance,
  the exact end (tip) capacitance and is only good for L/(2a) >~ 100. It predicts
  the well-known textbook values Z(lambda/2) ~ 73.1 + j42.5 ohm and resonance at
  ~0.47-0.49 lambda.
* Cross-check: ARRL rule of thumb L(ft) = 468 / f(MHz) (wire dipoles incl. end
  insulators) - a field rule, not a model.
* Ground: horizontal dipole at height h above a perfectly conducting plane, image
  theory: Z_in = Z_self - Z_mutual(side-by-side, d = 2h) (Balanis eq. 8.71). PEC is a
  bounding case; real soil produces a smaller effect.
* Directivity from the same sinusoidal current: D = eta (1 - cos(kL/2))^2 / (pi R_m).
* Conductor loss: R_loss (at input) = L R_s / (2 * 2 pi a) for a near-half-wave
  sinusoidal current; R_s = sqrt(pi f mu0 / sigma).

Run:  py calculations/dipole.py [--diameter-mm 2.0]
Outputs: calculations/output/dipole.json, calculations/output/dipole_swr.png
"""
from __future__ import annotations

import argparse
import json
import math

import numpy as np
from scipy.optimize import brentq
from scipy.special import sici

try:  # project parameter loader (optional so the module also imports standalone)
    from params import P, ensure_output_dir, revision
except Exception:  # pragma: no cover
    P = None
    ensure_output_dir = None
    revision = lambda: "unknown"  # noqa: E731

C0 = 299_792_458.0
MU0 = 4e-7 * math.pi
ETA0 = 376.730313668          # free-space wave impedance, ohm
EULER_GAMMA = 0.5772156649015329
SIGMA_CU = 5.8e7              # S/m, annealed copper (ASSUMED material)
Z0_REF = 50.0

F_TARGET_HZ = 146.850e6       # SPECIFIED (design_parameters.json carrier.f_carrier_Hz)
CANDIDATE_DIAMETERS_MM = (1.0, 1.6, 2.0, 3.0, 6.0)
SWEEP_HZ = np.linspace(140e6, 154e6, 1401)
FEED_GAP_M = 0.010            # PROPOSED feed gap (centre gap between arm ends)
START_LONG_M = 0.030          # PROPOSED: cut 3 cm (total) long, keep resonance inside 140-154 MHz


def _si(x):
    return sici(x)[0]


def _ci(x):
    return sici(x)[1]


# ---------------------------------------------------------------- impedance model
def carter_Z_max(L: float, a: float, f: float) -> complex:
    """Induced-EMF self impedance referred to the current MAXIMUM (Balanis 8.60a/8.61a)."""
    if L <= 0 or a <= 0 or f <= 0:
        raise ValueError("L, a, f must be positive")
    if a >= L / 20:
        raise ValueError("thin-wire model invalid: need L/(2a) >= 10")
    k = 2 * math.pi * f / C0
    kl = k * L
    R = ETA0 / (2 * math.pi) * (
        EULER_GAMMA + math.log(kl) - _ci(kl)
        + 0.5 * math.sin(kl) * (_si(2 * kl) - 2 * _si(kl))
        + 0.5 * math.cos(kl) * (EULER_GAMMA + math.log(kl / 2) + _ci(2 * kl) - 2 * _ci(kl)))
    X = ETA0 / (4 * math.pi) * (
        2 * _si(kl) + math.cos(kl) * (2 * _si(kl) - _si(2 * kl))
        - math.sin(kl) * (2 * _ci(kl) - _ci(2 * kl) - _ci(2 * k * a * a / L)))
    return complex(R, X)


def carter_Z(L: float, a: float, f: float) -> complex:
    """Input (feed-point) impedance, ohm. Valid near half-wave (sin(kL/2) far from 0)."""
    k = 2 * math.pi * f / C0
    return carter_Z_max(L, a, f) / math.sin(k * L / 2) ** 2


def mutual_Z_side_by_side(L: float, d: float, f: float) -> complex:
    """Mutual impedance of two parallel side-by-side dipoles (Balanis 8.71), ref. current max."""
    k = 2 * math.pi * f / C0
    u0 = k * d
    u1 = k * (math.sqrt(d * d + L * L) + L)
    u2 = k * (math.sqrt(d * d + L * L) - L)
    R = ETA0 / (4 * math.pi) * (2 * _ci(u0) - _ci(u1) - _ci(u2))
    X = -ETA0 / (4 * math.pi) * (2 * _si(u0) - _si(u1) - _si(u2))
    return complex(R, X)


def horizontal_over_pec_Z(L: float, a: float, f: float, h: float) -> complex:
    """Horizontal dipole at height h over PEC ground: Z = Z11 - Z12(2h), referred to input."""
    k = 2 * math.pi * f / C0
    zm = carter_Z_max(L, a, f) - mutual_Z_side_by_side(L, 2 * h, f)
    return zm / math.sin(k * L / 2) ** 2


# ---------------------------------------------------------------- network helpers
def gamma(z, z0: float = Z0_REF):
    return (np.asarray(z) - z0) / (np.asarray(z) + z0)


def swr_from_z(z, z0: float = Z0_REF):
    g = np.abs(gamma(z, z0))
    return (1 + g) / (1 - g)


def return_loss_dB(z, z0: float = Z0_REF):
    return -20 * np.log10(np.abs(gamma(z, z0)))


def mismatch_loss_dB(z, z0: float = Z0_REF):
    return -10 * np.log10(1 - np.abs(gamma(z, z0)) ** 2)


def swr_seen_through_cable(swr_load: float, cable_loss_dB: float) -> float:
    """A lossy cable makes the SWR look better at its input (|G_in| = |G_L| 10^(-2 IL/20))."""
    g = (swr_load - 1) / (swr_load + 1) * 10 ** (-2 * cable_loss_dB / 20)
    return (1 + g) / (1 - g)


# ---------------------------------------------------------------- design functions
def resonant_length(a: float, f: float = F_TARGET_HZ) -> float:
    """Total tip-to-tip length where X_in = 0 (first resonance)."""
    lam = C0 / f
    return brentq(lambda L: carter_Z(L, a, f).imag, 0.40 * lam, 0.50 * lam, xtol=1e-7)


def resonant_frequency(L: float, a: float, lo: float = 100e6, hi: float = 200e6) -> float:
    return brentq(lambda f: carter_Z(L, a, f).imag, lo, hi, xtol=1.0)


def min_swr_length(a: float, f: float = F_TARGET_HZ) -> float:
    lam = C0 / f
    Ls = np.linspace(0.44 * lam, 0.50 * lam, 3001)
    s = [float(swr_from_z(carter_Z(L, a, f))) for L in Ls]
    return float(Ls[int(np.argmin(s))])


def swr_sweep(L: float, a: float, freqs=SWEEP_HZ) -> np.ndarray:
    return np.array([float(swr_from_z(carter_Z(L, a, f))) for f in freqs])


def swr_bandwidth(freqs, swr, limit: float = 2.0):
    """(f_low, f_high, BW) of the contiguous region around the minimum with SWR <= limit.
    Returns None for an edge that lies outside the sweep."""
    freqs = np.asarray(freqs)
    swr = np.asarray(swr)
    i0 = int(np.argmin(swr))
    if swr[i0] > limit:
        return None, None, 0.0
    lo = hi = None
    for i in range(i0, 0, -1):
        if swr[i - 1] > limit:
            lo = np.interp(limit, [swr[i], swr[i - 1]], [freqs[i], freqs[i - 1]])
            break
    for i in range(i0, len(swr) - 1):
        if swr[i + 1] > limit:
            hi = np.interp(limit, [swr[i], swr[i + 1]], [freqs[i], freqs[i + 1]])
            break
    bw = (hi - lo) if (lo is not None and hi is not None) else None
    return lo, hi, bw


def length_window_for_swr(a: float, limit: float = 2.0, f: float = F_TARGET_HZ):
    """(L_min, L_max) total length giving SWR <= limit at f (free space)."""
    L0 = min_swr_length(a, f)
    g = lambda L: float(swr_from_z(carter_Z(L, a, f))) - limit  # noqa: E731
    return brentq(g, 0.85 * L0, L0), brentq(g, L0, 1.12 * L0)


def tuning_sensitivity_MHz_per_cm(L: float, a: float) -> float:
    """d f_res / d L_total in MHz per cm of TOTAL length (negative: longer -> lower)."""
    dL = 0.002
    f1 = resonant_frequency(L - dL, a)
    f2 = resonant_frequency(L + dL, a)
    return (f2 - f1) / 1e6 / (2 * dL * 100)


def directivity_dBi(L: float, a: float, f: float = F_TARGET_HZ) -> float:
    k = 2 * math.pi * f / C0
    rm = carter_Z_max(L, a, f).real
    d = ETA0 * (1 - math.cos(k * L / 2)) ** 2 / (math.pi * rm)
    return 10 * math.log10(d)


def conductor_loss_ohm(L: float, a: float, f: float = F_TARGET_HZ, sigma: float = SIGMA_CU) -> float:
    rs = math.sqrt(math.pi * f * MU0 / sigma)
    return L * rs / (2 * 2 * math.pi * a)


def l_network_match(z_load: complex, z0: float = Z0_REF, f: float = F_TARGET_HZ) -> dict:
    """Low-pass L-match for R_L > Z0 (shunt C across antenna, series L toward 50 ohm).
    Absorbs the load reactance into the shunt arm. Returns ideal component values."""
    yl = 1 / z_load
    gl = yl.real
    if gl >= 1 / z0:
        raise ValueError("this topology needs Re(Y_L) < 1/Z0")
    b_total = math.sqrt(gl / z0 - gl * gl)   # shunt susceptance so Re(1/Y) = z0
    b_add = b_total - yl.imag                 # capacitive susceptance to add
    z_after = 1 / complex(gl, b_total)
    x_series = -z_after.imag                  # series reactance to cancel
    w = 2 * math.pi * f
    q = math.sqrt(1 / (gl * z0) - 1)
    return {"topology": "shunt C at antenna terminals, series L to 50 ohm port",
            "shunt_C_pF": b_add / w * 1e12 if b_add > 0 else None,
            "shunt_L_nH_if_negative_B": (-1 / (w * b_add)) * 1e9 if b_add < 0 else None,
            "series_L_nH": x_series / w * 1e9 if x_series > 0 else None,
            "series_C_pF_if_negative_X": (-1 / (w * x_series)) * 1e12 if x_series < 0 else None,
            "loaded_Q": q}


def wheeler_coil_uH(diameter_m: float, turns: int, length_m: float) -> float:
    """Wheeler single-layer air-core inductance (inch form: r^2 N^2 / (9r + 10l))."""
    r_in = diameter_m / 2 / 0.0254
    l_in = length_m / 0.0254
    return r_in ** 2 * turns ** 2 / (9 * r_in + 10 * l_in)


def medhurst_self_C_pF(diameter_m: float, length_m: float) -> float:
    """Medhurst empirical self-capacitance of a single-layer solenoid (D in cm)."""
    x = length_m / diameter_m
    return (0.1126 * x + 0.08 + 0.27 / math.sqrt(x)) * diameter_m * 100


def coax_choke_table(former_d_m: float = 0.020, cable_od_m: float = 0.0025,
                     turns=range(3, 9), f: float = F_TARGET_HZ) -> list[dict]:
    """Close-wound coax choke: Wheeler L, Medhurst C, SRF and lossless |Z_cm| at f.
    Only an estimate - the coax-shield coil differs from a wire solenoid; MEASURE it."""
    rows = []
    w = 2 * math.pi * f
    for n in turns:
        dm = former_d_m + cable_od_m
        ln = n * cable_od_m
        L = wheeler_coil_uH(dm, n, ln) * 1e-6
        C = medhurst_self_C_pF(dm, ln) * 1e-12
        srf = 1 / (2 * math.pi * math.sqrt(L * C))
        z = w * L / (1 - w * w * L * C)
        rows.append({"turns": n, "L_uH": L * 1e6, "C_self_pF": C * 1e12, "SRF_MHz": srf / 1e6,
                     "Z_cm_ohm_at_f": z, "inductive_at_f": z > 0})
    return rows


def arrl_rule_length_m(f: float = F_TARGET_HZ) -> float:
    return 468.0 / (f / 1e6) * 0.3048


# ---------------------------------------------------------------- report generation
def design_case(d_mm: float, f: float = F_TARGET_HZ) -> dict:
    a = d_mm / 2000
    lam = C0 / f
    L_res = resonant_length(a, f)
    L_ms = min_swr_length(a, f)
    z = carter_Z(L_res, a, f)
    swr = swr_sweep(L_res, a)
    lo, hi, bw = swr_bandwidth(SWEEP_HZ, swr)
    r_loss = conductor_loss_ohm(L_res, a, f)
    eff = z.real / (z.real + r_loss)
    return {
        "diameter_mm": d_mm,
        "length_to_diameter": L_res / (2 * a),
        "resonant_length_total_m": L_res,
        "resonant_length_over_lambda": L_res / lam,
        "shortening_vs_half_wave_pct": 100 * (1 - L_res / (lam / 2)),
        "arm_length_each_m_with_feed_gap": (L_res - FEED_GAP_M) / 2,
        "min_swr_length_total_m": L_ms,
        "Z_in_at_resonance_ohm": [z.real, z.imag],
        "swr_at_146p85_unmatched": float(swr_from_z(z)),
        "return_loss_dB": float(return_loss_dB(z)),
        "mismatch_loss_dB": float(mismatch_loss_dB(z)),
        "swr2_band_MHz": [None if lo is None else lo / 1e6, None if hi is None else hi / 1e6],
        "swr2_bandwidth_MHz": None if bw is None else bw / 1e6,
        "swr2_bandwidth_note": None if bw is not None else "an SWR=2 edge lies outside 140-154 MHz",
        "tuning_MHz_per_cm_total_length": tuning_sensitivity_MHz_per_cm(L_res, a),
        "tuning_MHz_per_cm_trimmed_from_EACH_arm": 2 * tuning_sensitivity_MHz_per_cm(L_res, a),
        "directivity_dBi": directivity_dBi(L_res, a, f),
        "copper_loss_ohm": r_loss,
        "radiation_efficiency_copper": eff,
        "status": "CALCULATED",
    }


def ground_effect_table(d_mm: float, heights_m=(0.5, 1.0, 1.5, 2.0, 3.0, 5.0)) -> list[dict]:
    a = d_mm / 2000
    L = resonant_length(a)
    rows = []
    for h in heights_m:
        z = horizontal_over_pec_Z(L, a, F_TARGET_HZ, h)
        fr = brentq(lambda f: horizontal_over_pec_Z(L, a, f, h).imag, 120e6, 180e6, xtol=1.0)
        rows.append({"height_m": h, "height_over_lambda": h / (C0 / F_TARGET_HZ),
                     "Z_in_ohm": [z.real, z.imag], "swr": float(swr_from_z(z)),
                     "resonance_shift_MHz": (fr - F_TARGET_HZ) / 1e6,
                     "status": "CALCULATED (PEC bound, horizontal)"})
    return rows


def plot(cases, a_sel, L_sel, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    series = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
    ink, ink2, grid = "#191919", "#666666", "#e6e6e6"
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), dpi=130)
    fmhz = SWEEP_HZ / 1e6
    for ax in axes:
        ax.axhline(2.0, color=ink2, lw=1, ls="--")
        ax.axvline(F_TARGET_HZ / 1e6, color=ink2, lw=1, ls=":")
        ax.set_xlim(140, 154)
        ax.set_ylim(1.0, 4.0)
        ax.grid(color=grid, lw=0.8)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.set_xlabel("Frequency (MHz)", color=ink)
        ax.set_ylabel("SWR into 50 ohm", color=ink)
        ax.tick_params(colors=ink2)
        ax.text(140.2, 2.04, "R-11 limit SWR 2.0", color=ink2, fontsize=8)
    ax = axes[0]
    for c, col in zip(cases, series):
        a = c["diameter_mm"] / 2000
        ax.plot(fmhz, swr_sweep(c["resonant_length_total_m"], a), color=col, lw=2,
                label=f'{c["diameter_mm"]:g} mm, L={c["resonant_length_total_m"]*100:.1f} cm')
    ax.set_title("Each conductor cut to its X=0 length at 146.85 MHz", color=ink, fontsize=10)
    ax.legend(frameon=False, fontsize=8, loc="upper center")
    ax = axes[1]
    offsets = (0.03, 0.02, 0.01, 0.0, -0.01)
    for off, col in zip(offsets, series):
        ax.plot(fmhz, swr_sweep(L_sel + off, a_sel), color=col, lw=2,
                label=f"L = L_res {off*100:+.0f} cm ({(L_sel+off)*100:.1f} cm)")
    ax.set_title(f"Trim sequence, {a_sel*2000:g} mm wire (free space)", color=ink, fontsize=10)
    ax.legend(frameon=False, fontsize=8, loc="upper center")
    fig.suptitle("Half-wave dipole SWR - CALCULATED (Carter induced-EMF, free space; not simulated, not measured)",
                 color=ink, fontsize=10)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main(sel_d_mm: float = 2.0) -> dict:
    f = F_TARGET_HZ
    if P is not None:
        f_par = P("carrier", "f_carrier_Hz")
        if abs(f_par - f) > 1:
            raise ValueError("carrier frequency in design_parameters.json differs from 146.850 MHz")
    lam = C0 / f
    cases = [design_case(d) for d in CANDIDATE_DIAMETERS_MM]
    sel = design_case(sel_d_mm)
    a_sel = sel_d_mm / 2000
    L_res = sel["resonant_length_total_m"]
    L_start = L_res + START_LONG_M
    f_start = resonant_frequency(L_start, a_sel)
    z_half = carter_Z(lam / 2, 1e-6 * lam, f)
    z_sel = complex(*sel["Z_in_at_resonance_ohm"])
    match = l_network_match(z_sel)

    chokes = {f"former_{int(d*1000)}mm": coax_choke_table(d) for d in (0.020, 0.025)}
    feed_assumptions = {
        "RG-316_loss_dB_per_m_150MHz": {"value": 0.30, "status": "ASSUMED (typical datasheet order; verify)"},
        "RG-58_loss_dB_per_m_150MHz": {"value": 0.16, "status": "ASSUMED (typical datasheet order; verify)"},
        "SMA_pair_loss_dB": {"value": 0.05, "status": "ASSUMED"},
        "choke_loss_dB": {"value": 0.0, "status": "ASSUMED (coax choke: only the cable loss of its length)"},
    }
    feed_len_m = 1.0
    feed_loss = feed_len_m * 0.30 + 2 * 0.05
    gain_realized = (sel["directivity_dBi"] + 10 * math.log10(sel["radiation_efficiency_copper"])
                     - sel["mismatch_loss_dB"])

    out = {
        "_status": "CALCULATED - analytical model only; EM simulation BLOCKED (no solver); R-11 OPEN until MEASURED",
        "_revision_params": revision(),
        "frequency_Hz": f,
        "lambda_m": lam,
        "half_wave_m": lam / 2,
        "arrl_468_over_f_m": arrl_rule_length_m(f),
        "textbook_check_lambda_over_2_thin": {"Z_ohm": [z_half.real, z_half.imag],
                                               "expected": "73.1 + j42.5 ohm (Balanis)"},
        "candidates": cases,
        "selected": {
            **sel,
            "feed_gap_m": FEED_GAP_M,
            "start_long_total_m": START_LONG_M,
            "start_cut_total_m": L_start,
            "start_cut_arm_each_m": (L_start - FEED_GAP_M) / 2,
            "predicted_start_resonance_MHz": f_start / 1e6,
            "length_window_swr_le_2_total_m": list(length_window_for_swr(a_sel)),
            "realized_gain_dBi_free_space_copper_unmatched": gain_realized,
        },
        "optional_L_match_for_selected": {**match, "status": "PROPOSED (not required for SWR<=2)",
                                          "z_load_ohm": [z_sel.real, z_sel.imag]},
        "ground_effect_horizontal_PEC": ground_effect_table(sel_d_mm),
        "coax_choke_estimates_RG316": {
            "tables": chokes,
            "recommended": "5 turns RG-316 close-wound on 20 mm former (SRF ~200 MHz est., |Z_cm| ~1 kohm est.)",
            "status": "CALCULATED (Wheeler L + Medhurst C; coax-shield coil approximated as wire solenoid - "
                      "MEASURE SRF and CM impedance with VNA S21 before relying on it)"},
        "feed_assumptions": feed_assumptions,
        "tx_feed_loss_example_dB": {"value": feed_loss, "basis": "1.0 m RG-316 + 2 SMA mates",
                                    "status": "ASSUMED"},
        "cable_masking_example": {
            "true_swr": 2.0, "cable_loss_dB": 1.0,
            "swr_seen_at_uncalibrated_cable_input": swr_seen_through_cable(2.0, 1.0)},
    }
    outdir = ensure_output_dir()
    with (outdir / "dipole.json").open("w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    plot(cases, a_sel, L_res, outdir / "dipole_swr.png")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--diameter-mm", type=float, default=2.0)
    args = ap.parse_args()
    res = main(args.diameter_mm)
    s = res["selected"]
    print(f"lambda/2 = {res['half_wave_m']:.4f} m; ARRL 468/f = {res['arrl_468_over_f_m']:.4f} m")
    for c in res["candidates"]:
        print(f"d={c['diameter_mm']:4.1f} mm  L_res={c['resonant_length_total_m']*100:6.2f} cm "
              f"({c['resonant_length_over_lambda']:.4f} lam, -{c['shortening_vs_half_wave_pct']:.2f} %)  "
              f"Z={c['Z_in_at_resonance_ohm'][0]:.1f} ohm SWR={c['swr_at_146p85_unmatched']:.3f}  "
              f"BW2={c['swr2_bandwidth_MHz']}  {c['tuning_MHz_per_cm_total_length']:.3f} MHz/cm")
    print(f"start cut {s['start_cut_total_m']*100:.1f} cm total, arms {s['start_cut_arm_each_m']*100:.1f} cm, "
          f"f_res ~ {s['predicted_start_resonance_MHz']:.2f} MHz")
    print("SWR<=2 length window", s["length_window_swr_le_2_total_m"], "min-SWR L", s["min_swr_length_total_m"])
    print(json.dumps(res["optional_L_match_for_selected"], indent=1))
    for r in res["ground_effect_horizontal_PEC"]:
        print(r)
    for r in res["coax_choke_estimates_RG316"]["tables"]["former_20mm"]:
        print(r)
    print(res["cable_masking_example"])
    print("realized gain", s["realized_gain_dBi_free_space_copper_unmatched"])
