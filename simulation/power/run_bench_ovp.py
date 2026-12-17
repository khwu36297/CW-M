"""Bench-input overvoltage cut-off (Option B; owner decision Q-C1, Message 19). ngspice transient.

Circuit (proposed, ECR-016):
  J_BENCH1 + --[cable R,L]-- VIN_BENCH --Q_REV1 (AO3401, D=VIN_BENCH, S=VIN_BENCH_P, G=QREV1_G)-- VIN_BENCH_P
      R_QREV1 10k  QREV1_G -> GND            D_GREV1 BZX84B10  anode QREV1_G, cathode VIN_BENCH_P (|Vgs| clamp)
  VIN_BENCH_P --Q_OV1 (AO3401, S=VIN_BENCH_P, D=VIN_BENCH_OV, G=QOV_G)-- VIN_BENCH_OV -> S1 -> VIN_SYS
      R_GOV1 100k QOV_G -> GND (turn-on)     C_GOV1 100n QOV_G - VIN_BENCH_P (FET held OFF at hot-plug; ~ms soft start)
      D_GOV1 BZX84B10 anode QOV_G, cathode VIN_BENCH_P (|Vgs| clamp)
  Detector: R_OVT1 10k VIN_BENCH_P -> OV_REF, R_OVB1 10k OV_REF -> GND, R_OVH1 220k QOV_G -> OV_REF (hysteresis)
      U_OV1 MMTL431A (K = OV_K, A = GND, R = OV_REF); R_OVK1 2.2k OV_K -> OV_B; R_OVBE1 1k VIN_BENCH_P -> OV_B
      (first draft R_OVBE1 10k tripped falsely from ~3.6 V: below V_REF the TL431 model still sinks 66-150 uA,
      which turned the PNP on through 10k; with 1k the PNP needs ~0.65 mA, and V_BE stays <= 0.26 V up to 4.9 V)
      Q_OVD1 MMBT3906 (E = VIN_BENCH_P, B = OV_B, C = QOV_G): ON above the trip voltage -> gate pulled to source -> OFF
  Downstream (VIN_SYS): C_BIN1 10 uF (derated corner 4.8 uF) + load.

Models:
  MMTL431A  Diotec vendor SPICE model (research/models/diotec/mmtl431a_spice.lib, 2017-10-16; "0k8"-style values
            converted to ngspice syntax on load).
  AO3401    VDMOS fit to DS-11 Rev 6.1 p.2 (Vth -0.9 V typ, Rds(on) 47/60 mOhm at -4.5/-2.5 V, Ciss 645 p, Crss 55 p,
            Coss 80 p, BV 30 V). ASSUMED (AOS publishes no SPICE model on its product page).
  MMBT3906  Gummel-Poon parameters of the 2N3906 model distributed with ngspice/LTspice libraries. ASSUMED
            representative (the transistor only switches here).
  BZX84B10  diode: BV 10 V at 5 mA (datasheet 9.8-10.2 V), Rs 15 ohm (Zzt < 20 ohm), DS Diotec BZX84B2V4 series
            Version 2025-05-23. ASSUMED fit.
Cable / source: ideal source stepping in 50 ns or 1 us, lead R 0.05 ohm, lead L 0.3 / 1 / 3 uH.

Checks (owner Message 19 items 1-4):
  window   analytic trip/release range from datasheet tolerances (MMTL431A V_REF +-0.5 %, drift 17 mV, I_REF
           4 + 2.5 uA; resistors +-1 %), plus a simulated slow ramp: no trip at 4.3 V, trip below 6.0 V - margin;
  hotplug  supply already at 5.5 / 6 / 9 / 12 V (and 20 V beyond the claimed range): peak VIN_SYS < 6.0 V;
  vgs      |Vgs| <= 12 V (DS-11) for Q_REV1 and Q_OV1, |Vds| <= 30 V;
  normal   3.0 and 4.2 V plug-in: VIN_SYS reaches VIN - 0.1 V, no trip;
  reverse  -12 / -20 V: VIN_SYS stays within -0.3 ... +0.3 V.
Run:  py simulation/power/run_bench_ovp.py  -> simulation/power/results/bench_ovp.json (exit 0 PASS / 1 FAIL / 2 BLOCKED)
Status: SIMULATED (vendor TL431 model, ASSUMED FET/PNP/zener models). NOT MEASURED.
"""
from __future__ import annotations

