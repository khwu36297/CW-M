import json
import math

import pytest

import power_budget as pb


def test_morse_duty_matches_golden():
    assert pb.morse_duty() == pytest.approx(0.442, abs=0.001)


def test_adf4351_totals_from_datasheet_excerpt():
    assert pb.adf4351_mA("key_down", 0) == pytest.approx(112.0)
    assert pb.adf4351_mA("key_down", 1) == pytest.approx(133.0)
    assert pb.adf4351_mA("idle_locked_muted", 0) == pytest.approx(112.0)  # RFOUT on, muted by switch
    assert pb.adf4351_mA("idle_locked_muted", 0, rfout_enabled_idle=False) == pytest.approx(91.0)
    assert pb.adf4351_mA("safe_off", 1) == pytest.approx(0.010)


def test_every_parameter_has_status():
    allowed = {"DATASHEET-EXCERPT", "ES-LISTING", "ASSUMED", "PROPOSED"}
    for k, p in pb.PARAMS.items():
        assert p["status"] in allowed, k


def test_state_ordering_and_unknown_state():
    for idx in (0, 1):
        off, idle, kd = (sum(pb.loads(s, idx).values()) for s in pb.STATES)
        assert off < idle < kd
    with pytest.raises(ValueError):
        pb.loads("transmit", 0)


def test_ldo_equations():
    assert pb.ldo_dissipation_W(4.2, 3.3, 0.1) == pytest.approx(0.09)  # SKILL worked check
    assert pb.ldo_dissipation_W(5.0, 3.3, 0.135, 0.0005) == pytest.approx(1.7 * 0.135 + 5 * 0.0005)
    with pytest.raises(ValueError):
        pb.ldo_dissipation_W(3.0, 3.3, 0.1)
    assert pb.junction_temp_C(0.2, 110, 40) == pytest.approx(62.0)


def test_switcher_input_current():
    assert pb.switcher_input_current_A(5.0, 0.2, 0.85, 3.0) == pytest.approx(1.0 / (0.85 * 3.0))
    with pytest.raises(ValueError):
        pb.switcher_input_current_A(5.0, 0.2, 1.2, 3.0)


def test_runtime_equation():
    # 0.8 * 3.3 Ah * 3.6 V = 9.504 Wh
    assert pb.runtime_h(1.0) == pytest.approx(9.504)
    assert pb.runtime_h(0.9504, capacity_Ah=3.3, v_nom=3.6, derate=0.8) == pytest.approx(10.0)


def test_ldo_from_5v_has_1v7_headroom_and_cell_ldo_fails():
    opts = pb.options()
    for key in ("A", "C"):
        for h in pb.ldo_headroom_check(opts[key], 2.5):
            assert h["headroom_V"] == pytest.approx(1.7)
            assert h["verdict"] == "OK"
    d = pb.ldo_headroom_check(opts["D_reject"], 3.0)[0]
    assert d["headroom_V"] < 0 and d["verdict"].startswith("FAIL")
    b2 = pb.ldo_headroom_check(opts["B2"], 3.0)[0]
    assert b2["verdict"] == "MARGINAL"


def test_battery_current_rises_as_cell_discharges():
    opt = pb.options()["C"]
    ld = pb.loads("key_down", 1)
    i = [pb.solve_tree(opt, ld, vb, worst=True)["i_src_A"] for vb in (4.2, 3.6, 3.0, 2.5)]
    assert all(a < b for a, b in zip(i, i[1:]))


def test_tree_energy_balance_option_c():
    opt = pb.options()["C"]
    ld = pb.loads("key_down", 0)
    r = pb.solve_tree(opt, ld, 3.6, worst=False)
    regs = r["regs"]
    # LDO input current = output + Iq, and boost output contains both LDO inputs
    rf = regs["LDO_3V3_RF"]
    assert rf["i_in_A"] == pytest.approx(rf["i_out_A"] + pb.v("ldo_iq_mA") / 1000)
    boost = regs["BOOST_5V0"]
    expected = (ld["nano"] + ld["pin_bias"] + ld["misc_5v"] + ld["pa"]) / 1000 + rf["i_in_A"] + \
        regs["LDO_3V3_LOGIC"]["i_in_A"]
    assert boost["i_out_A"] == pytest.approx(expected)
    # source power >= delivered power
    delivered = sum(ld[x] / 1000 * reg["vout"] for reg in opt["regs"].values() for x in reg["loads"])
    assert r["p_src_W"] > delivered


def test_regulator_rating_flags():
    flags = pb.ldo_candidate_flags(0.1355)
    assert flags["TPS76933DBVR"]["verdict"].startswith("FLAG")
    assert flags["LDL1117S33R"]["verdict"] == "OK"
    bst = pb.boost_candidate_flags(0.2235)
    assert bst["MCP1642B-50I/MS"]["verdict"] == "OK"


def test_switcher_harmonic_check():
    s = pb.switcher_harmonic_check(1e6, 146.85e6, 0.2, 20e3)
    assert s["nearest_harmonic_n"] == 147
    assert s["offset_from_carrier_Hz"] == pytest.approx(150e3)
    assert s["harmonic_can_hit_carrier_within_tolerance"] is True
    assert pb.switcher_harmonic_check(1e6, 146.85e6, 0.0, 20e3)["harmonic_can_hit_carrier_within_tolerance"] is False


def test_spur_estimate_roundtrip():
    vmax = pb.max_ripple_for_spur_mVpk(-50, 10e6, 1e6, 16)
    s = pb.supply_spur_estimate(ripple_mVpp=2 * vmax, psrr_dB=0, pushing_Hz_per_V=10e6, fm_Hz=1e6, out_div=16)
    assert s["spur_dBc"] == pytest.approx(-50, abs=1e-6)


def test_build_and_json(tmp_path):
    r = pb.build()
    c = r["options"]["C"]
    assert r["ldo_5v_to_3v3_headroom_V"] == pytest.approx(1.7)
    assert c["ldo_headroom_ok_worst_at_uvlo"] is True
    assert not c["rating_flags"]
    assert r["options"]["D_reject"]["ldo_headroom_ok_worst_at_uvlo"] is False
    msg = c["battery_current_typ_at_nominal_mA"]
    assert msg["idle_locked_muted"] < msg["message_avg"] < msg["key_down"]
    assert r["protection"]["ptc_options"]["MF-MSMF050-2 (1812, 0.5 A hold, 15 V, ES 0141-0346-8)"] == "TOO SMALL"
    s = json.dumps(r, default=str)
    assert "NaN" not in s
    assert not math.isnan(c["runtime_h_typ"]["message_continuous"])
