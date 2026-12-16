"""Smoke tests for the installed EDA / simulation tools (Master Brief V2.1.3).

Each tool is checked with a case whose answer is known analytically:
  * ngspice   : RC low-pass 1 kOhm / 159.15 nF -> f_3dB = 1/(2*pi*R*C) = 1000.0 Hz
  * qucsator  : 50 ohm series resistor between two 50 ohm ports -> S21 = 2/3
  * kicad-cli : version string
  * ADIsimPLL : presence of the installed program (GUI tool, cannot be run headless)

Tool locations come from environment variables, falling back to the paths used on the
reference machine (audited 2026-12-15):
  CW_NGSPICE  = C:/Users/ACER/tools/ngspice-47/Spice64/bin/ngspice_con.exe
  CW_QUCSATOR = C:/Users/ACER/tools/qucs-s-26.2.0/bin/qucsator_rf.exe
  CW_KICADCLI = %LOCALAPPDATA%/Programs/KiCad/10.0/bin/kicad-cli.exe

Run from repo root:  py tools/tool_smoke_test.py   (exit 0 = all available tools pass;
missing tools are reported as MISSING, which also gives a non-zero exit code)
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HOME = Path.home()
DEFAULTS = {
    "ngspice": HOME / "tools/ngspice-47/Spice64/bin/ngspice_con.exe",
    "qucsator": HOME / "tools/qucs-s-26.2.0/bin/qucsator_rf.exe",
    "kicad-cli": Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/KiCad/10.0/bin/kicad-cli.exe",
}
ENV = {"ngspice": "CW_NGSPICE", "qucsator": "CW_QUCSATOR", "kicad-cli": "CW_KICADCLI"}
ADISIMPLL_GLOBS = ["C:/Program Files*/Analog Devices/ADIsimPLL*/**/*.exe",
                   "C:/Program Files*/ADIsimPLL*/**/*.exe",
                   # V5.90 installs under the original developer's folder name:
                   "C:/Program Files*/Applied Radio Labs/ADIsimPLL*/**/*.exe"]


def tool(name: str) -> Path:
    return Path(os.environ.get(ENV[name], DEFAULTS[name]))


def check_ngspice(work: Path) -> dict:
    exe = tool("ngspice")
    if not exe.exists():
        return {"status": "MISSING", "path": str(exe)}
    net = work / "rc.cir"
    net.write_text("RC smoke\nV1 in 0 AC 1\nR1 in out 1k\nC1 out 0 159.15n\n.ac dec 20 10 100k\n"
                   ".control\nrun\nmeas ac f3db WHEN vdb(out)=-3.0103\nquit\n.endc\n.end\n")
    r = subprocess.run([str(exe), "-b", str(net)], capture_output=True, text=True, timeout=120)
    m = re.search(r"f3db\s*=\s*([0-9.eE+-]+)", r.stdout + r.stderr)
    expected = 1 / (2 * math.pi * 1e3 * 159.15e-9)
    got = float(m.group(1)) if m else None
    ver = re.search(r"ngspice-(\d+)", r.stdout + r.stderr)
    ok = got is not None and abs(got - expected) / expected < 1e-3
    return {"status": "PASS" if ok else "FAIL", "path": str(exe), "version": ver.group(0) if ver else None,
            "expected_f3dB_Hz": expected, "got_f3dB_Hz": got}


def check_qucsator(work: Path) -> dict:
    exe = tool("qucsator")
    if not exe.exists():
        return {"status": "MISSING", "path": str(exe)}
    net = work / "sp.net"
    net.write_text('Pac:P1 _net0 gnd Num="1" Z="50 Ohm" P="0 dBm" f="1 GHz" Temp="26.85"\n'
                   'Pac:P2 _net1 gnd Num="2" Z="50 Ohm" P="0 dBm" f="1 GHz" Temp="26.85"\n'
                   'R:R1 _net0 _net1 R="50 Ohm" Temp="26.85" Tc1="0.0" Tc2="0.0" Tnom="26.85"\n'
                   '.SP:SP1 Type="lin" Start="1 MHz" Stop="10 MHz" Points="2" Noise="no" NoiseIP="1" '
                   'NoiseOP="2" saveCVs="no" saveAll="no"\n')
    out = work / "sp.dat"
    subprocess.run([str(exe), "-i", str(net), "-o", str(out)], capture_output=True, text=True, timeout=120)
    txt = out.read_text() if out.exists() else ""
    m = re.search(r"<dep S\[2,1\] frequency>\s*([+-][0-9.eE+-]+)", txt)
    got = float(m.group(1)) if m else None
    ok = got is not None and abs(got - 2 / 3) < 1e-9
    return {"status": "PASS" if ok else "FAIL", "path": str(exe), "expected_S21": 2 / 3, "got_S21": got}


def check_kicad() -> dict:
    exe = tool("kicad-cli")
    if not exe.exists():
        return {"status": "MISSING", "path": str(exe)}
    r = subprocess.run([str(exe), "version"], capture_output=True, text=True, timeout=120)
    v = r.stdout.strip()
    return {"status": "PASS" if r.returncode == 0 and v else "FAIL", "path": str(exe), "version": v}


def check_adisimpll() -> dict:
    import glob
    hits = [h for g in ADISIMPLL_GLOBS for h in glob.glob(g, recursive=True) if "adisim" in h.lower()]
    if not hits:
        return {"status": "MISSING", "note": "Install from analog.com (GUI tool; owner action). "
                                            "Loop-filter design remains BLOCKED for fabrication."}
    return {"status": "PRESENT", "paths": hits[:3], "note": "GUI tool - design runs are manual; "
                                                            "save .pll project + report under simulation/pll/"}


def main() -> int:
    with tempfile.TemporaryDirectory() as d:
        work = Path(d)
        res = {"ngspice": check_ngspice(work), "qucsator": check_qucsator(work),
               "kicad-cli": check_kicad(), "adisimpll": check_adisimpll()}
    print(json.dumps(res, indent=2))
    return 0 if all(v["status"] in ("PASS", "PRESENT") for v in res.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
