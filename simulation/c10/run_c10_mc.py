"""WO-C10 Monte Carlo (owner Message 29): LPF-C7E + BPF-ES in qucsator_rf, PA bias, PLL loop filter.
Yield target >= 95 % per block; tolerances from the ES part codes (actual parts on the schematic).

A. Filters (SIMULATED, qucsator_rf 1.0.8 via simulation/filters/run_filter_sims.py "same" variant: inductor
   (R_s(f) + L) || Cp with ASSUMED Q0 35 sqrt-f law, capacitor C + ESR + ESL, ground-return L and pad C per part).
   BPF-ES (filter_synthesis) cascaded with LPF-C7E (ECR-012: 27 pF | 56 nH | 33 pF | 33 nH || 9.0 pF | 33 pF |
   56 nH | 27 pF). Per-part tolerances (uniform, full code range): LQW18AN56NG00D G +-2 %, LQW18AN33NJ10D J +-5 %,
   C0G > 10 pF J +-5 %, 9.0 pF and 6.8 pF +-0.25 pF; inductor Q0 +-20 % (ASSUMED, no vendor spread).
   Pass per run: cascade IL <= bpf_il + lpf_il budget; every harmonic rejection >= the design-target requirement
   R_n (harmonic_rejection.py, ILLUSTRATIVE); LPF-C7E 2f0 rejection >= the RK-31 requirement (H2 at the LPF input from
   the chain simulation -> H2 <= -46 dBc at J_ANT, lpf_c7e_notch_mc.py). Layout stray across the tank: covered by
   lpf_c7e_notch_mc.py (Murata S2P model, stray 0-0.5 pF) and reported alongside.
B. PA bias (CALCULATED, calculations/pa_study.bias_point): hFE uniform 50-300 (UTC QW-R201-036.H p. 1, min/max at
   VCE 10 V IC 20 mA), VBE 0.70-0.80 V (ASSUMED), resistors 1 % (F), Vcc_PA 3.3 V +-2 % (ASSUMED LDO accuracy).
   Pass: Vce >= 1.0 V (swing), clip onset >= nominal PA output + 3 dB, Ic <= 50 mA (abs max 100 mA), Tj <= 125 C at
   Ta 50 C with theta_JA 833 C/W (ASSUMED worst), Pd <= 200 mW (SOT-323 abs max).
C. Loop filter (CALCULATED, calculations/pll_loop_filter.open_loop): SNAPPED ES values (design_parameters.json
   loop_filter) as nominal, per part: 2 x 2.2 nF NP0 J +-5 %, 100 nF PEN J +-5 %, 47 nF C0G J +-5 %, 680 pF C0G
   J +-5 %, R 1 % (F); Icp +-10 % and Kvco +-25 % (ASSUMED, as pll_loop_filter.py). Pass: PM >= 45 deg,
   10 kHz <= fc <= 40 kHz, unmute settle to 1 Hz (ADIsimPLL-ratio corrected, run_mute_settle.py) <= 1.17 ms (1.5x
   margin to the 1.75 ms lead).
Sample-size convergence: each yield is also reported on the first half of the samples; the 95 % Wilson lower
bound is reported. Seeds fixed.

Run:  py simulation/c10/run_c10_mc.py     (~5-10 min, qucsator runs in parallel threads, nothing else in parallel)
Writes simulation/c10/results/c10_mc.json. Exit 0 = ran (status per block in JSON).
"""
from __future__ import annotations

import json
import math
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from scipy import signal

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in (ROOT / "calculations", ROOT / "simulation" / "filters", ROOT / "simulation" / "keying",
          ROOT / "simulation" / "pll", ROOT / "simulation" / "rf_chain"):
    sys.path.insert(0, str(p))
import pa_study as pa  # noqa: E402
import pll_loop_filter as plf  # noqa: E402
import run_filter_sims as rs  # noqa: E402
from params import P  # noqa: E402

RES = HERE / "results"
SEED = 20261217
N_FILT, N_PA, N_LOOP = 1000, 20000, 5000
YIELD_MIN = 0.95


