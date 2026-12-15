"""Rail-by-rail current budget and power-tree trade study (R-12, Master Brief 6.2 / V2.0.5).

Status of every result: CALCULATED from the parameters below. Nothing here is SIMULATED
(no SPICE installed) or MEASURED. Each input parameter carries its own status label:

  DATASHEET-EXCERPT   value from a datasheet excerpt (research/source_register.md), PDF not re-read
  ES-LISTING          value shown on the Electronic Source (es.co.th) product page, 2026-12-15;
                      the manufacturer datasheet has NOT been read -> treat as UNVERIFIED
  ASSUMED             engineering placeholder; must be replaced by datasheet or MEASURED value
  PROPOSED            design choice, not approved

design_parameters.json is only READ (Morse message/WPM via morse_timing, PLL loop bandwidth,
reference divider chain); power parameters live here until an ECR moves them there.

Equations (units: V, A, W, ohm, h):
  LDO     I_in = I_out + I_q ;  P_diss = (V_in - V_out) * I_out + V_in * I_q ;  T_j = T_a + P_diss * theta_JA
  switch  I_in = V_out * I_out / (eta * V_in)        (quiescent folded into eta)
  source  V_conv = V_bat - I_bat * R_series           (protection FET + PTC + wiring), solved by fixed point
  runtime t = E_usable / P_bat ;  E_usable = derate * C_rated * V_nominal

Run:  py calculations/power_budget.py   -> calculations/output/power_budget.json
"""
from __future__ import annotations

import json
import math

from params import P, ensure_output_dir, revision

# ----------------------------------------------------------------------------------------
# Parameters (value, status, source)
# ----------------------------------------------------------------------------------------


def _p(value, status, source=""):
    return {"value": value, "status": status, "source": source}


