"""Tests for WO-C8 / WO-C9 (simulation/keying). Fast checks; result checks read the committed JSON written by
run_c8_c9_envelope.py (regression step sim_c8_c9_envelope) and run_c9_calibration_loop.py (sim_c9_calibration_loop)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "firmware" / "tools"))
import envelope_calibration as ec  # noqa: E402
import run_c8_c9_envelope as c9  # noqa: E402
import scheduler_model as sm  # noqa: E402

RES = json.loads((HERE / "results" / "c8_c9_envelope.json").read_text(encoding="utf-8"))
LOOP_F = HERE / "results" / "c9_calibration_loop.json"
SIM_CSV = ROOT / "firmware" / "calibration" / "switch_attenuation_SIMULATED.csv"


def test_result_is_for_the_current_firmware_table():
    env = sm.load_envelope()
    assert RES["lut_source"] == "firmware/cw_tx/envelope_table.h"
    assert RES["lut"] == env["ramp"] and RES["ramp_ticks"] == env["ramp_ticks"] == 34


def test_firmware_table_is_predistorted_from_the_simulated_curve():
    rows = ec.load_curve(SIM_CSV)
    assert sm.load_envelope()["ramp"] == ec.predistorted_table(34, rows)
    assert "ENV_TABLE_CALIBRATED 0" in (ROOT / "firmware/cw_tx/envelope_table.h").read_text(encoding="utf-8")


def test_dot_stimulus_matches_scheduler_ramps():
    code, gate = c9.dot_codes(sm.load_envelope()["ramp"])
    n = 34
    k_r0 = round(c9.T1 / c9.TICK) - n // 2
    assert list(code[k_r0:k_r0 + n]) == sm.load_envelope()["ramp"]
    assert gate[k_r0 - 1] == 0 and gate[k_r0] == 1
    assert code.max() == 255 and code[0] == 0


def test_pwm_source_code0_is_true_zero():
    import numpy as np
    src = c9.pwm_source(np.zeros(int(c9.T_STOP / c9.TICK) + 1, int))
    vals = {float(v) for v in src.replace("+", " ").split("(")[1].rstrip(")\n").split()[1::2]}
    assert vals == {0.0}                       # OC2B disconnected: no 1/256 spikes at code 0


def test_time_step_convergence():
    c = RES["convergence"]
    assert c["tmax_half_s"] == c["tmax_s"] / 2
    assert c["converged"] and c["max_dV_CTL_mV"] < 5.0
    for m in ("PY", "TT4n", "TI"):
        assert c[m]["max_d_amplitude"] < 0.005
        assert abs(c[m]["d_rise_10_90_ms"]) < 0.01 and abs(c[m]["d_obw99_worst_Hz"]) < 50


def test_c9_design_model_meets_strict_criteria():
    d = RES["models"]["TT4n"]
    assert 4.5 <= d["edges"]["rise_10_90_ms"] <= 5.5 and 4.5 <= d["edges"]["fall_90_10_ms"] <= 5.5
    assert abs(d["edges"]["timing_error_rel_dot"]) <= 0.01
    assert d["spectrum"]["obw99_worst_Hz"] <= 5000.0
    assert d["settle"]["rise_end_dev"] < 1e-3 and d["settle"]["fall_end_dev"] < 1e-3


def test_obw99_below_limit_for_every_model():
    for m, d in RES["models"].items():
        assert d["spectrum"]["obw99_worst_Hz"] <= 5000.0, m


def test_model_spread_is_reported_not_hidden():
    # the uncalibrated table does NOT meet rise/timing on the other switch models: RK-23 calibration is mandatory
    assert not RES["models"]["TI"]["pass"]["rise_fall"]
    assert not RES["models"]["PY"]["pass"]["timing"]


def test_c8_key_off():
    k = RES["c8_key_off"]
    assert k["worst_key_off_dBc"] <= -50.0 and k["pass"]
    assert k["qucsator_worst_corner"]["key_off_dBc"] == pytest.approx(k["worst_key_off_dBc"])
    assert 0.015 < k["layout_bypass_C_max_pF_for_-56dBc"] < 0.02
    for m, d in RES["models"].items():
        assert d["ms_after_fall_edge_to_below_-50dBc"] < 30.0, m      # settles well inside a 1-unit gap (60 ms)


@pytest.mark.skipif(not LOOP_F.exists(), reason="run run_c9_calibration_loop.py")
def test_calibration_loop_diagonal_passes():
    L = json.loads(LOOP_F.read_text(encoding="utf-8"))
    assert L["all_converged"] and L["calibrated_diagonal_all_pass"]
    assert L["luts"]["TT4n"] == sm.load_envelope()["ramp"]
    assert L["uncalibrated_off_diagonal_failures"] >= 4
