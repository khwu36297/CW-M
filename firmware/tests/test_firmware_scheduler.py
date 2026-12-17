"""(b) Scheduler timing: Python port of cw_scheduler.cpp driven by the tables parsed from the firmware
headers, compared with the golden reference (calculations/morse_timing.py)."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

import morse_timing as mt
import scheduler_model as sm

ENV = sm.load_envelope()
MORSE = sm.load_morse()
TICK_MS = 1000.0 / ENV["tick_hz"]
H = ENV["ramp_ticks"] // 2
FULL = ENV["full"]
GOLDEN_JSON = sm.ROOT / "calculations" / "output" / "morse_golden_20wpm.json"


def key_edges_ms(wpm, gap=7):
    trace, _ = sm.simulate(wpm, gap_units=gap)
    ke = sm.edges(trace, 0)
    t0 = ke[0][0]
    return [((t - t0) * TICK_MS, v) for t, v in ke], trace, ke


def test_20wpm_edges_equal_golden_exactly():
    got, _, _ = key_edges_ms(20)
    if GOLDEN_JSON.exists():
        golden = [tuple(e) for e in json.loads(GOLDEN_JSON.read_text(encoding="utf-8"))["edges_ms"]]
    else:
        golden = [tuple(e) for e in mt.golden()["edges_ms"]]
    assert len(got) == len(golden) == 2 * len([1 for s, _ in MORSE["seq"] if s])
    assert [(round(t, 6), v) for t, v in got] == [(float(t), v) for t, v in golden]
    assert got[-1][0] == 7740.0


@pytest.mark.parametrize("wpm", [5, 10, 12, 13, 15, 20, 25, 30, 35, 40, 48, 50, 59, 60])
def test_edges_vs_golden_at_other_speeds(wpm):
    got, _, _ = key_edges_ms(wpm)
    ref = mt.edges_ms(mt.schedule(MORSE["message"]), wpm)
    assert [v for _, v in got] == [v for _, v in ref]
    err = max(abs(a[0] - b[0]) for a, b in zip(got, ref))
    if 4800 % wpm == 0:
        assert err == 0, "unit is an integer number of ticks: must be exact"
    else:
        assert err <= TICK_MS / 2 + 1e-9  # absolute rounding: <= 0.125 ms, no accumulation


def test_60wpm_dot_20ms():
    got, _, _ = key_edges_ms(60)
    assert got[1][0] - got[0][0] == 60.0  # first element is the dash of D: 3 x 20 ms
    assert got[2][0] - got[1][0] == 20.0
    assert got[-1][0] == 2580.0


def _sim_curve():
    import envelope_calibration as ec
    return ec, ec.load_curve(sm.ROOT / "firmware" / "calibration" / "switch_attenuation_SIMULATED.csv")


PREDISTORTED = "ENV_TABLE_PREDISTORTED 1" in (sm.SKETCH / "envelope_table.h").read_text(encoding="utf-8")
MINIMAX = "ENV_TABLE_MINIMAX 1" in (sm.SKETCH / "envelope_table.h").read_text(encoding="utf-8")   # ECR-020


def test_ramp_table_shape():
    r = ENV["ramp"]
    assert all(b >= a for a, b in zip(r, r[1:]))           # monotonic
    if MINIMAX:                                            # ECR-020: the committed minimax LUT, verified by C9 (ngspice)
        import json
        mm = json.loads((sm.ROOT / "firmware/calibration/envelope_lut_minimax_SIMULATED.json").read_text(encoding="utf-8"))
        assert r == mm["lut"] and len(r) == mm["chosen_ramp_ticks"] and len(r) % 2 == 0
        assert r[0] >= 1 and r[-1] <= FULL
        return
    assert len(r) * TICK_MS == pytest.approx(8.5)          # ECR-018: 10-90 % amplitude 5.0 ms (DR-014)
    if PREDISTORTED:                                       # symmetric about 50 % in RF AMPLITUDE (curve)
        ec, rows = _sim_curve()
        a = ec.predicted_amplitudes(r, rows)
        assert r == ec.predistorted_table(len(r), rows)
        assert all(abs(a[k] + a[-1 - k] - 1.0) < 0.02 for k in range(len(r)))
        assert a[0] < 0.005 and a[-1] > 0.995
    else:                                                  # code ramp: symmetric in code
        assert all(r[k] + r[-1 - k] == FULL for k in range(len(r)))
        assert r[-1] == FULL and r[0] < 0.01 * FULL + 1


@pytest.mark.parametrize("wpm", [20, 60, 13])
def test_envelope_centred_on_boundaries_and_gate(wpm):
    trace, _ = sm.simulate(wpm)
    key = [o[0] for o in trace]
    gate = [o[1] for o in trace]
    envl = [o[2] for o in trace]
    ke = sm.edges(trace, 0)
    for t, v in ke:
        # ramp spans [t-H, t+H): symmetric about the nominal boundary -> 50 % point at t
        seg = envl[t - H:t + H]
        assert seg == (ENV["ramp"] if v else ENV["ramp"][::-1])
        if not PREDISTORTED and not MINIMAX:
            assert envl[t - 1] + envl[t] == FULL
        assert all(gate[t - H:t + H])
        if t + H < len(trace):
            assert envl[t + H] == (FULL if v else 0)
        assert envl[t - H - 1] == (0 if v else FULL)
    # gate: rises H ticks before each key-down, falls H ticks after each key-up
    ge = sm.edges(trace, 1)
    assert [(t + (H if v else -H), v) for t, v in ge] == ke
    # outside ramps: envelope full exactly when keyed, zero (and gate low) otherwise
    in_ramp = set()
    for t, _ in ke:
        in_ramp.update(range(t - H, t + H))
    for i, (k, g, e) in enumerate(trace):
        if i not in in_ramp:
            assert e == (FULL if k else 0) and g == k
    # 50 %-to-50 % envelope durations equal nominal key durations (no symbol lengthening); for a pre-distorted
    # table the 50 % point is in RF amplitude (through the curve), not in code
    # (minimax table: the 50 % point depends on the switch model -> timing is checked per model by C9 in ngspice)
    if not MINIMAX:
        if PREDISTORTED:
            ec, rows = _sim_curve()
            amp = dict(zip(range(256), ec.predicted_amplitudes(list(range(256)), rows)))
            lv = [amp[e] for e in envl]
        else:
            lv = [e / FULL for e in envl]
        cross = [i for i in range(1, len(lv)) if (lv[i - 1] < 0.5) != (lv[i] < 0.5)]
        assert cross == [t for t, _ in ke]
    # starts and ends silent
    assert trace[0] == (0, 0, 0) and trace[-1] == (0, 0, 0)


def test_lead_in_and_tail_gap_lengths():
    trace, s = sm.simulate(20, gap_units=7)
    ke = sm.edges(trace, 0)
    assert ke[0][0] == 7 * 240                         # lead-in gap 7 units x 60 ms
    assert len(trace) - ke[-1][0] == 7 * 240           # tail gap
    assert s.running is False and s.cycles == 1


def test_repeat_period_exact():
    trace, s = sm.simulate(20, gap_units=7, repeat_cycles=3)
    ke = sm.edges(trace, 0)
    starts = [t for t, v in ke if v == 1]
    n = len([1 for x, _ in MORSE["seq"] if x])
    firsts = starts[::n]
    assert len(firsts) == 3
    period_ticks = (7 + MORSE["total_units"]) * 240
    assert [b - a for a, b in zip(firsts, firsts[1:])] == [period_ticks, period_ticks]


def test_wpm_limits_in_model():
    with pytest.raises(ValueError):
        sm.Scheduler(MORSE["seq"], ENV["ramp"], FULL, 241)    # unit shorter than the ramp


@pytest.mark.skipif(os.environ.get("CW_FW_COMPILE_TESTS") != "1",
                    reason="set CW_FW_COMPILE_TESTS=1 to run arduino-cli compile checks (slow)")
def test_compile_refuses_wpm_61(tmp_path):
    cli = Path(os.environ["LOCALAPPDATA"]) / "Programs/Arduino IDE/resources/app/lib/backend/resources/arduino-cli.exe"
    if not cli.exists():
        cli = shutil.which("arduino-cli")
        if not cli:
            pytest.skip("arduino-cli not found")
    r = subprocess.run([str(cli), "compile", "--fqbn", "arduino:avr:nano", "--build-path", str(tmp_path),
                        "--build-property", "compiler.cpp.extra_flags=-DCW_WPM=61",
                        str(sm.SKETCH)], capture_output=True, text=True)
    assert r.returncode != 0
    assert "CW_WPM above 60 WPM is refused" in r.stdout + r.stderr
