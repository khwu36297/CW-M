"""Project-local footprints for cw_tx (written into cw_tx.pretty/ by gen_schematic.py).

SS-23-832C (JIALONG 2P3T vertical slide switch, ES 0047-0004-3), finding S1-F1 / owner Message 11 item 1.
Source: DS-16, JIALONG product drawing 11-SS-23-832C rev A0 (ES-hosted SS-23-832C.PDF, single sheet):
  * top view: body 30.2 +/-0.2 x 14.0 +/-0.2 mm;
  * front view: 4 terminals per row, pitch 6.5 +/-0.2 mm ("6.5 +/-0.2 (6x)"), terminal width 3 mm ("3 (8x)");
  * side view: row spacing 8.2 +/-0.2 mm, terminal thickness 0.5 mm ("0.5THK.");
  * CIRCUIT view: 2 rows x 4 contacts, no contact numbers.
The terminals are assumed centred on the body (the drawing is symmetric; no offset dimension is given).
Pad numbering (project-defined, matches netlist_spec S1): contacts 1-4 along row A in slide order,
contacts 5-8 along row B in the same order (5 beside 1). Pole A = row A, pole B = row B.
Slots: terminal 3.0 x 0.5 mm + 0.5 mm per axis -> oval drill 3.5 x 1.0 mm; pad 5.0 x 2.2 mm
(1.5 mm copper gap between neighbours at 6.5 mm pitch). STATUS: PROPOSED; land pattern to be confirmed at G7
and the contact sequence by a continuity test of a sample (pin matrix S1 rows stay BLOCKED until then).
"""
from __future__ import annotations

from pathlib import Path

from kicad_sexpr import fmt

PITCH = 6.5
ROW = 8.2
BODY = (30.2, 14.0)
DRILL = (3.5, 1.0)
PAD = (5.0, 2.2)


def ss23_pads():
    """pad number -> (x, y) in mm; row A (1-4) at y = -ROW/2, row B (5-8) at y = +ROW/2."""
    xs = [(i - 1.5) * PITCH for i in range(4)]
    pads = {}
    for i, x in enumerate(xs):
        pads[str(1 + i)] = (x, -ROW / 2)
        pads[str(5 + i)] = (x, ROW / 2)
    return pads


def _line(x1, y1, x2, y2, layer, w):
    return (f'\t(fp_line\n\t\t(start {fmt(x1)} {fmt(y1)})\n\t\t(end {fmt(x2)} {fmt(y2)})\n'
            f'\t\t(stroke\n\t\t\t(width {fmt(w)})\n\t\t\t(type solid)\n\t\t)\n\t\t(layer "{layer}")\n\t)\n')


def _rect(x, y, layer, w):
    return (_line(-x, -y, x, -y, layer, w) + _line(x, -y, x, y, layer, w) + _line(x, y, -x, y, layer, w)
            + _line(-x, y, -x, -y, layer, w))


def _text(kind, name, value, x, y, layer, hide=False):
    head = f'\t(property "{name}" "{value}"\n' if kind == "property" else f'\t(fp_text user "{value}"\n'
    return (head + f'\t\t(at {fmt(x)} {fmt(y)} 0)\n\t\t(layer "{layer}")\n' + ('\t\t(hide yes)\n' if hide else "")
            + '\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 1 1)\n\t\t\t\t(thickness 0.15)\n\t\t\t)\n\t\t)\n\t)\n')


