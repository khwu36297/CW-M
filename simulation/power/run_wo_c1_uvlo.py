"""WO-C1 (G6-B4 condition 1) + ECR-016 follow-ups (condition 2): bench supply -> Q_REV1 -> Q_OV1 -> VIN_SYS ->
LP3470 UVLO -> MCP1642B boost, transient over seconds.

Questions (owner Messages 20/21):
  1. No UVLO restart cycling at bench set-points 3.8 / 4.0 / 4.2 V (owner range, Messages 21/22: setpoint 4.0 V,
     allowed 3.8-4.2 V at the board; test leads <= 0.2 ohm loop, no PTC in the bench path) with the full path impedance
     (lead R + Q_REV1 + Q_OV1 at their actual Vgs (transistor models, + hot-Rds(on) corner) + PTC corner) and the
     boost start-up surge plus the PA key-down load step.
  2. Normal start-up timing at 3.8 / 4.0 / 4.2 V (Q_OV1 on, UVLO release, boost start) and a slow ramp 0 -> 12 -> 0 V
     (cut-off below 6.0 V, recovery, no oscillation).

Model (behavioural parts ASSUMED, values cited):
  * Bench input, Q_REV1, Q_OV1 and the OVP detector: the netlist of run_bench_ovp.py (Diotec MMTL431A vendor model,
    AO3401 VDMOS fit, MMBT3906, BZX84B10).
  * Lead resistance 0.1 / 0.2 / 0.3 ohm loop (+1 uH): 2 x 1 m 0.5 mm^2 leads ~0.07 ohm plus terminals and clips
    (ASSUMED corners). Hot Rds(on) corner: +0.03 ohm (DS-11: 41 -> 62 mOhm typ from 25 to 125 C, two FETs).
  * PTC: none is fitted in the Configuration A bench path (F2 is on the battery side, DNP). A 0.25 ohm corner is
    included as a stress case (owner condition 1 asks for the PTC resistance).
  * C_BIN1 10 uF X5R at ~4 V: 6 uF effective (Murata SimSurfing trend of the same family; ASSUMED).
  * LP3470 (DS-07 SNVS003G 6.5): V_RTH 3.08 V, worst high corner 3.126 V (+1.5 %); hysteresis 35 mV typ, 15 mV worst
    (smallest = worst for cycling); t_PD 100 us (falling); t_RP 200 ms (100 nF, 2000 x C1).
  * MCP1642B-50 (DS-02): soft start 550 us typ (output ramps 0 -> 5 V, true output disconnect), input current limited
    to 1.8 A (switch limit, ASSUMED in power_budget.py). Output capacitance 47 uF on 5 V + 30 uF on 3.3 V
    (power_budget.py c_5v/c_3v3), charged during soft start.
  * Load (power_budget.py, max column): idle 5 V-rail-equivalent 192 mA (32 + 135 + 1 + 24 mA PWR-B1 ADF4351
    dividers), key-down 247.5 mA; efficiency 85 % (ASSUMED). Key-down pattern: 60 ms on / 60 ms off (20 WPM dit)
    with 5 ms ramps, from 0.5 s.
Pass:
  * restart cycling: the boost EN goes high exactly once and never falls during the 1.5 s run, at every set-point with
    leads 0.1 / 0.2 ohm and no PTC (the allowed set-up). Reported, not pass/fail: leads 0.3 ohm (margin) and a 0.25 ohm
    PTC stress corner (no PTC is fitted in the Configuration A bench path). History: with 3.7 V as the lower limit,
    0.3 ohm leads cycled (Q-G6-1, 2026-12-17) -> owner chose 3.8-4.2 V + the lead limit;
  * VIN_SYS minimum after boost start stays above V_RTH(max) 3.126 V;
  * slow ramp: VIN_SYS max < 6.0 V; after the ramp returns below the release voltage the boost restarts and runs;
    Q_OV1 switches off once on the way up and on once on the way down (no oscillation at the OVP threshold).
Run:  py simulation/power/run_wo_c1_uvlo.py  -> simulation/power/results/wo_c1_uvlo.json (exit 0 PASS / 1 FAIL / 2 BLOCKED)
Status: SIMULATED (behavioural boost/UVLO; ASSUMED lead/PTC corners). NOT MEASURED.
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_bench_ovp as ovp  # noqa: E402
import run_power_sim as ps  # noqa: E402

VRTH, VHYST, TPD, TRP = 3.126, 0.015, 100e-6, 0.2
ETA = 0.85
P_IDLE = 5.0 * 0.192 / ETA
P_KEY = 5.0 * 0.2475 / ETA
C_OUT = 47e-6 + 30e-6 * (3.3 / 5.0)      # 3.3 V rail caps reflected to the 5 V side by charge (LDO pass-through)
TSS = 550e-6
ILIM = 1.8
C_BIN = 6e-6
LEADS = (0.1, 0.2, 0.3)
PTC = (0.0, 0.25)
RDS_HOT = 0.03
SETPOINTS = (3.8, 4.0, 4.2)          # owner range (Messages 21/22)
INFO_SETPOINTS = ()
LEAD_LIMIT = 0.2                     # TP-0 test-lead loop limit (owner Q-G6-1)


def key_pwl(t0=0.5, t1=1.5, on=60e-3, ramp=5e-3) -> str:
    pts, t = ["0 0", f"{t0} 0"], t0
    while t + 2 * on < t1:
        pts += [f"{t + ramp:.6f} 1", f"{t + on:.6f} 1", f"{t + on + ramp:.6f} 0", f"{t + 2 * on:.6f} 0"]
        t += 2 * on
    return " ".join(pts)


def downstream(rptc: float) -> str:
    """Replace the plain RLOAD/CDOWN of run_bench_ovp with C_BIN + the UVLO / boost behavioural model."""
    return f"""