import itertools
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_power_sim as ps  # noqa: E402

TL431_LIB = HERE.parents[1] / "research" / "models" / "diotec" / "mmtl431a_spice.lib"
LIMIT_V = 6.0          # LP3470 VCC abs-max (DS-07 SNVS003G 6.1)
MARGIN_V = 0.5         # required margin below the limit for the worst-case trip voltage
BENCH_MAX_V = 4.3      # 4.2 V + 0.1 V bench setting/accuracy allowance (ASSUMED)
R = {"RT": 10e3, "RB": 10e3, "RH": 220e3, "RK": 2.2e3, "RBE": 1e3, "RG": 100e3, "RQREV": 10e3}
CGS = 100e-9

MODELS = """
.model AO3401X VDMOS(pchan Vto=-0.9 Kp=10 Rd=0.012 Rs=0.012 Rg=7.8 Cgdmax=200p Cgdmin=55p A=1 Cgs=590p
+ Cjo=120p Is=1e-12 N=1.1 Rb=0.02 BV=30)
.model Q3906 PNP(Is=1.41f Xti=3 Eg=1.11 Vaf=18.7 Bf=180.7 Ne=1.5 Ise=0 Ikf=80m Xtb=1.5 Br=4.977 Nc=2 Isc=0
+ Ikr=0 Rc=2.5 Cjc=9.728p Mjc=.5776 Vjc=.75 Fc=.5 Cje=8.063p Mje=.3677 Vje=.75 Tr=33.42n Tf=179.3p Itf=.4
+ Vtf=4 Xtf=6 Rb=10)
.model DZ10 D(Is=1e-14 N=1 Rs=15 BV=10 IBV=5m Cjo=40p)
"""


def tl431_subckt() -> str:
    txt = TL431_LIB.read_text()
    body = txt[txt.index(".subckt"):txt.index(".ends") + 5]
    # Diotec writes 0k8 / 2k4 style values; ngspice needs 0.8k / 2.4k
    return re.sub(r"(?<=\s)(\d+)k(\d+)(?=\s|$)", r"\1.\2k", body, flags=re.M)


def circuit(src: str, lcab: float, cdown: float, rload: float, tmax: float, step: float, meas: str,
            protect: bool = True, maxstep: float | None = None) -> str:
    ovp = f"""
MOV vsys gov vbp AO3401X
RGOV gov 0 {R['RG']}
CGOV gov vbp {CGS}
DGOV gov vbp DZ10
RT vbp ref {R['RT']}
RB ref 0 {R['RB']}
RH gov ref {R['RH']}
XU ovk 0 ref MMTL431A
RK ovk ob {R['RK']}
RBE vbp ob {R['RBE']}
QD gov ob vbp Q3906
""" if protect else "RSHORT vbp vsys 1m\n"
    return f"""* bench input OVP (Option B)
{src}
RCAB src n1 0.05
LCAB n1 jin {lcab}
MREV jin grev vbp AO3401X
RQREV grev 0 {R['RQREV']}
DGREV grev vbp DZ10
{ovp}
CDOWN vsys cesr {cdown}
RCE cesr 0 5m
RLOAD vsys 0 {rload}
{MODELS}
{tl431_subckt()}
.options reltol=1e-4 method=gear
.control
tran {step} {tmax} 0 {maxstep or step} uic
{meas}
quit
.endc
.end
"""


