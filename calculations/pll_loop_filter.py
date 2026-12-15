"""3rd-order passive PLL loop filter - INDEPENDENT CROSS-CHECK ONLY.

STATUS: CALCULATED. This is NOT a fabrication basis. Master Brief s5.5 / V2.0.4 requires
the loop filter to be designed with ADIsimPLL (official ADI tool, not installed). These
values exist so that the ADIsimPLL result can later be checked independently, and to
expose sensitivities early. Kvco (40 MHz/V) and the code-7 charge-pump step are
excerpt-level / unconfirmed (research/source_register.md).

Topology (standard passive 3rd order, charge-pump output -> VTUNE):
    CPOUT ──┬───────────┬──────── R3 ──┬── VTUNE
            C1         R2              C3
            │          C2              │
           GND         GND            GND

Synthesis: D. Banerjee, "PLL Performance, Simulation and Design", 3rd-order passive
filter equations (gamma optimisation factor, T31 pole ratio). Verification: the open-loop
gain G(jw) = Icp * Kvco[Hz/V] * Z(jw) / (j w N) is evaluated numerically from the
component values (independent of the synthesis algebra) to recover crossover and phase
margin.

Run:  py calculations/pll_loop_filter.py
"""
from __future__ import annotations

import json
import math

import numpy as np
from scipy.optimize import brentq

from frequency_plan import plan
from params import P, ensure_output_dir, revision

E12 = [1.0, 1.2, 1.5, 1.8, 2.2, 2.7, 3.3, 3.9, 4.7, 5.6, 6.8, 8.2]
E24 = [1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0, 3.3, 3.6, 3.9, 4.3,
       4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1]


def snap(x: float, series: list[float]) -> float:
    if x <= 0:
        raise ValueError("component value must be positive")
    dec = 10 ** math.floor(math.log10(x))
    cands = [m * dec for m in series] + [10 * dec]
    return min(cands, key=lambda c: abs(math.log(c / x)))


def synthesize(fc_Hz: float, pm_deg: float, icp_A: float, kvco_HzV: float, N: float,
               t31: float = 0.4, gamma: float = 1.0) -> dict:
    """Banerjee 3rd-order passive synthesis. Returns C1,C2,C3 [F], R2,R3 [ohm]."""
    if not (0 < t31 < 1) or fc_Hz <= 0 or not (0 < pm_deg < 90):
        raise ValueError("invalid synthesis inputs")
    wc = 2 * math.pi * fc_Hz
    phi = math.radians(pm_deg)

    def f(t1):
        return (math.atan(gamma / (wc * t1 * (1 + t31))) - math.atan(wc * t1)
                - math.atan(wc * t1 * t31) - phi)

    t1 = brentq(f, 1e-12, 10 / wc)
    t3 = t1 * t31
    t2 = gamma / (wc ** 2 * (t1 + t3))
    k = icp_A * kvco_HzV
    a0 = k / (wc ** 2 * N) * math.sqrt((1 + (wc * t2) ** 2) / ((1 + (wc * t1) ** 2) * (1 + (wc * t3) ** 2)))
    a1 = a0 * (t1 + t3)
    a2 = a0 * t1 * t3
    c1 = a2 / t2 ** 2 * (1 + math.sqrt(1 + t2 / a2 * (t2 * a0 - a1)))
    c3 = (-t2 ** 2 * c1 ** 2 + t2 * a1 * c1 - a2 * a0) / (t2 ** 2 * c1 - a2)
    c2 = a0 - c1 - c3
    r2 = t2 / c2
    r3 = a2 / (c1 * c3 * t2)
    vals = dict(C1=c1, C2=c2, C3=c3, R2=r2, R3=r3)
    if any(v <= 0 for v in vals.values()):
        raise ValueError(f"non-physical component values {vals} - adjust T31/gamma")
    return vals | {"T1": t1, "T2": t2, "T3": t3}


def z_filter(w: np.ndarray, C1, C2, C3, R2, R3) -> np.ndarray:
    """Transimpedance V_tune / I_cp of the 3rd-order network."""
    s = 1j * w
    y = s * C1 + 1 / (R2 + 1 / (s * C2)) + 1 / (R3 + 1 / (s * C3))
    return (1 / y) * (1 / (1 + s * R3 * C3))


def open_loop(w, comp, icp_A, kvco_HzV, N):
    return icp_A * kvco_HzV * z_filter(w, comp["C1"], comp["C2"], comp["C3"], comp["R2"], comp["R3"]) / (1j * w * N)


def loop_metrics(comp, icp_A, kvco_HzV, N) -> dict:
    w = 2 * math.pi * np.logspace(2, 7.5, 20000)
    g = open_loop(w, comp, icp_A, kvco_HzV, N)
    mag = np.abs(g)
    i = int(np.argmax(mag < 1.0))
    if i == 0:
        raise ValueError("no unity-gain crossover found")
    # log-interpolate crossover
    x0, x1 = math.log(w[i - 1]), math.log(w[i])
    y0, y1 = math.log(mag[i - 1]), math.log(mag[i])
    wc = math.exp(x0 - y0 * (x1 - x0) / (y1 - y0))
    gc = open_loop(np.array([wc]), comp, icp_A, kvco_HzV, N)[0]
    pm = 180 + math.degrees(math.atan2(gc.imag, gc.real))
    cl = np.abs(g / (1 + g))
    j3 = int(np.argmax(cl < 1 / math.sqrt(2)))
    return {"crossover_Hz": wc / (2 * math.pi), "phase_margin_deg": pm,
            "closed_loop_3dB_Hz": float(w[j3] / (2 * math.pi)),
            "peaking_dB": float(20 * np.log10(cl.max()))}


