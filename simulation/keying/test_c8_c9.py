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
MINIMAX = json.loads((ROOT / "firmware" / "calibration" / "envelope_lut_minimax_SIMULATED.json").read_text(encoding="utf-8"))
N = len(sm.load_envelope()["ramp"])


def test_result_is_for_the_current_firmware_table():
    env = sm.load_envelope()
    assert RES["lut_source"] == "firmware/cw_tx/envelope_table.h"
    assert RES["lut"] == env["ramp"] and RES["ramp_ticks"] == env["ramp_ticks"] == N


def test_firmware_table_is_the_minimax_lut():
    # ECR-020: no MEASURED curve yet -> the default table is the minimax LUT over TT4n/TI/PY (still UNCALIBRATED)
    assert sm.load_envelope()["ramp"] == MINIMAX["lut"]
    hdr = (ROOT / "firmware/cw_tx/envelope_table.h").read_text(encoding="utf-8")
    assert "ENV_TABLE_CALIBRATED 0" in hdr and "ENV_TABLE_MINIMAX 1" in hdr


def test_dot_stimulus_matches_scheduler_ramps():
    code, gate = c9.dot_codes(sm.load_envelope()["ramp"])
    n = N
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


def test_c9_minimax_worst_case_is_reported():
    # ECR-020: every model is reported; the worst-case normalised deviation J is recorded and finite
    for m, d in RES["models"].items():
        assert d["settle"]["rise_end_dev"] < 1e-3 and d["settle"]["fall_end_dev"] < 1e-3, m
    J = max(max(abs(d["edges"]["rise_10_90_ms"] - 5) / 0.5, abs(d["edges"]["fall_90_10_ms"] - 5) / 0.5,
                abs(d["edges"]["timing_error_rel_dot"]) / 0.01) for d in RES["models"].values())
    assert J == pytest.approx(RES["minimax_J_ngspice"], rel=1e-6)
    assert J < MINIMAX["candidates"][str(N)]["J_surrogate"] * 1.5 + 0.5   # surrogate and ngspice agree roughly


def test_obw99_below_limit_for_every_model():
    for m, d in RES["models"].items():
        assert d["spectrum"]["obw99_worst_Hz"] <= 5000.0, m


def test_minimax_beats_the_single_model_table():
    # the ECR-018 single-model LUT had J = 7.0 (TI timing -7.0 %); the minimax LUT must be better on the worst model
    assert RES["minimax_J_ngspice"] < 7.0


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
    assert L["luts"]["TT4n"] == ec.predistorted_table(34, [(c, round(x, 2)) for c, x in ec.load_curve(SIM_CSV)])
    assert L["uncalibrated_off_diagonal_failures"] >= 4


# ---- ECR-020 / ECR-022 / LR-06 (owner follow-up after compaction, Message 28) ---------------------------------
MUTE = json.loads((HERE / "results" / "mute_settle.json").read_text(encoding="utf-8"))
LR06 = json.loads((HERE / "results" / "lr06_stray_sweep.json").read_text(encoding="utf-8"))


def test_mute_sequence_never_toggles_while_conducting():
    s = RES["mute_sequence"]
    assert s["enabled"] and s["never_toggles_while_conducting"]
    for m in ("TT4n", "TI", "PY"):
        assert s[m]["switch_dBc_at_mute"] <= -60 and s[m]["switch_dBc_at_unmute"] <= -60
    assert s["mute_after_fall_boundary_ms"] > len(sm.load_envelope()["ramp"]) / 2 * c9.TICK * 1e3   # after ramp end
    assert RES["c8_key_off_with_mute_dBc"] <= -100


def test_unmute_settle_and_lock_detect():
    assert MUTE["converged"] and MUTE["lock_detect_unaffected"]
    assert MUTE["settle_to_1Hz_us"] * 5 < MUTE["settle_available_us"]        # >= 5x margin to < 1 Hz at f0
    assert MUTE["settle_to_1Hz_corrected_us"] * 1.5 < MUTE["settle_available_us"]   # ADIsimPLL-ratio corrected
    assert MUTE["peak_pfd_time_error_ns"] < 0.5 * MUTE["ld_window_ns"]
    b = MUTE["budget_20wpm"]
    assert b["fits"] and b["muted_ms"] > 30


def test_lr06_sweep_and_field_solver():
    assert LR06["field_estimate"]["solver_check"]["agree_within_3pct"]
    assert abs(LR06["field_estimate"]["mutual"]["grid_convergence_gap5_guard"]["rel_change"]) < 0.05
    c50 = LR06["C_s_at_-50dBc_worst_pF"]
    assert 0.015 < c50 < 0.03                                                # worst-corner bound (no shunt credit)
    assert LR06["field_estimate"]["C_s_realistic_pF"] < LR06["C_s_at_-56dBc_worst_pF"]
    for card in ("TT4n_ASSUMED", "TI_1N4148_TLC555LIB"):                    # across the switch ports: shunted
        assert max(LR06["sweep"][card]) < -75


def test_minimax_design_file_and_surrogate_fidelity():
    assert MINIMAX["chosen_ramp_ticks"] == N and MINIMAX["J_surrogate"] < MINIMAX["smooth_family_reference"]["J_surrogate"]
    for cal in MINIMAX["surrogate_fidelity_vs_ngspice"].values():
        for d in cal.values():
            assert abs(d["d_rise_ms"]) < 0.05 and abs(d["d_timing_pct"]) < 0.1
    assert abs(RES["minimax_J_ngspice"] - MINIMAX["J_surrogate"]) < 0.15     # ngspice confirms the surrogate


def test_keying_sidebands_below_minus40dBc_all_models():
    # Message 29 item 3: max-hold RBW 100 Hz, +/-2.5, 5, 10 kHz, every switch model
    for m, d in RES["models"].items():
        sp = d["spectrum"]
        assert abs(sp["maxhold_rbw_Hz"] - 100.0) < 1.0
        for off in ("2.5kHz", "5kHz", "10kHz"):
            s = sp["keying_sidebands_dBc"][off]
            assert s["pass_-40dBc"] and max(s["plus"], s["minus"], s["worst_beyond"]) <= -40.0, (m, off)
