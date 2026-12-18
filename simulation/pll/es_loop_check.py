"""Loop filter with the SNAPPED ES values (ECR-007, design_parameters.json loop_filter) vs the ADIsimPLL run-2 design
(owner Message 29 item 2). ADIsimPLL V5.90 is installed but is a GUI tool (tools/tool_smoke_test.py): it cannot be
scripted, so this is the independent CALCULATED cross-check; the owner's manual ADIsimPLL run with the ES values
(simulation/pll/ADIsimPLL_entry_sheet.md, section "ES values") is requested in the batched questions.

Method, validated on the ADIsimPLL design first (same code, run-2 components from adisimpll_result.json):
  * open loop G = Icp Kvco Z(s) / (s N) (calculations/pll_loop_filter.py): crossover = loop bandwidth, phase margin;
  * lock time: the ADIsimPLL transient case (output 146.84 -> 146.86 MHz, i.e. a 320 kHz VCO step) with the linear
    closed loop (frequency error = step x E(s), E = 1/(1+G)); time to stay within 1 kHz and 10 Hz at the output;
  * phase noise: the ADIsimPLL run-3 contribution table (adisimpll_report_run3_refnoise.txt, run-2 loop + TCXO noise) re-shaped to the ES loop: VCO term x
    |E_ES/E_ADI|^2, chip + SDM + reference terms x |H_ES/H_ADI|^2 (H = G/(1+G)), loop-filter resistor term kept
    (it is >= 8 dB below the total at every offset); integrated rms jitter 1 kHz-20 MHz is not recomputed.
Time step: the step responses are evaluated at dt and dt/2 (convergence check).

Run:  py simulation/pll/es_loop_check.py   -> simulation/pll/es_loop_check.json
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

import numpy as np
from scipy import signal

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "calculations"))
import pll_loop_filter as plf  # noqa: E402
from params import P  # noqa: E402

OUT = HERE / "es_loop_check.json"
OUT_DIV = 16
STEP_OUT_HZ = 20e3                      # ADIsimPLL transient: 146.84 -> 146.86 MHz


def es_components() -> dict:
    return {"C1": P("loop_filter", "C1_F"), "C2": P("loop_filter", "C2_F"), "C3": P("loop_filter", "C3_F"),
            "R2": P("loop_filter", "R2_ohm"), "R3": P("loop_filter", "R3_ohm")}


def adi_components() -> dict:
    d = json.loads((HERE / "adisimpll_result.json").read_text(encoding="utf-8"))["components_rounded"]
    return {"C1": d["C1_nF"] * 1e-9, "C2": d["C2_nF"] * 1e-9, "C3": d["C3_nF"] * 1e-9, "R2": d["R2_ohm"],
            "R3": d["R3_ohm"]}


def error_tf(comp, icp, kvco, n):
    """E(s) = 1/(1+G) as a rational function (highest power first)."""
    Pn = np.polynomial.polynomial
    C1, C2, C3, R2, R3 = (comp[k] for k in ("C1", "C2", "C3", "R2", "R3"))
    a, b = [1, R2 * C2], [1, R3 * C3]
    y_num = Pn.polyadd(Pn.polyadd(Pn.polymul([0, C1], Pn.polymul(a, b)), Pn.polymul([0, C2], b)), Pn.polymul([0, C3], a))
    z_num, z_den = Pn.polymul(a, b), Pn.polymul(y_num, b)
    g_num, g_den = icp * kvco * np.asarray(z_num), Pn.polymul(z_den, [0, n])
    e_den = Pn.polyadd(g_den, np.pad(g_num, (0, len(g_den) - len(g_num))))
    return np.asarray(g_den)[::-1], np.asarray(e_den)[::-1]


def lock_times(comp, icp, kvco, n) -> dict:
    num, den = error_tf(comp, icp, kvco, n)
    res = {}
    for k, dt in (("dt", 0.5e-6), ("dt_half", 0.25e-6)):
        t = np.arange(0, 2e-3, dt)
        _, e = signal.step(signal.TransferFunction(num, den), T=t)
        f_err = STEP_OUT_HZ * e                         # output-referred frequency error

        def settle(lim):
            idx = np.where(np.abs(f_err) > lim)[0]
            return float(t[idx[-1]]) if len(idx) else 0.0
        res[k] = {"to_1kHz_us": settle(1e3) * 1e6, "to_10Hz_us": settle(10.0) * 1e6}
    res["convergence_us"] = max(abs(res["dt"][x] - res["dt_half"][x]) for x in ("to_1kHz_us", "to_10Hz_us"))
    return res


def adi_noise_table() -> dict:
    txt = (HERE / "adisimpll_report_run3_refnoise.txt").read_text(encoding="utf-8", errors="replace")   # run 3: + TCXO noise
    blk = txt[txt.index("Freq\tTotal"):txt.index("Reference Spurious")]
    rows = {}
    for line in blk.splitlines()[1:]:
        c = line.split()
        if len(c) < 7:
            continue
        f = float(re.sub(r"[kM]", "", c[0])) * (1e3 if "k" in c[0] else 1e6 if "M" in c[0] else 1)
        val = lambda x: None if x == "--" else float(x)
        rows[f] = {"total": val(c[1]), "vco": val(c[2]), "ref": val(c[3]), "chip": val(c[4]), "sdm": val(c[5]),
                   "filter": val(c[6])}
    return rows


def db_sum(*x):
    return 10 * math.log10(sum(10 ** (v / 10) for v in x if v is not None))


def phase_noise(es, adi, icp, kvco, n) -> dict:
    tab = adi_noise_table()
    out = {}
    for f, r in tab.items():
        w = np.array([2 * math.pi * f])
        g_es = plf.open_loop(w, es, icp, kvco, n)[0]
        g_ad = plf.open_loop(w, adi, icp, kvco, n)[0]
        k_e = 20 * math.log10(abs(1 / (1 + g_es)) / abs(1 / (1 + g_ad)))
        k_h = 20 * math.log10(abs(g_es / (1 + g_es)) / abs(g_ad / (1 + g_ad)))
        terms = [r["vco"] + k_e] + [r[k] + k_h for k in ("ref", "chip", "sdm") if r[k] is not None] + [r["filter"]]
        rebuilt_adi = db_sum(r["vco"], r["ref"], r["chip"], r["sdm"], r["filter"])
        out[f"{f:g}"] = {"adisimpll_total": r["total"], "adisimpll_terms_sum": rebuilt_adi, "es_total": db_sum(*terms),
                         "delta_dB": db_sum(*terms) - r["total"]}
    return out


def main() -> int:
    icp = P("synthesizer", "charge_pump_current_mA") * 1e-3
    kvco = P("synthesizer", "kvco_MHz_per_V") * 1e6
    import frequency_plan as fp_mod
    n = fp_mod.plan_from_parameters().N
    es, adi = es_components(), adi_components()
    m_es, m_adi = plf.loop_metrics(es, icp, kvco, n), plf.loop_metrics(adi, icp, kvco, n)
    lt_es, lt_adi = lock_times(es, icp, kvco, n), lock_times(adi, icp, kvco, n)
    adi_rep = json.loads((HERE / "adisimpll_result.json").read_text(encoding="utf-8"))["reported_after_rounding"]
    pn = phase_noise(es, adi, icp, kvco, n)
    out = {"status": "CALCULATED independent cross-check (ADIsimPLL is GUI-only; owner manual run requested)",
           "inputs": {"Icp_A": icp, "Kvco_Hz_per_V": kvco, "N": n, "es_components": es, "adisimpll_run2": adi},
           "design_record": {"bw_Hz_expected": P("loop_filter", "bw_Hz_expected"),
                             "pm_deg_expected": P("loop_filter", "pm_deg_expected")},
           "es": {**m_es, "lock": lt_es}, "adisimpll_design_recomputed": {**m_adi, "lock": lt_adi},
           "adisimpll_reported": {"bw_kHz": 20.0, "pm_deg": 60.0, "lock_to_1kHz_us": adi_rep["lock_time_to_1kHz_us"],
                                  "lock_to_10Hz_us": 392},
           "method_check": {
               "lock_1kHz_linear_vs_adisimpll_us": lt_adi["dt_half"]["to_1kHz_us"] - adi_rep["lock_time_to_1kHz_us"],
               "note": "The linear model does NOT reproduce ADIsimPLL's absolute lock time on the same design (64 vs "
                       "261 us to 1 kHz): ADIsimPLL's transient includes effects this model lacks (and its time "
                       "origin is not stated in the report). Lock times here are RELATIVE (ES vs ADIsimPLL design, "
                       "same model) only; the absolute figure needs the owner's ADIsimPLL run with the ES values. "
                       "Bandwidth and phase margin reproduce ADIsimPLL exactly (20.00 kHz / 60.0 deg)."},
           "phase_noise_dBcHz": pn}
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"ES: fc {m_es['crossover_Hz'] / 1e3:.2f} kHz PM {m_es['phase_margin_deg']:.1f} deg, lock 1 kHz "
          f"{lt_es['dt_half']['to_1kHz_us']:.0f} us / 10 Hz {lt_es['dt_half']['to_10Hz_us']:.0f} us | ADI design "
          f"recomputed fc {m_adi['crossover_Hz'] / 1e3:.2f} kHz PM {m_adi['phase_margin_deg']:.1f}, lock "
          f"{lt_adi['dt_half']['to_1kHz_us']:.0f}/{lt_adi['dt_half']['to_10Hz_us']:.0f} us (ADIsimPLL 261/392)")
    for f, d in pn.items():
        print(f"  {f:>8s} Hz: ADIsimPLL {d['adisimpll_total']:.1f}  ES {d['es_total']:.1f} dBc/Hz ({d['delta_dB']:+.2f})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
