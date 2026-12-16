"""ADF4351 register image generator (R0-R5) for the 146.850 MHz CW plan.

Status: CALCULATED; field positions CONFIRMED against ADF4351 Rev. B (2026-12-16,
research/datasheet_notes_batch2.md).
The image must be re-checked against the official datasheet tables and, when
hardware exists, against measured lock/frequency. Loop-filter-dependent settings
(charge-pump current) are PROVISIONAL until the PLL design gate passes.

Write order (datasheet): R5, R4, R3, R2, R1, R0 - R0 last because writing R0
starts VCO band selection.

Run:  py calculations/adf4351_registers.py
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass

from frequency_plan import plan_from_parameters
from params import P, ensure_output_dir, revision

OUTPUT_POWER_CODES = {-4: 0b00, -1: 0b01, 2: 0b10, 5: 0b11}
RF_DIVIDER_CODES = {1: 0, 2: 1, 4: 2, 8: 3, 16: 4, 32: 5, 64: 6}
MUXOUT = {"three-state": 0, "DVDD": 1, "DGND": 2, "R-counter": 3, "N-divider": 4,
          "analog-LD": 5, "digital-LD": 6}
LD_PIN = {"low": 0b00, "digital-LD": 0b01, "high": 0b11}


def cp_current_code(icp_mA: float, rset_ohm: float) -> tuple[int, float]:
    """ADF4351: I_CP = (code + 1) * I_CP,max / 16, with I_CP,max = 25.5 / R_SET [A].
    (Table for R_SET = 5.1 kOhm: 0.31 ... 5.00 mA in 16 steps.) Returns (code, actual mA).
    Requires exact match within 1 % so a wrong RSET cannot silently change the loop."""
    if rset_ohm <= 0 or icp_mA <= 0:
        raise ValueError("RSET and I_CP must be positive")
    icp_max_mA = 25.5 / rset_ohm * 1e3
    best = min(range(16), key=lambda c: abs((c + 1) * icp_max_mA / 16 - icp_mA))
    actual = (best + 1) * icp_max_mA / 16
    if abs(actual - icp_mA) / icp_mA > 0.01:
        raise ValueError(f"I_CP {icp_mA} mA not available with RSET {rset_ohm} ohm (nearest {actual:.3f} mA)")
    return best, actual


def _field(value: int, width: int, lsb: int, name: str) -> int:
    if not 0 <= value < (1 << width):
        raise ValueError(f"{name}={value} does not fit in {width} bits")
    return value << lsb


@dataclass
class RegisterConfig:
    INT: int
    FRAC: int
    MOD: int
    phase: int = 1                 # R1 phase value (1 recommended default)
    prescaler_8_9: int = 0         # 0 = 4/5 (VCO <= 3.6 GHz)
    phase_adjust: int = 0
    low_noise_spur_mode: int = 0   # 0 = low-noise mode, 3 = low-spur mode
    muxout: str = "digital-LD"
    ref_doubler: int = 0
    rdiv2: int = 0
    r_counter: int = 1
    double_buffer: int = 0
    cp_code: int = 7
    ldf_int_n: int = 0             # 0 = FRAC-N lock detect (40 cycles), 1 = INT-N
    ldp_6ns: int = 0               # 0 = 10 ns, 1 = 6 ns (FRAC-N: 10 ns)
    pd_polarity_positive: int = 1  # positive for passive loop filter + non-inverting VCO
    power_down: int = 0
    cp_three_state: int = 0
    counter_reset: int = 0
    band_select_clk_mode_high: int = 0
    abp_3ns: int = 0               # 0 = 6 ns (FRAC-N), 1 = 3 ns (INT-N)
    charge_cancel: int = 0         # INT-N only
    csr: int = 0                   # cycle slip reduction (needs 50 % ref duty) - off
    clk_div_mode: int = 0
    clk_divider: int = 150
    feedback_fundamental: int = 1
    rf_divider: int = 16
    band_select_div: int = 200
    vco_power_down: int = 0
    mtld: int = 1                  # mute till lock detect: RF off until locked
    aux_select: int = 0
    aux_enable: int = 0
    aux_power_dBm: int = -4
    rf_enable: int = 1
    output_power_dBm: int = 5
    ld_pin: str = "digital-LD"


def build_registers(c: RegisterConfig) -> dict[str, int]:
    if c.FRAC >= c.MOD:
        raise ValueError("FRAC must be < MOD")
    r0 = (_field(c.INT, 16, 15, "INT") | _field(c.FRAC, 12, 3, "FRAC") | 0b000)
    r1 = (_field(c.phase_adjust, 1, 28, "phase_adjust") | _field(c.prescaler_8_9, 1, 27, "prescaler")
          | _field(c.phase, 12, 15, "phase") | _field(c.MOD, 12, 3, "MOD") | 0b001)
    r2 = (_field(c.low_noise_spur_mode, 2, 29, "noise_mode") | _field(MUXOUT[c.muxout], 3, 26, "muxout")
          | _field(c.ref_doubler, 1, 25, "doubler") | _field(c.rdiv2, 1, 24, "rdiv2")
          | _field(c.r_counter, 10, 14, "R") | _field(c.double_buffer, 1, 13, "dbuf")
          | _field(c.cp_code, 4, 9, "cp") | _field(c.ldf_int_n, 1, 8, "LDF")
          | _field(c.ldp_6ns, 1, 7, "LDP") | _field(c.pd_polarity_positive, 1, 6, "PD")
          | _field(c.power_down, 1, 5, "PDN") | _field(c.cp_three_state, 1, 4, "CP3")
          | _field(c.counter_reset, 1, 3, "RST") | 0b010)
    r3 = (_field(c.band_select_clk_mode_high, 1, 23, "bsc_mode") | _field(c.abp_3ns, 1, 22, "ABP")
          | _field(c.charge_cancel, 1, 21, "charge_cancel") | _field(c.csr, 1, 18, "CSR")
          | _field(c.clk_div_mode, 2, 15, "clk_div_mode") | _field(c.clk_divider, 12, 3, "clk_div")
          | 0b011)
    r4 = (_field(c.feedback_fundamental, 1, 23, "FB") | _field(RF_DIVIDER_CODES[c.rf_divider], 3, 20, "RFdiv")
          | _field(c.band_select_div, 8, 12, "BSdiv") | _field(c.vco_power_down, 1, 11, "VCO_PD")
          | _field(c.mtld, 1, 10, "MTLD") | _field(c.aux_select, 1, 9, "AUXsel")
          | _field(c.aux_enable, 1, 8, "AUXen") | _field(OUTPUT_POWER_CODES[c.aux_power_dBm], 2, 6, "AUXpwr")
          | _field(c.rf_enable, 1, 5, "RFen") | _field(OUTPUT_POWER_CODES[c.output_power_dBm], 2, 3, "RFpwr")
          | 0b100)
    r5 = _field(LD_PIN[c.ld_pin], 2, 22, "LDpin") | (0b11 << 19) | 0b101  # DB20:19 reserved = 11
    return {"R0": r0, "R1": r1, "R2": r2, "R3": r3, "R4": r4, "R5": r5}


def decode_field(word: int, lsb: int, width: int) -> int:
    return (word >> lsb) & ((1 << width) - 1)


def write_sequence(regs: dict[str, int]) -> list[tuple[str, int]]:
    return [(k, regs[k]) for k in ("R5", "R4", "R3", "R2", "R1", "R0")]


BS_LIMIT_NORMAL_HZ = 125e3   # R3 DB23 = 0 (DS-01 ADF4351 Rev. B p.13, p.21)
BS_LIMIT_FAST_HZ = 500e3     # R3 DB23 = 1, divider <= 254 (DS-01 p.13, p.21)


def checked_band_select_divider(f_pfd_Hz: float) -> int:
    """Band-select divider from design_parameters (DR-003), with datasheet limits asserted."""
    div = int(P("synthesizer", "band_select_divider"))
    fast = int(P("synthesizer", "band_select_clock_mode_high"))
    if not 1 <= div <= (254 if fast else 255):
        raise ValueError(f"band-select divider {div} out of range for mode {'fast' if fast else 'normal'}")
    f_bs = f_pfd_Hz / div
    limit = BS_LIMIT_FAST_HZ if fast else BS_LIMIT_NORMAL_HZ
    if f_bs > limit:
        raise ValueError(f"band-select clock {f_bs/1e3:.2f} kHz exceeds {limit/1e3:.0f} kHz for R3 DB23={fast}")
    return div


def config_from_parameters(rf_enable: int = 1) -> RegisterConfig:
    fp = plan_from_parameters()
    cp_code, _ = cp_current_code(P("synthesizer", "charge_pump_current_mA"), P("synthesizer", "rset_ohm"))
    return RegisterConfig(
        INT=fp.INT, FRAC=fp.FRAC, MOD=fp.MOD,
        prescaler_8_9=0 if fp.prescaler == "4/5" else 1,
        ref_doubler=fp.doubler, rdiv2=fp.div2, r_counter=fp.r_counter, cp_code=cp_code,
        ldf_int_n=1 if fp.mode == "integer-N" else 0, abp_3ns=1 if fp.mode == "integer-N" else 0,
        feedback_fundamental=P("synthesizer", "feedback_fundamental"), rf_divider=fp.output_divider,
        band_select_clk_mode_high=P("synthesizer", "band_select_clock_mode_high"),
        band_select_div=checked_band_select_divider(fp.f_pfd_Hz),
        output_power_dBm=int(P("synthesizer", "rf_output_power_setting_dBm")), rf_enable=rf_enable)


def main() -> dict:
    cfg = config_from_parameters()
    regs = build_registers(cfg)
    cfg_safe = config_from_parameters(rf_enable=0)
    regs_safe = build_registers(cfg_safe)
    result = {
        "status": "CALCULATED register image; every field position CONFIRMED against ADF4351 Rev. B register "
                  "maps and the CP code table (research/datasheet_notes_batch2.md, 2026-12-16). Loop filter per "
                  "ADIsimPLL (ECR-006/007). Hardware lock/frequency NOT yet measured.",
        "parameter_revision": revision(),
        "config": asdict(cfg),
        "registers_hex": {k: f"0x{v:08X}" for k, v in regs.items()},
        "write_order": [k for k, _ in write_sequence(regs)],
        "safe_test_mode_R4_rf_disabled": f"0x{regs_safe['R4']:08X}",
    }
    out = ensure_output_dir() / "adf4351_registers.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    for k, v in write_sequence(regs):
        print(f"{k} = 0x{v:08X}")
    print(f"Safe mode R4 (RF output disabled) = 0x{regs_safe['R4']:08X}")
    print(f"Wrote {out}")
    return result


if __name__ == "__main__":
    main()