PARAMS = {
    # --- ADF4351 (S-10/S-11 excerpts, research/source_register.md) ---
    "adf4351_didd_aidd_mA": _p((21.0, 27.0), "DATASHEET-EXCERPT", "S-10/S-11 DIDD+AIDD typ/max"),
    "adf4351_ivco_mA": _p((70.0, 80.0), "DATASHEET-EXCERPT", "S-10/S-11 IVCO typ/max"),
    "adf4351_irfout_mA": _p((21.0, 26.0), "DATASHEET-EXCERPT", "S-10/S-11 IRFOUT typ/max (RF output enabled)"),
    "adf4351_sleep_mA": _p((0.007, 0.010), "DATASHEET-EXCERPT", "S-10/S-11 power-down 7/10 uA"),
    "adf4351_supply_range_V": _p((3.0, 3.6), "DATASHEET-EXCERPT", "S-10 AVDD/DVDD/VVCO range"),
    "adf4351_rfout_disabled_current_mA": _p((0.0, 0.0), "ASSUMED",
                                            "Assumes IRFOUT falls to ~0 with R4 DB5=0; only used for the "
                                            "'RF output disabled in standby' variant"),
    # --- other loads ---
    "tcxo_mA": _p((1.5, 2.0), "ASSUMED", "Epson TG2520SMN 32 MHz: datasheet not read; placeholder <= 2 mA"),
    "translator_mA": _p((0.05, 1.0), "ASSUMED",
                        "SN74LVC245A + SN74LVC1T45 static + 1 MHz SPI dynamic; datasheet not read"),
    "nano_mA": _p((25.0, 30.0), "ASSUMED",
                  "Arduino Nano (ATmega328P @16 MHz + USB-serial IC + power LED + D13 LED on SCK); "
                  "exact board variant OPEN (E-6)"),
    "pin_bias_mA": _p((10.0, 15.0), "ASSUMED",
                      "PIN/attenuator switch bias during key-down (reports/keying_trade_study.md option A); "
                      "~0 if an IC switch (SKY13373) is used"),
    "pa_mA": _p((30.0, 40.0), "ASSUMED", "Optional PA, key-down only (bias gated with KEY)"),
    "pa_rail_V": _p(5.0, "ASSUMED", "PA on the 5 V rail; 3.3 V variant would load the RF LDO"),
    "pa_fitted": _p(True, "ASSUMED", "Worst case: PA fitted (PA necessity study still OPEN)"),
    "misc_5v_mA": _p((1.0, 2.0), "ASSUMED", "pull-downs, UVLO divider, shaping op-amp/RC driver"),
    # --- battery / source ---
    "cell_capacity_Ah": _p(3.3, "ES-LISTING", "NCR18650GA rated 3300 mAh, ES 010203997"),
    "cell_nominal_V": _p(3.6, "ES-LISTING", "NCR18650GA nominal 3.6 V, ES 010203997"),
    "cell_max_V": _p(4.2, "ASSUMED", "Li-ion full-charge voltage; NCR18650GA datasheet not read"),
    "cell_discharge_cutoff_V": _p(2.5, "ASSUMED", "Typical Panasonic NCR18650GA cutoff; datasheet not read"),
    "uvlo_falling_V": _p(3.0, "PROPOSED", "System UVLO; > cell cutoff for margin and cycle life"),
    "uvlo_rising_V": _p(3.3, "PROPOSED", "Re-enable threshold (hysteresis vs cell IR rebound)"),
    "usable_capacity_fraction": _p(0.8, "ASSUMED", "Derating for ageing, temperature, UVLO at 3.0 V"),
    "r_series_ohm": _p((0.3, 0.6), "ASSUMED",
                       "typ/worst: reverse-polarity P-FET (AO3401, ES 85 mOhm max listing, higher at low Vgs) "
                       "+ PTC + holder/wiring"),
    "bench_V": _p(3.7, "PROPOSED", "Bench supply injected at the battery port so both modes share one path"),
    # --- regulators ---
    "boost_mcp1642b_eta": _p((0.88, 0.85), "ASSUMED",
                             "typ/worst at ~0.2 A out, Vin 3.0-4.2 V; ES listing shows 96 % peak only"),
    "boost_mcp1642b_fsw_Hz": _p(1.0e6, "ES-LISTING", "ES page '1MHz Fixed Frequency'; datasheet not read"),
    "boost_mcp1642b_rating_A": _p(1.0, "ES-LISTING", "ES page output current 1 A (Vin dependence not stated)"),
    "boost_mcp1642b_switch_limit_A": _p(1.8, "ASSUMED", "Recalled family value - UNVERIFIED, read MCP1642B/D datasheet"),
    "boost_mcp1642b_vin_max_V": _p(5.5, "ES-LISTING", "ES page Input Voltage (Max) 5.5 V"),
    "buckboost_bd8306_eta": _p((0.85, 0.80), "ASSUMED", "ES listing gives no efficiency"),
    "buckboost_bd8306_fsw_Hz": _p(1.0e6, "ES-LISTING", "ES page 1.0 MHz; datasheet not read"),
    "buckboost_bd8306_rating_A": _p(1.0, "ES-LISTING", "ES page 1 A; Vin 1.8-5.5 V, Vout 1.8-5.2 V"),
    "boost_mcp16251_switch_limit_A": _p(0.65, "ASSUMED", "Recalled family value - UNVERIFIED"),
    "fsw_tolerance_frac": _p(0.2, "ASSUMED", "Switching-frequency tolerance placeholder"),
    "ldo_dropout_V": _p((0.35, 0.60), "ASSUMED",
                        "LDL1117: 0.35 V typ from ES listing; 0.60 V worst is a placeholder"),
    "ldo_iq_mA": _p(0.5, "ASSUMED", "LDL1117 quiescent; datasheet not read"),
    "theta_ja_sot223_CW": _p(110.0, "ASSUMED", "SOT-223 on modest copper; datasheet/PCB dependent"),
    "t_ambient_C": _p(40.0, "ASSUMED", "Lab bench, enclosed board"),
    "tj_max_C": _p(125.0, "ASSUMED", "Typical LDO operating junction limit"),
    "intermediate_rail_B2_V": _p(3.7, "PROPOSED", "Option B2 buck-boost setpoint ahead of the RF LDO"),
    # --- start-up ---
    "c_5v_total_uF": _p(47.0, "ASSUMED", "boost output cap + Nano on-board caps"),
    "c_3v3_total_uF": _p(30.0, "ASSUMED", "LDO output + ADF4351/TCXO decoupling"),
    "soft_start_ms": _p(1.0, "ASSUMED", "MCP1642B soft-start time OPEN (datasheet)"),
    # --- supply noise (parametric only) ---
    "vco_pushing_Hz_per_V": _p(10.0e6, "ASSUMED", "ADF4351 VCO supply pushing NOT known - placeholder"),
    "boost_ripple_mVpp": _p(50.0, "ASSUMED", "boost output ripple placeholder"),
    "ldo_psrr_1MHz_dB": _p(20.0, "ASSUMED", "LDO PSRR at 1 MHz placeholder (typically poor at MHz)"),
    "supply_spur_target_dBc": _p(-50.0, "PROPOSED", "internal target, 10 dB inside R-08 -40 dBc"),
    "ptc_hold_derate": _p(0.8, "ASSUMED", "PTC hold-current derating at 40-50 C"),
}


def v(key):
    return PARAMS[key]["value"]


# Candidate regulators considered (rating flags). Ratings: ES listing where captured, else
# family nominal from part number -> UNVERIFIED until datasheet read.
LDO_CANDIDATES = {
    "LDL1117S33R": {"rating_A": 1.2, "status": "ES-LISTING", "package": "SOT-223"},
    "LM1117MPX-3.3": {"rating_A": 0.8, "status": "UNVERIFIED (family nominal)", "package": "SOT-223"},
    "MIC5219-3.3YM5": {"rating_A": 0.5, "status": "ES-LISTING '500mA peak'", "package": "SOT-23-5"},
    "BU33SD5WG": {"rating_A": 0.5, "status": "UNVERIFIED (family nominal)", "package": "SSOP5"},
    "AP2114HA-3.3": {"rating_A": 1.0, "status": "UNVERIFIED (family nominal)", "package": "SOT-89"},
    "MCP1702T-3302E/MB": {"rating_A": 0.25, "status": "UNVERIFIED (family nominal)", "package": "SOT-89"},
    "TPS76933DBVR": {"rating_A": 0.1, "status": "UNVERIFIED (family nominal)", "package": "SOT-23-5"},
}

