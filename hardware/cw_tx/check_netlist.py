"""Compare the KiCad-exported netlist (kicadsexpr) with netlist_spec.py.

Usage:  py hardware/cw_tx/check_netlist.py [review/cw_tx.net]
Exit code 0 = netlist equals the spec (every spec net present with exactly its pins, no extra
connections, no-connect pins unconnected, component set/value/footprint identical).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import netlist_spec as spec  # noqa: E402
from kicad_sexpr import find, find_all, parse  # noqa: E402


def load(path: Path):
    root = parse(path.read_text(encoding="utf-8"))[0]
    comps = {}
    for c in find_all(find(root, "components"), "comp"):
        ref = find(c, "ref")[1]
        fields = {find(f, "name")[1]: (f[2] if len(f) > 2 else "") for f in find_all(find(c, "fields") or [], "field")}
        props = {str(find(x, "name")[1]) for x in find_all(c, "property")}
        comps[ref] = {"value": find(c, "value")[1],
                      "footprint": (find(c, "footprint") or [None, ""])[1], "fields": fields,
                      "dnp": "dnp" in props}
    nets = {}
    for n in find_all(find(root, "nets"), "net"):
        name = find(n, "name")[1]
        nodes = [f"{find(x, 'ref')[1]}.{find(x, 'pin')[1]}" for x in find_all(n, "node")]
        nets[name] = sorted(x for x in nodes if not x.startswith("#"))
    return comps, nets


def compare(net_path: Path) -> dict:
    comps, nets = load(net_path)
    errors = []
    spec_nets = {k: sorted(v) for k, v in spec.NETS.items()}
    real = {k.lstrip("/"): v for k, v in nets.items() if not k.startswith("unconnected-")}
    unconnected = {k: v for k, v in nets.items() if k.startswith("unconnected-")}
    for name, nodes in spec_nets.items():
        if name not in real:
            errors.append(f"spec net {name} missing in netlist")
        elif real[name] != nodes:
            errors.append(f"net {name}: netlist {real[name]} != spec {nodes}")
    for name in real:
        if name not in spec_nets and real[name]:
            errors.append(f"extra net in netlist: {name} {real[name]}")
    nc_found = sorted(x for v in unconnected.values() for x in v)
    for v in unconnected.values():
        if len(v) != 1:
            errors.append(f"unconnected net with {len(v)} pins: {v}")
    if nc_found != sorted(spec.NO_CONNECT):
        errors.append(f"no-connect pins differ: netlist-only {sorted(set(nc_found) - set(spec.NO_CONNECT))}, "
                      f"spec-only {sorted(set(spec.NO_CONNECT) - set(nc_found))}")
    parts = {r for r in comps if not r.startswith("#")}
    if parts != set(spec.PARTS):
        errors.append(f"component sets differ: netlist-only {sorted(parts - set(spec.PARTS))}, "
                      f"spec-only {sorted(set(spec.PARTS) - parts)}")
    dnp_net = sorted(r for r in parts if comps[r]["dnp"])
    dnp_spec = sorted(r for r, p in spec.PARTS.items() if p.get("dnp"))
    if dnp_net != dnp_spec:
        errors.append(f"DNP sets differ: netlist {dnp_net} != spec {dnp_spec}")
    for ref in parts & set(spec.PARTS):
        p = spec.PARTS[ref]
        if comps[ref]["value"] != p["value"]:
            errors.append(f"{ref} value {comps[ref]['value']!r} != {p['value']!r}")
        if comps[ref]["footprint"] != p["footprint"]:
            errors.append(f"{ref} footprint {comps[ref]['footprint']!r} != {p['footprint']!r}")
        for k in ("MPN", "ES_PN", "Status"):
            if comps[ref]["fields"].get(k, "") != str(p[k]):
                errors.append(f"{ref} field {k} {comps[ref]['fields'].get(k)!r} != {p[k]!r}")
    return {"netlist": str(net_path), "spec_nets": len(spec_nets), "netlist_nets": len(real),
            "components": len(parts), "spec_components": len(spec.PARTS),
            "nodes": sum(len(v) for v in spec_nets.values()), "no_connect_pins": len(nc_found),
            "dnp": dnp_net,
            "errors": errors, "result": "PASS" if not errors else "FAIL"}


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    path = Path(argv[0]) if argv else HERE / "review" / "cw_tx.net"
    res = compare(path)
    (HERE / "review" / "netlist_check.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "errors"}, indent=1))
    for e in res["errors"][:50]:
        print("ERROR:", e)
    return 0 if res["result"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
