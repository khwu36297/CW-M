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


# =============================================================================================== RK-23 hardware tool
# ECR-021: RTL-SDR based calibration and verification (TP-1A section 7). Equipment per DR-014: transmitter ->
# >= 70 dB fixed attenuation (first pad >= 1 W) -> RTL-SDR, raw IQ captured with the osmocom `rtl_sdr` utility
# (unsigned 8-bit interleaved I/Q, fixed gain: never AGC), tuned 50 kHz below the carrier.
#
#   curve : capture of the CW_TEST_CARRIER=1 CW_TEST_ENV_STEPS=1 build -> switch_attenuation.csv (code,s21_dB)
#   verify: capture of the normal (calibrated) build -> rise/fall 10-90 % amplitude, element timing, PASS/FAIL
#
# Sample-clock error of an RTL-SDR (tens of ppm) is negligible against the 1 % timing criterion.

CAL_STEP_CODES = [255] * 5 + [0] * 5 + list(range(0, 251, 5)) + [254, 255]   # = ENV_CAL_STEPS in cw_scheduler.cpp
CAL_MARKER_STEPS = 10
CAL_STEP_S = 0.100                                    # CW_ENV_STEP_TICKS / CW_TICK_HZ
CAL_SETTLE_S = (0.030, 0.090)                         # averaging window inside each step (driver tau ~0.7 ms)
ENV_RATE = 20_000.0                                   # envelope sample rate after decimation
CRIT_RISE_MS = (4.5, 5.5)                             # DR-014 item 5, 10-90 % of AMPLITUDE
CRIT_TIMING_REL = 0.01                                # DR-014 item 8, relative to the 60 ms unit at 20 WPM
CRIT_REPEAT_DB = 0.5                                  # sweep-to-sweep repeatability, codes 55..235 ...
REPEAT_FLOOR_DB = -30.0                               # ... at levels >= -30 dB re full (ramp 10-90 % = -20..-1 dB)
UNIT_S = 0.060