* series PTC / hot-Rds corner between Q_OV1 drain and VIN_SYS node used by the loads
RPTC vsys vload {rptc + RDS_HOT}
CBIN vload cbe {C_BIN}
RCBE cbe 0 5m
* LP3470: comparator with hysteresis -> t_PD filter -> reset release timer t_RP
BCMP cmp 0 V = V(vload) > ({VRTH} + {VHYST} * (1 - V(okf))) ? 1 : 0
RPD cmp okf {TPD / 1e-9}
CPD okf 0 1n
BTMR 0 tmr I = V(okf) > 0.5 ? (V(tmr) < 2 ? 1e-6 / {TRP} : 0) : -V(tmr) * 1
CTMR tmr 0 1u
BEN en 0 V = V(tmr) > 1 ? 1 : 0
* MCP1642B soft start: ss 0 -> 1 in {TSS * 1e6:.0f} us when EN, fast reset when not
BSS 0 ss I = V(en) > 0.5 ? (V(ss) < 1 ? 1e-6 / {TSS} : 0) : -V(ss) * 1e-1
CSS ss 0 1u
VKEY key 0 PWL({key_pwl()})
* boost input current: (load power + output-capacitor charging power) / (eta * VIN), limited to {ILIM} A
BIN vload 0 I = V(en) > 0.5 ? max(0, min({ILIM}, (min(V(ss),1) * ({P_IDLE} + ({P_KEY} - {P_IDLE}) * V(key))
+ + {C_OUT} * 25 * min(V(ss),1) * max(ddt(V(ss)), 0) / {ETA}) / max(V(vload), 0.6)))
+ * min(1, max(0, (V(vload) - 0.65) / 0.2)) : 0
RBLEED vload 0 10k
"""


def build(src: str, rlead: float, rptc: float, tmax: float, maxstep: float, meas: str, step: float = 10e-6) -> str:
    net = ovp.circuit(src, 1e-6, C_BIN, 1e9, tmax, step, meas, maxstep=maxstep)
    net = net.replace("RCAB src n1 0.05", f"RCAB src n1 {rlead}")
    net = net.replace(f"CDOWN vsys cesr {C_BIN}\nRCE cesr 0 5m\nRLOAD vsys 0 1000000000.0\n", downstream(rptc))
    assert "BIN vload" in net, "downstream insertion failed"
    return net


MEAS = """meas tran en_up1 when v(en)=0.5 rise=1
meas tran en_up2 when v(en)=0.5 rise=2
meas tran en_dn1 when v(en)=0.5 fall=1
meas tran t_qov when v(vsys)=VQOV rise=1
meas tran vmin_run min v(vload) from=TFROM to=1.5
meas tran vsys_max max v(vsys)
meas tran iin_max min i(VSUP)"""


SURGE_STEP = 1e-6   # converged: 1 -> 0.5 us changes VIN_SYS min by <= 0.5 mV (results/wo_c1_surge_fine.json);
#                     the leads (1 uH) and C_BIN (6 uF) ring with a ~15 us period, so 5-20 us steps were NOT converged


def surge_min(vset: float, rl: float, rp: float, maxstep: float = SURGE_STEP) -> float:
    """Minimum VIN_SYS in the boost-enable surge window (0.2-0.25 s) with a fine time step."""
    src = f"VSUP src 0 PWL(0 0 10m 0 10.05m {vset} 2 {vset})"
    r = ovp.ngspice(build(src, rl, rp, 0.25, maxstep, "meas tran vmin_s min v(vload) from=0.2 to=0.25", step=maxstep), "surge")
    return r["vmin_s"]


def main() -> int:
    if not ps.NGSPICE.exists():
        print(f"BLOCKED: ngspice not found at {ps.NGSPICE}")
        return 2
    runs = []
    for vset, rl, rp in itertools.product(SETPOINTS + INFO_SETPOINTS, LEADS, PTC):
        src = f"VSUP src 0 PWL(0 0 10m 0 10.05m {vset} 2 {vset})"
        m = MEAS.replace("VQOV", f"{0.9 * vset}").replace("TFROM", "0.2")   # from 0.2 s: includes the boost-enable surge (~0.2125 s)
        r = ovp.ngspice(build(src, rl, rp, 1.5, 20e-6, m), "c1")
        cyc = ("en_up2" in r) or ("en_dn1" in r)
        vs = surge_min(vset, rl, rp)
        runs.append({"Vset": vset, "Rlead": rl, "Rptc": rp, "Rpath_total_note": "lead + FETs (model) + PTC + hot 0.03",
                     "t_Q_OV1_on_ms": (r.get("t_qov", float("nan")) - 10e-3) * 1e3,
                     "t_EN_ms": (r.get("en_up1", float("nan")) - 10e-3) * 1e3,
                     "vin_sys_min_after_start_V": r.get("vmin_run"), "input_current_peak_A": -r.get("iin_max", 0.0)
                     if r.get("iin_max", 0) < 0 else r.get("iin_max"),
                     "restart_cycling": cyc, "vin_sys_min_surge_fine_V": vs,
                     "below_VRTH_max": vs < VRTH, **{k: r[k] for k in ("en_up1",) if k in r}})
    # slow ramp 0 -> 12 -> 0 V (2 V/s) with the boost load, nominal path
    src = "VSUP src 0 PWL(0 0 6 12 12 0)"
    rm = ovp.ngspice(build(src, 0.2, 0.0, 12.5, 100e-6, step=100e-6, meas="""let vgsov = v(gov) - v(vbp)
