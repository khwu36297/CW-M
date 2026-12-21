# Section 0 — ข้อมูลโปรเจกต์ (กรอกตาม DIY_1L_PCB_PROMPT_TEMPLATE)

อ้างอิง: `CW_RF_Engineering_Design_Baseline_RevA.md` (CW-RF-EDB-001 Rev A, 21 Dec 2026) และ `CW Modulation Systems.docx`
(ใช้ C แบบ Through-Hole ค่ามาตรฐานที่ ES ขาย, ใช้ L แบบขดลวดอากาศพันมือ, ทำบน PCB ที่มี ground plane, ต้องมีตัวสร้าง Radio Carrier และสร้าง Morse ด้วยสวิตช์หรือด้วยโค้ด)

- **ชื่อโปรเจกต์ / เวอร์ชัน:** CW RF Transmitter 146.850 MHz (CubeSat RF Downlink Prototype), DIY 1-Layer rev 0.1
- **โฟลเดอร์ทำงาน:** `./diy_1L_rev01/` (ไม่แตะงาน ADF4351 เดิมใน `hardware/cw_tx/`)
- **เป้าหมายทางไฟฟ้า:**
  - แหล่งจ่ายไฟ: DC 19 V (Adapter โน้ตบุ๊ก 19 V หรือ Bench supply 19–24 V, จำกัดกระแส 0.4 A ตอนทดสอบครั้งแรก)
  - Carrier 146.850 MHz ±1 kHz จาก Si5351A + XTAL 25 MHz (PLLA 881.1 MHz ÷ 6), CW 20 WPM, ข้อความ `DE INSTED HELLO K`, ขอบขึ้น/ลง ≈5 ms (raised-cosine)
  - กำลังที่ขั้วสายอากาศ ≤ +10 dBm (ตั้งใจ ≈ −8 dBm ด้วย pad 30 dB ภายนอก), Harmonics ≤ −40 dBc, OBW99 ≤ 5 kHz
  - ความปลอดภัย: PPTC 0.5 A + Schottky กันต่อกลับขั้ว, jumper `ARM` ต้องเสียบก่อนส่ง, LED แสดง TX, pad 30 dB ≥2 W ต้องต่อเสมอในการทดสอบ PA ครั้งแรก, ตรวจ Rollett K > 1 ของภาค RF (SIMULATED ด้วยโมเดลทดแทน)
- **โครงสร้างโมดูล (3 โมดูลอิสระ ทดสอบแยกบล็อกได้):**
  - MOD1 Power + MCU + Clock: ขั้วไฟ 19 V, 7815/7812/7805/LD1117-3.3, Raspberry Pi Pico, Si5351A (บนบอร์ดแปลง MSOP-10→DIP-10), XTAL 25 MHz, ปุ่มเคาะ Morse มือ, CLK0 ออก SMA
  - MOD2 RF Chain: BPF 3-pole → สวิตช์ PIN diode series–shunt (MA4P203-54) + ไดรเวอร์ 2N3904 → Q1 2N5109 buffer → pad 6 dB → Q2 MRF4427 (บนบอร์ดแปลง SO-8→DIP-8, เปลี่ยนตัวได้) → SMA
  - (ภายนอก) ATT1 30 dB / ≥2 W coaxial attenuator SMA
  - MOD3 Output LPF 9-pole Butterworth fc 170 MHz → SMA ไปสายอากาศ dipole ½λ
  - แผ่น FR-4 หน้าเดียว 15 × 20 cm กัดพร้อมกันทั้ง 3 โมดูล (ระยะเผื่อเลื่อย 5 mm)
- **อุปกรณ์และแหล่งซื้อ:**
  - 100% THT เสียบด้านบน บัดกรีด้านล่าง (ยกเว้น Edge-Launch SMA บน `B.Cu`). IC SMD (Si5351A, MRF4427) ใช้บอร์ดแปลงเป็น DIP เสียบ socket
  - แหล่งซื้อหลัก: es.co.th + Shopee ไทย
  - คอนเนคเตอร์ชิดขอบ: USB ของ Pico ชิดขอบ, Terminal block หันช่องเสียบออก, SMA edge-launch 1.6 mm ซ้าย/ขวาอยู่แนวเดียวกัน, header ควบคุมชิดขอบ

## การตัดสินใจที่ต้องรู้ (Design decisions in this rev)

| # | การตัดสินใจ | เหตุผล |
|---|---|---|
| D1 | ใช้สถาปัตยกรรม RevA (Si5351A) ไม่ใช่ ADF4351 ของงานเดิม | ผู้ใช้ส่งเอกสาร RevA มาเป็นฐานของงานนี้ |
| D2 | Si5351A / MRF4427 ติดบนบอร์ดแปลง DIP + socket | กฎ 100% THT และ RevA ขอให้ Q2 เป็น footprint ที่ "เปลี่ยนได้" |
| D3 | BPF ใช้ C เรโซเนเตอร์ 39 pF (ไม่ใช่ 12 pF ของ RevA) | ค่า 12 pF ทำให้ C coupling = 0.55 pF ซึ่งหาซื้อ/คุม stray ไม่ได้; 39 pF ให้ coupling 2.2 pF (ค่า E12) ที่ FBW 5 % เท่าเดิม |
| D4 | LPF ใช้ 18/33/33/18 pF (E12) แทน 18.72/35.19 pF | ความเหนี่ยวนำขา C (~3 nH) ทำให้ C ประสิทธิผลที่ 147 MHz ≈ 18.9/36.0 pF ใกล้ค่าอุดมคติ (ดูผล SPICE) |
| D5 | ATT1 30 dB เป็น coaxial attenuator ภายนอก | ต้องรับ ~1 W ที่ VHF; ตัวต้านทาน THT 2 W มี L/C พาราซิติกสูง |
| D6 | Q2 bias = Class A ปรับด้วย trimmer, ตั้งเริ่ม 20 mA สูงสุด 50 mA | การ ramp 5 ms ก่อน PA ต้องการ PA ที่เป็นเชิงเส้น; ค่าทั้งหมดยังเป็น PROPOSED จน bench วัด |
| D7 | (21 ธ.ค. 2026, ผู้ใช้ยืนยัน) MRF4427 → 2SC1970 TO-220, MA4P203-54 → 1N4148, LD1117V33 → L78L33 TO-92, Si5351A บัดกรีตรงบน B.Cu | ชิ้นเดิมหาซื้อไม่ได้ใน ES/Lazada (ดู SOURCING_CHECK_2026-12-21.md) |
| D8 | ขา Pico ที่ไม่ใช้เป็นรูเจาะเปล่า (ไม่มีแพด) | ให้ F.Cu ว่าง 100 % และไม่มีแพดลอย |
