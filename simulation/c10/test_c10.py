"""WO-C10 result checks (read the committed results/c10_mc.json written by run_c10_mc.py) + fast unit checks."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_c10_mc as c10  # noqa: E402

R = json.loads((HERE / "results" / "c10_mc.json").read_text(encoding="utf-8"))


def test_tolerances_follow_es_part_codes():
    assert c10.l_tol(56e-9) == 0.02 and c10.l_tol(33e-9) == 0.05
    assert c10.c_tol_abs(9.0e-12) == 0.25e-12 and c10.c_tol_abs(27e-12) == 0.05 * 27e-12
    els = {e["ref"]: e for e in c10.lpf_c7e()}
    assert els["T4"]["comp"] == "LCpar" and abs(els["T4"]["C"] - 9.0e-12) < 1e-18 and abs(els["C1"]["C"] - 27e-12) < 1e-18


def test_wilson_bound():
    assert 0.98 < c10.wilson_lo(1000, 1000) < 1.0 and c10.wilson_lo(950, 1000) < 0.95


def test_every_block_meets_95pct_with_converged_sample_size():
    for k in ("filters_bpf_lpf_c7e", "pa_bias", "loop_filter"):
        y = R[k]["yield"]
        assert y["meets_95pct"], k
        assert abs(y["yield"] - y["yield_first_half"]) < 0.02, k          # sample-size convergence
    assert R["all_meet_95pct"]


def test_filter_block_uses_qucsator_and_rk31_criterion():
    f = R["filters_bpf_lpf_c7e"]
    assert f["status"].startswith("SIMULATED (qucsator_rf")
    assert f["stats"]["worst_H2_J_ANT_dBc"] <= -46.0
    assert f["yield"]["runs"] >= 1000


def test_loop_filter_nominal_is_the_snapped_es_design():
    n = R["loop_filter"]["nominal"]
    assert abs(n["crossover_Hz"] - 18710) < 50 and abs(n["phase_margin_deg"] - 61.1) < 0.1
