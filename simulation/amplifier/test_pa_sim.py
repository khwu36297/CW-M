"""pytest for the PA simulations (skips if ngspice is not installed).

Run from repo root:  py -m pytest simulation/amplifier -q -p no:anyio
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_pa as r  # noqa: E402

need_ng = pytest.mark.skipif(not r.NGSPICE.exists(), reason=f"ngspice missing ({r.NGSPICE})")


@pytest.fixture(scope="module", autouse=True)
def dirs():
    r.NET_DIR.mkdir(parents=True, exist_ok=True)
    r.RAW_DIR.mkdir(parents=True, exist_ok=True)


@need_ng
def test_hybrid_pi_sp_matches_python_same_model():
    ic = r.pa.bias_spread()["nominal"]["Ic_A"]
    f, s = r.run_hybrid("pytest_nominal", ic, {}, keep=False)
    sp = r.pa.amp_sparams(f, ic)
    assert np.max(np.abs(s - sp)) < 1e-6
    st = r.pa.stability(s)
    assert np.min(st["K"]) > 1.0 and np.min(st["mu"][f >= 10e6]) > 1.0
    g = 20 * np.log10(abs(np.interp(r.F0, f, np.abs(s[:, 1, 0]))))
    assert abs(g - 6.87) < 0.05


@need_ng
def test_gummel_poon_bias_and_small_signal_gain():
    bs = r.pa.bias_spread()["nominal"]
    card = r.gp_card(120.0, 0.75, bs["Ic_A"], bs["Vce_V"] - 0.75)
    net = r.NET_DIR / "corners" / "gp_sp_pytest.cir"
    net.parent.mkdir(exist_ok=True)
    net.write_text(r.gp_netlist("pytest", card, "sp"))
    ov = r._op(r.ngspice(net))
    assert abs(ov["@q1[ic]"] - bs["Ic_A"]) / bs["Ic_A"] < 0.03
    _, s0 = r.read_sp(r.RAW_DIR / "spf0_pytest.txt")
    assert abs(20 * np.log10(abs(s0[0, 1, 0])) - 6.87) < 0.5


@need_ng
def test_gummel_poon_tran_nominal_drive_harmonics_after_lpf():
    bs = r.pa.bias_spread()["nominal"]
    card = r.gp_card(120.0, 0.75, bs["Ic_A"], bs["Vce_V"] - 0.75)
    x = r.run_tran("pytest_nom", card, -2.87)
    assert abs(x["gain_dB"] - 6.87) < 0.5
    assert abs(x["settling_dPout_dB"]) < 0.01
    assert x["H2_dBc"] - min(r.LPF["rej_2f0_dB"], 60) <= -46.0
    assert x["H3_dBc"] - min(r.LPF["rej_3f0_dB"], 60) <= -46.0


def test_results_file_consistent():
    p = r.RES_DIR / "pa_sim.json"
    if not p.exists():
        pytest.skip("run simulation/amplifier/run_pa.py first")
    d = json.loads(p.read_text(encoding="utf-8"))
    assert "SIMULATED" in d["status"] and "CONCEPTUAL" in d["status"]
    s = d["summary"]
    for k in ("K_gt_1_all_corners", "mu_gt_1_10MHz_3GHz_all_corners", "harmonics_after_LPF_le_-46dBc_worst",
              "J_ANT_worst_plus_U_le_10dBm", "J_ANT_worst_plus_corner_gain_plus_U_le_10dBm", "GP_K_mu_gt_1"):
        assert s["pass"][k], k
    assert "LQW2BASR56J00L" in d["model_provenance"]["passives"]["RFC_large_signal"]
    c = d["a_smallsignal_hybrid_pi"]["corners_feedback"]
    assert abs(c["ngspice"]["K_min"] - c["python"]["K_min"]) < 1e-3
