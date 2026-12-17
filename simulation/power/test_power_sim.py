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
def test_full_run_passes_and_is_self_consistent(tmp_path, monkeypatch):
    # ECR-019 test hygiene: run into tmp_path; never overwrite the committed results/netlists
    monkeypatch.setattr(ps, "RES", tmp_path / "results")
    monkeypatch.setattr(ps, "NETS", tmp_path / "netlists")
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


# ---- ECR-016 bench overvoltage cut-off (owner Q-C1, Message 19) ----
def _ovp():
    return json.loads((ps.RES / "bench_ovp.json").read_text(encoding="utf-8"))


def test_ovp_values_match_schematic_spec():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hardware" / "cw_tx"))
    import netlist_spec as spec
    import run_bench_ovp as ovp
    val = {"R_OVT1": "RT", "R_OVB1": "RB", "R_OVH1": "RH", "R_OVK1": "RK", "R_OVBE1": "RBE", "R_GOV1": "RG", "R_QREV1": "RQREV"}
    units = {"k": 1e3}
    for ref, key in val.items():
        v = spec.PARTS[ref]["value"]
        num = float(v[:-1]) * units[v[-1]] if v[-1] in units else float(v)
        assert num == pytest.approx(ovp.R[key]), ref
    assert spec.PARTS["C_GOV1"]["value"] == "100n" and ovp.CGS == pytest.approx(100e-9)
    assert spec.PARTS["U_OV1"]["lib_id"] == "cw_tx:MMTL431A"            # Diotec R(1) K(2) A(3), not TL431DBZ


def test_ovp_threshold_window_and_hotplug():
    d = _ovp()
    assert d["PASS"] is True and all(d["checks"].values())
    w = d["window_analytic"]
    assert w["trip_corrected"]["min_V"] > 4.3 and w["trip_corrected"]["max_V"] <= 5.5
    assert 4.3 < d["ramp_sim"]["trip_input_V"] <= 5.5 and d["ramp_sim"]["release_input_V"] > 4.3
    assert {h["V"] for h in d["hotplug"]} >= {5.5, 6.0, 9.0, 12.0}
    assert d["worst_hotplug_vsys_V_up_to_12V"] < 6.0
    assert d["worst_vgs_abs_V_up_to_12V"] <= 12.0


def test_ovp_beyond_range_is_reported_not_claimed():
    d = _ovp()
    assert d["beyond_range_20V"]["vds_max_V"] > 30.0          # why the protected range stops at 12 V


# ---- WO-C1 UVLO restart cycling + ECR-016 start-up / slow ramp (G6-B4 conditions 1-2, owner Messages 20-22) ----
def _c1():
    return json.loads((ps.RES / "wo_c1_uvlo.json").read_text(encoding="utf-8"))


def test_wo_c1_covers_owner_range_and_path_corners():
    d = _c1()
    vs = {r["Vset"] for r in d["steady_runs"]}
    assert vs >= {3.8, 4.0, 4.2}
    assert {r["Rlead"] for r in d["steady_runs"]} >= {0.1, 0.2, 0.3} and {r["Rptc"] for r in d["steady_runs"]} >= {0.0, 0.25}
    assert d["model"]["VHYST_V"] <= 0.015 and d["model"]["VRTH_V"] >= 3.126      # worst-case LP3470 corner


def test_wo_c1_no_cycling_in_allowed_setup_and_ramp_ok():
    d = _c1()
    assert d["PASS"] is True and all(d["checks"].values())
    for r in d["steady_runs"]:
        if r["Rptc"] == 0 and r["Rlead"] <= 0.2:
            assert not r["restart_cycling"] and r["vin_sys_min_surge_fine_V"] > 3.126     # strict, fine-step surge
            assert 1.5 < r["t_Q_OV1_on_ms"] < 5 and 195 < r["t_EN_ms"] < 215
    rp = d["slow_ramp"]
    assert rp["vsys_max_V"] < 6.0 and rp["cut_off_at_input_V"] < 6.0 and not rp["second_cut_off"]
    assert rp["reconnect_at_input_V"] is not None and not rp["second_reconnect"]


def _lim():
    return json.loads((ps.RES / "wo_c1_limits.json").read_text(encoding="utf-8"))


def test_surge_minimum_converged():
    d = _lim()
    assert all(abs(c["delta_mV"]) < 5.0 for c in d["convergence"])


def test_tp0_keydown_criterion_values():
    d = _lim()
    vmb = d["V_min_board_keydown_V"]
    assert set(vmb) == {"3.8", "4.0", "4.2"}
    for v, lim in d["lead_limits"].items():
        assert lim["R_star_ohm"] > 0.2
        # the criterion implies a loop resistance <= R*/1.5
        assert (float(v) - vmb[v]) / lim["i_keydown_A"] <= lim["R_star_ohm"] / 1.5 + 1e-6
    assert d["setpoint_independent_drop_rule_V"] <= 0.07 + 1e-9
    tp0 = (Path(__file__).resolve().parents[2] / "test" / "procedures" / "TP-0_power_bringup.md").read_text(encoding="utf-8")
    for v in vmb.values():
        assert f"{v:.2f} V" in tp0
