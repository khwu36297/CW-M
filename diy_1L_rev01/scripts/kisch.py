"""Small KiCad 10 schematic writer with real wires, power symbols, junctions and labels.

Coordinates in mm, schematic y axis downward.  Pins are addressed as "REF.PIN".
The intended netlist is recorded while wiring (Sheet.nets); check_netlist() later compares it
with the netlist that kicad-cli exports from the written file, so any accidental short / open
in the drawing is caught.
"""
from __future__ import annotations

import copy
import math
import uuid
from pathlib import Path

from kicad_sexpr import Sym, dump, find, find_all, parse

SHARE = Path(r"C:\Users\ACER\AppData\Local\Programs\KiCad\10.0\share\kicad")
SCH_VERSION = 20250610
LIB_VERSION = 20251024
NS = uuid.UUID("2d6a5c1e-8f33-4d8b-a1c7-46e0d1b2c3f4")
G = 2.54


def S(x):
    return Sym(x)


def num(v):
    v = round(float(v), 4)
    if v == int(v):
        return Sym(str(int(v)))
    return Sym(f"{v:.4f}".rstrip("0").rstrip("."))


def eff(size=1.27, justify=None, hide=False, bold=False):
    f = [S("font"), [S("size"), num(size), num(size)]]
    if bold:
        f.append([S("bold"), S("yes")])
    e = [S("effects"), f]
    if justify:
        e.append([S("justify")] + [S(j) for j in justify.split()])
    if hide:
        e.append([S("hide"), S("yes")])
    return e


# ------------------------------------------------------------------ libraries
class Libs:
    def __init__(self, custom: dict | None = None):
        self.cache = {}
        self.custom = custom or {}

    def _lib(self, name):
        if name not in self.cache:
            self.cache[name] = parse((SHARE / "symbols" / f"{name}.kicad_sym").read_text(encoding="utf-8"))[0]
        return self.cache[name]

    def _raw(self, lib, name):
        for s in find_all(self._lib(lib), "symbol"):
            if s[1] == name:
                return s
        raise KeyError(f"{lib}:{name}")

    def flat(self, lib_id):
        lib, name = lib_id.split(":")
        if lib_id in self.custom:
            sym = copy.deepcopy(self.custom[lib_id])
            old = sym[1]
            sym[1] = lib_id
            for sub in sym:
                if isinstance(sub, list) and sub and sub[0] == "symbol":
                    sub[1] = name + sub[1][len(old):]
            return sym
        sym = copy.deepcopy(self._raw(lib, name))
        ext = find(sym, "extends")
        if ext is not None:
            parent = copy.deepcopy(self._raw(lib, ext[1]))
            child = {p[1]: p for p in find_all(sym, "property")}
            out = [S("symbol"), name]
            for item in parent[2:]:
                if isinstance(item, list) and item[0] == "property" and item[1] in child:
                    out.append(child.pop(item[1]))
                elif isinstance(item, list) and item[0] == "symbol":
                    sub = copy.deepcopy(item)
                    sub[1] = name + item[1][len(ext[1]):]
                    out.append(sub)
                else:
                    out.append(item)
            idx = next(i for i, x in enumerate(out) if isinstance(x, list) and x[0] == "symbol")
            for p in child.values():
                out.insert(idx, p)
                idx += 1
            sym = out
        sym[1] = lib_id
        return sym

    @staticmethod
    def pins(sym):
        res = {}
        for sub in find_all(sym, "symbol"):
            for p in find_all(sub, "pin"):
                at = find(p, "at")
                res[str(find(p, "number")[1])] = (float(at[1]), float(at[2]), float(at[3]), str(p[1]))
        return res


