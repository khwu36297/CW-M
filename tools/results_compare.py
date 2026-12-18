"""Compare a regenerated result file with the committed one (ECR-024 regression hygiene).

Rules (first match wins, by path glob). Every rule is stated here so a PASS is reproducible:

  * text normalisation for every text file: the sandbox root path is replaced by the repository root path (both
    slash styles, JSON-escaped too), CRLF -> LF.
  * *.json  -> parsed; numbers equal within  |a-b| <= ABS + REL*max(|a|,|b|)  (REL 1e-6, ABS 1e-12 by default; per-
               file overrides in TOL); keys in VOLATILE_KEYS (run times, wall clock) are not compared; the structure
               (keys, list lengths, strings, booleans) must be identical.
  * *.csv   -> cell by cell; numeric cells with the same tolerance, other cells identical.
  * *.log / *.txt (simulator stdout logs) -> lines matching VOLATILE_LINES (timings, dates, host/pid) dropped, then
               numbers compared with the JSON tolerance and the rest identical.
  * *.png / *.pdf -> not compared (plots/renderings of the compared JSON; matplotlib output is not byte-stable).
  * everything else (*.cir netlists, *.md reports, *.h, *.s2p ...) -> byte-identical after normalisation.
"""
from __future__ import annotations

import fnmatch
import json
import math
import re

REL, ABS = 1e-6, 1e-12
# Per-file numeric tolerance overrides (path glob -> (rel, abs)). Monte Carlo / ngspice transients are deterministic
# (fixed seeds, fixed steps), so none is needed so far; add a row WITH A REASON if a solver proves otherwise.
TOL: dict[str, tuple[float, float]] = {}
VOLATILE_KEYS = re.compile(r"(^|_)(run_s|run_time_s|run_utc|elapsed\w*|wall\w*|runtime\w*|timestamp\w*|seconds_taken|duration_s)$")
VOLATILE_LINES = re.compile(r"(elapsed|cpu time|total .*time|time used|date|doAnalyses|pid|"
                            r"Note: .*timestep|Load time|Reference value|Total DRAM|memory|Circuit:|"
                            r"Simulation executed|Using SPARSE|Warning: .*SPICE_ASCIIRAWFILE)", re.I)
NOT_COMPARED = ("*.png", "*.pdf", "*.svg")
_NUM = re.compile(r"[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?")


def _tol(path: str) -> tuple[float, float]:
    for g, t in TOL.items():
        if fnmatch.fnmatch(path, g):
            return t
    return REL, ABS


def _close(a: float, b: float, rel: float, ab: float) -> bool:
    if math.isnan(a) and math.isnan(b):
        return True
    if math.isinf(a) or math.isinf(b):
        return a == b
    return abs(a - b) <= ab + rel * max(abs(a), abs(b))


def normalise(text: str, sandbox: str, root: str) -> str:
    text = text.replace("\r\n", "\n")
    for s, r in ((sandbox, root), (sandbox.replace("/", "\\"), root.replace("/", "\\")),
                 (sandbox.replace("/", "\\\\"), root.replace("/", "\\\\"))):
        text = text.replace(s, r)
    return text


def _cmp_json(a, b, rel, ab, where="$"):
    if isinstance(a, dict) and isinstance(b, dict):
        ka = {k for k in a if not VOLATILE_KEYS.search(k)}
        kb = {k for k in b if not VOLATILE_KEYS.search(k)}
        if ka != kb:
            return f"{where}: keys differ {sorted(ka ^ kb)[:5]}"
        for k in sorted(ka):
            e = _cmp_json(a[k], b[k], rel, ab, f"{where}.{k}")
            if e:
                return e
        return None
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return f"{where}: length {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            e = _cmp_json(x, y, rel, ab, f"{where}[{i}]")
            if e:
                return e
        return None
    if isinstance(a, bool) or isinstance(b, bool):
        return None if a == b else f"{where}: {a!r} != {b!r}"
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return None if _close(float(a), float(b), rel, ab) else f"{where}: {a!r} != {b!r}"
    return None if a == b else f"{where}: {str(a)[:60]!r} != {str(b)[:60]!r}"


def _cmp_tokens(la: str, lb: str, rel, ab) -> bool:
    na, nb = _NUM.findall(la), _NUM.findall(lb)
    if _NUM.sub("#", la) != _NUM.sub("#", lb) or len(na) != len(nb):
        return False
    return all(_close(float(x), float(y), rel, ab) for x, y in zip(na, nb))


def compare(path: str, new: bytes | None, old: bytes | None, sandbox: str, root: str) -> tuple[str, str]:
    """Return (verdict, detail); verdict in SAME / WITHIN_TOL / NOT_COMPARED / DIFFERENT / NEW / DELETED."""
    if any(fnmatch.fnmatch(path, g) for g in NOT_COMPARED):
        return "NOT_COMPARED", "plot/rendering (rule NOT_COMPARED)"
    if old is None:
        return "NEW", "file created by the run (not in the working tree)"
    if new is None:
        return "DELETED", "file removed by the run"
    if new == old:
        return "SAME", ""
    try:
        ta, tb = normalise(new.decode("utf-8"), sandbox, root), normalise(old.decode("utf-8"), sandbox, root)
    except UnicodeDecodeError:
        return "DIFFERENT", "binary, bytes differ"
    if ta == tb:
        return "SAME", "after path/EOL normalisation"
    rel, ab = _tol(path)
    if path.endswith(".json"):
        try:
            e = _cmp_json(json.loads(ta), json.loads(tb), rel, ab)
        except json.JSONDecodeError as exc:
            return "DIFFERENT", f"JSON parse error {exc}"
        return ("WITHIN_TOL", f"rel {rel:g} abs {ab:g}, volatile keys ignored") if e is None else ("DIFFERENT", e)
    if path.endswith((".log", ".txt", ".csv")):
        la = [l for l in ta.split("\n") if not VOLATILE_LINES.search(l)]
        lb = [l for l in tb.split("\n") if not VOLATILE_LINES.search(l)]
        if len(la) != len(lb):
            return "DIFFERENT", f"{len(la)} vs {len(lb)} non-volatile lines"
        for i, (x, y) in enumerate(zip(la, lb)):
            if x != y and not _cmp_tokens(x, y, rel, ab):
                return "DIFFERENT", f"line {i + 1}: {x[:70]!r} != {y[:70]!r}"
        return "WITHIN_TOL", f"volatile lines dropped, numbers rel {rel:g}"
    return "DIFFERENT", "byte-identical rule (text differs after normalisation)"


OK_VERDICTS = {"SAME", "WITHIN_TOL", "NOT_COMPARED"}
