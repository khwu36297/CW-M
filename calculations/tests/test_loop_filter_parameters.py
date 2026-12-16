"""Regression guard: the loop filter stored in design_parameters.json (ECR-007) must keep
the ADIsimPLL design intent (about 20 kHz, about 60 deg) with the ADIsimPLL Kvco."""
import pytest

import pll_loop_filter as lf
from params import P


def _comp():
    return {"C1": P("loop_filter", "C1_F"), "C2": P("loop_filter", "C2_F"), "C3": P("loop_filter", "C3_F"),
            "R2": P("loop_filter", "R2_ohm"), "R3": P("loop_filter", "R3_ohm")}


def test_stored_loop_filter_meets_design_intent():
    m = lf.loop_metrics(_comp(), P("synthesizer", "charge_pump_current_mA") * 1e-3,
                        P("synthesizer", "kvco_MHz_per_V") * 1e6, 146.85)
    assert 17e3 <= m["crossover_Hz"] <= 22e3
    assert m["phase_margin_deg"] >= 55.0
    assert m["crossover_Hz"] == pytest.approx(P("loop_filter", "bw_Hz_expected"), rel=0.01)


def test_stored_loop_filter_monte_carlo():
    mc = lf.monte_carlo(_comp(), P("synthesizer", "charge_pump_current_mA") * 1e-3,
                        P("synthesizer", "kvco_MHz_per_V") * 1e6, 146.85, runs=300)
    assert mc["pm_min_deg"] >= 50.0
