"""Second key-off isolation mechanism (WO-B16, ECR-022): keying-synchronous ADF4351 RF-output disable.

Host checks on the Python scheduler port (mirrors CwOut.rf in cw_scheduler.cpp) and on the sources:
  * the mute window never overlaps an RF-active tick: gate = 0 and env = 0 on every muted tick, with
    CW_MUTE_DELAY_TICKS after the fall ramp and CW_UNMUTE_LEAD_TICKS before the next rise ramp;
  * every space (>= 1 unit) gets a mute window, every mark is unmuted;
  * the ISR writes R4 only when g_rf_keyed (set only after adf_rf_enable() returned true), every stop path clears
    it, and the CW_FORCE_SAFE_TEST build never references the RF-on word from the mute path;
  * the two R4 words are the existing ones (register plan unchanged).
"""
from __future__ import annotations

import re
from pathlib import Path

import scheduler_model as sm

ROOT = Path(__file__).resolve().parents[2]
FW = ROOT / "firmware" / "cw_tx"
SRC = {p.name: p.read_text(encoding="utf-8") for p in FW.iterdir() if p.suffix in (".ino", ".cpp", ".h")}
CFG = sm.parse_defines(FW / "config.h")
DELAY, LEAD = sm.c_int(CFG["CW_MUTE_DELAY_TICKS"]), sm.c_int(CFG["CW_UNMUTE_LEAD_TICKS"])
MORSE, ENV = sm.load_morse(), sm.load_envelope()


def trace(cycles=2, wpm=20):
    s = sm.Scheduler(MORSE["seq"], ENV["ramp"], ENV["full"], wpm, ENV["tick_hz"])
    s.start(7, True)
    out = []
    while s.cycles < cycles and (o := s.step()) is not None:
        out.append(o + (s.rf,))
    return out


def test_mute_only_when_switch_fully_off_with_guard_ticks():
    tr = trace()
    active = [g or e for _, g, e, _ in tr]
    for i, (_, g, e, rf) in enumerate(tr):
        if rf == 0:
            assert g == 0 and e == 0, i
            assert not any(active[max(0, i - DELAY):i + 1]), f"mute within {DELAY} ticks after RF activity at {i}"
            assert not any(active[i:i + LEAD + 1]), f"mute within {LEAD} ticks before a rise ramp at {i}"


def test_every_space_is_muted_and_every_mark_unmuted():
    tr = trace()
    key = [k for k, _, _, _ in tr]
    rf = [r for _, _, _, r in tr]
    runs, start = [], 0
    for i in range(1, len(key) + 1):
        if i == len(key) or key[i] != key[start]:
            runs.append((key[start], start, i))
            start = i
    for k, a, b in runs[1:-1]:
        if k:
            assert all(rf[a:b]), "mark must never be muted"
        else:
            assert rf[a:b].count(0) >= (b - a) - len(ENV["ramp"]) - DELAY - LEAD, "space without its mute window"


def test_rf_write_count_per_message():
    tr = trace(cycles=1)
    rf = [r for _, _, _, r in tr]
    changes = sum(1 for a, b in zip(rf, rf[1:]) if a != b)
    marks = sum(1 for s, _ in MORSE["seq"] if s)
    assert changes <= 2 * (marks + 1)                   # one mute + one unmute per space/gap at most


def test_isr_writes_only_when_keyed_and_stop_paths_clear_it():
    hal = SRC["cw_hal.cpp"]
    assert re.search(r"#if CW_KEYOFF_RF_MUTE && !CW_FORCE_SAFE_TEST\s*\n.*else if \(g_rf_keyed && g_next\.rf != g_rf_state\)",
                     hal, re.S)
    for fn in ("ISR(TIMER1_COMPA_vect)", "void hal_outputs_safe()", "void hal_tx_stop()"):
        body = hal[hal.index(fn):]
        body = body[:body.index("\n}\n")]
        assert "g_rf_keyed = 0;" in body, fn
    ino = SRC["cw_tx.ino"]
    assert re.search(r"if \(adf_rf_enable\(g_safe_mode\)\) \{[^}]*hal_rf_keyed\(true\);", ino)
    assert ino.count("hal_rf_keyed(true)") == 1


def test_force_safe_build_never_references_rf_on_in_mute_path():
    adf = SRC["adf4351.cpp"]
    blk = adf[adf.index("#if !CW_FORCE_SAFE_TEST\nvoid adf_rf_mute_isr"):]
    blk = blk[:blk.index("#endif")]
    safe_branch = blk[blk.index("#else"):]
    assert "RF_ON" not in safe_branch
    assert "ATOMIC_BLOCK" in adf[adf.index("void adf_write"):adf.index("void adf_program_safe")]


def test_register_words_unchanged():
    regs = sm.load_adf()
    text = (FW / "adf4351_regs.h").read_text(encoding="utf-8")
    assert "0x00C8243CUL" in text and "0x00C8241CUL" in text
    assert re.search(r"static_assert\(\(ADF4351_R4_RF_ON \^ ADF4351_R4_RF_OFF\) == \(1UL << 5\)", SRC["adf4351.cpp"])
    assert regs is not None


def test_default_build_has_mute_enabled():
    assert re.search(r"#ifndef CW_KEYOFF_RF_MUTE\s*\n#define CW_KEYOFF_RF_MUTE 1\s*\n#endif", SRC["config.h"])
