"""Tests for calculations/filter_synthesis.py (CALCULATED lumped filter models)."""
import math

import numpy as np
import pytest

import filter_synthesis as fs

F0 = 146.85e6


# ---- prototype g-values vs textbook tables (Matthaei/Young/Jones Tables 4.05-1, 4.05-2(a)) ----
def test_butterworth_g_table():
    assert fs.butterworth_g(3) == pytest.approx([1, 1.0, 2.0, 1.0, 1], abs=1e-4)
    assert fs.butterworth_g(5)[1:6] == pytest.approx([0.6180, 1.6180, 2.0000, 1.6180, 0.6180], abs=1e-4)
    assert fs.butterworth_g(7)[1:8] == pytest.approx(
        [0.4450, 1.2470, 1.8019, 2.0000, 1.8019, 1.2470, 0.4450], abs=1e-4)


def test_chebyshev_01dB_g_table():
    assert fs.chebyshev_g(3, 0.1)[1:5] == pytest.approx([1.0316, 1.1474, 1.0316, 1.0], abs=2e-4)
    assert fs.chebyshev_g(5, 0.1)[1:7] == pytest.approx([1.1468, 1.3712, 1.9750, 1.3712, 1.1468, 1.0], abs=2e-4)
    assert fs.chebyshev_g(7, 0.1)[1:9] == pytest.approx(
        [1.1812, 1.4228, 2.0967, 1.5734, 2.0967, 1.4228, 1.1812, 1.0], abs=2e-4)
    # even order: unequal load g_{n+1} = 1.3554 for n = 2, 0.1 dB
    assert fs.chebyshev_g(2, 0.1)[1:4] == pytest.approx([0.8431, 0.6220, 1.3554], abs=2e-4)


def test_skill_worked_check_values():
    """SKILL.md sample: 5th-order Butterworth fc 200 MHz -> C1 9.84 pF, L2 64.4 nH, C3 31.8 pF."""
    els = fs.lpf_ladder(fs.butterworth_g(5), 200e6)
    assert els[0]["C"] * 1e12 == pytest.approx(9.84, abs=0.01)
    assert els[1]["L"] * 1e9 == pytest.approx(64.4, abs=0.1)
    assert els[2]["C"] * 1e12 == pytest.approx(31.8, abs=0.1)


# ---- ideal LPF responses ----
def test_ideal_butterworth_lpf_3dB_point_and_formula():
    fc = 200e6
    els = fs.lpf_ladder(fs.butterworth_g(5), fc)
    assert fs.lpf_edge_3dB(els, fs.IDEAL) == pytest.approx(200.0, abs=0.2)
    f = np.array([F0, 2 * F0, 3 * F0])
    loss = -fs.db(fs.sparams(els, f, fs.IDEAL)[1])
    expected = 10 * np.log10(1 + (f / fc) ** 10)
    assert loss == pytest.approx(expected, abs=1e-6)


def test_ideal_chebyshev_lpf_ripple_edge():
    els = fs.lpf_ladder(fs.chebyshev_g(7, 0.1), 200e6)
    f = np.linspace(1e6, 200e6, 4001)
    loss = -fs.db(fs.sparams(els, f, fs.IDEAL)[1])
    assert loss.max() == pytest.approx(0.1, abs=0.005)
    assert loss[-1] == pytest.approx(0.1, abs=0.005)


def test_ideal_network_lossless_and_reciprocal():
    els = fs.lpf_ladder(fs.chebyshev_g(5, 0.1), 180e6)
    f = np.linspace(10e6, 1.6e9, 300)
    s11, s21, s12, s22 = fs.sparams(els, f, fs.IDEAL)
    assert np.abs(s11) ** 2 + np.abs(s21) ** 2 == pytest.approx(np.ones_like(f), abs=1e-9)
    assert s21 == pytest.approx(s12)


# ---- BPF ----
def test_bpf_centre_frequency_narrowband():
    els = fs.bpf_top_c(fs.chebyshev_g(3, 0.1), F0, 0.05, 27e-9)
    lo, hi = fs.band_edges_3dB(els, fs.IDEAL, F0)
    assert math.sqrt(lo * hi) == pytest.approx(F0 / 1e6, rel=0.005)
    # odd-order Chebyshev: reflection zero at f0
    s11 = fs.sparams(els, np.array([F0]), fs.IDEAL)[0]
    assert fs.db(s11)[0] < -30


def test_bpf_wide_design_passes_f0_and_reflection_zero():
    els = fs.bpf_top_c(fs.chebyshev_g(3, 0.1), F0, 0.25, 27e-9)
    s11, s21, _, _ = fs.sparams(els, np.array([F0]), fs.IDEAL)
    assert -fs.db(s21)[0] < 0.01
    assert fs.db(s11)[0] < -30
    lo, hi = fs.band_edges_3dB(els, fs.IDEAL, F0)
    assert lo < F0 / 1e6 < hi


def test_bpf_resonators_tuned_to_f0():
    """Each resonator's total node capacitance (own C + absorbed coupling) resonates L at f0."""
    els = fs.bpf_top_c(fs.butterworth_g(2), F0, 0.15, 27e-9)
    c_res = 1 / ((2 * math.pi * F0) ** 2 * 27e-9)
    r1 = els[1]
    assert r1["C"] < c_res and r1["C"] > 0


