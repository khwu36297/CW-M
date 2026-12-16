"""ADF4351 frequency plan, frequency-error budget and reference-plan alternatives.

Status: CALCULATED (arithmetic only). This is NOT a verified synthesizer design:
datasheet limits used below are marked and must be confirmed against the official
ADF4351 datasheet revision recorded in research/source_register.md.

Run:  py calculations/frequency_plan.py
Outputs: calculations/output/frequency_plan.json and a printed summary.
"""
from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from fractions import Fraction

from params import P, ensure_output_dir, revision

# --- ADF4351 limits used for bound checks (datasheet values; see source register) ---
VCO_MIN_HZ = 2.2e9
VCO_MAX_HZ = 4.4e9
VALID_OUTPUT_DIVIDERS = (1, 2, 4, 8, 16, 32, 64)
MOD_MIN, MOD_MAX = 2, 4095
INT_MAX = 65535
INT_MIN_PRESCALER_4_5 = 23
INT_MIN_PRESCALER_8_9 = 75
PRESCALER_4_5_MAX_VCO_HZ = 3.6e9
PFD_MAX_FRAC_HZ = 32e6     # conservative figure for fractional-N; confirm in datasheet
PFD_MAX_INT_HZ = 45e6      # integer-N (ABP = 3 ns) figure; confirm in datasheet
R_COUNTER_MAX = 1023


@dataclass
class FreqPlan:
    f_ref_Hz: float
    doubler: int
    div2: int
    r_counter: int
    f_pfd_Hz: float
    output_divider: int
    f_vco_Hz: float
    INT: int
    FRAC: int
    MOD: int
    N: float
    prescaler: str
    f_out_Hz: float
    f_error_Hz: float
    mode: str  # "fractional-N" or "integer-N"


def pfd_frequency(f_ref_Hz: float, doubler: int, div2: int, r_counter: int) -> float:
    """f_PFD = f_REF * (1 + D) / (R * (1 + T))   (ADF4351 datasheet R2 equation)."""
    if f_ref_Hz <= 0:
        raise ValueError("reference frequency must be positive")
    if doubler not in (0, 1) or div2 not in (0, 1):
        raise ValueError("doubler and div2 must be 0 or 1")
    if not 1 <= r_counter <= R_COUNTER_MAX:
        raise ValueError(f"R counter must be 1..{R_COUNTER_MAX}")
    return f_ref_Hz * (1 + doubler) / (r_counter * (1 + div2))


def choose_output_divider(f_out_Hz: float) -> int:
    """Smallest divider that puts the VCO inside its 2.2-4.4 GHz range."""
    for d in VALID_OUTPUT_DIVIDERS:
        if VCO_MIN_HZ <= f_out_Hz * d <= VCO_MAX_HZ:
            return d
    raise ValueError(f"{f_out_Hz} Hz cannot be synthesised with dividers {VALID_OUTPUT_DIVIDERS}")


def plan(f_out_Hz: float, f_ref_Hz: float, *, doubler=0, div2=0, r_counter=1,
         output_divider: int | None = None, mod: int | None = None) -> FreqPlan:
    """Compute INT/FRAC/MOD for a fundamental-feedback (N counts the VCO) configuration.

    If `mod` is None the exact reduced fraction is used. Raises ValueError when any
    field leaves its legal range or when the result is not exact.
    """
    if f_out_Hz <= 0:
        raise ValueError("output frequency must be positive")
    d = output_divider or choose_output_divider(f_out_Hz)
    if d not in VALID_OUTPUT_DIVIDERS:
        raise ValueError(f"invalid output divider {d}")
    f_vco = f_out_Hz * d
    if not VCO_MIN_HZ <= f_vco <= VCO_MAX_HZ:
        raise ValueError(f"VCO {f_vco/1e6:.3f} MHz outside 2200-4400 MHz")
    f_pfd = pfd_frequency(f_ref_Hz, doubler, div2, r_counter)

    # Exact rational arithmetic (Hz values here are integers or exact decimals).
    n_exact = Fraction(str(f_vco)) / Fraction(str(f_pfd))
    INT = math.floor(n_exact)
    frac_part = n_exact - INT
    if frac_part == 0:
        FRAC, MOD, mode = 0, (mod or 2), "integer-N"
    else:
        if mod is None:
            FRAC, MOD = frac_part.numerator, frac_part.denominator
        else:
            FRAC_f = frac_part * mod
            if FRAC_f.denominator != 1:
                raise ValueError(f"MOD={mod} cannot represent fractional part {frac_part}")
            FRAC, MOD = int(FRAC_f), mod
        mode = "fractional-N"
    if not MOD_MIN <= MOD <= MOD_MAX:
        raise ValueError(f"MOD {MOD} outside {MOD_MIN}..{MOD_MAX}")
    if not 0 <= FRAC < MOD:
        raise ValueError("FRAC must satisfy 0 <= FRAC < MOD")

    prescaler = "4/5" if f_vco <= PRESCALER_4_5_MAX_VCO_HZ else "8/9"
    int_min = INT_MIN_PRESCALER_4_5 if prescaler == "4/5" else INT_MIN_PRESCALER_8_9
    if not int_min <= INT <= INT_MAX:
        raise ValueError(f"INT {INT} outside {int_min}..{INT_MAX} for prescaler {prescaler}")
    pfd_max = PFD_MAX_INT_HZ if mode == "integer-N" else PFD_MAX_FRAC_HZ
    if f_pfd > pfd_max:
        raise ValueError(f"PFD {f_pfd/1e6} MHz exceeds {pfd_max/1e6} MHz for {mode}")

    n_val = INT + Fraction(FRAC, MOD)
    f_vco_actual = n_val * Fraction(str(f_pfd))
    f_out_actual = f_vco_actual / d
    return FreqPlan(f_ref_Hz, doubler, div2, r_counter, f_pfd, d, float(f_vco_actual),
                    INT, FRAC, MOD, float(n_val), prescaler, float(f_out_actual),
                    float(f_out_actual - Fraction(str(f_out_Hz))), mode)


