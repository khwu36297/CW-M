# -*- coding: utf-8 -*-
"""รายงานภาษาไทยแบบอ่านง่าย (DOCX, ฟอนต์ TH Sarabun PSK) อธิบายทุกขั้นตอนของงาน DIY 1-Layer rev 0.1

ใช้:  py report_th_docx.py      -> outputs/CW_TX_DIY_Report_TH.docx
แล้วแปลงเป็น PDF ด้วย Word (docx_to_pdf.ps1) เพื่อฝังฟอนต์และอัปเดตสารบัญ
ต้องมี: python-docx, pymupdf
"""
import csv
import json
import os
import re
import subprocess
import tempfile

import fitz  # pymupdf
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from pythainlp.tokenize import word_tokenize
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.opc.packuri import PackURI
from docx.opc.part import Part
from lxml import etree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "outputs", "CW_TX_DIY_Report_TH.docx")
FONT = "TH Sarabun PSK"
AUTHOR = "นายสรศักดิ์ เหล่าประไพพรรณ"  # printed in the header of every page
BODY_PT = 16
TABLE_PT = 14
ACCENT = RGBColor(0x1F, 0x3A, 0x5F)
IMG = tempfile.mkdtemp(prefix="cwrep_")

sim = json.load(open(os.path.join(ROOT, "sim", "rf_chain.json"), encoding="utf-8"))
filt = json.load(open(os.path.join(ROOT, "sim", "filters.json"), encoding="utf-8"))
bom_rows = list(csv.DictReader(open(os.path.join(ROOT, "outputs", "BOM.csv"), encoding="utf-8-sig")))


# ---------------------------------------------------------------- images
_SVG = {}  # png path -> svg path


def render(src, name, page=0, width=2200, clip_frac=None):
    d = fitz.open(os.path.join(ROOT, src))
    p = d[page]
    z = width / p.rect.width
    path = os.path.join(IMG, name)
    clip = None
    if clip_frac:
        r = p.rect
        clip = fitz.Rect(r.x0, r.y0 + r.height * clip_frac[0], r.x1, r.y0 + r.height * clip_frac[1])
    p.get_pixmap(matrix=fitz.Matrix(z, z), alpha=False, clip=clip).save(path)
    # vector twin for Word (keeps figures sharp in the PDF; the PNG is only the fallback)
    if src.startswith("sim/plots/"):  # matplotlib SVG: text already outlines, keeps its clip paths
        _SVG[path] = os.path.join(ROOT, src)
    else:  # text drawn as outlines so Word cannot swap fonts
        svg = p.get_svg_image(text_as_path=True)
        if clip_frac:
            h = p.rect.height * (clip_frac[1] - clip_frac[0])
            y = p.rect.height * clip_frac[0]
            svg = re.sub(r'viewBox="[^"]*"', f'viewBox="0 {y:.2f} {p.rect.width:.2f} {h:.2f}"', svg, count=1)
            svg = re.sub(r'height="[^"]*"', f'height="{h:.2f}"', svg, count=1)
        spath = path[:-4] + ".svg"
        open(spath, "w", encoding="utf-8").write(svg)
        _SVG[path] = spath
    return path


def proj(path):
    """sharp copy of a project figure: SVG plots re-rendered at high resolution, PCB previews re-drawn"""
    if path.startswith("sim/plots/") and path.endswith(".png"):
        return render(path[:-4] + ".svg", os.path.basename(path), width=3000)
    if path.endswith("_preview.png"):
        project = path.split("/")[0]
        dst = os.path.join(IMG, os.path.basename(path))
        sdst = dst[:-4] + ".svg"
        subprocess.run(["py", "-c", f"import render; render.preview({project!r}, 26, out=r'{dst}'); "
                                    f"render.preview({project!r}, 26, out=r'{sdst}')"],
                       cwd=os.path.dirname(os.path.abspath(__file__)), check=True)
        _SVG[dst] = sdst
        return dst
    return os.path.join(ROOT, path)


# ---------------------------------------------------------------- docx helpers
doc = Document()


def set_run_font(run, size=None, bold=None, color=None, italic=None):
    rpr = run._element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rf.set(qn(a), FONT)
    if size:
        run.font.size = Pt(size)
        szcs = rpr.find(qn("w:szCs"))
        if szcs is None:
            szcs = OxmlElement("w:szCs")
            rpr.append(szcs)
        szcs.set(qn("w:val"), str(int(size * 2)))
    if bold is not None:
        run.font.bold = bold
        bcs = rpr.find(qn("w:bCs"))
        if bcs is None:
            bcs = OxmlElement("w:bCs")
            rpr.append(bcs)
        bcs.set(qn("w:val"), "1" if bold else "0")
    if italic is not None:
        run.font.italic = italic
        ics = OxmlElement("w:iCs")
        ics.set(qn("w:val"), "1" if italic else "0")
        rpr.append(ics)
    if color is not None:
        run.font.color.rgb = color


def style_font(style, size, bold=False, color=None):
    style.font.name = FONT
    style.font.size = Pt(size)
    style.font.bold = bold
    if color is not None:
        style.font.color.rgb = color
    rpr = style.element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rf.set(qn(a), FONT)
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
        if rf.get(qn(a)) is not None:
            del rf.attrib[qn(a)]
    for tag, val in (("w:szCs", str(size * 2)), ("w:bCs", "1" if bold else "0")):
        el = rpr.find(qn(tag))
        if el is None:
            el = OxmlElement(tag)
            rpr.append(el)
        el.set(qn("w:val"), val)
    lang = rpr.find(qn("w:lang"))
    if lang is None:
        lang = OxmlElement("w:lang")
        rpr.append(lang)
    lang.set(qn("w:val"), "en-US")
    lang.set(qn("w:bidi"), "th-TH")


def setup_styles():
    st = doc.styles
    style_font(st["Normal"], BODY_PT)
    pf = st["Normal"].paragraph_format
    pf.space_after = Pt(6)
    pf.line_spacing = 1.05
    for name, size in (("Heading 1", 22), ("Heading 2", 19), ("Heading 3", 17)):
        s = st[name]
        style_font(s, size, bold=True, color=ACCENT)
        s.paragraph_format.space_before = Pt(14 if name == "Heading 1" else 10)
        s.paragraph_format.space_after = Pt(4)
        s.paragraph_format.keep_with_next = True
    # thin accent rule under every chapter title
    ppr = st["Heading 1"].element.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    bot = OxmlElement("w:bottom")
    for k, v in (("w:val", "single"), ("w:sz", "8"), ("w:space", "4"), ("w:color", "1F3A5F")):
        bot.set(qn(k), v)
    bdr.append(bot)
    ppr.append(bdr)
    st["Heading 1"].paragraph_format.space_after = Pt(10)
    style_font(st["Title"], 32, bold=True, color=ACCENT)
    style_font(st["List Bullet"], BODY_PT)
    style_font(st["Caption"], 14, color=RGBColor(0x40, 0x40, 0x40))
    for n in ("TOC 1", "TOC 2"):
        try:
            style_font(st[n], BODY_PT)
        except KeyError:
            pass


_THAI = re.compile(r"[\u0e00-\u0e7f]")


def thai_wrap(text):
    """Word on this machine has no Thai line breaking: put zero-width spaces between Thai words."""
    if not _THAI.search(text):
        return text
    toks = word_tokenize(text, engine="newmm", keep_whitespace=True)
    out = toks[:1]
    for a, b in zip(toks, toks[1:]):
        if a and b and _THAI.match(a[-1]) and _THAI.match(b[0]):
            out.append("\u200b")
        out.append(b)
    return "".join(out)


def add_inline(p, text, size=None, color=None):
    """text with **bold** segments"""
    parts = thai_wrap(text).split("**")
    for i, seg in enumerate(parts):
        if not seg:
            continue
        r = p.add_run(seg)
        set_run_font(r, size=size, bold=(i % 2 == 1), color=color)
    return p


def P(text, align=None, size=None, indent=False, color=None, after=None):
    p = doc.add_paragraph()
    if align == "c":
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif align == "j" or align is None:
        p.alignment = WD_ALIGN_PARAGRAPH.THAI_JUSTIFY
    if indent:
        p.paragraph_format.first_line_indent = Cm(1.0)
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    add_inline(p, text, size=size, color=color)
    return p


def H1(t, new_page=True):
    h = doc.add_heading(t, level=1)
    h.paragraph_format.page_break_before = new_page
    return h


def H2(t):
    return doc.add_heading(t, level=2)


def H3(t):
    return doc.add_heading(t, level=3)


def bullets(items):
    for it in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(2)
        add_inline(p, it)


def numbered(items, start=1):
    for i, it in enumerate(items, start):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(1.0)
        p.paragraph_format.first_line_indent = Cm(-0.7)
        p.paragraph_format.space_after = Pt(2)
        add_inline(p, f"{i}.\u00a0 " + it)


def shade(cell, hexcolor):
    tcpr = cell._element.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hexcolor)
    tcpr.append(shd)


def table(rows, widths_cm, header=True, size=TABLE_PT, zebra=True):
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for ri, row in enumerate(rows):
        tr = t.rows[ri]
        if ri == 0 and header:
            trpr = tr._tr.get_or_add_trPr()
            th = OxmlElement("w:tblHeader")
            th.set(qn("w:val"), "true")
            trpr.append(th)
        for ci, val in enumerate(row):
            c = tr.cells[ci]
            c.width = Cm(widths_cm[ci])
            c.paragraphs[0].paragraph_format.space_after = Pt(0)
            add_inline(c.paragraphs[0], str(val) if not (ri == 0 and header) else f"**{val}**",
                       size=size, color=RGBColor(0xFF, 0xFF, 0xFF) if (ri == 0 and header) else None)
            if ri == 0 and header:
                shade(c, "1F3A5F")
            elif zebra and ri % 2 == 0:
                shade(c, "EEF3F8")
    # keep each table on one page where it fits; header row repeats if it must split
    n = len(t.rows)
    for ri, tr in enumerate(t.rows):
        trpr = tr._tr.get_or_add_trPr()
        cs = OxmlElement("w:cantSplit")
        cs.set(qn("w:val"), "true")
        trpr.append(cs)
        if ri < n - 1 and n <= 12:
            for c in tr.cells:
                for para in c.paragraphs:
                    para.paragraph_format.keep_with_next = True
    # column widths on grid too
    grid = t._tbl.tblGrid
    for ci, gc in enumerate(grid.findall(qn("w:gridCol"))):
        gc.set(qn("w:w"), str(int(widths_cm[ci] * 567)))
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def note(text, fill="FFF4E0", title=None):
    t = doc.add_table(rows=1, cols=1)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    trpr = t.rows[0]._tr.get_or_add_trPr()
    cs = OxmlElement("w:cantSplit")
    cs.set(qn("w:val"), "true")
    trpr.append(cs)
    c = t.rows[0].cells[0]
    c.width = Cm(16)
    shade(c, fill)
    p = c.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    if title:
        add_inline(p, f"**{title}**  ")
    add_inline(p, text)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


_fig = [0]


def fig(path, width_cm, caption, new_page=False):
    _fig[0] += 1
    p = doc.add_paragraph()
    p.paragraph_format.page_break_before = new_page
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_after = Pt(0)
    run = p.add_run()
    run.add_picture(path, width=Cm(width_cm))
    if path in _SVG:
        attach_svg(run, _SVG[path])
    c = doc.add_paragraph(style="Caption")
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_inline(c, f"**รูปที่ {_fig[0]}** {caption}", size=14)
    return _fig[0]


def attach_svg(run, svg_path):
    """Add an SVG (Office 2016+ svgBlip) to the picture just inserted; the PNG stays as fallback."""
    _SVG_N[0] += 1
    part = Part(PackURI(f"/word/media/vector{_SVG_N[0]}.svg"), "image/svg+xml",
                open(svg_path, "rb").read(), doc.part.package)
    rid = doc.part.relate_to(part, RT.IMAGE)
    blip = run._r.findall(".//" + qn("a:blip"))[-1]
    ext_lst = OxmlElement("a:extLst")
    ext = OxmlElement("a:ext")
    ext.set("uri", "{96DAC541-7B7A-43D3-8B79-37D633B846F1}")
    svg_blip = etree.SubElement(ext, "{http://schemas.microsoft.com/office/drawing/2016/SVG/main}svgBlip",
                                nsmap={"asvg": "http://schemas.microsoft.com/office/drawing/2016/SVG/main"})
    svg_blip.set(qn("r:embed"), rid)
    ext_lst.append(ext)
    blip.append(ext_lst)


