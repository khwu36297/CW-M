import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare_adisimpll as cmp  # noqa: E402


def _result(c1=5.6, c2=150, c3=1.2, r2=180, r3=820, bw=19.15, pm=58.2):
    return {"settings_used": {"Icp_mA": 2.5, "Kvco_MHz_per_V": 40},
            "components_rounded": {"C1_nF": c1, "C2_nF": c2, "C3_nF": c3, "R2_ohm": r2, "R3_ohm": r3},
            "reported_after_rounding": {"loop_bandwidth_kHz": bw, "phase_margin_deg": pm}}


def test_crosscheck_values_pass_their_own_gates():
    out = cmp.compare(_result(), mc_runs=200)
    assert out["all_gates_pass"]
    assert out["independent_recompute"]["bw_kHz"] == pytest.approx(19.15, rel=0.01)
    assert all(v == pytest.approx(1.0) for v in out["ratio_to_crosscheck_values"].values())


def test_wrong_reported_bandwidth_fails_gate():
    out = cmp.compare(_result(bw=30.0), mc_runs=50)
    assert not out["gates"]["bw_within_10pct"]
    assert not out["all_gates_pass"]


def test_missing_component_raises():
    r = _result()
    r["components_rounded"]["C2_nF"] = None
    with pytest.raises(ValueError):
        cmp.compare(r, mc_runs=10)


def test_missing_file_is_blocked(tmp_path):
    assert cmp.main(["x", str(tmp_path / "none.json")]) == 2


def test_template_is_valid_json():
    t = json.loads((Path(cmp.HERE) / "adisimpll_result_TEMPLATE.json").read_text(encoding="utf-8"))
    assert set(t["components_rounded"]) == {"C1_nF", "C2_nF", "C3_nF", "R2_ohm", "R3_ohm"}
