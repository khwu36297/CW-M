"""Behavioral ngspice simulation of the RF power rail (Option C, reports/power_tree_trade_study.md).

    MCP1642B-50 boost (5V0) -> ferrite bead + caps -> LDL1117S33R LDO (3V3_RF) -> ADF4351 / TCXO

STATUS: SIMULATED (ngspice 47) with a BEHAVIORAL model. No vendor SPICE models were available
for the MCP1642B or the LDL1117, and their datasheets are not yet read, so EVERY electrical
parameter below is ASSUMED (see PARAMS). The results show sensitivity and order of magnitude.
They are not regulator performance.

Questions answered:
  1. AC: how much of the boost 1 MHz ripple reaches the ADF4351 VCO supply (transfer in dB),
     and the resulting VCO supply-pushing spur at the 146.85 MHz output.
  2. Transient: 3V3_RF ripple for a 1 MHz boost ripple, and the rail dip when the key-down
     loads (RF switch bias + PA LDO) switch on, plus the resulting frequency transient.
  3. Start-up: 3V3_RF must rise monotonically (Epson TG2520SMN datasheet requirement)
     without overshoot above the ADF4351 3.6 V limit.

Run from repo root:  py simulation/power/run_power_sim.py      (env CW_NGSPICE overrides the tool path)
Exit codes: 0 = all checks pass, 1 = a check fails, 2 = ngspice missing (BLOCKED).
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NETS = HERE / "netlists"
RES = HERE / "results"
NGSPICE = Path(os.environ.get("CW_NGSPICE", Path.home() / "tools/ngspice-47/Spice64/bin/ngspice_con.exe"))
F_OUT = 146.85e6
DIV = 16

# ---------------------------------------------------------------- parameters (all ASSUMED unless noted)
PARAMS = {
    "boost_v": (5.0, "ASSUMED nominal (MCP1642B-50 fixed 5 V, ES listing)"),
    "boost_fsw_Hz": (1.0e6, "MCP1642B DS20005253A: 0.85/1.0/1.15 MHz, PWM-only (pulse-skip < ~25 mA, not at our 140-225 mA load)"),
    "boost_ripple_pp_V": (0.050, "ASSUMED: datasheet gives no number; Eq.5-2 dV=Iout*dt/Cout with 20 uF, 0.2 A, ~0.25 us -> ~2.5 mV + ESR spikes; 50 mV kept conservative"),
    "boost_ripple_pp_worst_V": (0.150, "ASSUMED worst-case 150 mV p-p"),
    "boost_rout_ohm": (0.10, "ASSUMED closed-loop output resistance"),
    "boost_cout_F": (9.6e-6, "2 x GRM21BR61C106KE15L (C_BOUT1/3) at 5 V DC bias: 2 x 10 uF x 0.48 (Murata SimSurfing, research/murata_dc_bias_simsurfing_notes.md SS-2; RK-30 2026-12-17; was 20 uF)"),
    "keying_load_A": (0.060, "RF switch bias ~25 mA + PA LDO ~35 mA (switch/PA studies)"),
    "keying_edge_s": (10e-6, "ASSUMED worst-case fast PA-bias edge (switch current itself ramps over ~5 ms)"),
    "fb_model": ("research/models/murata/BLM18PG121SN1.cir", "Murata SPICE netlist (0 A, L0 = 0.87 uH, DCR 0.04 ohm); replaces the behavioural 1 uH || 120 ohm bead (RK-30 2026-12-17)"),
    "ldo_cin_F": (4.8e-6, "C_RFI1 GRM21BR61C106KE15L 10 uF at 5 V DC bias (-52 %, SimSurfing SS-2; was 10 uF)"),
    "damp_C_F": (27.4e-6, "C_DAMP1 GRM32ER61C476ME15L 47 uF at 5 V DC bias (-41.8 %, SimSurfing SS-1)"),
    "damp_R_ohm": (0.15, "R_DAMP1 0.15 ohm (RK-30 damping branch; corners in run_rk30_damping.py)"),
    "ldo_dropout_V": (0.35, "ES listing typical dropout (LDL1117)"),
    "ldo_psrr_dc_dB": (80.0, "LDL1117 DS12022 Rev7: 87 dB @120 Hz, 80 dB @1 kHz (table); 80 used"),
    "ldo_psrr_hf_dB": (44.0, "LDL1117 Fig.18 (5 V curve) ~44 dB @100 kHz (table says 65 dB); conservative 44 dB used above corner; 1 MHz NOT given"),
    "ldo_psrr_corner_Hz": (10e3, "fitted to LDL1117 Fig.18 (80 dB @1 kHz -> 64 dB @10 kHz -> 44 dB @100 kHz)"),
    "ldo_rout_ohm": (0.03, "ASSUMED closed-loop output resistance"),
    "ldo_cout_F": (10e-6, "PROPOSED; LDL1117 datasheet suggests 4.7 uF, stable 1-22 uF for ESR ~0.01-10 ohm (5 V plot)"),
    "local_decoupling_F": (4 * 100e-9, "PROPOSED 4 x 100 nF at ADF4351 supply pins"),
    "load_3v3_A": (0.1135, "CALCULATED ADF4351 112 mA + TCXO 1.5 mA (power_budget)"),
    "softstart_s": (0.55e-3, "MCP1642B datasheet: soft-start 550 us typ"),
    "vco_pushing_Hz_per_V": ((1e6, 10e6), "ASSUMED range 1-10 MHz/V (ADF4351 VCO pushing not in datasheet excerpts)"),
    "loop_bw_Hz": (18.71e3, "CALCULATED ES-B loop filter (ECR-007)"),
}


def p(name):
    return PARAMS[name][0]


BEAD_CIR = HERE.parents[1] / "research" / "models" / "murata" / "BLM18PG121SN1.cir"


def bead_model() -> str:
    return "\n".join(l for l in BEAD_CIR.read_text().splitlines() if l.strip() and not l.startswith("*")) + "\n"


def netlist(analysis: str, ripple_pp: float = 0.0) -> str:
    fp = p("ldo_psrr_corner_Hz")
    c_hp = 10e-9
    r_hp = 1 / (2 * math.pi * fp * c_hp)
    a0 = 10 ** (-p("ldo_psrr_dc_dB") / 20)
    a1 = 10 ** (-p("ldo_psrr_hf_dB") / 20)
    if analysis == "ac":
        vsrc = f"VB bsrc 0 DC {p('boost_v')} AC 1"
        load5 = ""
    elif analysis == "ripple":
        per = 1 / p("boost_fsw_Hz")
        vsrc = (f"VB bsrc 0 DC {p('boost_v')}\n"
                f"VR bsrc_r bsrc PULSE({-ripple_pp/2} {ripple_pp/2} 0 {per/2 - 1e-12} {per/2 - 1e-12} 1e-12 {per})")
        load5 = ""
    elif analysis == "keying":
        vsrc = f"VB bsrc 0 DC {p('boost_v')}"
        e = p("keying_edge_s")
        load5 = f"IK v5 0 PULSE(0 {p('keying_load_A')} 1m {e} {e} 1 2)"
    elif analysis == "startup":
        vsrc = f"VB bsrc 0 PWL(0 0 100u 0 {100e-6 + p('softstart_s')} {p('boost_v')} 10m {p('boost_v')})"
        load5 = ""
    else:
        raise ValueError(analysis)
    src_node = "bsrc_r" if analysis == "ripple" else "bsrc"
    return f"""* CW transmitter RF power rail - BEHAVIORAL model ({analysis}); all parameters ASSUMED (see run_power_sim.py)
{vsrc}
RB {src_node} v5 {p('boost_rout_ohm')}
CB v5 cb_esr {p('boost_cout_F')}
RBE cb_esr 0 0.01
{load5}
* ferrite bead BLM18PG121SN1D: Murata SPICE netlist (research/models/murata/BLM18PG121SN1.cir)
XFB v5 vin BLM18PG121SN1
CIN vin cin_esr {p('ldo_cin_F')}
RCE cin_esr 0 0.01
CIN2 vin 0 100n
* RK-30 damping branch C_DAMP1 + R_DAMP1 (DC-bias-derated C)
CDMP vin dmid {p('damp_C_F')}
RDMP dmid dmid2 {p('damp_R_ohm')}
RDMPE dmid2 0 0.003
* LDO LDL1117S33R behavioral: regulated core (dropout-limited) + PSRR feed-through (DC + high-pass path)
BCORE core 0 V = min(3.3, max(0, V(vin) - {p('ldo_dropout_V')}))
CHP vin hp {c_hp}
RHP hp 0 {r_hp:.6g}
EFT1 ft1 core vin 0 {a0:.6g}
EFT2 ldo_int ft1 hp 0 {a1:.6g}
VOFS ldo_int2 ldo_int DC {-a0 * p('boost_v'):.6g}
RLDO ldo_int2 v33 {p('ldo_rout_ohm')}
COUT v33 cout_esr {p('ldo_cout_F')}
RCO cout_esr 0 0.01
* local decoupling and ADF4351 VCO supply node (short trace)
RTR v33 vco 0.02
CLOC vco 0 {p('local_decoupling_F')}
ILOAD vco 0 DC {p('load_3v3_A')}
{bead_model()}.end
"""


CONTROL = {
    "ac": """.control
