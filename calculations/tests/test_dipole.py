"""Tests for calculations/dipole.py against textbook values and basic network math."""
import math

import numpy as np
import pytest

import dipole as d

F = d.F_TARGET_HZ
LAM = d.C0 / F


def test_lambda_and_half_wave():
    assert LAM == pytest.approx(2.0415, abs=1e-3)
    assert LAM / 2 == pytest.approx(1.0207, abs=1e-3)


def test_thin_half_wave_textbook_impedance():
    # Balanis: thin lambda/2 dipole Z = 73.1 + j42.5 ohm
    z = d.carter_Z(LAM / 2, 1e-6 * LAM, F)
    assert z.real == pytest.approx(73.1, abs=0.3)
    assert z.imag == pytest.approx(42.5, abs=0.5)


def test_half_wave_directivity_is_2p15_dBi():
    assert d.directivity_dBi(LAM / 2, 1e-6 * LAM, F) == pytest.approx(2.15, abs=0.02)


@pytest.mark.parametrize("d_mm", d.CANDIDATE_DIAMETERS_MM)
def test_resonance_slightly_shorter_than_half_wave(d_mm):
    L = d.resonant_length(d_mm / 2000)
    assert 0.46 * LAM < L < 0.5 * LAM
    assert abs(d.carter_Z(L, d_mm / 2000, F).imag) < 1e-3
    # resonant resistance below the 73 ohm half-wave value, in the textbook 60-70 ohm range
    assert 60 < d.carter_Z(L, d_mm / 2000, F).real < 70


def test_thicker_conductor_is_shorter_and_broader():
    cases = [d.design_case(x) for x in (1.0, 6.0)]
    assert cases[1]["resonant_length_total_m"] < cases[0]["resonant_length_total_m"]
    assert cases[1]["swr2_bandwidth_MHz"] > cases[0]["swr2_bandwidth_MHz"]


def test_selected_design_meets_swr_with_margin():
    c = d.design_case(2.0)
    assert c["swr_at_146p85_unmatched"] < 1.5
    assert c["swr2_band_MHz"][0] < 146.85 < c["swr2_band_MHz"][1]
    # longer -> lower frequency, about -f/L per unit length
    assert c["tuning_MHz_per_cm_total_length"] == pytest.approx(-146.85 / 98.0, rel=0.05)


def test_swr_math():
    assert float(d.swr_from_z(50.0)) == pytest.approx(1.0)
    assert float(d.swr_from_z(100.0)) == pytest.approx(2.0)
    assert float(d.swr_from_z(25.0)) == pytest.approx(2.0)
    assert float(d.swr_from_z(73.1)) == pytest.approx(1.462, abs=1e-3)
    # SWR 2 -> |G| = 1/3, RL 9.54 dB, mismatch loss 0.51 dB
    assert float(d.return_loss_dB(100.0)) == pytest.approx(9.542, abs=1e-3)
    assert float(d.mismatch_loss_dB(100.0)) == pytest.approx(0.512, abs=1e-3)


def test_bandwidth_finder_on_synthetic_curve():
    f = np.linspace(0, 10, 1001)
    s = 1 + (f - 5) ** 2
    lo, hi, bw = d.swr_bandwidth(f, s, 2.0)
    assert lo == pytest.approx(4.0, abs=1e-3) and hi == pytest.approx(6.0, abs=1e-3)
    assert bw == pytest.approx(2.0, abs=2e-3)


def test_cable_loss_masks_swr():
    assert d.swr_seen_through_cable(2.0, 0.0) == pytest.approx(2.0)
    assert d.swr_seen_through_cable(2.0, 1.0) < 2.0


def test_l_match_gives_50_ohm():
    zl = complex(65.0, 0.0)
    m = d.l_network_match(zl)
    w = 2 * math.pi * F
    yc = 1j * w * m["shunt_C_pF"] * 1e-12
    zin = 1 / (1 / zl + yc) + 1j * w * m["series_L_nH"] * 1e-9
    assert zin.real == pytest.approx(50.0, abs=0.01)
    assert zin.imag == pytest.approx(0.0, abs=0.01)


def test_ground_effect_converges_to_free_space():
    a = 0.001
    L = d.resonant_length(a)
    z_hi = d.horizontal_over_pec_Z(L, a, F, 50.0)
    assert abs(z_hi - d.carter_Z(L, a, F)) < 1.5
    # mutual impedance of side-by-side lambda/2 dipoles at d -> 0 equals self R (73.1)
    assert d.mutual_Z_side_by_side(LAM / 2, 1e-6 * LAM, F).real == pytest.approx(73.1, abs=0.3)


def test_thin_wire_guard():
    with pytest.raises(ValueError):
        d.carter_Z_max(0.1, 0.01, F)


def test_main_writes_outputs():
    out = d.main(2.0)
    assert out["_status"].startswith("CALCULATED")
    assert "SIMULATED" not in out["candidates"][0]["status"]
    assert (d.ensure_output_dir() / "dipole.json").exists()
    assert (d.ensure_output_dir() / "dipole_swr.png").exists()
