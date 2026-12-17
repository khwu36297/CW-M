"""Regression runner: re-runs every calculation script and the pytest suite, and
archives inputs, logs, outputs and a pass/fail summary in a NEW timestamped folder
(never overwrites earlier runs): simulation/results/regression/<UTC timestamp>/

Run from repo root:  py tools/run_regression.py
Exit code 0 only if every step passed.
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
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True)
        rev = r.stdout.strip() if r.returncode == 0 else "no-commit"
        return rev + ("+dirty" if dirty.stdout.strip() else "")
    except OSError:
        return "git-unavailable"


def main() -> int:
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "simulation" / "results" / "regression" / stamp
    out.mkdir(parents=True, exist_ok=False)
    shutil.copy2(CALC / "design_parameters.json", out / "design_parameters.json")
    steps = []
    for s in SCRIPTS:
        r = subprocess.run([sys.executable, f"{s}.py"], cwd=CALC, capture_output=True, text=True)
        (out / f"{s}.log").write_text(r.stdout + r.stderr, encoding="utf-8")
        steps.append({"step": s, "returncode": r.returncode, "passed": r.returncode == 0})
    r = subprocess.run([sys.executable, "firmware/tools/gen_headers.py", "--check"], cwd=ROOT,
                       capture_output=True, text=True)
    (out / "firmware_headers_check.log").write_text(r.stdout + r.stderr, encoding="utf-8")
    steps.append({"step": "firmware_headers_check", "returncode": r.returncode, "passed": r.returncode == 0})
    # Schematic review checks on the KiCad-exported netlist (hardware/cw_tx/review/cw_tx.net).
    for name, script in (("netlist_check", "hardware/cw_tx/check_netlist.py"),
                         ("pin_matrix", "hardware/cw_tx/pin_matrix.py"),
                         ("critical_nets", "hardware/cw_tx/critical_nets.py"),
                         ("bom_check", "tools/gen_bom.py")):
        r = subprocess.run([sys.executable, script], cwd=ROOT, capture_output=True, text=True,
                           env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        (out / f"{name}.log").write_text(r.stdout + r.stderr, encoding="utf-8")
        steps.append({"step": name, "returncode": r.returncode, "passed": r.returncode == 0})
    # Circuit simulations (qucsator_rf / ngspice). They read calculation outputs, so run after SCRIPTS.
    for name, script in (("sim_filters", "simulation/filters/run_filter_sims.py"),
                         ("sim_rf_switch", "simulation/rf_switch/run_rf_switch.py"),
                         ("sim_pa", "simulation/amplifier/run_pa.py"),
                         ("sim_power", "simulation/power/run_power_sim.py"),
                         ("sim_rk30_damping", "simulation/power/run_rk30_damping.py"),   # RK-30, WO-C1 first item
                         ("sim_bench_ovp", "simulation/power/run_bench_ovp.py"),   # ECR-016 bench OVP (owner Q-C1)
                         ("sim_wo_c1_uvlo", "simulation/power/run_wo_c1_uvlo.py"),   # WO-C1 / G6-B4 condition 1-2 (~7 min)
                         ("sim_wo_c1_limits", "simulation/power/run_wo_c1_limits.py"),   # TP-0 V_min_board + convergence (~10 min)
                         ("sim_rf_chain", "simulation/rf_chain/run_rf_chain.py"),   # RK-31 WO-C6+C7 (~15 min)
                         ("sim_lpf_c7e_notch_mc", "simulation/rf_chain/lpf_c7e_notch_mc.py"),   # after sim_rf_chain
                         # WO-C8/C9 (ECR-018), after sim_rf_switch (reads its .ac curves): firmware LUT = SIMULATED curve?
                         ("sim_switch_curve_check", "simulation/keying/derive_sim_switch_curve.py --check"),
                         ("sim_c8_c9_envelope", "simulation/keying/run_c8_c9_envelope.py"),        # ~3 min
                         ("sim_c9_calibration_loop", "simulation/keying/run_c9_calibration_loop.py"),   # ~10 min
                         # ECR-020: default LUT = minimax over the three switch models (surrogate search, ~5 min)
                         ("sim_minimax_lut_check", "simulation/keying/design_minimax_lut.py --check"),
                         ("sim_lr06_stray_sweep", "simulation/keying/run_lr06_stray_sweep.py"),   # LR-06 (~20 s)
                         ("sim_mute_settle", "simulation/keying/run_mute_settle.py")):   # ECR-022 settle / LD / budget
        r = subprocess.run([sys.executable, *script.split()], cwd=ROOT, capture_output=True, text=True)
        (out / f"{name}.log").write_text(r.stdout + r.stderr, encoding="utf-8")
        steps.append({"step": name, "returncode": r.returncode, "passed": r.returncode == 0})
    # Tool smoke test is informational: ADIsimPLL is a known missing tool (owner action).
    r = subprocess.run([sys.executable, "tools/tool_smoke_test.py"], cwd=ROOT, capture_output=True, text=True)
    (out / "tool_smoke_test.json").write_text(r.stdout + r.stderr, encoding="utf-8")
    r = subprocess.run([sys.executable, "-m", "pytest", "calculations/tests", "firmware/tests",
                        "simulation/filters", "simulation/rf_switch", "simulation/amplifier", "simulation/pll", "simulation/power", "simulation/rf_chain", "simulation/keying", "hardware/cw_tx", "-q", "-p", "no:anyio",
                        f"--junitxml={out / 'pytest_junit.xml'}"], cwd=ROOT, capture_output=True, text=True)
    (out / "pytest.log").write_text(r.stdout + r.stderr, encoding="utf-8")
    steps.append({"step": "pytest", "returncode": r.returncode, "passed": r.returncode == 0})
    outputs = {}
    if (CALC / "output").exists():
        shutil.copytree(CALC / "output", out / "outputs")
        outputs = {p.name: sha256(p) for p in sorted((out / "outputs").iterdir())}
    versions = {}
    for pkg in PACKAGES:
        try:
            versions[pkg] = metadata.version(pkg)
        except metadata.PackageNotFoundError:
            versions[pkg] = "NOT INSTALLED"
    summary = {
        "timestamp_utc": stamp, "git": git_rev(), "python": sys.version.split()[0],
        "platform": platform.platform(), "packages": versions,
        "parameters_sha256": sha256(CALC / "design_parameters.json"),
        "steps": steps, "all_passed": all(s["passed"] for s in steps), "output_sha256": outputs,
        "note": "Calculations, firmware header check, qucsator/ngspice circuit simulations and pytest. ADIsimPLL not available (see tool_smoke_test.json).",
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    for s in steps:
        print(f"{'PASS' if s['passed'] else 'FAIL'}  {s['step']}")
    print(f"Results archived in {out.relative_to(ROOT)}")
    return 0 if summary["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