def band_select_divider(f_pfd_Hz: float, f_bs_max_Hz: float) -> int:
    """Band-select clock divider: ceil(f_PFD / f_BS,max), must be 1..255."""
    div = math.ceil(f_pfd_Hz / f_bs_max_Hz)
    if not 1 <= div <= 255:
        raise ValueError(f"band-select divider {div} out of range 1..255")
    return div


def integer_boundary_spur(fp: FreqPlan) -> dict:
    """Offset of the VCO from the nearest integer multiple of f_PFD, and its
    image at the divided RF output (offset / D). Level is NOT predicted here."""
    k = round(fp.f_vco_Hz / fp.f_pfd_Hz)
    off_vco = fp.f_vco_Hz - k * fp.f_pfd_Hz
    return {
        "nearest_integer_channel_MHz": k * fp.f_pfd_Hz / 1e6,
        "offset_at_vco_kHz": off_vco / 1e3,
        "offset_at_rf_output_kHz": off_vco / fp.output_divider / 1e3,
        "fractional_channel_spacing_at_vco_kHz": fp.f_pfd_Hz / fp.MOD / 1e3 if fp.mode == "fractional-N" else None,
        "divider_level_reduction_dB": 20 * math.log10(fp.output_divider),
        "note": "Spur offsets divide by D at the output and phase-modulation sidebands fall by ~20log10(D). "
                "Absolute spur level requires ADIsimPLL / measurement - OPEN.",
    }


def frequency_error_budget(f_carrier_Hz: float, contributions_ppm: dict, synth_error_Hz: float,
                           instrument_Hz: float, limit_Hz: float) -> dict:
    """Worst-case (linear sum) and RSS budget. All ppm terms are +/- half-ranges."""
    for k, v in contributions_ppm.items():
        if v < 0:
            raise ValueError(f"contribution {k} must be a non-negative half-range")
    terms_Hz = {k: v * 1e-6 * f_carrier_Hz for k, v in contributions_ppm.items()}
    wc = sum(terms_Hz.values()) + abs(synth_error_Hz)
    rss = math.sqrt(sum(t * t for t in terms_Hz.values())) + abs(synth_error_Hz)
    return {
        "terms_Hz": terms_Hz,
        "synthesizer_arithmetic_error_Hz": synth_error_Hz,
        "worst_case_Hz": wc,
        "rss_Hz": rss,
        "worst_case_plus_instrument_Hz": wc + instrument_Hz,
        "limit_Hz": limit_Hz,
        "allowed_total_ppm": limit_Hz / f_carrier_Hz * 1e6,
        "margin_worst_case_Hz": limit_Hz - (wc + instrument_Hz),
        "pass_worst_case": (wc + instrument_Hz) <= limit_Hz,
    }


def plan_from_parameters() -> FreqPlan:
    """The baseline plan exactly as design_parameters.json defines it (reference doubler,
    RDIV2, R counter, divider, MOD). Every module must use this, so that no caller can
    silently drop a reference-path setting."""
    return plan(P("carrier", "f_carrier_Hz"), P("synthesizer", "f_ref_Hz"),
                doubler=P("synthesizer", "ref_doubler"), div2=P("synthesizer", "ref_div2"),
                r_counter=P("synthesizer", "r_counter"),
                output_divider=P("synthesizer", "output_divider"), mod=P("synthesizer", "mod"))


