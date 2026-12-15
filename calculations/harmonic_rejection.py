"""Required filter rejection per harmonic (Design Instruction App. B.6).

Required relative rejection  A_req(n) = L_src(n) - target_dBc   [dB more than at f0]
where L_src(n) is the harmonic level at the filter input in dBc.

Source model here = Appendix B.3 IDEAL 50 %-duty square wave: odd n -> 20log10(1/n) dBc,
even n -> nominally absent; because real duty cycle is not exactly 50 %, even harmonics
are given an ASSUMED placeholder level. These are ILLUSTRATIVE inputs, not the measured
ADF4351 spectrum. Replace `source_dBc` with simulated/measured data before sign-off.

Run:  py calculations/harmonic_rejection.py
"""
from __future__ import annotations

import json
import math

from params import P, ensure_output_dir, revision

EVEN_HARMONIC_ASSUMED_dBc = -20.0  # ASSUMED placeholder for duty-cycle error; replace with data


def ideal_square_wave_dBc(n: int) -> float | None:
    if n < 1:
        raise ValueError("harmonic number must be >= 1")
    return 20 * math.log10(1 / n) if n % 2 else None


def required_rejection(source_dBc: dict[int, float], target_dBc: float) -> dict[int, float]:
    if target_dBc >= 0:
        raise ValueError("target must be negative dBc")
    return {n: max(0.0, lvl - target_dBc) for n, lvl in source_dBc.items()}


def butterworth_lpf_attenuation_dB(f_Hz: float, fc_Hz: float, order: int) -> float:
    """Ideal Butterworth |S21| loss: 10log10(1+(f/fc)^(2N)). For screening only."""
    if order < 1 or fc_Hz <= 0:
        raise ValueError("bad order/cutoff")
    return 10 * math.log10(1 + (f_Hz / fc_Hz) ** (2 * order))


def main() -> dict:
    f0 = P("carrier", "f_carrier_Hz")
    nmax = P("carrier", "harmonics_to_check")
    tgt = P("carrier", "spurious_design_target_dBc")
    lim = P("carrier", "spurious_limit_dBc")
    src = {}
    for n in range(2, nmax + 1):
        lvl = ideal_square_wave_dBc(n)
        src[n] = lvl if lvl is not None else EVEN_HARMONIC_ASSUMED_dBc
    req_t = required_rejection(src, tgt)
    req_l = required_rejection(src, lim)
    # Screening: what ideal Butterworth order/cutoff meets the target at every harmonic
    # (relative to its own loss at f0)?
    screen = []
    for fc_MHz in (180, 200, 220):
        for order in (3, 5, 7):
            fc = fc_MHz * 1e6
            a0 = butterworth_lpf_attenuation_dB(f0, fc, order)
            ok = all(butterworth_lpf_attenuation_dB(n * f0, fc, order) - a0 >= req_t[n] for n in req_t)
            worst = min(butterworth_lpf_attenuation_dB(n * f0, fc, order) - a0 - req_t[n] for n in req_t)
            screen.append({"fc_MHz": fc_MHz, "order": order, "loss_at_f0_dB": round(a0, 3),
                           "meets_target_all_harmonics_IDEAL": ok, "worst_excess_dB": round(worst, 2)})
    rows = [{"n": n, "f_MHz": round(n * f0 / 1e6, 3), "source_dBc": round(src[n], 2),
             "source_basis": "ideal square wave (App. B.3)" if n % 2 else "ASSUMED placeholder",
             "req_rejection_for_-46dBc_dB": round(req_t[n], 2),
             "req_rejection_for_-40dBc_dB": round(req_l[n], 2)} for n in src]
    result = {"status": "CALCULATED with ILLUSTRATIVE source spectrum - replace with ADF4351 data",
              "parameter_revision": revision(), "rows": rows,
              "ideal_butterworth_lpf_screening": screen,
              "note": "Ideal screening ignores component Q, SRF, parasitics and layout coupling, which "
                      "typically limit stop-band rejection at upper harmonics. BPF contribution not yet included."}
    out = ensure_output_dir() / "harmonic_rejection.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    for r in rows:
        print(f"H{r['n']:>2} {r['f_MHz']:>9} MHz src {r['source_dBc']:>7} dBc -> need "
              f"{r['req_rejection_for_-46dBc_dB']:>5} dB (-46 target)  [{r['source_basis']}]")
    print(f"Wrote {out}")
    return result


if __name__ == "__main__":
    main()
