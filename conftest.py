"""Repo-wide pytest hook (ECR-019 test hygiene): a test session that modifies a tracked file, or creates a file
outside temp / git-ignored directories, FAILS. Tests must write to tmp_path (or a git-ignored folder) and only READ
the committed simulation results. See tools/tracked_guard.py.

Opt-out for deliberate local debugging only (never in precommit/regression): CW_ALLOW_TREE_WRITES=1.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
import tracked_guard  # noqa: E402

_BEFORE: dict[str, str] | None = None


def pytest_sessionstart(session):
    global _BEFORE
    try:
        _BEFORE = tracked_guard.snapshot()
    except Exception as exc:  # git missing: report, do not hide
        print(f"tracked_guard: snapshot unavailable ({exc}); tree-write check NOT performed")
        _BEFORE = None


def pytest_sessionfinish(session, exitstatus):
    if _BEFORE is None or os.environ.get("CW_ALLOW_TREE_WRITES") == "1":
        return
    diff = tracked_guard.changed(_BEFORE, tracked_guard.snapshot())
    if diff:
        session.config._cw_tree_writes = diff
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    diff = getattr(config, "_cw_tree_writes", None)
    if diff:
        terminalreporter.write_line("FAIL  test hygiene (ECR-019): the test session wrote to the git working tree:",
                                    red=True)
        for d in diff:
            terminalreporter.write_line(f"      {d}", red=True)
