"""Toolchain locations, read from config: never from, and never written to, the system PATH.

Resolution order for each tool:
  1. environment variable (e.g. CW_ARDUINO_CLI)
  2. tools/toolchain.local.json (machine-specific, git-ignored), keys as below
  3. the default path on the reference machine (audited 2026-12-15/16)

Keys / environment variables:
  arduino_cli   CW_ARDUINO_CLI   arduino-cli.exe bundled with Arduino IDE (contains avr-gcc via the core)
  avr_gcc_dir   CW_AVR_GCC_DIR   avr-gcc bin directory (Arduino AVR toolchain 7.3.0-atmel3.6.1-arduino7)
  ngspice       CW_NGSPICE       ngspice_con.exe
  qucsator      CW_QUCSATOR      qucsator_rf.exe
  kicad_cli     CW_KICADCLI      kicad-cli.exe

Example tools/toolchain.local.json:
  {"arduino_cli": "D:/Arduino IDE/resources/app/lib/backend/resources/arduino-cli.exe"}
"""
from __future__ import annotations

import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOCAL = HERE / "toolchain.local.json"
_LA = Path(os.environ.get("LOCALAPPDATA", ""))
_HOME = Path.home()

DEFAULTS = {
    "arduino_cli": _LA / "Programs/Arduino IDE/resources/app/lib/backend/resources/arduino-cli.exe",
    "avr_gcc_dir": _LA / "Arduino15/packages/arduino/tools/avr-gcc/7.3.0-atmel3.6.1-arduino7/bin",
    "ngspice": _HOME / "tools/ngspice-47/Spice64/bin/ngspice_con.exe",
    "qucsator": _HOME / "tools/qucs-s-26.2.0/bin/qucsator_rf.exe",
    "kicad_cli": _LA / "Programs/KiCad/10.0/bin/kicad-cli.exe",
}
ENV = {"arduino_cli": "CW_ARDUINO_CLI", "avr_gcc_dir": "CW_AVR_GCC_DIR", "ngspice": "CW_NGSPICE",
       "qucsator": "CW_QUCSATOR", "kicad_cli": "CW_KICADCLI"}


def _local() -> dict:
    if LOCAL.exists():
        return json.loads(LOCAL.read_text(encoding="utf-8"))
    return {}


def get(name: str) -> Path:
    if name not in DEFAULTS:
        raise KeyError(f"unknown tool {name!r}; known: {sorted(DEFAULTS)}")
    if os.environ.get(ENV[name]):
        return Path(os.environ[ENV[name]])
    loc = _local()
    if loc.get(name):
        return Path(loc[name])
    return DEFAULTS[name]


def report() -> dict:
    return {k: {"path": str(get(k)), "exists": get(k).exists()} for k in DEFAULTS}


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
