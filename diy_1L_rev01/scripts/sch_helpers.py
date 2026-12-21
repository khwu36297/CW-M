"""Placement helpers shared by the module schematics."""
from __future__ import annotations

from common import FP


def tight(p):
    """Vertical reference/value text right of a vertical 2-pin part (for 5.08 mm spacing)."""
    p.prop_pos = {"ref": (p.x + 1.9, p.y - 3.4), "val": (p.x + 1.9, p.y + 3.2), "fa": 90}


def shunt(s, ref, lib, val, fp, x, ybus, net, bottom="GND", tight_text=False, **f):
    """Vertical 2-pin part hanging below a horizontal bus at ybus (pin 1 on the bus)."""
    s.part(ref, lib, val, x, ybus + 3.81, 0, fp, **f)
    if tight_text:
        tight(s.parts[ref])
    s._reg(net, f"{ref}.1")
    if bottom == "GND":
        s.pwr(f"{ref}.2", "GND")
    return s.parts[ref]


def shunt_up(s, ref, lib, val, fp, x, ybus, net, top_net, **f):
    """Vertical part standing above a bus (pin 2 on the bus, pin 1 to a +V symbol)."""
    s.part(ref, lib, val, x, ybus - 3.81, 0, fp, **f)
    s._reg(net, f"{ref}.2")
    s.pwr(f"{ref}.1", top_net)
    return s.parts[ref]


def series_h(s, ref, lib, val, fp, x, y, **f):
    """Horizontal 2-pin part: pin 1 left, pin 2 right (R/C/L rotated 90)."""
    return s.part(ref, lib, val, x, y, 90, fp, **f)


def gnd_at(s, pt, spec=None):
    """GND symbol at pt (pin up)."""
    if spec:
        s._reg("GND", spec)
    s.power_at("GND", pt, (0, 1))


def holes(s, refs, x0, y, dx=12.7):
    for i, r in enumerate(refs):
        s.part(r, "Mechanical:MountingHole_Pad", "M3", x0 + i * dx, y, 0, FP["MH"],
               desc="M3 mounting hole 3.2 mm, pad to GND", in_bom=False)
        s.pwr(f"{r}.1", "GND", stub=0)


def notes(s, lines, x, y, size=1.6, dy=3.2):
    for i, l in enumerate(lines):
        s.text(l, x, y + i * dy, size)