# ----------------------------------------------------------------------------------------
# Load model
# ----------------------------------------------------------------------------------------
STATES = ("safe_off", "idle_locked_muted", "key_down")


def morse_duty() -> float:
    """Key-down duty of the course message at the default WPM (morse_timing golden reference)."""
    import morse_timing as mt
    return mt.golden()["duty_cycle"]


def adf4351_mA(state: str, idx: int, rfout_enabled_idle: bool = True) -> float:
    if state == "safe_off":
        return v("adf4351_sleep_mA")[idx]
    core = v("adf4351_didd_aidd_mA")[idx] + v("adf4351_ivco_mA")[idx]
    if state == "idle_locked_muted" and not rfout_enabled_idle:
        return core + v("adf4351_rfout_disabled_current_mA")[idx]
    return core + v("adf4351_irfout_mA")[idx]


def loads(state: str, idx: int, rfout_enabled_idle: bool = True, pa_fitted: bool | None = None) -> dict:
    """Load currents (mA) for one state; idx 0 = typical, 1 = maximum."""
    if state not in STATES:
        raise ValueError(f"unknown state {state}")
    pa_fitted = v("pa_fitted") if pa_fitted is None else pa_fitted
    kd = state == "key_down"
    return {
        "adf4351": adf4351_mA(state, idx, rfout_enabled_idle),
        "tcxo": v("tcxo_mA")[idx],
        "translator": v("translator_mA")[idx],
        "nano": v("nano_mA")[idx],
        "pin_bias": v("pin_bias_mA")[idx] if kd else 0.0,
        "pa": v("pa_mA")[idx] if (kd and pa_fitted) else 0.0,
        "misc_5v": v("misc_5v_mA")[idx],
    }


# ----------------------------------------------------------------------------------------
# Power-tree options. Each regulator: type, vout, input ('VIN' or upstream name), loads, eta/Iq
# ----------------------------------------------------------------------------------------

def _boost(eta_key="boost_mcp1642b_eta", rating=None, part="MCP1642B-50I/MS"):
    return {"type": "switcher", "part": part, "eta": v(eta_key), "rating_A": rating}


def options(pa_rail_V: float | None = None) -> dict:
    pa_rail = v("pa_rail_V") if pa_rail_V is None else pa_rail_V
    pa_on_5v = pa_rail >= 4.5
    five_v_loads = ["nano", "pin_bias", "misc_5v"] + (["pa"] if pa_on_5v else [])
    rf_extra = [] if pa_on_5v else ["pa"]
    ldo = {"type": "ldo", "part": "LDL1117S33R", "iq_mA": v("ldo_iq_mA"), "rating_A": 1.2}
    return {
        "A": {
            "title": "Boost 5 V (MCP1642B-50) -> Nano 5 V pin; one LDO 5->3.3 V for RF + logic",
            "regs": {
                "BOOST_5V0": {**_boost(rating=v("boost_mcp1642b_rating_A")), "vout": 5.0, "input": "VIN",
                              "loads": five_v_loads},
                "LDO_3V3": {**ldo, "vout": 3.3, "input": "BOOST_5V0",
                            "loads": ["adf4351", "tcxo", "translator"] + rf_extra},
            },
            "fsw_Hz": v("boost_mcp1642b_fsw_Hz"),
        },
        "B1": {
            "title": "Buck-boost 3.3 V (BD8306) feeds everything directly, Nano at 3.3 V",
            "regs": {
                "BB_3V3": {"type": "switcher", "part": "BD8306MUV-E2", "eta": v("buckboost_bd8306_eta"),
                           "rating_A": v("buckboost_bd8306_rating_A"), "vout": 3.3, "input": "VIN",
                           "loads": ["adf4351", "tcxo", "translator", "nano", "pin_bias", "misc_5v", "pa"]},
            },
            "fsw_Hz": v("buckboost_bd8306_fsw_Hz"),
        },
        "B2": {
            "title": "Buck-boost 3.7 V (BD8306) -> LDO 3.3 V RF; separate boost 5 V for Nano",
            "regs": {
                "BB_3V7": {"type": "switcher", "part": "BD8306MUV-E2", "eta": v("buckboost_bd8306_eta"),
                           "rating_A": v("buckboost_bd8306_rating_A"), "vout": v("intermediate_rail_B2_V"),
                           "input": "VIN", "loads": []},
                "LDO_3V3_RF": {**ldo, "vout": 3.3, "input": "BB_3V7",
                               "loads": ["adf4351", "tcxo", "translator"] + rf_extra},
                "BOOST_5V0": {**_boost(rating=v("boost_mcp1642b_rating_A")), "vout": 5.0, "input": "VIN",
                              "loads": five_v_loads},
            },
            "fsw_Hz": v("buckboost_bd8306_fsw_Hz"),
        },
        "C": {
            "title": "Boost 5 V (MCP1642B-50) -> Nano; LDO_RF 5->3.3 V (ADF4351+TCXO); LDO_LOGIC 5->3.3 V",
            "regs": {
                "BOOST_5V0": {**_boost(rating=v("boost_mcp1642b_rating_A")), "vout": 5.0, "input": "VIN",
                              "loads": five_v_loads},
                "LDO_3V3_RF": {**ldo, "vout": 3.3, "input": "BOOST_5V0", "loads": ["adf4351", "tcxo"] + rf_extra},
                "LDO_3V3_LOGIC": {"type": "ldo", "part": "MCP1702T-3302E/MB (or MIC5219-3.3)", "iq_mA": 0.002,
                                  "rating_A": 0.25, "vout": 3.3, "input": "BOOST_5V0", "loads": ["translator"]},
            },
            "fsw_Hz": v("boost_mcp1642b_fsw_Hz"),
        },
        "D_reject": {
            "title": "Baseline (reject check): LDO 3.3 V directly from the cell; Nano needs 5 V boost anyway",
            "regs": {
                "LDO_3V3_FROM_CELL": {**ldo, "vout": 3.3, "input": "VIN",
                                      "loads": ["adf4351", "tcxo", "translator"] + rf_extra},
                "BOOST_5V0": {**_boost(rating=v("boost_mcp1642b_rating_A")), "vout": 5.0, "input": "VIN",
                              "loads": five_v_loads},
            },
            "fsw_Hz": v("boost_mcp1642b_fsw_Hz"),
        },
    }