_SVG_N = [0]


def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def field(paragraph, instr):
    r = paragraph.add_run()
    set_run_font(r, size=14)
    for kind, txt in (("begin", None), (None, instr), ("separate", None), (None, "1"), ("end", None)):
        if kind:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), kind)
            r._element.append(el)
        elif txt == instr:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = instr
            r._element.append(el)
        else:
            el = OxmlElement("w:t")
            el.text = txt
            r._element.append(el)


def setup_section(sec, landscape=False):
    if landscape:
        sec.orientation = WD_ORIENT.LANDSCAPE
        sec.page_width, sec.page_height = Cm(29.7), Cm(21.0)
    else:
        sec.orientation = WD_ORIENT.PORTRAIT
        sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.5)
    sec.top_margin = Cm(2.3)
    sec.bottom_margin = Cm(2.0)
    sec.header_distance = Cm(1.0)
    sec.footer_distance = Cm(1.0)


def header_footer(sec):
    sec.different_first_page_header_footer = True
    grey = RGBColor(0x60, 0x60, 0x60)
    cover = sec.first_page_header.paragraphs[0]
    cover.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    set_run_font(cover.add_run(AUTHOR), size=14, bold=True, color=grey)
    hp = sec.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    set_run_font(hp.add_run(AUTHOR), size=14, bold=True, color=grey)
    set_run_font(hp.add_run("  |  "), size=13, color=grey)
    add_inline(hp, "รายงานเครื่องส่ง CW 146.850 MHz แบบทำเอง (DIY 1-Layer rev 0.1)", size=13,
               color=RGBColor(0x60, 0x60, 0x60))
    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_inline(fp, "หน้า ", size=14)
    field(fp, "PAGE")


# ---------------------------------------------------------------- numbers used in text
ch = sim["chain"]
env = sim["envelope"]
bpf = filt["bpf"]
lpf = filt["lpf"]
sw = sim["pin_switch"]
q1 = sim["q1_stage"]
q2 = sim["q2_stage"]

MORSE = {"D": "-..", "E": ".", "I": "..", "N": "-.", "S": "...", "T": "-", "H": "....", "L": ".-..",
         "O": "---", "K": "-.-"}
MSG = "DE INSTED HELLO K"


def morse_units(msg):
    units = 0
    for wi, word in enumerate(msg.split()):
        if wi:
            units += 7
        for ci, c in enumerate(word):
            if ci:
                units += 3
            code = MORSE[c]
            units += sum(1 if s == "." else 3 for s in code) + (len(code) - 1)
    return units


UNITS = morse_units(MSG)
DOT_MS = 1200 / 20
MSG_S = UNITS * DOT_MS / 1000

total_thb = sum(float(r["Qty"]) * float(r["Est_unit_THB"] or 0) for r in bom_rows)

# link budget (สมมติฐาน: ข้อมูลสถานีภาคพื้นดิน Appendix C ยังเป็น TBS)
import math

F_MHZ = 146.85
D_KM = 0.5
FSPL = 20 * math.log10(D_KM) + 20 * math.log10(F_MHZ) + 32.44
PT = ch["antenna_port_dBm"]
GT = 2.15
GR = 0.0
LCABLE = 3.0
PR = PT + GT - FSPL + GR - LCABLE
NF = 6.0
BW_HZ = 500.0
NOISE = -174 + 10 * math.log10(BW_HZ) + NF
SNR_REQ = 10.0
SENS = NOISE + SNR_REQ
MARGIN = PR - SENS

# ================================================================ DOCUMENT
setup_styles()
sec0 = doc.sections[0]
setup_section(sec0)
header_footer(sec0)

# ---------------- cover
for _ in range(3):
    doc.add_paragraph()
p = doc.add_paragraph(style="Title")
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
add_inline(p, "รายงานการออกแบบเครื่องส่งวิทยุ CW", size=30)
P("**ความถี่ 146.850 MHz สำหรับต้นแบบดาวเทียม CubeSat**", align="c", size=24, color=ACCENT)
P("ฉบับทำเองที่บ้าน: แผ่นวงจรพิมพ์หน้าเดียว (DIY 1-Layer) รุ่น 0.1", align="c", size=20)
doc.add_paragraph()
P("อธิบายทุกขั้นตอนของงานด้วยภาษาที่คนทั่วไปอ่านเข้าใจ", align="c", size=18)
P("ตั้งแต่อ่านโจทย์ คำนวณ จำลองวงจร วาดวงจร ออกแบบแผ่นวงจร หาซื้ออุปกรณ์ เขียนโปรแกรม จนถึงแผนการทดสอบ",
  align="c", size=18)
for _ in range(4):
    doc.add_paragraph()
table([
    ["หัวข้อ", "รายละเอียด"],
    ["รายวิชา", "Space Environment / Space Communication — มจพ. (KMUTNB)"],
    ["โจทย์", "Design Instruction — CubeSat RF Downlink Prototype (ฉบับ 1.0, 28 พ.ย. 2569)"],
    ["ชนิดการผสมสัญญาณ", "CW (เปิด–ปิดคลื่นพาห์เป็นรหัสมอร์ส)"],
    ["ข้อความที่ส่ง", "DE INSTED HELLO K ที่ความเร็ว 20 คำต่อนาที"],
    ["สถานะงาน", "ออกแบบ + จำลองเสร็จ พร้อมสั่งของและกัดแผ่นวงจร (ยังไม่ได้วัดของจริง)"],
    ["วันที่จัดทำ", "22 ธันวาคม 2569"],
    ["ที่เก็บงาน", "GitHub: khwu36297/CW-M  สาขา diy-1l-rev01  (โฟลเดอร์ diy_1L_rev01/)"],
], [4.5, 11.5])
page_break()

# ---------------- TOC
P("**สารบัญ**", align="l", size=22, color=ACCENT)
p = doc.add_paragraph()
field(p, 'TOC \\o "1-2" \\h \\z \\u')
doc.add_paragraph()
P("**อ่านส่วนไหนดี**", align="l", size=20, color=ACCENT).paragraph_format.keep_with_next = True
table([
    ["ถ้าคุณอยากรู้ว่า…", "อ่านหัวข้อ"],
    ["เครื่องนี้คืออะไร ทำงานอย่างไร", "2 และ 3"],
    ["เราทำอะไรไปบ้าง ทีละขั้น", "4"],
    ["วงจรแต่ละส่วนทำหน้าที่อะไร", "5"],
    ["ผลการจำลองผ่านเกณฑ์ไหม", "4.3, 6, 7 และ 10"],
    ["ต้องซื้ออะไร ราคาเท่าไร", "8"],
    ["จะสร้างและทดสอบต่ออย่างไร", "11"],
    ["คำศัพท์เทคนิคที่ไม่คุ้น", "ภาคผนวก ก (อภิธานศัพท์)"],
    ["ตรงกับหัวข้อที่อาจารย์กำหนดไหม", "ภาคผนวก ข"],
    ["ดูวงจรเต็ม", "ภาคผนวก ค"],
], [10.0, 6.0], size=14)


# ================================================================ 1
H1("1. สรุปสั้น ๆ สำหรับคนรีบ")
P("งานนี้คือการออกแบบ **เครื่องส่งวิทยุขนาดเล็ก** ที่ทำหน้าที่เหมือนวิทยุของดาวเทียมจิ๋ว (CubeSat) "
  "เครื่องจะส่งข้อความ **DE INSTED HELLO K** เป็นรหัสมอร์ส (เสียง ติ๊ด–ตี๊ด) ออกไปที่ความถี่ "
  "**146.850 MHz** ให้สถานีภาคพื้นดิน INSTED รับและถอดข้อความได้", indent=True)
P("เราเลือกทำแบบ **ทำเองได้ที่บ้าน** คือใช้ชิ้นส่วนแบบมีขาเสียบ (ไม่ใช่ชิ้นจิ๋วที่ต้องใช้เครื่องจักร) "
  "ขดลวดพันเองด้วยมือ และแผ่นวงจรที่กัดเองด้วยน้ำยาได้ เพราะลายทองแดงอยู่ด้านเดียว", indent=True)
H3("สิ่งที่ทำเสร็จแล้ว")
bullets([
    "**คำนวณและจำลองวงจรด้วยคอมพิวเตอร์** (โปรแกรม ngspice) ทุกบล็อกสำคัญ ผลออกมาผ่านเกณฑ์ทุกข้อที่จำลองได้",
    "**วาดวงจร (schematic) ครบทุกเส้น** ในโปรแกรม KiCad 10 ทั้ง 3 บอร์ด และแผ่นรวมทั้งระบบ ตรวจแล้วไม่มีข้อผิดพลาดเลย (ERC 0/0)",
    "**ออกแบบแผ่นวงจรพิมพ์หน้าเดียว 3 แผ่น** วางลงแผ่นทองแดงขนาด 15 × 20 cm แผ่นเดียว ตรวจแล้วไม่มีข้อผิดพลาด (DRC 0) ไม่มีสายจัมเปอร์ ไม่มีรูทะลุ (via)",
    "**ไฟล์สำหรับผลิต**: ไฟล์ PDF ขนาดจริง 1:1 สำหรับพิมพ์ลงกระดาษแล้วรีดลงแผ่นทองแดง, ไฟล์ Gerber สำหรับสั่งโรงงานหรือเครื่อง CNC",
    f"**รายการซื้อของ (BOM)** พร้อมราคาประมาณรวม **≈ {total_thb:,.0f} บาท** และตรวจแล้วว่าซื้อได้จริงในไทย (มีชิ้นที่ต้องเปลี่ยนรุ่น 4 ชิ้น)",
    "**โปรแกรมควบคุม (firmware)** สำหรับบอร์ด Raspberry Pi Pico ที่ส่งรหัสมอร์สและคุมความถี่",
    "**เอกสารและรายงาน** พร้อมเก็บทุกอย่างเข้า Git และอัปโหลดขึ้น GitHub",
])
H3("สิ่งที่ยังต้องทำ")
bullets([
    "สั่งซื้อของ กัดแผ่นวงจร บัดกรี และ **วัดค่าจริง** ด้วยเครื่องมือในห้องแล็บ (ตอนนี้ตัวเลขทั้งหมดมาจากการจำลอง)",
    "ปรับจูนขดลวดของตัวกรองด้วยเครื่อง NanoVNA และตั้งค่าความถี่ให้ตรง (ชดเชยความคลาดเคลื่อนของคริสตัล)",
    "ทดสอบตามขั้นตอน Stage 1a, 1b และ 2 ของโจทย์",
])
note("ตัวเลขส่วนใหญ่มาจาก **การจำลอง** (ทรานซิสเตอร์ใช้โมเดลทดแทน) ต้องวัดจริงก่อนอ้างว่าผ่าน",
     title="ข้อควรรู้:")

# ================================================================ 2
H1("2. โจทย์คืออะไร และมีกติกาอะไรบ้าง")
H2("2.1 เป้าหมายของงาน")
P("อาจารย์ผู้ช่วยสอน (TA) ให้แต่ละกลุ่ม **ออกแบบ สร้าง และทดสอบเครื่องส่งวิทยุต้นแบบ** สำหรับดาวเทียม CubeSat "
  "ซึ่งต้องส่งข้อความไปให้สถานีภาคพื้นดิน KNACKSAT-2 INSTED ถอดได้ สถานีใช้เครื่องรับ RTL-SDR "
  "ตั้งความถี่กลางไว้ที่ 146.850 MHz และมีโปรแกรมถอดรหัสมอร์ส (CW decoder) อยู่แล้ว", indent=True)
