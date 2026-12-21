"""BOM from the three module netlists -> outputs/BOM.csv + outputs/BOM_CW_TX_DIY.xlsx (4 sheets).
Prices are ESTIMATES (THB) from the 21 Dec 2026 sourcing check / typical Thai retail; verify at purchase."""
from __future__ import annotations

import csv
import json
import urllib.parse
from collections import OrderedDict
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

import build_sch
from common import ROOT

MODS = {"mod1_power_mcu_clock": "MOD1", "mod2_rf_chain": "MOD2", "mod3_lpf": "MOD3"}
OUT = ROOT / "outputs"


def drill_of(fp: str) -> str:
    table = [("MountingHole", "3.2"), ("TerminalBlock", "1.3"), ("RaspberryPi_Pico", "1.0"), ("PinHeader", "1.0"),
             ("Potentiometer", "1.0"), ("TO-220", "1.1"), ("AirCoil", "1.1"), ("L_Axial", "1.1"),
             ("D_DO-41", "1.1"), ("D_DO-35", "0.9"), ("SW_PUSH", "1.1"), ("Fuse", "1.0"), ("TestPoint", "1.0"),
             ("TO-39", "0.9"), ("TO-92", "0.85"), ("Crystal", "0.9"), ("LED", "0.9"), ("CP_Radial", "0.9"),
             ("C_Disc", "0.85"), ("R_Axial", "0.9"), ("SMA", "— (SMD B.Cu)"), ("MSOP", "— (SMD B.Cu)")]
    return next((d for k, d in table if k in fp), "")


