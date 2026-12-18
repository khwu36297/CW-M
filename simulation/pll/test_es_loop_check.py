"""ES loop-filter cross-check (Message 29 item 2): reads es_loop_check.json written by es_loop_check.py."""
import json
from pathlib import Path

D = json.loads((Path(__file__).resolve().parent / "es_loop_check.json").read_text(encoding="utf-8"))


def test_method_reproduces_adisimpll_bw_pm():
    a = D["adisimpll_design_recomputed"]
    assert abs(a["crossover_Hz"] - 20000) < 50 and abs(a["phase_margin_deg"] - 60.0) < 0.2


def test_es_values_match_design_record():
    e = D["es"]
    assert abs(e["crossover_Hz"] - D["design_record"]["bw_Hz_expected"]) < 50
    assert abs(e["phase_margin_deg"] - D["design_record"]["pm_deg_expected"]) < 0.1
    assert e["lock"]["convergence_us"] < 2.0


def test_phase_noise_change_small_and_lock_relative_only():
    assert max(abs(v["delta_dB"]) for v in D["phase_noise_dBcHz"].values()) < 1.0
    assert "RELATIVE" in D["method_check"]["note"]
