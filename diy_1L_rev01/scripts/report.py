"""report.html (offline, everything embedded) + report.pdf (Edge headless) + verification summary."""
from __future__ import annotations

import base64
import csv
import html
import json
import subprocess
from pathlib import Path

from common import ROOT
import design as D

OUT = ROOT / "outputs"
MODS = ["mod1_power_mcu_clock", "mod2_rf_chain", "mod3_lpf"]
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def b64(p: Path, mime):
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()


def img(p: Path, alt, width="100%"):
    mime = "image/svg+xml" if p.suffix == ".svg" else "image/png"
    return f'<img alt="{html.escape(alt)}" src="{b64(p, mime)}" style="width:{width}">'


def rotated_svg(p: Path) -> str:
    """Rotate a KiCad schematic SVG by 90 deg (vector kept) so a landscape sheet fills a portrait A4 page."""
    import re
    t = p.read_text(encoding="utf-8")
    m = re.search(r'width="([\d.]+)mm" height="([\d.]+)mm" viewBox="[\d. ]+"', t)
    w, h = float(m.group(1)), float(m.group(2))
    start = t.index(">", m.end()) + 1
    end = t.rindex("</svg>")
    head = t[:m.start()] + f'width="{h}mm" height="{w}mm" viewBox="0 0 {h} {w}"' + t[m.end():start]
    out = head + f'<g transform="translate({h},0) rotate(90)">' + t[start:end] + "</g></svg>"
    return "data:image/svg+xml;base64," + base64.b64encode(out.encode("utf-8")).decode()


def block_svg():
    W, H = 1000, 430
    box = []

    def b(x, y, w, h, t, sub="", fill="#eef4ff", stroke="#2b5fad"):
        s = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="1.6"/>'
        s += f'<text x="{x+w/2}" y="{y+h/2-(6 if sub else -5)}" text-anchor="middle" font-size="14" font-weight="600">{t}</text>'
        if sub:
            s += f'<text x="{x+w/2}" y="{y+h/2+13}" text-anchor="middle" font-size="11" fill="#444">{sub}</text>'
        box.append(s)

    def a(x1, y1, x2, y2, label="", dash=False):
        st = ' stroke-dasharray="6 4"' if dash else ""
        s = f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#333" stroke-width="1.6" marker-end="url(#ar)"{st}/>'
        if label:
            s += f'<text x="{(x1+x2)/2}" y="{(y1+y2)/2-6}" text-anchor="middle" font-size="10.5" fill="#a33">{label}</text>'
        box.append(s)
    # frames
    box.append('<rect x="10" y="20" width="300" height="250" rx="10" fill="none" stroke="#7a7" stroke-dasharray="5 4"/>'
               '<text x="20" y="38" font-size="13" fill="#363" font-weight="700">MOD1 Power / MCU / Clock</text>')
    box.append('<rect x="330" y="20" width="560" height="250" rx="10" fill="none" stroke="#7a7" stroke-dasharray="5 4"/>'
               '<text x="340" y="38" font-size="13" fill="#363" font-weight="700">MOD2 RF chain</text>')
    box.append('<rect x="560" y="300" width="230" height="110" rx="10" fill="none" stroke="#7a7" stroke-dasharray="5 4"/>'
               '<text x="570" y="318" font-size="13" fill="#363" font-weight="700">MOD3 Output LPF</text>')
    b(25, 55, 120, 50, "19 V IN", "PPTC + 1N5819")
    b(165, 55, 130, 50, "7815/7812/7805", "+ L78L33 3.3 V")
    b(25, 135, 120, 55, "Raspberry Pi Pico", "Morse + 5 ms ramp")
    b(165, 135, 130, 55, "Si5351A", "25 MHz → 146.85 MHz")
    b(25, 210, 120, 45, "KEY / ARM / LED", "")
    b(345, 135, 95, 55, "BPF 3-pole", "C0G + air coils")
    b(455, 135, 105, 55, "Diode switch", "1N4148 series-shunt")
    b(575, 135, 95, 55, "Q1 2N5109", "buffer +12 dB")
    b(685, 135, 75, 55, "6 dB pad", "")
    b(775, 135, 105, 55, "Q2 2SC1970", "class A ≈+17 dBm")
    b(345, 215, 210, 40, "PWM 2×RC filters → 2N3904 sinks", "", "#fff6e6", "#b67a00")
    b(805, 315, 90, 45, "ATT 30 dB", "2 W (off-board)", "#fdeaea", "#a33")
    b(580, 345, 190, 50, "9-pole Butterworth", "fc 170 MHz, C0G + air coils")
    b(860, 380, 120, 40, "½λ dipole", "≈ −14 dBm")
    a(145, 80, 165, 80)
    a(230, 105, 230, 135, "3.3 V")
    a(145, 160, 165, 160, "I²C")
    a(295, 160, 345, 160, "CLK0 coax")
    a(440, 162, 455, 162)
    a(560, 162, 575, 162)
    a(670, 162, 685, 162)
    a(760, 162, 775, 162)
    a(85, 190, 85, 210)
    a(145, 232, 345, 232, "CTL_ON/OFF (PWM)")
    a(500, 215, 500, 190)
    a(295, 70, 330, 70, "+15/+12 V")
    a(880, 175, 850, 315, "+17 dBm")
    a(805, 340, 770, 365, "≈ −13 dBm")
    a(770, 380, 860, 395)
    defs = ('<defs><marker id="ar" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto">'
            '<path d="M0,0 L10,4 L0,8 z" fill="#333"/></marker></defs>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="Tahoma, sans-serif">'
            + defs + "".join(box) + "</svg>")