def classify(ref, value, fp, desc):
    """-> (purchase description, group, unit price THB est., search keyword, spec to check, polarity)"""
    v = value
    if ref.startswith("H"):
        return None
    if ref.startswith("TP"):
        return None
    if ref.startswith("L") and "AirCoil" in fp:
        return ("ขดลวดอากาศพันเอง (ใช้ลวดทองแดงอาบน้ำยา 0.5 mm)", "E วัสดุ/เครื่องมือ", 0.0,
                "", desc, "")
    if ref.startswith("L"):
        return ("RFC 0.47 uH axial (molded/colour-code)", "A อะไหล่ทั่วไป", 5.0, "inductor axial 0.47uH",
                "SRF > 300 MHz, axial 10 mm", "")
    if ref.startswith("R") and not ref.startswith("RV"):
        w = "0.5W" if "0.5W" in v else "1/4W"
        val = v.replace(" 0.5W", "")
        return (f"ตัวต้านทาน {val} Ω {w} 5% (คาร์บอน/เมทัลฟิล์ม)", "A อะไหล่ทั่วไป", 2.0 if w == "0.5W" else 1.0,
                f"resistor {val} ohm {w}", "8.2 Ω ควร 1%" if val == "8.2" else "", "")
    if ref.startswith("RV"):
        return ("ทริมพอต 3386P 100 Ω", "A อะไหล่ทั่วไป", 15.0, "3386P 100 ohm trimpot", "เกลียวปรับ 1 รอบ", "")
    if ref.startswith("C"):
        if "C_Polarized" in desc or v.endswith("u") and v in ("10u", "47u", "100u"):
            return (f"C อิเล็กโทรไลต์ {v}F ≥25 V 105°C", "A อะไหล่ทั่วไป", 4.0 if v != "100u" else 8.0,
                    f"electrolytic capacitor {v}F 35V", "100u ต้อง 35 V (VIN)", "+ ขายาว")
        if v == "1n C0G":
            v = "1n"
        if v.endswith("p"):
            vv = v.replace(" C0G", "")
            return (f"C เซรามิก {vv}F C0G/NP0 50 V ขาห่าง 2.5 mm", "A อะไหล่ทั่วไป", 3.0,
                    f"ceramic capacitor NP0 {vv}F", "ต้องเป็น C0G/NP0 (ไม่ใช่ X7R/Y5V)", "")
        if v in ("1n",):
            return ("C เซรามิก 1 nF C0G/NP0 50 V ขาห่าง 2.5 mm", "A อะไหล่ทั่วไป", 3.0,
                    "ceramic capacitor NP0 1nF 102", "C0G/NP0 สำหรับ RF bypass", "")
        return (f"C เซรามิก/MLCC {v}F 50 V ขาห่าง 5 mm", "A อะไหล่ทั่วไป", 2.0, f"MLCC capacitor {v}F 50V",
                "", "")
    if ref.startswith("D"):
        if "LED" in desc or "LED" in v:
            return (f"{v}", "A อะไหล่ทั่วไป", 2.0, f"LED 3mm {v.split()[1] if len(v.split())>1 else ''}", "", "ขายาว = A")
        if "1N4148" in v:
            return ("ไดโอด 1N4148 (DO-35) ใช้เป็นสวิตช์ RF", "A อะไหล่ทั่วไป", 1.0, "1N4148 DO-35",
                    "เลือกล็อตเดียวกัน (Cj ~ใกล้เคียง)", "แถบ = K")
        if "4735" in v:
            return ("ซีเนอร์ 1N4735A 6.2 V 1 W", "A อะไหล่ทั่วไป", 2.0, "1N4735A zener 6.2V", "", "แถบ = K")
        return (f"ไดโอด {v} Schottky 1 A 40 V", "A อะไหล่ทั่วไป", 3.0, f"{v} schottky", "", "แถบ = K")
    if ref.startswith("Q"):
        if "2N3904" in v:
            return ("ทรานซิสเตอร์ 2N3904 TO-92", "A อะไหล่ทั่วไป", 2.0, "2N3904", "", "E B C")
        if "2N5109" in v:
            return ("ทรานซิสเตอร์ RF 2N5109 TO-39 (ทางเลือก 2N3866 ขาเหมือนกัน)", "D ทรานซิสเตอร์ RF", 136.0,
                    "2N5109 TO-39", "ของแท้/ตัวถังโลหะ; ทางเลือก 2N3866", "E B C (มองใต้)")
        if "2SC1970" in v:
            return ("ทรานซิสเตอร์ RF 2SC1970 TO-220 (Mitsubishi)", "D ทรานซิสเตอร์ RF", 120.0, "2SC1970",
                    "ตรวจขา B-C-E ตาม datasheet; ชุดฉนวนรองฮีทซิงก์", "B C E (แท็บ=C)")
    if ref.startswith("U"):
        if "Si5351" in v:
            return ("Si5351A-B-GT MSOP-10 (IC เปล่า)", "C MCU/IC", 108.0, "Si5351A-B-GT",
                    "ต้องเป็นตัว IC เปล่า MSOP-10 (RS 823-1987 / Digi-Key / LCSC)", "จุดขา 1")
        if "78L33" in v:
            return ("ตัวคุมแรงดัน L78L33ACZ TO-92", "A อะไหล่ทั่วไป", 6.0, "L78L33 TO-92", "", "OUT GND IN")
        return (f"ตัวคุมแรงดัน {v} TO-220 + ฮีทซิงก์", "A อะไหล่ทั่วไป", 12.0, v, "", "IN GND OUT")
    if ref.startswith("A"):
        return ("Raspberry Pi Pico (RP2040) + ขา header", "C MCU/IC", 148.0, "raspberry pi pico rp2040",
                "รุ่นขาเสียบ (ไม่ใช่ Pico W/2 ถ้าใช้เฟิร์มแวร์นี้ก็ได้ทั้งคู่)", "USB ชิดขอบ")
    if ref.startswith("Y"):
        return ("คริสตัล 25.000 MHz HC-49 CL 10 pF (±10 ppm)", "C MCU/IC", 10.0, "crystal 25MHz HC49",
                "ความคลาดเคลื่อน ≤ ±10 ppm; ชดเชยในเฟิร์มแวร์", "")
    if ref.startswith("JP"):
        return ("Pin header 1×2 + jumper cap", "A อะไหล่ทั่วไป", 2.0, "jumper cap 2.54mm", "", "")
    if ref.startswith("J"):
        if "SMA" in v:
            return ("SMA female edge-launch สำหรับ PCB 1.6 mm", "B RF/SMA", 35.0, "SMA edge mount pcb 1.6mm",
                    "แบบหนีบขอบ (edge launch), 50 Ω", "")
        if "PWR" in v or "VIN" in v:
            n = 2 if "VIN" in v else 3
            return (f"Terminal block {n} ขา ระยะ 5.0 mm (KF301/MKDS)", "A อะไหล่ทั่วไป", 6.0 * n / 2,
                    f"terminal block {n}P 5.0mm", "ระยะขา 5.0 mm", "ช่องสายหันออกนอกบอร์ด")
        return ("Pin header 1×3 2.54 mm + สายแพ 3 เส้น", "A อะไหล่ทั่วไป", 3.0, "pin header 2.54mm", "", "")
    if ref.startswith("JP"):
        return ("Pin header 1×2 + jumper cap", "A อะไหล่ทั่วไป", 2.0, "jumper cap 2.54mm", "", "")
    if ref.startswith("SW"):
        return ("สวิตช์กด 6×6 mm 4 ขา", "A อะไหล่ทั่วไป", 2.0, "tactile switch 6x6", "", "")
    if ref.startswith("F"):
        return ("PPTC resettable fuse 0.5 A hold (MF-R050 / RXEF050)", "A อะไหล่ทั่วไป", 5.0, "PPTC 0.5A radial",
                "Ihold 0.5 A, ≥30 V", "")
    return (desc or v, "A อะไหล่ทั่วไป", 0.0, v, "", "")