# ---- insertion-loss bounds ----
def test_il_bounds_realistic_vs_ideal_and_coupled_resonator_estimate():
    real = fs.realistic_model(F0)
    g = fs.chebyshev_g(3, 0.1)
    els = fs.bpf_top_c(g, F0, 0.25, 27e-9)
    req = fs.harmonic_requirements()
    il_i = float(fs.il_and_rejection([(els, fs.IDEAL)], F0, req)["il"])
    il_r = float(fs.il_and_rejection([(els, real)], F0, req)["il"])
    assert il_i < 0.11
    assert il_r > il_i
    # Classical estimate dIL ~ 4.343 * sum(g) / (FBW * Qu): within +/-40 %
    est = 4.343 * sum(g[1:4]) / (0.25 * 35.0)
    assert il_r == pytest.approx(est, rel=0.4)


def test_proposed_design_meets_budget_and_requirements(tmp_path, monkeypatch):
    monkeypatch.setattr(fs, "ensure_output_dir", lambda: tmp_path)   # do not overwrite real outputs
    res = fs.main(n_runs=200, seed=7, make_plots=False)
    assert (tmp_path / "filter_lpf_realistic.s2p").exists()
    p = res["proposed"]
    assert p["IL_f0_dB"]["BPF_realistic"] <= 3.0
    assert p["IL_f0_dB"]["LPF_realistic"] <= 1.0
    assert 0.5 < p["IL_f0_dB"]["cascade_realistic"] < 4.0
    assert p["all_harmonics_met_nominal"] and p["all_harmonics_met_MC_worst"]
    assert p["skrf_cascade_crosscheck_max_dev_dB"] < 1e-6
    for e in p["BPF_elements"] + p["LPF_elements"]:
        if "L_nH" in e:
            assert e["L_nH"] in fs.LQW18AN_NH
        if "C_pF" in e:
            assert e["C_pF"] in fs.CL10C_PF


def test_rejection_increases_with_q_and_il_decreases():
    els = fs.lpf_ladder(fs.chebyshev_g(7, 0.1), 200e6)
    req = fs.harmonic_requirements()
    lo = fs.Model(**{**fs.realistic_model(F0).__dict__, "Q0": 20.0})
    hi = fs.Model(**{**fs.realistic_model(F0).__dict__, "Q0": 60.0})
    assert float(fs.il_and_rejection([(els, hi)], F0, req)["il"]) < float(
        fs.il_and_rejection([(els, lo)], F0, req)["il"])


# ---- snapping ----
def test_neighbours_and_nearest():
    assert fs.neighbours(25.0, fs.LQW18AN_NH) == (22.0, 27.0)
    assert fs.nearest(26.0, fs.LQW18AN_NH) == 27.0
    assert fs.nearest(1.0, fs.LQW18AN_NH) == 2.2
    assert 33.0 in fs.CL10C_PF and 36.0 in fs.CL10C_PF


# ---- invalid inputs ----
@pytest.mark.parametrize("call", [
    lambda: fs.butterworth_g(0),
    lambda: fs.butterworth_g(2.5),
    lambda: fs.chebyshev_g(5, 0.0),
    lambda: fs.chebyshev_g(5, -0.1),
    lambda: fs.chebyshev_g(5, 5.0),
    lambda: fs.lpf_ladder(fs.butterworth_g(5), 0),
    lambda: fs.lpf_ladder(fs.chebyshev_g(4, 0.1), 200e6),      # unequal terminations
    lambda: fs.bpf_top_c(fs.chebyshev_g(3, 0.1), F0, 0.0, 27e-9),
    lambda: fs.bpf_top_c(fs.chebyshev_g(3, 0.1), F0, 1.2, 27e-9),
    lambda: fs.bpf_top_c(fs.chebyshev_g(3, 0.1), F0, 0.25, -1e-9),
    lambda: fs.bpf_top_c(fs.chebyshev_g(3, 0.1), F0, 0.9, 200e-9),  # negative resonator C / J > G0
    lambda: fs.sparams(fs.lpf_ladder(fs.butterworth_g(3), 200e6), np.array([0.0, 1e6])),
    lambda: fs.sparams([], np.array([1e6])),
    lambda: fs.neighbours(-1.0, fs.CL10C_PF),
    lambda: fs.elliptic_type_lpf((150e6, 400e6), 175e6),
    lambda: fs.Model(ideal=False, Q0=0.0),
    lambda: fs.monte_carlo([(fs.lpf_ladder(fs.butterworth_g(3), 200e6), fs.IDEAL)], F0, {2: 10.0}, n_runs=0),
])
def test_invalid_inputs(call):
    with pytest.raises(ValueError):
        call()


# ---- Monte Carlo determinism ----
def test_monte_carlo_deterministic_with_seed():
    real = fs.realistic_model(F0)
    req = fs.harmonic_requirements()
    nets = [(fs.bpf_top_c(fs.chebyshev_g(3, 0.1), F0, 0.25, 27e-9), real),
            (fs.lpf_ladder(fs.chebyshev_g(7, 0.1), 200e6), real)]
    a = fs.monte_carlo(nets, F0, req, n_runs=300, seed=123, il_limit_dB=4.0)
    b = fs.monte_carlo(nets, F0, req, n_runs=300, seed=123, il_limit_dB=4.0)
    c = fs.monte_carlo(nets, F0, req, n_runs=300, seed=124, il_limit_dB=4.0)
    assert np.array_equal(a["_il_samples"], b["_il_samples"])
    assert a["yield"] == b["yield"] and a["min_margin_per_harmonic_dB"] == b["min_margin_per_harmonic_dB"]
    assert not np.array_equal(a["_il_samples"], c["_il_samples"])
    # tolerances actually perturb the result
    assert a["il_dB"]["max"] > a["il_dB"]["min"]
