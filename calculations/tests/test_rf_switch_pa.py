"""Tests for rf_switch.py and pa_study.py (CALCULATED models - checks of maths and design rules)."""
import math
import re
from pathlib import Path

import numpy as np
import pytest

import pa_study as pa
import rf_switch as sw

F0 = sw.F0
DN = sw.DIODE_1N4148W["nominal"]


# ------------------------------------------------------------------ rf_switch: element models
def test_diode_impedance_limits():
    z_on = sw.diode_z(F0, 20.0, DN)
    assert z_on.real == pytest.approx(DN["Rb"] + DN["K"] / 20.0, rel=0.02)
    assert z_on.imag == pytest.approx(2 * math.pi * F0 * DN["Ls"], rel=0.05)
    z_off = sw.diode_z(F0, 0.0, DN)
    assert z_off.imag == pytest.approx(-1 / (2 * math.pi * F0 * DN["Cj"]) + 2 * math.pi * F0 * DN["Ls"], rel=1e-6)


def test_series_element_closed_form():
    z = 100.0 - 25j
    s = sw.chain_s([sw._abcd_series(np.array([z]))])
    assert s["S21"][0] == pytest.approx(2 * 50 / (2 * 50 + z))
    y = 1 / (10.0 + 5j)
    s = sw.chain_s([sw._abcd_shunt(np.array([y]))])
    assert s["S21"][0] == pytest.approx(2 / (2 + 50 * y))


@pytest.mark.parametrize("topo", list(sw.TOPOLOGIES))
@pytest.mark.parametrize("i_ser,i_sh", [(0.0, 20.0), (5.0, 12.0), (25.0, 0.0)])
def test_numpy_chain_matches_scikit_rf_cascade(topo, i_ser, i_sh):
    f = np.linspace(50e6, 1.5e9, 21)
    s = sw.chain_s(sw.element_abcds(topo, i_ser, i_sh, DN, f))
    n = sw.switch_network(topo, i_ser, i_sh, DN, f)
    np.testing.assert_allclose(n.s[:, 1, 0], s["S21"], rtol=1e-9, atol=1e-12)
    np.testing.assert_allclose(n.s[:, 0, 0], s["S11"], rtol=1e-9, atol=1e-12)


def test_switch_is_passive_and_reciprocal():
    f = np.linspace(10e6, 1.5e9, 50)
    n = sw.switch_network("PI2", 10.0, 8.0, DN, f)
    assert np.allclose(n.s[:, 0, 1], n.s[:, 1, 0])
    assert np.all(abs(n.s[:, 0, 0]) ** 2 + abs(n.s[:, 1, 0]) ** 2 <= 1 + 1e-9)


# ------------------------------------------------------------------ rf_switch: design rules
@pytest.fixture(scope="module")
def table():
    return sw.topology_table()


def test_proposed_topology_meets_isolation_and_il(table):
    topo = sw.choose_topology(table)
    assert topo == "PI2"
    need = -sw.KEY_OFF_TARGET_dBc + sw.ISO_MARGIN_dB
    assert table[topo]["worst"]["isolation_dB"] >= need
    assert table[topo]["nominal"]["IL_on_dB"] <= sw.P("rf_chain_assumptions", "switch_il_dB")
    assert table[topo]["worst"]["monotonic"] and table[topo]["nominal"]["monotonic"]


def test_single_section_fails_worst_case(table):
    need = -sw.KEY_OFF_TARGET_dBc + sw.ISO_MARGIN_dB
    for t in ("SS", "PI"):
        assert table[t]["worst"]["isolation_dB"] < need


def test_coupling_floor_power_sum():
    assert sw.with_floor_db(-200.0) == pytest.approx(-60.0, abs=1e-6)
    assert sw.with_floor_db(-60.0) == pytest.approx(-60.0 + 10 * math.log10(2), abs=1e-6)


def test_firmware_table_matches_header():
    """ECR-020: with no MEASURED curve the header is the minimax LUT (envelope_lut_minimax_SIMULATED.json);
    sw.firmware_table() is the legacy 20-tick code ramp, identical to gen_headers.ramp_table(5.0) (history)."""
    root = Path(__file__).resolve().parents[2]
    import sys
    sys.path.insert(0, str(root / "firmware" / "tools"))
    import envelope_calibration as ec
    import gen_headers as gh
    h = (root / "firmware" / "cw_tx" / "envelope_table.h").read_text()
    vals = [int(v) for v in re.search(r"ENV_RAMP_UP\[[^\]]*\][^{]*\{([^}]*)\}", h).group(1).split(",") if v.strip()]
    import json
    if (root / "firmware" / "calibration" / "switch_attenuation.csv").exists():
        assert vals == ec.predistorted_table(len(vals), ec.load_curve(root / "firmware/calibration/switch_attenuation.csv"))
    else:
        mm = json.loads((root / "firmware/calibration/envelope_lut_minimax_SIMULATED.json").read_text(encoding="utf-8"))
        assert vals == mm["lut"]
    assert sw.firmware_table().tolist() == gh.ramp_table(5.0)


