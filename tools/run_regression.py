"""Regression runner (ECR-024): re-runs every calculation, simulation and the pytest suite in a SANDBOX copy of the
working tree and COMPARES every regenerated result file with the committed one. The working tree is never written.

  sandbox : a detached git worktree of HEAD under simulation/results/regression_runs/<stamp>/sandbox (git-ignored),
            overlaid with the working tree's uncommitted changes, so it tests exactly what is on disk.
  compare : every file the steps changed or created in the sandbox is compared with the working-tree file by the
            stated rules in tools/results_compare.py (byte-identical / numeric tolerance / not compared for plots).
            Any DIFFERENT, NEW or DELETED file fails the step "results_match_committed".
  archive : simulation/results/regression_runs/<UTC stamp>/ (git-ignored): logs, summary.json, comparison.json,
            diffs/. The sandbox is removed at the end (keep it with --keep-sandbox).
  tree    : the working tree is snapshotted (tools/tracked_guard.py) before and after; a change fails the run.

Updating committed results is a separate, explicit command:  py tools/update_results.py  (runs the same steps in
place and lists the files it changed for review and commit).

Run from repo root:  py tools/run_regression.py [--only step,step] [--keep-sandbox]
Exit code 0 only if every step passed, the results match and the working tree is unchanged.
Historical archives before ECR-024 stay committed under simulation/results/regression/.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import platform
import os
import shutil
import subprocess
import sys
from importlib import metadata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import results_compare as rc  # noqa: E402
import tracked_guard  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CALC = ROOT / "calculations"
SCRIPTS = ["frequency_plan", "adf4351_registers", "morse_timing", "link_budget",
           "harmonic_rejection", "rf_level_plan", "keying_spectrum", "pll_loop_filter",
           "filter_synthesis", "power_budget", "rf_switch", "pa_study", "dipole", "register_audit"]
PACKAGES = ["numpy", "scipy", "pandas", "matplotlib", "pytest", "scikit-rf"]


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def git_rev() -> str:
    try:
        r = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
        dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, capture_output=True,
                               text=True)
        rev = r.stdout.strip() if r.returncode == 0 else "no-commit"
        return rev + ("+dirty" if dirty.stdout.strip() else "")
    except OSError:
        return "git-unavailable"


def step_list() -> list[tuple[str, list[str], str]]:
    """(name, argv after the interpreter, cwd relative to the tree root), in execution order."""
    st = [(s, [f"{s}.py"], "calculations") for s in SCRIPTS]
    st.append(("firmware_headers_check", ["firmware/tools/gen_headers.py", "--check"], "."))
    for name, script in (("netlist_check", "hardware/cw_tx/check_netlist.py"),
                         ("pin_matrix", "hardware/cw_tx/pin_matrix.py"),
                         ("critical_nets", "hardware/cw_tx/critical_nets.py"),
                         ("bom_check", "tools/gen_bom.py --check")):
        st.append((name, script.split(), "."))
    st += [(n, sc.split(), ".") for n, sc in SIMS]
    st.append(("pytest", ["-m", "pytest", *PYTEST_DIRS, "-q", "-p", "no:anyio"], "."))
    return st


# Circuit simulations (qucsator_rf / ngspice). They read calculation outputs, so they run after SCRIPTS.
SIMS = [("sim_filters", "simulation/filters/run_filter_sims.py"),
        ("sim_rf_switch", "simulation/rf_switch/run_rf_switch.py"),
        ("sim_pa", "simulation/amplifier/run_pa.py"),
        ("sim_power", "simulation/power/run_power_sim.py"),
        ("sim_rk30_damping", "simulation/power/run_rk30_damping.py"),          # RK-30, WO-C1 first item
        ("sim_bench_ovp", "simulation/power/run_bench_ovp.py"),                # ECR-016 bench OVP
        ("sim_wo_c1_uvlo", "simulation/power/run_wo_c1_uvlo.py"),              # ~7 min
        ("sim_wo_c1_limits", "simulation/power/run_wo_c1_limits.py"),          # ~10 min
        ("sim_rf_chain", "simulation/rf_chain/run_rf_chain.py"),               # RK-31 WO-C6+C7, ~15 min
        ("sim_lpf_c7e_notch_mc", "simulation/rf_chain/lpf_c7e_notch_mc.py"),
        ("sim_switch_curve_check", "simulation/keying/derive_sim_switch_curve.py --check"),
        ("sim_c8_c9_envelope", "simulation/keying/run_c8_c9_envelope.py"),     # ~1-3 min
        ("sim_c9_calibration_loop", "simulation/keying/run_c9_calibration_loop.py"),   # ~10 min
        ("sim_minimax_lut_check", "simulation/keying/design_minimax_lut.py --check"),  # ECR-020, ~5 min
        ("sim_lr06_stray_sweep", "simulation/keying/run_lr06_stray_sweep.py"),
        ("sim_pll_es_check", "simulation/pll/es_loop_check.py"),              # Message 29 item 2 (ES loop filter)
        ("sim_mute_settle", "simulation/keying/run_mute_settle.py"),          # reads es_loop_check.json
        ("sim_c10_mc", "simulation/c10/run_c10_mc.py")]                       # WO-C10, ~10 min
PYTEST_DIRS = ["calculations/tests", "firmware/tests", "simulation/filters", "simulation/rf_switch",
               "simulation/amplifier", "simulation/pll", "simulation/power", "simulation/rf_chain", "simulation/keying",
               "simulation/c10", "hardware/cw_tx"]
RUNS = ROOT / "simulation" / "results" / "regression_runs"


def run_steps(tree: Path, out: Path | None, only: set[str] | None = None) -> list[dict]:
    steps = []
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    env.pop("CW_ALLOW_TREE_WRITES", None)
    for name, argv, cwd in step_list():
        if only and name not in only:
            continue
        t0 = dt.datetime.now()
        r = subprocess.run([sys.executable, *argv], cwd=tree / cwd, capture_output=True, text=True, env=env)
        sec = (dt.datetime.now() - t0).total_seconds()
        if out is not None:
            (out / f"{name}.log").write_text(r.stdout + r.stderr, encoding="utf-8")
        steps.append({"step": name, "returncode": r.returncode, "passed": r.returncode == 0, "seconds": round(sec, 1)})
        print(f"{'PASS' if r.returncode == 0 else 'FAIL'}  {name} ({sec:.0f} s)", flush=True)
    return steps


def make_sandbox(sb: Path) -> None:
    subprocess.run(["git", "worktree", "add", "--detach", str(sb), "HEAD"], cwd=ROOT, check=True,
                   capture_output=True)
    # overlay uncommitted state: modified/untracked (not ignored) files copied, deleted files removed
    st = subprocess.run(["git", "status", "--porcelain=v1", "-z", "--untracked-files=all"], cwd=ROOT,
                        capture_output=True, check=True).stdout.decode("utf-8").split("\0")
    for e in st:
        if len(e) < 4:
            continue
        path = e[3:]
        if path in tracked_guard.EXCLUDE:
            continue
        src, dst = ROOT / path, sb / path
        if src.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        elif dst.exists():
            dst.unlink()
    loc = ROOT / "tools" / "toolchain.local.json"          # machine config (ignored) is an input, not a result
    if loc.exists():
        shutil.copy2(loc, sb / "tools" / "toolchain.local.json")


def remove_sandbox(sb: Path) -> None:
    subprocess.run(["git", "worktree", "remove", "--force", str(sb)], cwd=ROOT, capture_output=True)
    shutil.rmtree(sb, ignore_errors=True)
    subprocess.run(["git", "worktree", "prune"], cwd=ROOT, capture_output=True)


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated step names (development; a full run is the gate)")
    ap.add_argument("--keep-sandbox", action="store_true")
    a = ap.parse_args(argv)
    only = set(a.only.split(",")) if a.only else None
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = RUNS / stamp
    out.mkdir(parents=True, exist_ok=False)
    tree_before = tracked_guard.snapshot()
    rev = git_rev()
    sb = out / "sandbox"
    make_sandbox(sb)
    base = tracked_guard.snapshot(sb)                      # sandbox state = working tree (overlay)
    shutil.copy2(sb / "calculations" / "design_parameters.json", out / "design_parameters.json")
    try:
        steps = run_steps(sb, out, only)
        r = subprocess.run([sys.executable, "tools/tool_smoke_test.py"], cwd=sb, capture_output=True, text=True)
        (out / "tool_smoke_test.json").write_text(r.stdout + r.stderr, encoding="utf-8")   # informational
        after = tracked_guard.snapshot(sb)
        changed = tracked_guard.changed(base, after)
        comp, diffs = [], out / "diffs"
        for path in changed:
            new_p, old_p = sb / path, ROOT / path
            v, d = rc.compare(path, new_p.read_bytes() if new_p.is_file() else None,
                              old_p.read_bytes() if old_p.is_file() else None, sb.as_posix(), ROOT.as_posix())
            comp.append({"path": path, "verdict": v, "detail": d})
            if v not in rc.OK_VERDICTS and new_p.is_file():
                diffs.mkdir(exist_ok=True)
                shutil.copy2(new_p, diffs / path.replace("/", "__"))
        bad = [c for c in comp if c["verdict"] not in rc.OK_VERDICTS]
        (out / "comparison.json").write_text(json.dumps({"rules": rc.__doc__, "files": comp}, indent=1),
                                             encoding="utf-8")
        steps.append({"step": "results_match_committed", "returncode": len(bad), "passed": not bad,
                      "files_changed_by_run": len(comp), "different": [c["path"] for c in bad]})
        print(f"{'PASS' if not bad else 'FAIL'}  results_match_committed ({len(comp)} regenerated files compared, "
              f"{len(bad)} different)")
        for c in bad:
            print(f"      {c['verdict']:9s} {c['path']}: {c['detail']}")
        outputs = {}
        if (sb / "calculations" / "output").exists():
            shutil.copytree(sb / "calculations" / "output", out / "outputs")
            outputs = {p.name: sha256(p) for p in sorted((out / "outputs").iterdir())}
    finally:
        if not a.keep_sandbox:
            remove_sandbox(sb)
    tree_diff = tracked_guard.changed(tree_before, tracked_guard.snapshot())
    steps.append({"step": "working_tree_unchanged", "returncode": len(tree_diff), "passed": not tree_diff,
                  "changed": tree_diff})
    print(f"{'PASS' if not tree_diff else 'FAIL'}  working_tree_unchanged")
    versions = {}
    for pkg in PACKAGES:
        try:
            versions[pkg] = metadata.version(pkg)
        except metadata.PackageNotFoundError:
            versions[pkg] = "NOT INSTALLED"
    summary = {
        "timestamp_utc": stamp, "git": rev, "python": sys.version.split()[0], "platform": platform.platform(),
        "packages": versions, "parameters_sha256": sha256(out / "design_parameters.json"),
        "partial_run_only": sorted(only) if only else None,
        "steps": steps, "all_passed": all(s["passed"] for s in steps), "output_sha256": outputs,
        "note": "ECR-024: sandbox run + comparison with the committed results; the working tree is not written. "
                "ADIsimPLL is not scriptable (see tool_smoke_test / reports).",
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"{'ALL PASS' if summary['all_passed'] else 'FAILED'}; archived in {out.relative_to(ROOT)} (git-ignored)")
    return 0 if summary["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
