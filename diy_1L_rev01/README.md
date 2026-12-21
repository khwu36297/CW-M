# CW RF Transmitter 146.850 MHz — DIY 1-Layer rev 0.1

ชุดออกแบบตาม `DIY_1L_PCB_PROMPT_TEMPLATE.md` โดยใช้สถาปัตยกรรม `CW_RF_Engineering_Design_Baseline_RevA.md`
และข้อกำหนดจาก `CW Modulation Systems.docx` (C แบบ THT ค่ามาตรฐาน, L ขดลวดอากาศพันมือ, PCB มี ground plane,
สร้าง Morse ด้วยสวิตช์หรือโค้ด) — **สถานะ PROPOSED / SIMULATED ยังไม่ได้วัดจริงบนบอร์ด**

## ระบบ
`Pico (Morse 20 WPM, PWM ramp 5 ms) → Si5351A 146.850 MHz → BPF 3 ขั้น → สวิตช์ไดโอด 1N4148 series-shunt →
Q1 2N5109 → pad 6 dB → Q2 2SC1970 คลาส A (≈+17 dBm) → attenuator 30 dB/2 W → LPF Butterworth 9 ขั้น → dipole (≈ −14 dBm)`

| โมดูล | ขนาด | เนื้อหา |
|---|---|---|
| MOD1 `mod1_power_mcu_clock/` | 100 × 70 mm | 19 V → 7815/7812/7805 + L78L33, Raspberry Pi Pico, Si5351A (MSOP-10 บน B.Cu), XTAL 25 MHz, ปุ่มเคาะ Morse, jumper ARM |
| MOD2 `mod2_rf_chain/` | 192 × 76 mm | BPF, สวิตช์ไดโอด + ไดรเวอร์ 2N3904, Q1 2N5109, pad, Q2 2SC1970 |
| MOD3 `mod3_lpf/` | 83 × 40 mm | LPF 9 ขั้น fc 170 MHz |
| `system_full/` | แผ่น A1 | schematic ทั้งระบบ 3 บอร์ด + สายเชื่อม (เส้นประส้ม) |
| `system_interconnect/` | A3 | แผนผังการต่อระดับบล็อก |

ทั้ง 3 บอร์ดจัดลงแผ่น FR-4 หน้าเดียว 15 × 20 cm (กรอบรวม 192 × 150 mm, เผื่อเลื่อย 4 mm)

## ไฟล์ส่งมอบ
| ไฟล์ | |
|---|---|
| `outputs/DIY_Etch_1to1_A4.pdf` | 3 หน้า 1:1 + ไม้บรรทัด 100.0 mm: toner transfer / UV film (mirror) / placement guide + ตารางดอกสว่าน |
| `outputs/schematics_all.pdf` | schematic ทุกแผ่น (ระบบรวม + 3 โมดูล) |
| `outputs/report.html`, `outputs/report.pdf` | รายงานวิศวกรรม offline (บล็อกไดอะแกรม, SPICE, schematic เวกเตอร์, PCB, คู่มือกัด/เจาะ/บัดกรี/ทดสอบ, BOM) |
| `outputs/BOM_CW_TX_DIY.xlsx`, `outputs/BOM.csv` | 4 ชีต: Shopee_TH_Cart, BOM_Purchasing, Assembly_Checklist, Shop_Summary (มีสูตร) |
| `outputs/system_block_diagram.svg` | บล็อกไดอะแกรม |
| `mod*/…kicad_sch/.kicad_pcb/.net`, `*_schematic.pdf/.svg`, `*_preview.png`, `*_gerbers_1L.zip` | ต่อโมดูล (Gerber: B.Cu, F.SilkS, Edge.Cuts, B.Mask, Excellon) |
| `firmware/cw_beacon_pico.py` | เฟิร์มแวร์ MicroPython (Si5351A + Morse + LUT ramp + ARM/KEY) |
| `sim/` | ผลจำลอง ngspice (`filters.json`, `rf_chain.json`, กราฟ, netlist `.cir`) |
| `SOURCING_CHECK_2026-12-21.md` | ผลตรวจหาซื้อ ES / Lazada / RS และชิ้นที่ถูกแทน |
| `PROJECT_SPEC.md` | Section 0 ของ template |