meas tran vsys_max max v(vsys)
meas tran off1 when vgsov=-0.5 rise=1 from=1
meas tran off2 when vgsov=-0.5 rise=2 from=1
meas tran on1 when vgsov=-0.5 fall=1 from=3.2
meas tran on2 when vgsov=-0.5 fall=2 from=3.2
meas tran en_up1 when v(en)=0.5 rise=1
meas tran en_up2 when v(en)=0.5 rise=2
meas tran en_up3 when v(en)=0.5 rise=3
meas tran en_up_last when v(en)=0.5 rise=last
meas tran en_dn_last when v(en)=0.5 fall=last
meas tran v_end avg v(vload) from=9.9 to=10.0"""), "ramp")
    vin = lambda t: 2.0 * t if t <= 6 else 12 - 2.0 * (t - 6)  # noqa: E731
    ramp = {"vsys_max_V": rm["vsys_max"],
            "cut_off_at_input_V": vin(rm["off1"]) if "off1" in rm else None,
            "second_cut_off": "off2" in rm and rm["off2"] < 6.0,
            "reconnect_at_input_V": vin(rm["on1"]) if "on1" in rm and rm["on1"] > 6 else None,
            "second_reconnect": "on2" in rm,
            "boost_enable_count": sum(1 for k in ("en_up1", "en_up2", "en_up3") if k in rm),
            "boost_enable_times_s": [rm[k] for k in ("en_up1", "en_up2", "en_up3") if k in rm],
            "vin_sys_at_9.9_10s_V (input 4.2-4.0 V, after reconnect)": rm.get("v_end")}
    owner_runs = [r_ for r_ in runs if r_["Vset"] in SETPOINTS and r_["Rptc"] == 0 and r_["Rlead"] <= LEAD_LIMIT]
    # strict: no cycling AND the fine-step surge minimum stays above V_RTH(max) (no reliance on the LP3470 t_PD filter)
    steady_ok = all(not r_["restart_cycling"] and r_["vin_sys_min_surge_fine_V"] > VRTH for r_ in owner_runs)
    ramp_ok = (ramp["vsys_max_V"] < 6.0 and ramp["cut_off_at_input_V"] is not None and ramp["cut_off_at_input_V"] < 6.0
               and not ramp["second_cut_off"] and ramp["reconnect_at_input_V"] is not None
               and not ramp["second_reconnect"] and ramp["vin_sys_at_9.9_10s_V (input 4.2-4.0 V, after reconnect)"] > 3.9)
    out = {"status": "SIMULATED (ngspice; OVP netlist of run_bench_ovp.py + behavioural LP3470/MCP1642B; ASSUMED lead, PTC, "
                     "efficiency and C_BIN derating). NOT MEASURED",
           "model": {"VRTH_V": VRTH, "VHYST_V": VHYST, "tPD_s": TPD, "tRP_s": TRP, "eta": ETA, "P_idle_W": P_IDLE,
                     "P_key_W": P_KEY, "C_out_eff_F": C_OUT, "t_ss_s": TSS, "I_lim_A": ILIM, "C_BIN_eff_F": C_BIN,
                     "Rds_hot_extra_ohm": RDS_HOT},
           "steady_runs": runs, "slow_ramp": ramp,
           "checks": {"no_restart_cycling_3.8_4.2V_leads_le_0.2_no_PTC": steady_ok, "slow_ramp_cut_off_recovery_no_oscillation": ramp_ok},
           "info": {"no_cycling_with_0.3_ohm_leads_no_PTC": all(not r_["restart_cycling"] for r_ in runs if r_["Rptc"] == 0),
                    "PTC_0.25_stress_corner_cycling_setpoints": sorted({r_["Vset"] for r_ in runs if r_["Rptc"] > 0 and r_["restart_cycling"]}),
                    "ramp_boost_enable_count_note": "enables during the slow ramp through the UVLO band (below the 3.7 V range)"},
           }
    out["PASS"] = all(out["checks"].values())
    ps.RES.mkdir(exist_ok=True)
    (ps.RES / "wo_c1_uvlo.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    for r_ in runs:
        print(f"V {r_['Vset']} Rl {r_['Rlead']} Rptc {r_['Rptc']}: QOV on {r_['t_Q_OV1_on_ms']:.2f} ms, EN {r_['t_EN_ms']:.1f} ms, "
              f"VIN_SYS min (20us) {r_['vin_sys_min_after_start_V']:.3f} V, surge min (1us) {r_['vin_sys_min_surge_fine_V']:.3f} V, Ipk {r_['input_current_peak_A']:.2f} A, "
              f"cycling {r_['restart_cycling']}")
    print("ramp", ramp)
    print("CHECKS", out["checks"], "PASS" if out["PASS"] else "FAIL")
    return 0 if out["PASS"] else 1


if __name__ == "__main__":
    sys.exit(main())
