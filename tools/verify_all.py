"""Single verification entry point (Work Order rule 8; replaces `make verify`).

Runs every software check and returns non-zero if any REQUIRED step fails:
  1. tool inventory (toolchain.py) and tool smoke tests - informational
  2. tools/run_regression.py - calculations, firmware-header drift check, all circuit
     simulations (qucsator/ngspice), PLL comparison, power, schematic ERC/netlist, pytest (REQUIRED)
  3. firmware build with arduino-cli located via tools/toolchain.py, no system PATH change (REQUIRED)

A full combined log is written to simulation/results/verify/<UTC stamp>.log, with the source
state (commit hash, branch, and whether uncommitted changes were present).

Run from the repo root:  py tools/verify_all.py
"""
from __future__ import annotations

import datetime as dt
import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import toolchain  # noqa: E402


def git(*args) -> str:
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def run(name, cmd, log, required=True, cwd=ROOT):
    log.write(f"\n===== {name}: {' '.join(map(str, cmd))}\n")
    log.flush()
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True, text=True)
    log.write(r.stdout + r.stderr)
    ok = r.returncode == 0
    log.write(f"===== {name}: exit {r.returncode} -> {'PASS' if ok else ('FAIL' if required else 'INFO')}\n")
    print(f"{'PASS' if ok else ('FAIL' if required else 'INFO')}  {name}")
    return ok or not required


def main() -> int:
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "simulation" / "results" / "verify"
    out.mkdir(parents=True, exist_ok=True)
    logf = out / f"{stamp}.log"
    dirty = bool(git("status", "--porcelain", "--untracked-files=no"))
    with logf.open("w", encoding="utf-8") as log:
        log.write(f"verify_all {stamp}\ncommit {git('rev-parse', 'HEAD')} branch {git('branch', '--show-current')}\n"
                  f"uncommitted changes present: {dirty}\npython {sys.version.split()[0]}\n")
        log.write(f"toolchain: {toolchain.report()}\n")
        ok = True
        ok &= run("tool_smoke_test", [sys.executable, "tools/tool_smoke_test.py"], log, required=False)
        ok &= run("regression", [sys.executable, "tools/run_regression.py"], log)
        cli = toolchain.get("arduino_cli")
        if cli.exists():
            ok &= run("firmware_build", [cli, "compile", "--fqbn", "arduino:avr:nano", "--warnings", "all",
                                         "--output-dir", "firmware/build", "firmware/cw_tx"], log)
            hexf = ROOT / "firmware" / "build" / "cw_tx.ino.hex"
            if hexf.exists():
                log.write(f"firmware .hex sha256 {hashlib.sha256(hexf.read_bytes()).hexdigest()}\n")
        else:
            log.write(f"firmware_build: arduino-cli not found at {cli} -> BLOCKED\n")
            print("FAIL  firmware_build (arduino-cli not found; set CW_ARDUINO_CLI)")
            ok = False
        log.write(f"\nOVERALL: {'PASS' if ok else 'FAIL'}\n")
    print(f"{'PASS' if ok else 'FAIL'}  overall  (log: {logf.relative_to(ROOT)})")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