OFFBOARD = [
    ("ATT1", "Attenuator 30 dB 2 W SMA M-F DC-6 GHz", 1, "B RF/SMA", 324.0, "SMA attenuator 30dB 2W",
     "บังคับใช้ตอนทดสอบ PA ครั้งแรก (RevA §7.3)"),
    ("DL1", "Dummy load 50 Ω 2 W SMA", 1, "B RF/SMA", 125.0, "SMA dummy load 50 ohm 2W", "ห้ามจ่ายไฟ MOD2 โดยไม่มีโหลด"),
    ("W1-W3", "สาย RG316 SMA male–male 30 cm", 3, "B RF/SMA", 60.0, "RG316 SMA male to male cable", ""),
    ("PS1", "Adapter 19 V 2 A (หัวตามมี) หรือ bench supply", 1, "E วัสดุ/เครื่องมือ", 250.0, "adapter 19V 2A", "จำกัดกระแส 0.4 A ตอนเปิดครั้งแรก"),
    ("HS1-4", "ฮีทซิงก์ TO-220 + ชุดฉนวน/น็อต M3", 4, "A อะไหล่ทั่วไป", 8.0, "heatsink TO-220", "2SC1970 แท็บเป็น C ต้องมีฉนวน"),
    ("PCB1", "แผ่น PCB FR-4 ทองแดงหน้าเดียว 15×20 cm 1.6 mm", 1, "E วัสดุ/เครื่องมือ", 90.0, "pcb single side 15x20", ""),
    ("WIRE1", "ลวดทองแดงอาบน้ำยา 0.5 mm (~5 m)", 1, "E วัสดุ/เครื่องมือ", 60.0, "enameled copper wire 0.5mm", "ใช้พันขดลวดอากาศ 10 ตัว"),
    ("CHEM1", "เฟอร์ริกคลอไรด์/โซเดียมเปอร์ซัลเฟต + น้ำยาลอกลาย", 1, "E วัสดุ/เครื่องมือ", 80.0, "ferric chloride pcb etching", ""),
    ("M3", "เสารองบอร์ด M3 10 mm + น็อต", 12, "A อะไหล่ทั่วไป", 2.5, "M3 standoff 10mm", ""),
    ("ANT1", "ลวด/ท่อทองแดง Ø2 mm สำหรับ dipole 2×49 cm + ขั้วต่อ", 1, "E วัสดุ/เครื่องมือ", 80.0, "copper wire 2mm", "ตัดแต่งด้วย NanoVNA ให้ SWR ≤ 2"),
]


def link_shopee(k):
    return "https://shopee.co.th/search?keyword=" + urllib.parse.quote(k)


def link_lazada(k):
    return "https://www.lazada.co.th/catalog/?q=" + urllib.parse.quote(k)


def link_es(k):
    return "https://www.es.co.th/tabs.asp?keyword=" + urllib.parse.quote(k)


