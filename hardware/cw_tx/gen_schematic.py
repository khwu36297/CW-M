"""Generate the cw_tx KiCad 10 hierarchical schematic from netlist_spec.py.

Deterministic: UUIDs are uuid5 of stable names, placement is a fixed row packing and
library symbols are copied (flattened) from the installed KiCad libraries.  Connectivity
is made only with global labels placed on pin end points (no wires), plus no-connect
flags and PWR_FLAGs.

Usage:  py hardware/cw_tx/gen_schematic.py [--kicad-share DIR]
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import netlist_spec as spec  # noqa: E402
import footprints  # noqa: E402
from kicad_sexpr import Sym, dump, find, find_all, parse  # noqa: E402

PROJECT = "cw_tx"
DEFAULT_SHARE = Path(os.environ.get(
    "KICAD_SHARE", r"C:\Users\ACER\AppData\Local\Programs\KiCad\10.0\share\kicad"))
SCH_VERSION = 20250610
LIB_VERSION = 20251024
NS = uuid.UUID("6b1f2c34-5d7e-4f80-9a1b-2c3d4e5f6a7b")
GRID = 2.54


def uid(*parts) -> str:
    return str(uuid.uuid5(NS, "/".join(str(p) for p in parts)))


def S(x):  # atom
    return Sym(x)


def num(v: float):
    v = round(v, 4)
    return Sym(f"{v:.4f}".rstrip("0").rstrip(".") if v != int(v) else str(int(v)))


def snap(v: float) -> float:
    return round(v / GRID) * GRID


def font(size=1.27, extra=None):
    f = [S("font"), [S("size"), num(size), num(size)]]
    if extra:
        f += extra
    return f


def effects(hide=False, justify=None, size=1.27):
    e = [S("effects"), font(size)]
    if justify:
        e.append([S("justify")] + [S(j) for j in justify.split()])
    if hide:
        e.append([S("hide"), S("yes")])
    return e


# ---------------------------------------------------------------------------
# Library symbols
# ---------------------------------------------------------------------------
class Libs:
    def __init__(self, share: Path):
        self.dir = share / "symbols"
        self.cache = {}

    def _lib(self, name):
        if name not in self.cache:
            self.cache[name] = parse((self.dir / f"{name}.kicad_sym").read_text(encoding="utf-8"))[0]
        return self.cache[name]

    def _raw(self, lib, name):
        for s in find_all(self._lib(lib), "symbol"):
            if s[1] == name:
                return s
        raise KeyError(f"{lib}:{name}")

    def flat(self, lib_id: str):
        """Return a flattened copy (extends resolved) named 'lib:name'."""
        lib, name = lib_id.split(":")
        if lib == PROJECT:
            sym = copy.deepcopy(CUSTOM[name]())
        else:
            sym = copy.deepcopy(self._raw(lib, name))
        ext = find(sym, "extends")
        if ext is not None:
            parent = copy.deepcopy(self._raw(lib, ext[1]))
            child_props = {p[1]: p for p in find_all(sym, "property")}
            out = [S("symbol"), name]
            for item in parent[2:]:
                if isinstance(item, list) and item[0] == "property" and item[1] in child_props:
                    out.append(child_props.pop(item[1]))
                elif isinstance(item, list) and item[0] == "symbol":
                    sub = copy.deepcopy(item)
                    sub[1] = name + item[1][len(ext[1]):]
                    out.append(sub)
                else:
                    out.append(item)
            # extra child properties (ki_keywords etc.) go before sub-symbols
            idx = next(i for i, x in enumerate(out) if isinstance(x, list) and x[0] == "symbol")
            for p in child_props.values():
                out.insert(idx, p)
                idx += 1
            sym = out
        sym[1] = lib_id
        return sym

    @staticmethod
    def pins(sym):
        """pin number -> (x, y, angle, etype) in symbol (library) coordinates."""
        res = {}
        for sub in find_all(sym, "symbol"):
            for p in find_all(sub, "pin"):
                at = find(p, "at")
                res[str(find(p, "number")[1])] = (float(at[1]), float(at[2]), float(at[3]), str(p[1]))
        return res


# ---------------------------------------------------------------------------
# Custom symbols (no KiCad library symbol exists).  Pin numbers: see UNVERIFIED_PINS.
# ---------------------------------------------------------------------------
def _box_symbol(name, ref, value, fp, desc, left, right, bottom, top=(), width=12.7):
    """left/right/top/bottom: list of (number, name, etype)."""
    n = max(len(left), len(right), 1)
    h = (n + 1) * GRID
    h = max(h, 7.62)
    x0, x1 = -snap(width / 2), snap(width / 2)
    y0 = snap(h / 2)
    y1 = -y0
    sym = [S("symbol"), name,
           [S("pin_names"), [S("offset"), num(1.016)]],
           [S("exclude_from_sim"), S("no")], [S("in_bom"), S("yes")], [S("on_board"), S("yes")]]

    def prop(k, v, x, y, hide):
        return [S("property"), k, v, [S("at"), num(x), num(y), num(0)], effects(hide=hide)]

    sym += [prop("Reference", ref, 0, y0 + 2.54, False), prop("Value", value, 0, y1 - 2.54, False),
            prop("Footprint", fp, 0, 0, True), prop("Datasheet", "", 0, 0, True),
            prop("Description", desc, 0, 0, True)]
    g = [S("symbol"), f"{name}_0_1",
         [S("rectangle"), [S("start"), num(x0), num(y0)], [S("end"), num(x1), num(y1)],
          [S("stroke"), [S("width"), num(0.254)], [S("type"), S("default")]],
          [S("fill"), [S("type"), S("background")]]]]
    u = [S("symbol"), f"{name}_1_1"]

    def pin(numb, pname, et, x, y, ang):
        return [S("pin"), S(et), S("line"), [S("at"), num(x), num(y), num(ang)], [S("length"), num(2.54)],
                [S("name"), pname, effects()], [S("number"), numb, effects()]]

    for i, (nb, nm, et) in enumerate(left):
        u.append(pin(nb, nm, et, x0 - 2.54, y0 - GRID * (i + 1), 0))
    for i, (nb, nm, et) in enumerate(right):
        u.append(pin(nb, nm, et, x1 + 2.54, y0 - GRID * (i + 1), 180))
    for i, (nb, nm, et) in enumerate(bottom):
        u.append(pin(nb, nm, et, snap(-GRID * (len(bottom) - 1) / 2) + GRID * i, y1 - 2.54, 90))
    for i, (nb, nm, et) in enumerate(top):
        u.append(pin(nb, nm, et, snap(-GRID * (len(top) - 1) / 2) + GRID * i, y0 + 2.54, 270))
    sym += [g, u, [S("embedded_fonts"), S("no")]]
    return sym


def _lp3470():
    # TI SNVS003G (rev. April 2016) p.3 Pin Functions, DBV SOT-23-5
    return _box_symbol("LP3470M5-3.08", "U", "LP3470M5-3.08", "Package_TO_SOT_SMD:SOT-23-5",
                       "Voltage supervisor 3.08 V, open-drain active-low Reset, programmable delay (SNVS003G)",
                       left=[("4", "VCC", "power_in"), ("3", "VCC1", "power_in"), ("1", "SRT", "passive")],
                       right=[("5", "~{Reset}", "open_collector")],
                       bottom=[("2", "GND", "power_in")])


def _ss23():
    # JIALONG SS-23-832C 2P3T slide (ES drawing): contacts 1-4 pole A, 5-8 pole B; slider bridges adjacent contacts
    return _box_symbol("SS-23-832C", "S", "SS-23-832C", "",
                       "2P3T slide switch, bridging slider: pos1 1-2/5-6, pos2 2-3/6-7, pos3 3-4/7-8",
                       left=[("1", "A1", "passive"), ("2", "A2", "passive"), ("3", "A3", "passive"), ("4", "A4", "passive")],
                       right=[("5", "B1", "passive"), ("6", "B2", "passive"), ("7", "B3", "passive"), ("8", "B4", "passive")],
                       bottom=[])


def _mcp1642():
    # Microchip DS20005253A Table 3-1, MSOP-8 fixed-output version (research/datasheet_notes_batch2.md s.2)
    return _box_symbol("MCP1642B-50", "U", "MCP1642B-50", "Package_SO:MSOP-8_3x3mm_P0.65mm",
                       "1 MHz synchronous boost, 5.0 V fixed, true output disconnect (DS20005253A Table 3-1)",
                       left=[("8", "VIN", "power_in"), ("1", "EN", "input"), ("5", "SW", "passive")],
                       right=[("4", "VOUT", "power_out"), ("3", "PG", "open_collector"), ("2", "NC", "no_connect")],
                       bottom=[("7", "SGND", "power_in"), ("6", "PGND", "power_in")], width=15.24)


def _tg2520():
    return _box_symbol("TG2520SMN", "Y", "TG2520SMN", "Oscillator:Oscillator_SMD_SeikoEpson_TG2520SMN-xxx-xxxxxx-4Pin_2.5x2.0mm",
                       "Epson TCXO clipped sine, pins 1 NC, 2 GND, 3 OUT, 4 VCC",
                       left=[("4", "VCC", "power_in"), ("1", "NC", "no_connect")],
                       right=[("3", "OUT", "output")],
                       bottom=[("2", "GND", "power_in")])


def _mmtl431a():
    # Diotec MMTL431A (non-R) SOT-23: 1 = R (REF), 2 = K, 3 = A (Version 2026-08-07 p.1). The KiCad TL431DBZ symbol is
    # K=1/REF=2/A=3 (TI DBZ pinning) and must NOT be used for this part (ECR-016).
    return _box_symbol("MMTL431A", "U", "MMTL431A", "Package_TO_SOT_SMD:SOT-23",
                       "Adjustable precision shunt regulator 2.495 V +-0.5 %, Diotec pinning R(1) K(2) A(3)",
                       left=[("1", "REF", "input")], right=[("2", "K", "passive")], bottom=[("3", "A", "passive")])


CUSTOM = {"LP3470M5-3.08": _lp3470, "MCP1642B-50": _mcp1642, "TG2520SMN": _tg2520, "SS-23-832C": _ss23,
          "MMTL431A": _mmtl431a}


def write_custom_lib(path: Path):
    lib = [S("kicad_symbol_lib"), [S("version"), S(str(LIB_VERSION))], [S("generator"), "cw_tx_gen"],
           [S("generator_version"), "10.0"]]
    for name in sorted(CUSTOM):
        lib.append(CUSTOM[name]())
    path.write_text(dump(lib) + "\n", encoding="utf-8", newline="\n")


# ---------------------------------------------------------------------------
# Placement
# ---------------------------------------------------------------------------
def label_len(text: str) -> float:
    return 1.0 * len(text) + 4.0


def label_angle(pin_angle: float) -> int:
    # pin angle points from connection point into the body (library coords, y up)
    return {0: 180, 180: 0, 90: 270, 270: 90}[int(pin_angle) % 360]


class Item:
    def __init__(self, ref, lib_id, sym, pinmap, is_flag=False, net=None):
        self.ref, self.lib_id, self.sym, self.pinmap = ref, lib_id, sym, pinmap
        self.is_flag, self.net = is_flag, net
        self.pins = Libs.pins(sym)
        xs = [p[0] for p in self.pins.values()] + [0]
        ys = [-p[1] for p in self.pins.values()] + [0]
        lab = {"l": 0.0, "r": 0.0, "t": 0.0, "b": 0.0}
        for nb, (x, y, a, _) in self.pins.items():
            text = pinmap.get(nb)
            ln = label_len(text) if text else 2.0
            side = {180: "l", 0: "r", 270: "t", 90: "b"}[label_angle(a)]
            lab[side] = max(lab[side], ln)
        self.xmin = min(xs) - lab["l"] - 4
        self.xmax = max(xs) + lab["r"] + 4 + 10  # room for ref/value text
        self.ymin = min(ys) - lab["t"] - 4
        self.ymax = max(ys) + lab["b"] + 4
        self.x = self.y = 0.0


def place(items, max_width=520.0, x0=20.0, y0=30.0):
    x, y, row_h = x0, y0, 0.0
    for it in items:
        w, h = it.xmax - it.xmin, it.ymax - it.ymin
        if x + w > x0 + max_width and x > x0:
            x, y, row_h = x0, y + row_h, 0.0
        it.x, it.y = snap(x - it.xmin), snap(y - it.ymin)
        x += w
        row_h = max(row_h, h)
    return y + row_h


PAPERS = [("A3", 420, 297), ("A2", 594, 420), ("A1", 841, 594), ("A0", 1189, 841)]


# ---------------------------------------------------------------------------
# Schematic writers
# ---------------------------------------------------------------------------
def symbol_instance(it: Item, sheet_path: str, part: dict | None):
    ref = it.ref
    at = [S("at"), num(it.x), num(it.y), num(0)]
    s = [S("symbol"), [S("lib_id"), it.lib_id], at, [S("unit"), num(1)],
         [S("exclude_from_sim"), S("no")],
         [S("in_bom"), S("yes" if (part is None or part["in_bom"]) and not it.is_flag else "no")],
         [S("on_board"), S("no" if it.is_flag else "yes")],
         [S("dnp"), S("yes" if part is not None and part.get("dnp") else "no")],
         [S("uuid"), uid("sym", ref)]]

    def prop(k, v, dx, dy, hide):
        return [S("property"), k, v, [S("at"), num(it.x + dx), num(it.y + dy), num(0)],
                effects(hide=hide, justify="left")]

    if it.is_flag:
        s += [prop("Reference", ref, 1.5, 3.0, True), prop("Value", "PWR_FLAG", 1.5, -3.0, False),
              prop("Footprint", "", 0, 0, True), prop("Datasheet", "", 0, 0, True),
              prop("Description", "", 0, 0, True)]
    else:
        xr = max(p[0] for p in it.pins.values()) if it.pins else 0
        dx = max(xr, 0) + 1.5 if max(abs(p[0]) for p in it.pins.values()) > 3 else 2.5
        ys = [-p[1] for p in it.pins.values()]
        top = min(ys) if ys else 0
        s += [prop("Reference", ref, dx, top - 1.5 if dx > 3 else -1.27, False),
              prop("Value", part["value"], dx, (top + 1.0) if dx > 3 else 1.27, False),
              prop("Footprint", part["footprint"], 0, 0, True), prop("Datasheet", "", 0, 0, True),
              prop("Description", part["Note"], 0, 0, True)]
        for k in ("MPN", "Manufacturer", "ES_PN", "Status", "Note"):
            s.append(prop(k, str(part[k]), 0, 0, True))
    for nb in sorted(it.pins, key=lambda n: (len(n), n)):
        s.append([S("pin"), nb, [S("uuid"), uid("pin", ref, nb)]])
    s.append([S("instances"), [S("project"), PROJECT,
                               [S("path"), sheet_path, [S("reference"), ref], [S("unit"), num(1)]]]])
    return s


def global_label(net, x, y, ang, key):
    just = "left" if ang in (0, 90) else "right"
    return [S("global_label"), net, [S("shape"), S("passive")], [S("at"), num(x), num(y), num(ang)],
            [S("fields_autoplaced"), S("yes")], effects(justify=just), [S("uuid"), uid("gl", key)],
            [S("property"), "Intersheetrefs", "${INTERSHEET_REFS}", [S("at"), num(x), num(y), num(0)],
             effects(hide=True, justify=just)]]


def text_note(text, x, y, key, size=1.5):
    return [S("text"), text, [S("exclude_from_sim"), S("no")], [S("at"), num(x), num(y), num(0)],
            effects(justify="left top", size=size), [S("uuid"), uid("txt", key)]]


SHEET_NOTES = {
    "power": [
        "STATUS: PROPOSED - not frozen (G6 open). Option C power tree (reports/power_tree_trade_study.md).",
        "CELL: a PROTECTED 18650 (or a verified 1-cell protection IC) is REQUIRED - BLOCKED pending sourcing (owner",
        "  ruling 2026-12-16). UVLO + PTC + fuse + reverse FET are additional system protection, NOT Li-ion protection.",
        "Bench supply 3.7 V (<= 5.5 V) injected at the battery port; S1 break-before-make BENCH/OFF/BATT. Program with S1 = OFF.",
        "UVLO senses VIN_SYS (after S1): bench and battery mode; PTC/FET drop (<= 0.29 V) may trip it early.",
        "LP3470: 3.08 V +/-1 %, hysteresis only 35 mV typ (not the 3.0/3.3 V target); tRP = 200 ms (100 nF); pull-up 10k.",
        "LDO_RF input: bead + 10 uF + 47 uF/0.15 Ohm damping branch (power_rail_simulation.md); 47u/0.15R ES parts found.",
        "Custom symbols: MCP1642B-50 (DS20005253A Table 3-1), LP3470 (SNVS003G p.3), SS-23-832C (ES drawing), MMTL431A (Diotec R1 K2 A3).",
        "PA LDO choice: MCP1702-3.3 (PA ~35 mA). Rails: 5V0 / 3V3_RF (ADF4351+TCXO only) / 3V3_LOGIC / 3V3_PA separate.",
    ],
    "mcu_interface": [
        "STATUS: PROPOSED. Pin map = firmware/README.md FW 0.1.0. Nano: ATmega328P Nano v3 footprint kept;",
        "  the ES 'B0003' board (page says ATmega328PB) is NOT assumed compatible (RK-34): bootloader/clock/pins/timers to check.",
        "HW-FW-1: 10k pull-downs on CE, LE (both sides of U_LVL), KEY_GATE, ENV_PWM, LD_5V, MUXOUT_5V; CLK/DATA inputs held low.",
        "KEY_GATE (D4): hard key-off via D_KG1 (rf_chain): KEY_GATE low clamps V_CTL to ~0.65 V -> shunts on, key OFF.",
        "JP_5V: remove while programming over USB (USB back-feed isolation) and use for Nano current measurement.",
    ],
    "pll": [
        "STATUS: PROPOSED. Loop filter ES-B (ECR-007): C1 2x2.2n, R2 232, C2 100n PEN || 47n C0G, R3 1.62k, C3 680p.",
        "TCXO -> REFin: 10 nF + 10 kOhm (FITTED) + 10 nF is a PROPOSED design decision, NOT electrically verified",
        "  REFin: 100 kOhm dc, 10 pF (Rev.B Table 1/5) -> AC load 10k||100k = 9.1 kOhm; level margin 0.1 V p-p.",
        "TCXO within 5 mm of REFin; keep REF_LOAD node capacitance <= 1 pF; total load <= 11 pF.",
        "RF outputs (Rev.B p.28 Fig.37 topology): 51 Ohm pull-up to VVCO + 1 nF C0G block on RFOUTA+/-, RFOUTB+/-;",
        "  RFOUTA+ -> RF1; RFOUTA-, RFOUTB+/- (aux disabled in R4) terminated identically into 51 Ohm (p.14).",
        "TEMP/VCOM/VREF 100 nF, supplies 100 nF + 10 pF: no values in Rev.B -> PROPOSED. EP to GND. RSET 5.1 kOhm.",
        "PDBRF: 10 kOhm pull-up to 3V3_RF (mute pin unused). SW (fast-lock) pin unused -> NC.",
    ],
    "rf_chain": [
        "STATUS: PROPOSED. RF1 -> BPF-ES -> RF2 -> pi pad (select-on-test ~3.5 dB) -> RF3 -> double-pi switch -> RF4",
        "  -> PA (2SC3355, install TBD by TA) -> RF4P -> LPF-C7E (ECR-012) -> RF5 -> J_ANT (R-06 measurement plane). All 50 Ohm.",
        "Switch P0.2 (switch_pa_es_retune.md): V_A = 5V0, V_SH = V_A - 2 x 1N4148W, A' island, 4.7k pull-ups, 22 Ohm ballasts.",
        "Driver: ENV_PWM -> 330/470n -> 2.2k/330n -> V_CTL (2.2k to 5V0, 1k to GND); Q2 ref 1.2k/680; Re 10; tail 49.9.",
        "Layout notes: ground via pair at every shunt part; fenced short RF path; LPF last before J_ANT.",
    ],
}


def build(share: Path, outdir: Path):
    libs = Libs(share)
    root_uuid = uid("sheet", "root")
    sheet_uuids = {name: uid("sheet", name) for name in spec.SHEETS}

    # pin -> net per ref
    pinnet = {}
    for net, nodes in spec.NETS.items():
        for n in nodes:
            ref, pin = n.split(".")
            pinnet.setdefault(ref, {})[pin] = net

    lib_cache = {}

    def lib_sym(lib_id):
        if lib_id not in lib_cache:
            lib_cache[lib_id] = libs.flat(lib_id)
        return lib_cache[lib_id]

    # verify every pin is either connected or NC; collect pin types per net
    net_types = {}
    for ref, p in spec.PARTS.items():
        pins = Libs.pins(lib_sym(p["lib_id"]))
        conn = pinnet.get(ref, {})
        ncs = {n.split(".")[1] for n in spec.NO_CONNECT if n.split(".")[0] == ref}
        for nb in conn:
            if nb not in pins:
                raise SystemExit(f"{ref}: pin {nb} not in symbol {p['lib_id']}")
        missing = set(pins) - set(conn) - ncs
        if missing:
            raise SystemExit(f"{ref}: pins {sorted(missing)} neither connected nor NC")
        for nb, net in conn.items():
            net_types.setdefault(net, set()).add(pins[nb][3])
    flag_nets = [n for n, t in net_types.items() if "power_in" in t and "power_out" not in t]
    flag_nets.sort(key=lambda n: list(spec.NETS).index(n))
    # put each PWR_FLAG on the sheet where the net's first node lives
    flags = {}
    for i, net in enumerate(flag_nets, start=1):
        first_ref = spec.NETS[net][0].split(".")[0]
        flags.setdefault(spec.PARTS[first_ref]["sheet"], []).append((f"#FLG{i:02d}", net))

    outdir.mkdir(parents=True, exist_ok=True)
    pages = {}
    for page_no, (sheet, title) in enumerate(spec.SHEETS.items(), start=2):
        items = []
        for ref, p in spec.PARTS.items():
            if p["sheet"] == sheet:
                items.append(Item(ref, p["lib_id"], lib_sym(p["lib_id"]), pinnet.get(ref, {})))
        for fref, net in flags.get(sheet, []):
            items.append(Item(fref, "power:PWR_FLAG", lib_sym("power:PWR_FLAG"), {"1": net}, True, net))
        notes = SHEET_NOTES.get(sheet, [])
        bottom = place(items, y0=30.0 + 4.0 * len(notes))
        width_needed = max(it.x + it.xmax for it in items) + 20
        paper = next(((n, w, h) for n, w, h in PAPERS if w >= width_needed and h >= bottom + 20), None)
        paper_sexpr = [S("paper"), paper[0]] if paper else [S("paper"), "User", num(width_needed), num(bottom + 20)]
        path = f"/{root_uuid}/{sheet_uuids[sheet]}"
        body = [S("kicad_sch"), [S("version"), S(str(SCH_VERSION))], [S("generator"), "eeschema"],
                [S("generator_version"), "10.0"], [S("uuid"), sheet_uuids[sheet]], paper_sexpr,
                [S("title_block"), [S("title"), f"cw_tx - {title}"], [S("date"), "2026-12-16"],
                 [S("rev"), "S0.1 PROPOSED"], [S("company"), "Student CubeSat CW transmitter (educational)"],
                 [S("comment"), num(1), "Generated by hardware/cw_tx/gen_schematic.py from netlist_spec.py - do not hand-edit"],
                 [S("comment"), num(2), "G6 schematic review: reports/schematic_review_G6.md"]]]
        used = sorted({it.lib_id for it in items})
        body.append([S("lib_symbols")] + [lib_sym(l) for l in used])
        for k, line in enumerate(notes):
            body.append(text_note(line, 20.0, 18.0 + 4.0 * k, f"{sheet}-note-{k}"))
        for it in items:
            for nb, (px, py, pa, _) in sorted(it.pins.items()):
                x, y = it.x + px, it.y - py
                net = it.pinmap.get(nb)
                if net is not None:
                    body.append(global_label(net, x, y, label_angle(pa), f"{sheet}/{it.ref}.{nb}"))
                else:
                    body.append([S("no_connect"), [S("at"), num(x), num(y)], [S("uuid"), uid("nc", it.ref, nb)]])
        for it in items:
            body.append(symbol_instance(it, path, None if it.is_flag else spec.PARTS[it.ref]))
        body.append([S("embedded_fonts"), S("no")])
        (outdir / f"{sheet}.kicad_sch").write_text(dump(body) + "\n", encoding="utf-8", newline="\n")
        pages[sheet] = page_no

    # root sheet
    root = [S("kicad_sch"), [S("version"), S(str(SCH_VERSION))], [S("generator"), "eeschema"],
            [S("generator_version"), "10.0"], [S("uuid"), root_uuid], [S("paper"), "A3"],
            [S("title_block"), [S("title"), "cw_tx - 146.850 MHz CW transmitter (student CubeSat, educational)"],
             [S("date"), "2026-12-16"], [S("rev"), "S0.1 PROPOSED"],
             [S("company"), "Student CubeSat CW transmitter"],
             [S("comment"), num(1), "Generated by hardware/cw_tx/gen_schematic.py - connectivity by global labels"],
             [S("comment"), num(2), "Status: PROPOSED, G6 not passed; no PCB layout"]],
            [S("lib_symbols")]]
    root_notes = [
        "cw_tx schematic S0.1 (PROPOSED). Sheets: power, mcu_interface, pll, rf_chain.",
        "Connectivity: global labels on pins (net names per ICD P0.3). Spec: hardware/cw_tx/netlist_spec.py.",
        "ERC passing is NOT sufficient: pin-to-pin datasheet verification table in reports/schematic_review_G6.md.",
        "Single MCU (Arduino Nano), no RF modules (R-10). ADF4351 bare IC (ECR-002).",
    ]
    for k, line in enumerate(root_notes):
        root.append(text_note(line, 20.0, 20.0 + 5.0 * k, f"root-note-{k}", size=2.0))
    for i, (sheet, title) in enumerate(spec.SHEETS.items()):
        x, y = 30.0 + i * 95.0, 80.0
        root.append([S("sheet"), [S("at"), num(x), num(y)], [S("size"), num(80), num(30)],
                     [S("exclude_from_sim"), S("no")], [S("in_bom"), S("yes")], [S("on_board"), S("yes")],
                     [S("dnp"), S("no")], [S("fields_autoplaced"), S("yes")],
                     [S("stroke"), [S("width"), num(0.1524)], [S("type"), S("solid")]],
                     [S("fill"), [S("color"), num(0), num(0), num(0), num(0)]],
                     [S("uuid"), sheet_uuids[sheet]],
                     [S("property"), "Sheetname", sheet, [S("at"), num(x), num(y - 0.7), num(0)],
                      effects(justify="left bottom")],
                     [S("property"), "Sheetfile", f"{sheet}.kicad_sch", [S("at"), num(x), num(y + 30.6), num(0)],
                      effects(justify="left top")],
                     [S("instances"), [S("project"), PROJECT,
                                       [S("path"), f"/{root_uuid}", [S("page"), str(pages[sheet])]]]]])
        root.append(text_note(title, x + 2, y + 5, f"root-sheet-{sheet}", size=1.8))
    root.append([S("sheet_instances"), [S("path"), "/", [S("page"), "1"]]])
    root.append([S("embedded_fonts"), S("no")])
    (outdir / f"{PROJECT}.kicad_sch").write_text(dump(root) + "\n", encoding="utf-8", newline="\n")

    # project file, library tables, custom library
    pro = {
        "meta": {"filename": f"{PROJECT}.kicad_pro", "version": 3},
        "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
        "sheets": [[root_uuid, "Root"]] + [[sheet_uuids[s], s] for s in spec.SHEETS],
        "text_variables": {},
        "boards": [],
        "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
    }
    (outdir / f"{PROJECT}.kicad_pro").write_text(json.dumps(pro, indent=2) + "\n", encoding="utf-8", newline="\n")
    write_custom_lib(outdir / f"{PROJECT}.kicad_sym")
    libs_used = sorted({p["lib_id"].split(":")[0] for p in spec.PARTS.values()} | {"power"})
    lines = ["(sym_lib_table", "  (version 7)"]
    for l in libs_used:
        uri = "${KIPRJMOD}/cw_tx.kicad_sym" if l == PROJECT else "${KICAD10_SYMBOL_DIR}/" + l + ".kicad_sym"
        lines.append(f'  (lib (name "{l}")(type "KiCad")(uri "{uri}")(options "")(descr ""))')
    lines.append(")")
    (outdir / "sym-lib-table").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    footprints.write(outdir)   # project-local footprints + fp-lib-table (S1-F1)
    return {"flags": flags, "pages": pages}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--kicad-share", type=Path, default=DEFAULT_SHARE)
    ap.add_argument("--out", type=Path, default=HERE)
    a = ap.parse_args(argv)
    info = build(a.kicad_share, a.out)
    print(f"wrote {a.out} ; PWR_FLAG nets: " + ", ".join(n for v in info["flags"].values() for _, n in v))


if __name__ == "__main__":
    main()
