import pytest

import adf4351_registers as ar


@pytest.fixture(scope="module")
def regs():
    return ar.build_registers(ar.config_from_parameters())


def test_control_bits(regs):
    for i in range(6):
        assert regs[f"R{i}"] & 0b111 == i


def test_r0_int_frac(regs):
    assert ar.decode_field(regs["R0"], 15, 16) == 146
    assert ar.decode_field(regs["R0"], 3, 12) == 17
    assert regs["R0"] >> 31 == 0


def test_r1_mod_prescaler_phase(regs):
    assert ar.decode_field(regs["R1"], 3, 12) == 20
    assert ar.decode_field(regs["R1"], 27, 1) == 0      # 4/5 prescaler, VCO < 3.6 GHz
    assert ar.decode_field(regs["R1"], 15, 12) == 1


def test_r2_reference_and_cp(regs):
    r2 = regs["R2"]
    assert ar.decode_field(r2, 14, 10) == 1           # R counter (ECR-005)
    assert ar.decode_field(r2, 25, 1) == 0            # doubler off
    assert ar.decode_field(r2, 24, 1) == 1            # RDIV2 on (ECR-005): 32 MHz / 2 / 1 = 16 MHz, 50 % duty
    assert ar.decode_field(r2, 9, 4) == 7             # 2.50 mA with RSET 5.1k
    assert ar.decode_field(r2, 6, 1) == 1             # positive PD polarity
    assert ar.decode_field(r2, 8, 1) == 0             # FRAC-N lock detect
    assert ar.decode_field(r2, 26, 3) == 6            # MUXOUT digital lock detect
    assert ar.decode_field(r2, 5, 1) == 0             # not powered down


def test_r4_divider_power_mtld(regs):
    r4 = regs["R4"]
    assert ar.decode_field(r4, 23, 1) == 1            # fundamental feedback
    assert ar.decode_field(r4, 20, 3) == 4            # /16
    assert ar.decode_field(r4, 12, 8) == 130          # band select divider (DR-003: 16 MHz / 130 = 123.08 kHz)
    assert ar.decode_field(r4, 10, 1) == 1            # mute till lock detect
    assert ar.decode_field(r4, 5, 1) == 1             # RF out enabled
    assert ar.decode_field(r4, 8, 1) == 0             # AUX disabled


def test_r5_reserved_pattern(regs):
    assert regs["R5"] == 0x00580005


def test_safe_mode_only_rf_enable_differs(regs):
    safe = ar.build_registers(ar.config_from_parameters(rf_enable=0))
    assert safe["R4"] ^ regs["R4"] == 1 << 5
    for k in ("R0", "R1", "R2", "R3", "R5"):
        assert safe[k] == regs[k]


def test_write_order(regs):
    assert [k for k, _ in ar.write_sequence(regs)] == ["R5", "R4", "R3", "R2", "R1", "R0"]


def test_cp_current_codes():
    assert ar.cp_current_code(2.50, 5100) == (7, pytest.approx(2.5))
    assert ar.cp_current_code(5.00, 5100)[0] == 15
    assert ar.cp_current_code(0.3125, 5100)[0] == 0
    with pytest.raises(ValueError):
        ar.cp_current_code(2.50, 4700)               # RSET mismatch must not silently pass


def test_field_overflow_rejected():
    with pytest.raises(ValueError):
        ar.build_registers(ar.RegisterConfig(INT=70000, FRAC=0, MOD=2))
    with pytest.raises(ValueError):
        ar.build_registers(ar.RegisterConfig(INT=93, FRAC=125, MOD=125))


def test_eval_default_image_reconstruction():
    """Cross-check of the bit map: rebuild the widely published ADF4351 evaluation-
    software default image (R1=0x08008011, R2=0x00004E42, R3=0x000004B3,
    R4=0x00EC803C, R5=0x00580005). Source to be confirmed in source register."""
    c = ar.RegisterConfig(INT=0, FRAC=0, MOD=2, prescaler_8_9=1, muxout="three-state",
                          cp_code=7, rf_divider=64, band_select_div=200, mtld=0)
    r = ar.build_registers(c)
    assert r["R1"] == 0x08008011
    assert r["R2"] == 0x00004E42
    assert r["R3"] == 0x000004B3
    assert r["R4"] == 0x00EC803C
    assert r["R5"] == 0x00580005


def test_band_select_limits_dr003(regs):
    assert ar.decode_field(regs["R3"], 23, 1) == 0                 # normal band-select clock mode
    assert 16e6 / ar.decode_field(regs["R4"], 12, 8) <= ar.BS_LIMIT_NORMAL_HZ
    assert regs["R4"] == 0x00C8243C                                # owner-expected value, confirmed by generator


def test_band_select_divider_rejected_when_too_fast(monkeypatch):
    import adf4351_registers as m
    real = m.P
    monkeypatch.setattr(m, "P", lambda s, k: 120 if k == "band_select_divider" else real(s, k))
    with pytest.raises(ValueError):
        m.checked_band_select_divider(16e6)                        # 133.3 kHz > 125 kHz