def collect():
    rows = []
    allrefs = set()
    for proj, mod in MODS.items():
        nets, comps = build_sch.read_netlist(ROOT / proj / f"{proj}.net")
        desc = {}
        from kicad_sexpr import parse, find, find_all
        tree = parse((ROOT / proj / f"{proj}.net").read_text(encoding="utf-8"))[0]
        for c in find_all(find(tree, "components"), "comp"):
            d = find(c, "description")
            lib = find(c, "libsource")
            desc[find(c, "ref")[1]] = ((d[1] if d else "") + " | " + (find(lib, "part")[1] if lib else ""))
        for ref, c in comps.items():
            allrefs.add(ref)
            cl = classify(ref, c["value"], c["footprint"], desc.get(ref, ""))
            if cl is None:
                continue
            rows.append({"module": mod, "ref": ref, "value": c["value"], "fp": c["footprint"].split(":")[1],
                         "drill": drill_of(c["footprint"]), "desc": desc.get(ref, "").split(" | ")[0],
                         "buy": cl[0], "group": cl[1], "price": cl[2], "kw": cl[3], "check": cl[4], "pol": cl[5]})
    return rows, allrefs


def grouped(rows):
    g = OrderedDict()
    for r in sorted(rows, key=lambda r: (r["group"], r["buy"], r["ref"])):
        k = (r["buy"], r["group"])
        g.setdefault(k, []).append(r)
    return g