def test_steering_pair_complementary_and_failsafe():
    v = sw.v_ctl_of_code(np.array([0, 128, 255]))
    i1, i2 = sw.steering(v)
    tail = (i1 + i2)
    assert np.all(np.diff(i1) > 0) and np.all(np.diff(i2) < 0)
    assert i1[0] < 1e-3                 # code 0 (or Hi-Z pin + pull-down): series diode off -> key-off
    assert i2[0] > 15.0                 # shunts hard on
    assert i2[-1] < 0.1 and i1[-1] > 20.0
    assert np.all((tail > 15) & (tail < 30))


def test_filter_dc_and_pwm_attenuation():
    num, den, k, off = sw.filter_coeffs()
    d = sw.DRIVER
    # independent DC check with V_pwm = 5 V by nodal solve
    g1, ga, gb, gc = 1 / d["R1"], 1 / d["Ra"], 1 / d["Rb"], 1 / d["Rc"]
    G = np.array([[g1 + ga, -ga], [-ga, ga + gb + gc]])
    v = np.linalg.solve(G, [5.0 * g1, 5.0 * gb])
    assert off + 5.0 * k == pytest.approx(v[1], rel=1e-9)
    m = sw.filter_metrics()
    assert m["atten_at_pwm_dB"] <= -70                      # >= 70 dB PWM attenuation kept after re-scaling
    assert abs(m["f0_Hz"] / 1080 - 1) < 0.10                # ~1.08 kHz corner kept (within 10 %)
    vref, _ = sw.vref_thevenin()
    assert m["V_ctl_range_V"][0] < vref - 0.45 and m["V_ctl_range_V"][1] > vref + 0.4


def test_driver_values_are_es_stocked():
    d = sw.DRIVER
    stocked_R = {10.0, 22.0, 49.9, 330.0, 680.0, 1000.0, 1200.0, 2200.0, 4700.0}   # ES-verified 0603 1 % values
    for k in ("R1", "Ra", "Rb", "Rc", "Rr1", "Rr2", "Re", "RT", "R_pu", "R_bleed"):
        assert d[k] in stocked_R, k
    assert d["C1"] in (470e-9,) and d["C2"] in (330e-9,)
    assert sw.PASSIVE["L_rfc"] == 560e-9 and sw.PASSIVE["rfc_srf"] == 270e6
    mpns = " ".join(p[4] for p in sw.ES_PARTS_SWITCH)
    for mpn in ("MMBT2222ALT1G", "LQW2BASR56J00L", "0805B474K500CT", "0805B334K500CT", "1N4148W"):
        assert mpn in mpns


def test_driver_headroom_and_currents():
    on, off = sw.driver_static(255), sw.driver_static(0)
    assert on["Vce_Q1_V"] >= 1.5                            # was 0.86 V (SIMULATED) in P0.1
    assert off["Vce_Q2_V"] >= 1.2
    assert 22 < on["I_series_mA"] < 27 and off["I_shunt_total_mA"] > 15
    assert 1.0 <= on["shunt_reverse_bias_V"] <= 2.0
    p01 = sw.driver_static(255, sw.DRIVER_P01)
    assert p01["Vce_Q1_V"] < 1.0                            # the P0.1 problem is reproduced by the same model


def test_vsh_and_shunt_state():
    assert sw.v_sh(0.0) == pytest.approx(5.0 - 2 * 0.665, abs=0.08)
    assert sw.v_sh(18.0) < sw.v_sh(0.0)
    assert float(sw.v_sh(0.0, sw.DRIVER_P01)) == 5.0
    # pull-up takes the residual Q2 current: reverse-biased, zero diode current, reduced Cj
    i_d, cj = sw.shunt_state(0.01, DN, 1.3, 4700.0)
    assert float(i_d) == pytest.approx(0.0, abs=1e-9) and float(cj) < DN["Cj"] * 0.75
    i_d, cj = sw.shunt_state(6.0, DN, 1.3, 4700.0)
    assert 5.4 < float(i_d) < 5.8 and float(cj) == pytest.approx(DN["Cj"])


