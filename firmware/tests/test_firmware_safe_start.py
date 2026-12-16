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
    assert re.search(r"static bool g_arm_seen_open = false;", INO)
    assignments = re.findall(r"(?<!bool )g_arm_seen_open\s*=\s*(\w+);", INO)
    assert assignments and set(assignments) == {"true"}         # never cleared, never set from elsewhere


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
