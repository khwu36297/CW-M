from fractions import Fraction

import pytest

import frequency_plan as fpm

F0 = 146_850_000.0


def test_baseline_plan_exact():
    fp = fpm.plan(F0, 25e6, output_divider=16, mod=125)
    assert (fp.INT, fp.FRAC, fp.MOD) == (93, 123, 125)
    assert fp.f_vco_Hz == 2_349_600_000.0
    assert fp.f_pfd_Hz == 25e6
    assert fp.f_error_Hz == 0.0
    assert fp.prescaler == "4/5"
    assert fp.mode == "fractional-N"


def test_independent_check_integer_arithmetic():
    # Independent route: everything in integer Hz, no floats, no Fraction helper in module.
    vco = 146_850_000 * 16
    int_part, rem = divmod(vco, 25_000_000)
    assert int_part == 93
    assert rem * 125 % 25_000_000 == 0
    assert rem * 125 // 25_000_000 == 123
    assert (93 * 125 + 123) * 25_000_000 // 125 // 16 == 146_850_000


def test_auto_divider_selects_16():
    assert fpm.choose_output_divider(F0) == 16
    assert 2.2e9 <= F0 * 16 <= 4.4e9
    assert not 2.2e9 <= F0 * 8      # /8 would put VCO below range


def test_reduced_fraction_when_mod_free():
    fp = fpm.plan(F0, 25e6, output_divider=16)
    assert Fraction(fp.FRAC, fp.MOD) == Fraction(123, 125)


def test_usb_tone_is_700Hz():
    fp = fpm.plan(F0, 25e6, output_divider=16, mod=125)
    assert fp.f_out_Hz - 146_849_300.0 == pytest.approx(700.0)


def test_pfd_equation():
    assert fpm.pfd_frequency(25e6, 0, 0, 1) == 25e6
    assert fpm.pfd_frequency(25e6, 1, 1, 1) == 25e6
    assert fpm.pfd_frequency(24e6, 0, 0, 10) == 2.4e6


@pytest.mark.parametrize("kwargs", [
    dict(r_counter=0), dict(r_counter=1024), dict(doubler=2),
])
def test_invalid_reference_settings(kwargs):
    with pytest.raises(ValueError):
        fpm.plan(F0, 25e6, output_divider=16, **kwargs)


def test_invalid_divider_and_vco_range():
    with pytest.raises(ValueError):
        fpm.plan(F0, 25e6, output_divider=3)
    with pytest.raises(ValueError):
        fpm.plan(F0, 25e6, output_divider=8)        # VCO 1174.8 MHz < 2.2 GHz
    with pytest.raises(ValueError):
        fpm.plan(-1, 25e6)


def test_mod_that_cannot_represent_fraction():
    with pytest.raises(ValueError):
        fpm.plan(F0, 25e6, output_divider=16, mod=100)


def test_integer_boundary_spur_offset():
    fp = fpm.plan(F0, 25e6, output_divider=16, mod=125)
    ib = fpm.integer_boundary_spur(fp)
    assert ib["offset_at_vco_kHz"] == pytest.approx(-400.0)
    assert ib["offset_at_rf_output_kHz"] == pytest.approx(-25.0)
    assert abs(ib["offset_at_rf_output_kHz"]) > 12.5   # falls in spurious domain


def test_band_select_divider():
    assert fpm.band_select_divider(25e6, 125e3) == 200
    with pytest.raises(ValueError):
        fpm.band_select_divider(50e6, 125e3)          # 400 > 255