def test_rfc_560nH_srf_and_current():
    c = sw.rfc_check()
    assert c["f0_over_SRF"] < 0.6 and c["current_margin_x"] > 5
    assert c["|Z|_ohm"]["1f0"] > 500                          # still a good choke at f0
    il = sw.chain_s(sw.element_abcds("PI2", *sw.steering(np.array([sw.v_ctl_of_code(255)])), DN, F0))["S21"]
    assert -20 * np.log10(abs(il[0])) <= 1.1


def test_predistortion_and_edges():
    cur = sw.transfer_vs_vctl("PI2", DN)
    lut = sw.predistortion_table(cur)
    assert lut[-1] >= 200 and np.all(np.diff(lut) >= 0)
    assert lut[0] < 100                                      # P0.2 swing uses most of the PWM range
    on, tt = sw.key_edges(None, 60, single_dot=True)
    fs = 100_000.0
    t, a = sw.envelope_chain(on, tt, None, None, fs)
    m0 = sw.edge_metrics(t, a, on, fs)
    assert m0["rise_10_90_ms"] == pytest.approx(5.0 * 0.5903, rel=0.01)
    assert abs(m0["element_length_error_ms"]) < 0.02
    t, a = sw.envelope_chain(on, tt, lut, cur, fs)
    m = sw.edge_metrics(t, a, on, fs)
    assert abs(m["element_length_error_ms"]) < 0.1          # Morse timing preserved (50 % points)
    assert m["rise_10_90_ms"] == pytest.approx(2.95, abs=0.3)
    assert m["key_off_floor_dBc"] < -50
    t, a = sw.envelope_chain(on, tt, sw.firmware_table(), cur, fs)
    assert abs(sw.edge_metrics(t, a, on, fs)["element_length_error_ms"]) > 1.0   # un-predistorted table fails


def test_key_off_leakage_worst_case():
    cur = sw.transfer_vs_vctl("PI2", sw.DIODE_1N4148W["worst"])
    off = np.interp(sw.v_ctl_of_code(0), cur["v"], np.abs(cur["S21"]))
    on = np.interp(sw.v_ctl_of_code(255), cur["v"], np.abs(cur["S21"]))
    assert sw.with_floor_db(20 * np.log10(off / on)) <= sw.KEY_OFF_TARGET_dBc - sw.ISO_MARGIN_dB + 1.0


def test_charge_control_rule():
    r = sw.charge_control_table(-1.5)
    assert r["Q_rf_pC"] == pytest.approx(2 * r["I_rf_peak_mA"] * 1e-3 / sw.W0 * 1e12)
    pin = [x for x in r["rows"] if x["tau_s"] == sw.TAU_PIN_ASSUMED_s][0]
    sd4 = [x for x in r["rows"] if x["tau_s"] == 4e-9][0]
    assert pin["f0_over_f_tau"] > 100 and sd4["f0_over_f_tau"] < 10
    assert sd4["f_tau_Hz"] == pytest.approx(1 / (2 * math.pi * 4e-9))


def test_quasi_static_diode_trends():
    hi = sw.qs_series(20.0, -20.0, DN)
    assert hi["H2_dBc"] < -60
    r = DN["n"] * sw.VT / 20e-3 + DN["Rb"]
    assert hi["IL_fund_dB"] == pytest.approx(20 * math.log10(1 + r / 100), abs=0.05)
    h = [sw.qs_series(i, -1.5, DN)["H2_dBc"] for i in (20.0, 10.0, 3.0)]
    assert h[0] < h[1] < h[2]
    assert sw.qs_shunt_off(-1.5, DN)["H2_dBc"] < sw.qs_shunt_off(2.5, DN)["H2_dBc"]


# ------------------------------------------------------------------ pa_study
def test_pi_pad_values():
    rsh, rse = pa.pi_pad(3.0)
    assert rsh == pytest.approx(292.4, abs=0.2) and rse == pytest.approx(17.6, abs=0.1)
    with pytest.raises(ValueError):
        pa.pi_pad(0.0)


def test_max_setpoint_and_level_scheme():
    assert pa.max_nominal_setpoint(10, [3, 1, 1, 0.3], 1.0) == pytest.approx(3.7)
    with pytest.raises(ValueError):
        pa.max_nominal_setpoint(10, [-1], 1.0)
    s = pa.level_scheme(0.72, 6.87, 3.0)
    assert s["adf4351_setting_dBm"] == 5.0
    assert s["worst_case_max_plus_U_dBm"] <= 10.0 and s["within_limit"]
    # LPF allowance read from design_parameters (ECR-013: 1.5 dB for LPF-C7E); BPF 3.0, interconnect 0.5 dB
    lpf = pa.LEVEL_ASSUMED["lpf_il_dB"]
    assert lpf == 1.5
    assert s["pad_nominal_dB"] == pytest.approx(5 - (3 + 0.5 + 0.72 + lpf) + 6.87 - 3.0)
    assert s["no_PA_alternative"]["worst_max_dBm"] <= 10.0
    with pytest.raises(ValueError):
        pa.level_scheme(0.72, 0.0, 3.0)
    # the old +6 dBm target cannot be held with these tolerances
    assert pa.level_scheme(0.72, 9.0, 6.0)["worst_case_max_plus_U_dBm"] > 10.0


