"""RF safe-start (ECR-011, owner Messages 13 and 14): host checks.

The firmware cannot be executed on the host (simavr/WSL2 not approved, DR-004), so this test has two parts:
  1. a Python model of the arming rule, exercised over jumper sequences, and
  2. structural checks that cw_tx.ino implements exactly that rule (SAFE_OFF decision and the loop restart).
Bench confirmation: TP-0 step 5 and TP-FW (jumper fitted at boot -> slow blink, no RF; open then fit -> NORMAL).

Rule: RF may be armed only if, since this boot, the RF_ARM jumper was seen OPEN (5 stable reads) and then
FITTED (5 stable reads). CW_FORCE_SAFE_TEST=1 never arms.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INO = (ROOT / "firmware" / "cw_tx" / "cw_tx.ino").read_text(encoding="utf-8")


def armed_after(samples, force_safe=False):
    """samples: jumper state per debounced read after boot (True = fitted). Returns the mode after each read."""
    seen_open, modes = False, []
    for fitted in samples:
        if force_safe:
            modes.append("SAFE")
            continue
        if not fitted:
            seen_open = True
        modes.append("NORMAL" if (seen_open and fitted) else "SAFE")
    return modes


def test_jumper_fitted_at_boot_never_arms():
    assert armed_after([True] * 50) == ["SAFE"] * 50          # upload / reset / brown-out with jumper fitted


def test_open_then_fitted_arms():
    m = armed_after([True, True, False, False, True])
    assert m == ["SAFE", "SAFE", "SAFE", "SAFE", "NORMAL"]
    assert armed_after([False, True]) == ["SAFE", "NORMAL"]    # power up open, then fit = intended start


def test_force_safe_build_never_arms():
    assert set(armed_after([False, True, False, True], force_safe=True)) == {"SAFE"}


def test_source_safe_off_decision():
    block = INO[INO.index("case ST_SAFE_OFF:"):INO.index("case ST_POWER_CHECK:")]
    assert "#if CW_FORCE_SAFE_TEST" in block and "g_safe_mode = true;" in block
    assert re.search(r"if \(read_arm_open_stable\(\)\) g_arm_seen_open = true;", block)
    assert re.search(r"g_safe_mode = !\(g_arm_seen_open && read_arm_jumper_stable\(\)\);", block)


def test_source_seen_open_only_set_true_and_initially_false():
    from scheduler_model import select_flag
    ino = select_flag(INO, "CW_TEST_CARRIER", 0)                # default/demo build
    assert re.search(r"static bool g_arm_seen_open = false;", ino)
    assignments = re.findall(r"(?<!bool )g_arm_seen_open\s*=\s*(\w+);", ino)
    assert assignments and set(assignments) == {"true"}         # never cleared, never set from elsewhere
    # CW_TEST_CARRIER=1 test build (ECR-017): the only clear is the carrier auto-timeout (forces a new RF_ARM)
    car = select_flag(INO, "CW_TEST_CARRIER", 1)
    assert sorted(re.findall(r"(?<!bool )g_arm_seen_open\s*=\s*(\w+);", car)) == ["false", "true", "true"]


def test_source_loop_restart_on_explicit_start():
    loop = INO[INO.index("void loop() {"):INO.index("switch (g_state) {")]
    blk = loop[loop.index("#if !CW_FORCE_SAFE_TEST"):]
    blk = blk[:blk.index("#endif")]
    assert "g_safe_mode && g_state != ST_FAULT && g_state != ST_SAFE_OFF" in blk
    order = [blk.index(k) for k in ("hal_tx_stop();", "hal_lock_monitor(false);", "adf_power_down();",
                                    "go(ST_SAFE_OFF);")]
    assert order == sorted(order)                               # stop keying and PLL before re-deciding the mode


def test_rf_enable_still_gated_by_safe_mode():
    assert "if (adf_rf_enable(g_safe_mode))" in INO
    adf = (ROOT / "firmware" / "cw_tx" / "adf4351.cpp").read_text(encoding="utf-8")
    assert "if (safe_mode) return false;" in adf


# ---- Review 2026-12-16 (work_order Message 15 item 5): jumper absent at boot, and debounce --------------------
def debounced(raw, n=5):
    """Model of read_arm_jumper_stable / read_arm_open_stable: a state is accepted only after n equal raw reads."""
    out, run, last = [], 0, None
    for s in raw:
        run = run + 1 if s == last else 1
        last = s
        out.append(s if run >= n else None)      # None = no stable decision yet
    return [s for s in out if s is not None]


def test_jumper_absent_at_boot_rf_stays_disabled():
    # open at boot (pull-up reads high = not fitted) and never fitted: never armed, however long it runs
    assert set(armed_after([False] * 200)) == {"SAFE"}
    assert set(armed_after(debounced([False] * 200))) == {"SAFE"}


def test_bounce_shorter_than_debounce_does_not_arm():
    raw = [False] * 10 + [True, True, False, True, True, True, False] + [False] * 10   # contact bounce, <5 fitted
    assert set(armed_after(debounced(raw))) == {"SAFE"}
    raw_ok = [False] * 10 + [True] * 5
    assert armed_after(debounced(raw_ok))[-1] == "NORMAL"


def test_source_debounce_is_five_consecutive_reads_both_ways():
    for fn, cond in (("read_arm_jumper_stable", r"if \(!hal_rf_arm_jumper\(\)\) return false;"),
                     ("read_arm_open_stable", r"if \(hal_rf_arm_jumper\(\)\) return false;")):
        body = re.search(rf"{fn}\(\) \{{(.*?)\n\}}", INO, re.S).group(1)
        assert "i < 5" in body and re.search(cond, body) and "delay(1)" in body, fn


def test_hal_open_jumper_reads_not_fitted():
    hal = (ROOT / "firmware" / "cw_tx" / "cw_hal.cpp").read_text(encoding="utf-8")
    assert re.search(r"PORTB = _BV\(ARM_BIT\)", hal)                    # pull-up enabled on RF_ARM
    assert "return (ARM_PINR & _BV(ARM_BIT)) == 0;" in hal              # fitted = pulled low; open = high = SAFE
