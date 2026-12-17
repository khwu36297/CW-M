"""ECR-013: LPF IL allowance 1.5 dB and the min-power corner of the link budget (R-09 stays OPEN)."""
import pytest

import link_budget as lb
from params import P, meta


def test_lpf_allowance_covers_c7e_worst_il():
    m = meta("rf_chain_assumptions", "lpf_il_dB")
    assert m["value"] == 1.5
    assert m["nominal_dB"] < m["mc_max_dB"] <= m["worst_stacked_corner_dB"] <= m["value"]


def test_min_power_corner_uses_simulated_spreads():
    c = lb.min_power_corner()
    sp = c["IL_spread_worst_minus_nominal_dB"]
    assert sp["LPF"] == pytest.approx(1.43 - 0.89)
    assert c["passive_spread_used_dB"] == pytest.approx(max(1.0, sum(sp.values())))
    assert c["p_tx_min_uncalibrated_dBm"] == pytest.approx(3.0 - 3.0 - 1.0 - 0.3 - c["passive_spread_used_dB"])
    assert c["p_tx_min_after_select_on_test_dBm"] == pytest.approx(0.0)
    assert c["p_tx_min_uncalibrated_dBm"] < c["p_tx_min_after_select_on_test_dBm"] < P("rf_chain_assumptions",
                                                                                         "antenna_port_target_dBm")


def test_link_budget_reports_min_power_corner_and_stays_open():
    r = lb.main()
    m = r["min_power_corner_ECR013"]
    assert "Appendix C" in m["R09_margin_formula"]
    assert m["R09_uncalibrated_min_margin_change_dB"] == pytest.approx(-0.555)
    assert r["status"].startswith("OPEN")


def test_dr014_assumed_case_conservative_and_not_pass():
    r = lb.main()
    c = r["owner_assumed_case_DR014"]
    a = c["assumptions"]
    assert a["gs_antenna_gain_dBi"] <= 0.0 and a["gs_feedline_loss_dB"] >= 4.0 and a["gs_rx_sensitivity_dBm"] >= -120.0
    assert a["terrestrial_excess_loss_dB"] >= 20.0
    worst = min(x["margin_dB"] for x in c["cases"])
    assert worst > 0
    assert c["R09_status"].startswith("PASS WITH CONDITIONS")
    for x in c["cases"]:
        assert x["break_even_excess_loss_dB"] == pytest.approx(a["terrestrial_excess_loss_dB"] + x["margin_dB"])


def test_stage1b_attenuation_keeps_rtl_sdr_below_minus_60dBm():
    r = lb.main()
    s = r["stage1b_note"]
    assert s["DR014_required_attenuation_dB"] >= 70 and s["DR014_rtl_sdr_input_at_max_+10dBm_with_70dB_dBm"] <= -60