# ----------------------------------------------------------------------------------------
# Core equations
# ----------------------------------------------------------------------------------------

def ldo_dissipation_W(v_in: float, v_out: float, i_out_A: float, iq_A: float = 0.0) -> float:
    if v_in < v_out:
        raise ValueError("LDO input below output - cannot regulate")
    return (v_in - v_out) * i_out_A + v_in * iq_A


def switcher_input_current_A(v_out: float, i_out_A: float, eta: float, v_in: float) -> float:
    if not (0 < eta <= 1) or v_in <= 0:
        raise ValueError("eta must be in (0,1] and v_in > 0")
    return v_out * i_out_A / (eta * v_in)


def junction_temp_C(p_W: float, theta_CW: float | None = None, t_a: float | None = None) -> float:
    theta = v("theta_ja_sot223_CW") if theta_CW is None else theta_CW
    ta = v("t_ambient_C") if t_a is None else t_a
    return ta + p_W * theta


def runtime_h(p_bat_W: float, capacity_Ah: float | None = None, v_nom: float | None = None,
              derate: float | None = None) -> float:
    c = v("cell_capacity_Ah") if capacity_Ah is None else capacity_Ah
    vn = v("cell_nominal_V") if v_nom is None else v_nom
    d = v("usable_capacity_fraction") if derate is None else derate
    if p_bat_W <= 0:
        raise ValueError("power must be > 0")
    return d * c * vn / p_bat_W


def solve_tree(option: dict, load_mA: dict, v_src: float, worst: bool) -> dict:
    """Return per-regulator output/input currents and the source current (A)."""
    regs = option["regs"]
    k = 1 if worst else 0
    r_series = v("r_series_ohm")[k]
    i_src = 0.0
    res = {}
    for _ in range(60):  # fixed point on series-resistance drop
        v_conv = v_src - i_src * r_series
        if v_conv <= 0:
            raise ValueError("source collapsed (series drop)")
        res = {}

        def eval_reg(name):
            if name in res:
                return res[name]
            r = regs[name]
            i_out = sum(load_mA[x] for x in r["loads"]) / 1000.0
            for child, cr in regs.items():
                if cr["input"] == name:
                    i_out += eval_reg(child)["i_in_A"]
            v_in = v_conv if r["input"] == "VIN" else regs[r["input"]]["vout"]
            if r["type"] == "ldo":
                iq = r["iq_mA"] / 1000.0
                i_in = i_out + iq
                headroom = v_in - r["vout"]
                p = (v_in - r["vout"]) * i_out + v_in * iq if headroom > 0 else None
                out = {"type": "ldo", "part": r["part"], "v_in": v_in, "v_out": r["vout"], "i_out_A": i_out,
                       "i_in_A": i_in, "headroom_V": headroom, "p_diss_W": p,
                       "tj_C": junction_temp_C(p) if headroom > 0 else None,
                       "rating_A": r["rating_A"]}
            else:
                eta = r["eta"][k]
                i_in = switcher_input_current_A(r["vout"], i_out, eta, v_in)
                out = {"type": "switcher", "part": r["part"], "v_in": v_in, "v_out": r["vout"], "eta": eta,
                       "i_out_A": i_out, "i_in_A": i_in, "p_loss_W": r["vout"] * i_out * (1 / eta - 1),
                       "rating_A": r["rating_A"]}
            res[name] = out
            return out

        for name in regs:
            eval_reg(name)
        new_i = sum(res[n]["i_in_A"] for n, r in regs.items() if r["input"] == "VIN")
        if abs(new_i - i_src) < 1e-9:
            break
        i_src = new_i
    return {"regs": res, "i_src_A": i_src, "p_src_W": i_src * v_src,
            "v_conv": v_src - i_src * r_series, "r_series_ohm": r_series}


