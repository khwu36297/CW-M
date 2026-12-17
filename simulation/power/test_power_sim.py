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
    # RK-30 (2026-12-17): Murata bead subcircuit and the damping branch replace the behavioural LFB/RFB bead
    for token in ("BCORE", "XFB v5 vin BLM18PG121SN1", ".SUBCKT BLM18PG121SN1", "CDMP", "RDMP", "CIN", "COUT", "ILOAD",
                  "EFT1", "EFT2"):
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
    assert 10e3 <= out["bead_cin_resonance"]["f_Hz"] <= 200e3
    assert out["bead_cin_resonance"]["peak_transfer_dB"] < -40      # damped (RK-30); undamped was about -35 dB


def test_power_params_use_derated_caps():
    assert ps.p("ldo_cin_F") == pytest.approx(4.8e-6) and ps.p("damp_C_F") == pytest.approx(27.4e-6)
    assert ps.p("damp_R_ohm") == 0.15 and ps.p("boost_cout_F") == pytest.approx(9.6e-6)


def _rk30():
    return json.loads((ps.RES / "rk30_damping.json").read_text(encoding="utf-8"))


def test_rk30_covers_bead_dc_bias_and_cap_corners():
    d = _rk30()
    assert len(d["corners"]) == 9 and d["bead_dc_bias_k"] == {"0A": 1.0, "k0.7": 0.7, "k0.35": 0.35}
    assert d["bead_L0_uH"] == pytest.approx(0.872, abs=0.005)
    fl = [r["f_bead_CRFI1_kHz"] for r in d["corners"]]
    assert min(fl) < 100 < max(fl)                                   # the ~100 kHz bead + C_RFI1 resonance is inside


def test_rk30_pass_and_r_choice():
    d = _rk30()
    assert d["PASS"] is True and d["R_chosen_ohm"] == 0.15
    lo, hi = d["R_opt_range_ohm"]
    assert lo <= 0.15 <= hi
    for r in d["corners"]:
        ch = r["results"]["R0.15"]
        assert ch["vin_peak_dB"] <= 1.0 and r["results"]["no_damping"]["vin_peak_dB"] > ch["vin_peak_dB"] + 2
        assert ch["spur_typ_dBc"] <= -46 and ch["spur_worst_dBc"] <= -40