def ss23_832c() -> str:
    bx, by = BODY[0] / 2, BODY[1] / 2
    s = ['(footprint "SS-23-832C"\n', '\t(version 20260206)\n', '\t(generator "cw_tx_footprints")\n',
         '\t(layer "F.Cu")\n',
         '\t(descr "JIALONG SS-23-832C 2P3T slide switch, THT, pitch 6.5 mm, rows 8.2 mm, terminals 3 x 0.5 mm '
         '(drawing 11-SS-23-832C rev A0, DS-16). Pads 1-4 row A, 5-8 row B, slide order. PROPOSED (S1-F1)")\n',
         '\t(tags "slide switch 2P3T SS-23-832C")\n',
         _text("property", "Reference", "REF**", 0, -by - 1.5, "F.SilkS"),
         _text("property", "Value", "SS-23-832C", 0, by + 1.5, "F.Fab"),
         '\t(attr through_hole)\n',
         _rect(bx, by, "F.Fab", 0.1), _rect(bx + 0.12, by + 0.12, "F.SilkS", 0.12),
         _rect(bx + 0.5, by + 0.5, "F.CrtYd", 0.05),
         _text("fp_text", "", "BENCH", -PITCH * 1.5, 0, "F.Fab"), _text("fp_text", "", "BATT", PITCH * 1.5, 0, "F.Fab"),
         _line(-bx - 0.6, -ROW / 2 - 1.2, -bx - 0.6, -ROW / 2 + 1.2, "F.SilkS", 0.3)]   # pin-1 end mark
    for num, (x, y) in ss23_pads().items():
        shape = "rect" if num == "1" else "oval"
        s.append(f'\t(pad "{num}" thru_hole {shape}\n\t\t(at {fmt(x)} {fmt(y)})\n\t\t(size {fmt(PAD[0])} {fmt(PAD[1])})\n'
                 f'\t\t(drill oval {fmt(DRILL[0])} {fmt(DRILL[1])})\n\t\t(layers "*.Cu" "*.Mask")\n'
                 f'\t\t(remove_unused_layers no)\n\t)\n')
    s.append(")\n")
    return "".join(s)


# ---------------------------------------------------------------------------- Murata LQH44PN (boost inductor)
# Source: Murata reference specification JELF243A_0190B-01 (LQH44PN_PR series), p.2 §5 "Appearance and
# Dimensions" (4.0 +/-0.2 x 4.0 +/-0.2 mm, height 1.65 mm) and p.7 §12.1 "Land dimensions": lands 1.45 mm wide,
# 1.50 mm gap (4.40 mm overall), trapezoids 3.3 mm (inner edge) to 2.7 mm (outer edge) high. Drawn as
# 1.45 x 2.7 mm rectangles, which lie inside the recommended land. No polarity.
def lqh44pn() -> str:
    gap, w, h = 1.50, 1.45, 2.7
    x = gap / 2 + w / 2
    s = ['(footprint "L_Murata_LQH44PN_4.0x4.0mm"\n', '\t(version 20260206)\n', '\t(generator "cw_tx_footprints")\n',
         '\t(layer "F.Cu")\n',
         '\t(descr "Murata LQH44PN_PR 4.0 x 4.0 mm power inductor; land per JELF243A_0190B-01 p.7 12.1 '
         '(1.45 x 2.7 mm rectangles inside the 3.3/2.7 mm trapezoid lands, 1.50 mm gap)")\n',
         '\t(tags "inductor Murata LQH44PN")\n',
         _text("property", "Reference", "REF**", 0, -3.2, "F.SilkS"),
         _text("property", "Value", "LQH44PN", 0, 3.2, "F.Fab"),
         '\t(attr smd)\n',
         _rect(2.0, 2.0, "F.Fab", 0.1), _rect(2.6, 2.5, "F.CrtYd", 0.05),
         _line(-1.2, -2.12, 1.2, -2.12, "F.SilkS", 0.12), _line(-1.2, 2.12, 1.2, 2.12, "F.SilkS", 0.12)]
    for num, px in (("1", -x), ("2", x)):
        s.append(f'\t(pad "{num}" smd rect\n\t\t(at {fmt(px)} 0)\n\t\t(size {fmt(w)} {fmt(h)})\n'
                 f'\t\t(layers "F.Cu" "F.Paste" "F.Mask")\n\t)\n')
    s.append(")\n")
    return "".join(s)


