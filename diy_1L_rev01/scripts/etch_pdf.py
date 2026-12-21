"""DIY_Etch_1to1_A4.pdf — 3 pages at exactly 1:1 on A4 (210 x 297 mm) + 100.0 mm calibration ruler.

p1 Toner transfer: B.Cu seen from the component side (NOT mirrored on paper -> ironed face-down it
   lands correctly on the copper), white drill-centre dots.
p2 UV photoresist film: B.Cu mirrored horizontally.
p3 Component placement guide: F.SilkS 1:1 over a faint copper shadow, drill table, pinout warnings.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import PathPatch, Rectangle, Circle

from common import ROOT
from render import ppath

plt.rcParams["font.family"] = ["Tahoma", "DejaVu Sans"]
MM_IN = 1 / 25.4
A4 = (210.0, 297.0)
PX, PY = 9.0, 38.0                      # panel origin on the page
GAP = 4.0                               # saw margin between boards (template 4-6 mm)
LAYOUT = {  # project: (x, y) inside the panel
    "mod2_rf_chain": (0.0, 0.0),
    "mod1_power_mcu_clock": (0.0, 76.0 + GAP),
    "mod3_lpf": (100.0 + GAP, 76.0 + GAP),
}
FR4 = (200.0, 150.0)


def load():
    out = {}
    for p, (x, y) in LAYOUT.items():
        g = json.loads((ROOT / p / "geom.json").read_text())
        x0, y0, x1, y1 = g["edge"]
        out[p] = (g, PX + x - x0, PY + y - y0, (x1 - x0, y1 - y0))
    return out


def page(pdf, draw):
    fig = plt.figure(figsize=(A4[0] * MM_IN, A4[1] * MM_IN))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, A4[0])
    ax.set_ylim(A4[1], 0)
    ax.set_aspect("equal")
    ax.axis("off")
    draw(ax)
    pdf.savefig(fig)
    plt.close(fig)


def ruler(ax, x0=9.0, y0=268.0):
    ax.plot([x0, x0 + 100], [y0, y0], color="k", lw=0.6)
    for i in range(101):
        h = 4 if i % 10 == 0 else (2.5 if i % 5 == 0 else 1.5)
        ax.plot([x0 + i, x0 + i], [y0, y0 - h], color="k", lw=0.25)
        if i % 10 == 0:
            ax.text(x0 + i, y0 - 5, str(i), ha="center", va="bottom", fontsize=5)
    ax.text(x0 + 102, y0 - 1, "100.0 mm — วัดด้วยไม้บรรทัด/เวอร์เนียร์ ต้องได้ 100.0 mm พอดี (พิมพ์ Actual size 100%)",
            fontsize=6, va="center")


def frame(ax, mirror=False):
    # FR-4 sheet outline (15 x 20 cm) and the panel bounding box
    ax.add_patch(Rectangle((PX - 4, PY), FR4[0], FR4[1], fill=False, lw=0.3, ls=(0, (4, 3)), color="#888"))
    ax.text(PX - 4, PY - 2, "ขอบแผ่น FR-4 15 × 20 cm (เส้นประ) — เส้นทึบบาง = แนวตัดบอร์ด, ระยะเผื่อเลื่อย 4 mm",
            fontsize=5.5, color="#555")


def draw_copper(ax, data, color, mirror=False, alpha=1.0, drills=True, outline=True):
    mx = PX + 96.0 if mirror else None     # mirror about the panel centre (panel width 192)
    for p, (g, dx, dy, (w, h)) in data.items():
        pp = ppath(g["B.Cu"], dx, dy, mx)
        if pp is not None:
            ax.add_patch(PathPatch(pp, facecolor=color, edgecolor="none", alpha=alpha, zorder=2))
        x0, y0 = g["edge"][0] + dx, g["edge"][1] + dy
        if outline:
            xr = x0 if mx is None else 2 * mx - x0 - w
            ax.add_patch(Rectangle((xr, y0), w, h, fill=False, lw=0.15, color="k", zorder=3))
        if drills:
            for (x, y, d) in g["drills"]:
                xx = x + dx if mx is None else 2 * mx - (x + dx)
                ax.add_patch(Circle((xx, y + dy), 0.3, color="white", zorder=4))


def main():
    data = load()
    out = ROOT / "outputs" / "DIY_Etch_1to1_A4.pdf"
    with PdfPages(out) as pdf:
        def p1(ax):
            ax.text(PX, 12, "หน้า 1/3  TONER TRANSFER — B.Cu (มองจากด้านอุปกรณ์, ไม่กลับด้านบนกระดาษ)", fontsize=10,
                    weight="bold")
            ax.text(PX, 18, "พิมพ์เลเซอร์ลงกระดาษมัน/กระดาษลอกลาย ด้วยขนาด 100% → วางคว่ำบนทองแดงแล้วรีด "
                            "จุดขาวกลางแพด = จุดนำศูนย์ดอกสว่าน", fontsize=6.5)
            ax.text(PX, 23, "CW TX 146.85 MHz DIY 1-layer rev0.1 — MOD2 (บน), MOD1 (ล่างซ้าย), MOD3 (ล่างขวา)",
                    fontsize=6.5)
            frame(ax)
            draw_copper(ax, data, "black")
            ruler(ax)
        page(pdf, p1)

        def p2(ax):
            ax.text(PX, 12, "หน้า 2/3  UV PHOTORESIST FILM — B.Cu กลับด้านแนวนอน (Mirror)", fontsize=10, weight="bold")
            ax.text(PX, 18, "พิมพ์ลงแผ่นใส (ด้านหมึกแนบกับแผ่น PCB ไวแสง) ขนาด 100% ดำ = ทองแดงที่เหลือ "
                            "(ใช้กับ resist ชนิด negative ให้พิมพ์กลับสีเอง)", fontsize=6.5)
            frame(ax)
            draw_copper(ax, data, "black", mirror=True)
            ruler(ax)
        page(pdf, p2)

        def p3(ax):
            ax.text(PX, 12, "หน้า 3/3  COMPONENT PLACEMENT GUIDE — มองจากด้านบน (ด้านอุปกรณ์) 1:1", fontsize=10,
                    weight="bold")
            ax.text(PX, 18, "อุปกรณ์ THT เสียบด้านบน (ไม่มีทองแดง) บัดกรีด้านล่าง ยกเว้น SMA edge-launch และ "
                            "Si5351A (MSOP-10) ที่บัดกรีบน B.Cu", fontsize=6.5)
            frame(ax)
            draw_copper(ax, data, "#c87533", alpha=0.22, drills=False)
            for p, (g, dx, dy, _) in data.items():
                pp = ppath(g["F.SilkS"], dx, dy)
                if pp is not None:
                    ax.add_patch(PathPatch(pp, facecolor="black", edgecolor="none", zorder=5))
                for (x, y, d) in g["drills"]:
                    ax.add_patch(Circle((x + dx, y + dy), d / 2, fill=False, lw=0.15, color="#444", zorder=4))
            # drill table
            cnt = Counter()
            for p, (g, *_ ) in data.items():
                for (_, _, d) in g["drills"]:
                    cnt[round(d, 2)] += 1
            y = 197
            ax.text(PX, y, "ตารางดอกสว่าน (รวมทุกโมดูล)", fontsize=7, weight="bold")
            use = {0.85: "C ดิสก์ / TO-92", 0.9: "R 1/4-1/2W, DO-35, LED, XTAL, CP, TO-39",
                   1.0: "Pico, header, DIP, trimmer, PPTC, test point", 1.1: "TO-220, DO-41, ขดลวด, RFC, สวิตช์",
                   1.3: "terminal block", 3.2: "รูน็อต M3"}
            for i, (d, n) in enumerate(sorted(cnt.items())):
                ax.text(PX, y + 4 + i * 3.4, f"Ø {d:.2f} mm  × {n:3d}   {use.get(d, '')}", fontsize=6)
            warn = [
                "คำเตือน Pinout (ตรวจกับ datasheet/ของจริงก่อนบัดกรี):",
                "• 2N5109 (TO-39): 1=E 2=B 3=C (มองจากใต้ขา, ขาใกล้แท็บ = E)",
                "• 2SC1970 (TO-220): 1=B 2=C(แท็บ) 3=E — ใช้ฉนวนรองฮีทซิงก์",
                "• 2N3904 (TO-92): E B C   • L78xx: IN GND OUT   • L78L33 (TO-92): OUT GND IN",
                "• 1N4148/1N5819/1N4735A: แถบ = K   • C อิเล็กโทรไลต์: ขา + ตามสัญลักษณ์",
                "• Si5351A: ขา 1 ตามจุดบนตัวถัง บัดกรีบนทองแดงก่อนอุปกรณ์อื่น",
                "• ขดลวดอากาศ: ลวด 0.5 mm, แกน 5 mm, จำนวนรอบตามป้าย แล้วจูนด้วย NanoVNA",
            ]
            for i, t in enumerate(warn):
                ax.text(PX + 92, y + i * 3.6, t, fontsize=6, weight="bold" if i == 0 else "normal")
            ruler(ax)
        page(pdf, p3)
    print(out)


if __name__ == "__main__":
    main()