def table(rows, head):
    h = "<tr>" + "".join(f"<th>{html.escape(str(x))}</th>" for x in head) + "</tr>"
    body = "".join("<tr>" + "".join(f"<td>{html.escape(str(x))}</td>" for x in r) + "</tr>" for r in rows)
    return f"<table>{h}{body}</table>"


def gather():
    v = {}
    for p in MODS + ["system_full", "system_interconnect"]:
        v[p] = {"sch": json.loads((ROOT / p / "check_schematic.json").read_text())}
        if p in MODS:
            d = json.loads((ROOT / p / "drc.json").read_text(encoding="utf-8"))
            v[p]["drc"] = {"errors": sum(1 for x in d["violations"] if x["severity"] == "error"),
                           "warnings": sum(1 for x in d["violations"] if x["severity"] == "warning"),
                           "unconnected": len(d["unconnected_items"]), "parity": len(d["schematic_parity"])}
            r = json.loads((ROOT / p / "routes.json").read_text())
            import pcb_angles
            v[p]["angles"] = len(pcb_angles.check([(n, [tuple(q) for q in pts], w) for n, pts, w in r["tracks"]]))
            g = json.loads((ROOT / p / "geom.json").read_text())
            v[p]["vias"] = g["vias"]
            v[p]["drills"] = len(g["drills"])
    v["fab"] = json.loads((OUT / "fab_check.json").read_text())
    v["bom"] = json.loads((OUT / "bom_parity.json").read_text(encoding="utf-8"))
    return v


CSS = """
body{font-family:Tahoma,'Leelawadee UI',sans-serif;font-size:10.5pt;line-height:1.45;margin:18mm 14mm;color:#191919}
h1{font-size:19pt;margin:0 0 4px} h2{font-size:14pt;border-bottom:2px solid #1f4d2b;padding-bottom:2px;margin-top:22px;
page-break-after:avoid} h3{font-size:11.5pt;margin:14px 0 4px;page-break-after:avoid}
table{border-collapse:collapse;width:100%;margin:6px 0;font-size:9pt;page-break-inside:auto}
th,td{border:1px solid #bbb;padding:2px 5px;vertical-align:top} th{background:#1f4d2b;color:#fff}
tr{page-break-inside:avoid} .pass{color:#0a7a2a;font-weight:700} .warn{color:#b06000;font-weight:700}
.box{border:1px solid #c9a;background:#fff8f0;padding:6px 10px;margin:8px 0}
figure{margin:8px 0;page-break-inside:avoid} figcaption{font-size:9pt;color:#555}
img{max-width:100%}
@page{size:A4;margin:12mm}
.land{break-before:page} .land h2{margin-top:0}
.rot img{width:100%;max-height:250mm;object-fit:contain}
"""


