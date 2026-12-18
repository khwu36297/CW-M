"""Fast pre-commit check (owner Message 19 process note). Run before EVERY checkpoint commit:

    py tools/precommit_check.py

A few minutes at most. It catches the drift that the 45-minute full regression would otherwise find only after a
commit:
  1. firmware headers match design_parameters.json             (firmware/tools/gen_headers.py --check)
  2. the generated BOM matches the schematic spec               (tools/gen_bom.py --check, ES-only audit)
  3. the KiCad-exported netlist matches netlist_spec.py         (hardware/cw_tx/check_netlist.py)
  4. the critical-net checks pass                               (hardware/cw_tx/critical_nets.py)
  5. the pin matrix regenerates byte-identical                  (hardware/cw_tx/pin_matrix.py; files compared before/after)
  6. the schematic regenerates byte-identical                   (hardware/cw_tx/gen_schematic.py; *.kicad_sch compared)
  7. all unit tests pass                                        (pytest; they read the committed simulation results)
  8. test hygiene (ECR-019): the pytest step wrote nothing to the git working tree (tools/tracked_guard.py
     snapshot before/after; the repo conftest.py makes pytest itself fail on the same condition)
The full regression (tools/run_regression.py) stays the gate for phase ends and major ECRs: it re-runs every
simulation. Exit code 0 = all pass, 1 = something failed (details printed).
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HW = ROOT / "hardware" / "cw_tx"
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}
ENV.pop("CW_ALLOW_TREE_WRITES", None)   # the hygiene check is never disabled here

sys.path.insert(0, str(ROOT / "tools"))
import tracked_guard  # noqa: E402


def digest(paths):
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths if p.exists()}


def run(name, cmd):
    t = time.time()
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, env=ENV)
    ok = r.returncode == 0
    print(f"{'PASS' if ok else 'FAIL'}  {name:32s} {time.time() - t:5.1f} s")
    if not ok:
        print((r.stdout + r.stderr)[-3000:])
    return ok


def regenerates_identical(name, cmd, files):
    before = digest(files())
    ok = run(name, cmd)
    after = digest(files())
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    if changed:
        print(f"FAIL  {name}: regenerated output differs from the working tree -> commit the regenerated files:")
        for c in changed:
            print("      ", c)
    return ok and not changed


def no_tree_writes(name, step):
    before = tracked_guard.snapshot()
    ok = step()
    diff = tracked_guard.changed(before, tracked_guard.snapshot())
    print(f"{'PASS' if not diff else 'FAIL'}  {name:32s}")
    for d in diff:
        print("       wrote:", d)
    return ok and not diff


def main() -> int:
    py = sys.executable
    results = [
        run("firmware headers --check", [py, "firmware/tools/gen_headers.py", "--check"]),
        run("BOM --check (ES-only)", [py, "tools/gen_bom.py", "--check"]),
        run("netlist vs spec", [py, "hardware/cw_tx/check_netlist.py"]),
        run("critical nets", [py, "hardware/cw_tx/critical_nets.py"]),
        regenerates_identical("pin matrix regenerate", [py, "hardware/cw_tx/pin_matrix.py"],
                              lambda: sorted((HW / "review").glob("pin_matrix*"))),
        regenerates_identical("schematic regenerate", [py, "hardware/cw_tx/gen_schematic.py"],
                              lambda: sorted(HW.glob("*.kicad_sch"))),
        no_tree_writes("tests wrote nothing to the tree", lambda: run("pytest (unit tests)", [py, "-m", "pytest", "-q", "-p", "no:anyio", "calculations/tests", "firmware/tests",
                                    "simulation/filters", "simulation/rf_switch", "simulation/amplifier",
                                    "simulation/pll", "simulation/power", "simulation/rf_chain", "simulation/keying",
                                    "simulation/c10",
                                    "hardware/cw_tx"])),
    ]
    ok = all(results)
    print("PRE-COMMIT", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