def box_symbol(name, ref, desc, left=(), right=(), top=(), bottom=(), width=15.24, pin_len=2.54,
               fp="", rows=2):
    """Custom rectangular symbol. Pin lists of (number, name, etype)."""
    n = max(len(left), len(right), rows)
    h = (n + 1) * G
    x0, x1 = -round(width / 2 / G) * G, round(width / 2 / G) * G
    y0 = math.ceil(h / 2 / G) * G
    y1 = -y0
    sym = [S("symbol"), name, [S("pin_names"), [S("offset"), num(0.762)]],
           [S("exclude_from_sim"), S("no")], [S("in_bom"), S("yes")], [S("on_board"), S("yes")]]

    def prop(k, v, x, y, hide):
        return [S("property"), k, v, [S("at"), num(x), num(y), num(0)], eff(hide=hide)]
    sym += [prop("Reference", ref, 0, y0 + 1.6, False), prop("Value", name, 0, y1 - 1.6, False),
            prop("Footprint", fp, 0, 0, True), prop("Datasheet", "", 0, 0, True),
            prop("Description", desc, 0, 0, True)]
    g = [S("symbol"), f"{name}_0_1",
         [S("rectangle"), [S("start"), num(x0), num(y0)], [S("end"), num(x1), num(y1)],
          [S("stroke"), [S("width"), num(0.254)], [S("type"), S("default")]],
          [S("fill"), [S("type"), S("background")]]]]
    u = [S("symbol"), f"{name}_1_1"]

    def pin(nb, nm, et, x, y, ang):
        return [S("pin"), S(et), S("line"), [S("at"), num(x), num(y), num(ang)], [S("length"), num(pin_len)],
                [S("name"), nm, eff()], [S("number"), nb, eff()]]
    for i, (nb, nm, et) in enumerate(left):
        u.append(pin(nb, nm, et, x0 - pin_len, y0 - G * (i + 1), 0))
    for i, (nb, nm, et) in enumerate(right):
        u.append(pin(nb, nm, et, x1 + pin_len, y0 - G * (i + 1), 180))
    for i, (nb, nm, et) in enumerate(bottom):
        u.append(pin(nb, nm, et, 2 * G * i - (len(bottom) - 1) * G, y1 - pin_len, 90))
    for i, (nb, nm, et) in enumerate(top):
        u.append(pin(nb, nm, et, 2 * G * i - (len(top) - 1) * G, y0 + pin_len, 270))
    sym += [g, u, [S("embedded_fonts"), S("no")]]
    return sym


# ------------------------------------------------------------------ geometry helpers
def rot(px, py, ang):
    a = math.radians(ang)
    return px * math.cos(a) - py * math.sin(a), px * math.sin(a) + py * math.cos(a)


def key(p):
    return (round(p[0], 3), round(p[1], 3))


class Part:
    def __init__(self, sheet, ref, lib_id, value, x, y, ang, fp, fields, mirror):
        self.sheet, self.ref, self.lib_id, self.value = sheet, ref, lib_id, value
        self.x, self.y, self.ang, self.fp, self.fields, self.mirror = x, y, ang, fp, fields, mirror
        self.sym = sheet.libs.flat(lib_id)
        self.pins = Libs.pins(self.sym)
        self.prop_pos = {}

    def p(self, nb):
        px, py, pa, _ = self.pins[str(nb)]
        if self.mirror == "y":
            px = -px
        elif self.mirror == "x":
            py = -py
        rx, ry = rot(px, py, self.ang)
        return (round(self.x + rx, 4), round(self.y - ry, 4))

    def outward(self, nb):
        """Unit vector (schematic coords) pointing away from the body at pin nb."""
        px, py, pa, _ = self.pins[str(nb)]
        dx, dy = math.cos(math.radians(pa)), math.sin(math.radians(pa))
        if self.mirror == "y":
            dx = -dx
        elif self.mirror == "x":
            dy = -dy
        rx, ry = rot(dx, dy, self.ang)
        return (-round(rx), round(ry))   # toward body is (rx, -ry) in schematic; outward = negative