H2("2.2 ทำไมเลือก CW (รหัสมอร์ส)")
P("โจทย์ให้เลือกได้ 3 แบบ คือ FSK, BPSK และ CW เราเลือก **CW** ด้วยเหตุผลง่าย ๆ ดังนี้", indent=True)
table([
    ["แบบ", "อธิบายแบบชาวบ้าน", "ความยาก", "เหตุผลที่เลือก/ไม่เลือก"],
    ["CW", "เปิด–ปิดคลื่นวิทยุเป็นจังหวะ สั้น–ยาว แบบไฟฉายส่งรหัสมอร์ส", "ง่าย",
     "วงจรน้อย เสี่ยงพังน้อย ถอดรหัสได้แม้สัญญาณอ่อน เหมาะกับการทำเองครั้งแรก"],
    ["FSK", "สลับความถี่ไปมา 2 ค่าแทนเลข 0 กับ 1", "กลาง",
     "ต้องทำโปรโตคอล AX.25 + NRZI + CRC เพิ่ม (โบนัส +1 คะแนน)"],
    ["BPSK", "กลับเฟสคลื่น 180° แทนเลข 0/1", "ยาก",
     "ต้องมีมิกเซอร์และตัวกรองเพิ่ม ปรับจูนยาก (โบนัส +2 คะแนน)"],
], [2.0, 6.0, 2.0, 6.0])
H2("2.3 กติกาสำคัญจากโจทย์ (สรุปภาษาง่าย)")
bullets([
    "**ห้ามใช้โมดูลวิทยุสำเร็จรูป** เช่น SA818, CC1101, LoRa, HackRF, วิทยุมือถือ — ภาควิทยุต้องออกแบบเอง",
    "**ใช้ไมโครคอนโทรลเลอร์ได้ตัวเดียว** (เราใช้ Raspberry Pi Pico)",
    "ซื้อชิปสร้างความถี่ได้ (เช่น Si5351, ADF4351) แต่ **ตัวกรอง เครื่องขยาย สวิตช์ และสายอากาศ ต้องออกแบบเอง**",
    "กำลังส่งที่ขั้วสายอากาศ **ไม่เกิน 10 mW (+10 dBm)** และต้องคงที่",
    "สัญญาณรบกวนที่ความถี่อื่น (ฮาร์มอนิก) ต้อง **ต่ำกว่าคลื่นหลักอย่างน้อย 40 dB** (≤ −40 dBc)",
    "ความถี่คลาดได้ไม่เกิน **±1 kHz** และความกว้างแถบสัญญาณ (OBW 99 %) ไม่เกิน **5 kHz**",
    "ขอบสัญญาณตอนเปิด/ปิดต้อง **ค่อย ๆ ขึ้นลงประมาณ 5 ms** (ไม่ตัดฉับ เพื่อไม่ให้รบกวนช่องข้าง ๆ)",
    "ห้ามเปิดเครื่องส่งโดยไม่มีสายอากาศหรือโหลด 50 Ω และการส่งออกอากาศต้องอยู่ภายใต้การดูแลของสถานี INSTED",
])
H2("2.4 เอกสารที่ใช้เป็นฐานของงาน")
table([
    ["เอกสาร", "ใช้ทำอะไร"],
    ["Design Instruction.pdf (TA)", "โจทย์ ข้อกำหนด R-01 ถึง R-12 วิธีทดสอบ และเกณฑ์คะแนน"],
    ["CW Modulation Systems.docx", "แนวทางของกลุ่ม: ใช้ C แบบขาเสียบค่ามาตรฐาน, L พันมือ, PCB มีกราวด์, สร้างมอร์สด้วยสวิตช์หรือโค้ด"],
    ["CW_RF_Engineering_Design_Baseline_RevA.md", "สถาปัตยกรรมวงจรหลัก (Si5351A → ตัวกรอง → สวิตช์ → เครื่องขยาย 2 ขั้น → ตัวกรองขาออก)"],
    ["DIY_1L_PCB_PROMPT_TEMPLATE.md", "รายการสิ่งที่ต้องส่งมอบ: SPICE, schematic, PCB หน้าเดียว, ไฟล์กัดแผ่น, Gerber, BOM, รายงาน"],
], [6.5, 9.5])

# ================================================================ 3
H1("3. ภาพรวมของระบบ: เครื่องนี้ทำงานอย่างไร", new_page=False)
P("ลองนึกภาพ **การส่งสัญญาณไฟฉายในตอนกลางคืน** — เราต้องมี (1) แหล่งแสงที่มีสีเดียวชัดเจน "
  "(2) มือที่กดเปิด–ปิดเป็นจังหวะ (3) เลนส์ทำให้แสงแรงขึ้น และ (4) แผ่นกรองไม่ให้แสงสีอื่นเล็ดลอดออกไป "
  "เครื่องส่งของเราทำแบบเดียวกันทุกอย่าง เพียงแต่ใช้ **คลื่นวิทยุ** แทนแสง", indent=True)
fig(render("outputs/system_block_diagram.svg", "block.png", width=3600), 16.0,
    "แผนภาพบล็อกของทั้งระบบ แบ่งเป็น 3 บอร์ด (MOD1, MOD2, MOD3) + ตัวลดทอนสัญญาณภายนอก + สายอากาศ")
H2("3.1 เส้นทางของสัญญาณ ทีละขั้น")
table([
    ["ลำดับ", "บล็อก", "หน้าที่ (เปรียบเทียบง่าย ๆ)", "ระดับสัญญาณ (จำลอง)"],
    ["1", "ไฟเลี้ยง 19 V + ตัวคุมแรงดัน", "เหมือนหม้อแปลงในบ้าน แปลงไฟให้แต่ละส่วนได้ไฟที่พอดี (15, 12, 5, 3.3 V)", "—"],
    ["2", "Raspberry Pi Pico", "\"สมอง\" ที่รู้ว่าต้องส่งตัวอักษรอะไร เมื่อไร และสั่งเปิด–ปิดแบบนุ่มนวล", "—"],
    ["3", "Si5351A + คริสตัล 25 MHz", "\"แหล่งกำเนิดเสียงโน้ตเดียว\" สร้างคลื่น 146.850 MHz ที่แม่นยำ", "≈ +8 dBm"],
    ["4", "ตัวกรองแบนด์พาส (BPF)", "ตะแกรงที่ให้ผ่านเฉพาะความถี่ใกล้ 146.85 MHz ตัดของเกินที่ชิปสร้างมา", "≈ +5.4 dBm"],
    ["5", "สวิตช์ไดโอด", "\"มือกดไฟฉาย\" เปิด–ปิดคลื่นตามจังหวะมอร์ส แบบค่อย ๆ หรี่ขึ้นลง", "ผ่าน 0.44 dB / กั้น 35 dB"],
    ["6", "Q1 (2N5109) ขยายขั้นแรก", "ทำให้สัญญาณแรงขึ้นและกันไม่ให้ขั้นหลังรบกวนขั้นหน้า", "+6.6 dB"],
    ["7", "ตัวลดทอน 6 dB", "\"ฉนวนกันกระเทือน\" ระหว่างเครื่องขยาย 2 ขั้น ทำให้นิ่ง ไม่หอน", "−6 dB"],
    ["8", "Q2 (2SC1970) ขยายกำลัง", "\"ลำโพง\" ขยายให้แรงพอ แบบ Class A ที่ไม่บิดเพี้ยนรูปคลื่น", f"≈ {ch['PA_out_dBm']:+.1f} dBm"],
    ["9", "ตัวลดทอน 30 dB (ซื้อสำเร็จ)", "ลดกำลังลงให้อยู่ในกติกา ≤ 10 mW และป้องกันเครื่องมือวัด", f"≈ {ch['after_30dB_pad_dBm']:+.1f} dBm"],
    ["10", "ตัวกรองโลว์พาส (LPF) 9 ขั้น", "ตะแกรงชั้นสุดท้าย ตัดฮาร์มอนิกที่เครื่องขยายสร้างขึ้น", "สูญเสีย ≈ 0.9 dB"],
    ["11", "สายอากาศไดโพล ½ คลื่น", "\"ไฟฉาย\" ที่ปล่อยคลื่นออกไปในอากาศ", f"≈ {ch['antenna_port_dBm']:+.1f} dBm"],
], [1.2, 4.0, 7.5, 3.3], size=13)
P("**หน่วย dBm คืออะไร?**  เป็นการบอกกำลังเทียบกับ 1 มิลลิวัตต์ เช่น 0 dBm = 1 mW, +10 dBm = 10 mW, "
  "−10 dBm = 0.1 mW ทุก ๆ 10 dB คือ 10 เท่า และทุก ๆ 3 dB คือประมาณ 2 เท่า กำลังที่สายอากาศของเรา "
  f"≈ {ch['antenna_port_dBm']:.0f} dBm คือประมาณ {10 ** (ch['antenna_port_dBm'] / 10) * 1000:.0f} ไมโครวัตต์ "
  "ซึ่งน้อยมากแต่พอสำหรับระยะ 500 m (ดูหัวข้อ 9)", indent=True)
H2("3.2 ทำไมแบ่งเป็น 3 บอร์ด")
bullets([
    "**ทดสอบทีละส่วนได้** — ถ้ามีปัญหาจะรู้ทันทีว่าอยู่บอร์ดไหน ไม่ต้องรื้อทั้งเครื่อง",
    "**กันสัญญาณรบกวน** — ส่วนดิจิทัล (Pico) และไฟเลี้ยงแยกจากส่วนวิทยุ ลดเสียงรบกวนที่จะหลุดเข้าภาควิทยุ",
    "**ถ้าพังเปลี่ยนเฉพาะแผ่น** — เช่นถ้าเครื่องขยายไหม้ กัดแผ่น MOD2 ใหม่แผ่นเดียว",
    "ทั้ง 3 แผ่นยังวางลง **แผ่นทองแดงแผ่นเดียว 15 × 20 cm** กัดครั้งเดียวแล้วค่อยเลื่อยแยก",
])
table([
    ["บอร์ด", "ขนาด", "มีอะไรอยู่บ้าง"],
    ["MOD1 ไฟเลี้ยง + สมอง + ตัวสร้างความถี่", "100 × 70 mm",
     "ขั้วไฟ 19 V, ฟิวส์คืนตัวได้, ไดโอดกันต่อกลับขั้ว, ตัวคุมแรงดัน 7815/7812/7805/L78L33, Raspberry Pi Pico, Si5351A, คริสตัล 25 MHz, ปุ่มเคาะมอร์ส, จัมเปอร์ ARM, LED"],
    ["MOD2 ภาควิทยุ", "192 × 76 mm", "ตัวกรอง BPF, สวิตช์ไดโอด + ทรานซิสเตอร์ขับ, Q1 2N5109, ตัวลดทอน 6 dB, Q2 2SC1970"],
    ["MOD3 ตัวกรองขาออก", "83 × 40 mm", "ตัวกรองโลว์พาส Butterworth 9 ขั้น (ตัด 170 MHz)"],
], [5.0, 2.8, 8.2], size=13)

# ================================================================ 4
H1("4. ลำดับขั้นตอนการทำงานทั้งหมด", new_page=False)
P("ส่วนนี้เล่าว่าเราทำอะไรไปบ้างตามลำดับเวลา และ **ทำไม** ต้องทำขั้นนั้น "
  "เปรียบเหมือนการสร้างบ้าน: ต้องอ่านความต้องการ → เขียนแบบ → คำนวณโครงสร้าง → ตรวจแบบ → หาวัสดุ → ลงมือสร้าง → ตรวจรับ", indent=True)