def spur_attenuation_dB(comp, icp_A, kvco_HzV, N, offset_at_vco_Hz) -> float:
    """Open-loop |G| at an offset (dB). For offsets >> loop BW the closed-loop transfer of a
    disturbance injected at the PFD follows |G|; a lower value = more filtering. RELATIVE ONLY."""
    w = np.array([2 * math.pi * offset_at_vco_Hz])
    return float(20 * np.log10(np.abs(open_loop(w, comp, icp_A, kvco_HzV, N))[0]))


def monte_carlo(comp, icp_A, kvco_HzV, N, runs=2000, seed=20261215,
                tol_c=0.05, tol_r=0.01, tol_icp=0.10, tol_kvco=0.25) -> dict:
    """Uniform tolerances. Icp and Kvco spreads are ASSUMED (datasheet ranges not confirmed)."""
    rng = np.random.default_rng(seed)
    pms, fcs = [], []
    for _ in range(runs):
        c = {k: comp[k] * (1 + rng.uniform(-tol_c, tol_c)) for k in ("C1", "C2", "C3")}
        c |= {k: comp[k] * (1 + rng.uniform(-tol_r, tol_r)) for k in ("R2", "R3")}
        m = loop_metrics(c, icp_A * (1 + rng.uniform(-tol_icp, tol_icp)),
                         kvco_HzV * (1 + rng.uniform(-tol_kvco, tol_kvco)), N)
        pms.append(m["phase_margin_deg"])
        fcs.append(m["crossover_Hz"])
    pms, fcs = np.array(pms), np.array(fcs)
    return {"runs": runs, "seed": seed,
            "tolerances": {"C": tol_c, "R": tol_r, "Icp_ASSUMED": tol_icp, "Kvco_ASSUMED": tol_kvco},
            "pm_min_deg": float(pms.min()), "pm_p1_deg": float(np.percentile(pms, 1)),
            "pm_mean_deg": float(pms.mean()),
            "fc_min_Hz": float(fcs.min()), "fc_max_Hz": float(fcs.max()),
            "yield_pm_ge_50deg": float((pms >= 50).mean())}


def main() -> dict:
    fp = plan(P("carrier", "f_carrier_Hz"), P("synthesizer", "f_ref_Hz"),
              r_counter=P("synthesizer", "r_counter"), output_divider=P("synthesizer", "output_divider"),
              mod=P("synthesizer", "mod"))
    icp = P("synthesizer", "charge_pump_current_mA") * 1e-3
    kvco = P("synthesizer", "kvco_MHz_per_V") * 1e6
    fc, pm = P("synthesizer", "loop_bandwidth_Hz"), P("synthesizer", "phase_margin_deg")
    ideal = synthesize(fc, pm, icp, kvco, fp.N)
    snapped = {"C1": snap(ideal["C1"], E12), "C2": snap(ideal["C2"], E12), "C3": snap(ideal["C3"], E12),
               "R2": snap(ideal["R2"], E24), "R3": snap(ideal["R3"], E24)}
    m_ideal = loop_metrics(ideal, icp, kvco, fp.N)
    m_snap = loop_metrics(snapped, icp, kvco, fp.N)
    offs = {"fractional_channel_800kHz_at_VCO": fp.f_pfd_Hz / fp.MOD,
            "integer_boundary_2.4MHz_at_VCO": abs(fp.f_vco_Hz - round(fp.f_vco_Hz / fp.f_pfd_Hz) * fp.f_pfd_Hz),
            "reference_16MHz": fp.f_pfd_Hz}
    spur = {k: spur_attenuation_dB(snapped, icp, kvco, fp.N, v) for k, v in offs.items()}
    mc = monte_carlo(snapped, icp, kvco, fp.N)
    fmt = lambda d: {k: (f"{v*1e12:.1f} pF" if k.startswith("C") and v < 1e-9 else
                         f"{v*1e9:.2f} nF" if k.startswith("C") else f"{v:.0f} ohm")
                     for k, v in d.items() if k[0] in "CR"}
    result = {
        "status": "CALCULATED CROSS-CHECK ONLY - NOT A FABRICATION BASIS (ADIsimPLL required; Kvco/Icp code unconfirmed)",
        "parameter_revision": revision(),
        "inputs": {"f_pfd_Hz": fp.f_pfd_Hz, "N": fp.N, "Icp_A": icp, "Kvco_Hz_per_V": kvco,
                   "target_fc_Hz": fc, "target_pm_deg": pm, "T31": 0.4, "gamma": 1.0},
        "ideal_values": fmt(ideal), "ideal_metrics": m_ideal,
        "snapped_E12_E24_values": fmt(snapped), "snapped_metrics": m_snap,
        "open_loop_gain_at_offsets_dB": spur,
        "monte_carlo": mc,
    }
    out = ensure_output_dir() / "pll_loop_filter.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("Ideal  :", result["ideal_values"], f"fc {m_ideal['crossover_Hz']:.0f} Hz PM {m_ideal['phase_margin_deg']:.1f} deg")
    print("Snapped:", result["snapped_E12_E24_values"], f"fc {m_snap['crossover_Hz']:.0f} Hz PM {m_snap['phase_margin_deg']:.1f} deg")
    print("Open-loop |G| at offsets (dB):", {k: round(v, 1) for k, v in spur.items()})
    print(f"Monte Carlo: PM min {mc['pm_min_deg']:.1f} deg, fc {mc['fc_min_Hz']:.0f}-{mc['fc_max_Hz']:.0f} Hz, "
          f"yield(PM>=50) {mc['yield_pm_ge_50deg']*100:.1f} %")
    print(f"Wrote {out}")
    return result


if __name__ == "__main__":
    main()