class Sheet:
    def __init__(self, project, title, libs, paper="A3", rev="0.1", date="2026-12-21", comments=()):
        self.project, self.title, self.libs, self.paper = project, title, libs, paper
        self.rev, self.date, self.comments = rev, date, comments
        self.parts: dict[str, Part] = {}
        self.wires = []
        self.labels = []
        self.texts = []
        self.ncs = []
        self.power = []      # (lib_id, x, y, ang, ref)
        self.nets: dict[str, set] = {}
        self.pin_net = {}
        self.rects = []
        self.cable_keys = set()
        self._pwr_n = 0
        self.uuid = self.uid("root")

    def uid(self, *parts):
        return str(uuid.uuid5(NS, self.project + "/" + "/".join(str(p) for p in parts)))

    # ---------------- parts
    def part(self, ref, lib_id, value, x, y, ang=0, fp="", mirror=None, **fields):
        p = Part(self, ref, lib_id, value, x, y, ang, fp, fields, mirror)
        self.parts[ref] = p
        return p

    def P(self, spec):
        if isinstance(spec, tuple):
            return spec
        ref, nb = spec.rsplit(".", 1)
        return self.parts[ref].p(nb)

    def _reg(self, net, spec):
        if isinstance(spec, str):
            old = self.pin_net.get(spec)
            if old and old != net:
                raise ValueError(f"{spec} already on net {old}, now {net}")
            self.pin_net[spec] = net
            self.nets.setdefault(net, set()).add(spec)

    # ---------------- wiring
    def wire(self, *pts):
        pts = [self.P(p) for p in pts]
        for a, b in zip(pts, pts[1:]):
            if key(a) != key(b):
                if not (abs(a[0] - b[0]) < 1e-6 or abs(a[1] - b[1]) < 1e-6):
                    raise ValueError(f"non-orthogonal wire {a}->{b}")
                self.wires.append((a, b))

    def conn(self, net, *specs, via=None, mode="hv"):
        """Connect pins/points in sequence with L-routes. mode 'hv' = horizontal first.
        via: optional list of intermediate points (absolute) inserted after the first spec."""
        for s in specs:
            self._reg(net, s)
        pts = [self.P(s) for s in specs]
        if via:
            pts = [pts[0]] + [tuple(v) for v in via] + pts[1:]
        for a, b in zip(pts, pts[1:]):
            if abs(a[0] - b[0]) < 1e-6 or abs(a[1] - b[1]) < 1e-6:
                self.wire(a, b)
            elif mode == "hv":
                self.wire(a, (b[0], a[1]), b)
            else:
                self.wire(a, (a[0], b[1]), b)

    def hbus(self, net, specs, y, label=None, label_x=None):
        """Horizontal trunk at y, vertical drop from each pin."""
        pts = [self.P(s) for s in specs]
        for s in specs:
            self._reg(net, s)
        xs = [p[0] for p in pts]
        for p in pts:
            self.wire(p, (p[0], y))
        self.wire((min(xs), y), (max(xs), y))
        if label:
            self.label(label, (label_x if label_x is not None else min(xs) + 1.27, y))

    def vbus(self, net, specs, x, label=None):
        pts = [self.P(s) for s in specs]
        for s in specs:
            self._reg(net, s)
        ys = [p[1] for p in pts]
        for p in pts:
            self.wire(p, (x, p[1]))
        self.wire((x, min(ys)), (x, max(ys)))
        if label:
            self.label(label, (x, min(ys)))

    def pwr(self, spec, net, stub=2.54, flag=False):
        """Power symbol at the end of a short stub leaving the pin outward."""
        self._reg(net, spec)
        ref, nb = spec.rsplit(".", 1)
        part = self.parts[ref]
        p = part.p(nb)
        ox, oy = part.outward(nb)
        q = (round(p[0] + ox * stub, 4), round(p[1] + oy * stub, 4))
        if stub:
            self.wire(p, q)
        self.power_at(net, q, (ox, oy))
        if flag:
            self.pwr_flag(q)
        return q

    def power_at(self, net, q, direction=(0, 1)):
        lib = "power:GND" if net == "GND" else f"power:{net}"
        ox, oy = direction
        if net == "GND":       # body drawn below the pin when ang 0
            ang = {(0, 1): 0, (0, -1): 180, (1, 0): 90, (-1, 0): 270}[(ox, oy)]
        else:                  # +V symbol body above the pin when ang 0
            ang = {(0, -1): 0, (0, 1): 180, (1, 0): 270, (-1, 0): 90}[(ox, oy)]
        self._pwr_n += 1
        self.power.append((lib, q[0], q[1], ang, f"#PWR{self._pwr_n:03d}", net))

    def pwr_flag(self, q):
        self._pwr_n += 1
        self.power.append(("power:PWR_FLAG", q[0], q[1], 0, f"#FLG{self._pwr_n:03d}", None))

    def cable(self, *pts):
        """Inter-module cable drawn as a thick dashed wire (electrically a normal wire)."""
        pts = [self.P(p) for p in pts]
        n0 = len(self.wires)
        self.wire(*pts)
        for a, b in self.wires[n0:]:
            self.cable_keys.add((key(a), key(b)))

    def merge(self, other, dx, dy, skip_texts=True, skip_labels=(), title=None, skip_flags=False):
        """Copy another sheet's drawing into this one with an offset (refs must be unique)."""
        def o(p):
            return (round(p[0] + dx, 4), round(p[1] + dy, 4))
        for ref, p in other.parts.items():
            q = Part(self, ref, p.lib_id, p.value, p.x + dx, p.y + dy, p.ang, p.fp, p.fields, p.mirror)
            q.prop_pos = {k: (o(v) if isinstance(v, tuple) else v) for k, v in p.prop_pos.items()}
            self.parts[ref] = q
        self.wires += [(o(a), o(b)) for a, b in other.wires]
        self.labels += [(n, x + dx, y + dy, a, sz) for n, x, y, a, sz in other.labels if n not in skip_labels]
        for lib, x, y, ang, ref, net in other.power:
            if skip_flags and net is None:
                continue
            self._pwr_n += 1
            self.power.append((lib, x + dx, y + dy, ang, f"#{'FLG' if net is None else 'PWR'}{self._pwr_n:03d}", net))
        self.ncs += [o(p) for p in other.ncs]
        self.rects += [(x0 + dx, y0 + dy, x1 + dx, y1 + dy) for x0, y0, x1, y1 in other.rects]
        if not skip_texts:
            self.texts += [(t, x + dx, y + dy, sz, b) for t, x, y, sz, b in other.texts]
        else:   # keep only section titles (bold)
            self.texts += [(t, x + dx, y + dy, sz, b) for t, x, y, sz, b in other.texts if b]
        for n, v in other.nets.items():
            self.nets.setdefault(n, set()).update(v)
            for spec in v:
                self.pin_net[spec] = n
        if title:
            self.text(title, dx + 14, dy + 12, 4.0, True)

    def join_nets(self, a, b):
        """Record that nets a and b are one net (joined by a cable)."""
        if a == b:
            return
        self.nets.setdefault(a, set()).update(self.nets.pop(b, set()))
        for k, v in list(self.pin_net.items()):
            if v == b:
                self.pin_net[k] = a

    def nc(self, spec):
        self.ncs.append(self.P(spec))
        self._reg(f"__NC_{spec}", spec)

    def label(self, net, at, ang=0, size=1.27):
        self.labels.append((net, at[0], at[1], ang, size))

    def text(self, s, x, y, size=1.5, bold=False):
        self.texts.append((s, x, y, size, bold))

    def rect(self, x0, y0, x1, y1, title=None):
        self.rects.append((x0, y0, x1, y1))
        if title:
            self.text(title, x0 + 1.5, y0 + 2.5, 2.0, True)

    # ---------------- output
    def _junctions(self):
        # split every wire at all T points in one pass, then junction where >= 3 items meet
        ends = [key(p) for w in self.wires for p in w]
        pinpts = [key(part.p(nb)) for part in self.parts.values() for nb in part.pins]
        pwrpts = [key((x, y)) for _, x, y, _, _, _ in self.power]
        cand = set(ends) | set(pinpts) | set(pwrpts)
        byx, byy = {}, {}
        for c in cand:
            byx.setdefault(c[0], []).append(c)
            byy.setdefault(c[1], []).append(c)
        new = []
        for (a, b) in self.wires:
            ka, kb = key(a), key(b)
            if ka[0] == kb[0]:
                lo, hi = sorted((ka[1], kb[1]))
                inner = sorted(c for c in byx.get(ka[0], []) if lo < c[1] < hi)
                if ka[1] > kb[1]:
                    inner.reverse()
            else:
                lo, hi = sorted((ka[0], kb[0]))
                inner = sorted(c for c in byy.get(ka[1], []) if lo < c[0] < hi)
                if ka[0] > kb[0]:
                    inner.reverse()
            pts = [a] + inner + [b]
            cab = (ka, kb) in self.cable_keys
            for p, q in zip(pts, pts[1:]):
                new.append((p, q))
                if cab:
                    self.cable_keys.add((key(p), key(q)))
        self.wires = new
        count = {}
        for w in self.wires:
            for p in w:
                count[key(p)] = count.get(key(p), 0) + 1
        for part in self.parts.values():
            for nb in part.pins:
                k = key(part.p(nb))
                if k in count:
                    count[k] += 1
        for _, x, y, _, _, _ in self.power:
            k = key((x, y))
            if k in count:
                count[k] += 1
        return [k for k, c in count.items() if c >= 3]

    def sexpr(self):
        root = self.uuid
        body = [S("kicad_sch"), [S("version"), S(str(SCH_VERSION))], [S("generator"), "eeschema"],
                [S("generator_version"), "10.0"], [S("uuid"), root], [S("paper"), self.paper],
                [S("title_block"), [S("title"), self.title], [S("date"), self.date], [S("rev"), self.rev],
                 [S("company"), "KMUTNB CubeSat CW TX — DIY 1-layer"]] +
                [[S("comment"), num(i + 1), c] for i, c in enumerate(self.comments)]]
        libs_used = sorted({p.lib_id for p in self.parts.values()} | {l for l, *_ in self.power})
        body.append([S("lib_symbols")] + [self.libs.flat(l) for l in libs_used])
        for j in self._junctions():
            body.append([S("junction"), [S("at"), num(j[0]), num(j[1])], [S("diameter"), num(0)],
                         [S("color"), num(0), num(0), num(0), num(0)], [S("uuid"), self.uid("j", j)]])
        for p in self.ncs:
            body.append([S("no_connect"), [S("at"), num(p[0]), num(p[1])], [S("uuid"), self.uid("nc", p)]])
        for i, (a, b) in enumerate(self.wires):
            if (key(a), key(b)) in self.cable_keys:
                stroke = [S("stroke"), [S("width"), num(0.6)], [S("type"), S("dash")],
                          [S("color"), num(200), num(60), num(0), num(1)]]
            else:
                stroke = [S("stroke"), [S("width"), num(0)], [S("type"), S("default")]]
            body.append([S("wire"), [S("pts"), [S("xy"), num(a[0]), num(a[1])], [S("xy"), num(b[0]), num(b[1])]],
                         stroke, [S("uuid"), self.uid("w", i, a, b)]])
        for i, (net, x, y, ang, size) in enumerate(self.labels):
            body.append([S("label"), net, [S("at"), num(x), num(y), num(ang)],
                         [S("fields_autoplaced"), S("yes")],
                         eff(size, "left bottom" if ang in (0, 90) else "right bottom"),
                         [S("uuid"), self.uid("lbl", i, net)]])
        for i, (s, x, y, size, bold) in enumerate(self.texts):
            body.append([S("text"), s, [S("exclude_from_sim"), S("no")], [S("at"), num(x), num(y), num(0)],
                         eff(size, "left top", bold=bold), [S("uuid"), self.uid("t", i)]])
        for i, (x0, y0, x1, y1) in enumerate(self.rects):
            body.append([S("rectangle"), [S("start"), num(x0), num(y0)], [S("end"), num(x1), num(y1)],
                         [S("stroke"), [S("width"), num(0.2)], [S("type"), S("dash")],
                          [S("color"), num(80), num(80), num(160), num(1)]],
                         [S("fill"), [S("type"), S("none")]], [S("uuid"), self.uid("r", i)]])
        for lib, x, y, ang, ref, net in self.power:
            val = "PWR_FLAG" if net is None else net
            body.append([S("symbol"), [S("lib_id"), lib], [S("at"), num(x), num(y), num(ang)], [S("unit"), num(1)],
                         [S("exclude_from_sim"), S("no")], [S("in_bom"), S("no")], [S("on_board"), S("no")],
                         [S("dnp"), S("no")], [S("uuid"), self.uid("pwr", ref)],
                         [S("property"), "Reference", ref, [S("at"), num(x), num(y), num(0)], eff(hide=True)],
                         [S("property"), "Value", val,
                          [S("at"), num(x), num(y + (3.5 if net == "GND" and ang == 0 else -3.2 if ang == 0 else 3.2)), num(0)],
                          eff(1.0)],
                         [S("property"), "Footprint", "", [S("at"), num(x), num(y), num(0)], eff(hide=True)],
                         [S("property"), "Datasheet", "", [S("at"), num(x), num(y), num(0)], eff(hide=True)],
                         [S("property"), "Description", "", [S("at"), num(x), num(y), num(0)], eff(hide=True)],
                         [S("pin"), "1", [S("uuid"), self.uid("pwrpin", ref)]],
                         [S("instances"), [S("project"), self.project,
                                           [S("path"), f"/{root}", [S("reference"), ref], [S("unit"), num(1)]]]]])
        for ref, p in self.parts.items():
            pins = p.pins
            ys = [p.p(nb)[1] for nb in pins]
            xs = [p.p(nb)[0] for nb in pins]
            vert = (max(ys) - min(ys)) >= (max(xs) - min(xs))
            fa = 90 if p.ang % 180 == 90 else 0
            # reference/value text placement: right of a vertical part, above a horizontal one
            if p.lib_id.startswith(("MCU_Module", "cwdiy:")) or len(pins) > 4:
                rx, ry = min(xs) + 1, min(ys) - 3.0
                vx, vy = min(xs) + 1, max(ys) + 4.0
                if p.lib_id.startswith("MCU_Module"):
                    rx, ry, vx, vy = p.x + 2, p.y - 40.5, p.x + 2, p.y + 41
                jr = "left"
            elif p.lib_id.startswith("Regulator_Linear"):
                rx, ry, vx, vy, jr = p.x, p.y - 6.2, p.x, p.y - 3.6, None
            elif vert:
                rx, ry = p.x + 2.2, p.y - 1.0
                vx, vy = p.x + 2.2, p.y + 1.5
                jr = "left"
            else:
                rx, ry = p.x, p.y - 3.2
                vx, vy = p.x, p.y + 3.6
                jr = None
            fa = p.prop_pos.get("fa", fa)
            if p.prop_pos.get("fa") is not None:
                jr = None
            rx, ry = p.prop_pos.get("ref", (rx, ry))
            vx, vy = p.prop_pos.get("val", (vx, vy))
            mir = [[S("mirror"), S(p.mirror)]] if p.mirror else []
            s = [S("symbol"), [S("lib_id"), p.lib_id], [S("at"), num(p.x), num(p.y), num(p.ang)]] + mir + [
                [S("unit"), num(1)], [S("exclude_from_sim"), S("no")],
                [S("in_bom"), S("yes" if p.fields.get("in_bom", True) else "no")],
                [S("on_board"), S("yes")], [S("dnp"), S("no")], [S("uuid"), self.uid("sym", ref)],
                [S("property"), "Reference", ref, [S("at"), num(rx), num(ry), num(fa)], eff(1.27, jr)],
                [S("property"), "Value", p.value, [S("at"), num(vx), num(vy), num(fa)], eff(1.15, jr)],
                [S("property"), "Footprint", p.fp, [S("at"), num(p.x), num(p.y), num(0)], eff(hide=True)],
                [S("property"), "Datasheet", p.fields.get("datasheet", ""), [S("at"), num(p.x), num(p.y), num(0)], eff(hide=True)],
                [S("property"), "Description", p.fields.get("desc", ""), [S("at"), num(p.x), num(p.y), num(0)], eff(hide=True)]]
            for k, v in p.fields.items():
                if k in ("datasheet", "desc", "in_bom"):
                    continue
                s.append([S("property"), k, str(v), [S("at"), num(p.x), num(p.y), num(0)], eff(hide=True)])
            for nb in sorted(pins, key=lambda n: (len(n), n)):
                s.append([S("pin"), nb, [S("uuid"), self.uid("pin", ref, nb)]])
            s.append([S("instances"), [S("project"), self.project,
                                       [S("path"), f"/{root}", [S("reference"), ref], [S("unit"), num(1)]]]])
            body.append(s)
        body.append([S("sheet_instances"), [S("path"), "/", [S("page"), "1"]]])
        body.append([S("embedded_fonts"), S("no")])
        return body

    def write(self, outdir: Path, custom_lib_text: str | None = None):
        outdir.mkdir(parents=True, exist_ok=True)
        (outdir / f"{self.project}.kicad_sch").write_text(dump(self.sexpr()) + "\n", encoding="utf-8",
                                                           newline="\n")
        import json
        pro = {"meta": {"filename": f"{self.project}.kicad_pro", "version": 3},
               "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
               "sheets": [[self.uuid, "Root"]], "text_variables": {}, "boards": [],
               "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []}}
        prof = outdir / f"{self.project}.kicad_pro"
        if prof.exists():                       # keep board design rules written by pcb_lib
            old = json.loads(prof.read_text(encoding="utf-8"))
            old.update({k: v for k, v in pro.items() if k not in ("board", "net_settings")})
            pro = old
        prof.write_text(json.dumps(pro, indent=2) + "\n", encoding="utf-8")
        libs = sorted({p.lib_id.split(":")[0] for p in self.parts.values()} | {"power"})
        lines = ["(sym_lib_table", "  (version 7)"]
        for l in libs:
            uri = "${KIPRJMOD}/cwdiy.kicad_sym" if l == "cwdiy" else "${KICAD10_SYMBOL_DIR}/" + l + ".kicad_sym"
            lines.append(f'  (lib (name "{l}")(type "KiCad")(uri "{uri}")(options "")(descr ""))')
        lines.append(")")
        (outdir / "sym-lib-table").write_text("\n".join(lines) + "\n", encoding="utf-8")
        fps = sorted({p.fp.split(":")[0] for p in self.parts.values() if p.fp})
        lines = ["(fp_lib_table", "  (version 7)"]
        for l in fps:
            uri = "${KIPRJMOD}/../lib/cwdiy.pretty" if l == "cwdiy" else "${KICAD10_FOOTPRINT_DIR}/" + l + ".pretty"
            lines.append(f'  (lib (name "{l}")(type "KiCad")(uri "{uri}")(options "")(descr ""))')
        lines.append(")")
        (outdir / "fp-lib-table").write_text("\n".join(lines) + "\n", encoding="utf-8")
        if custom_lib_text:
            (outdir / "cwdiy.kicad_sym").write_text(custom_lib_text, encoding="utf-8")


def custom_lib_text(custom: dict):
    lib = [S("kicad_symbol_lib"), [S("version"), S(str(LIB_VERSION))], [S("generator"), "cwdiy_gen"],
           [S("generator_version"), "10.0"]]
    for lib_id, sym in sorted(custom.items()):
        s = copy.deepcopy(sym)
        old, new = s[1], lib_id.split(":")[1]
        s[1] = new
        for sub in s:
            if isinstance(sub, list) and sub and sub[0] == "symbol":
                sub[1] = new + sub[1][len(old):]
        lib.append(s)
    return dump(lib) + "\n"