table([
    ["ขั้น", "ทำอะไร", "ผลลัพธ์ที่ได้"],
    ["1", "อ่านโจทย์และเอกสารฐาน", "รู้ข้อกำหนด R-01 ถึง R-12 และสิ่งที่ต้องส่ง"],
    ["2", "สรุปสเปกของงาน", "PROJECT_SPEC.md (ไฟ 19 V, 3 บอร์ด, ชิ้นส่วนขาเสียบ, ข้อห้ามด้านความปลอดภัย)"],
    ["3", "คำนวณค่าชิ้นส่วน", "ค่าตั้งของ Si5351A, ค่า L/C ของตัวกรอง, ไบแอสทรานซิสเตอร์, จังหวะมอร์ส"],
    ["4", "จำลองวงจรด้วยคอมพิวเตอร์", "ผลการจำลอง ngspice + กราฟ (sim/)"],
    ["5", "วาดวงจรใน KiCad และตรวจ", "schematic 5 แผ่น ตรวจ ERC = 0 ข้อผิดพลาด"],
    ["6", "ออกแบบแผ่นวงจรหน้าเดียว", "PCB 3 แผ่น ตรวจ DRC = 0, เชื่อมครบทุกจุด"],
    ["7", "ตรวจว่าหาซื้อได้จริง", "เปลี่ยนชิ้นที่หาไม่ได้ 4 ชิ้น แล้วกลับไปทำขั้น 4–6 ใหม่"],
    ["8", "ทำไฟล์สำหรับผลิต", "PDF กัดแผ่น 1:1, Gerber, BOM (CSV + Excel)"],
    ["9", "เขียนโปรแกรม", "firmware/cw_beacon_pico.py"],
    ["10", "รายงานและเก็บงาน", "report.pdf, README, Git commit, อัปโหลด GitHub"],
], [1.2, 5.5, 9.3], size=14)

H2("4.1 ขั้นที่ 1–2: อ่านโจทย์และสรุปสเปก")
P("เราอ่าน Design Instruction ของ TA เพื่อดูว่าต้องผ่านข้อกำหนดอะไรบ้าง แล้วอ่านเอกสารของกลุ่มเพื่อดูว่า "
  "ตกลงกันจะใช้วงจรแบบไหน จากนั้นสรุปทุกอย่างลงไฟล์ **PROJECT_SPEC.md** ซึ่งเป็นเหมือน \"ใบสั่งงาน\" "
  "ระบุไฟเลี้ยง ความถี่ ขนาดบอร์ด กติกาการวางชิ้นส่วน และข้อห้ามด้านความปลอดภัย", indent=True)
P("**การตัดสินใจสำคัญที่บันทึกไว้** (เรียกว่า D1–D8) เช่น", indent=True)
table([
    ["รหัส", "ตัดสินใจว่า", "เพราะอะไร"],
    ["D1", "ใช้ชิป Si5351A สร้างความถี่ (ไม่ใช้ ADF4351 ของงานเดิม)", "เอกสาร RevA ของกลุ่มกำหนดไว้ และชิปนี้ใช้ง่าย ราคาถูก"],
    ["D3", "ตัวกรอง BPF ใช้ C 33 pF แทน 12 pF", "ถ้าใช้ 12 pF ต้องใช้ C เชื่อมต่อ 0.55 pF ซึ่งไม่มีขาย; ค่าใหม่ใช้ 2.2 pF ที่หาซื้อได้"],
    ["D4", "ตัวกรอง LPF ใช้ C ค่ามาตรฐาน 18/33 pF", "ขาของ C มีความเหนี่ยวนำเล็กน้อย ทำให้ค่าจริงที่ความถี่ใช้งานใกล้ค่าที่คำนวณพอดี"],
    ["D5", "ตัวลดทอน 30 dB ซื้อสำเร็จรูป", "ต้องทนกำลังสูงที่ VHF ตัวต้านทานขาเสียบทำเองไม่แม่นพอ"],
    ["D6", "Q2 ทำงาน Class A ปรับกระแสด้วยทริมพอต", "การหรี่ขึ้นลง 5 ms ต้องใช้เครื่องขยายที่ไม่บิดรูปคลื่น"],
    ["D7", "เปลี่ยน 4 ชิ้นที่หาซื้อไม่ได้", "ดูหัวข้อ 4.7"],
    ["D8", "ขา Pico ที่ไม่ใช้ เจาะรูเปล่าไม่มีแผ่นทองแดง", "ให้ด้านบนของบอร์ดไม่มีทองแดงเลย 100 %"],
], [1.4, 7.0, 7.6], size=13)

H2("4.2 ขั้นที่ 3: คำนวณ")
H3("ก) ตั้งความถี่ให้ได้ 146.850 MHz พอดี")
P("ชิป Si5351A ทำงานเหมือน **เกียร์จักรยาน** คือเอาความถี่ของคริสตัล 25 MHz มา \"คูณ\" ขึ้นไปก่อน แล้วค่อย \"หาร\" ลงมา", indent=True)
bullets([
    "คูณ: 25 MHz × (35 + 61/250) = 25 × 35.244 = **881.1 MHz** (วงจร PLL ภายในชิป)",
    "หาร: 881.1 MHz ÷ 6 = **146.850 MHz พอดี** ไม่มีเศษ",
    "ค่าที่เขียนลงชิป (ทางเทคนิค): PLLA a = 35, b = 61, c = 250 → P1 = 3999, P2 = 58, P3 = 250 และตัวหาร MS0 = 6 (P1 = 256)",
])
P("**ปัญหาเล็ก ๆ:** คริสตัลที่ขายในไทยคลาดเคลื่อนได้ ±10 ppm (ส่วนในล้านส่วน) คิดเป็น ±1.47 kHz ที่ 146.85 MHz "
  "ซึ่งเกินกติกา ±1 kHz วิธีแก้คือ **วัดความถี่จริงครั้งเดียวแล้วใส่ค่าชดเชย PPM ในโปรแกรม** "
  "โปรแกรมจะคำนวณค่าเกียร์ใหม่ให้อัตโนมัติ", indent=True)
H3("ข) จังหวะรหัสมอร์ส")
P(f"ที่ความเร็ว 20 คำต่อนาที ความยาว 1 จุด = 1200 ÷ 20 = **{DOT_MS:.0f} ms** แล้วส่วนอื่นเป็นจำนวนเท่าของจุด", indent=True)
table([
    ["ส่วนประกอบ", "ยาวกี่จุด", "เวลา (ms)"],
    ["จุด (ติ๊ด)", "1", f"{DOT_MS:.0f}"],
    ["ขีด (ตี๊ด)", "3", f"{3 * DOT_MS:.0f}"],
    ["ช่องว่างภายในตัวอักษร", "1", f"{DOT_MS:.0f}"],
    ["ช่องว่างระหว่างตัวอักษร", "3", f"{3 * DOT_MS:.0f}"],
    ["ช่องว่างระหว่างคำ", "7", f"{7 * DOT_MS:.0f}"],
], [7.0, 4.0, 5.0])
P(f"ข้อความ DE INSTED HELLO K ยาวทั้งหมด **{UNITS} จุด** หรือประมาณ **{MSG_S:.1f} วินาที** ต่อรอบ "
  "แล้วเว้น 5 วินาทีก่อนส่งซ้ำ", indent=True)
_morse = table([
    ["ตัวอักษร", "D", "E", "I", "N", "S", "T", "H", "L", "O", "K"],
    ["รหัส", "−··", "·", "··", "−·", "···", "−", "····", "·−··", "−−−", "−·−"],
], [2.0] + [1.4] * 10, size=14, zebra=False)
for c in _morse.rows[1].cells[1:]:
    for r in c.paragraphs[0].runs:
        set_run_font(r, size=18, bold=True)
    c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
H3("ค) ตัวกรองและเครื่องขยาย")
P("ตัวกรองทุกตัวทำจาก **ตัวเก็บประจุ (C)** และ **ขดลวด (L)** ที่พันเองด้วยลวดทองแดง 0.5 mm บนแกน 5 mm "
  "สูตรการออกแบบได้ค่าเป็นนาโนเฮนรี (nH) แล้วแปลงเป็นจำนวนรอบ เช่น ขดลวด 25.7 nH ≈ 1.8 รอบ, 93.6 nH ≈ 4.3 รอบ "
  "ส่วนเครื่องขยายคำนวณ \"ไบแอส\" คือกระแสนิ่งที่ไหลผ่านทรานซิสเตอร์ เพื่อให้ทำงานในช่วงที่ไม่บิดเพี้ยน", indent=True)

H2("4.3 ขั้นที่ 4: จำลองวงจรด้วยคอมพิวเตอร์ (SPICE)")
P("ก่อนซื้อของจริง เรา **ทดลองวงจรในคอมพิวเตอร์ก่อน** ด้วยโปรแกรม ngspice (รุ่น 47) "
  "เหมือนนักบินฝึกในเครื่องจำลองก่อนขึ้นบินจริง ช่วยให้รู้ล่วงหน้าว่าวงจรจะทำงานไหม และค่าชิ้นส่วนเหมาะสมหรือไม่", indent=True)
P("จุดที่ทำให้การจำลองของเรา **ใกล้ของจริงขึ้น** คือใส่ \"ความไม่สมบูรณ์\" ของชิ้นส่วนแบบขาเสียบลงไปด้วย "
  "(เรียกว่า parasitics) เช่น ขาของตัวเก็บประจุทุกตัวมีความเหนี่ยวนำราว 3 nH, ขดลวดมีค่า Q ≈ 150 "
  "และมีความต้านทานแฝง 0.15 Ω ซึ่งที่ความถี่ 146 MHz ผลพวกนี้มีผลมาก", indent=True)
table([
    ["สิ่งที่จำลอง", "ดูอะไร", "ผลที่ได้", "แปลว่า"],
    ["ตัวกรอง BPF", "สัญญาณผ่านได้แค่ไหน/ตัดได้แค่ไหน",
     f"สูญเสีย {bpf['IL_f0_dB']:.2f} dB, แบนด์กว้าง {bpf['BW3_MHz']:.1f} MHz, ตัด 2f₀ ได้ {bpf['rej_2f0_dB']:.0f} dB", "ผ่าน"],
    ["สวิตช์ไดโอด", "ตอนเปิดเสียน้อยไหม ตอนปิดกั้นดีไหม",
     f"เปิด: เสีย {sw['IL_ON_dB']:.2f} dB / ปิด: กั้น {sw['ISO_OFF_dB']:.0f} dB", "ผ่าน"],
    ["Q1 2N5109", "ขยายได้กี่เท่า และนิ่งไหม (ไม่หอนเอง)",
     f"ขยาย {q1['S21_dB_f0']:.1f} dB, ค่าความเสถียร K ≥ {q1['K_min_10M_1G6']:.1f}", "นิ่ง (K > 1)"],
    ["Q2 2SC1970", "ขยายได้กี่เท่า และนิ่งไหม",
     f"ขยาย {q2['S21_dB_f0']:.1f} dB, K ≥ {q2['K_min_10M_1G6']:.2f}", "นิ่ง (K > 1)"],
    ["ทั้งสาย", "กำลังที่แต่ละจุด",
     f"เครื่องขยาย {ch['PA_out_dBm']:+.1f} dBm → สายอากาศ {ch['antenna_port_dBm']:+.1f} dBm", "≤ +10 dBm ผ่าน"],
    ["ฮาร์มอนิก", "ความถี่ซ้ำ 2–10 เท่า", f"แรงสุดคือ 2f₀ = {ch['harmonics'][1]['at_antenna_dBc']:.0f} dBc", "≤ −40 dBc ผ่าน"],
    ["ขอบสัญญาณ", "เวลาขึ้น 10–90 %", f"{env['rise_10_90_ms']:.2f} ms", "≈ 5 ms ผ่าน"],
    ["ความกว้างแถบ", "OBW 99 %", f"{env['OBW99_Hz']:.0f} Hz", "≤ 5 kHz ผ่าน"],
], [3.0, 4.2, 5.8, 3.0], size=13)
P("**ค่า K (Rollett stability factor) คืออะไร?**  เป็นตัวเลขบอกว่าเครื่องขยาย \"จะหอนเองหรือไม่\" "
  "เหมือนไมค์ที่เอาไปจ่อลำโพงแล้วหอน ถ้า K มากกว่า 1 ทุกความถี่ถือว่าปลอดภัย Q2 เดิมมีค่า K ต่ำกว่า 1 "
  "เราจึงเพิ่มตัวต้านทานและตัวเก็บประจุ \"หน่วง\" (R217, R218 + C222, R219 + C223, R224) จนได้ K ≥ 1.34", indent=True)

