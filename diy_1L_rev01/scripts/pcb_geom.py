"""Dump board geometry (B.Cu incl. zone fill, F.SilkS, Edge.Cuts, drills, F.Cu item count) to geom.json.
Run with KiCad python:  python.exe pcb_geom.py <project_dir/project.kicad_pcb> [...]"""
import json
import sys
from pathlib import Path

import pcbnew

TO = pcbnew.ToMM
ERR = pcbnew.FromMM(0.01)


def polys(ps):
    out = []
    ps.Simplify()
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i)
        ring = [(TO(o.CPoint(j).x), TO(o.CPoint(j).y)) for j in range(o.PointCount())]
        holes = []
        for h in range(ps.HoleCount(i)):
            hh = ps.Hole(i, h)
            holes.append([(TO(hh.CPoint(j).x), TO(hh.CPoint(j).y)) for j in range(hh.PointCount())])
        out.append({"o": ring, "h": holes})
    return out


def add_item(ps, item, layer):
    try:
        if isinstance(item, (pcbnew.PCB_TEXT, pcbnew.PCB_FIELD)):
            if not item.IsVisible():
                return
            item.TransformTextToPolySet(ps, 0, ERR, pcbnew.ERROR_INSIDE)
        else:
            item.TransformShapeToPolygon(ps, layer, 0, ERR, pcbnew.ERROR_INSIDE)
    except Exception as e:  # noqa: BLE001
        print("skip", item.GetClass(), e)


def dump(pcb_path):
    b = pcbnew.LoadBoard(str(pcb_path))
    res = {}
    for name, layer in (("B.Cu", pcbnew.B_Cu), ("F.SilkS", pcbnew.F_SilkS), ("F.Cu", pcbnew.F_Cu)):
        ps = pcbnew.SHAPE_POLY_SET()
        n = 0
        for t in b.GetTracks():
            if t.GetLayer() == layer:
                add_item(ps, t, layer)
                n += 1
        for fp in b.GetFootprints():
            for p in fp.Pads():
                if p.IsOnLayer(layer):
                    add_item(ps, p, layer)
                    n += 1
            for g in fp.GraphicalItems():
                if g.GetLayer() == layer:
                    add_item(ps, g, layer)
                    n += 1
            for f in (fp.Reference(),):
                if f.GetLayer() == layer:
                    add_item(ps, f, layer)
        for d in b.GetDrawings():
            if d.GetLayer() == layer:
                add_item(ps, d, layer)
                n += 1
        for z in b.Zones():
            if z.IsOnLayer(layer):
                fill = z.GetFilledPolysList(layer)
                ps.BooleanAdd(fill)
                n += 1
        res[name] = polys(ps)
        res[name + "_count"] = n
    bb = b.GetBoardEdgesBoundingBox()
    res["edge"] = [TO(bb.GetLeft()), TO(bb.GetTop()), TO(bb.GetRight()), TO(bb.GetBottom())]
    drills = []
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetDrillSize().x > 0:
                q = p.GetPosition()
                drills.append((TO(q.x), TO(q.y), TO(p.GetDrillSize().x)))
    res["drills"] = drills
    res["vias"] = sum(1 for t in b.GetTracks() if t.GetClass() == "PCB_VIA")
    # light-weight copy of the fab outlines for the placement guide
    fab = pcbnew.SHAPE_POLY_SET()
    for fp in b.GetFootprints():
        for g in fp.GraphicalItems():
            if g.GetLayer() == pcbnew.F_Fab and isinstance(g, pcbnew.PCB_SHAPE):
                add_item(fab, g, pcbnew.F_Fab)
    res["F.Fab"] = polys(fab)
    res["parts"] = [{"ref": fp.GetReference(), "value": fp.GetValue(),
                     "x": TO(fp.GetPosition().x), "y": TO(fp.GetPosition().y)} for fp in b.GetFootprints()]
    out = Path(pcb_path).with_name("geom.json")
    out.write_text(json.dumps(res))
    print(out, {k: res[k] for k in res if k.endswith("_count")}, "vias", res["vias"], "drills", len(drills))


if __name__ == "__main__":
    for a in sys.argv[1:]:
        dump(a)