def reference_alternatives(f_out_Hz: float, divider: int) -> list[dict]:
    """Compare candidate reference/PFD plans. Phase-noise difference uses only the
    FOM-independent relation PN_inband ~ FOM + 10log(fPFD) + 20log(N) =>
    relative to plan A the in-band floor changes by -10log10(fPFD/fPFD_A) dB
    (same VCO frequency). Absolute PN is OPEN (needs ADIsimPLL)."""
    cases = [  # (name, f_ref, RDIV2, R, MOD)
        ("A: 32 MHz, RDIV2=1, R=1, frac-N (baseline, ECR-005; ES-listed TCXO)", 32e6, 1, 1, None),
        ("B: 25 MHz, R=1, frac-N (former baseline; no 25 MHz TCXO on ES)", 25e6, 0, 1, 125),
        ("C: 25 MHz, R=125, int-N", 25e6, 0, 125, None),
        ("D: 24 MHz, R=10, int-N", 24e6, 0, 10, None),
        ("E: 32 MHz, R=1, frac-N (PFD at 32 MHz limit)", 32e6, 0, 1, None),
        ("F: 32 MHz, R=2, frac-N (ECR-003 plan; same PFD as A, non-50 % duty)", 32e6, 0, 2, None),
    ]
    out, base_pfd = [], None
    for name, fref, d2, r, mod in cases:
        try:
            fp = plan(f_out_Hz, fref, div2=d2, r_counter=r, output_divider=divider, mod=mod)
        except ValueError as exc:
            out.append({"case": name, "valid": False, "reason": str(exc)})
            continue
        if base_pfd is None:
            base_pfd = fp.f_pfd_Hz
        bw = P("synthesizer", "loop_bandwidth_Hz")
        out.append({
            "case": name, "valid": True, "mode": fp.mode, "f_pfd_kHz": fp.f_pfd_Hz / 1e3,
            "INT": fp.INT, "FRAC": fp.FRAC, "MOD": fp.MOD, "f_error_Hz": fp.f_error_Hz,
            "relative_inband_pn_dB": -10 * math.log10(fp.f_pfd_Hz / base_pfd),
            "pfd_over_loop_bw": fp.f_pfd_Hz / bw,
            "loop_bw_rule_ok(<=PFD/10)": bw <= fp.f_pfd_Hz / 10,
            "reference_spur_offset_at_output_kHz": fp.f_pfd_Hz / divider / 1e3,
            "integer_boundary": integer_boundary_spur(fp) if fp.mode == "fractional-N" else None,
        })
    return out


def main() -> dict:
    f0 = P("carrier", "f_carrier_Hz")
    fp = plan_from_parameters()
    tb = "tcxo_budget_assumptions"
    budget = frequency_error_budget(
        f0,
        {k: P(tb, k) for k in ("initial_tolerance_ppm", "temperature_stability_ppm",
                                "supply_load_ppm", "ageing_first_year_ppm", "reflow_shift_ppm")},
        fp.f_error_Hz, P(tb, "instrument_uncertainty_Hz"), P("carrier", "f_tolerance_Hz"))
    result = {
        "status": "CALCULATED (arithmetic). Datasheet limits to be re-confirmed; PLL not simulated.",
        "parameter_revision": revision(),
        "plan": asdict(fp),
        "band_select_divider_minimum": band_select_divider(fp.f_pfd_Hz, P("synthesizer", "band_select_clock_max_Hz")),
        "band_select_divider_used": P("synthesizer", "band_select_divider"),
        "band_select_clock_Hz": fp.f_pfd_Hz / P("synthesizer", "band_select_divider"),
        "band_select_time_us": 10 * P("synthesizer", "band_select_divider") / fp.f_pfd_Hz * 1e6,
        "integer_boundary_spur": integer_boundary_spur(fp),
        "usb_check": {
            "dial_Hz": P("carrier", "usb_dial_Hz"),
            "expected_tone_Hz": fp.f_out_Hz - P("carrier", "usb_dial_Hz"),
            "specified_tone_Hz": P("carrier", "audio_tone_Hz"),
        },
        "error_budget_TCXO_datasheet": budget,
        "harmonics_MHz": [round(n * f0 / 1e6, 3) for n in range(2, 11)],
        "reference_alternatives": reference_alternatives(f0, P("synthesizer", "output_divider")),
    }
    out = ensure_output_dir() / "frequency_plan.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"VCO {fp.f_vco_Hz/1e6:.6f} MHz  N={fp.N}  INT={fp.INT} FRAC={fp.FRAC} MOD={fp.MOD} "
          f"PFD={fp.f_pfd_Hz/1e6} MHz  D={fp.output_divider}  RF={fp.f_out_Hz/1e6:.6f} MHz  "
          f"error={fp.f_error_Hz} Hz  prescaler {fp.prescaler}")
    ib = result["integer_boundary_spur"]
    print(f"Integer-boundary: {ib['offset_at_vco_kHz']:.1f} kHz at VCO -> "
          f"{ib['offset_at_rf_output_kHz']:.2f} kHz at RF output")
    print(f"Error budget (Epson TG2520SMN datasheet terms): worst {budget['worst_case_Hz']:.1f} Hz, RSS {budget['rss_Hz']:.1f} Hz, "
          f"+instr {budget['worst_case_plus_instrument_Hz']:.1f} Hz vs +/-{budget['limit_Hz']:.0f} Hz "
          f"-> {'PASS' if budget['pass_worst_case'] else 'FAIL'} (analysis only)")
    print(f"Wrote {out}")
    return result


if __name__ == "__main__":
    main()
