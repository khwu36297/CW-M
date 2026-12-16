"""pytest for the RF switch simulations (skips if ngspice / qucsator_rf are not installed).

Run from repo root:  py -m pytest simulation/rf_switch -q -p no:anyio
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_rf_switch as r  # noqa: E402

need_ng = pytest.mark.skipif(not r.NGSPICE.exists(), reason=f"ngspice missing ({r.NGSPICE})")
need_q = pytest.mark.skipif(not r.QUCSATOR.exists(), reason=f"qucsator_rf missing ({r.QUCSATOR})")


@pytest.fixture(scope="module", autouse=True)
def dirs():
    r.NET_DIR.mkdir(parents=True, exist_ok=True)
    r.RAW_DIR.mkdir(parents=True, exist_ok=True)


@need_q
def test_qucsator_same_model_matches_python():
    a = r.part_a({})
    for corner, d in a["corners"].items():
        for st in ("on", "off"):
            for k in ("S21", "S11", "S22"):
                assert d[st][k]["max_abs_diff_dB_10MHz_1p5GHz"] < 1e-4, (corner, st, k)
            assert d[st]["reciprocity_max_|S21-S12|"] < 1e-9
            assert d[st]["passivity_min_1-|S11|^2-|S21|^2"] >= -1e-12
    # design numbers (nominal ASSUMED diodes, PWM code 255 / 0 steering currents, P0.2 driver)
    assert 0.60 < -a["corners"]["nominal"]["on"]["S21"]["qucsator_dB"] < 0.80
    assert -a["corners"]["worst"]["on"]["S21"]["qucsator_dB"] <= 1.1
    assert -a["corners"]["worst"]["off"]["S21"]["qucsator_dB"] > 56.0


@need_ng
def test_ngspice_quasistatic_harness_reproduces_python():
    sim = r.run_single("pytest_qs_10mA", r.DIODE_CARDS["QS_harness_ASSUMED"], 10.0, r.P_SW_NOM_dBm)
    py = r.rs.qs_series(10.0, r.P_SW_NOM_dBm, r.DN, n=2048)
    assert abs(sim["IL_fund_dB"] - py["IL_fund_dB"]) < 0.02
    assert abs(sim["H2_dBc"] - py["H2_dBc"]) < 0.3
    assert abs(sim["H3_dBc"] - py["H3_dBc"]) < 0.5


@need_ng
def test_ngspice_double_pi_on_off_ti_card():
    i_on, i_sh_on = r.rs.steering(np.array([r.rs.v_ctl_of_code(255)]))
    on = r.run_pi2("pytest_TI_on", r.DIODE_CARDS["TI_1N4148_TLC555LIB"], float(i_on[0]), float(i_sh_on[0]), r.P_SW_NOM_dBm)
    assert abs(on["I_D1_avg_tran_mA"] - float(i_on[0])) < 0.5
    assert -on["S21_fund_large_signal_dB"] < 1.1                     # IL target
    assert abs(on["S21_fund_large_signal_dB"] - on["S21_smallsignal_ac_dB"]) < 0.2
    assert abs(on["settling_dH1_dB"]) < 0.01
    # H2 before the LPF; with LPF-C7 (37.1 dB at 2f0, CALCULATED) it must be <= -46 dBc
    assert on["H2_dBc"] - 37.1 <= -46.0


@need_ng
def test_reverse_biased_shunts_suppress_on_state_h2():
    i_on, i_sh_on = r.rs.steering(np.array([r.rs.v_ctl_of_code(255)]))
    card = r.DIODE_CARDS["TI_1N4148_TLC555LIB"]
    p01 = r.run_pi2("pytest_TI_on_P01", card, float(i_on[0]), float(i_sh_on[0]), r.P_SW_NOM_dBm, bias="P01")
    p02 = r.run_pi2("pytest_TI_on_P02", card, float(i_on[0]), float(i_sh_on[0]), r.P_SW_NOM_dBm, bias="P02")
    assert abs(p01["shunt_D2_bias_V_k2_minus_a"]) < 0.05            # P0.1: shunts at ~0 V
    assert 1.0 <= p02["shunt_D2_bias_V_k2_minus_a"] <= 2.0          # P0.2: 1-2 V reverse bias
    assert p02["H2_dBc"] < p01["H2_dBc"] - 10.0                     # >= 10 dB H2 improvement
    assert -p02["S21_fund_large_signal_dB"] < 1.1


@need_ng
def test_driver_q1_headroom_all_npn_cards():
    for npn in (r.NPN_MAIN, "MMBT3904_DiodesInc_QucsLib", "PN2222_Fairchild"):
        on = r.driver_op(npn, 255)
        off = r.driver_op(npn, 0)
        assert on["Vce_Q1_V"] >= 1.5, npn
        assert 22.0 < on["I_D1_mA"] < 27.0 and on["I_shunt_diodes_total_mA"] < 0.01
        assert off["I_D1_mA"] < 1e-3 and off["I_shunt_diodes_total_mA"] > 15.0      # fail-safe key-off
        assert 1.0 <= on["shunt_D2_bias_V"] <= 2.0


def test_qucs_library_card_transcription():
    if not r.QUCS_LIB.exists():
        pytest.skip("Qucs-S Transistors.lib missing")
    c = r.qucs_lib_card("2N3904")["params"]          # the well-known card: IS 1.4e-14, BF 300, VAF 100
    assert c["IS"] == "1.4e-14" and c["BF"] == "300" and c["VAF"] == "100" and c["TF"] == "4e-10"
    m = r.qucs_lib_card("MMBT2222A")
    assert "BF=274" in m["card"] and "Diodes" in m["description"]


def test_results_file_consistent():
    p = r.RES_DIR / "rf_switch_sim.json"
    if not p.exists():
        pytest.skip("run simulation/rf_switch/run_rf_switch.py first")
    d = json.loads(p.read_text(encoding="utf-8"))
    s = d["summary"]
    assert "SIMULATED" in d["status"]
    assert s["pass"]["isolation_ge_50dB_qucsator_worst"]
    assert s["pass"]["IL_le_1p1dB_ngspice_TI"]
    for row in d["b_ngspice_large_signal"]["b1_harness_quasistatic_same_model"]:
        assert abs(row["dIL_dB"]) < 0.05 and abs(row["dH2_dB"]) < 0.5
    prov = d["model_provenance"]
    assert prov["TI_1N4148_TLC555LIB"]["found"] and prov["PN2222_Fairchild"]["found"]
    assert prov["MMBT2222A_DiodesInc_QucsLib"]["found"]
    for k in ("key_off_le_-50dBc", "H2_after_LPF_le_-46dBc_on_and_ramp", "H2_on_improved_by_reverse_bias",
              "Vce_Q1_ge_1p5V_all_cards", "IL_le_1p1dB_qucsator_worst", "pwm_sideband_le_-46dBc"):
        assert s["pass"][k], k