def ngspice(net: str, tag: str) -> dict:
    ps.NETS.mkdir(exist_ok=True)
    f = ps.NETS / f"ovp_{tag}.cir"
    f.write_text(net, encoding="utf-8")
    r = subprocess.run([str(ps.NGSPICE), "-b", str(f)], capture_output=True, text=True, timeout=600)
    log = r.stdout + r.stderr
    vals = {m.group(1): float(m.group(2)) for m in re.finditer(r"^\s*(\w+)\s*=\s*([-+0-9.eE]+)", log, re.M)}
    if not vals:
        raise RuntimeError(f"ngspice failed ({tag}):\n" + log[-2500:])
    return vals


MEAS_FAULT = """let vgsrev = v(grev) - v(vbp)
let vgsov = v(gov) - v(vbp)
let vdsrev = v(vbp) - v(jin)
let vdsov = v(vbp) - v(vsys)
meas tran vsys_max max v(vsys)
meas tran vbp_max max v(vbp)
meas tran vgs_rev_min min vgsrev
meas tran vgs_ov_min min vgsov
meas tran vgs_ov_max max vgsov
meas tran vds_rev_max max vdsrev
meas tran vds_rev_min min vdsrev
meas tran vds_ov_max max vdsov
meas tran vsys_end avg v(vsys) from=4.5m to=5m"""


def window() -> dict:
    """Trip (gate low) and release (gate high) input voltages from datasheet tolerances."""
    out = {}
    vref = {"nom": 2.495, "lo": 2.483 - 0.017, "hi": 2.507 + 0.017}     # +-0.5 % + max drift -40..125 C
    iref = {"nom": 1.5e-6, "lo": 0.0, "hi": 4e-6 + 2.5e-6}
    res = []
    for kt, kb, kh in itertools.product((0.99, 1.0, 1.01), repeat=3):
        rt, rb, rh = R["RT"] * kt, R["RB"] * kb, R["RH"] * kh
        res.append((rt, rb, rh))

    def trip(v, i, rt, rb, rh):
        rp = rb * rh / (rb + rh)
        return v * (1 + rt / rp) + i * (rt * rp / (rt + rp))

    def release(v, i, rt, rb, rh):
        return (v + i * (1 / (1 / rt + 1 / rb + 1 / rh))) * (1 / rt + 1 / rb + 1 / rh) / (1 / rt + 1 / rh)

    for name, f in (("trip", trip), ("release", release)):
        vals = [f(vref[a], iref[b], *r_) for a in vref for b in iref for r_ in res]
        out[name] = {"nominal_V": f(vref["nom"], iref["nom"], R["RT"], R["RB"], R["RH"]),
                     "min_V": min(vals), "max_V": max(vals)}
    out["no_trip_at_bench_max"] = out["trip"]["min_V"] > BENCH_MAX_V and out["release"]["min_V"] > BENCH_MAX_V
    out["cut_off_below_limit_minus_margin"] = out["trip"]["max_V"] <= LIMIT_V - MARGIN_V
    out["basis"] = ("MMTL431A V_REF 2.483-2.507 V (Diotec Version 2026-08-07 p.2) + drift <= 17 mV (-40..125 C); "
                    "I_REF <= 4 uA + 2.5 uA drift; resistors +-1 %; PNP turn-on needs ~0.65 mA through R_OVBE1 "
                    "(0.65 V / 1k), reached within mV of V_REF because of the TL431 loop gain (checked by the ramp simulation)")
    return out


