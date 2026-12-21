"""Single-layer (B.Cu only) THT PCB builder on KiCad 10 pcbnew (run with KiCad's python.exe).

House rules (DIY_1L_PCB_PROMPT_TEMPLATE §1.3):
  * copper only on B.Cu (pads restricted to B.Cu), F.Cu empty, 0 vias
  * tracks: RF 1.00 mm, power 1.00 mm, signal 0.75 mm; clearance >= 0.4 mm; GND = B.Cu pour
  * pads 2.15-2.50 mm round, 1.60 x 2.30 mm oval on 2.54 mm rows; drills per part class
  * tracks are orthogonal with 45 deg chamfers only (checked by check_angles())
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pcbnew

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from kicad_sexpr import parse, find, find_all  # noqa: E402

ROOT = HERE.parent
FPDIR = Path(r"C:\Users\ACER\AppData\Local\Programs\KiCad\10.0\share\kicad\footprints")
LOCAL = ROOT / "lib" / "cwdiy.pretty"
MM = pcbnew.FromMM

W_RF, W_PWR, W_SIG = 1.0, 1.0, 0.75

# drill by footprint name fragment (first match wins)
DRILL = [("MountingHole", 3.2), ("TerminalBlock", 1.3), ("RaspberryPi_Pico", 1.0), ("PinHeader", 1.0),
         ("DIP-", 1.0), ("Potentiometer", 1.0), ("TO-220", 1.1), ("AirCoil", 1.1), ("L_Axial", 1.1),
         ("D_DO-41", 1.1), ("D_DO-35", 0.9), ("SW_PUSH", 1.1), ("Fuse", 1.0), ("TestPoint", 1.0),
         ("TO-39", 0.9), ("TO-92", 0.85), ("Crystal", 0.9), ("LED", 0.9), ("CP_Radial", 0.9),
         ("C_Disc", 0.85), ("R_Axial", 0.9)]


def mm(v):
    return pcbnew.ToMM(v)


_IO = None


_FP_CACHE = {}


def load_fp(path, name):
    """Load once per library footprint, then Duplicate(); retry when SWIG hands back a bare pointer."""
    global _IO
    key = (path, name)
    if key not in _FP_CACHE:
        for _ in range(6):
            if _IO is None:
                _IO = pcbnew.PCB_IO_KICAD_SEXPR()
            fp = _IO.FootprintLoad(path, name)
            if hasattr(fp, "SetReference"):
                _FP_CACHE[key] = fp
                break
            _IO = None
        else:
            raise RuntimeError(f"cannot load {name}")
    for _ in range(6):
        d = pcbnew.Cast_to_FOOTPRINT(_FP_CACHE[key].Duplicate(False)) if hasattr(pcbnew, "Cast_to_FOOTPRINT") \
            else _FP_CACHE[key].Duplicate(False)
        if hasattr(d, "SetReference"):
            return d
    return pcbnew.FOOTPRINT(_FP_CACHE[key])


class Board:
    def __init__(self, project: str, w: float, h: float, ox=100.0, oy=100.0, title=""):
        self.project, self.w, self.h, self.ox, self.oy = project, w, h, ox, oy
        self.dir = ROOT / project
        self.b = pcbnew.BOARD()
        self.b.SetCopperLayerCount(2)
        self.fps = {}
        self.title = title
        self._load_netlist()
        ds = self.b.GetDesignSettings()
        ds.m_TrackMinWidth = MM(0.5)
        ds.m_MinClearance = MM(0.3)
        ds.m_CopperEdgeClearance = MM(0.4)
        ds.m_MinThroughDrill = MM(0.8)
        ds.m_HoleToHoleMin = MM(0.5)
        ds.m_HoleClearance = MM(0.3)
        ds.m_SilkClearance = MM(0.0)
        self.tracks = []          # (net, [(x,y)...], width) for the angle check
        self.notes = []

    # ------------------------------------------------------------- netlist
    def _load_netlist(self):
        tree = parse((self.dir / f"{self.project}.net").read_text(encoding="utf-8"))[0]
        self.comps = {}
        for c in find_all(find(tree, "components"), "comp"):
            ref = find(c, "ref")[1]
            props = {}
            for p in find_all(c, "property"):
                v = find(p, "value")
                props[find(p, "name")[1]] = v[1] if v else ""
            ts = find(c, "tstamps")
            fields = {}
            fl = find(c, "fields")
            if fl:
                for f in find_all(fl, "field"):
                    fields[find(f, "name")[1]] = f[2] if len(f) > 2 else ""
            self.comps[ref] = {"value": find(c, "value")[1], "footprint": find(c, "footprint")[1],
                               "uuid": ts[1] if ts else "", "props": props, "fields": fields}
        self.pin_net = {}
        self.netinfo = {}
        for n in find_all(find(tree, "nets"), "net"):
            name = find(n, "name")[1]
            ni = pcbnew.NETINFO_ITEM(self.b, name)
            self.b.Add(ni)
            self.netinfo[name] = ni
            for x in find_all(n, "node"):
                self.pin_net[(find(x, "ref")[1], find(x, "pin")[1])] = name

    def net(self, name):
        return self.netinfo[name]

    # ------------------------------------------------------------- placement
    def place(self, ref, x, y, rot=0.0, back=False):
        c = self.comps[ref]
        lib, name = c["footprint"].split(":")
        path = LOCAL if lib == "cwdiy" else FPDIR / f"{lib}.pretty"
        fp = load_fp(str(path), name)
        if fp is None:
            raise RuntimeError(f"footprint {c['footprint']} not found")
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        fp.SetPath(pcbnew.KIID_PATH("/" + c["uuid"]))
        self.b.Add(fp)
        for k, v in c["fields"].items():
            if k in ("Footprint", "Reference", "Value"):
                continue
            fp.SetField(k, v)
        fp.SetExcludedFromBOM("exclude_from_bom" in c["props"])
        self._fix_pads(fp, name)
        fp.SetPosition(pcbnew.VECTOR2I(MM(self.ox + x), MM(self.oy + y)))
        if back:
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(rot)
        for z in list(fp.Zones()):
            # Pico keep-out (protects its own bottom test pads): our copper is on the far side
            z.SetDoNotAllowTracks(False)
            z.SetDoNotAllowVias(False)
            z.SetDoNotAllowPads(False)
            z.SetDoNotAllowZoneFills(False)
            z.SetDoNotAllowFootprints(False)
            ls0 = pcbnew.LSET()
            ls0.AddLayer(pcbnew.B_Cu)
            z.SetLayerSet(ls0)
        for p in fp.Pads():
            key = (ref, p.GetNumber())
            if key in self.pin_net:
                p.SetNet(self.net(self.pin_net[key]))
                if self.pin_net[key].startswith("unconnected-"):
                    # unused pin: drilled hole only (no copper, no mask) -> F.Cu stays empty
                    p.SetUnconnectedLayerMode(pcbnew.UNCONNECTED_LAYER_MODE_REMOVE_ALL)
                    lsu = pcbnew.LSET()
                    lsu.AddLayer(pcbnew.B_Cu)
                    p.SetLayerSet(lsu)
            elif p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                # unused pin (e.g. spare Pico GPIO): plain drilled hole, no copper on any layer
                # and no mask opening, so F.Cu stays empty and the pour keeps hole clearance
                p.SetUnconnectedLayerMode(pcbnew.UNCONNECTED_LAYER_MODE_REMOVE_ALL)
                ls = pcbnew.LSET()
                ls.AddLayer(pcbnew.B_Cu)
                p.SetLayerSet(ls)
        self._clean_silk(fp)
        if "MountingHole" in name:
            try:
                fp.Reference().SetVisible(False)
            except AttributeError:
                pass
        for t in (fp.Reference(), fp.Value()):
            try:
                t.SetTextSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0)))
                t.SetTextThickness(MM(0.15))
            except AttributeError:
                pass
        try:
            fp.Value().SetLayer(pcbnew.B_Fab if back else pcbnew.F_Fab)
        except AttributeError:
            pass
        self.fps[ref] = fp
        return fp

    def _fix_pads(self, fp, name):
        drill = next((d for k, d in DRILL if k in name), None)
        pads = list(fp.Pads())
        th = [p for p in pads if p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)]
        for p in th:
            pos = p.GetFPRelativePosition()
            others = [q.GetFPRelativePosition() for q in th if q is not p and
                      q.GetFPRelativePosition() != pos]
            pitch, vec = 99.0, (1, 0)
            for o in others:
                d = math.hypot(mm(o.x - pos.x), mm(o.y - pos.y))
                if d < pitch:
                    pitch, vec = d, (mm(o.x - pos.x), mm(o.y - pos.y))
            ls = pcbnew.LSET()
            ls.AddLayer(pcbnew.B_Cu)
            ls.AddLayer(pcbnew.B_Mask)
            if "MountingHole" in name:
                p.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
                p.SetSize(pcbnew.VECTOR2I(MM(5.0), MM(5.0)))
                p.SetDrillSize(pcbnew.VECTOR2I(MM(3.2), MM(3.2)))
                p.SetLayerSet(ls)
                p.SetUnconnectedLayerMode(pcbnew.UNCONNECTED_LAYER_MODE_REMOVE_ALL)
                continue
            if drill:
                p.SetDrillShape(pcbnew.PAD_DRILL_SHAPE_CIRCLE)
                p.SetDrillSize(pcbnew.VECTOR2I(MM(drill), MM(drill)))
            p.SetOrientationDegrees(0)
            if "TerminalBlock" in name:
                p.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
                p.SetSize(pcbnew.VECTOR2I(MM(2.5), MM(2.5)))
            elif pitch >= 4.4:
                p.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
                d = min(2.3, pitch - 1.0)
                p.SetSize(pcbnew.VECTOR2I(MM(d), MM(d)))
            elif pitch >= 3.3:
                p.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
                p.SetSize(pcbnew.VECTOR2I(MM(2.15), MM(2.15)))
            else:
                wnar = 1.6 if pitch >= 2.4 else 1.45
                along_x = abs(vec[0]) >= abs(vec[1])
                p.SetShape(pcbnew.PAD_SHAPE_OVAL)
                p.SetSize(pcbnew.VECTOR2I(MM(wnar), MM(2.3)) if along_x else pcbnew.VECTOR2I(MM(2.3), MM(wnar)))
            p.SetLayerSet(ls)
            # single-sided: drop PTH copper on every layer where the pad has no connection (F.Cu)
            p.SetUnconnectedLayerMode(pcbnew.UNCONNECTED_LAYER_MODE_REMOVE_ALL)

    def _clean_silk(self, fp):
        pads = [(mm(p.GetPosition().x), mm(p.GetPosition().y), mm(max(p.GetSize().x, p.GetSize().y)) / 2)
                for p in fp.Pads()]
        kill = []
        for g in fp.GraphicalItems():
            if g.GetLayer() != pcbnew.F_SilkS or not isinstance(g, pcbnew.PCB_SHAPE):
                continue
            bb = g.GetBoundingBox()
            x0, y0, x1, y1 = mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())
            for (px, py, r) in pads:
                rr = r + 0.3
                if x0 - rr <= px <= x1 + rr and y0 - rr <= py <= y1 + rr:
                    if g.GetShape() == pcbnew.SHAPE_T_SEGMENT:
                        if seg_dist(px, py, mm(g.GetStart().x), mm(g.GetStart().y),
                                    mm(g.GetEnd().x), mm(g.GetEnd().y)) < rr:
                            kill.append(g)
                            break
                    elif g.GetShape() in (pcbnew.SHAPE_T_CIRCLE,):
                        c = g.GetCenter()
                        rad = mm(g.GetRadius())
                        if abs(math.hypot(px - mm(c.x), py - mm(c.y)) - rad) < rr:
                            kill.append(g)
                            break
                    else:
                        kill.append(g)
                        break
        for g in kill:          # move instead of Remove(): deleting while SWIG holds refs corrupts memory
            g.SetLayer(pcbnew.User_9)

    # ------------------------------------------------------------- geometry
    def P(self, spec):
        """'R1.2' -> absolute pad centre (board-relative mm); tuples pass through."""
        if isinstance(spec, tuple):
            return spec
        ref, num = spec.rsplit(".", 1)
        for p in self.fps[ref].Pads():
            if p.GetNumber() == num:
                q = p.GetPosition()
                return (round(mm(q.x) - self.ox, 4), round(mm(q.y) - self.oy, 4))
        raise KeyError(spec)

    def net_of(self, spec):
        ref, num = spec.rsplit(".", 1)
        return self.pin_net[(ref, num)]

    def track(self, pts, width=W_SIG, net=None):
        pts = [self.P(p) for p in pts]
        if net is None:
            for p in pts:
                pass
        ni = self.net(net)
        for a, b in zip(pts, pts[1:]):
            if a == b:
                continue
            t = pcbnew.PCB_TRACK(self.b)
            t.SetStart(pcbnew.VECTOR2I(MM(self.ox + a[0]), MM(self.oy + a[1])))
            t.SetEnd(pcbnew.VECTOR2I(MM(self.ox + b[0]), MM(self.oy + b[1])))
            t.SetWidth(MM(width))
            t.SetLayer(pcbnew.B_Cu)
            t.SetNet(ni)
            self.b.Add(t)
        self.tracks.append((net, pts, width))

    def r(self, *specs, w=W_SIG, mode="hv"):
        """Route pad->pad(->pad...) with an orthogonal path and 45 deg chamfered corner.
        Intermediate tuples are fixed waypoints. Net taken from the first pad spec."""
        net = next(self.net_of(s) for s in specs if isinstance(s, str))
        pts = [self.P(s) for s in specs]
        out = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            out += chamfer_path(a, b, mode)[1:]
        self.track(out, w, net)

    # ------------------------------------------------------------- board
    def outline(self):
        x0, y0, x1, y1 = self.ox, self.oy, self.ox + self.w, self.oy + self.h
        for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            s = pcbnew.PCB_SHAPE(self.b)
            s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(pcbnew.VECTOR2I(MM(a[0]), MM(a[1])))
            s.SetEnd(pcbnew.VECTOR2I(MM(b[0]), MM(b[1])))
            s.SetLayer(pcbnew.Edge_Cuts)
            s.SetWidth(MM(0.1))
            self.b.Add(s)

    def gnd_zone(self, clearance=0.5):
        z = pcbnew.ZONE(self.b)
        z.SetLayer(pcbnew.B_Cu)
        z.SetNet(self.net("GND"))
        ol = z.Outline()
        ol.NewOutline()
        e = 0.3
        for (x, y) in ((e, e), (self.w - e, e), (self.w - e, self.h - e), (e, self.h - e)):
            ol.Append(MM(self.ox + x), MM(self.oy + y))
        z.SetLocalClearance(MM(clearance))
        z.SetMinThickness(MM(0.45))
        z.SetThermalReliefGap(MM(0.5))
        z.SetThermalReliefSpokeWidth(MM(0.8))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        z.SetZoneName("GND_POUR")
        self.b.Add(z)
        self.zone = z
        return z

    def rule_area(self, name, x0, y0, x1, y1):
        z = pcbnew.ZONE(self.b)
        z.SetIsRuleArea(True)
        z.SetLayer(pcbnew.B_Cu)
        z.SetDoNotAllowTracks(False)
        z.SetDoNotAllowVias(False)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowZoneFills(False)
        z.SetDoNotAllowFootprints(False)
        z.SetZoneName(name)
        ol = z.Outline()
        ol.NewOutline()
        for (x, y) in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            ol.Append(MM(self.ox + x), MM(self.oy + y))
        self.b.Add(z)

    def full_connect(self, *refs):
        for r in refs:
            for p in self.fps[r].Pads():
                if p.GetNetname() == "GND":
                    p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)

    def text(self, s, x, y, size=1.2, layer=pcbnew.F_SilkS, rot=0.0, bold=False):
        t = pcbnew.PCB_TEXT(self.b)
        t.SetText(s)
        t.SetPosition(pcbnew.VECTOR2I(MM(self.ox + x), MM(self.oy + y)))
        t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
        t.SetTextThickness(MM(size * (0.2 if bold else 0.15)))
        t.SetTextAngleDegrees(rot)
        if layer == pcbnew.B_SilkS or layer == pcbnew.B_Cu:
            t.SetMirrored(True)
        self.b.Add(t)
        return t

    def ref_at(self, ref, x, y, rot=0.0):
        t = self.fps[ref].Reference()
        t.SetPosition(pcbnew.VECTOR2I(MM(self.ox + x), MM(self.oy + y)))
        t.SetTextAngleDegrees(rot)

    def fill(self):
        self.b.BuildConnectivity()
        f = pcbnew.ZONE_FILLER(self.b)
        f.Fill(self.b.Zones())
        self.b.BuildConnectivity()
        f.Fill(self.b.Zones())

    def clip_silk(self, margin=0.3):
        """Footprint silk that runs past the board edge (USB / SMA overhang) -> User.9."""
        x0, y0 = MM(self.ox + margin), MM(self.oy + margin)
        x1, y1 = MM(self.ox + self.w - margin), MM(self.oy + self.h - margin)
        for fp in self.fps.values():
            for g in fp.GraphicalItems():
                if g.GetLayer() == pcbnew.F_SilkS and isinstance(g, pcbnew.PCB_SHAPE):
                    bb = g.GetBoundingBox()
                    if bb.GetLeft() < x0 or bb.GetTop() < y0 or bb.GetRight() > x1 or bb.GetBottom() > y1:
                        g.SetLayer(pcbnew.User_9)

    def save(self):
        self.clip_silk()
        out = self.dir / f"{self.project}.kicad_pcb"
        self.fill()
        pcbnew.SaveBoard(str(out), self.b)
        write_rules(self.dir, self.project)
        json.dump({"tracks": [(n, p, w) for n, p, w in self.tracks]},
                  open(self.dir / "routes.json", "w"), indent=0)
        return out


def seg_dist(px, py, x0, y0, x1, y1):
    dx, dy = x1 - x0, y1 - y0
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - x0) * dx + (py - y0) * dy) / L))
    return math.hypot(px - (x0 + t * dx), py - (y0 + t * dy))


def chamfer_path(a, b, mode="hv"):
    """Orthogonal L path from a to b whose corner is replaced by a 45 deg segment.
    'hv': leave a horizontally; 'vh': vertically; 'd': straight/45 only."""
    (x0, y0), (x1, y1) = a, b
    dx, dy = x1 - x0, y1 - y0
    if abs(dx) < 1e-6 or abs(dy) < 1e-6 or abs(abs(dx) - abs(dy)) < 1e-6:
        return [a, b]
    sx, sy = (1 if dx > 0 else -1), (1 if dy > 0 else -1)
    c = min(abs(dx), abs(dy))
    if mode == "hv":
        # horizontal run, then 45 deg for |dy| (or the reverse when |dy| > |dx|)
        if abs(dx) >= abs(dy):
            m = (x1 - sx * c, y0)
            return [a, m, b]
        m = (x1, y0)
        return [a, (x1 - sx * min(c, 1.5), y0), (x1, y0 + sy * min(c, 1.5)), b] if c > 0 else [a, m, b]
    else:
        if abs(dy) >= abs(dx):
            m = (x0, y1 - sy * c)
            return [a, m, b]
        return [a, (x0, y1 - sy * min(c, 1.5)), (x0 + sx * min(c, 1.5), y1), b]


def check_angles(tracks):
    """Return list of problems: non 0/45/90 segments and acute (< 90 deg) corners (acid traps)."""
    bad = []
    for net, pts, w in tracks:
        for a, b in zip(pts, pts[1:]):
            ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 45
            if min(ang, 45 - ang) > 0.05:
                bad.append(f"{net}: off-45 segment {a}->{b}")
        for a, b, c in zip(pts, pts[1:], pts[2:]):
            v1 = (a[0] - b[0], a[1] - b[1])
            v2 = (c[0] - b[0], c[1] - b[1])
            n1, n2 = math.hypot(*v1), math.hypot(*v2)
            if n1 == 0 or n2 == 0:
                continue
            cosang = (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)
            if cosang > 0.01:   # interior angle < 90 deg
                bad.append(f"{net}: acute corner at {b}")
    return bad


def write_rules(d: Path, project: str):
    pro = d / f"{project}.kicad_pro"
    data = json.loads(pro.read_text(encoding="utf-8")) if pro.exists() else {}
    data.setdefault("board", {})["design_settings"] = {
        "defaults": {"board_outline_line_width": 0.1, "copper_line_width": 0.2,
                     "silk_line_width": 0.15, "silk_text_size_h": 1.0, "silk_text_size_v": 1.0,
                     "silk_text_thickness": 0.15},
        "rules": {"min_clearance": 0.3, "min_track_width": 0.5, "min_through_hole_diameter": 0.8,
                  "min_hole_to_hole": 0.5, "min_hole_clearance": 0.3, "min_copper_edge_clearance": 0.4,
                  "min_silk_clearance": 0.0, "min_via_diameter": 0.5, "min_via_annular_width": 0.1,
                  "min_connection": 0.0, "min_text_height": 0.8, "min_text_thickness": 0.12,
                  "solder_mask_to_copper_clearance": 0.0},
        "rule_severities": {"silk_overlap": "warning", "silk_over_copper": "warning",
                            "silk_edge_clearance": "warning", "lib_footprint_mismatch": "ignore",
                            "lib_footprint_issues": "ignore", "padstack": "warning"},
    }
    data.setdefault("net_settings", {})["classes"] = [{
        "name": "Default", "clearance": 0.4, "track_width": 0.75, "via_diameter": 0.8, "via_drill": 0.4,
        "diff_pair_width": 0.2, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25,
        "microvia_diameter": 0.3, "microvia_drill": 0.1, "wire_width": 6, "bus_width": 12,
        "line_style": 0, "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)",
        "priority": 2147483647}]
    data["net_settings"].setdefault("meta", {"version": 4})
    pro.write_text(json.dumps(data, indent=2), encoding="utf-8")
    (d / f"{project}.kicad_dru").write_text(
        "(version 1)\n"
        "(rule \"edge-launch SMA may touch the board edge\"\n"
        "  (constraint edge_clearance (min 0mm))\n"
        "  (condition \"A.Library_Link == 'cwdiy:SMA_EdgeLaunch_1.6mm_BCu' || "
        "A.memberOfFootprint('J102') || A.memberOfFootprint('J201') || A.memberOfFootprint('J202') || "
        "A.memberOfFootprint('J301') || A.memberOfFootprint('J302')\"))\n"
        "(rule \"MSOP-10 fan-out (Si5351A)\"\n"
        "  (constraint clearance (min 0.15mm))\n"
        "  (constraint track_width (min 0.25mm))\n"
        "  (condition \"A.intersectsArea('MSOP_FAN') || B.intersectsArea('MSOP_FAN')\"))\n"
        "(rule \"no F.Cu copper\"\n"
        "  (layer F.Cu)\n"
        "  (constraint disallow track via zone text graphic))\n",
        encoding="utf-8")


# ====================================================================== grid router
import heapq
import numpy as np

DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]


class Router:
    """Grid A* router: 8 directions, heavy turn penalty, no acute turns, clearance-aware.
    Used only for DC / control nets; RF paths are drawn by hand."""

    def __init__(self, board: Board, res=0.25, clearance=0.45):
        self.B, self.res, self.cl = board, res, clearance
        self.nx = int(board.w / res) + 1
        self.ny = int(board.h / res) + 1
        self.items = []   # (net, kind, geom)

    def collect(self):
        self.items = []
        B = self.B
        for ref, fp in B.fps.items():
            for p in fp.Pads():
                q = p.GetPosition()
                sx, sy = mm(p.GetSize().x), mm(p.GetSize().y)
                ang = p.GetOrientationDegrees() % 180
                if abs(ang - 90) < 1:
                    sx, sy = sy, sx
                if not p.IsOnLayer(pcbnew.B_Cu) and p.GetAttribute() != pcbnew.PAD_ATTRIB_PTH:
                    continue
                self.items.append((p.GetNetname(), "rect",
                                   (mm(q.x) - B.ox, mm(q.y) - B.oy, sx / 2, sy / 2)))
        for net, pts, w in B.tracks:
            for a, b in zip(pts, pts[1:]):
                self.items.append((net, "seg", (a, b, w / 2)))

    def blocked(self, net, hw):
        g = np.zeros((self.nx, self.ny), bool)
        r = self.res
        xs = np.arange(self.nx) * r
        ys = np.arange(self.ny) * r
        m = hw + self.cl
        edge = int(np.ceil((m + 0.4) / r))
        g[:edge, :] = g[-edge:, :] = True
        g[:, :edge] = g[:, -edge:] = True
        for n, kind, geo in self.items:
            if n == net and n != "":
                continue
            if kind == "rect":
                x, y, hx, hy = geo
                i0, i1 = int((x - hx - m) / r) - 0, int(np.ceil((x + hx + m) / r))
                j0, j1 = int((y - hy - m) / r), int(np.ceil((y + hy + m) / r))
                g[max(i0, 0):min(i1 + 1, self.nx), max(j0, 0):min(j1 + 1, self.ny)] = True
            else:
                (ax, ay), (bx, by), w2 = geo
                rr = w2 + m
                i0 = max(int((min(ax, bx) - rr) / r), 0)
                i1 = min(int(np.ceil((max(ax, bx) + rr) / r)) + 1, self.nx)
                j0 = max(int((min(ay, by) - rr) / r), 0)
                j1 = min(int(np.ceil((max(ay, by) + rr) / r)) + 1, self.ny)
                X, Y = np.meshgrid(xs[i0:i1], ys[j0:j1], indexing="ij")
                dx, dy = bx - ax, by - ay
                L = dx * dx + dy * dy
                t = np.clip(((X - ax) * dx + (Y - ay) * dy) / L, 0, 1) if L > 0 else 0
                d = np.hypot(X - (ax + t * dx), Y - (ay + t * dy))
                g[i0:i1, j0:j1] |= d < rr
        return g

    def route(self, net, a, b, w=W_SIG, turn=6.0, avoid=None):
        a, b = self.B.P(a), self.B.P(b)
        self.collect()
        g = self.blocked(net, w / 2)
        if avoid is not None:
            g |= avoid
        r = self.res
        sa = (int(round(a[0] / r)), int(round(a[1] / r)))
        sb = (int(round(b[0] / r)), int(round(b[1] / r)))
        # free the start/goal neighbourhoods (pads of this net were not painted anyway)
        for (i, j) in (sa, sb):
            g[max(i - 2, 0):i + 3, max(j - 2, 0):j + 3] = False
        INF = 1e18
        best = {}
        pq = []
        for d in range(8):
            st = (sa[0], sa[1], d)
            best[st] = 0.0
            heapq.heappush(pq, (self._h(sa, sb), 0.0, st, None))
        prev = {}
        found = None
        while pq:
            f, c, st, par = heapq.heappop(pq)
            if best.get(st, INF) < c - 1e-9:
                continue
            if st in prev and prev[st] is not par and par is not None:
                pass
            prev.setdefault(st, par)
            i, j, d = st
            if (i, j) == sb:
                found = st
                break
            for nd in (d, (d + 1) % 8, (d - 1) % 8, (d + 2) % 8, (d - 2) % 8):
                di, dj = DIRS[nd]
                ni, nj = i + di, j + dj
                if not (0 <= ni < self.nx and 0 <= nj < self.ny) or g[ni, nj]:
                    continue
                step = 1.4142 if di and dj else 1.0
                tc = 0.0 if nd == d else (turn if (nd - d) % 8 in (1, 7) else turn * 1.6)
                nc = c + step + tc
                ns = (ni, nj, nd)
                if nc < best.get(ns, INF) - 1e-9:
                    best[ns] = nc
                    prev[ns] = st
                    heapq.heappush(pq, (nc + self._h((ni, nj), sb), nc, ns, st))
        if found is None:
            raise RuntimeError(f"no route for {net} {a}->{b}")
        path = []
        st = found
        while st is not None:
            path.append((st[0] * r, st[1] * r))
            st = prev.get(st)
            if st is not None and (st[0], st[1]) == sa and len(path) > 0:
                path.append((sa[0] * r, sa[1] * r))
                break
        path.reverse()
        pts = simplify(fix_ends([a] + path[1:-1] + [b]))
        self.B.track(pts, w, net)
        return pts

    @staticmethod
    def _h(p, q):
        dx, dy = abs(p[0] - q[0]), abs(p[1] - q[1])
        return max(dx, dy) + 0.4142 * min(dx, dy)


def _ok(p, q):
    dx, dy = abs(q[0] - p[0]), abs(q[1] - p[1])
    return dx < 1e-6 or dy < 1e-6 or abs(dx - dy) < 1e-6


def fix_ends(pts):
    """Pad centres are off the router grid: replace an off-angle end segment by an L of two
    orthogonal stubs (both shorter than one grid step)."""
    if len(pts) >= 2 and not _ok(pts[0], pts[1]):
        a, n = pts[0], pts[1]
        pts = [a, (n[0], a[1])] + pts[1:]
    if len(pts) >= 2 and not _ok(pts[-2], pts[-1]):
        n, b = pts[-2], pts[-1]
        pts = pts[:-1] + [(b[0], n[1]), b]
    return pts


def simplify(pts):
    """Drop collinear points; snap the pad-end stubs so all segments stay 0/45/90."""
    out = [pts[0]]
    for p in pts[1:]:
        if len(out) >= 2:
            a, b = out[-2], out[-1]
            d1 = (b[0] - a[0], b[1] - a[1])
            d2 = (p[0] - b[0], p[1] - b[1])
            if abs(d1[0] * d2[1] - d1[1] * d2[0]) < 1e-9 and d1[0] * d2[0] + d1[1] * d2[1] >= 0:
                out[-1] = p
                continue
        if p != out[-1]:
            out.append(p)
    return out