def ldo_headroom_check(option: dict, v_src_min: float) -> list[dict]:
    """Headroom of every LDO at minimum source voltage vs dropout (typ/worst)."""
    out = []
    regs = option["regs"]
    for name, r in regs.items():
        if r["type"] != "ldo":
            continue
        v_in = v_src_min if r["input"] == "VIN" else regs[r["input"]]["vout"]
        h = v_in - r["vout"]
        dt, dw = v("ldo_dropout_V")
        out.append({"ldo": name, "v_in_min_V": v_in, "headroom_V": round(h, 4),
                    "dropout_typ_V": dt, "dropout_worst_V": dw,
                    "ok_typ": h >= dt, "ok_worst": h >= dw,
                    "verdict": "OK" if h >= dw else ("MARGINAL" if h >= dt else "FAIL - cannot regulate")})
    return out


def boost_output_capability_A(v_in: float, v_out: float, i_switch_A: float, eta: float,
                              ripple_frac: float = 0.2) -> float:
    """Approximate boost output-current capability (CCM): I_out = (I_lim - dI/2) * eta*V_in/V_out."""
    return (i_switch_A * (1 - ripple_frac / 2)) * eta * v_in / v_out


def switcher_harmonic_check(fsw_Hz: float, f_carrier: float, tol_frac: float, loop_bw_Hz: float) -> dict:
    n = round(f_carrier / fsw_Hz)
    nearest = n * fsw_Hz
    f_lo, f_hi = fsw_Hz * (1 - tol_frac), fsw_Hz * (1 + tol_frac)
    # Can some harmonic n*f (f within tolerance) land exactly on the carrier?
    n_min, n_max = math.ceil(f_carrier / f_hi), math.floor(f_carrier / f_lo)
    return {
        "fsw_Hz": fsw_Hz, "nearest_harmonic_n": n, "nearest_harmonic_Hz": nearest,
        "offset_from_carrier_Hz": nearest - f_carrier,
        "harmonic_can_hit_carrier_within_tolerance": n_max >= n_min,
        "fsw_over_loop_bw": fsw_Hz / loop_bw_Hz,
        "note": "fsw >> loop BW: the PLL does not suppress supply-induced VCO modulation at fsw; "
                "spur at +/-fsw from carrier set by ripple x pushing / N_out. PFM/burst mode at light load "
                "(if any) could put energy inside the loop BW - OPEN until datasheet read.",
    }


def supply_spur_estimate(ripple_mVpp: float, psrr_dB: float, pushing_Hz_per_V: float, fm_Hz: float,
                         out_div: int) -> dict:
    """Narrow-band FM spur at the RF output from residual ripple on the VCO supply (parametric)."""
    v_pk = ripple_mVpp / 2 / 1000.0 * 10 ** (-psrr_dB / 20)
    dev_rf = pushing_Hz_per_V * v_pk / out_div
    beta = dev_rf / fm_Hz
    spur = 20 * math.log10(beta / 2) if beta > 0 else -math.inf
    return {"ripple_at_vco_mVpk": v_pk * 1000, "deviation_at_rf_Hz": dev_rf, "beta": beta, "spur_dBc": spur}


def max_ripple_for_spur_mVpk(target_dBc: float, pushing_Hz_per_V: float, fm_Hz: float, out_div: int) -> float:
    beta = 2 * 10 ** (target_dBc / 20)
    return beta * fm_Hz * out_div / pushing_Hz_per_V * 1000.0


def startup_estimate(option_key: str = "C") -> dict:
    """Capacitor-charging inrush during soft start (ASSUMED caps and soft-start)."""
    t = v("soft_start_ms") / 1000.0
    i5 = v("c_5v_total_uF") * 1e-6 * 5.0 / t
    i3 = v("c_3v3_total_uF") * 1e-6 * 3.3 / t
    ld = loads("idle_locked_muted", 1)  # Nano boots; ADF4351 reaches locked state shortly after
    i_5v_rail = (sum(ld[x] for x in ("nano", "misc_5v")) / 1000.0 + i5 + i3
                 + sum(ld[x] for x in ("adf4351", "tcxo", "translator")) / 1000.0)
    eta = v("boost_mcp1642b_eta")[1]
    v_min = v("uvlo_rising_V")
    i_bat = switcher_input_current_A(5.0, i_5v_rail, eta, v_min)
    return {"status": "CALCULATED with ASSUMED caps/soft-start; hot-plug inrush into input caps OPEN (measure)",
            "option": option_key, "i_charge_5v_caps_A": i5, "i_charge_3v3_caps_A": i3,
            "i_5v_rail_peak_A": i_5v_rail, "i_bat_peak_at_uvlo_rising_A": i_bat, "v_bat_V": v_min}


