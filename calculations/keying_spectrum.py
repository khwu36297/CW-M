"""Numerical study of CW keying-envelope spectrum and 99 % occupied bandwidth (R-07).

Model (CALCULATED, idealised): complex-baseband amplitude envelope a(t) of the
repeating message at the carrier, perfect oscillator (no phase noise, no spurs, no
PA nonlinearity), sampled at fs. Edges are centred on the nominal element boundaries
(50 % amplitude points), so Morse timing is unchanged.

Edge shapes compared:
  * hard (rectangular) keying,
  * raised-cosine edge of total duration T = 5 ms,
  * raised-cosine edge with 10-90 % amplitude rise of 5 ms (T = 5 ms / 0.5903 = 8.47 ms).

OBW99 = bandwidth containing 99 % of total power, symmetric 0.5 % tails (analyser OBW
convention). Real hardware will be wider (phase noise, nonlinear switch/PA) - measured
OBW is the requirement evidence; this script only sizes the envelope.

Run:  py calculations/keying_spectrum.py   (writes output/keying_spectrum.json and .png)
"""
from __future__ import annotations

import json
import math

import numpy as np

from morse_timing import dot_ms, schedule
from params import P, ensure_output_dir, revision

RC_10_90_FRACTION = (math.acos(-0.8) - math.acos(0.8)) / math.pi   # 0.5903 of edge length


def envelope(message: str, wpm: float, fs: float, edge_s: float, repeats: int = 2,
             repeat_gap_units: int = 7) -> np.ndarray:
    """Amplitude envelope (0..1). edge_s = total raised-cosine edge length (0 = hard)."""
    d = dot_ms(wpm) / 1000.0
    seq = schedule(message) + [(0, repeat_gap_units)]
    if edge_s > 0 and edge_s >= d:
        raise ValueError(f"edge {edge_s*1e3:.2f} ms must be shorter than a dot ({d*1e3:.1f} ms)")
    t_edges, state, t = [], [], 0.0
    for s, u in seq * repeats:
        t_edges.append(t)
        state.append(s)
        t += u * d
    n = int(round(t * fs))
    tt = np.arange(n) / fs
    key = np.zeros(n)
    for t0, s, t1 in zip(t_edges, state, t_edges[1:] + [t]):
        if s:
            key[(tt >= t0) & (tt < t1)] = 1.0
    if edge_s <= 0:
        return key
    # Smooth by convolving with a kernel whose integral is the raised-cosine step:
    # the derivative of 0.5(1-cos(pi t/T)) is a half-sine pulse of length T.
    m = max(3, int(round(edge_s * fs)))
    k = np.sin(np.pi * (np.arange(m) + 0.5) / m)
    k /= k.sum()
    return np.convolve(key, k, mode="same")


def obw99(x: np.ndarray, fs: float, fraction: float = 0.99) -> tuple[float, np.ndarray, np.ndarray]:
    X = np.fft.fftshift(np.fft.fft(x))
    psd = np.abs(X) ** 2
    f = np.fft.fftshift(np.fft.fftfreq(len(x), 1 / fs))
    c = np.cumsum(psd) / psd.sum()
    tail = (1 - fraction) / 2
    f_lo = f[np.searchsorted(c, tail)]
    f_hi = f[np.searchsorted(c, 1 - tail)]
    return float(f_hi - f_lo), f, psd


def rise_time_10_90(edge_s: float) -> float:
    return RC_10_90_FRACTION * edge_s


def main(make_plot: bool = True) -> dict:
    fs = 20_000.0
    msg, wpm = P("cw", "message"), P("cw", "wpm_default")
    t_r = P("cw", "rise_fall_time_ms") / 1000.0
    cases = {"hard keying": 0.0,
             "raised-cosine, total edge 5 ms": t_r,
             "raised-cosine, 10-90 % = 5 ms (T=8.47 ms)": t_r / RC_10_90_FRACTION}
    res, curves = {}, {}
    for name, T in cases.items():
        for w in (wpm, P("cw", "wpm_max")):
            x = envelope(msg, w, fs, T)
            bw, f, psd = obw99(x, fs)
            # power fraction beyond +/-2.5 kHz and beyond +/-12.5 kHz (spurious boundary)
            ptot = psd.sum()
            frac_25 = psd[np.abs(f) > 2500].sum() / ptot
            res[f"{name} @ {w} WPM"] = {
                "edge_total_ms": T * 1e3, "rise_10_90_ms": rise_time_10_90(T) * 1e3 if T else 0.0,
                "obw99_Hz": bw, "power_fraction_outside_+-2.5kHz_dB": 10 * math.log10(max(frac_25, 1e-30)),
                "meets_5kHz_IDEAL_MODEL": bw <= P("carrier", "max_occupied_bw_Hz"),
            }
            if w == wpm:
                curves[name] = (f, psd / psd.max())
    out_dir = ensure_output_dir()
    result = {"status": "CALCULATED (idealised envelope-only model; excludes phase noise, spurs, nonlinearity)",
              "parameter_revision": revision(), "fs_Hz": fs, "cases": res}
    (out_dir / "keying_spectrum.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    if make_plot:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(8, 4.5))
        for name, (f, p) in curves.items():
            # 10 Hz-bin smoothing for readability
            ax.plot(f, 10 * np.log10(np.convolve(p, np.ones(50) / 50, "same") + 1e-15), lw=0.8, label=name)
        ax.axvspan(-2500, 2500, color="g", alpha=0.08, label="±2.5 kHz (5 kHz OBW limit)")
        ax.axvline(12500, color="r", ls="--", lw=0.8); ax.axvline(-12500, color="r", ls="--", lw=0.8,
                                                                   label="±12.5 kHz spurious boundary")
        ax.set_xlim(-15000, 15000); ax.set_ylim(-120, 5)
        ax.set_xlabel("Offset from 146.850 MHz carrier (Hz)")
        ax.set_ylabel("Relative PSD (dB, 10 Hz smoothing)")
        ax.set_title(f"CALCULATED keying spectrum, '{msg}' @ {wpm} WPM (ideal oscillator)")
        ax.grid(alpha=0.3); ax.legend(fontsize=7, loc="upper right")
        fig.tight_layout(); fig.savefig(out_dir / "keying_spectrum.png", dpi=130); plt.close(fig)
    for k, v in res.items():
        print(f"{k:55s} OBW99 {v['obw99_Hz']:7.1f} Hz  outside +-2.5 kHz {v['power_fraction_outside_+-2.5kHz_dB']:7.1f} dB")
    return result


if __name__ == "__main__":
    main()