def main():
    rows, allrefs = collect()
    OUT.mkdir(exist_ok=True)
    g = grouped(rows)
    # ---- CSV (one line per purchase item)
    with open(OUT / "BOM.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Item", "Qty", "RefDes", "Description", "Group", "Est_unit_THB", "Search_keyword"])
        for i, ((buy, grp), rs) in enumerate(g.items(), start=1):
            w.writerow([i, len(rs), " ".join(r["ref"] for r in rs), buy, grp, rs[0]["price"], rs[0]["kw"]])
        for j, o in enumerate(OFFBOARD, start=len(g) + 1):
            w.writerow([j, o[2], o[0], o[1], o[3], o[4], o[5]])
    # ---- parity BOM vs netlist
    bom_refs = {r["ref"] for r in rows}
    excluded = {r for r in allrefs if r.startswith(("H", "TP"))}
    parity = {"netlist_refs": len(allrefs), "bom_refs": len(bom_refs), "excluded_non_purchased": sorted(excluded),
              "missing_in_bom": sorted(allrefs - bom_refs - excluded), "extra_in_bom": sorted(bom_refs - allrefs)}
    (OUT / "bom_parity.json").write_text(json.dumps(parity, indent=1, ensure_ascii=False), encoding="utf-8")

    # ---- XLSX
    wb = Workbook()
    head = Font(bold=True, color="FFFFFF")
    fill = PatternFill("solid", fgColor="1F4D2B")

    def sheet(ws, headers, widths):
        ws.append(headers)
        for c in ws[1]:
            c.font, c.fill = head, fill
            c.alignment = Alignment(wrap_text=True, vertical="center")
        for i, wdt in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(i)].width = wdt
        ws.freeze_panes = "A2"

    # 1 Shopee_TH_Cart
    ws = wb.active
    ws.title = "Shopee_TH_Cart"
    sheet(ws, ["กลุ่มร้าน (รวมส่ง)", "รายการ", "จำนวน", "คำค้น", "Shopee (ค้นหา)", "Lazada (ค้นหา)", "สเปกที่ต้องเช็ก",
               "ราคา/หน่วย (ประมาณ)", "รวม"], [22, 46, 8, 30, 18, 18, 40, 14, 12])
    r0 = 2
    items = [(grp, buy, len(rs), rs[0]["kw"], rs[0]["check"], rs[0]["price"]) for (buy, grp), rs in g.items()
             if "พันเอง" not in buy]
    items += [(o[3], o[1], o[2], o[5], o[6], o[4]) for o in OFFBOARD]
    items.sort(key=lambda t: t[0])
    for i, (grp, buy, q, kw, chk, pr) in enumerate(items):
        r = r0 + i
        ws.append([grp, buy, q, kw, "Shopee", "Lazada", chk, pr, f"=C{r}*H{r}"])
        ws.cell(r, 5).hyperlink = link_shopee(kw)
        ws.cell(r, 6).hyperlink = link_lazada(kw)
        ws.cell(r, 5).style = ws.cell(r, 6).style = "Hyperlink"
    last = r0 + len(items) - 1
    ws.append(["", "รวมทั้งหมด (ประมาณ)", "", "", "", "", "", "", f"=SUM(I{r0}:I{last})"])
    ws.append(["หมายเหตุ: Shopee ต้องล็อกอินจึงค้นหาได้ ราคาเป็นค่าประมาณจากการตรวจ ES/Lazada/RS วันที่ 21 ธ.ค. 2026 "
               "— ตรวจราคาจริงก่อนสั่ง"])

    # 2 BOM_Purchasing
    ws = wb.create_sheet("BOM_Purchasing")
    sheet(ws, ["Item", "Qty", "RefDes", "Description", "Value", "Footprint", "Group", "ES search", "Unit THB (est.)",
               "Total THB", "Note"], [6, 6, 34, 46, 12, 34, 20, 12, 12, 12, 36])
    for i, ((buy, grp), rs) in enumerate(g.items(), start=1):
        r = i + 1
        ws.append([i, len(rs), " ".join(x["ref"] for x in rs), buy, rs[0]["value"], rs[0]["fp"], grp, "ES",
                   rs[0]["price"], f"=B{r}*I{r}", rs[0]["check"]])
        if rs[0]["kw"]:
            ws.cell(r, 8).hyperlink = link_es(rs[0]["kw"])
            ws.cell(r, 8).style = "Hyperlink"
    n = len(g) + 1
    for j, o in enumerate(OFFBOARD, start=n + 1):
        ws.append([j - 1, o[2], o[0], o[1], "", "off-board", o[3], "ES", o[4], f"=B{j}*I{j}", o[6]])
        ws.cell(j, 8).hyperlink = link_es(o[5])
        ws.cell(j, 8).style = "Hyperlink"
    lastb = n + len(OFFBOARD)
    ws.append(["", f"=SUM(B2:B{lastb})", "", "รวมงบประมาณ", "", "", "", "", "", f"=SUM(J2:J{lastb})"])

    # 3 Assembly_Checklist
    ws = wb.create_sheet("Assembly_Checklist")
    sheet(ws, ["[ ]", "Module", "Ref", "Value", "Footprint", "Drill mm", "Polarity / orientation", "Note"],
          [5, 8, 8, 18, 44, 14, 26, 50])
    order = {"Si5351": 0, "SMA": 1}
    for mod in ("MOD1", "MOD2", "MOD3"):
        rs = sorted([r for r in rows if r["module"] == mod],
                    key=lambda r: (0 if "MSOP" in r["fp"] else 1 if "SMA" in r["fp"] else 2,
                                   r["ref"][0], int("".join(ch for ch in r["ref"] if ch.isdigit()) or 0)))
        for r in rs:
            note = r["desc"][:90]
            if "MSOP" in r["fp"] or "SMA" in r["fp"]:
                note = "บัดกรีบนด้านทองแดง (B.Cu) ก่อนชิ้นอื่น — " + note
            ws.append(["[ ]", mod, r["ref"], r["value"], r["fp"], r["drill"], r["pol"], note])
    # 4 Shop_Summary
    ws = wb.create_sheet("Shop_Summary")
    sheet(ws, ["กลุ่มร้าน", "จำนวนรายการ", "จำนวนชิ้นรวม", "งบประมาณ (THB)"], [26, 14, 14, 16])
    groups = sorted({t[0] for t in items})
    for i, grp in enumerate(groups, start=2):
        ws.append([grp, f'=COUNTIF(Shopee_TH_Cart!A:A,A{i})', f'=SUMIF(Shopee_TH_Cart!A:A,A{i},Shopee_TH_Cart!C:C)',
                   f'=SUMIF(Shopee_TH_Cart!A:A,A{i},Shopee_TH_Cart!I:I)'])
    k = len(groups) + 1
    ws.append(["รวม", f"=SUM(B2:B{k})", f"=SUM(C2:C{k})", f"=SUM(D2:D{k})"])
    xl = OUT / "BOM_CW_TX_DIY.xlsx"
    wb.save(xl)
    total = sum(len(rs) * rs[0]["price"] for rs in g.values()) + sum(o[2] * o[4] for o in OFFBOARD)
    print(xl, "lines", len(g), "+ off-board", len(OFFBOARD), "est. total THB", round(total), "parity", parity)
    return parity, total


if __name__ == "__main__":
    main()
