"""Continuous-carrier test mode (owner Messages 25/26, ECR-017): host checks.

The firmware cannot run on the host (DR-004), so: (1) the Python port of the scheduler (scheduler_model.py,
mirrors cw_scheduler.cpp incl. the CW_TEST_CARRIER branch) checks the auto-timeout and ramps; (2) a model of
the arming rule checks that a new carrier needs RF_ARM again; (3) structural checks on the sources: the default
build excludes every carrier path, the test build emits a #warning and records the mode (FW_BUILD_MODE,
BUILD_INFO.md). Bench confirmation: TP-0 step 0 (key-down drop), TP-FW.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

import scheduler_model as sm

ROOT = Path(__file__).resolve().parents[2]
FW = ROOT / "firmware" / "cw_tx"
SRC = {p.name: p.read_text(encoding="utf-8") for p in FW.iterdir() if p.suffix in (".ino", ".cpp", ".h")}
CFG = SRC["config.h"]
TICK_HZ = 4000
CARRIER_S = int(re.search(r"#define CW_TEST_CARRIER_S\s+(\d+)", CFG).group(1))
MORSE, ENV = sm.load_morse(), sm.load_envelope()
CARRIER_WORDS = re.compile(r"carrier|CARRIER", re.I)


def run_carrier(hold_s=CARRIER_S, gap=7, wpm=20):
    s = sm.Scheduler(MORSE["seq"], ENV["ramp"], ENV["full"], wpm, ENV["tick_hz"])
    s.start_carrier(gap, hold_s * TICK_HZ)
    trace = []
    while (o := s.step()) is not None:
        trace.append(o)
        assert len(trace) < (hold_s + 10) * TICK_HZ, "carrier did not time out"
    return trace, s


# ---- 1. auto-timeout and envelope ---------------------------------------------------------------------------
def test_default_timeout_is_60_s():
    assert CARRIER_S == 60
    assert re.search(r"static_assert\(CW_TEST_CARRIER_S >= 1 && CW_TEST_CARRIER_S <= 60", CFG)


@pytest.mark.parametrize("hold_s", [1, 60])
def test_carrier_stops_by_itself_after_timeout(hold_s):
    trace, s = run_carrier(hold_s)
    assert not s.running and s.cycles == 1                     # scheduler finished -> ST_TRANSMIT -> COMPLETE
    key = [o[0] for o in trace]
    assert sum(key) == hold_s * TICK_HZ                       # nominal key-down = exactly the timeout
    first = key.index(1)
    assert key[first:first + hold_s * TICK_HZ] == [1] * (hold_s * TICK_HZ)   # one continuous key-down
    gate = [o[1] for o in trace]
    on = [i for i, g in enumerate(gate) if g]
    assert on[-1] - on[0] + 1 == hold_s * TICK_HZ + len(ENV["ramp"])         # RF path on = hold + one ramp
    assert trace[-1] == (0, 0, 0)                             # ends with the tail gap, all outputs off


def test_carrier_ramps_equal_morse_ramps():
    trace, _ = run_carrier(1)
    env, gate = [o[2] for o in trace], [o[1] for o in trace]
    n = len(ENV["ramp"])
    up0 = gate.index(1)                                       # ramp starts when the gate opens
    assert env[up0:up0 + n] == ENV["ramp"]                    # same raised-cosine table as Morse keying
    down_end = max(i for i, g in enumerate(gate) if g)
    assert env[down_end - n + 1:down_end + 1] == ENV["ramp"][::-1]
    assert set(env[up0 + n:down_end - n + 1]) == {ENV["full"]}  # steady carrier between the ramps


def test_morse_schedule_unchanged_by_carrier_port():
    trace, s = sm.simulate(20)
    assert s.carrier == 0 and sum(o[0] for o in trace) == MORSE["key_down_units"] * 240


# ---- 2. restart needs RF_ARM again --------------------------------------------------------------------------
def carrier_session(events):
    """Model of cw_tx.ino (CW_TEST_CARRIER=1): events = 'open' / 'fit' (debounced) / 'timeout'.
    Returns the number of NORMAL (RF) carriers started."""
    seen_open, safe, carriers, transmitting = False, True, 0, False
    for e in events:
        if e == "timeout":
            if transmitting:
                transmitting, safe, seen_open = False, True, False   # COMPLETE: g_safe_mode = true, seen_open = false
            continue
        fitted = e == "fit"
        if not fitted:
            seen_open = True
        if safe and seen_open and fitted:                     # loop() safe-start block -> SAFE_OFF -> NORMAL
            safe, transmitting, carriers = False, True, carriers + 1
    return carriers


def test_restart_after_timeout_requires_rf_arm_again():
    assert carrier_session(["fit"] * 3) == 0                  # jumper fitted at boot: never armed (ECR-011)
    assert carrier_session(["open", "fit", "timeout"]) == 1
    assert carrier_session(["open", "fit", "timeout", "fit", "fit", "timeout"]) == 1   # left fitted: no new carrier
    assert carrier_session(["open", "fit", "timeout", "open", "fit"]) == 2            # explicit re-arm


def test_source_timeout_returns_to_safe_state():
    ino = sm.select_flag(SRC["cw_tx.ino"], "CW_TEST_CARRIER", 1)
    blk = ino[ino.index("case ST_TRANSMIT:"):ino.index("case ST_COMPLETE:")]
    order = [blk.index(k) for k in ("hal_tx_stop();", "adf_rf_disable();", "adf_power_down();",
                                    "g_safe_mode = true;", "g_arm_seen_open = false;", "go(ST_COMPLETE);")]
    assert order == sorted(order)
    assert re.search(r"dt > CW_TEST_CARRIER_S \* 1000UL \+ CW_CARRIER_GUARD_MS\)\s*\{\s*fault\(FAULT_CARRIER_GUARD\)", blk)
    assert "hal_tx_start_carrier(CW_GAP_UNITS, CW_TEST_CARRIER_S * CW_TICK_HZ)" in ino
    assert "if (adf_rf_enable(g_safe_mode))" in ino            # RF still only via safe-start


# ---- 3. build guard -----------------------------------------------------------------------------------------
def test_default_build_has_carrier_disabled():
    assert re.search(r"#ifndef CW_TEST_CARRIER\s*\n#define CW_TEST_CARRIER 0\s*\n#endif", CFG)


def test_default_build_source_contains_no_carrier_path():
    for name, text in SRC.items():
        code = sm._strip_comments(sm.select_flag(text, "CW_TEST_CARRIER", 0))
        code = re.sub(r"\bCW_TEST_CARRIER(_S)?\b|FAULT_CARRIER_GUARD|CW_CARRIER_GUARD_MS", "", code)
        code = re.sub(r'#define FW_BUILD_MODE "DEFAULT"|static_assert\([^;]*\);', "", code)
        assert not CARRIER_WORDS.search(code), name


def test_test_build_emits_warning_and_records_mode():
    car = sm.select_flag(CFG, "CW_TEST_CARRIER", 1)
    assert re.search(r'#warning "CW_TEST_CARRIER build: continuous-carrier TEST mode', car)
    assert '#define FW_BUILD_MODE "TEST_CARRIER"' in car
    assert '#define FW_BUILD_MODE "DEFAULT"' in sm.select_flag(CFG, "CW_TEST_CARRIER", 0)
    assert 'F("BUILD " FW_BUILD_MODE)' in SRC["cw_tx.ino"]     # serial banner reports the build mode


def test_build_info_records_mode():
    bi = (ROOT / "firmware" / "BUILD_INFO.md").read_text(encoding="utf-8")
    cfg_row = next(l for l in bi.splitlines() if l.startswith("| Configuration |"))
    assert "CW_TEST_CARRIER = 0" in cfg_row
    assert re.search(r"^\| `-DCW_TEST_CARRIER=1` [^|]*\|.*#warning", bi, re.M)


@pytest.mark.skipif(os.environ.get("CW_FW_COMPILE_TESTS") != "1",
                    reason="set CW_FW_COMPILE_TESTS=1 to run arduino-cli compile checks (slow)")
@pytest.mark.parametrize("flags,expect_warning", [("", False), ("-DCW_TEST_CARRIER=1", True)])
def test_compile_warning_only_in_carrier_build(tmp_path, flags, expect_warning):
    cli = Path(os.environ["LOCALAPPDATA"]) / "Programs/Arduino IDE/resources/app/lib/backend/resources/arduino-cli.exe"
    if not cli.exists():
        cli = shutil.which("arduino-cli")
        if not cli:
            pytest.skip("arduino-cli not found")
    cmd = [str(cli), "compile", "--fqbn", "arduino:avr:nano", "--warnings", "all", "--build-path", str(tmp_path)]
    if flags:
        cmd += ["--build-property", f"compiler.cpp.extra_flags={flags}"]
    r = subprocess.run(cmd + [str(FW)], capture_output=True, text=True)
    assert r.returncode == 0
    assert ("CW_TEST_CARRIER build" in r.stdout + r.stderr) == expect_warning