def read_cu8(path: Path):
    import numpy as np
    raw = np.fromfile(path, dtype=np.uint8)
    if len(raw) < 2:
        raise ValueError("empty capture")
    raw = raw[: len(raw) // 2 * 2].astype(np.float32) - 127.5
    clip = float(np.mean(np.abs(raw) >= 127.0))
    return raw[0::2] + 1j * raw[1::2], clip


def envelope(iq, fs: float, bw_hz: float = 5000.0):
    """|baseband| of the strongest carrier, linear-phase FIR low-pass bw_hz, resampled to ENV_RATE."""
    import numpy as np
    from scipy.signal import firwin, oaconvolve, resample_poly
    n = 1 << 16
    seg = iq[: min(len(iq), 8 * n)]
    spec = np.abs(np.fft.fft(seg[: len(seg) // n * n].reshape(-1, n), axis=1)).mean(axis=0)
    f = np.fft.fftfreq(n, 1 / fs)
    spec[np.abs(f) < 5000] = 0                         # RTL-SDR DC spike: the carrier is tuned 50 kHz off
    f0 = float(f[int(np.argmax(spec))])
    bb = iq * np.exp(-2j * np.pi * f0 * np.arange(len(iq)) / fs)
    taps = firwin(int(8 * fs / bw_hz) | 1, bw_hz, fs=fs)
    lp = oaconvolve(bb, taps, mode="same")
    up, down = int(ENV_RATE), int(fs)
    g = math.gcd(up, down)
    env = np.abs(resample_poly(lp, up // g, down // g))
    return env, f0


def _runs(mask):
    """(start, stop) index pairs of True runs."""
    import numpy as np
    d = np.diff(np.concatenate([[0], mask.astype(int), [0]]))
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))


def curve_from_capture(env, rate: float = ENV_RATE) -> dict:
    """Staircase capture -> per-code mean power over every complete sweep."""
    import numpy as np
    full = float(np.percentile(env, 99))
    hi, lo = env > 0.5 * full, env < 0.1 * full
    n_marker = int(0.4 * rate)
    sweep_len = len(CAL_STEP_CODES) * CAL_STEP_S
    stair = CAL_STEP_CODES[CAL_MARKER_STEPS:]
    sweeps = []
    for a, b in _runs(hi):
        if b - a < n_marker or b + n_marker >= len(env) or not lo[b + int(0.05 * rate): b + n_marker].all():
            continue
        t0 = b / rate + 0.5                            # staircase starts 0.5 s after the marker falling edge
        if t0 + (len(stair)) * CAL_STEP_S > len(env) / rate:
            continue
        p = []
        for j in range(len(stair)):
            i0 = int((t0 + j * CAL_STEP_S + CAL_SETTLE_S[0]) * rate)
            i1 = int((t0 + j * CAL_STEP_S + CAL_SETTLE_S[1]) * rate)
            p.append(float(np.mean(env[i0:i1] ** 2)))
        sweeps.append(p)
    if len(sweeps) < 2:
        raise ValueError(f"found {len(sweeps)} complete staircase sweeps; need >= 2 (capture >= {2.5 * sweep_len:.0f} s "
                         "of the CW_TEST_ENV_STEPS build)")
    sw = np.array(sweeps)
    noise = sw[:, [j for j, c in enumerate(stair) if c == 0]].mean(axis=1, keepdims=True)
    sw = np.maximum(sw - noise, 1e-12 * sw[:, -1:])    # code 0 (switch fully off) step = receiver noise floor
    ref = sw[:, -1:]                                   # each sweep relative to its own code 255 step
    db = 10 * np.log10(np.maximum(sw / ref, 1e-30))
    out, spread = [], {}
    by_code: dict[int, list[int]] = {}
    for j, c in enumerate(stair):
        by_code.setdefault(c, []).append(j)
    for c in sorted(by_code):
        cols = by_code[c]
        vals = db[:, cols].mean(axis=1)
        out.append((c, float(np.median(vals))))
        spread[c] = float(vals.max() - vals.min())
    lvl = dict(out)
    rep = max(v for c, v in spread.items() if 55 <= c <= 235 and lvl[c] >= REPEAT_FLOOR_DB)
    return {"rows": out, "n_sweeps": len(sweeps), "repeatability_dB_55_235": rep, "spread_dB": spread,
            "noise_floor_dB_rel_full": float(np.median(10 * np.log10(noise[:, 0] / sweeps_full(sw, noise))))}


def sweeps_full(sw, noise):
    return sw[:, -1] + noise[:, 0]


def _cross(t, a, level, i_from, rising):
    import numpy as np
    seg = a[i_from:]
    idx = np.where(seg >= level)[0] if rising else np.where(seg <= level)[0]
    if not len(idx) or idx[0] == 0:
        return None
    i = i_from + idx[0]
    return t[i - 1] + (level - a[i - 1]) / (a[i] - a[i - 1]) * (t[i] - t[i - 1])


def verify_capture(env, rate: float = ENV_RATE, morse_units=None) -> dict:
    """Normal-build capture -> 10-90 % rise/fall of every edge and the 50 %-to-50 % length of every element."""
    import numpy as np
    t = np.arange(len(env)) / rate
    full = float(np.median(env[env > 0.5 * np.percentile(env, 99)]))
    a = env / full
    on = a > 0.5
    marks = [(s, e) for s, e in _runs(on) if s > 0 and e < len(a) and e - s >= 0.02 * rate]   # >= 20 ms: no noise
    if len(marks) < 10:
        raise ValueError(f"only {len(marks)} complete marks in the capture; capture >= 2 message periods")
    rises, falls, elems = [], [], []
    w = int(0.010 * rate)
    for s, e in marks:
        r10 = _cross(t, a, 0.1, max(s - w, 0), True)
        r90 = _cross(t, a, 0.9, max(s - w, 0), True)
        f90 = _cross(t, a, 0.9, max(e - w, 0), False)
        f10 = _cross(t, a, 0.1, max(e - w, 0), False)
        r50 = t[s - 1] + (0.5 - a[s - 1]) / (a[s] - a[s - 1]) / rate
        f50 = t[e - 1] + (a[e - 1] - 0.5) / (a[e - 1] - a[e]) / rate
        if None not in (r10, r90, f90, f10):
            rises.append((r90 - r10) * 1e3)
            falls.append((f10 - f90) * 1e3)
        elems.append(("mark", r50, f50))
    for (s0, e0), (s1, _e1) in zip(marks, marks[1:]):
        f50 = t[e0 - 1] + (a[e0 - 1] - 0.5) / (a[e0 - 1] - a[e0]) / rate
        r50 = t[s1 - 1] + (0.5 - a[s1 - 1]) / (a[s1] - a[s1 - 1]) / rate
        elems.append(("space", f50, r50))
    errs = []
    for kind, t0, t1 in elems:
        L = t1 - t0
        u = max(1, int(round(L / UNIT_S)))
        errs.append({"kind": kind, "units": u, "length_ms": L * 1e3, "error_rel_unit": (L - u * UNIT_S) / UNIT_S})
    worst_t = max(abs(e["error_rel_unit"]) for e in errs)
    res = {"n_marks": len(marks), "rise_10_90_ms": {"min": min(rises), "max": max(rises), "mean": float(np.mean(rises))},
           "fall_90_10_ms": {"min": min(falls), "max": max(falls), "mean": float(np.mean(falls))},
           "timing_worst_rel_unit": worst_t,
           "criteria": {"rise_fall_10_90_ms": CRIT_RISE_MS, "timing_rel_unit_max": CRIT_TIMING_REL}}
    res["pass"] = {"rise_fall": bool(CRIT_RISE_MS[0] <= min(rises + falls) and max(rises + falls) <= CRIT_RISE_MS[1]),
                   "timing": bool(worst_t <= CRIT_TIMING_REL)}
    if morse_units is not None:                        # the unit pattern must be the golden message (cyclic)
        got = [(1 if k == "mark" else 0, e["units"]) for (k, _, _), e in zip(elems, errs)]
        res["pass"]["sequence"] = _contains_cyclic(got, morse_units)
    res["PASS"] = all(res["pass"].values())
    return res


def _contains_cyclic(got, golden) -> bool:
    """Marks of `got` (in capture order) appear as a contiguous run of the cyclic golden mark sequence."""
    gm = [u for s, u in golden if s]
    cm = [u for s, u in got if s]                      # marks in capture order
    if len(cm) < len(gm):
        return False
    ring = gm * (len(cm) // len(gm) + 2)
    return any(ring[i:i + len(cm)] == cm for i in range(len(gm)))


def _cli(argv=None) -> int:
    import argparse
    import json
    ap = argparse.ArgumentParser(description="RK-23 envelope calibration from RTL-SDR IQ captures (TP-1A section 7)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("curve", "verify"):
        s = sub.add_parser(name)
        s.add_argument("--iq", required=True, help="rtl_sdr raw capture (cu8 interleaved I/Q)")
        s.add_argument("--fs", type=float, default=1_024_000.0, help="rtl_sdr -s sample rate")
        s.add_argument("--json", help="write the full result as JSON")
    sub.choices["curve"].add_argument("--out", required=True, help="CSV to write (code,s21_dB)")
    a = ap.parse_args(argv)
    iq, clip = read_cu8(Path(a.iq))
    if clip > 1e-4:
        print(f"FAIL  ADC clipping on {clip * 100:.3f} % of samples: lower the rtl_sdr gain (-g) and capture again")
        return 2
    env, f0 = envelope(iq, a.fs)
    print(f"carrier at {f0 / 1e3:+.1f} kHz from the tuned frequency; ADC clipping {clip * 100:.4f} %")
    if a.cmd == "curve":
        r = curve_from_capture(env)
        validate_curve(r["rows"])
        ok = r["repeatability_dB_55_235"] <= CRIT_REPEAT_DB
        Path(a.out).write_text("code,s21_dB\n" + "".join(f"{c},{s:.2f}\n" for c, s in r["rows"]), encoding="utf-8")
        print(f"{r['n_sweeps']} sweeps; noise floor {r['noise_floor_dB_rel_full']:.1f} dB re full; repeatability "
              f"(codes 55-235, >= {REPEAT_FLOOR_DB:.0f} dB) {r['repeatability_dB_55_235']:.2f} dB "
              f"(limit {CRIT_REPEAT_DB}) -> {'PASS' if ok else 'FAIL'}; wrote {a.out}")
        if a.json:
            Path(a.json).write_text(json.dumps(r, indent=1), encoding="utf-8")
        return 0 if ok else 1
    sys_path = Path(__file__).resolve().parent
    import sys
    sys.path.insert(0, str(sys_path))
    import scheduler_model as sm
    r = verify_capture(env, morse_units=sm.load_morse()["seq"])
    print(f"marks {r['n_marks']}; rise {r['rise_10_90_ms']['min']:.2f}-{r['rise_10_90_ms']['max']:.2f} ms, "
          f"fall {r['fall_90_10_ms']['min']:.2f}-{r['fall_90_10_ms']['max']:.2f} ms, timing worst "
          f"{r['timing_worst_rel_unit'] * 100:.2f} % -> {'PASS' if r['PASS'] else 'FAIL'} {r['pass']}")
    if a.json:
        Path(a.json).write_text(json.dumps(r, indent=1), encoding="utf-8")
    return 0 if r["PASS"] else 1


if __name__ == "__main__":
    raise SystemExit(_cli())
