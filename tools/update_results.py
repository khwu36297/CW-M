"""Explicit update of the COMMITTED result files (ECR-024). The regression never writes the working tree; when a design
change is intended to change results, run this, review the listed files, then run the pre-commit check and commit.

    py tools/update_results.py [--only step,step]

Runs the regression step list (tools/run_regression.py step_list, without pytest) IN PLACE and prints every file the
run changed or created (tools/tracked_guard.py), with the results_compare verdict against the previous content.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import run_regression as rr  # noqa: E402
import tracked_guard  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated step names")
    a = ap.parse_args(argv)
    only = set(a.only.split(",")) if a.only else {n for n, _, _ in rr.step_list() if n != "pytest"}
    before = tracked_guard.snapshot()
    steps = rr.run_steps(ROOT, None, only - {"pytest"})
    changed = tracked_guard.changed(before, tracked_guard.snapshot())
    print(f"\n{len(changed)} file(s) changed by the update (review, then precommit_check and commit):")
    for c in changed:
        print("   ", c)
    return 0 if all(s["passed"] for s in steps) else 1


if __name__ == "__main__":
    sys.exit(main())
