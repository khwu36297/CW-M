"""Write a module schematic, run KiCad ERC + netlist export, compare with the intended wiring."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import kisch
from common import KICAD_CLI, ROOT
from kicad_sexpr import parse, find, find_all

TMPCFG = Path(tempfile.gettempdir()) / "cwdiy_kicad_cfg"


def kenv():
    """Windows KiCad 10 rule: APPDATA + KICAD_CONFIG_HOME -> writable temp dir (no Access-denied popup)."""
    TMPCFG.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env["APPDATA"] = str(TMPCFG)
    env["KICAD_CONFIG_HOME"] = str(TMPCFG / "kicad")
    return env


def cli(*args, cwd=None):
    r = subprocess.run([str(KICAD_CLI), *map(str, args)], capture_output=True, text=True, env=kenv(),
                       cwd=cwd, timeout=600)
    return r


def read_netlist(path: Path):
    tree = parse(path.read_text(encoding="utf-8"))[0]
    nets = {}
    for n in find_all(find(tree, "nets"), "net"):
        name = find(n, "name")[1]
        nodes = {f"{find(x, 'ref')[1]}.{find(x, 'pin')[1]}" for x in find_all(n, "node")}
        nets[name] = nodes
    comps = {}
    for c in find_all(find(tree, "components"), "comp"):
        comps[find(c, "ref")[1]] = {"value": find(c, "value")[1],
                                    "footprint": (find(c, "footprint") or [None, ""])[1]}
    return nets, comps


def compare(intended: dict, exported: dict):
    want = {frozenset(v) for k, v in intended.items() if not k.startswith("__NC_") and len(v) > 0}
    got = {frozenset(v) for v in exported.values()}
    # single-pin nets: intended NC pins appear as unconnected-(...) nets in the export
    want1 = {w for w in want if len(w) > 1}
    got1 = {g for g in got if len(g) > 1}
    missing = want1 - got1
    extra = got1 - want1
    return missing, extra


def run_one(build_fn, outroot: Path | None = None):
    s, custom = build_fn()
    out = (outroot or ROOT) / s.project
    s.write(out, kisch.custom_lib_text(custom))
    sch = out / f"{s.project}.kicad_sch"
    rep = {}
    r = cli("sch", "erc", "--format", "json", "--severity-all", "-o", out / "erc.json", sch)
    erc = json.loads((out / "erc.json").read_text(encoding="utf-8"))
    viol = [v for sh in erc.get("sheets", []) for v in sh.get("violations", [])]
    rep["erc_errors"] = sum(1 for v in viol if v["severity"] == "error")
    rep["erc_warnings"] = sum(1 for v in viol if v["severity"] == "warning")
    rep["erc_list"] = [f'{v["severity"]}: {v["type"]}: {v["description"]} @ ' +
                       "; ".join(i.get("description", "") for i in v.get("items", [])) for v in viol]
    r = cli("sch", "export", "netlist", "--format", "kicadsexpr", "-o", out / f"{s.project}.net", sch)
    nets, comps = read_netlist(out / f"{s.project}.net")
    missing, extra = compare(s.nets, nets)
    rep["netlist_missing"] = [sorted(m) for m in missing]
    rep["netlist_extra"] = [sorted(e) for e in extra]
    rep["components"] = len(comps)
    rep["nets"] = len([n for n in nets.values() if len(n) > 1])
    (out / "check_schematic.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    ok = rep["erc_errors"] == 0 and rep["erc_warnings"] == 0 and not missing and not extra
    print(f"{s.project}: ERC {rep['erc_errors']} err / {rep['erc_warnings']} warn; "
          f"netlist missing {len(missing)} extra {len(extra)}; {rep['components']} parts, {rep['nets']} nets "
          f"-> {'PASS' if ok else 'FAIL'}")
    if not ok:
        for l in rep["erc_list"][:40]:
            print("  ", l)
        for m in rep["netlist_missing"][:20]:
            print("   missing:", m)
        for e in rep["netlist_extra"][:20]:
            print("   extra:  ", e)
    return ok, s


if __name__ == "__main__":
    import importlib
    for m in sys.argv[1:]:
        run_one(importlib.import_module(m).build)