H2("4.4 ขั้นที่ 5: วาดวงจร (Schematic) ใน KiCad 10")
P("Schematic คือ **แผนที่ของวงจร** บอกว่าชิ้นส่วนแต่ละตัวต่อกับอะไร เราเขียนสคริปต์ Python ให้วาดวงจรอัตโนมัติ "
  "เพื่อให้แก้ไขและสร้างใหม่ได้ทุกเมื่อโดยไม่ผิดพลาดจากการลากเส้นด้วยมือ ทุกเส้นเป็น **สายจริง** (wire) "
  "มีจุดเชื่อม (junction) ชัดเจน ไม่ได้ใช้ป้ายชื่อแทนสาย", indent=True)
table([
    ["แผ่นวงจร", "จำนวนชิ้นส่วน", "จำนวนเส้นสัญญาณ (net)", "ผลตรวจ ERC"],
    ["MOD1 ไฟเลี้ยง/MCU/ความถี่", "40", "22", "0 error / 0 warning"],
    ["MOD2 ภาควิทยุ", "87", "39", "0 error / 0 warning"],
    ["MOD3 ตัวกรองขาออก", "15", "7", "0 error / 0 warning"],
    ["แผนผังการต่อระหว่างบอร์ด", "7", "13", "0 error / 0 warning"],
    ["วงจรรวมทั้งระบบ (กระดาษ A1)", "145", "61", "0 error / 0 warning"],
], [6.0, 3.0, 3.8, 3.2], size=14)
P("**ERC (Electrical Rules Check)** คือให้โปรแกรมตรวจว่ามีขาไหนลืมต่อ ต่อไฟชนกัน หรือไม่มีแหล่งจ่ายไฟหรือไม่ "
  "ผลเป็นศูนย์ทุกแผ่น และ netlist ที่ KiCad สร้างออกมาตรงกับที่ตั้งใจ 100 % (ขาด 0 เกิน 0) "
  "รูปวงจรเต็มทุกแผ่นอยู่ใน **ภาคผนวก ค**", indent=True)

H2("4.5 ขั้นที่ 6: ออกแบบแผ่นวงจรพิมพ์หน้าเดียว (PCB)")
P("แผ่นวงจรพิมพ์คือ **แผ่นที่มีลายทองแดงแทนสายไฟ** เราเลือกทำแบบ **ทองแดงด้านเดียว** เพราะกัดเองที่บ้านได้ "
  "ชิ้นส่วนเสียบจากด้านบน แล้วบัดกรีที่ด้านล่าง (ด้านลายทองแดง)", indent=True)
H3("กติกาที่เราตั้งให้ตัวเองและทำได้ครบ")
bullets([
    "ด้านบน (F.Cu) **ไม่มีทองแดงเลย** — ตรวจในไฟล์ Gerber แล้ว 0 จุด",
    "**ไม่มี via** (รูทะลุเชื่อมสองด้าน) และ **ไม่มีสายจัมเปอร์** — ใช้ตัวชิ้นส่วนเป็น \"สะพาน\" ข้ามลายแทน",
    "ลายทองแดงเลี้ยวเฉพาะมุม 45° และ 90° ไม่มีมุมแหลมที่น้ำยากัดค้าง (acid trap)",
    "พื้นที่ว่างเทเป็น **กราวด์** (ground plane) ทั้งแผ่น ช่วยให้วงจรวิทยุนิ่งและลดสัญญาณรบกวน",
    "ขั้วต่อ SMA, ขั้วไฟ, USB ของ Pico อยู่ชิดขอบบอร์ดทั้งหมด เสียบสายง่าย",
    "ชิป Si5351A (ขนาดจิ๋ว MSOP-10) บัดกรีตรงบนด้านลายทองแดง โดยกระจายลายออกเป็นมุม 45° ให้บัดกรีด้วยมือได้",
])
H3("วิธีเดินลาย")
P("เราเขียนโปรแกรมเดินลายเอง (แบบ A* บนตาราง 8 ทิศ) ให้หาเส้นทางสั้นที่สุดและเลี้ยวน้อยที่สุด "
  "แล้วให้ KiCad ตรวจด้วย **DRC (Design Rules Check)** ซึ่งเช็คระยะห่างลาย ความกว้างลาย ขนาดรู "
  "และเทียบกับ schematic ว่าต่อครบตรงกันทุกเส้น", indent=True)
table([
    ["บอร์ด", "Error", "Warning", "ยังไม่ได้ต่อ", "ไม่ตรงกับ schematic", "Via", "ทองแดงด้านบน"],
    ["MOD1", "0", "0", "0", "0", "0", "0"],
    ["MOD2", "0", "0", "0", "0", "0", "0"],
    ["MOD3", "0", "0", "0", "0", "0", "0"],
], [2.2, 1.8, 2.0, 2.4, 3.4, 1.6, 2.6], size=14)
fig(proj("mod1_power_mcu_clock/mod1_power_mcu_clock_preview.png"), 12.5, "ภาพตัวอย่างแผ่น MOD1 (ไฟเลี้ยง + Pico + Si5351A)")
fig(proj("mod2_rf_chain/mod2_rf_chain_preview.png"), 16.0, "ภาพตัวอย่างแผ่น MOD2 (ภาควิทยุ: BPF → สวิตช์ → Q1 → pad → Q2)")
fig(proj("mod3_lpf/mod3_lpf_preview.png"), 11.0, "ภาพตัวอย่างแผ่น MOD3 (ตัวกรองโลว์พาส 9 ขั้น)")

H2("4.6 ปัญหาที่เจอระหว่างทาง และแก้อย่างไร")
table([
    ["ปัญหา", "อาการ", "วิธีแก้"],
    ["ชิ้นส่วนหมุนแล้วขาสลับ", "ขดลวด/ตัวเก็บประจุ/ตัวคุมแรงดันบางตัว ขา 1–2–3 ไม่ตรงกับวงจร", "ตรวจทีละตัวกับ datasheet แล้วแก้ทิศการวาง"],
    ["ชิ้นส่วนวางทับกัน", "ขอบเขตชิ้นส่วน (courtyard) ซ้อนกัน", "ขยับตำแหน่งและเว้นระยะใหม่"],
    ["ชิปจิ๋วเดินลายไม่ออก", "ขา MSOP-10 ห่างกันแค่ 0.5 mm ระยะห่างลายไม่พอ", "กระจายลายเป็นมุม 45° แบบเหลื่อมกัน + ตั้งกฎพิเศษเฉพาะบริเวณนั้น"],
    ["เกาะทองแดงลอย", "กราวด์บางส่วนไม่ต่อกับกราวด์หลัก", "ขยับชิ้นส่วนและเพิ่มลายกราวด์"],
    ["ไฟล์ตั้งค่าถูกเขียนทับ", "สร้าง schematic ใหม่แล้วกฎของบอร์ดหาย", "แก้โปรแกรมให้รวมค่าเดิม และกำหนดลำดับการสร้าง PCB ก่อน schematic"],
    ["โปรแกรม KiCad ค้างเมื่อลบกราฟิก", "หน่วยความจำเสียหาย (SWIG)", "ย้ายกราฟิกไปเลเยอร์ที่ไม่ใช้แทนการลบ"],
], [3.8, 6.0, 6.2], size=13)

H2("4.7 ขั้นที่ 7: ตรวจว่าหาซื้อได้จริง และเปลี่ยนชิ้นส่วน")
P("เราค้นหาชิ้นส่วนทุกตัวใน **ร้าน ES (es.co.th), Lazada และตัวแทนจำหน่าย เช่น RS Thailand** "
  "(Shopee ต้องล็อกอิน จึงใช้ Lazada แทน) พบว่ามี 4 ชิ้นที่หาไม่ได้หรือไม่เหมาะ จึงเปลี่ยนรุ่น "
  "โดยให้เจ้าของงานยืนยันทุกชิ้น แล้ว **จำลองและออกแบบบอร์ดใหม่ทั้งหมด** ให้ตรงกับชิ้นใหม่", indent=True)
table([
    ["ชิ้นเดิม", "ปัญหา", "เปลี่ยนเป็น", "ผลกระทบ"],
    ["MRF4427 (Q2)", "เลิกผลิต หาไม่ได้", "2SC1970 TO-220", "ตัวถังใหญ่ขึ้น ต้องมีฮีทซิงก์และฉนวน (แท็บ = ขา C)"],
    ["MA4P203-54 (PIN ไดโอด)", "ไม่มีแบบขาเสียบในไทย", "1N4148", "จำลองสวิตช์ใหม่: เสีย 0.44 dB กั้น 35 dB ยังผ่าน"],
    ["LD1117V33", "มีแต่แบบติดผิว SOT-223", "L78L33 TO-92", "จ่ายได้ 100 mA พอสำหรับ Si5351A"],
    ["Si5351A + บอร์ดแปลง DIP", "หาบอร์ดแปลงไม่ได้", "บัดกรีชิปเปล่าตรงบนด้านลายทองแดง", "ต้องบัดกรีละเอียด แต่ลดชิ้นส่วนและลดความยาวสาย"],
], [3.6, 3.4, 3.4, 5.6], size=13)
P("นอกจากนี้ **2N5109** ซื้อได้แต่แพง (5 ตัว 680 บาท) มีตัวเลือก **2N3866** ขาเหมือนกันใส่แทนได้เลย "
  "และ **คริสตัล ±5 ppm** ไม่มีขาย จึงใช้ ±10 ppm แล้วชดเชยในโปรแกรม", indent=True)

H2("4.8 ขั้นที่ 8: ไฟล์สำหรับผลิต")
table([
    ["ไฟล์", "ใช้ทำอะไร"],
    ["outputs/DIY_Etch_1to1_A4.pdf", "3 หน้า ขนาดจริง 1:1 บน A4: (1) ลายสำหรับรีดผงหมึก (2) ฟิล์ม UV แบบกลับด้าน (3) แผนผังวางชิ้นส่วน + ตารางดอกสว่าน มีไม้บรรทัด 100 mm ไว้เช็คว่าพิมพ์ขนาดถูก"],
    ["mod*/…_gerbers_1L.zip", "ไฟล์มาตรฐานอุตสาหกรรม (Gerber + ไฟล์เจาะ Excellon) สำหรับส่งโรงงานหรือเครื่อง CNC"],
    ["outputs/BOM.csv, BOM_CW_TX_DIY.xlsx", "รายการซื้อ 4 ชีต: ตะกร้า Shopee, รายการจัดซื้อ, เช็คลิสต์ประกอบ, สรุปตามร้าน (มีสูตรคำนวณราคา)"],
    ["outputs/schematics_all.pdf", "วงจรทุกแผ่นสำหรับพิมพ์ดู"],
    ["outputs/report.pdf / report.html", "รายงานวิศวกรรมฉบับเทคนิค (ภาษาอังกฤษ/ไทยปน) 18 หน้า"],
], [5.4, 10.6], size=13)
fig(render("outputs/DIY_Etch_1to1_A4.pdf", "etch1.png", page=0, width=2600, clip_frac=(0.0, 0.62)), 11.0,
    "หน้า 1 ของไฟล์กัดแผ่น: ลายทองแดงทั้ง 3 บอร์ดบนแผ่นเดียว (ส่วนสีดำคือทองแดงที่จะเหลือ)")

H2("4.9 ขั้นที่ 9: โปรแกรมควบคุม (Firmware)")
P("โปรแกรมเขียนด้วย **MicroPython** สำหรับ Raspberry Pi Pico มีหน้าที่หลัก 4 อย่าง", indent=True)
numbered([
    "**ตั้งค่าชิป Si5351A** ผ่านสาย I²C (ขา GP4/GP5) ให้ส่งความถี่ 146.850 MHz พร้อมชดเชยค่า PPM ของคริสตัล",
    "**แปลงข้อความเป็นรหัสมอร์ส** แล้วจับเวลาจุด/ขีด/ช่องว่างตามตารางในหัวข้อ 4.2",
    "**หรี่สัญญาณขึ้น–ลงแบบนุ่มนวล** (raised-cosine) โดยส่งสัญญาณ PWM สองเส้นตรงข้ามกัน (GP14/GP15) "
    "ผ่านตัวกรอง RC ไปคุมสวิตช์ไดโอด ใช้ตารางค่า 64 ขั้น (LUT) ที่ \"ชดเชยความโค้ง\" ของไดโอดไว้แล้ว "
    "ทำให้ขอบสัญญาณวิทยุขึ้นจาก 10 % ถึง 90 % ใน ≈ 5 ms ตามที่โจทย์กำหนด",
    "**ระบบความปลอดภัย** — ถ้าไม่ได้เสียบจัมเปอร์ ARM (GP18) เครื่องจะไม่ส่งเลย; มีปุ่มเคาะมอร์สด้วยมือ (GP16) "
    "และไฟ LED บอกสถานะส่ง (GP17)",
])
P("ขั้นตอนการทำงานของโปรแกรม: เปิดเครื่อง → ตั้งค่า Si5351A → รอจนเสียบ ARM → ถ้ากดปุ่มเคาะจะส่งตามมือ "
  "ถ้าไม่กดจะส่ง DE INSTED HELLO K อัตโนมัติ แล้วพัก 5 วินาที วนซ้ำไปเรื่อย ๆ", indent=True)

