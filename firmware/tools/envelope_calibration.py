"""Envelope LUT pre-distortion from a MEASURED switch curve (closes RK-23 once data exist).

Input CSV (firmware/calibration/switch_attenuation.csv), measured on the built RF switch with the
real driver, at steady state for each PWM code:
    code,s21_dB
    0,-62.1
    16,-61.8
    ...
    255,-0.7
`code` = ENV_PWM duty code (0..255); `s21_dB` = switch through-gain at 146.85 MHz (VNA or
analyser + generator). At least 8 points are needed, including code 0 and code 255.

Method: convert s21_dB to linear amplitude relative to the fully-ON value (code 255), enforce a
monotonic curve, and for every tick of the target raised-cosine AMPLITUDE ramp find the code whose
measured amplitude equals the target (inverse interpolation). The result makes the RF amplitude
follow a(t) = 0.5(1 - cos(pi t/T)), so the 50 % amplitude point stays at the Morse boundary.

Status: tool only. With no measured file, gen_headers keeps the uncalibrated table and the header
says so.
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

MIN_POINTS = 8


def load_curve(path: Path) -> list[tuple[int, float]]:
    rows = []
    with path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append((int(r["code"]), float(r["s21_dB"])))
    validate_curve(rows)
    return sorted(rows)


def validate_curve(rows: list[tuple[int, float]]) -> None:
    if len(rows) < MIN_POINTS:
        raise ValueError(f"need >= {MIN_POINTS} calibration points, got {len(rows)}")
    codes = [c for c, _ in rows]
    if len(set(codes)) != len(codes):
        raise ValueError("duplicate codes in calibration data")
    if min(codes) != 0 or max(codes) != 255:
        raise ValueError("calibration must include code 0 and code 255")
    if any(not 0 <= c <= 255 for c in codes):
        raise ValueError("codes must be 0..255")
    srt = sorted(rows)
    if srt[-1][1] - srt[0][1] < 30.0:
        raise ValueError("ON/OFF span < 30 dB: switch not working or data wrong")


def amplitude_curve(rows: list[tuple[int, float]]) -> list[tuple[int, float]]:
    """Linear amplitude relative to code 255, made monotonic non-decreasing in code."""
    srt = sorted(rows)
    ref = srt[-1][1]
    out, running = [], 0.0
    for c, s in srt:
        a = 10 ** ((s - ref) / 20)
        running = max(running, a)
        out.append((c, running))
    return out


def inverse_code(amp: float, curve: list[tuple[int, float]]) -> float:
    """Code (fractional) at which the monotonic curve reaches amplitude `amp`."""
    if amp <= curve[0][1]:
        return float(curve[0][0])
    for (c0, a0), (c1, a1) in zip(curve, curve[1:]):
        if a0 <= amp <= a1:
            return c0 if a1 == a0 else c0 + (amp - a0) * (c1 - c0) / (a1 - a0)
    return float(curve[-1][0])


def predistorted_table(n_ticks: int, rows: list[tuple[int, float]]) -> list[int]:
    if n_ticks < 2 or n_ticks % 2:
        raise ValueError("ramp must be an even number of ticks")
    curve = amplitude_curve(rows)
    tab = []
    for k in range(n_ticks):
        target = 0.5 * (1 - math.cos(math.pi * (k + 0.5) / n_ticks))
        tab.append(int(round(inverse_code(target, curve))))
    for a, b in zip(tab, tab[1:]):  # rounding can never make it decrease, but guard anyway
        if b < a:
            raise ValueError("pre-distorted table is not monotonic")
    return tab


def predicted_amplitudes(tab: list[int], rows: list[tuple[int, float]]) -> list[float]:
    """Amplitude the measured curve gives for each table code (for verification/reporting)."""
    curve = amplitude_curve(rows)
    out = []
    for code in tab:
        for (c0, a0), (c1, a1) in zip(curve, curve[1:]):
            if c0 <= code <= c1:
                out.append(a0 + (code - c0) * (a1 - a0) / (c1 - c0) if c1 != c0 else a0)
                break
    return out
