import math

import pytest

import harmonic_rejection as hr
import link_budget as lb
import rf_level_plan as rl


def test_fspl_value_and_independent_check():
    a = lb.fspl_formula_dB(146.85, 0.5)
    b = lb.fspl_physics_dB(146.85e6, 500.0)
    assert a == pytest.approx(32.44 + 20 * math.log10(146.85) - 20 * math.log10(2), abs=1e-9)
    assert a == pytest.approx(69.757, abs=1e-3)
    assert abs(a - b) < 0.02           # 32.44 vs exact 32.4478 constant


def test_fspl_invalid():
    for args in ((0, 0.5), (146.85, 0), (-1, 1)):
        with pytest.raises(ValueError):
            lb.fspl_formula_dB(*args)


def test_budget_open_when_appendix_c_missing():
    b = lb.budget(6.0, 0.5, 2.15, 3.0, 146.85e6, 500.0)
    assert b["status"].startswith("OPEN")
    assert "margin_dB" not in b


def test_budget_closed_form_with_hypothetical_values():
    b = lb.budget(6.0, 0.5, 2.15, 3.0, 146.85e6, 500.0, g_rx_dBi=0.0, rx_feed_dB=0.0, sens_dBm=-100.0)
    expected = 6.0 - 0.5 + 2.15 - lb.fspl_formula_dB(146.85, 0.5) - 3.0 + 100.0
    assert b["margin_dB"] == pytest.approx(expected)


def test_budget_rejects_over_power_and_negative_loss():
    with pytest.raises(ValueError):
        lb.budget(10.5, 0, 2.15, 0, 146.85e6, 500)
    with pytest.raises(ValueError):
        lb.budget(6, -1, 2.15, 0, 146.85e6, 500)


def test_far_field():
    assert lb.far_field_distance_m(146.85e6, 1.0) < 500.0


def test_appendix_b6_worked_example():
    req = hr.required_rejection({3: hr.ideal_square_wave_dBc(3)}, -46.0)
    assert req[3] == pytest.approx(36.46, abs=0.01)   # course text rounds to 36.5 dB


def test_square_wave_levels():
    assert hr.ideal_square_wave_dBc(3) == pytest.approx(-9.54, abs=0.01)
    assert hr.ideal_square_wave_dBc(5) == pytest.approx(-13.98, abs=0.01)
    assert hr.ideal_square_wave_dBc(7) == pytest.approx(-16.90, abs=0.01)
    assert hr.ideal_square_wave_dBc(2) is None


def test_butterworth_3dB_at_cutoff():
    assert hr.butterworth_lpf_attenuation_dB(200e6, 200e6, 5) == pytest.approx(3.0103, abs=1e-3)


def test_level_plan_guard():
    r = rl.level_plan(5, 3, 5.5, 1, 6, 10)
    assert r["pa_needed_to_reach_target"]
    assert r["antenna_port_with_PA_worst_max_dBm"] == pytest.approx(5 + 3 - 4.5 + 6.5 + 2)
    assert not r["worst_case_within_limit"]   # documents that +6 dBm setpoint is too high with these tolerances
    with pytest.raises(ValueError):
        rl.level_plan(5, -1, 5.5, 1, 6, 10)


def test_keying_envelope_and_obw():
    import keying_spectrum as ks
    fs = 8000.0
    hard = ks.envelope("E E", 20, fs, 0.0, repeats=1)
    soft = ks.envelope("E E", 20, fs, 0.005, repeats=1)
    # timing preserved: equal energy-ish and identical length
    assert len(hard) == len(soft)
    assert abs(hard.sum() - soft.sum()) / hard.sum() < 0.02
    assert ks.rise_time_10_90(0.005) == pytest.approx(0.0029515, rel=1e-3)
    bw_h, _, _ = ks.obw99(ks.envelope("DE INSTED HELLO K", 20, fs, 0.0), fs)
    bw_s, _, _ = ks.obw99(ks.envelope("DE INSTED HELLO K", 20, fs, 0.005), fs)
    assert bw_s < bw_h < 5000
    with pytest.raises(ValueError):
        ks.envelope("E", 60, fs, 0.025)     # edge longer than a 20 ms dot