H2("4.10 ขั้นที่ 10: รายงานและการเก็บงาน")
P("ทุกอย่างถูกสร้างจาก **สคริปต์ Python** (โฟลเดอร์ scripts/) จึงสร้างใหม่ได้ด้วยคำสั่งไม่กี่บรรทัด "
  "(ดู README.md) และเก็บทั้งหมดไว้ใน Git สาขา **diy-1l-rev01** แล้วอัปโหลดขึ้น GitHub "
  "เพื่อให้รุ่นพี่และสมาชิกกลุ่มเปิดดูและตรวจทานได้", indent=True)

# ================================================================ 5
H1("5. รายละเอียดแต่ละบล็อก แบบเข้าใจง่าย")
H2("5.1 ไฟเลี้ยง (MOD1)")
P("รับไฟ **19 V** จากอะแดปเตอร์โน้ตบุ๊กหรือแหล่งจ่ายไฟในแล็บ แล้วลดลงเป็นขั้นบันได "
  "19 → 15 → 12 → 5 → 3.3 V การลดทีละขั้นช่วยแบ่งความร้อนและทำให้ไฟของภาควิทยุสะอาด", indent=True)
bullets([
    "**ฟิวส์คืนตัวได้ (PPTC 0.5 A)** — ถ้ากระแสเกินจะตัดเอง พอเย็นแล้วกลับมาใช้ได้",
    "**ไดโอด Schottky 1N5819** — กันเสียบไฟกลับขั้ว",
    f"กินไฟภาควิทยุรวมประมาณ **{ch['I_12V_mA'] + ch['I_15V_mA']:.0f} mA** (จำลอง) ตอนทดสอบครั้งแรกให้ตั้งจำกัดกระแสที่ 0.4 A",
])
H2("5.2 ตัวสร้างความถี่ Si5351A")
P("ชิปตัวเล็กที่มีคริสตัล 25 MHz เป็น \"นาฬิกาอ้างอิง\" แล้วสร้างความถี่ที่ต้องการด้วยวงจร PLL "
  "สัญญาณที่ออกมาเป็น **คลื่นสี่เหลี่ยม** ซึ่งมีความถี่ส่วนเกิน (ฮาร์มอนิก) ติดมาด้วยเยอะ "
  "จึงต้องมีตัวกรอง BPF ตามหลังทันที", indent=True)
H2("5.3 ตัวกรองแบนด์พาส (BPF) 3 ขั้น")
P("เปรียบเหมือน **ตะแกรงร่อนทราย** ที่ให้ผ่านเฉพาะเม็ดขนาดที่ต้องการ ประกอบด้วยวงจรเรโซแนนซ์ 3 วง "
  "(ขดลวด + ตัวเก็บประจุ 33 pF) เชื่อมกันด้วยตัวเก็บประจุเล็ก ๆ 2.2 pF ด้านบน และมี 8.2 pF ที่ขาเข้า–ออก", indent=True)
fig(proj("sim/plots/bpf.png"), 14.5,
    f"ผลจำลองตัวกรอง BPF: ผ่านที่ 146.85 MHz (สูญเสีย {bpf['IL_f0_dB']:.1f} dB) และตัดความถี่อื่นได้มาก")
H2("5.4 สวิตช์ไดโอด (ตัวเปิด–ปิดคลื่น)")
P("ใช้ไดโอด 1N4148 สองตัว: ตัวหนึ่ง **อนุกรม** (ต่อในเส้นทาง) อีกตัว **ขนาน** (ลงกราวด์) "
  "ตอน \"เปิด\" ตัวอนุกรมนำกระแส ตัวขนานหยุด สัญญาณผ่านไปได้; ตอน \"ปิด\" สลับกัน "
  "ตัวขนานจะดูดสัญญาณลงกราวด์ ทำให้กั้นได้ดีมาก (35 dB) "
  "ทรานซิสเตอร์ 2N3904 สองตัวทำหน้าที่ \"ดึงกระแส\" ตามสัญญาณ PWM ที่ผ่านตัวกรอง RC แล้ว", indent=True)
fig(proj("sim/plots/pin_switch.png"), 14.5, "ผลจำลองสวิตช์ไดโอด: ตอนเปิด (ON) และตอนปิด (OFF)")
H2("5.5 เครื่องขยาย Q1 และ Q2")
P("**Q1 (2N5109)** ขยายสัญญาณขั้นแรก กระแสนิ่ง ≈ 44 mA จากนั้นผ่าน **ตัวลดทอน 6 dB** (ตัวต้านทาน 150/39/150 Ω) "
  "ซึ่งดูเหมือนเสียกำลังเปล่า ๆ แต่ช่วยแยกสองขั้นออกจากกัน ทำให้เครื่องขยายไม่หอน", indent=True)
P("**Q2 (2SC1970)** ขยายกำลังแบบ **Class A** หมายถึงทรานซิสเตอร์นำกระแสตลอดเวลา ไม่บิดรูปคลื่น "
  "เหมาะกับสัญญาณที่หรี่ขึ้นลง กระแสปรับได้ด้วยทริมพอต RV201 ตั้งแต่ 8.5 ถึง 44.6 mA "
  "(ให้เริ่มที่ 20 mA) มีวงจรหน่วงหลายจุดเพื่อให้เสถียร", indent=True)
fig(proj("sim/plots/stability.png"), 14.5, "ค่าความเสถียร K ของ Q1 และ Q2 ตลอดช่วงความถี่ (ต้องมากกว่า 1)")
fig(proj("sim/plots/pa_output.png"), 14.5, "ผลจำลองสัญญาณขาออกของเครื่องขยายกำลัง")
H2("5.6 ตัวลดทอน 30 dB และตัวกรองโลว์พาส (LPF)")
P("ตัวลดทอน 30 dB ลดกำลังลง 1,000 เท่า ให้อยู่ในกติกา และยังเป็น \"ตัวกันชน\" ปกป้องเครื่องขยาย "
  "ถ้าสายอากาศเสียหรือหลุด", indent=True)
P("ตัวกรอง LPF เป็นแบบ **Butterworth 9 ขั้น** ความถี่ตัด 170 MHz ให้คลื่นหลัก 146.85 MHz ผ่าน "
  "แต่ตัดความถี่สองเท่า (293.7 MHz) ขึ้นไปทิ้ง ใช้ขดลวด 5 ตัว (16.3/71.7/93.6 nH) และ C 4 ตัว (18/33/33/18 pF)", indent=True)
fig(proj("sim/plots/lpf.png"), 14.5,
    f"ผลจำลองตัวกรอง LPF: ผ่านที่ 146.85 MHz (เสีย {lpf['harmonics'][0]['real_dB']:.1f} dB) ตัด 2f₀ ได้ {lpf['harmonics'][1]['real_dB']:.0f} dB")
H2("5.7 สายอากาศไดโพล ½ คลื่น")
lam = 299.792458 / F_MHZ
P(f"ความยาวคลื่นที่ 146.85 MHz คือ {lam:.3f} m ครึ่งคลื่นจึงยาว ≈ {lam / 2:.3f} m "
  f"เมื่อคูณค่าแก้ความเร็ว ≈ 0.95 สำหรับลวดจริง จะได้ยาวรวม ≈ {lam / 2 * 0.95:.2f} m "
  f"คือแขนละ ≈ {lam / 4 * 0.95 * 100:.0f} cm ใน BOM เผื่อลวดไว้แขนละ 49 cm "
  "เพื่อตัดแต่งทีละน้อยจนค่า SWR ≤ 2.0 ตามข้อกำหนด R-11 (วัดด้วย NanoVNA)", indent=True)

# ================================================================ 6
H1("6. สัญญาณเปิด–ปิดแบบนุ่มนวล และความกว้างแถบสัญญาณ", new_page=False)
P("ถ้าเปิด–ปิดคลื่นวิทยุแบบ \"ฉับ\" จะเกิดเสียง **คลิก** ที่กระจายไปรบกวนความถี่ข้างเคียง "
  "(เรียกว่า key click) เหมือนการปิดประตูกระแทกเสียงดังไปทั้งบ้าน เราจึงทำให้สัญญาณ "
  "**ค่อย ๆ ขึ้นและค่อย ๆ ลง** เหมือนการค่อย ๆ ปิดประตู", indent=True)
fig(proj("sim/plots/envelope.png"), 14.5, f"รูปร่างขอบสัญญาณจากการจำลอง: ขึ้นจาก 10 % ถึง 90 % ใน {env['rise_10_90_ms']:.2f} ms")
fig(proj("sim/plots/spectrum.png"), 14.5, f"สเปกตรัมของสัญญาณมอร์ส: ความกว้างแถบ 99 % ≈ {env['OBW99_Hz']:.0f} Hz (กติกาให้ไม่เกิน 5,000 Hz)")

# ================================================================ 7
H1("7. ฮาร์มอนิก: ความถี่ส่วนเกินที่ต้องกำจัด", new_page=False)
P("วงจรที่ไม่เป็นเชิงเส้น (เช่น ชิปสร้างคลื่นสี่เหลี่ยม หรือเครื่องขยาย) จะสร้างความถี่ซ้ำ 2, 3, 4… เท่าของคลื่นหลัก "
  "ซึ่งอาจไปรบกวนวิทยุอื่น โจทย์กำหนดให้ต้องต่ำกว่าคลื่นหลักอย่างน้อย 40 dB (คือเบากว่า 10,000 เท่า)", indent=True)
rows = [["ฮาร์มอนิก", "ความถี่ (MHz)", "หลังเครื่องขยาย (dBc)", "LPF ตัดได้ (dB)", "ที่สายอากาศ (dBc)", "เกณฑ์ −40 dBc"]]
for h in ch["harmonics"][1:]:
    rows.append([f"{h['n']}f₀", f"{F_MHZ * h['n']:.2f}", f"{h['PA_out_dBc']:.1f}", f"{h['LPF_rej_dB_used']:.0f}",
                 f"{h['at_antenna_dBc']:.1f}", "ผ่าน"])
table(rows, [2.2, 2.6, 3.2, 2.6, 3.0, 2.4], size=13)
note("ตัวเลข \"LPF ตัดได้\" ถูกจำกัดไว้ที่ 70 dB เพราะของจริงจะมีสัญญาณรั่วผ่านกราวด์และสายต่อ "
     "(ค่าสมมติแบบระมัดระวัง) ต้องวัดจริงด้วยเครื่องวิเคราะห์สเปกตรัมตามขั้นตอน Appendix B ของโจทย์")

# ================================================================ 8
H1("8. รายการซื้อของ (BOM) และค่าใช้จ่าย")
P(f"รายการชิ้นส่วนทั้งหมด 65 รายการ ราคาประมาณรวม **≈ {total_thb:,.0f} บาท** (ราคาตามประกาศขาย ณ 21 ธ.ค. 2569 อาจเปลี่ยนได้) "
  "ไฟล์ Excel มีตะกร้าสั่งซื้อและเช็คลิสต์ประกอบให้ติ๊กทีละชิ้น", indent=True)
groups = {}
for r in bom_rows:
    g = r["Group"]
    groups.setdefault(g, [0, 0.0])
    groups[g][0] += 1
    groups[g][1] += float(r["Qty"]) * float(r["Est_unit_THB"] or 0)
rows = [["หมวด", "จำนวนรายการ", "ราคาประมาณ (บาท)"]]
for g, (n, v) in groups.items():
    rows.append([g, str(n), f"{v:,.0f}"])
