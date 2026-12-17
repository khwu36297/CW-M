"""Tests for the RK-31 real-model chain re-run (WO-C6 + WO-C7). Fast checks run the model code; result checks read
results/rf_chain_sim.json written by run_rf_chain.py (regression step rf_chain)."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_rf_chain as rc  # noqa: E402

RES = HERE / "results" / "rf_chain_sim.json"


def test_murata_s2p_files_are_the_recorded_ones():
    assert rc.sha256(rc.S2P_L560) == "c4e2600c8868fad5c349b65c0c8928e525e8026fe4d9618322590728ed5b24d5"
    assert rc.sha256(rc.S2P_L56) == "bb224c2269a30b8b00413dfe49e160d698f939afe18d25f0033528dd5ffc7306"


def test_inductor_fits_match_s2p_at_all_harmonics():
    l56 = rc.fit_inductor(rc.S2P_L56)
    assert max(l56["rel_err_at_f0_2f0_3f0"]) < 0.01          # < 1 % |dZ|/|Z| at f0..5f0
    l560 = rc.fit_inductor(rc.S2P_L560, fit_freqs=rc.HARM[:3])
    assert max(l560["rel_err_at_f0_2f0_3f0"][:3]) < 0.08
    assert 430 < l560["SRF_s2p_MHz"] < 450                   # typ. SRF ~ 3f0 (Message 15 item 2)


def test_lpf_fit_error_below_1dB_at_every_harmonic():
    t = rc.lpf_tables({"L56": rc.fit_inductor(rc.S2P_L56), "L33": rc.fit_inductor(rc.S2P_L33)})
    for e in t["fit_error_vs_S2P"]:
        # magnitude rule from Message 15 item 4; phase near the C7E notch moves fast (6.9 deg at 2f0), so 10 deg (ECR-014a)
        assert abs(e["dS21_dB"]) < 1.0 and abs(e["dphase_deg"]) < 10.0, e


def test_baseline_c7_rejects_less_than_old_lumped_figure(monkeypatch):
    monkeypatch.setattr(rc, "LPF", "C7")
    t = rc.lpf_tables({"L56": rc.fit_inductor(rc.S2P_L56), "L33": rc.fit_inductor(rc.S2P_L33)})
    assert t["S2P"]["rej_2f0_rel_f0_dB"] < 37.1              # real S2P rejects less than the old lumped 37.1 dB
    assert min(c[0] for c in t["corners_rej_H2..H5_rel_f0_S2P"].values()) < 33.2    # the 33.1 dB pass corner


def test_tt_range_brackets_ds05():
    assert math.isclose(rc.TT_DS05_MAX, 4e-9 / math.log(20), rel_tol=1e-12)
    assert math.isclose(rc.TT_DS05_MAX_A, 4e-9 / math.log(2), rel_tol=1e-12)
    tts = {k.split("_")[0] for k in rc.DIODES if k.startswith("TT")}
    assert {"TT0.00n", "TT0.30n", "TT1.34n", "TT5.77n"} <= tts
    assert "TI_1N4148_TLC555LIB" in rc.DIODES


def test_ramp_has_at_least_32_points():
    pts, i_on, _ = rc.ramp_points()
    assert len(pts) >= 32 and max(pts) < i_on and min(pts) <= 0.3 + 1e-9


@pytest.fixture(scope="module")
def res():
    if not RES.exists():
        pytest.skip("run simulation/rf_chain/run_rf_chain.py first")
    return json.loads(RES.read_text())


def test_result_covers_all_cards_and_harmonics(res):
    assert set(res["stage1"]["per_card_worst"]) == set(rc.DIODES)
    assert set(res["summary"]["harmonics_J_ANT"]) == {"H2", "H3", "H4", "H5"}
    assert res["summary"]["ramp_points"] >= 32
    assert res["lpf_monte_carlo"]["runs"] >= 1000
    corners = [k for k in res["stage2_corners"] if k.startswith("choke=")]
    assert any("minSRF_270MHz" in k for k in corners) and any("murata_typ" in k for k in corners)


def test_settled(res):
    # 0.5 dB settling where H2 is within 20 dB of the -46 dBc limit; far below it (C7E: about -90 dBc) a few dB of
    # FFT/settling noise cannot change the verdict, so <= 10 dB is accepted there (ECR-014b).
    for key, rows in res["stage1"]["rows"].items():
        for r in rows:
            lim = 0.5 if r["H2_J_ANT_rel_on_dBc"] > -66.0 else 10.0
            assert abs(r["settle_dH2_dB"]) <= lim, (key, r["I_D1_mA"], r["settle_dH2_dB"])


def test_c7e_is_the_design_and_passes(res):
    assert res["lpf_variant"] == "C7E" and res["summary"]["PASS"]
    assert res["lpf_monte_carlo"]["rej_2f0_min_dB"] > 46.0 - (-13.0)   # MC min rejection vs H2 at the LPF input
    assert res["summary"]["LPF_IL_f0_MC_max_dB"] < 1.5


def test_pass_flag_consistent(res):
    s = res["summary"]
    assert s["PASS"] == (s["final_worst_H2_at_J_ANT_dBc"] <= -46.0
                         and all(h["vs_-46_dBc_target"] == "PASS" for h in s["harmonics_J_ANT"].values())
                         and s["LPF_fit_valid (|error| <= 1 dB at 2f0..5f0)"])


# ---- LPF-C7E notch robustness (owner review after ECR-012, item 1) ----
def _notch():
    return json.loads((HERE / "results" / "lpf_c7e_notch_mc.json").read_text())


def test_notch_mc_uses_part_code_tolerances_and_stray():
    d = _notch()
    t = d["tolerances_from_part_codes"]["used"]
    assert t["L33"] == 0.05 and t["L56"] == 0.02 and t["Ct_abs_pF"] == 0.25 and t["Cs_rel"] == 0.05
    assert max(d["stray_across_tank_pF"]["corners"]) >= 0.5 and d["stray_across_tank_pF"]["MC_range"][1] >= 0.5
    assert d["A_corners"]["count"] == 3 * 3 * 3 * 9 * 3


def test_notch_stray_pulls_notch_down_and_pass_is_consistent():
    d = _notch()
    ns = d["nominal_vs_stray"]
    assert ns["0.5"]["notch_MHz"] < ns["0.2"]["notch_MHz"] < ns["0.0"]["notch_MHz"]
    assert d["worst_rej_2f0_dB"] >= d["required_rej_2f0_dB"]
    assert d["worst_H2_J_ANT_dBc"] <= d["limit_dBc"] and d["PASS"] is True
    assert d["B_MC_all_random"]["yield_rej_ge_required"] >= 0.95