# ----------------------------------------------------------------------------------------
# Report assembly
# ----------------------------------------------------------------------------------------

def rail_budget(option_key: str = "C") -> dict:
    """Per-rail current table (mA) per state, typ and max, for the chosen option."""
    opt = options()[option_key]
    out = {}
    duty = morse_duty()
    for rname, r in opt["regs"].items():
        row = {}
        for st in STATES:
            for idx, lab in ((0, "typ"), (1, "max")):
                ld = loads(st, idx)
                row[f"{st}_{lab}_mA"] = round(sum(ld[x] for x in r["loads"]), 3)
        for lab in ("typ", "max"):
            row[f"message_avg_{lab}_mA"] = round(row[f"idle_locked_muted_{lab}_mA"] + duty * (
                row[f"key_down_{lab}_mA"] - row[f"idle_locked_muted_{lab}_mA"]), 3)
        out[rname] = {"loads": r["loads"], "v_out": r["vout"], **row}
    return out


def evaluate_option(key: str, opt: dict) -> dict:
    duty = morse_duty()
    vb_min, vb_nom, vb_max = v("uvlo_falling_V"), v("cell_nominal_V"), v("cell_max_V")
    res = {"title": opt["title"]}
    try:
        typ = {st: solve_tree(opt, loads(st, 0), vb_nom, worst=False) for st in STATES}
        res["battery_current_typ_at_nominal_mA"] = {st: round(typ[st]["i_src_A"] * 1e3, 2) for st in STATES}
        p_idle, p_kd = typ["idle_locked_muted"]["p_src_W"], typ["key_down"]["p_src_W"]
        p_msg = p_idle + duty * (p_kd - p_idle)
        res["battery_current_typ_at_nominal_mA"]["message_avg"] = round(p_msg / vb_nom * 1e3, 2)
        res["battery_power_typ_W"] = {"idle": round(p_idle, 4), "key_down": round(p_kd, 4),
                                      "message_avg": round(p_msg, 4)}
        res["runtime_h_typ"] = {"idle": round(runtime_h(p_idle), 2), "message_continuous": round(runtime_h(p_msg), 2),
                                "key_down_continuous": round(runtime_h(p_kd), 2)}
        worst = {vb: solve_tree(opt, loads("key_down", 1), vb, worst=True) for vb in (vb_min, vb_nom, vb_max)}
        res["battery_current_worst_keydown_mA"] = {f"{vb:.2f}V": round(w["i_src_A"] * 1e3, 1)
                                                   for vb, w in worst.items()}
        res["battery_current_worst_keydown_at_cutoff_mA"] = round(
            solve_tree(opt, loads("key_down", 1), v("cell_discharge_cutoff_V"), worst=True)["i_src_A"] * 1e3, 1)
        res["runtime_h_worst_keydown_continuous"] = round(runtime_h(worst[vb_min]["p_src_W"]), 2)
        w = worst[vb_min]["regs"]
        res["regulators_worst"] = {n: {kk: (round(x, 4) if isinstance(x, float) else x) for kk, x in r.items()}
                                   for n, r in w.items()}
        tw = typ["key_down"]["regs"]
        res["overall_efficiency_typ_keydown"] = round(
            sum(loads("key_down", 0)[x] / 1000.0 * r["vout"] for r in opt["regs"].values() for x in r["loads"])
            / typ["key_down"]["p_src_W"], 3)
        flags = []
        for n, r in w.items():
            if r["rating_A"] is not None and r["i_out_A"] > r["rating_A"]:
                flags.append(f"{n} ({r['part']}): worst I_out {r['i_out_A']:.3f} A > rating {r['rating_A']} A")
            if r["type"] == "ldo" and r.get("tj_C") is not None and r["tj_C"] > v("tj_max_C") - 25:
                flags.append(f"{n}: Tj {r['tj_C']:.0f} C within 25 C of limit")
        res["rating_flags"] = flags
        res["ldo_dissipation_typ_keydown_W"] = {n: (round(r["p_diss_W"], 4) if r["p_diss_W"] is not None else None)
                                                for n, r in tw.items() if r["type"] == "ldo"}
        v_conv_min = worst[vb_min]["v_conv"]
    except ValueError as exc:
        res["error"] = str(exc)
        v_conv_min = vb_min
    res["ldo_headroom_at_uvlo"] = ldo_headroom_check(opt, v_conv_min)
    res["ldo_headroom_at_cell_cutoff"] = ldo_headroom_check(opt, v("cell_discharge_cutoff_V"))
    res["switcher_count"] = sum(1 for r in opt["regs"].values() if r["type"] == "switcher")
    res["ldo_headroom_ok_worst_at_uvlo"] = all(h["ok_worst"] for h in res["ldo_headroom_at_uvlo"])
    res["notes"] = OPTION_NOTES.get(key, [])
    return res