rows.append(["**รวม**", f"**{len(bom_rows)}**", f"**{total_thb:,.0f}**"])
table(rows, [8.0, 3.5, 4.5], size=14)
H3("ชิ้นสำคัญที่ต้องสั่งก่อน (หายากหรือรอนาน)")
table([
    ["ชิ้นส่วน", "ราคาประมาณ", "ซื้อที่ไหน"],
    ["Si5351A-B-GT (ชิปเปล่า)", "≈ 108 บาท", "RS Thailand / Digi-Key / LCSC (ES ไม่มี)"],
    ["2N5109 (หรือ 2N3866 แทน)", "≈ 136 บาท/ตัว", "Lazada (สินค้านำเข้า)"],
    ["2SC1970", "50–120 บาท", "Lazada"],
    ["Attenuator 30 dB 2 W SMA", "≈ 290–324 บาท", "Lazada"],
    ["Dummy load 50 Ω 2 W SMA", "≈ 125 บาท", "Lazada"],
    ["Raspberry Pi Pico", "70–148 บาท", "Lazada / ร้านทั่วไป"],
    ["ขั้วต่อ SMA แบบติดขอบ PCB × 5", "≈ 35–54 บาท/ตัว", "ES (NELTRON) / Lazada"],
], [6.5, 3.5, 6.0], size=14)
P("**ข้อควรระวังเวลาซื้อ:** ตัวเก็บประจุค่า pF ต้องเป็นชนิด **C0G/NP0** เท่านั้น (ค่าไม่เปลี่ยนตามอุณหภูมิ) "
  "ถ้าร้านไม่ระบุชนิด ให้ถามหรือเลือกร้านที่ระบุชัดเจน", indent=True)

# ================================================================ 9
H1("9. งบประมาณการเชื่อมโยงสัญญาณ (Link Budget) ที่ระยะ 500 m", new_page=False)
P("Link budget คือการ **ทำบัญชีรายรับ–รายจ่ายของกำลังสัญญาณ** ว่าส่งออกไปเท่าไร เสียไประหว่างทางเท่าไร "
  "และเหลือถึงเครื่องรับพอให้ถอดได้หรือไม่ ส่วนที่เหลือเกินความจำเป็นเรียกว่า **margin** (ต้องเป็นบวก)", indent=True)
note("โจทย์ยังไม่ได้ให้ข้อมูลสถานีภาคพื้นดิน (Appendix C = TBS) ตัวเลขฝั่งรับด้านล่างจึงเป็น **ค่าสมมติแบบระมัดระวัง** "
     "ต้องแทนค่าจริงเมื่อ TA ประกาศ", title="สมมติฐาน:")
table([
    ["รายการ", "ค่า", "หมายเหตุ"],
    ["กำลังที่ขั้วสายอากาศ", f"{PT:+.1f} dBm", "จากการจำลอง"],
    ["อัตราขยายสายอากาศไดโพล (ส่ง)", f"+{GT:.2f} dBi", "ค่ามาตรฐานของไดโพล ½ คลื่น"],
    ["การสูญเสียในอากาศที่ 500 m", f"−{FSPL:.1f} dB", "สูตร FSPL = 20log(d km) + 20log(f MHz) + 32.44"],
    ["อัตราขยายสายอากาศรับ", f"{GR:+.1f} dBi", "สมมติ"],
    ["สายนำสัญญาณฝั่งรับ", f"−{LCABLE:.1f} dB", "สมมติ"],
    ["**กำลังที่ถึงเครื่องรับ**", f"**{PR:.1f} dBm**", ""],
    ["สัญญาณรบกวนพื้นฐาน (แถบ 500 Hz, NF 6 dB)", f"{NOISE:.1f} dBm", "−174 + 10log(500) + 6 (สมมติ)"],
    ["SNR ที่ต้องการสำหรับถอดมอร์ส", f"{SNR_REQ:.0f} dB", "สมมติ"],
    ["ความไวที่ต้องการ", f"{SENS:.1f} dBm", ""],
    ["**Margin**", f"**+{MARGIN:.0f} dB**", "เป็นบวกมาก → ผ่าน R-09 (จากการวิเคราะห์)"],
], [6.8, 3.2, 6.0], size=14)
P("แม้กำลังส่งจะน้อยมาก (ไมโครวัตต์) แต่ระยะ 500 m ในที่โล่งยังเหลือ margin มาก "
  "เพราะ CW ใช้แถบความถี่แคบ เครื่องรับจึงได้ยินแม้สัญญาณอ่อน", indent=True)

# ================================================================ 10
H1("10. ตารางเทียบกับข้อกำหนด R-01 ถึง R-12")
P("ตารางนี้บอกว่าแต่ละข้อกำหนดของโจทย์ \"ตอนนี้อยู่ตรงไหน\" — ส่วนใหญ่ **ผ่านในการจำลอง/คำนวณ** "
  "แต่ยังต้อง **วัดจริง** ก่อนอ้างว่าผ่านในรายงานฉบับสุดท้าย", indent=True)
table([
    ["ข้อ", "ข้อกำหนด (ย่อ)", "สิ่งที่ออกแบบไว้ / ผลจำลอง", "สถานะ"],
    ["R-01", "สถานีถอดข้อความได้ไม่ผิด", "ข้อความมอร์สมาตรฐาน + margin ลิงก์สูง", "รอทดสอบ"],
    ["R-02", "ความถี่ 146.850 MHz ±1 kHz", "ตั้งค่าได้ตรงพอดี; คริสตัล ±1.47 kHz → ชดเชย PPM", "รอวัด + ชดเชย"],
    ["R-03", "CW ≤ 60 wpm", "20 wpm (จุด 60 ms)", "ผ่าน (ออกแบบ)"],
    ["R-04", "เป็น CW ตามนิยาม ขอบ ≈ 5 ms", f"ขอบ {env['rise_10_90_ms']:.2f} ms", "ผ่าน (จำลอง)"],
    ["R-05", "ข้อความ DE INSTED HELLO K + จังหวะมาตรฐาน", "โปรแกรมทำตามตาราง 1/3/1/3/7", "ผ่าน (ออกแบบ)"],
    ["R-06", "กำลัง ≤ +10 dBm และคงที่", f"{ch['antenna_port_dBm']:+.1f} dBm", "ผ่าน (จำลอง)"],
    ["R-07", "OBW 99 % ≤ 5 kHz", f"{env['OBW99_Hz']:.0f} Hz", "ผ่าน (จำลอง)"],
    ["R-08", "ฮาร์มอนิก ≤ −40 dBc", f"แย่สุด {ch['harmonics'][1]['at_antenna_dBc']:.0f} dBc", "ผ่าน (จำลอง)"],
    ["R-09", "ลิงก์ 500 m margin เป็นบวก", f"+{MARGIN:.0f} dB (ค่าฝั่งรับสมมติ)", "ผ่าน (วิเคราะห์)"],
    ["R-10", "MCU ตัวเดียว ไม่มีโมดูลต้องห้าม", "Pico ตัวเดียว; Si5351A อยู่ในรายการที่อนุญาต", "ผ่าน (ตรวจแบบ)"],
    ["R-11", "SWR สายอากาศ ≤ 2.0", "ไดโพล ½ คลื่น ตัดแต่งด้วย NanoVNA", "รอวัด"],
    ["R-12", "ใช้ไฟของตัวเอง รายงานกระแส TX/idle", f"จำลองภาควิทยุ ≈ {ch['I_12V_mA'] + ch['I_15V_mA']:.0f} mA", "รอวัด"],
], [1.4, 4.6, 6.4, 3.6], size=13)

# ================================================================ 11
H1("11. ขั้นตอนต่อไป: สร้าง ประกอบ และทดสอบ")
H2("11.1 ทำแผ่นวงจร (วิธีรีดผงหมึก)")
numbered([
    "พิมพ์หน้า 1 ของ DIY_Etch_1to1_A4.pdf ด้วย **เครื่องพิมพ์เลเซอร์** ตั้ง \"ขนาดจริง 100 %\" แล้ววัดไม้บรรทัดในหน้าให้ได้ 100 mm พอดี",
    "ขัดแผ่นทองแดงให้สะอาดด้วยฝอยขัดหม้อ เช็ดด้วยแอลกอฮอล์",
    "วางกระดาษคว่ำลงบนทองแดง รีดด้วยเตารีดร้อน 3–5 นาที แช่น้ำแล้วลอกกระดาษ",
    "แช่น้ำยากัด (เฟอร์ริกคลอไรด์ หรือโซเดียมเปอร์ซัลเฟต) **สวมถุงมือและแว่นตา** ทำในพื้นที่ที่กำหนด น้ำยาใช้แล้วทิ้งเป็นขยะเคมี ห้ามเทลงท่อ",
    "ล้างหมึกออก เจาะรูตามตารางดอกสว่านในหน้า 3 แล้วเลื่อยแยก 3 บอร์ด",
])
H2("11.2 ประกอบและเปิดไฟครั้งแรก")
numbered([
    "บัดกรีชิ้นเตี้ยก่อน (ตัวต้านทาน ไดโอด) แล้วค่อยชิ้นสูง; ชิป Si5351A บัดกรีบนด้านลายทองแดงด้วยหัวแร้งปลายเล็ก + ฟลักซ์",
    "พันขดลวดตามจำนวนรอบในวงจร (ลวด 0.5 mm แกน 5 mm)",
    "**เปิดไฟครั้งแรกด้วยแหล่งจ่ายไฟจำกัดกระแส 0.4 A** เช็คแรงดันทุกจุด (15/12/5/3.3 V) ก่อนเสียบ Pico",
    "ตั้ง RV201 ให้ต่ำสุดก่อนใส่ Q2 แล้วค่อยปรับให้แรงดันคร่อม R222 = 0.20 V (≈ 20 mA)",
    "2SC1970 แท็บคือขา Collector **ต้องรองแผ่นฉนวน** กับฮีทซิงก์",
])
H2("11.3 การทดสอบตามโจทย์")
table([
    ["ขั้น", "ทดสอบ", "ต่ออย่างไร", "ผ่านเมื่อ"],
    ["0", "ปรับจูนตัวกรอง", "NanoVNA วัด BPF และ LPF ทีละตัว บีบ/ยืดขดลวด", "ตรงกับผลจำลอง"],
    ["1a", "ค่าทางวิทยุ", "เครื่องส่ง → ตัวลดทอน 30 dB → เครื่องวิเคราะห์สเปกตรัม; วัด SWR สายอากาศแยก",
     "R-02, R-06, R-07, R-08, R-11 ผ่าน"],
    ["1b", "ถอดรหัสผ่านสาย", "เครื่องส่ง → ลดทอน ≥ 60 dB → RTL-SDR", "ถอดได้ ≥ 9 ใน 10 ข้อความ"],
    ["2", "ส่งออกอากาศ", "ไดโพลที่ฐานเสาสถานี INSTED (ภายใต้การดูแลของสถานี)", "ถอดได้ ≥ 8 ใน 10 ข้อความ"],
], [1.2, 3.0, 7.3, 4.5], size=13)
H2("11.4 กฎความปลอดภัยที่ต้องจำ")
bullets([
    "**ห้ามเปิดเครื่องส่งโดยไม่มีโหลด** (สายอากาศ หรือ dummy load 50 Ω) ที่ขาออก",
    "**ห้ามต่อขาออกเข้าเครื่องวิเคราะห์ตรง ๆ** ต้องผ่านตัวลดทอนเสมอ ไม่งั้นเครื่องมือราคาแพงพังได้",
    "ส่งออกอากาศได้ **เฉพาะภายใต้ใบอนุญาตและการดูแลของสถานี INSTED**",
    "ระวังไฟฟ้าสถิต (ESD) และความร้อนจากหัวแร้ง/ฮีทซิงก์",
])