def main():
    f = json.loads((ROOT / "sim" / "filters.json").read_text())
    rf = json.loads((ROOT / "sim" / "rf_chain.json").read_text())
    v = gather()
    plots = ROOT / "sim" / "plots"
    H = []
    H.append(f"<h1>CW RF Transmitter 146.850 MHz — DIY 1-Layer rev 0.1</h1>")
    H.append("<p>KMUTNB CubeSat RF Downlink Prototype (educational) · 21 Dec 2026 · ฐานเอกสาร CW-RF-EDB-001 Rev A + "
             "CW Modulation Systems.docx · สถานะ: <b>PROPOSED / SIMULATED</b> — ยังไม่ได้วัดจริงบนบอร์ด</p>")
    H.append('<div class="box"><b>สรุปสั้น:</b> Si5351A สร้างพาหะ 146.850 MHz → BPF 3 ขั้น → สวิตช์ไดโอด series-shunt '
             '(เคาะ Morse ด้วย PWM + LUT ให้ขอบ RF ≈5 ms) → Q1 2N5109 → pad 6 dB → Q2 2SC1970 คลาส A ≈+17 dBm → '
             'attenuator 30 dB/2 W → LPF Butterworth 9 ขั้น → สายอากาศ ≈ −14 dBm (≤ +10 dBm ตาม R-06). '
             'แยก 3 บอร์ดหน้าเดียว (B.Cu) กัดพร้อมกันบน FR-4 15×20 cm.</div>')
    H.append("<h2>1. สเปกและข้อกำหนด (Section 0)</h2>")
    H.append(table([
        ["ความถี่พาหะ", "146.850 MHz ±1 kHz (R-02)", "PLLA 881.1 MHz (a=35 b=61 c=250) ÷ 6 — คำนวณ; ต้องชดเชย ppm ของคริสตัลในเฟิร์มแวร์"],
        ["Morse", "DE INSTED HELLO K, 20 WPM, ขอบ ≈5 ms", f"จำลอง: ขอบ 10–90 % = {rf['envelope']['rise_10_90_ms']} ms, OBW99 ≈ {rf['envelope']['OBW99_Hz']:.0f} Hz (≤5 kHz)"],
        ["กำลังที่สายอากาศ", "≤ +10 dBm (R-06)", f"จำลอง ≈ {rf['chain']['antenna_port_dBm']:.1f} dBm (PA {rf['chain']['PA_out_dBm']:.1f} dBm − 30 dB − LPF)"],
        ["ฮาร์มอนิก", "≤ −40 dBc (R-08)", f"จำลอง H2 {rf['chain']['harmonics'][1]['at_antenna_dBc']} dBc, H3 {rf['chain']['harmonics'][2]['at_antenna_dBc']} dBc (LPF จำกัด 70 dB)"],
        ["ไฟเลี้ยง", "19 V adapter / bench 19–24 V", f"I(+12 V) ≈ {rf['chain']['I_12V_mA']} mA, I(+15 V) ≈ {rf['chain']['I_15V_mA']} mA (RF ส่วน) + Pico/Si5351 ≈ 60 mA"],
        ["ชิ้นส่วน", "100 % THT ยกเว้น SMA edge-launch + Si5351A MSOP-10 บน B.Cu", "ตามที่ผู้ใช้เลือก 21 ธ.ค. 2026"],
    ], ["หัวข้อ", "เป้าหมาย", "ผล/หมายเหตุ"]))
    H.append("<h2>2. บล็อกไดอะแกรมระบบ</h2>")
    H.append(f"<figure>{block_svg()}<figcaption>รูปที่ 1 บล็อกไดอะแกรมทั้งระบบ (เส้นประ = สายระหว่างบอร์ด)</figcaption></figure>")
    H.append("<h2>3. ผลจำลอง SPICE (ngspice-47) พร้อมพาราซิติก THT</h2>")
    H.append("<p>พาราซิติกที่ใส่: ขา C เซรามิก 3.0 nH (shunt) / 2.5 nH (series), ESR 0.15 Ω, ขดลวดอากาศ Q = 150 + C ระหว่างรอบ 0.3 pF, "
             "RFC 0.47 µH SRF 450 MHz Q 30, ขาตัวต้านทาน 4 nH, ขา TO-39 3 nH, ขา TO-220 4–5 nH. "
             "โมเดลทรานซิสเตอร์ 2N5109/2SC1970 เป็น <b>surrogate Gummel-Poon</b> ที่ฟิตจากค่าหลักใน datasheet ไม่ใช่โมเดลผู้ผลิต.</p>")
    bp = f["bpf"]
    H.append("<h3>3.1 BPF 3 ขั้น (top-C coupled, FBW 5 %)</h3>")
    H.append(table([["C coupling ปลาย (Ca/Cb)", f"{bp['Ca_Cb_pF']} pF"], ["C เรโซเนเตอร์", f"{bp['C1_C3_pF']} / {bp['C2_pF']} pF"],
                    ["C coupling ระหว่างเรโซเนเตอร์", f"{bp['Ck_pF']} pF"],
                    ["L1/L3, L2", f"{bp['L1_L3_nH']:.1f} nH (~{bp['turns_L1']} รอบ), {bp['L2_nH']:.1f} nH (~{bp['turns_L2']} รอบ)"],
                    ["IL / RL @146.85", f"{bp['IL_f0_dB']:.2f} dB / {bp['RL_f0_dB']:.1f} dB"],
                    ["BW −3 dB", f"{bp['BW3_MHz']:.1f} MHz ({bp['f_lo3_MHz']:.1f}–{bp['f_hi3_MHz']:.1f})"],
                    ["ลดทอน 2f0", f"{bp['rej_2f0_dB']:.0f} dB"]], ["พารามิเตอร์", "ค่า"]))
    H.append("<p>หมายเหตุ: RevA ใช้ C 12 pF/L 97.9 nH ซึ่งต้องใช้ C coupling 0.55 pF (หาซื้อไม่ได้) จึงเปลี่ยนเป็น C 33 pF + L ≈26–29 nH ที่ FBW เท่าเดิม และใช้ค่า E12 ที่ ES ขาย</p>")
    H.append(f"<figure>{img(plots/'bpf.png','BPF')}<figcaption>รูปที่ 2 S21/S11 ของ BPF</figcaption></figure>")
    H.append("<h3>3.2 LPF Butterworth 9 ขั้น fc 170 MHz</h3>")
    H.append(table([[e["kind"], e["ideal"], e["chosen"], e["effective_at_f0"], e["unit"], e["turns"] or "—"]
                    for e in f["lpf"]["elements"]], ["ชนิด", "ค่าอุดมคติ", "ค่าที่ใช้", "ค่าประสิทธิผล@f0", "หน่วย", "รอบ (Wheeler)"]))
    H.append(table([[h["n"], h["f_MHz"], h["ideal_dB"], h["real_dB"]] for h in f["lpf"]["harmonics"]],
                   ["ฮาร์มอนิก", "MHz", "ลดทอนอุดมคติ dB", "ลดทอนจำลอง (มีพาราซิติก) dB"]))
    H.append("<p>ค่าลดทอน > 100 dB ในการจำลองเกิดจากเรโซแนนซ์ของขา C — บนบอร์ดจริงการคัปปลิงจะจำกัดไว้ราว 60–80 dB "
             "จึงใช้เพดาน 70 dB ในงบฮาร์มอนิก; ต้องวัด S21 ด้วย NanoVNA ถึง 1.47 GHz</p>")
    H.append(f"<figure>{img(plots/'lpf.png','LPF')}<figcaption>รูปที่ 3 S21 ของ LPF ถึงฮาร์มอนิกที่ 10</figcaption></figure>")
    sw = rf["pin_switch"]
    H.append("<h3>3.3 สวิตช์ไดโอด series-shunt (1N4148 แทน MA4P203-54)</h3>")
    H.append(table([["V_MID (ซีเนอร์)", f"{sw['ON']['V_mid']:.2f} V"], ["กระแสไดโอดที่นำ", f"{sw['ON']['Ic_Q203_mA']:.1f} mA"],
                    ["IL (ON)", f"{sw['IL_ON_dB']:.2f} dB"], ["RL (ON)", f"{sw['RL_ON_dB']:.1f} dB"],
                    ["Isolation (OFF)", f"{sw['ISO_OFF_dB']:.1f} dB"]], ["พารามิเตอร์", "ค่า"]))
    H.append(f"<figure>{img(plots/'pin_switch.png','switch')}<figcaption>รูปที่ 4 S21 ของสวิตช์ ON/OFF</figcaption></figure>")
    H.append("<h3>3.4 ภาคขยาย Q1 / Q2</h3>")
    H.append(table([["Q1 2N5109 Ie", f"{rf['q1_op']['Ie_mA']:.1f} mA", f"V(R212) = {rf['q1_op']['v(q1e)']:.3f} V"],
                    ["Q1 + pad gain", f"{rf['q1_stage']['S21_dB_f0']:.1f} dB", f"K ≥ {rf['q1_stage']['K_min_10M_1G6']:.1f}"],
                    ["Q2 2SC1970 Ie (RV201 กลาง)", f"{rf['q2_op']['Ie_mA']:.1f} mA", "ปรับ 8.5–44.6 mA ด้วย RV201"],
                    ["Q2 stage gain", f"{rf['q2_stage']['S21_dB_f0']:.1f} dB", f"K ≥ {rf['q2_stage']['K_min_10M_1G6']:.2f}, µ ≥ {rf['q2_stage']['mu_min']:.2f}"],
                    ["Q2 input match", f"C220 {rf['q2_input_match']['C216_pF']} pF, L207 {rf['q2_input_match']['L207_nH']:.0f} nH", f"RL {rf['q2_input_match']['RL_dB']:.1f} dB"],
                    ["Q2 output match", f"C232 {rf['q2_output_match']['C225_pF']} pF, L210 {rf['q2_output_match']['L210_nH']:.0f} nH", ""],
                    ["PA out (large signal)", f"{rf['chain']['PA_out_dBm']:.1f} dBm", f"switch in {rf['chain']['switch_in_dBm']} dBm"]],
                   ["รายการ", "ค่า", "หมายเหตุ"]))
    H.append(f"<figure>{img(plots/'stability.png','K')}<figcaption>รูปที่ 5 Rollett K ของ Q1 และ Q2 (10 MHz–1.6 GHz)</figcaption></figure>")
    H.append(f"<figure>{img(plots/'pa_output.png','PA')}<figcaption>รูปที่ 6 รูปคลื่นขาออก PA ที่ 50 Ω</figcaption></figure>")
    H.append(table([[h["n"], h["PA_out_dBc"], h["LPF_rej_dB_used"], h["at_antenna_dBc"]] for h in rf["chain"]["harmonics"]],
                   ["n", "ที่ PA (dBc)", "LPF ที่ใช้ (dB)", "ที่สายอากาศ (dBc)"]))
    H.append("<h3>3.5 Envelope และสเปกตรัม CW</h3>")
    H.append(f"<figure>{img(plots/'envelope.png','env')}<figcaption>รูปที่ 7 envelope RF ตัวอักษร D-E</figcaption></figure>")
    H.append(f"<figure>{img(plots/'spectrum.png','spec')}<figcaption>รูปที่ 8 สเปกตรัมรอบพาหะ</figcaption></figure>")

    first = True
    for p, cap in [("system_full", "แผนผังวงจรทั้งระบบ (MOD1+MOD2+MOD3+สายเชื่อม)"),
                   ("system_interconnect", "แผนผังการเชื่อมต่อระดับบล็อก"),
                   ("mod1_power_mcu_clock", "MOD1 Power/MCU/Clock"), ("mod2_rf_chain", "MOD2 RF chain"),
                   ("mod3_lpf", "MOD3 LPF")]:
        hd = '<h2>4. Schematic (เวกเตอร์) — ต่อสายครบทุกแผ่น</h2>' if first else ''
        first = False
        H.append(f'<section class="land">{hd}<figcaption>{cap} (หมุนหน้ากระดาษอ่านแนวนอน) — ERC '
                 f'{v[p]["sch"]["erc_errors"]} error / {v[p]["sch"]["erc_warnings"]} warning, netlist ตรงตามที่ออกแบบ</figcaption>'
                 f'<div class="rot"><img alt="{p}" src="{rotated_svg(ROOT/p/f"{p}_schematic.svg")}"></div></section>')
    H.append('<h2 style="break-before:page">5. PCB หน้าเดียว (B.Cu) — ภาพ preview</h2>')
    for p in MODS:
        H.append(f"<figure>{img(ROOT/p/f'{p}_preview.png', p)}<figcaption>{p}: มองจากด้านอุปกรณ์ (ทองแดง B.Cu สีส้ม, silkscreen สีขาว)</figcaption></figure>")
    H.append("<h2>6. ผลการตรวจสอบ (Zero-Error Gate)</h2>")
    rows = []
    for p in MODS:
        d = v[p]["drc"]
        rows.append([p, f"{v[p]['sch']['erc_errors']}/{v[p]['sch']['erc_warnings']}", d["errors"], d["warnings"],
                     d["unconnected"], d["parity"], v["fab"][p]["F.Cu_flashes"] + v["fab"][p]["F.Cu_draws"],
                     v[p]["vias"], v[p]["angles"]])
    H.append(table(rows, ["บอร์ด", "ERC err/warn", "DRC errors", "DRC warnings", "unconnected", "parity",
                          "F.Cu items (Gerber)", "vias", "มุมผิด/acid trap"]))
    for p in ("system_full", "system_interconnect"):
        H.append(f"<p>{p}: ERC {v[p]['sch']['erc_errors']} error / {v[p]['sch']['erc_warnings']} warning, "
                 f"{v[p]['sch']['components']} สัญลักษณ์, {v[p]['sch']['nets']} net</p>")
    bp_ = v["bom"]
    H.append(f"<p>BOM ↔ netlist: ref ใน netlist {bp_['netlist_refs']} ตัว = BOM {bp_['bom_refs']} ตัว + ไม่ต้องซื้อ "
             f"{len(bp_['excluded_non_purchased'])} ตัว (รูน็อต/test point) → ขาด {len(bp_['missing_in_bom'])}, เกิน {len(bp_['extra_in_bom'])}</p>")
    H.append("<p>Wire jumper: 0 — การข้ามลายใช้ตัวต้านทาน/RFC/ไดโอดเป็นสะพาน (R201, R203, R204, R210, R213, R218, L204, R102)</p>")

    H.append("<h2>7. คู่มือกัด เจาะ บัดกรี และทดสอบทีละบล็อก</h2>")
    H.append("""<ol>
<li><b>พิมพ์</b> DIY_Etch_1to1_A4.pdf หน้า 1 (toner) หรือ 2 (UV) ที่ 100 % แล้ววัดไม้บรรทัด 100.0 mm ก่อนใช้</li>
<li><b>กัด</b> แผ่นเดียว 15×20 cm แล้วตัดตามเส้นบาง (เผื่อเลื่อย 4 mm) ตะไบขอบ SMA ให้เรียบตรงขอบ</li>
<li><b>เจาะ</b> ตามตารางหน้า 3: 0.85/0.9/1.0/1.1/1.3/3.2 mm (Si5351A และ SMA ไม่เจาะ)</li>
<li><b>บัดกรีด้านทองแดงก่อน</b>: Si5351A MSOP-10 (ฟลักซ์ + ลากหัวแร้ง ตรวจด้วยแว่นขยาย), SMA edge-launch 5 ตัว</li>
<li><b>MOD1</b>: ต่อ 19 V ผ่าน bench supply จำกัด 0.4 A ไม่มี Pico/Si5351 → วัด +15/+12/+5/+3.3 V → ใส่ Pico, อัปโหลด cw_beacon_pico.py
    → เสียบ ARM → วัด CLK0 ด้วย frequency counter/RTL-SDR แล้วตั้ง PPM ในเฟิร์มแวร์ (เป้า ±1 kHz)</li>
<li><b>MOD3</b>: พันขด L301–L305 ตามป้าย (L1/L5 1.4 รอบ, L2/L4 3.6 รอบ, L3 4.3 รอบ) วัด S21/S11 ด้วย NanoVNA 50–1500 MHz
    ปรับระยะรอบให้ IL ≤1 dB ที่ 146.85 และ ≥40 dB ที่ 293.7 MHz</li>
<li><b>MOD2 BPF</b>: วัด S21 จาก J201 → ขา C207 (ปลด D201) จูน L201–L203 ให้ศูนย์กลาง 146.85 MHz</li>
<li><b>MOD2 DC</b>: ใส่ J204 จาก MOD1 (จำกัดกระแส) ไม่ใส่ Q2 → วัด V_MID ≈6.2 V, V(R212) ≈0.36 V (Ie ≈44 mA)
    → ใส่ Q2 + ฮีทซิงก์ฉนวน, หมุน RV201 ต่ำสุดก่อน แล้วตั้ง V(R222) = 0.20 V (Ie 20 mA)</li>
<li><b>RF</b>: J202 → attenuator 30 dB → MOD3 → dummy load / analyser (ผ่าน attenuator เพิ่ม) เท่านั้น
    ตรวจด้วย oscilloscope + diode detector ว่าขอบ envelope ≈5 ms และไม่มีการสั่นตอน key-up</li>
<li><b>สายอากาศ</b>: dipole 2×49 cm ตัดแต่งด้วย NanoVNA ให้ SWR ≤2 ที่ 146.85 MHz; ส่งจริงเฉพาะภายใต้ใบอนุญาตสถานี INSTED</li>
</ol>""")
    coils = [["L201/L203", f"{bp['L1_L3_nH']:.1f}", bp["turns_L1"], "BPF แกนตั้ง (ตั้งฉาก L202)"],
             ["L202", f"{bp['L2_nH']:.1f}", bp["turns_L2"], "BPF แกนนอน"],
             ["L207", f"{rf['q2_input_match']['L207_nH']:.0f}", D.wheeler_turns(rf['q2_input_match']['L207_nH'] * 1e-9)[0], "Q2 input"],
             ["L210", f"{rf['q2_output_match']['L210_nH']:.0f}", D.wheeler_turns(rf['q2_output_match']['L210_nH'] * 1e-9)[0], "Q2 output"]]
    coils += [[f"L30{i+1}", e["chosen"], e["turns"], "LPF (สลับแนวตั้งฉาก)"] for i, e in
              enumerate([e for e in f["lpf"]["elements"] if e["kind"] == "L"])]
    H.append("<h3>ตารางพันขดลวดอากาศ (ลวด 0.5 mm, แกน 5 mm, pitch 0.8 mm — ค่าเริ่มต้น ต้องวัดจริง)</h3>")
    H.append(table(coils, ["ขด", "nH", "รอบ (Wheeler)", "ตำแหน่ง"]))
    H.append("<h2>8. BOM และการจัดซื้อ</h2>")
    H.append("<p>รายละเอียดเต็ม + ลิงก์ค้นหา + สูตรอยู่ใน BOM_CW_TX_DIY.xlsx (Shopee_TH_Cart, BOM_Purchasing, Assembly_Checklist, Shop_Summary). "
             "ชิ้นที่หาซื้อไม่ได้และถูกแทน (ผู้ใช้ยืนยัน 21 ธ.ค. 2026): MRF4427 → 2SC1970, MA4P203-54 → 1N4148, "
             "LD1117V33 TO-220 → L78L33 TO-92, Si5351A บนบอร์ดแปลง → บัดกรีตรงบน B.Cu</p>")
    with open(OUT / "BOM.csv", encoding="utf-8-sig") as fh:
        rows = list(csv.reader(fh))
    H.append(table(rows[1:], rows[0]))
    H.append("<h2>9. ข้อจำกัดและงานที่ยังต้องทำ</h2><ul>"
             "<li>ผลทั้งหมดเป็น SIMULATED ด้วยโมเดลทรานซิสเตอร์ทดแทน — ต้องวัดจริง (G1–G10 ใน RevA)</li>"
             "<li>ความถี่ขึ้นกับคริสตัล ±10 ppm (≈1.5 kHz) → ต้องสอบเทียบ PPM ในเฟิร์มแวร์และตรวจหลังอุ่นเครื่อง</li>"
             "<li>Isolation ของสวิตช์ 1N4148 ≈35 dB (ต่ำกว่า PIN) — carrier ขณะ key-up ≈ −49 dBm ที่สายอากาศ</li>"
             "<li>ขา 2SC1970 อ้างจาก datasheet INCHANGE/isc — ตรวจของจริงก่อนบัดกรี</li>"
             "<li>Shopee ตรวจไม่ได้ (ต้องล็อกอิน) ใช้ ES/Lazada/RS แทน ราคาเป็นค่าประมาณ</li>"
             "<li>Pico ขาที่ไม่ใช้ไม่มีแพดทองแดง (รูเปล่า) เพื่อให้ F.Cu ว่าง — Pico ยึดด้วยขาที่ใช้ 15 ขา</li></ul>")
    doc = f"<!DOCTYPE html><html lang='th'><head><meta charset='utf-8'><title>CW TX DIY 1L report</title><style>{CSS}</style></head><body>{''.join(H)}</body></html>"
    (OUT / "report.html").write_text(doc, encoding="utf-8")
    (OUT / "system_block_diagram.svg").write_text(block_svg(), encoding="utf-8")
    pdf = OUT / "report.pdf"
    prof = Path(__import__("tempfile").gettempdir()) / "cwdiy_edge_profile"
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={prof}",
                    "--virtual-time-budget=20000", f"--print-to-pdf={pdf}", (OUT / "report.html").as_uri()],
                   timeout=300, capture_output=True)
    print(pdf, pdf.exists())


if __name__ == "__main__":
    main()