OPTION_NOTES = {
    "A": ["Translator shares the RF LDO: SPI edges couple into the PLL supply (minor).",
          "LDO post-regulates the 1 MHz boost ripple; add ferrite/LC pi-filter before the LDO (PSRR at MHz weak)."],
    "B1": ["ATmega328P at 16 MHz is outside its speed grade at 3.3 V (recalled ~3.8 V needed - UNVERIFIED): "
           "Nano 5 V-pin use at 3.3 V not acceptable without clock change -> REJECT for the Nano.",
           "PLL fed directly from a switcher with no post-regulation: highest spur risk -> REJECT."],
    "B2": ["Two switchers (BD8306 + MCP1642B) -> two 1 MHz spur sources, more parts.",
           "LDO headroom 0.4 V vs 0.35 V typ / 0.60 V ASSUMED worst dropout -> MARGINAL.",
           "Best battery efficiency of the acceptable-noise options."],
    "C": ["Same battery current as A (the logic LDO adds ~uA).",
          "RF LDO feeds only ADF4351 + TCXO: logic edges kept off the PLL rail; separate star point.",
          "5 V -> 3.3 V gives 1.7 V headroom independent of battery state; costs ~0.2 W in the LDO."],
    "D_reject": ["LDO straight from the cell cannot regulate 3.3 V below ~3.65-3.9 V cell voltage "
                 "(dropout + series drop) -> REJECT (SKILL worked check)."],
}


def ldo_candidate_flags(i_rf_worst_A: float) -> dict:
    return {k: {**d, "worst_rf_budget_A": round(i_rf_worst_A, 4),
                "verdict": "OK" if d["rating_A"] >= 1.5 * i_rf_worst_A else
                ("MARGINAL (<1.5x)" if d["rating_A"] >= i_rf_worst_A else "FLAG - rating below budget")}
            for k, d in LDO_CANDIDATES.items()}


def boost_candidate_flags(i_5v_worst_A: float) -> dict:
    out = {}
    for part, ilim_key, eta_key in (("MCP1642B-50I/MS", "boost_mcp1642b_switch_limit_A", "boost_mcp1642b_eta"),
                                    ("MCP16251T-I/CH", "boost_mcp16251_switch_limit_A", "boost_mcp1642b_eta")):
        caps = {f"{vin:.1f}V": round(boost_output_capability_A(vin, 5.0, v(ilim_key), v(eta_key)[1]), 3)
                for vin in (v("cell_discharge_cutoff_V"), v("uvlo_falling_V"), v("cell_nominal_V"))}
        cmin = min(caps.values())
        out[part] = {"switch_limit_A": v(ilim_key), "switch_limit_status": PARAMS[ilim_key]["status"],
                     "capability_A": caps, "worst_5v_budget_A": round(i_5v_worst_A, 4),
                     "verdict": "OK" if cmin >= 1.5 * i_5v_worst_A else
                     ("MARGINAL (<1.5x)" if cmin >= i_5v_worst_A else "FLAG - below budget")}
    return out


def protection_sizing(i_bat_worst_A: float) -> dict:
    need = i_bat_worst_A / v("ptc_hold_derate")
    ptcs = {"MF-MSMF050-2 (1812, 0.5 A hold, 15 V, ES 0141-0346-8)": 0.5,
            "RXEF075 (radial, 0.75 A hold, 72 V, ES 0214-0097-1)": 0.75,
            "RUEF135 (radial, 1.35 A hold, 30 V, ES 0214-0087-7)": 1.35}
    fet_r = 0.085
    return {"status": "CALCULATED; PTC/FET data from ES listing (datasheets not read)",
            "i_bat_worst_steady_A": round(i_bat_worst_A, 4),
            "ptc_hold_required_A": round(need, 4),
            "ptc_options": {k: ("OK" if h >= need else "TOO SMALL") for k, h in ptcs.items()},
            "reverse_fet_AO3401_loss_W_at_85mOhm": round(i_bat_worst_A ** 2 * fet_r, 5),
            "reverse_fet_drop_V": round(i_bat_worst_A * fet_r, 4),
            "uvlo_falling_V": v("uvlo_falling_V"), "uvlo_rising_V": v("uvlo_rising_V"),
            "uvlo_candidates_ES": ["LP3470M5-3.08/NOPB (3.08 V, ES 0086-0806-6, 1134 pcs)",
                                   "MCP1321T-29LE/OT (2.9 V, ES 0035-1028-7, 1866 pcs)"]}


