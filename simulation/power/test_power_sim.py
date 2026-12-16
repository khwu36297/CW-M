import json
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_power_sim as ps  # noqa: E402

NEEDS_NGSPICE = pytest.mark.skipif(not ps.NGSPICE.exists(), reason="ngspice not installed")


def test_spur_formula_known_case():
    # 1 uV peak, 10 MHz/V, /16, fm 1 MHz -> beta = 6.25e-7 -> 20log10(3.125e-7) = -130.1 dBc
    assert ps.spur_dBc(1e-6, 10e6, 1e6) == pytest.approx(20 * math.log10(3.125e-7), abs=1e-9)


def test_netlist_contains_all_blocks():
    n = ps.netlist("ac")
    for token in ("BCORE", "LFB", "RFB", "CIN", "COUT", "ILOAD", "EFT1", "EFT2"):
        assert token in n
    with pytest.raises(ValueError):
        ps.netlist("bogus")


@NEEDS_NGSPICE
def test_full_run_passes_and_is_self_consistent():
    assert ps.main() == 0
    out = json.loads((ps.RES / "power_rail_sim.json").read_text(encoding="utf-8"))
    assert out["checks"]["ac_and_transient_agree_within_6dB"]
    assert out["startup"]["monotonic_within_1mV"]
    assert out["ac_transfer_boost_to_vco_dB"]["1MHz"] < -80
    assert 20e3 < out["bead_cin_resonance"]["f_Hz"] < 150e3
