"""Tests for simulation/filters/run_filter_sims.py (qucsator_rf vs Python lumped model).

Run from repo root:  py -m pytest simulation/filters -q -p no:anyio
Simulator-dependent tests are skipped if qucsator_rf is missing (CW_QUCSATOR / default path).
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import run_filter_sims as rs  # noqa: E402

EXE = rs.qucsator_path()
needs_sim = pytest.mark.skipif(not EXE.exists(), reason=f"qucsator_rf not found at {EXE}")


@pytest.fixture(scope="module")
def design():
    return rs.design()


# ---------------------------------------------------------------- parser (no simulator needed)
def test_parse_value_forms():
    assert rs.parse_value("+6.66666666666666629659e-01") == pytest.approx(2 / 3)
    assert rs.parse_value("+1.5e-01-j2.5e-03") == pytest.approx(complex(0.15, -0.0025))
    assert rs.parse_value("-9.5e-05+j7.5e-04") == pytest.approx(complex(-9.5e-5, 7.5e-4))
    with pytest.raises(ValueError):
        rs.parse_value("garbage")


def test_parse_dat_blocks():
    txt = ("<Qucs Dataset 1.0.8>\n<indep frequency 2>\n  +1.0e+08\n  +2.0e+08\n</indep>\n"
           "<dep S[2,1] frequency>\n  +5.0e-01-j1.0e-01\n  +2.5e-01+j0.0e+00\n</dep>\n")
    d = rs.parse_dat(txt)
    assert np.allclose(d["frequency"].real, [1e8, 2e8])
    assert np.allclose(d["S[2,1]"], [0.5 - 0.1j, 0.25])


def test_blocked_when_simulator_missing(tmp_path):
    env = dict(os.environ, CW_QUCSATOR=str(tmp_path / "no_such_qucsator.exe"))
    r = subprocess.run([sys.executable, str(HERE / "run_filter_sims.py")], capture_output=True, text=True,
                       env=env, timeout=120)
    assert r.returncode != 0
    assert "BLOCKED" in r.stdout


# ---------------------------------------------------------------- simulator tests
@needs_sim
def test_parser_on_known_series_L(tmp_path):
    """Series 27 nH between 50-ohm ports: S21 = 2*Z0/(2*Z0 + jwL) (complex, negative imaginary part)."""
    net = rs.Netlist("series L check")
    net.L("L1", "in", "out", 27e-9)
    f = np.array([100e6, 146.85e6, 1e9])
    fq, s = rs.sim_sparams(net.text(("in", "out"), f), EXE, tmp_path, "seriesL")
    zl = 1j * 2 * np.pi * fq * 27e-9
    assert np.allclose(s[1], 100 / (100 + zl), rtol=0, atol=1e-12)
    assert np.allclose(s[0], zl / (100 + zl), rtol=0, atol=1e-12)


@needs_sim
def test_rfedd_frequency_dependent_resistor(tmp_path):
    """RFEDD series R(f) = 10*sqrt(f/f0): S21 = 100/(100+R(f))."""
    net = rs.Netlist("RFEDD check")
    net.R_f("RX", "in", "out", 10.0, rs.F0)
    f = np.array([rs.F0, 4 * rs.F0])
    fq, s = rs.sim_sparams(net.text(("in", "out"), f), EXE, tmp_path, "rfedd")
    r = 10 * np.sqrt(fq / rs.F0)
    assert np.allclose(s[1], 100 / (100 + r), atol=1e-12)


@needs_sim
@pytest.mark.parametrize("which", ["bpf", "lpf", "cascade"])
def test_same_model_agreement(which, design, tmp_path):
    B, L = design
    f = np.unique(np.concatenate([np.arange(100e6, 260e6, 0.5e6), np.arange(1, 17) * rs.F0]))
    real = rs.fs.realistic_model(rs.F0)
    sc = rs.calc_s(which, B, L, f, real)
    _, ss = rs.sim_sparams(rs.build("same", which, B, L, f), EXE, tmp_path, which)
    pb = (f >= 125e6) & (f <= 177e6) if which != "lpf" else (f <= 200e6)
    d = np.abs(rs.db(ss[1]) - rs.db(sc[1]))
    assert d[pb].max() < 0.05
    loss_c, loss_s = -rs.db(sc[1]), -rs.db(ss[1])
    i0 = int(np.argmin(np.abs(f - rs.F0)))
    for n in range(2, rs.NH + 1):
        i = int(np.argmin(np.abs(f - n * rs.F0)))
        rc, rsim = loss_c[i] - loss_c[i0], loss_s[i] - loss_s[i0]
        if rc < rs.CEIL:
            assert abs(rc - rsim) < 1.0, f"H{n}"


@needs_sim
def test_ideal_lpf_exact(design, tmp_path):
    B, L = design
    f = np.array([rs.F0, 2 * rs.F0, 3 * rs.F0])
    _, ss = rs.sim_sparams(rs.build("ideal", "lpf", B, L, f), EXE, tmp_path, "ideal")
    sc = rs.calc_s("lpf", B, L, f, rs.fs.IDEAL)
    assert np.allclose(rs.db(ss[1]), rs.db(sc[1]), atol=1e-6)


@needs_sim
@pytest.mark.parametrize("variant", ["same", "layout"])
def test_harmonic_requirement_met(variant, design, tmp_path):
    """Simulated cascade meets R_n (-46 dBc target, credited with the 60 dB ceiling) at H2..H10, and the
    IL at f0 is within the ASSUMED 4 dB budget."""
    B, L = design
    req, req_lim = rs.requirements()
    f = np.array([n * rs.F0 for n in range(1, rs.NH + 1)])
    _, s = rs.sim_sparams(rs.build(variant, "cascade", B, L, f), EXE, tmp_path, variant)
    loss = -rs.db(s[1])
    assert loss[0] <= 4.0
    rej = {n: loss[n - 1] - loss[0] for n in req}
    assert all(v >= 0 for v in rs.margins(rej, req).values())
    assert all(v >= 0 for v in rs.margins(rej, req_lim).values())


@needs_sim
def test_netlist_is_passive_and_reciprocal(design, tmp_path):
    B, L = design
    f = np.linspace(10e6, 3e9, 60)
    _, s = rs.sim_sparams(rs.build("layout", "cascade", B, L, f), EXE, tmp_path, "pas")
    p = rs.passivity(s)
    assert p["min_dissipated_fraction"] >= -1e-9
    assert p["max_reciprocity_error"] < 1e-9


def test_mc_draws_replicate_filter_synthesis(design):
    """Our sample generator must reproduce filter_synthesis.monte_carlo() statistics exactly."""
    B, L = design
    real = rs.fs.realistic_model(rs.F0)
    req, _ = rs.requirements()
    ov = rs.mc_overrides(B, L, 50, rs.MC_SEED)
    pc = rs.fs.il_and_rejection([(B, real), (L, real)], rs.F0, req, ov)
    ref = rs.fs.monte_carlo([(B, real), (L, real)], rs.F0, req, n_runs=50, seed=rs.MC_SEED)
    assert float(np.max(np.ravel(pc["il"]))) == pytest.approx(ref["il_dB"]["max"], abs=1e-12)


# ---------------------------------------------------------------- BPF-ES (ES-stocked redesign)
def test_design_is_es_stocked_bpf(design):
    B, L = design
    assert rs.bpf_name() == rs.fs.PROPOSED_BPF == "BPF-ES"
    for e in B + L:
        if "L" in e:
            assert rs.fs.es_part("L", e["L"] * 1e9) is not None, e["ref"]
        if "C" in e:
            assert rs.fs.es_part("C", e["C"] * 1e12) is not None, e["ref"]


def test_monte_carlo_rejects_bad_network(design, tmp_path):
    B, L = design
    with pytest.raises(ValueError):
        rs.monte_carlo(B, L, EXE, tmp_path, {2: 1.0}, {2: 1.0}, n_runs=1, which="lpf")


@needs_sim
@pytest.mark.parametrize("variant", ["same", "layout"])
def test_bpf_es_simulated_il_and_match(variant, design, tmp_path):
    """Simulated BPF-ES alone: IL <= 3 dB (BPF budget) and S11 <= -15 dB at f0, f0 inside the 3 dB band."""
    B, L = design
    f = np.unique(np.concatenate([np.arange(100e6, 260e6, 0.25e6), [rs.F0]]))
    fq, s = rs.sim_sparams(rs.build(variant, "bpf", B, L, f), EXE, tmp_path, f"bpf_{variant}")
    loss, s11 = -rs.db(s[1]), rs.db(s[0])
    i0 = int(np.argmin(np.abs(fq - rs.F0)))
    assert loss[i0] <= 3.0
    assert s11[i0] <= -15.0
    inband = fq[loss <= loss.min() + 3.0]
    assert inband.min() < rs.F0 - 10e6 and inband.max() > rs.F0 + 10e6


@needs_sim
def test_bpf_alone_mc_small(design, tmp_path, monkeypatch):
    """Short simulator MC (10 runs) of the BPF alone reproduces the Python IL run by run."""
    B, L = design
    req, req_lim = rs.requirements()
    monkeypatch.setattr(rs, "NETDIR", tmp_path)   # do not overwrite the archived run-0 netlist
    summ, rows = rs.monte_carlo(B, L, EXE, tmp_path, req, req_lim, "same", n_runs=10, which="bpf", workers=4)
    assert summ["network"] == "bpf" and summ["IL_budget_dB"] == 3.0
    assert summ["per_run_IL_diff_dB"]["max_abs"] < 1e-6
    assert summ["sim"]["IL_dB"]["max"] <= 3.0