def build() -> dict:
    duty = morse_duty()
    opts = options()
    evals = {k: evaluate_option(k, o) for k, o in opts.items()}
    budget = rail_budget("C")
    budget_A = rail_budget("A")
    i_rf_worst = budget["LDO_3V3_RF"]["key_down_max_mA"] / 1000.0 + v("ldo_iq_mA") / 1000.0
    i_5v_worst = evals["C"]["regulators_worst"]["BOOST_5V0"]["i_out_A"]
    loop_bw = P("synthesizer", "loop_bandwidth_Hz")
    out_div = int(P("synthesizer", "output_divider"))
    fc = P("carrier", "f_carrier_Hz")
    spur = supply_spur_estimate(v("boost_ripple_mVpp"), v("ldo_psrr_1MHz_dB"), v("vco_pushing_Hz_per_V"),
                                v("boost_mcp1642b_fsw_Hz"), out_div)
    load_tables = {st: {lab: loads(st, i) for i, lab in ((0, "typ"), (1, "max"))} for st in STATES}
    adf_idle_rf_off = {lab: adf4351_mA("idle_locked_muted", i, rfout_enabled_idle=False)
                       for i, lab in ((0, "typ"), (1, "max"))}
    no_pa = {st: round(solve_tree(opts["C"], loads(st, 0, pa_fitted=False), v("cell_nominal_V"), False)
                       ["i_src_A"] * 1e3, 2) for st in STATES}
    bench = {st: round(solve_tree(opts["C"], loads(st, 0), v("bench_V"), False)["i_src_A"] * 1e3, 2)
             for st in STATES}
    bench_worst = solve_tree(opts["C"], loads("key_down", 1), v("bench_V"), True)["i_src_A"]
    return {
        "status": "CALCULATED (not SIMULATED, not MEASURED). Load currents other than ADF4351 are ASSUMED.",
        "parameter_revision_design_parameters": revision(),
        "script": "calculations/power_budget.py",
        "parameters": PARAMS,
        "morse_key_down_duty": duty,
        "states_definition": {
            "safe_off": "Nano running, ADF4351 CE low (power-down), switch off, PA off",
            "idle_locked_muted": "PLL locked, RFOUT enabled, muted by RF switch (bias 0), PA bias off",
            "key_down": "idle + PIN-switch bias + PA (if fitted)",
            "message_avg": "idle + duty*(key_down - idle), duty from morse_timing golden reference",
            "worst_case_tx": "key_down with all max currents, worst eta, R_series worst, at UVLO 3.0 V",
        },
        "load_currents_mA": load_tables,
        "adf4351_total_mA": {"typ": adf4351_mA("key_down", 0), "max": adf4351_mA("key_down", 1)},
        "adf4351_idle_rfout_disabled_variant_mA": adf_idle_rf_off,
        "rail_budget_option_C_mA": budget,
        "rail_budget_option_A_mA": budget_A,
        "options": evals,
        "option_C_battery_current_without_PA_typ_mA": no_pa,
        "bench_mode_option_C": {"bench_V": v("bench_V"), "i_typ_mA": bench,
                                "i_worst_keydown_mA": round(bench_worst * 1e3, 1),
                                "suggested_current_limit_mA": round(1.3 * bench_worst * 1e3 + 0.5, -1)},
        "ldo_candidates_vs_rf_rail": ldo_candidate_flags(i_rf_worst),
        "boost_candidates_vs_5v_rail": boost_candidate_flags(i_5v_worst),
        "ldo_5v_to_3v3_headroom_V": round(5.0 - 3.3, 3),
        "startup": startup_estimate("C"),
        "protection": protection_sizing(evals["C"]["battery_current_worst_keydown_mA"]
                                        [f"{v('uvlo_falling_V'):.2f}V"] / 1000.0),
        "switcher_spur_check": switcher_harmonic_check(v("boost_mcp1642b_fsw_Hz"), fc, v("fsw_tolerance_frac"),
                                                       loop_bw),
        "supply_spur_parametric": {
            "status": "CALCULATED from ASSUMED pushing/ripple/PSRR - indicative only, OPEN",
            **spur,
            "max_ripple_at_vco_for_target_mVpk": max_ripple_for_spur_mVpk(
                v("supply_spur_target_dBc"), v("vco_pushing_Hz_per_V"), v("boost_mcp1642b_fsw_Hz"), out_div)},
    }


def main() -> dict:
    r = build()
    path = ensure_output_dir() / "power_budget.json"
    path.write_text(json.dumps(r, indent=1, default=str), encoding="utf-8")
    c = r["options"]["C"]
    print(f"Morse key-down duty {r['morse_key_down_duty']:.3f}")
    print(f"ADF4351 {r['adf4351_total_mA']['typ']:.0f}/{r['adf4351_total_mA']['max']:.0f} mA typ/max")
    for k, e in r["options"].items():
        if "error" in e:
            print(f"Option {k}: ERROR {e['error']}")
            continue
        print(f"Option {k}: I_bat typ @3.6 V {e['battery_current_typ_at_nominal_mA']}  "
              f"worst KD {e['battery_current_worst_keydown_mA']}  runtime {e['runtime_h_typ']}  "
              f"flags {e['rating_flags']}")
    print("Option C LDO P_diss typ KD:", c["ldo_dissipation_typ_keydown_W"])
    print(f"Wrote {path}")
    return r


if __name__ == "__main__":
    main()
