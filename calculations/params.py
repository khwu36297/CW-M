"""Loader for calculations/design_parameters.json (single source of truth).

Every parameter in the JSON is stored as {"value": ..., "status": ..., "source": ...}.
`P(section, key)` returns the bare value; `meta(section, key)` returns the full record.
"""
from __future__ import annotations

import json
from pathlib import Path

PARAM_FILE = Path(__file__).with_name("design_parameters.json")
OUTPUT_DIR = Path(__file__).with_name("output")

with PARAM_FILE.open(encoding="utf-8") as _f:
    _DATA = json.load(_f)


def meta(section: str, key: str) -> dict:
    try:
        return _DATA[section][key]
    except KeyError as exc:  # pragma: no cover - configuration error
        raise KeyError(f"design_parameters.json has no {section}.{key}") from exc


def P(section: str, key: str):
    return meta(section, key)["value"]


def revision() -> str:
    return _DATA.get("_revision", "unknown")


def ensure_output_dir() -> Path:
    OUTPUT_DIR.mkdir(exist_ok=True)
    return OUTPUT_DIR