def main() -> int:
    if not ps.NGSPICE.exists():
        print(f"BLOCKED: ngspice not found at {ps.NGSPICE}")
        return 2
    win = window()

    # 1. slow ramp up 0 -> 7 V and down to 3 V (threshold / hysteresis in simulation)
    src = "VSUP src 0 PWL(0 0 2m 3 32m 7 62m 3)"
    ramp = ngspice(circuit(src, 1e-6, 10e-6, 1e3, 62e-3, 2e-6, maxstep=20e-6, meas="""let vgsov = v(gov) - v(vbp)
meas tran trip_t when vgsov=-0.5 rise=1 from=8m
meas tran rel_t when vgsov=-0.5 fall=last from=33m
meas tran vsys_max max v(vsys)"""), "ramp")
    vin_at = lambda t: 3 + (t - 2e-3) / 30e-3 * 4 if t <= 32e-3 else 7 - (t - 32e-3) / 30e-3 * 4  # noqa: E731
    ramp_res = {"trip_input_V": vin_at(ramp["trip_t"]) if "trip_t" in ramp else None,
                "release_input_V": vin_at(ramp["rel_t"]) if "rel_t" in ramp else None,
                "vsys_max_V": ramp["vsys_max"]}

    # 2. hot-plug into a supply already set to V (incl. 20 V beyond the claimed range), corners
    hot = []
    for v, lcab, edge, cdown in itertools.product((5.5, 6.0, 9.0, 12.0, 20.0), (0.3e-6, 3e-6), (50e-9, 1e-6),
                                                  (4.8e-6, 10e-6)):
        src = f"VSUP src 0 PWL(0 0 10u 0 {10e-6 + edge} {v} 30m {v})"
        r_ = ngspice(circuit(src, lcab, cdown, 1e3, 5e-3, 10e-9, MEAS_FAULT, maxstep=100e-9), "hot")
        hot.append({"V": v, "Lcab_uH": lcab * 1e6, "edge_ns": edge * 1e9, "Cdown_uF": cdown * 1e6, **r_})
    claimed = [h for h in hot if h["V"] <= 12.0]

    # 3. normal plug-in (no trip, soft start)
    normal = []
    for v, cdown, rl in itertools.product((3.0, 4.2, BENCH_MAX_V), (4.8e-6, 10e-6), (15.0, 1e3)):
        src = f"VSUP src 0 PWL(0 0 10u 0 60u {v} 60m {v})"
        r_ = ngspice(circuit(src, 1e-6, cdown, rl, 40e-3, 1e-6, maxstep=20e-6, meas=MEAS_FAULT.replace("from=4.5m to=5m", "from=38m to=40m")
                             + "\nmeas tran t_on when v(vsys)=" + f"{0.9 * v}" + " rise=1"), "normal")
        normal.append({"V": v, "Cdown_uF": cdown * 1e6, "Rload_ohm": rl, **r_})

    # 4. reverse polarity
    rev = []
    for v in (-12.0, -20.0):
        src = f"VSUP src 0 PWL(0 0 10u 0 60n {v} 30m {v})"
        r_ = ngspice(circuit(src, 1e-6, 10e-6, 1e3, 5e-3, 10e-9, maxstep=100e-9, meas=MEAS_FAULT.replace("meas tran vsys_end", "meas tran vsys_min min v(vsys)\nmeas tran vsys_end")), "rev")
        rev.append({"V": v, **r_})

    # The TL431 conducts gradually below V_REF, so the real trip sits below the analytic value. Shift the analytic
    # worst-case window by the simulated offset at nominal parts (conservative in both directions).
    if ramp_res["trip_input_V"] is not None:
        off = ramp_res["trip_input_V"] - win["trip"]["nominal_V"]
        win["sim_offset_V"] = off
        win["trip_corrected"] = {"min_V": win["trip"]["min_V"] + min(off, 0.0), "max_V": win["trip"]["max_V"] + max(off, 0.0)}
        win["no_trip_at_bench_max"] = win["no_trip_at_bench_max"] and win["trip_corrected"]["min_V"] > BENCH_MAX_V
        win["cut_off_below_limit_minus_margin"] = win["trip_corrected"]["max_V"] <= LIMIT_V - MARGIN_V

    def vgs_ok(h):
        return max(-h["vgs_rev_min"], -h["vgs_ov_min"], h["vgs_ov_max"]) <= 12.0

    checks = {
        "window_no_trip_at_4.3V": win["no_trip_at_bench_max"],
        "window_cut_off_le_5.5V": win["cut_off_below_limit_minus_margin"],
        "ramp_trip_between_4.3_and_5.5V": ramp_res["trip_input_V"] is not None and BENCH_MAX_V < ramp_res["trip_input_V"] <= LIMIT_V - MARGIN_V,
        "hotplug_vsys_lt_6V_up_to_12V": all(h["vsys_max"] < LIMIT_V for h in claimed),
        "hotplug_vgs_le_12V_up_to_12V": all(vgs_ok(h) for h in claimed),
        "hotplug_vds_le_30V_up_to_12V": all(max(h["vds_ov_max"], -h["vds_rev_min"], h["vds_rev_max"]) <= 30.0 for h in claimed),
        "normal_passes_no_trip": all(n["vsys_end"] >= n["V"] - 0.1 for n in normal),
        "reverse_-12V_vsys_within_0.3V": all(abs(r_["vsys_min"]) <= 0.3 and abs(r_["vsys_max"]) <= 0.3 for r_ in rev if r_["V"] >= -12),
        "reverse_-12V_vgs_vds_ok": all(vgs_ok(r_) and -r_["vds_rev_min"] <= 30 and r_["vds_rev_max"] <= 30 for r_ in rev if r_["V"] >= -12),
    }
    beyond = [h for h in hot if h["V"] > 12.0]
    out = {"status": "SIMULATED (ngspice; Diotec MMTL431A vendor model; AO3401 / MMBT3906 / BZX84B10 models ASSUMED "
                     "from datasheets); NOT MEASURED",
           "values": {**R, "CGS_F": CGS}, "window_analytic": win, "ramp_sim": ramp_res,
           "hotplug": hot, "normal": normal, "reverse": rev,
           "worst_hotplug_vsys_V_up_to_12V": max(h["vsys_max"] for h in claimed),
           "worst_vgs_abs_V_up_to_12V": max(max(-h["vgs_rev_min"], -h["vgs_ov_min"], h["vgs_ov_max"]) for h in claimed),
           "worst_vbp_peak_V_up_to_12V": max(h["vbp_max"] for h in claimed),
           "beyond_range_20V": {"vsys_max_V": max(h["vsys_max"] for h in beyond),
                                "vgs_abs_max_V": max(max(-h["vgs_rev_min"], -h["vgs_ov_min"], h["vgs_ov_max"]) for h in beyond),
                                "vds_max_V": max(max(h["vds_ov_max"], -h["vds_rev_min"], h["vds_rev_max"]) for h in beyond)},
           "normal_turn_on_ms": {f"{n['V']}V/{n['Cdown_uF']}uF/{n['Rload_ohm']}ohm": n.get("t_on", float("nan")) * 1e3 for n in normal},
           "checks": checks, "PASS": all(checks.values())}
    ps.RES.mkdir(exist_ok=True)
    (ps.RES / "bench_ovp.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"window: trip {win['trip']['min_V']:.3f}..{win['trip']['max_V']:.3f} V (nom {win['trip']['nominal_V']:.3f}), "
          f"release {win['release']['min_V']:.3f}..{win['release']['max_V']:.3f} V")
    print(f"ramp sim: trip at {ramp_res['trip_input_V']} V, release at {ramp_res['release_input_V']} V")
    print(f"hot-plug <=12 V: worst VIN_SYS {out['worst_hotplug_vsys_V_up_to_12V']:.3f} V, worst |Vgs| "
          f"{out['worst_vgs_abs_V_up_to_12V']:.2f} V, worst VIN_BENCH_P peak {out['worst_vbp_peak_V_up_to_12V']:.1f} V")
    print(f"20 V: {out['beyond_range_20V']}")
    print(f"normal turn-on (ms): {out['normal_turn_on_ms']}")
    print("CHECKS", checks)
    return 0 if out["PASS"] else 1


if __name__ == "__main__":
    sys.exit(main())