## ผลตรวจ (Zero-Error Gate) ล่าสุด
- ERC: 0 error / 0 warning ทุกแผ่น (MOD1–3, system_full, system_interconnect); netlist จาก KiCad ตรงกับที่ตั้งใจ 100 %
- DRC (`--schematic-parity`): MOD1/MOD2/MOD3 = 0 error, 0 warning, 0 unconnected, 0 parity
- F.Cu: 0 flash / 0 draw ใน Gerber, 0 via, 0 wire jumper, มุมลาย 0/45/90 ทั้งหมด ไม่มี acid trap
- BOM ↔ netlist: ขาด 0 / เกิน 0 (ไม่นับรูน็อต H* และ test point TP*)

## ชิ้นส่วนที่เปลี่ยนจาก RevA (ผู้ใช้ยืนยัน 21 ธ.ค. 2026)
MRF4427 → **2SC1970** TO-220 · MA4P203-54 → **1N4148** · LD1117V33 → **L78L33** TO-92 · Si5351A บัดกรีตรงบน B.Cu
· BPF ใช้ C 33 pF (แทน 12 pF) เพื่อให้ C coupling เป็น 2.2 pF ที่หาซื้อได้

## คำเตือนสำคัญ
1. ห้ามจ่ายไฟ MOD2 โดยไม่มีโหลด 50 Ω ที่ J202 (attenuator 30 dB + MOD3 + dummy load/สายอากาศ)
2. ห้ามต่อ J202/ANT เข้า spectrum analyser ตรง ๆ ต้องผ่าน attenuator
3. เปิดไฟครั้งแรกด้วย bench supply จำกัดกระแส 0.4 A; ตั้ง RV201 ต่ำสุดก่อนใส่ Q2 แล้วปรับ V(R222) = 0.20 V
4. 2SC1970 แท็บ = collector ต้องรองฉนวนกับฮีทซิงก์
5. ความถี่ขึ้นกับคริสตัล ±10 ppm → วัดแล้วตั้ง `PPM` ในเฟิร์มแวร์ (เป้า ±1 kHz)
6. ส่งออกอากาศเฉพาะภายใต้ใบอนุญาตและการดูแลของสถานี INSTED
7. ค่าทั้งหมดมาจากการจำลองด้วยโมเดลทรานซิสเตอร์ทดแทน ต้องวัดจริงตาม gate G1–G10 ของ RevA

## สร้างใหม่ทั้งหมด (PowerShell, จากโฟลเดอร์ `diy_1L_rev01/scripts`)
สคริปต์ตั้ง `APPDATA` / `KICAD_CONFIG_HOME` เป็นโฟลเดอร์ชั่วคราวเองก่อนเรียก kicad-cli (กฎ Windows KiCad 10)

```powershell
py sim_filters.py; py sim_rf_chain.py
```

```powershell
py sch_mod1.py; py sch_mod2.py; py sch_mod3.py; py sch_system.py; py -c "import build_sch, sch_system; build_sch.run_one(sch_system.build_full)"
```

```powershell
$k = "$env:LOCALAPPDATA\Programs\KiCad\10.0\bin\python.exe"; foreach ($f in 'pcb_mod1','pcb_mod2','pcb_mod3') { & $k "$f.py" }
```

```powershell
py check_pcb.py mod1_power_mcu_clock mod2_rf_chain mod3_lpf
```

```powershell
$k = "$env:LOCALAPPDATA\Programs\KiCad\10.0\bin\python.exe"; foreach ($p in 'mod1_power_mcu_clock','mod2_rf_chain','mod3_lpf') { & $k pcb_geom.py "..\$p\$p.kicad_pcb"; py render.py $p }
```

```powershell
py build_outputs.py; py etch_pdf.py; py bom.py; py gen_firmware.py; py report.py
```