# ---------------------------------------------------------------------------- DINKLE ED350V-02P (bench input)
# Source: DINKLE "Wire protector type terminal blocks / ED series, ED350V" (ES-hosted ED350V.PDF, 9/16/2009,
# page 1-1): pitch 3.50 mm, PCB hole 1.30 mm, pin 0.77 mm, body 3.50 x P long with 1.75 mm end overhang,
# 6.80 mm deep with the pin row 3.40 mm from the edge. Pad 1 square = VIN (+).
def ed350v_02p() -> str:
    pitch, drill, pad = 3.5, 1.3, 2.4
    s = ['(footprint "TerminalBlock_Dinkle_ED350V-02P_1x02_P3.50mm"\n', '\t(version 20260206)\n',
         '\t(generator "cw_tx_footprints")\n', '\t(layer "F.Cu")\n',
         '\t(descr "DINKLE ED350V-02P screw terminal, 2 poles, pitch 3.50 mm, hole 1.30 mm (ED350V drawing, '
         'ES-hosted, 9/16/2009)")\n', '\t(tags "terminal block Dinkle ED350V")\n',
         _text("property", "Reference", "REF**", pitch / 2, -4.6, "F.SilkS"),
         _text("property", "Value", "ED350V-02P", pitch / 2, 4.6, "F.Fab"),
         '\t(attr through_hole)\n']
    x0, x1, y0, y1 = -1.75, pitch + 1.75, -3.4, 3.4
    s += [_line(x0, y0, x1, y0, "F.Fab", 0.1), _line(x1, y0, x1, y1, "F.Fab", 0.1),
          _line(x1, y1, x0, y1, "F.Fab", 0.1), _line(x0, y1, x0, y0, "F.Fab", 0.1),
          _line(x0 - 0.12, y0 - 0.12, x1 + 0.12, y0 - 0.12, "F.SilkS", 0.12),
          _line(x1 + 0.12, y0 - 0.12, x1 + 0.12, y1 + 0.12, "F.SilkS", 0.12),
          _line(x1 + 0.12, y1 + 0.12, x0 - 0.12, y1 + 0.12, "F.SilkS", 0.12),
          _line(x0 - 0.12, y1 + 0.12, x0 - 0.12, y0 - 0.12, "F.SilkS", 0.12),
          _line(x0 - 0.5, y0 - 0.5, x1 + 0.5, y0 - 0.5, "F.CrtYd", 0.05),
          _line(x1 + 0.5, y0 - 0.5, x1 + 0.5, y1 + 0.5, "F.CrtYd", 0.05),
          _line(x1 + 0.5, y1 + 0.5, x0 - 0.5, y1 + 0.5, "F.CrtYd", 0.05),
          _line(x0 - 0.5, y1 + 0.5, x0 - 0.5, y0 - 0.5, "F.CrtYd", 0.05),
          _text("fp_text", "", "+", 0, -2.4, "F.SilkS")]
    for i, num in enumerate(("1", "2")):
        shape = "rect" if num == "1" else "circle"
        s.append(f'\t(pad "{num}" thru_hole {shape}\n\t\t(at {fmt(i * pitch)} 0)\n\t\t(size {fmt(pad)} {fmt(pad)})\n'
                 f'\t\t(drill {fmt(drill)})\n\t\t(layers "*.Cu" "*.Mask")\n\t\t(remove_unused_layers no)\n\t)\n')
    s.append(")\n")
    return "".join(s)


FOOTPRINTS = {"SS-23-832C": ss23_832c, "L_Murata_LQH44PN_4.0x4.0mm": lqh44pn,
              "TerminalBlock_Dinkle_ED350V-02P_1x02_P3.50mm": ed350v_02p}


def write(outdir: Path) -> list:
    lib = outdir / "cw_tx.pretty"
    lib.mkdir(parents=True, exist_ok=True)
    names = []
    for name, fn in FOOTPRINTS.items():
        (lib / f"{name}.kicad_mod").write_text(fn(), encoding="utf-8", newline="\n")
        names.append(f"cw_tx.pretty/{name}.kicad_mod")
    (outdir / "fp-lib-table").write_text(
        '(fp_lib_table\n  (version 7)\n  (lib (name "cw_tx")(type "KiCad")(uri "${KIPRJMOD}/cw_tx.pretty")'
        '(options "")(descr "project footprints"))\n)\n', encoding="utf-8", newline="\n")
    return names + ["fp-lib-table"]