def test_integer_n_alternatives_exact():
    alts = {a["case"][0]: a for a in fpm.reference_alternatives(F0, 16)}
    assert alts["C"]["valid"] and alts["C"]["mode"] == "integer-N" and alts["C"]["INT"] == 11748
    assert alts["D"]["valid"] and alts["D"]["INT"] == 979 and alts["D"]["f_pfd_kHz"] == 2400
    for a in alts.values():
        if a["valid"]:
            assert a["f_error_Hz"] == 0
    # Lower PFD -> higher in-band noise floor, relative to 16 MHz baseline (FOM-independent)
    assert alts["C"]["relative_inband_pn_dB"] == pytest.approx(10 * __import__("math").log10(16e6 / 200e3), abs=1e-9)
    assert alts["B"]["relative_inband_pn_dB"] == pytest.approx(-10 * __import__("math").log10(25 / 16), abs=1e-9)


def test_error_budget_math():
    b = fpm.frequency_error_budget(F0, {"a": 1.0, "b": 1.0}, 0.0, 0.0, 1000.0)
    assert b["worst_case_Hz"] == pytest.approx(2 * 146.85)
    assert b["rss_Hz"] == pytest.approx(2 ** 0.5 * 146.85)
    assert b["allowed_total_ppm"] == pytest.approx(6.8097, abs=1e-4)
    with pytest.raises(ValueError):
        fpm.frequency_error_budget(F0, {"a": -1.0}, 0, 0, 1000)


def test_half_ppm_is_73_4Hz():
    b = fpm.frequency_error_budget(F0, {"tcxo": 0.5}, 0, 0, 1000)
    assert b["terms_Hz"]["tcxo"] == pytest.approx(73.425)


def test_baseline_32MHz_tcxo_plan():
    fp = fpm.plan(F0, 32e6, r_counter=2, output_divider=16, mod=20)
    assert (fp.INT, fp.FRAC, fp.MOD, fp.f_pfd_Hz, fp.f_error_Hz) == (146, 17, 20, 16e6, 0.0)
    assert fpm.band_select_divider(fp.f_pfd_Hz, 125e3) == 128
    # independent integer check: 32 MHz / 2 = 16 MHz; (146*20+17)*16 MHz/20/16 = 146.85 MHz
    assert (146 * 20 + 17) * 16_000_000 // 20 // 16 == 146_850_000
    alts = {a["case"][0]: a for a in fpm.reference_alternatives(F0, 16)}
    e = alts["A"]
    assert e["valid"] and (e["INT"], e["FRAC"], e["MOD"]) == (146, 17, 20) and e["f_error_Hz"] == 0
    assert e["integer_boundary"]["offset_at_rf_output_kHz"] == pytest.approx(-150.0)


def test_plan_from_parameters_is_ecr005_baseline():
    fp = fpm.plan_from_parameters()
    assert (fp.div2, fp.r_counter, fp.doubler) == (1, 1, 0)
    assert fp.f_pfd_Hz == 16e6
    assert (fp.INT, fp.FRAC, fp.MOD) == (146, 17, 20)
    assert fp.f_out_Hz == 146_850_000.0


def test_rdiv2_and_r2_plans_are_equivalent():
    a = fpm.plan(F0, 32e6, div2=1, r_counter=1, output_divider=16, mod=20)
    b = fpm.plan(F0, 32e6, div2=0, r_counter=2, output_divider=16, mod=20)
    assert (a.f_pfd_Hz, a.INT, a.FRAC, a.MOD, a.f_out_Hz) == (b.f_pfd_Hz, b.INT, b.FRAC, b.MOD, b.f_out_Hz)


def test_no_module_builds_its_own_plan():
    """Guard against callers that drop a reference-path setting (found during ECR-005)."""
    import re
    from pathlib import Path
    root = Path(fpm.__file__).resolve().parents[1]
    offenders = []
    for f in list((root / "calculations").glob("*.py")) + list((root / "simulation").rglob("*.py")):
        if f.name in ("frequency_plan.py",) or f.name.startswith("test_"):
            continue
        if re.search(r'plan\(P\("carrier"', f.read_text(encoding="utf-8")):
            offenders.append(f.name)
    assert offenders == [], f"use frequency_plan.plan_from_parameters() in {offenders}"
