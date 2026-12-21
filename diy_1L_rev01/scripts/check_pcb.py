"""Run KiCad DRC (+schematic parity) on a module board and summarise; also count F.Cu items / vias."""
import json
import sys
import build_sch
from common import ROOT


def check(project, show=25):
    p = ROOT / project
    r = build_sch.cli("pcb", "drc", "--schematic-parity", "--severity-all", "--format", "json",
                      "-o", p / "drc.json", p / f"{project}.kicad_pcb")
    d = json.loads((p / "drc.json").read_text(encoding="utf-8"))
    out = {"errors": 0, "warnings": 0}
    for v in d.get("violations", []):
        out["errors" if v["severity"] == "error" else "warnings"] += 1
    out["unconnected"] = len(d.get("unconnected_items", []))
    out["parity"] = len(d.get("schematic_parity", []))
    print(project, out)
    for k in ("violations", "unconnected_items", "schematic_parity"):
        for x in d.get(k, [])[:show]:
            print("  ", x["severity"], x["type"], x["description"][:90], [
                (i.get("description", "")[:60], i.get("pos")) for i in x.get("items", [])][:2])
    return out


if __name__ == "__main__":
    for prj in sys.argv[1:]:
        check(prj)