ac dec 50 1k 20meg
meas ac h100k find vdb(vco) at=100e3
meas ac h1m find vdb(vco) at=1e6
meas ac h2m find vdb(vco) at=2e6
meas ac h3m find vdb(vco) at=3e6
meas ac v5_1m find vdb(v5) at=1e6
meas ac respk max vdb(vco) from=10e3 to=200e3
quit
.endc
""",
    "ripple": """.control
* run 3 ms so the ~52 kHz bead/Cin ring excited at t=0 has decayed; measure steady state only
tran 5n 3m 0 5n
meas tran vco_pp pp v(vco) from=2.98m to=3m
meas tran vin_pp pp v(vin) from=2.98m to=3m
meas tran v5_pp pp v(v5) from=2.98m to=3m
quit
.endc
""",
    "keying": """.control
tran 0.5u 3m 0 0.5u
meas tran v5_pre avg v(v5) from=0.8m to=0.99m
meas tran v5_min min v(v5) from=1m to=1.5m
meas tran vco_pre avg v(vco) from=0.8m to=0.99m
meas tran vco_min min v(vco) from=1m to=1.5m
quit
.endc
""",
    "startup": """.control
tran 1u 4m 0 1u
meas tran v33_max max v(vco) from=0 to=4m
meas tran v33_end avg v(vco) from=3.5m to=4m
wrdata {wr} v(vco) v(v5)
quit
.endc
""",
}


def run(analysis: str, ripple_pp: float = 0.0, tag: str = "") -> tuple[dict, str]:
    NETS.mkdir(exist_ok=True)
    RES.mkdir(exist_ok=True)
    name = f"rail_{analysis}{tag}"
    ctrl = CONTROL[analysis]
    if analysis == "startup":
        ctrl = ctrl.replace("{wr}", (RES / "startup_waveform.txt").as_posix())
    net = netlist(analysis, ripple_pp).replace(".end\n", ctrl + ".end\n")
    f = NETS / f"{name}.cir"
    f.write_text(net, encoding="utf-8")
    r = subprocess.run([str(NGSPICE), "-b", str(f)], capture_output=True, text=True, timeout=600)
    log = r.stdout + r.stderr
    (RES / f"{name}.log").write_text(log, encoding="utf-8")
    vals = {m.group(1): float(m.group(2))
            for m in re.finditer(r"^\s*(\w+)\s*=\s*([-+0-9.eE]+)", log, re.MULTILINE)}
    for m in re.finditer(r"^\s*(\w+)\s*=\s*[-+0-9.eE]+\s+at=\s*([-+0-9.eE]+)", log, re.MULTILINE):
        vals[m.group(1) + "_at"] = float(m.group(2))
    if "error" in log.lower() and not vals:
        raise RuntimeError(f"ngspice failed for {name}; see {RES / (name + '.log')}")
    return vals, log


def spur_dBc(v_peak: float, k_push: float, f_mod: float) -> float:
    """FM sideband of a sinusoidal supply ripple, referred to the /16 output:
    beta_out = (Kpush * Vpk / 16) / f_mod;  sideband = 20log10(beta/2) dBc (small beta)."""
    beta = k_push * v_peak / DIV / f_mod
    return 20 * math.log10(beta / 2) if beta > 0 else -300.0


def startup_monotonic(path: Path) -> dict:
    rows = []
    for line in path.read_text().split("\n"):
        parts = line.split()
        if len(parts) >= 4:
            try:
                rows.append((float(parts[0]), float(parts[1])))
            except ValueError:
                pass
    worst_drop = 0.0
    peak = -1e9
    for _, v in rows:
        peak = max(peak, v)
        worst_drop = max(worst_drop, peak - v if v > 0.3 and peak < 3.25 else 0.0)
    return {"samples": len(rows), "largest_drop_during_rise_V": worst_drop,
            "monotonic_within_1mV": worst_drop <= 1e-3}


def main() -> int:
    if not NGSPICE.exists():
        print(f"BLOCKED: ngspice not found at {NGSPICE} (set CW_NGSPICE)")
        return 2
    ac, _ = run("ac")
    rip, _ = run("ripple", p("boost_ripple_pp_V"))
    rip_w, _ = run("ripple", p("boost_ripple_pp_worst_V"), "_worst")
    key, _ = run("keying")
    st, _ = run("startup")
    mono = startup_monotonic(RES / "startup_waveform.txt")

    kmin, kmax = p("vco_pushing_Hz_per_V")
    fsw = p("boost_fsw_Hz")
    # The fundamental of a triangle wave carries 8/pi^2 of the p-p/2 amplitude
    def fund_peak(vpp_at_vco):
        return vpp_at_vco / 2 * 8 / math.pi ** 2
    spurs = {}
    for label, d in (("typical", rip), ("worst_ripple", rip_w)):
        vpk = fund_peak(d["vco_pp"])
        spurs[label] = {"vco_ripple_pp_uV": d["vco_pp"] * 1e6,
                        "spur_dBc_at_pm1MHz_Kpush_1MHzV": spur_dBc(vpk, kmin, fsw),
                        "spur_dBc_at_pm1MHz_Kpush_10MHzV": spur_dBc(vpk, kmax, fsw)}
    dip = key["vco_pre"] - key["vco_min"]
    dip5 = key["v5_pre"] - key["v5_min"]
    # Frequency transient before the loop corrects (upper bound, referred to output)
    df_out = {"Kpush_1MHzV_Hz": kmin * dip / DIV, "Kpush_10MHzV_Hz": kmax * dip / DIV,
              "loop_time_constant_us": 1e6 / (2 * math.pi * p("loop_bw_Hz"))}
    checks = {
        "spur_typical_le_-46dBc": spurs["typical"]["spur_dBc_at_pm1MHz_Kpush_10MHzV"] <= -46,
        "spur_worst_le_-40dBc": spurs["worst_ripple"]["spur_dBc_at_pm1MHz_Kpush_10MHzV"] <= -40,
        "keying_transient_lt_1kHz": df_out["Kpush_10MHzV_Hz"] < 1000,
        "startup_monotonic": mono["monotonic_within_1mV"],
        "startup_no_overshoot_gt_3p6V": st["v33_max"] <= 3.6,
        "startup_settles_3p3V": abs(st["v33_end"] - 3.3) < 0.05,
        "ac_and_transient_agree_within_6dB": abs(20 * math.log10(max(rip["vco_pp"], 1e-15) / p("boost_ripple_pp_V"))
                                                  - (ac["h1m"] + 20 * math.log10(8 / math.pi ** 2))) < 6,
    }
    out = {
        "status": "SIMULATED (ngspice 47) - BEHAVIORAL model, all regulator/bead/pushing parameters ASSUMED",
        "parameters": {k: {"value": v[0], "basis": v[1]} for k, v in PARAMS.items()},
        "ac_transfer_boost_to_vco_dB": {"100kHz": ac["h100k"], "1MHz": ac["h1m"], "2MHz": ac["h2m"], "3MHz": ac["h3m"]},
        "bead_cin_resonance": {"f_Hz": ac.get("respk_at"), "peak_transfer_dB": ac.get("respk"),
                               "note": "RK-30: bead + derated C_RFI1 resonance (75-150 kHz) is damped by C_DAMP1 + 0.15 ohm; corners in rk30_damping.json"},
        "ripple_transient": {"typical_50mVpp": {k: v * 1e3 for k, v in rip.items()},
                             "worst_150mVpp": {k: v * 1e3 for k, v in rip_w.items()}, "unit": "mV"},
        "supply_pushing_spurs": spurs,
        "keying_step": {"v5_dip_mV": dip5 * 1e3, "v33_vco_dip_mV": dip * 1e3, "freq_transient_output": df_out},
        "startup": {"v33_max_V": st["v33_max"], "v33_final_V": st["v33_end"], **mono},
        "checks": checks, "all_pass": all(checks.values()),
    }
    (RES / "power_rail_sim.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"Boost->VCO transfer: 1 MHz {ac['h1m']:.1f} dB, 100 kHz {ac['h100k']:.1f} dB; "
          f"bead/Cin resonance {ac.get('respk_at', float('nan'))/1e3:.1f} kHz at {ac.get('respk', float('nan')):.1f} dB")
    print(f"3V3 ripple at VCO: {rip['vco_pp']*1e6:.2f} uVpp (50 mVpp boost), {rip_w['vco_pp']*1e6:.2f} uVpp (150 mVpp)")
    print(f"Spur at +-1 MHz (Kpush 10 MHz/V): typ {spurs['typical']['spur_dBc_at_pm1MHz_Kpush_10MHzV']:.1f} dBc, "
          f"worst {spurs['worst_ripple']['spur_dBc_at_pm1MHz_Kpush_10MHzV']:.1f} dBc")
    print(f"Keying step: 5V dip {dip5*1e3:.1f} mV, 3V3 dip {dip*1e3:.3f} mV -> <= {df_out['Kpush_10MHzV_Hz']:.1f} Hz at output")
    print(f"Start-up: max {st['v33_max']:.3f} V, final {st['v33_end']:.3f} V, monotonic {mono['monotonic_within_1mV']}")
    print("CHECKS", checks)
    return 0 if out["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
