"""RK-23 hardware calibration tool and staircase test build (ECR-021): host checks with SYNTHETIC RTL-SDR captures.

The tool (firmware/tools/envelope_calibration.py curve|verify) must (1) recover a known switch curve from a
staircase capture, (2) measure rise/fall and element timing of a keyed capture and apply the DR-014 criteria,
(3) refuse clipped captures. The staircase codes in cw_scheduler.cpp must equal CAL_STEP_CODES, and the Python
scheduler port must emit them during the carrier hold. All files go to tmp_path (ECR-019).
"""
from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np
import pytest

import envelope_calibration as ec
import scheduler_model as sm

ROOT = Path(__file__).resolve().parents[2]
FW = ROOT / "firmware" / "cw_tx"
SIM_CSV = ROOT / "firmware" / "calibration" / "switch_attenuation_SIMULATED.csv"
FS = 256_000.0
F_OFF = 50_000.0


def write_cu8(path: Path, amp: np.ndarray, peak_counts: float = 60.0, noise: float = 0.8, seed: int = 1):
    rng = np.random.default_rng(seed)
    n = len(amp)
    ph = 2 * np.pi * F_OFF * np.arange(n) / FS + 0.3
    z = peak_counts * amp * np.exp(1j * ph) + noise * (rng.standard_normal(n) + 1j * rng.standard_normal(n))
    raw = np.empty(2 * n, np.float64)
    raw[0::2], raw[1::2] = z.real + 127.5, z.imag + 127.5
    np.clip(np.round(raw), 0, 255).astype(np.uint8).tofile(path)


def true_amp(code):
    rows = ec.load_curve(SIM_CSV)
    c = np.array([r[0] for r in rows]); a = 10 ** (np.array([r[1] for r in rows]) / 20)
    return np.interp(code, c, a / a[-1])


def staircase_capture(tmp_path, sweeps=3):
    per = int(ec.CAL_STEP_S * FS)
    seq = np.repeat([true_amp(c) for c in ec.CAL_STEP_CODES] * sweeps, per)
    amp = np.concatenate([np.zeros(int(0.2 * FS)), seq])   # capture starts before the carrier
    p = tmp_path / "steps.cu8"
    write_cu8(p, amp)
    return p


def test_staircase_codes_match_firmware():
    src = (FW / "cw_scheduler.cpp").read_text(encoding="utf-8")
    m = re.search(r"ENV_CAL_STEPS\[\] PROGMEM = \{([^}]*)\}", src)
    assert [int(x) for x in m.group(1).split(",")] == ec.CAL_STEP_CODES
    cfg = (FW / "config.h").read_text(encoding="utf-8")
    assert int(re.search(r"#define CW_ENV_STEP_TICKS (\d+)U", cfg).group(1)) == round(ec.CAL_STEP_S * 4000)
    assert ec.CAL_STEP_CODES[:ec.CAL_MARKER_STEPS] == [255] * 5 + [0] * 5
    stair = ec.CAL_STEP_CODES[ec.CAL_MARKER_STEPS:]
    assert stair[0] == 0 and stair[-1] == 255 and max(b - a for a, b in zip(stair, stair[1:])) <= 5   # RK-23 density


def test_scheduler_port_emits_staircase_during_carrier_hold():
    env = sm.load_envelope()
    s = sm.Scheduler(sm.load_morse()["seq"], env["ramp"], env["full"], 20, env["tick_hz"])
    s.env_steps = (ec.CAL_STEP_CODES, 400)
    s.start_carrier(7, 20 * 4000)
    tr = []
    while (o := s.step()) is not None:
        tr.append(o)
    hold = [lvl for key, gate, lvl in tr if key == 1]
    n = len(env["ramp"]) // 2
    steady = hold[n:]                                  # first half-ramp of the hold is the ramp-up
    assert steady[:400] == [255] * 400 and steady[400 * 5:400 * 6] == [0] * 400
    assert steady[400 * 11:400 * 12] == [5] * 400
    assert all(g == 1 for key, g, _ in tr if key == 1)  # switch path enabled for every step (incl. code 0)


def test_curve_recovers_known_switch_curve(tmp_path):
    p = staircase_capture(tmp_path)
    out = tmp_path / "switch_attenuation.csv"
    assert ec._cli(["curve", "--iq", str(p), "--fs", str(FS), "--out", str(out)]) == 0
    got = dict(ec.load_curve(out))
    for c, s in ec.load_curve(SIM_CSV):
        if s > -30 and c in got:                       # RTL-SDR-like noise floor limits the deep-off codes only
            assert got[c] == pytest.approx(s - ec.load_curve(SIM_CSV)[-1][1], abs=0.2), c
    tab = ec.predistorted_table(34, ec.load_curve(out))
    assert tab == sorted(tab)


def test_curve_refuses_clipped_capture(tmp_path):
    p = tmp_path / "clip.cu8"
    write_cu8(p, np.ones(int(0.5 * FS)), peak_counts=200)
    assert ec._cli(["curve", "--iq", str(p), "--fs", str(FS), "--out", str(tmp_path / "x.csv")]) == 2
    assert not (tmp_path / "x.csv").exists()


def keyed_capture(tmp_path, ramp_total_s, periods=2, name="keyed.cu8"):
    seq = [(0, 7)] + list(sm.load_morse()["seq"])
    edges, t, prev = [], 0.0, 0
    for s, u in seq * periods:
        if s != prev:
            edges.append((t, s))
        prev, t = s, t + u * ec.UNIT_S
    tt = np.arange(int((t + 0.2) * FS)) / FS
    amp = np.zeros_like(tt)
    level = 0.0
    for (t0, s), nxt in zip(edges, edges[1:] + [(t + 1.0, 0)]):
        x = np.clip((tt - (t0 - ramp_total_s / 2)) / ramp_total_s, 0, 1)
        r = 0.5 * (1 - np.cos(np.pi * x))
        m = (tt >= t0 - ramp_total_s / 2) & (tt < nxt[0] - ramp_total_s / 2)
        amp[m] = r[m] if s else 1 - r[m]
    p = tmp_path / name
    write_cu8(p, amp)
    return p


def test_verify_passes_raised_cosine_8p5ms(tmp_path):
    p = keyed_capture(tmp_path, 0.0085)
    j = tmp_path / "v.json"
    assert ec._cli(["verify", "--iq", str(p), "--fs", str(FS), "--json", str(j)]) == 0
    import json
    r = json.loads(j.read_text(encoding="utf-8"))
    assert r["rise_10_90_ms"]["mean"] == pytest.approx(0.5903 * 8.5, abs=0.15)
    assert r["timing_worst_rel_unit"] < 0.005 and r["pass"]["sequence"]


def test_verify_fails_fast_ramp(tmp_path):
    p = keyed_capture(tmp_path, 0.003, name="fast.cu8")
    assert ec._cli(["verify", "--iq", str(p), "--fs", str(FS)]) == 1


def test_default_build_excludes_staircase():
    for name in ("cw_scheduler.cpp", "config.h"):
        text = (FW / name).read_text(encoding="utf-8")
        code = sm._strip_comments(sm.select_flag(text, "CW_TEST_CARRIER", 0))
        assert "ENV_CAL_STEPS" not in code and "s_step_i" not in code, name
    assert re.search(r"#ifndef CW_TEST_ENV_STEPS\s*\n#define CW_TEST_ENV_STEPS 0\s*\n#endif",
                     (FW / "config.h").read_text(encoding="utf-8"))