def wilson_lo(k: int, n: int, z: float = 1.96) -> float:
    p = k / n
    d = 1 + z * z / n
    return (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / d


def yield_block(ok: np.ndarray) -> dict:
    n, k = len(ok), int(ok.sum())
    h = n // 2
    return {"runs": n, "pass": k, "yield": k / n, "yield_first_half": float(ok[:h].mean()),
            "wilson95_lower": wilson_lo(k, n), "meets_95pct": bool(k / n >= YIELD_MIN)}


# ============================================================================= A. filters (qucsator)
def lpf_c7e() -> list[dict]:
    pf, nh = 1e-12, 1e-9
    return [{"ref": "C1", "kind": "shunt", "comp": "C", "C": 27 * pf},
            {"ref": "L2", "kind": "series", "comp": "L", "L": 56 * nh},
            {"ref": "C3", "kind": "shunt", "comp": "C", "C": 33 * pf},
            {"ref": "T4", "kind": "series", "comp": "LCpar", "L": 33 * nh, "C": 9.0 * pf},
            {"ref": "C5", "kind": "shunt", "comp": "C", "C": 33 * pf},
            {"ref": "L6", "kind": "series", "comp": "L", "L": 56 * nh},
            {"ref": "C7", "kind": "shunt", "comp": "C", "C": 27 * pf}]


def l_tol(L: float) -> float:
    return 0.02 if abs(L - 56e-9) < 1e-12 else 0.05          # LQW18AN56NG00D 'G'; 33 nH parts 'J'


def c_tol_abs(C: float) -> float:
    return 0.25e-12 if C <= 10e-12 else 0.05 * C             # 9.0 / 6.8 pF +-0.25 pF; J +-5 % otherwise


def overrides(B, L, n, rng) -> dict:
    q0 = rs.fs.realistic_model(rs.F0).Q0
    ov = {}
    for e in B + L:
        d = {}
        if "L" in e:
            d["L"] = e["L"] * (1 + rng.uniform(-l_tol(e["L"]), l_tol(e["L"]), n))
            d["Q"] = q0 * (1 + rng.uniform(-0.2, 0.2, n))
        if "C" in e:
            d["C"] = e["C"] + rng.uniform(-c_tol_abs(e["C"]), c_tol_abs(e["C"]), n)
        ov[e["ref"]] = d
    return ov


def filters() -> dict:
    exe = rs.qucsator_path()
    if not exe.exists():
        return {"status": "BLOCKED (qucsator_rf missing)"}
    B, _ = rs.design()
    L = lpf_c7e()
    req, req_lim = rs.requirements()
    notch = json.loads((ROOT / "simulation/rf_chain/results/lpf_c7e_notch_mc.json").read_text(encoding="utf-8"))
    req2 = notch["required_rej_2f0_dB"]
    budget = P("rf_chain_assumptions", "bpf_il_dB") + P("rf_chain_assumptions", "lpf_il_dB")
    lpf_budget = P("rf_chain_assumptions", "lpf_il_dB")
    fpts = np.array([k * rs.F0 for k in range(1, rs.NH + 1)])
    rng = np.random.default_rng(SEED)
    ov = overrides(B, L, N_FILT, rng)

    def run(i, which, tag):
        o = None if i is None else {r: {k: float(v[i]) for k, v in d.items()} for r, d in ov.items()}
        net = rs.build("same", which, B, L, fpts, ov=o, title_extra=f"C10 {tag}")
        _, s = rs.sim_sparams(net, exe, work, f"c10_{tag}")
        loss = -rs.db(s[1])
        return loss

    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        nom_c, nom_l = run(None, "cascade", "nom_casc"), run(None, "lpf", "nom_lpf")

        def one(i):
            lc, ll = run(i, "cascade", f"c{i:04d}"), run(i, "lpf", f"l{i:04d}")
            return {"IL": float(lc[0]), "rej": {k: float(lc[k - 1] - lc[0]) for k in req},
                    "lpf_IL": float(ll[0]), "lpf_rej2": float(ll[1] - ll[0])}
        with ThreadPoolExecutor(max_workers=8) as px:
            rows = list(px.map(one, range(N_FILT)))
    il = np.array([r["IL"] for r in rows])
    rej = {k: np.minimum(np.array([r["rej"][k] for r in rows]), rs.CEIL) for k in req}
    r2 = np.array([r["lpf_rej2"] for r in rows])
    lil = np.array([r["lpf_IL"] for r in rows])
    ok_il = il <= budget
    ok_rn = np.all(np.stack([rej[k] >= req[k] for k in req], 1), 1)
    ok_r2 = r2 >= req2
    ok_lil = lil <= lpf_budget
    ok = ok_il & ok_rn & ok_r2 & ok_lil
    return {"status": "SIMULATED (qucsator_rf, ASSUMED component models, ES part-code tolerances)",
            "tolerances": {"L56 (LQW18AN56NG00D)": "G +-2 %", "L33 (LQW18AN33NJ10D, BPF + tank)": "J +-5 %",
                           "C > 10 pF": "J +-5 %", "9.0 / 6.8 pF": "+-0.25 pF", "Q0": "+-20 % ASSUMED"},
            "criteria": {"cascade_IL_dB_max": budget, "lpf_IL_dB_max": lpf_budget, "R_n_target_dB": req,
                         "lpf_rej_2f0_dB_min (RK-31, H2 <= -46 dBc at J_ANT)": req2},
            "nominal": {"cascade_IL_dB": float(nom_c[0]), "lpf_IL_dB": float(nom_l[0]),
                        "lpf_rej_2f0_dB": float(nom_l[1] - nom_l[0]),
                        "cascade_rej_dB": {k: float(min(nom_c[k - 1] - nom_c[0], rs.CEIL)) for k in req}},
            "stats": {"cascade_IL_dB": {"max": float(il.max()), "p99": float(np.percentile(il, 99))},
                      "lpf_IL_dB_max": float(lil.max()), "lpf_rej_2f0_dB_min": float(r2.min()),
                      "min_margin_R_n_dB": {k: float((rej[k] - req[k]).min()) for k in req},
                      "worst_H2_J_ANT_dBc": float(notch["H2_at_LPF_input_dBc"] - min(r2.min(), 60.0))},
            "yield_by_criterion": {"IL": float(ok_il.mean()), "R_n": float(ok_rn.mean()), "lpf_2f0": float(ok_r2.mean()),
                                   "lpf_IL": float(ok_lil.mean())},
            "yield": yield_block(ok),
            "layout_stray_reference": {"source": "simulation/rf_chain/results/lpf_c7e_notch_mc.json (Murata S2P, stray "
                                                 "0-0.5 pF across the tank)",
                                       "summary": {k: notch[k] for k in notch if k.startswith("mc") or k == "PASS"}}}


# ============================================================================= B. PA bias
def pa_bias() -> dict:
    rng = np.random.default_rng(SEED + 1)
    n = N_PA
    d0 = pa.DESIGN
    beta = rng.uniform(50, 300, n)
    vbe = rng.uniform(0.70, 0.80, n)
    r = lambda k: d0[k] * (1 + rng.uniform(-0.01, 0.01, n))
    vcc = d0["Vcc_V"] * (1 + rng.uniform(-0.02, 0.02, n))
    R1, R2, RE1, RE2, Rrfc, Rf = r("R1_ohm"), r("R2_ohm"), r("RE1_ohm"), r("RE2_ohm"), r("R_rfc_series_ohm"), r("Rf_ohm")
    lvl = json.loads((ROOT / "calculations/output/pa_study.json").read_text(encoding="utf-8"))
    p_out = lvl["compression"]["pa_output_nominal_dBm"]
    g_nom = lvl["small_signal_at_f0_nominal"].get("S21_dB", lvl["small_signal_at_f0_nominal"].get("gain_dB"))
    av = 10 ** (g_nom / 20)
    rows = []
    for i in range(n):
        d = dict(d0, Vcc_V=vcc[i], R1_ohm=R1[i], R2_ohm=R2[i], RE1_ohm=RE1[i], RE2_ohm=RE2[i],
                 R_rfc_series_ohm=Rrfc[i], Rf_ohm=Rf[i])
        b = pa.bias_point(beta[i], vbe[i], d)
        lim = pa.class_a_limits(b["Ic_A"], b["Vce_V"], Rf[i], av, pa.dev("Vce_sat_rf_V", "max"))
        rows.append((b["Ic_A"], b["Vce_V"], b["P_transistor_W"], lim["P_clip_onset_dBm"]))
    ic, vce, pd, clip = (np.array(x) for x in zip(*rows))
    tj = 50.0 + pd * 833.0
    ok = (vce >= 1.0) & (clip >= p_out + 3.0) & (ic <= 0.050) & (tj <= 125.0) & (pd <= 0.200)
    return {"status": "CALCULATED (pa_study.bias_point / class_a_limits); hFE from datasheet min/max, rest ASSUMED",
            "criteria": {"Vce_min_V": 1.0, "clip_onset_min_dBm": p_out + 3.0, "Ic_max_A": 0.050,
                         "Tj_max_C (Ta 50 C, 833 C/W)": 125.0, "Pd_max_W": 0.200},
            "stats": {"Ic_mA": [float(ic.min() * 1e3), float(ic.max() * 1e3)], "Vce_V_min": float(vce.min()),
                      "clip_onset_dBm_min": float(clip.min()), "Pd_mW_max": float(pd.max() * 1e3),
                      "Tj_C_max": float(tj.max())},
            "yield_by_criterion": {"Vce": float((vce >= 1.0).mean()), "clip": float((clip >= p_out + 3.0).mean()),
                                   "Ic": float((ic <= 0.05).mean()), "Tj": float((tj <= 125).mean()),
                                   "Pd": float((pd <= 0.2).mean())},
            "yield": yield_block(ok)}


# ============================================================================= C. loop filter
def loop() -> dict:
    import frequency_plan as fp
    import run_mute_settle as ms
    rng = np.random.default_rng(SEED + 2)
    n = N_LOOP
    icp0 = P("synthesizer", "charge_pump_current_mA") * 1e-3
    kv0 = P("synthesizer", "kvco_MHz_per_V") * 1e6
    N = fp.plan_from_parameters().N
    u = lambda tol: 1 + rng.uniform(-tol, tol, n)
    c1 = 2.2e-9 * u(0.05) + 2.2e-9 * u(0.05)
    c2 = 100e-9 * u(0.05) + 47e-9 * u(0.05)
    c3 = 680e-12 * u(0.05)
    r2 = P("loop_filter", "R2_ohm") * u(0.01)
    r3 = P("loop_filter", "R3_ohm") * u(0.01)
    icp, kv = icp0 * u(0.10), kv0 * u(0.25)
    chk = json.loads((ROOT / "simulation/pll/es_loop_check.json").read_text(encoding="utf-8"))
    ratio = chk["adisimpll_reported"]["lock_to_1kHz_us"] / chk["adisimpll_design_recomputed"]["lock"]["dt_half"]["to_1kHz_us"]
    t = np.arange(0, 3e-3, 0.5e-6)
    df_out = (ms.PULL_HZ_VCO + ms.PUSH_HZ_PER_V * ms.SUPPLY_DIP_V) / ms.OUT_DIV
    pm, fc, st = np.empty(n), np.empty(n), np.empty(n)
    for i in range(n):
        comp = {"C1": c1[i], "C2": c2[i], "C3": c3[i], "R2": r2[i], "R3": r3[i]}
        m = plf.loop_metrics(comp, icp[i], kv[i], N)
        pm[i], fc[i] = m["phase_margin_deg"], m["crossover_Hz"]
        num, den = ms.polys(comp, icp[i], kv[i], N)
        _, e = signal.step(signal.TransferFunction(num, den), T=t)
        idx = np.where(np.abs(df_out * e) > 1.0)[0]
        st[i] = (t[idx[-1]] if len(idx) else 0.0) * ratio
    lim_settle = 1.75e-3 / 1.5
    ok = (pm >= 45) & (fc >= 10e3) & (fc <= 40e3) & (st <= lim_settle)
    nom = plf.loop_metrics({"C1": 4.4e-9, "C2": 147e-9, "C3": 680e-12, "R2": P("loop_filter", "R2_ohm"),
                            "R3": P("loop_filter", "R3_ohm")}, icp0, kv0, N)
    return {"status": "CALCULATED (linear loop model, snapped ES values nominal); Icp/Kvco spreads ASSUMED",
            "nominal": nom, "criteria": {"PM_min_deg": 45, "fc_Hz": [10e3, 40e3], "settle_1Hz_corrected_max_s": lim_settle},
            "stats": {"PM_deg": [float(pm.min()), float(pm.max())], "fc_kHz": [float(fc.min() / 1e3), float(fc.max() / 1e3)],
                      "settle_corrected_us_max": float(st.max() * 1e6)},
            "yield_by_criterion": {"PM": float((pm >= 45).mean()), "fc": float(((fc >= 10e3) & (fc <= 40e3)).mean()),
                                   "settle": float((st <= lim_settle).mean())},
            "yield": yield_block(ok)}


def main() -> int:
    RES.mkdir(parents=True, exist_ok=True)
    out = {"wo": "C10", "seed": SEED, "yield_target": YIELD_MIN}
    for name, fn in (("pa_bias", pa_bias), ("loop_filter", loop), ("filters_bpf_lpf_c7e", filters)):
        out[name] = fn()
        y = out[name].get("yield", {})
        print(f"{name}: yield {y.get('yield', float('nan')) * 100:.2f} % (first half {y.get('yield_first_half', 0) * 100:.2f} %, "
              f"Wilson95 lo {y.get('wilson95_lower', 0) * 100:.2f} %) {out[name].get('yield_by_criterion')}", flush=True)
    out["all_meet_95pct"] = all(out[k]["yield"]["meets_95pct"] for k in ("pa_bias", "loop_filter", "filters_bpf_lpf_c7e"))
    (RES / "c10_mc.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
    print("all >= 95 %:", out["all_meet_95pct"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