def test_bias_point_formula_and_spread():
    b = pa.bias_point(100.0, 0.75)
    d = pa.DESIGN
    vth = d["Vcc_V"] * d["R2_ohm"] / (d["R1_ohm"] + d["R2_ohm"])
    rth = d["R1_ohm"] * d["R2_ohm"] / (d["R1_ohm"] + d["R2_ohm"])
    assert b["Ic_A"] == pytest.approx(100 * (vth - 0.75) / (rth + 101 * (d["RE1_ohm"] + d["RE2_ohm"])))
    s = pa.bias_spread()
    assert 0.02 < s["Ic_min_A"] < s["Ic_max_A"] < 0.04
    assert not s["nominal"]["saturated"]
    assert s["Tj_worst_C"] < pa.dev("Tj_max_C")
    assert s["P_transistor_max_W"] < pa.dev("PC_max_W", "min")


def test_stability_metrics_match_scikit_rf():
    import skrf as rf
    f = np.logspace(6, 9.4, 60)
    s = pa.amp_sparams(f, 0.03)
    n = rf.Network(frequency=rf.Frequency.from_f(f, unit="Hz"), s=s, z0=50)
    np.testing.assert_allclose(np.asarray(n.stability).ravel(), pa.stability(s)["K"], rtol=1e-6)


def test_feedback_stage_unconditionally_stable_bare_is_not():
    f = np.logspace(5, np.log10(3e9), 120)
    res = pa.stability_study(f, (0.027, 0.036))
    assert res["feedback"]["unconditionally_stable_all_corners"]
    assert res["feedback"]["mu_min_10MHz_3GHz"] > 1.2
    assert not res["bare"]["unconditionally_stable_all_corners"]


def test_feedback_gain_and_match_at_f0():
    s = pa.amp_sparams(np.array([F0]), 0.032)[0]
    g = 20 * np.log10(abs(s[1, 0]))
    assert 6.0 < g < 8.0
    # ideal shunt-series feedback: |S21| = Rf/Z0 - 1 for RE*Rf = Z0^2 (finite gm lowers it)
    assert g < 20 * np.log10(pa.DESIGN["Rf_ohm"] / 50 - 1) + 0.5
    assert 20 * np.log10(abs(s[0, 0])) < -15 and 20 * np.log10(abs(s[1, 1])) < -15


def test_pa_es_choke_560nH():
    d = pa.DESIGN
    assert d["L_rfc_H"] == 560e-9 and d["rfc_srf_Hz"] == 270e6
    bs = pa.bias_spread()
    c = pa.rfc_check(d, bs["Ic_max_A"])
    assert c["f0_over_SRF"] < 0.6                       # SRF 270 MHz is 1.84 x f0
    assert c["current_margin_x"] > 5                    # 230 mA rating vs <= 36 mA
    assert c["Z_vs_RL_eff_ratio_f0"] > 10               # choke |Z| >> 34 ohm collector load
    s = pa.amp_sparams(np.array([F0]), bs["nominal"]["Ic_A"])[0]
    assert abs(20 * np.log10(abs(s[1, 0])) - 6.9) < 0.2
    assert 20 * np.log10(abs(s[0, 0])) < -15 and 20 * np.log10(abs(s[1, 1])) < -15
    assert not bs["nominal"]["saturated"] and bs["nominal"]["Vce_V"] > 1.7
    mpns = " ".join(p[4] for p in pa.ES_PARTS_PA)
    for mpn in ("LQW2BASR56J00L", "2SC3355G-AL3-R", "0603WAF1500T5E", "0603WAF100JT5E", "0603WAF120JT5E"):
        assert mpn in mpns


def test_class_a_limits_and_harmonics():
    lim = pa.class_a_limits(0.03, 2.2, 160.0, 2.2, 0.4)
    assert lim["limited_by"] == "current"
    assert lim["Vpk_current_limit_V"] == pytest.approx(0.03 * lim["RL_eff_ohm"])
    small = pa.quasi_static_harmonics(0.03, 0.002, 12.5)
    big = pa.quasi_static_harmonics(0.03, 0.02, 12.5)
    assert small["H2_dBc"] < big["H2_dBc"] < 0
    assert small["Ic_avg_A"] == pytest.approx(0.03, rel=0.02)