# ================================================================ 12
H1("12. ข้อจำกัดและความเสี่ยงที่ควรรู้", new_page=False)
table([
    ["เรื่อง", "ความเสี่ยง", "วิธีรับมือ"],
    ["โมเดลทรานซิสเตอร์", "ใช้โมเดลทดแทน ไม่ใช่ของผู้ผลิต ค่าจริงอาจต่างไป", "วัดอัตราขยายและความเสถียรจริง; ปรับไบแอส/วงจรหน่วง"],
    ["ขดลวดพันมือ", "ค่าเหนี่ยวนำคลาดได้ง่าย", "จูนด้วย NanoVNA ทีละวง"],
    ["คริสตัล ±10 ppm", "ความถี่คลาดเกิน ±1 kHz ได้", "วัดแล้วใส่ค่า PPM ในโปรแกรม"],
    ["ชิป Si5351A บัดกรีมือ", "ขาจิ๋ว อาจลัดวงจร", "ใช้ฟลักซ์ + ลวดซับตะกั่ว ตรวจด้วยแว่นขยาย"],
    ["กราวด์ของแผ่นหน้าเดียว", "ไม่ต่อเนื่องเท่าแผ่นสองหน้า อาจมีสัญญาณรั่ว", "กราวด์เต็มพื้นที่ + น็อตยึดกราวด์ + วัดฮาร์มอนิกจริง"],
    ["ราคา/สต็อก", "ราคาบนเว็บเปลี่ยนได้", "เช็คก่อนสั่งและซื้อสำรองชิ้นราคาถูก"],
], [3.6, 6.0, 6.4], size=13)

# ================================================================ 13
H1("13. การใช้เครื่องมือ AI (ตามข้อ 10.6 ของโจทย์)", new_page=False)
P("โจทย์กำหนดให้แจ้งการใช้ AI ในรายงาน งานนี้ใช้ **Claude Code (โมเดล Claude ของ Anthropic)** ช่วยทำงานต่อไปนี้ "
  "ภายใต้การสั่งงานและการตัดสินใจของเจ้าของงาน", indent=True)
bullets([
    "เขียนสคริปต์ Python สำหรับคำนวณ จำลองวงจร (ngspice) วาด schematic และออกแบบ PCB ใน KiCad แบบอัตโนมัติ",
    "ตรวจ ERC/DRC และแก้ข้อผิดพลาด สร้างไฟล์กัดแผ่น Gerber BOM และรายงาน",
    "ค้นหาแหล่งซื้อชิ้นส่วนบนเว็บ และเสนอชิ้นส่วนทดแทน (เจ้าของงานเป็นผู้ยืนยันทุกชิ้น)",
    "เขียนโปรแกรม MicroPython และเรียบเรียงรายงานฉบับนี้",
])
P("การตัดสินใจเลือกชิ้นส่วนทดแทน การยืนยันผลออกแบบ และการทดสอบจริง เป็นความรับผิดชอบของกลุ่ม "
  "ผลจาก AI ทั้งหมดต้องตรวจสอบด้วยการวัดจริงก่อนนำไปใช้", indent=True)

# ================================================================ 14
H1("ภาคผนวก ก: อภิธานศัพท์ (คำศัพท์ที่เจอบ่อย)")
table([
    ["คำศัพท์", "ความหมายแบบง่าย"],
    ["CW (Continuous Wave)", "การส่งวิทยุด้วยการเปิด–ปิดคลื่นเป็นรหัสมอร์ส"],
    ["MHz", "ล้านรอบต่อวินาที — 146.85 MHz คือคลื่นสั่น 146.85 ล้านครั้งต่อวินาที"],
    ["dB / dBm / dBc", "หน่วยเทียบกำลังแบบลอการิทึม; dBm เทียบกับ 1 mW; dBc เทียบกับคลื่นหลัก"],
    ["ฮาร์มอนิก", "ความถี่ส่วนเกินที่เป็นจำนวนเท่าของคลื่นหลัก (2 เท่า, 3 เท่า …)"],
    ["BPF / LPF", "ตัวกรองให้ผ่านเฉพาะช่วงความถี่ / ให้ผ่านเฉพาะความถี่ต่ำกว่าจุดตัด"],
    ["PLL", "วงจรล็อกความถี่ ใช้คูณความถี่จากคริสตัลให้สูงขึ้นอย่างแม่นยำ"],
    ["ppm", "ส่วนในล้านส่วน ใช้บอกความแม่นของคริสตัล"],
    ["Class A", "รูปแบบเครื่องขยายที่นำกระแสตลอด ไม่บิดเพี้ยนแต่กินไฟ"],
    ["K-factor", "ตัวเลขบอกว่าเครื่องขยายจะหอนเองหรือไม่ (ต้อง > 1)"],
    ["SWR", "ตัวเลขบอกว่าสายอากาศ \"รับ\" กำลังได้ดีแค่ไหน (1.0 ดีที่สุด, ≤ 2.0 ผ่าน)"],
    ["OBW 99 %", "ความกว้างแถบความถี่ที่บรรจุกำลัง 99 % ของสัญญาณ"],
    ["Schematic", "แผนที่วงจร บอกว่าชิ้นส่วนต่อกันอย่างไร"],
    ["PCB / Gerber", "แผ่นวงจรพิมพ์ / ไฟล์มาตรฐานสำหรับผลิตแผ่นวงจร"],
    ["ERC / DRC", "การตรวจกฎทางไฟฟ้าของ schematic / การตรวจกฎการออกแบบของแผ่นวงจร"],
    ["SPICE / ngspice", "โปรแกรมจำลองการทำงานของวงจรในคอมพิวเตอร์"],
    ["Parasitics", "ค่าแฝงที่ไม่ได้ตั้งใจ เช่น ความเหนี่ยวนำของขาชิ้นส่วน"],
    ["BOM", "Bill of Materials — รายการชิ้นส่วนที่ต้องซื้อ"],
    ["NanoVNA", "เครื่องวัดราคาถูกสำหรับดูการตอบสนองของตัวกรองและ SWR ของสายอากาศ"],
    ["SMA", "ขั้วต่อสายสัญญาณวิทยุขนาดเล็กแบบเกลียว"],
], [4.6, 11.4], size=14)

# ================================================================ 15
H1("ภาคผนวก ข: เทียบกับหัวข้อที่โจทย์ให้ใส่ใน Design Document", new_page=False)
table([
    ["หัวข้อตามโจทย์ (ข้อ 6.1)", "อยู่ในรายงานนี้"],
    ["1. บทนำและวัตถุประสงค์", "หัวข้อ 1–2"],
    ["2. วิเคราะห์ข้อกำหนด R-01 ถึง R-12", "หัวข้อ 2.3 และ 10"],
    ["3. สถาปัตยกรรมระบบ + เหตุผลของแต่ละบล็อก", "หัวข้อ 3 และ 5"],
    ["4. แผนความถี่ (ค่าตั้ง synthesizer, ค่าคลาดเคลื่อน)", "หัวข้อ 4.2 ก)"],
    ["5. การเลือกมอดูเลชัน + โปรโตคอล + จังหวะ", "หัวข้อ 2.2, 4.2 ข), 4.9 และ 6"],
    ["6. Link budget 500 m", "หัวข้อ 9"],
    ["7. การออกแบบวงจรแต่ละบล็อก (คำนวณ + จำลอง)", "หัวข้อ 4.3, 5 และ 7"],
    ["8. รายการชิ้นส่วนและราคา", "หัวข้อ 8"],
    ["9. แผนทดสอบเทียบข้อกำหนด", "หัวข้อ 10 และ 11.3"],
    ["10. ตารางเวลาและการแบ่งงาน", "ยังไม่มี — กลุ่มต้องเติมเอง"],
], [9.0, 7.0], size=14)

# ================================================================ Appendix C (landscape schematics)
sch_sec = doc.add_section()
setup_section(sch_sec, landscape=True)
sch_sec.different_first_page_header_footer = False
H1("ภาคผนวก ค: วงจร (Schematic) ทุกแผ่น", new_page=False)
P("ภาพวงจรจาก KiCad 10 (ไฟล์ต้นฉบับแบบเวกเตอร์ซูมได้ไม่แตกอยู่ใน outputs/schematics_all.pdf)", after=2)
for i, (src, cap) in enumerate((
        ("system_interconnect/system_interconnect_schematic.svg", "แผนผังการต่อระหว่างบอร์ดทั้งระบบ"),
        ("mod1_power_mcu_clock/mod1_power_mcu_clock_schematic.svg", "วงจร MOD1 — ไฟเลี้ยง, Raspberry Pi Pico, Si5351A"),
        ("mod2_rf_chain/mod2_rf_chain_schematic.svg", "วงจร MOD2 — BPF, สวิตช์ไดโอด, Q1, ตัวลดทอน 6 dB, Q2"),
        ("mod3_lpf/mod3_lpf_schematic.svg", "วงจร MOD3 — ตัวกรองโลว์พาส 9 ขั้น"),
)):
    name = os.path.basename(src).replace(".svg", ".png")
    fig(render(src, name, width=5000), 18.5 if i == 0 else 21.5, cap, new_page=i > 0)

end_sec = doc.add_section()
setup_section(end_sec)
end_sec.different_first_page_header_footer = False
H1("ภาคผนวก ง: ไฟล์ทั้งหมดในโปรเจกต์", new_page=False)
table([
    ["ตำแหน่ง", "เนื้อหา"],
    ["PROJECT_SPEC.md", "สเปกของงานและการตัดสินใจ D1–D8"],
    ["SOURCING_CHECK_2026-12-21.md", "ผลการหาซื้อชิ้นส่วนและชิ้นที่เปลี่ยน"],
    ["README.md", "คำอธิบายย่อและคำสั่งสร้างไฟล์ใหม่ทั้งหมด"],
    ["scripts/", "สคริปต์ Python ทั้งหมด (คำนวณ จำลอง วาดวงจร PCB ไฟล์ผลิต BOM รายงาน)"],
    ["sim/", "ผลการจำลอง (JSON), กราฟ, ไฟล์ netlist ของ SPICE"],
    ["mod1_power_mcu_clock/, mod2_rf_chain/, mod3_lpf/", "โปรเจกต์ KiCad ของแต่ละบอร์ด, Gerber, ภาพตัวอย่าง, ผลตรวจ ERC/DRC"],
    ["system_full/, system_interconnect/", "วงจรรวมทั้งระบบ (A1) และแผนผังการต่อ"],
    ["firmware/cw_beacon_pico.py", "โปรแกรม MicroPython"],
    ["outputs/", "ไฟล์กัดแผ่น 1:1, BOM, schematic รวม, รายงานเทคนิค, รายงานฉบับนี้"],
    ["lib/cwdiy.pretty", "footprint ที่ทำเอง: ขดลวดอากาศ, SMA ติดขอบ"],
], [7.5, 8.5], size=14)
H2("แหล่งอ้างอิง")
numbered([
    "Design Instruction — CubeSat RF Downlink Prototype, Teaching Assistant, KMUTNB, Version 1.0, 28 Nov 2026",
    "CW_RF_Engineering_Design_Baseline_RevA.md (CW-RF-EDB-001 Rev A) และ CW Modulation Systems.docx ของกลุ่ม",
    "Skyworks/Silicon Labs, Si5351A/B/C-B datasheet และ AN619 (การตั้งค่า register)",
    "Recommendation ITU-R SM.329-13 (2024) — Unwanted emissions in the spurious domain",
    "KiCad 10 documentation; ngspice-47 user manual",
    "ฟอนต์ TH Sarabun PSK © SIPA (สัญญาอนุญาต SIL Open Font License 1.1)",
])

doc.core_properties.author = AUTHOR
doc.core_properties.title = "รายงานการออกแบบเครื่องส่งวิทยุ CW 146.850 MHz"
st_el = doc.settings.element
if st_el.find(qn("w:doNotAutoCompressPictures")) is None:
    _nc = OxmlElement("w:doNotAutoCompressPictures")
    _after = ("forceUpgrade", "captions", "readModeInkLockDown", "smartTagType", "schemaLibrary",
              "shapeDefaults", "doNotEmbedSmartTags", "decimalSymbol", "listSeparator")
    _nxt = next((c for c in st_el if c.tag.split("}")[1] in _after), None)
    if _nxt is not None:
        _nxt.addprevious(_nc)
    else:
        st_el.append(_nc)
os.makedirs(os.path.dirname(OUT), exist_ok=True)
doc.save(OUT)
print("saved", OUT, "figures:", _fig[0])
