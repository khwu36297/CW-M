"""ECR-022 mute sequence: VCO frequency transient when the ADF4351 output stage is re-enabled (R4 DB5 0 -> 1),
lock-detect margin, and the 20 WPM timing budget (owner Message 28 item 2).

Model (CALCULATED, linear PLL): the output-stage turn-on is bounded as an open-loop VCO frequency step equal to the
datasheet load-pulling figure, ADF4351 Data Sheet Rev. B, Table 1 p. 3: "Frequency Pulling (Open-Loop) 90 kHz into
2.00 VSWR load" (at the VCO; no figure exists for output-stage enable, so this bound is ASSUMED to cover it), plus the
supply step: "Frequency Pushing (Open-Loop) 1 MHz/V" x an ASSUMED 10 mV dip on 3V3_RF (output-stage current step at
+5 dBm; LDO + decoupling, simulation/power keeps the key-down dip far smaller). The closed loop removes the step
with the error transfer E(s) = 1 / (1 + G(s)), G = Icp Kvco Z(s) / (s N) with the SNAPPED ES loop filter
(design_parameters.json loop_filter: 4.4 nF / 232 ohm + 147 nF / 1.62 kohm / 680 pF, ECR-007). Outputs:
  * output frequency error vs time (VCO error / 16), the time to fall below 10 Hz and 1 Hz;
  * peak PFD phase / time error vs the digital lock-detect window (ADF4351 Rev. B p. 20 "Lock Detect Precision": 10 ns
    window when DB7 = 0, 6 ns when 1; R2 = 0x19004E42 has DB8:DB7 = 00, the frac-N recommendation);
  * the timing budget of the shortest key-off gap (1 unit = 60 ms at 20 WPM).
Time step: the step response is evaluated at dt and dt/2 (convergence < 1 % of the step).

Run:  py simulation/keying/run_mute_settle.py   -> simulation/keying/results/mute_settle.json   (seconds)
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy import signal

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "calculations"))
sys.path.insert(0, str(ROOT / "firmware" / "tools"))
import scheduler_model as sm  # noqa: E402

OUT = HERE / "results" / "mute_settle.json"
PULL_HZ_VCO = 90e3            # Table 1 p. 3, open-loop pulling into 2:1 VSWR (ASSUMED to bound output-stage enable)
PUSH_HZ_PER_V = 1e6           # Table 1 p. 3, open-loop pushing
SUPPLY_DIP_V = 0.010          # ASSUMED
OUT_DIV = 16
LD_WINDOW_S = 10e-9           # frac-N digital lock detect window (LDP = 0), ADF4351 Rev. B Register 2 description
SPI_WRITE_S = 45e-6           # adf_write: 32 bits at 1 MHz + 3 x 2 us + overhead (firmware/cw_tx/adf4351.cpp)


def loop():
    """SNAPPED ES loop filter (design_parameters.json loop_filter, ECR-007) - the values that are on the schematic."""
    from params import P
    import frequency_plan as fp
    comp = {"C1": P("loop_filter", "C1_F"), "C2": P("loop_filter", "C2_F"), "C3": P("loop_filter", "C3_F"),
            "R2": P("loop_filter", "R2_ohm"), "R3": P("loop_filter", "R3_ohm")}
    plan = fp.plan_from_parameters()
    inp = {"Icp_A": P("synthesizer", "charge_pump_current_mA") * 1e-3,
           "Kvco_Hz_per_V": P("synthesizer", "kvco_MHz_per_V") * 1e6, "N": plan.N, "f_pfd_Hz": plan.f_pfd_Hz}
    return comp, inp


def polys(comp, icp, kvco, n):
    C1, C2, C3, R2, R3 = (comp[k] for k in ("C1", "C2", "C3", "R2", "R3"))
    P = np.polynomial.polynomial
    # Y = s C1 + s C2 / (1 + s R2 C2) + s C3 / (1 + s R3 C3); Z = 1 / (Y (1 + s R3 C3))
    a, b = [1, R2 * C2], [1, R3 * C3]
    y_num = P.polyadd(P.polyadd(P.polymul([0, C1], P.polymul(a, b)), P.polymul([0, C2], b)), P.polymul([0, C3], a))
    y_den = P.polymul(a, b)
    z_num, z_den = y_den, P.polymul(y_num, b)
    g_num = icp * kvco * z_num                       # G = K Z / (s N)
    g_den = P.polymul(z_den, [0, n])
    e_num, e_den = g_den, P.polyadd(g_den, P.polyadd(np.zeros(len(g_den)), np.pad(g_num, (0, len(g_den) - len(g_num)))))
    return e_num[::-1], e_den[::-1]                  # highest power first for scipy


def step(e_num, e_den, t):
    _, y = signal.step(signal.TransferFunction(e_num, e_den), T=t)
    return y


def main() -> int:
    comp, inp = loop()
    icp, kvco, n, fpfd = inp["Icp_A"], inp["Kvco_Hz_per_V"], inp["N"], inp["f_pfd_Hz"]
    e_num, e_den = polys(comp, icp, kvco, n)
    df_vco = PULL_HZ_VCO + PUSH_HZ_PER_V * SUPPLY_DIP_V
    res = {}
    for k, dt in (("dt", 0.2e-6), ("dt_half", 0.1e-6)):
        t = np.arange(0, 2e-3, dt)
        e = step(e_num, e_den, t)                    # fraction of the disturbance still present
        f_out = df_vco * e / OUT_DIV
        phase_vco = 2 * math.pi * np.cumsum(df_vco * e) * dt
        res[k] = {"t": t, "f_out": f_out, "t_err_pfd": phase_vco / n / (2 * math.pi * fpfd)}
    a, b = res["dt"], res["dt_half"]
    conv = float(np.max(np.abs(np.interp(a["t"], b["t"], b["f_out"]) - a["f_out"])) / (df_vco / OUT_DIV))

    def below(x, t, lim):
        idx = np.where(np.abs(x) > lim)[0]
        return float(t[idx[-1]]) if len(idx) else 0.0

    chk = json.loads((ROOT / "simulation" / "pll" / "es_loop_check.json").read_text(encoding="utf-8"))
    ratio = chk["adisimpll_reported"]["lock_to_1kHz_us"] / chk["adisimpll_design_recomputed"]["lock"]["dt_half"]["to_1kHz_us"]
    r = b
    t10, t1 = below(r["f_out"], r["t"], 10.0), below(r["f_out"], r["t"], 1.0)
    peak_t_err = float(np.max(np.abs(r["t_err_pfd"])))
    cfg = sm.parse_defines(sm.SKETCH / "config.h")
    env = sm.load_envelope()
    tick = 1 / env["tick_hz"]
    half = len(env["ramp"]) // 2
    delay, lead = sm.c_int(cfg["CW_MUTE_DELAY_TICKS"]), sm.c_int(cfg["CW_UNMUTE_LEAD_TICKS"])
    unit = 1.2 / 20
    settle_avail = (lead - 1) * tick                 # ISR writes one tick after computing
    budget = {"gap_ms": unit * 1e3, "fall_ramp_tail_ms": half * tick * 1e3,
              "mute_delay_ms": (delay + 1) * tick * 1e3, "spi_write_ms": 2 * SPI_WRITE_S * 1e3,
              "unmute_settle_ms": settle_avail * 1e3, "rise_ramp_head_ms": half * tick * 1e3}
    used = sum(v for k, v in budget.items() if k != "gap_ms")
    budget["muted_ms"] = budget["gap_ms"] - used
    budget["fits"] = bool(budget["muted_ms"] > 0)
    out = {"status": "CALCULATED (linear PLL model, snapped loop filter); disturbance ASSUMED from datasheet "
                     "open-loop pulling/pushing; NOT MEASURED -> TP-1A step 7.10 close-in check",
           "disturbance": {"pulling_Hz_vco": PULL_HZ_VCO, "pushing_Hz_per_V": PUSH_HZ_PER_V,
                           "supply_dip_V_ASSUMED": SUPPLY_DIP_V, "total_step_Hz_vco": df_vco,
                           "initial_error_Hz_out": df_vco / OUT_DIV,
                           "source": "ADF4351 Data Sheet Rev. B, Table 1 p. 3 (Frequency Pulling 90 kHz into 2:1 VSWR; "
                                     "Frequency Pushing 1 MHz/V), both open-loop"},
           "loop": {"Icp_A": icp, "Kvco_Hz_per_V": kvco, "N": n, "f_pfd_Hz": fpfd},
           "settle_to_10Hz_us": t10 * 1e6, "settle_to_1Hz_us": t1 * 1e6,
           "settle_available_us": settle_avail * 1e6, "settle_margin_x": settle_avail / max(t1, 1e-9),
           # The same linear model gives 64 us where ADIsimPLL gives 261 us (lock to 1 kHz, run-2 design;
           # simulation/pll/es_loop_check.json): scale by that ratio as a pessimistic correction.
           "model_vs_adisimpll_ratio": ratio, "settle_to_1Hz_corrected_us": t1 * ratio * 1e6,
           "settle_margin_corrected_x": settle_avail / max(t1 * ratio, 1e-9),
           "peak_pfd_time_error_ns": peak_t_err * 1e9, "ld_window_ns": LD_WINDOW_S * 1e9,
           "lock_detect_unaffected": bool(peak_t_err < 0.5 * LD_WINDOW_S),
           "mtld_note": "MTLD (R4 DB10) stays 1 in both R4 words (static_assert in adf4351.cpp): if LD ever drops, the "
                        "output is muted by the part and the firmware lock monitor (4 ticks) faults - fail-safe.",
           "convergence_rel": conv, "converged": bool(conv < 0.01), "budget_20wpm": budget}
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"initial {df_vco / OUT_DIV:.0f} Hz at f0; <10 Hz after {t10 * 1e6:.0f} us, <1 Hz after {t1 * 1e6:.0f} us; "
          f"(x{ratio:.2f} ADIsimPLL correction: {t1 * ratio * 1e6:.0f} us); available {settle_avail * 1e6:.0f} us; peak PFD time error {peak_t_err * 1e9:.3f} ns (LD window 10 ns); "
          f"conv {conv:.2e}; budget muted {budget['muted_ms']:.2f} ms of {budget['gap_ms']:.0f} ms")
    return 0


if __name__ == "__main__":
    sys.exit(main())
