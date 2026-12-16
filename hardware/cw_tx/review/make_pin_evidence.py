"""Build the owner pin-evidence images: datasheet drawing | KiCad symbol | KiCad footprint (+ nets).

Usage:  py hardware/cw_tx/review/make_pin_evidence.py

Reads, for each discrete part in the chain check (Message 8, reports/work_order.md):
  * the datasheet PDFs in research/datasheets/ (git-ignored; IDs in MANIFEST.md),
  * the KiCad 10 library symbol and footprint (pin/pad numbers read from the library files),
  * the KiCad-exported netlist hardware/cw_tx/review/cw_tx.net (symbol pin -> net, per instance).
Writes PNG composites and chain_check.md into review/pin_evidence/.

The checks printed here are SELF-CHECKS. Rows stay "self-checked, pending owner visual confirmation"
until the owner confirms the images.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
import pypdfium2 as pdfium  # noqa: E402
import pymupdf  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = HERE / "pin_evidence"
DS = ROOT / "research" / "datasheets"
sys.path.insert(0, str(HERE.parent))
from kicad_sexpr import find, find_all, parse  # noqa: E402

KICAD = Path(os.environ.get("KICAD_SHARE", Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/KiCad/10.0/share/kicad"))


# ---------------------------------------------------------------- library readers
def footprint_pads(lib: str, name: str):
    root = parse((KICAD / "footprints" / f"{lib}.pretty" / f"{name}.kicad_mod").read_text(encoding="utf-8"))[0]
    pads = {}
    for p in find_all(root, "pad"):
        at, size = find(p, "at"), find(p, "size")
        pads[str(p[1])] = (float(at[1]), float(at[2]), float(size[1]), float(size[2]))
    return pads


def symbol_pins(lib: str, name: str):
    root = parse((KICAD / "symbols" / f"{lib}.kicad_sym").read_text(encoding="utf-8"))[0]
    syms = {str(s[1]): s for s in find_all(root, "symbol")}
    s = syms[name]
    while not any(find_all(u, "pin") for u in find_all(s, "symbol")) and find(s, "extends"):
        s = syms[str(find(s, "extends")[1])]           # derived symbol: pins live in the parent
    pins = {}
    for unit in find_all(s, "symbol"):
        for p in find_all(unit, "pin"):
            pins[str(find(p, "number")[1])] = str(find(p, "name")[1])
    return pins


def netlist_nodes(refs):
    root = parse((HERE / "cw_tx.net").read_text(encoding="utf-8"))[0]
    fp = {}
    for c in find_all(find(root, "components"), "comp"):
        fp[str(find(c, "ref")[1])] = str((find(c, "footprint") or [None, ""])[1])
    nodes = {}
    for n in find_all(find(root, "nets"), "net"):
        name = str(find(n, "name")[1]).lstrip("/")
        for x in find_all(n, "node"):
            ref = str(find(x, "ref")[1])
            if ref in refs:
                func = find(x, "pinfunction")
                nodes.setdefault(ref, {})[str(find(x, "pin")[1])] = (name, str(func[1]) if func else "")
    return {r: (fp.get(r, ""), nodes.get(r, {})) for r in refs}


# ---------------------------------------------------------------- image helpers
def pdf_crop(pdf: Path, page: int, box, scale=4.0) -> Image.Image:
    """box = (x0, y0, x1, y1) as fractions of the page."""
    img = pdfium.PdfDocument(str(pdf))[page - 1].render(scale=scale).to_pil().convert("RGB")
    w, h = img.size
    return img.crop((int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h)))


def svg_png(svg: Path, zoom=6.0) -> Image.Image:
    doc = pymupdf.open(str(svg))
    pix = doc[0].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    bg = Image.new("RGB", img.size, "white")
    diff = Image.eval(Image.composite(img, bg, Image.new("L", img.size, 255)), lambda v: 255 - v)
    bbox = diff.convert("L").point(lambda v: 255 if v > 8 else 0).getbbox()
    return img.crop(bbox) if bbox else img


def fig_png(fig) -> Image.Image:
    p = OUT / "_tmp_fig.png"
    fig.savefig(p, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    img = Image.open(p).convert("RGB")
    img.load()
    p.unlink()
    return img


def compose(panels, title: str, path: Path, height=560):
    font = _font(26)
    small = _font(20)
    scaled = []
    for cap, im in panels:
        r = height / im.height
        scaled.append((cap, im.resize((max(1, int(im.width * r)), height))))
    pad = 24
    width = sum(im.width for _, im in scaled) + pad * (len(scaled) + 1)
    canvas = Image.new("RGB", (width, height + 150), "white")
    d = ImageDraw.Draw(canvas)
    d.text((pad, 12), title, fill="black", font=font)
    x = pad
    for cap, im in scaled:
        canvas.paste(im, (x, 60))
        d.rectangle((x - 2, 58, x + im.width + 1, 61 + height), outline=(150, 150, 150))
        y = 70 + height
        for line in cap.split("\n"):
            d.text((x, y), line, fill="black", font=small)
            y += 24
        x += im.width + pad
    canvas.save(path)


def _font(size):
    for f in ("arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def rot_cw(x, y):
    """Rotate a KiCad footprint (y down) by 90 deg so its left column ends up at the bottom."""
    return y, -x


# ---------------------------------------------------------------- AO3401 (SOT-23)
def ao3401(lines):
    pads = footprint_pads("Package_TO_SOT_SMD", "SOT-23")
    pins = symbol_pins("Transistor_FET", "AO3401A")
    inst = netlist_nodes(["Q_REV1", "Q_REV2"])
    fig, ax = plt.subplots(figsize=(5.2, 5.2))
    # AOS PO-00001 body (D 2.90 x E1 1.60) and recommended land pattern (0.80 x 0.80, +/-0.95, rows 2.40 apart)
    ax.add_patch(Rectangle((-1.45, -0.8), 2.9, 1.6, fill=False, ls="--", ec="gray"))
    for cx, cy in ((-0.95, -1.2), (0.95, -1.2), (0, 1.2)):
        ax.add_patch(Rectangle((cx - 0.4, cy - 0.4), 0.8, 0.8, fill=False, ls=":", ec="tab:green", lw=1.5))
    ax.plot([-1.2], [-0.5], "o", color="gray", ms=6)                # dot next to G, as in the AOS top view
    for num, (x, y, sx, sy) in pads.items():
        rx, ry = rot_cw(x, y)
        w, h = sy, sx                                                    # rotated size
        ax.add_patch(Rectangle((rx - w / 2, -ry - h / 2), w, h, color="tab:red", alpha=0.55))
        nets = " / ".join(inst[r][1].get(num, ("?",))[0] for r in ("Q_REV1", "Q_REV2"))
        ax.text(rx, -ry, num, ha="center", va="center", fontsize=14, weight="bold")
        ax.text(rx, -ry + (-0.75 if -ry < 0 else 0.75), f"{pins.get(num, '?')}\n{nets}", ha="center",
                va="center", fontsize=7.5)
    ax.set_xlim(-2.4, 2.4), ax.set_ylim(-2.4, 2.4), ax.set_aspect("equal"), ax.grid(alpha=0.3)
    ax.set_title("KiCad SOT-23 pads (red, rotated to AOS top view)\n"
                 "grey dash: AOS body; green dot: AOS land pattern", fontsize=8)
    fp_img = fig_png(fig)
    panels = []
    if (DS / "AO3401.pdf").exists():
        panels.append(("DS-11 AO3401 Rev 6.1 p.1\n(top view: D alone, G at dot)",
                       Image.open(OUT / "AO3401_DS11_p1_SOT23_views.png").convert("RGB")))
    if (DS / "AOS_SOT23_PO-00001_vN.pdf").exists():
        panels.append(("DS-18 AOS PO-00001 ver. N\n(outline + land; no pin numbers)",
                       pdf_crop(DS / "AOS_SOT23_PO-00001_vN.pdf", 1, (0.05, 0.16, 0.66, 0.80), scale=3)))
    panels.append((f"KiCad Transistor_FET:AO3401A\npins {pins}", svg_png(OUT / "AO3401A_unit1.svg")))
    panels.append(("KiCad Package_TO_SOT_SMD:SOT-23\n+ nets Q_REV1 / Q_REV2 (cw_tx.net)", fp_img))
    compose(panels, "AO3401 chain: datasheet -> symbol -> footprint -> net  "
            "(self-checked, pending owner visual confirmation)", OUT / "AO3401_chain.png")

    lines.append("## AO3401 (Q_REV1, Q_REV2): SOT-23\n")
    lines.append(f"- Symbol `Transistor_FET:AO3401A` pins (KiCad library): {pins}")
    lines.append("- Footprint `Package_TO_SOT_SMD:SOT-23` pads (x, y, w, h mm): "
                 + "; ".join(f"{k}: {v}" for k, v in pads.items()))
    for r in ("Q_REV1", "Q_REV2"):
        fp, nodes = inst[r]
        lines.append(f"- {r}: footprint `{fp}`; " + ", ".join(f"pin {k} ({v[1]}) -> {v[0]}" for k, v in sorted(nodes.items())))
    ok = pins == {"1": "G", "2": "S", "3": "D"}
    lines.append(f"- Self-check: symbol 1=G, 2=S, 3=D: **{'consistent' if ok else 'MISMATCH'}** with the DS-11 top view "
                 "(D is the single lead; G is at the pin-1 dot; S is the other lead on the two-lead side) when the "
                 "footprint is rotated so pad 3 is the single lead (pads 1 and 2 at e1 = 1.90 mm, DS-18).")
    lines.append("- Limitation: no AOS document gives pin **numbers** (DS-11 p.1, DS-12 p.1, DS-18 PO-00001 ver. N, "
                 "DS-19 tape/reel). Numbering 1=G/2=S/3=D rests on the JEDEC SOT-23 (TO-236) convention plus the "
                 "named top view. Status: **self-checked, pending owner visual confirmation**.")
    lines.append("- Land pattern (layout, G7): KiCad pads 1.475 x 0.60 mm, centres 1.875 mm apart across the body, "
                 "outer edge 1.675 mm from centre; AOS recommends 0.80 x 0.80 mm at 2.40 mm. Lead tips E/2 = "
                 "1.30-1.50 mm and lead width b 0.30-0.50 mm (DS-18 table) fall inside the KiCad pads. Not a pin "
                 "issue; note for G7.\n")


# ---------------------------------------------------------------- 1N4148W (SOD-123F)
def n4148w(lines):
    refs = ["D_SW1", "D_SW2", "D_SW3", "D_SW4", "D_SW5", "D_SH1", "D_SH2", "D_KG1"]
    pads = footprint_pads("Diode_SMD", "D_SOD-123F")
    generic = footprint_pads("Diode_SMD", "D_SOD-123")
    pins = symbol_pins("Diode", "1N4148W")
    inst = netlist_nodes(refs)
    fig, ax = plt.subplots(figsize=(6.2, 4.0))
    # Diotec DS-05 p.2: body 2.7 x 1.6, overall 3.8 (+0.2/-0.4), lead width 0.6; band at the left in the top view
    ax.add_patch(Rectangle((-1.35, -0.8), 2.7, 1.6, fill=False, ls="--", ec="gray"))
    ax.add_patch(Rectangle((-1.35, -0.8), 0.18, 1.6, color="gray", alpha=0.6))
    for sgn in (-1, 1):
        ax.add_patch(Rectangle((min(sgn * 1.35, sgn * 1.9), -0.3), 0.55, 0.6, fill=False, ec="gray", ls="--"))
        ax.add_patch(Rectangle((min(sgn * 1.35, sgn * 2.0), -0.35), 0.65, 0.7, fill=False, ec="tab:purple", ls=":"))
    for num, (x, y, sx, sy) in pads.items():
        ax.add_patch(Rectangle((x - sx / 2, -y - sy / 2), sx, sy, color="tab:red", alpha=0.5))
        ax.text(x, 0, num, ha="center", va="center", fontsize=14, weight="bold")
        ax.text(x, -1.05, f"pad {num} = {pins.get(num, '?')}", ha="center", fontsize=8)
    for num, (x, y, sx, sy) in generic.items():
        ax.add_patch(Rectangle((x - sx / 2, -y - sy / 2), sx, sy, fill=False, ec="tab:blue", ls="-.", lw=0.8))
    ax.set_xlim(-2.6, 2.6), ax.set_ylim(-1.4, 1.2), ax.set_aspect("equal"), ax.grid(alpha=0.3)
    ax.set_title("KiCad D_SOD-123F pads (red) vs Diotec body/band (grey) and max lead (purple dot);\n"
                 "blue dash-dot: generic D_SOD-123 pads (NOT used)", fontsize=7.5)
    fp_img = fig_png(fig)
    fig, ax = plt.subplots(figsize=(4.2, 4.0))
    ax.axis("off")
    rows = [[r, inst[r][0].split(":")[-1], inst[r][1].get("1", ("?", ""))[0], inst[r][1].get("2", ("?", ""))[0]] for r in refs]
    t = ax.table(cellText=rows, colLabels=["ref", "footprint", "pin 1 (K) net", "pin 2 (A) net"], loc="center")
    t.auto_set_font_size(False), t.set_fontsize(8), t.scale(1, 1.4)
    net_img = fig_png(fig)
    panels = []
    if (DS / "1n4148w.pdf").exists():
        panels.append(("DS-05 p.1: band = cathode\n(3D view + symbol)", Image.open(OUT / "1N4148W_DS05_p1_SOD123F_views.png").convert("RGB")))
        panels.append(("DS-05 p.2 'Dimensions [mm]'\n(double line at left = band? NOT labelled)",
                       pdf_crop(DS / "1n4148w.pdf", 2, (0.09, 0.36, 0.64, 0.59))))
    panels.append((f"KiCad Diode:1N4148W\npins {pins}", svg_png(OUT / "1N4148W_unit1.svg")))
    panels.append(("KiCad Diode_SMD:D_SOD-123F\npad 1 left = band side", fp_img))
    panels.append(("cw_tx.net, all 8 instances", net_img))
    compose(panels, "1N4148W chain: datasheet -> symbol -> footprint -> net  "
            "(self-checked, pending owner visual confirmation)", OUT / "1N4148W_chain.png")

    lines.append("## 1N4148W (8 instances): SOD-123F\n")
    lines.append(f"- Symbol `Diode:1N4148W` pins (KiCad library): {pins}")
    lines.append("- Footprint `Diode_SMD:D_SOD-123F` pads: " + "; ".join(f"{k}: {v}" for k, v in pads.items())
                 + "; generic `D_SOD-123` (not used): " + "; ".join(f"{k}: {v}" for k, v in generic.items()))
    bad = []
    for r in refs:
        fp, nodes = inst[r]
        if fp != "Diode_SMD:D_SOD-123F" or nodes.get("1", ("", ""))[1].split("_")[0] != "K":
            bad.append(r)
        lines.append(f"- {r}: `{fp}`; " + ", ".join(f"pin {k} ({v[1]}) -> {v[0]}" for k, v in sorted(nodes.items())))
    lines.append(f"- Self-check, all 8: footprint is SOD-123F and pin 1 = K: **{'consistent' if not bad else 'MISMATCH ' + str(bad)}**. "
                 "KiCad pad 1 is on the side of the footprint's cathode mark (fab-layer bar and silk pin-1 line at "
                 "negative x), which is where the band must be placed at assembly. DS-05 p.1 identifies the band as the cathode (3D view next to the diode symbol); the p.2 outline shows a double line at one end of the top view but does not label it, so the p.2 drawing is not used as polarity evidence.")
    lines.append("- SOD-123F vs generic SOD-123 (owner addition, Message 10): DS-05 p.2 gives body 2.7 +/-0.1 x 1.6 +/-0.1 mm, "
                 "overall length 3.8 +0.2/-0.4 mm (3.4-4.0), lead width 0.6 +/-0.1 mm, flat leads. The KiCad "
                 "`D_SOD-123F` pads (1.1 x 1.1 mm at +/-1.4 mm, span 0.85-1.95 mm from centre) cover the lead foot "
                 "(1.35 to 1.70-2.00 mm). Generic `D_SOD-123` pads sit at +/-1.65 mm (0.9 x 1.2 mm) and are not "
                 "used. Diotec gives **no recommended land pattern**; at the maximum overall length (4.0 mm) the lead "
                 "end is 0.05 mm beyond the pad edge (no toe fillet). Land-pattern adequacy is a **G7 layout "
                 "condition**, not a pin issue. DS-05 note 2: Rth 312 K/W assumes 3 mm^2 copper per terminal; the KiCad "
                 "pad is 1.21 mm^2. Highest DC current here is the ~22 mA ON current of the series switch diodes (reports/switch_pa_es_retune.md): P ~ 22 mA x 0.855 V (DS-05 p.2 VF max at 10 mA, < 1 V at 50 mA) ~ 19-22 mW, far below Ptot 400 mW, so the smaller pad is not a thermal issue.")
    lines.append("- Status: **self-checked, pending owner visual confirmation**.\n")


def main():
    OUT.mkdir(exist_ok=True)
    lines = ["# Pin-evidence chain check (datasheet -> KiCad symbol -> KiCad footprint -> net)\n",
             "Generated by `py hardware/cw_tx/review/make_pin_evidence.py`. Self-checks only: every row stays "
             "**self-checked, pending owner visual confirmation** until the owner looks at the PNGs in this folder.\n"]
    ao3401(lines)
    n4148w(lines)
    (OUT / "chain_check.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
