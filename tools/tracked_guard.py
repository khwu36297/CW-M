"""Test hygiene guard (ECR-019): tests may write only to temp or git-ignored directories.

snapshot() records every path that `git status` reports (modified tracked files and untracked, not ignored, files)
with a SHA-256 of its content. changed(before, after) lists the paths whose state differs, i.e. tracked files that
were modified and non-ignored files that were created or changed between the two snapshots. Edits that already
existed before the first snapshot are not reported unless their content changes again.

Used by:
  * conftest.py (repo root)        - pytest fails the session if a test touched the tree
  * tools/precommit_check.py       - the pytest step is wrapped in a before/after comparison
"""
from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Never part of the project (owner rule: never commit it); ignored by the guard as well.
EXCLUDE = {"KiCad 10.0.lnk"}


def _hash(p: Path) -> str:
    try:
        return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "<dir>"
    except OSError:
        return "<unreadable>"


def snapshot(root: Path = ROOT) -> dict[str, str]:
    r = subprocess.run(["git", "status", "--porcelain=v1", "-z", "--untracked-files=all"], cwd=root,
                       capture_output=True, check=True)
    out: dict[str, str] = {}
    entries = r.stdout.decode("utf-8", "replace").split("\0")
    i = 0
    while i < len(entries):
        e = entries[i]
        i += 1
        if len(e) < 4:
            continue
        status, path = e[:2], e[3:]
        if status[0] in "RC":          # rename/copy: the next entry is the source path
            i += 1
        if path in EXCLUDE:
            continue
        p = root / path
        out[path] = f"{status}:{_hash(p) if p.exists() else '<deleted>'}"
    return out


def changed(before: dict[str, str], after: dict[str, str]) -> list[str]:
    return sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
