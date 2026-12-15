import math

import numpy as np
import pytest

import pll_loop_filter as lf

ICP, KV, N = 2.5e-3, 40e6, 146.85


@pytest.fixture(scope="module")
def ideal():
    return lf.synthesize(20e3, 60.0, ICP, KV, N)


def test_synthesis_recovered_by_independent_open_loop(ideal):
    m = lf.loop_metrics(ideal, ICP, KV, N)
    assert m["crossover_Hz"] == pytest.approx(20e3, rel=1e-3)
    assert m["phase_margin_deg"] == pytest.approx(60.0, abs=0.1)


def test_values_physical_and_ordered(ideal):
    for k in ("C1", "C2", "C3", "R2", "R3"):
        assert ideal[k] > 0
    assert ideal["C2"] > ideal["C1"] > ideal["C3"]      # usual 3rd-order ordering
    assert ideal["T3"] == pytest.approx(0.4 * ideal["T1"])


def test_zero_and_pole_time_constants(ideal):
    # T2 = R2*C2 is the loop zero
    assert ideal["R2"] * ideal["C2"] == pytest.approx(ideal["T2"], rel=1e-9)


def test_gain_scaling_rule():
    # Doubling Icp*Kvco with fixed time constants doubles capacitances (impedance halves)
    a = lf.synthesize(20e3, 60.0, ICP, KV, N)
    b = lf.synthesize(20e3, 60.0, 2 * ICP, KV, N)
    assert b["C2"] / a["C2"] == pytest.approx(2.0, rel=1e-9)
    assert b["R2"] / a["R2"] == pytest.approx(0.5, rel=1e-9)


def test_z_filter_dc_limit(ideal):
    # At very low frequency the network is capacitive: |Z| ~ 1/(w*(C1+C2+C3))
    w = np.array([2 * math.pi * 1.0])
    z = lf.z_filter(w, ideal["C1"], ideal["C2"], ideal["C3"], ideal["R2"], ideal["R3"])[0]
    assert abs(z) == pytest.approx(1 / (w[0] * (ideal["C1"] + ideal["C2"] + ideal["C3"])), rel=1e-3)


def test_snap():
    assert lf.snap(5.23e-9, lf.E12) == pytest.approx(5.6e-9)
    assert lf.snap(189.0, lf.E24) == pytest.approx(180.0)
    assert lf.snap(9.9, lf.E12) == pytest.approx(10.0)
    with pytest.raises(ValueError):
        lf.snap(0, lf.E12)


def test_invalid_inputs():
    with pytest.raises(ValueError):
        lf.synthesize(20e3, 95.0, ICP, KV, N)
    with pytest.raises(ValueError):
        lf.synthesize(20e3, 60.0, ICP, KV, N, t31=1.5)


def test_monte_carlo_deterministic(ideal):
    a = lf.monte_carlo(ideal, ICP, KV, N, runs=50, seed=1)
    b = lf.monte_carlo(ideal, ICP, KV, N, runs=50, seed=1)
    assert a == b
