# รายงาน Phase B: ตรวจ schematic, ตรวจขา และปิด BOM (CW Transmitter 146.850 MHz)

วันที่ 2026-12-16, branch `wip/design-freeze`, ช่วง commit `6d6228a` → HEAD. ไม่ได้แตะ `master` (`e7b855e`). ไม่มีการออก Gerber, ผลิตบอร์ด หรือสั่งซื้อ
คำสั่งทั้งหมดที่ใช้ทำงานอยู่ใน `reports/work_order.md` (ข้อความที่ 1–14) ส่วน DR-008 ให้ทำงานต่อเนื่องถึง Design Freeze โดยรวบคำถามไว้ถามตอนจบแต่ละ phase

## 1. สิ่งที่ทำ (พร้อม path)

| งาน | ไฟล์หลัก |
|---|---|
| ตรวจสาย datasheet → symbol → footprint → net ของ 4 ชิ้นส่วน พร้อมภาพหลักฐานให้เจ้าของตรวจ | `hardware/cw_tx/review/make_pin_evidence.py`, `review/pin_evidence/*_chain.png`, `chain_check.md` |
| ตาราง pin แยกราย IC, spot-check 3 IC, แยกแถว COND | `reports/schematic_review_G6.md` §7.4–7.6, `hardware/cw_tx/pin_matrix.py` |
| แก้ footprint สวิตช์ S1 (S1-F1) พร้อม test แยกตามตำแหน่งสวิตช์ | `hardware/cw_tx/footprints.py`, `cw_tx.pretty/SS-23-832C.kicad_mod`, `test_schematic.py` |
| DR-005 Configuration A: ชิ้นส่วนสายแบตเป็น DNP | `netlist_spec.py` (`DR005_DNP`), `check_netlist.py` |
| ECR-010 เปิด pull-up ให้ขาที่ไม่ได้ใช้ (NANO-F1), ECR-011 RF safe-start | `firmware/cw_tx/cw_hal.cpp`, `cw_tx.ino`, `firmware/tests/test_firmware_pin_init.py`, `test_firmware_safe_start.py` |
| งบกระแส 5V0 ตอนเสียบ USB (NANO-N2) และกฎความปลอดภัย RF | `reports/usb_programming_state_budget.md`, `test/procedures/TP-0_power_bringup.md` |
| ขั้นตอนตรวจชิ้นส่วนรับเข้า | `test/procedures/TP-IN_incoming_inspection.md` |
| ประเมิน diode-OR (DR-007: เลื่อนไว้ก่อน) | `reports/backfeed_diode_or_evaluation.md` |
| ตรวจ 20 net สำคัญจาก netlist ที่ KiCad export (ไม่อิง spec ที่เขียนเอง) | `hardware/cw_tx/critical_nets.py`, `review/critical_nets.md` |
| WO-B6, B9–B17 | `reports/wo_phaseB_schematic_checks.md` |
| ปิด BOM TBD จากข้อมูล ES (ค้นแบบมีวันที่) และสร้าง BOM จาก schematic | `tools/es_lookup.py`, `bom/es_lookup_2026-12-16.json`, `tools/gen_bom.py`, `bom/bom_from_schematic.md` |
| ประเมิน G6 ภายใต้ Configuration A | `reports/G6_config_A_assessment.md` |
| Datasheet ใหม่ DS-18 ถึง DS-26 (AOS SOT-23, Arduino Nano schematic, ATmega328P, Vishay SS14/SS1P3L, Bourns MF-FSMF, Murata LQH44PN, Dinkle ED350V) | `research/datasheets/MANIFEST.md` |

## 2. ตารางผล

| รายการ | สถานะ | หลักฐาน |
|---|---|---|
| ตาราง pin 162 แถว | 80 PASS / 74 PASS WITH CONDITIONS / **8 BLOCKED (S1 เท่านั้น)** | `review/pin_matrix.md`; เจ้าของยืนยันภาพแล้ว (Message 12) |
| Critical nets 20 รายการ | **PASS 20/20** | `review/critical_nets.md` + negative test |
| WO-B6, B11, B17 | PASS | `wo_phaseB_schematic_checks.md` |
| WO-B9, B10 (Config A), B13, B14, B15, B16 | PASS WITH CONDITIONS | ไฟล์เดียวกัน |
| WO-B12 | NOT APPLICABLE (Config A) / BLOCKED (เส้นทางแบต) | DR-005, DR-007 |
| BOM ES-only | **PASS** (65 บรรทัด) | `bom/bom_from_schematic.md` |
| งบ USB (JP_5V1 ถอดออก / ลืมถอด) | PASS WITH CONDITIONS | ประมาณ 60 mA / ประมาณ 297 mA เทียบ PTC 0.41 A ที่ 40 °C (DS-24 p.2) |
| Firmware | PASS WITH CONDITIONS (ยังไม่ได้ตรวจบนบอร์ดจริง) | hex `482d1b75…`, 3448 B |
| G6 ภายใต้ Config A | B1 NOT APPLICABLE, B2 COND, B3 PASS, B4 รอเจ้าของ, S1 BLOCKED | `G6_config_A_assessment.md` |
| Regression บน worktree สะอาด | **PASS** (297 passed, 2 skipped) | §6 |

## 3. ปัญหาที่พบและการแก้ (อ้าง datasheet)

1. **S1-F1:** footprint ชั่วคราว `PinHeader_2x04` เรียงเลข pad ข้ามแถว ถ้าใช้กับสวิตช์จริงจะต่อ BENCH, BATT และ VIN_SYS เข้าด้วยกันในทุกตำแหน่ง แก้แล้ว: ทำ footprint ใหม่ตาม drawing DS-16 (pitch 6.5 mm, ระยะแถว 8.2 mm) และมี test ตรวจแต่ละตำแหน่ง
2. **NANO-F1:** ขาที่ไม่ได้ใช้ถูกปล่อยลอย (DS-21 p.88) แก้ด้วย ECR-010 และยืนยันว่า SS เป็น output ก่อนเข้า SPI master (DS-21 §19.3.2 p.174)
3. **ส่ง RF ทันทีหลัง upload:** แก้ด้วย ECR-011 (ต้องถอดแล้วเสียบ jumper RF_ARM ใหม่หลัง boot ก่อนจึงจะส่ง RF ได้) และเพิ่มกฎบังคับต่อโหลด 50 Ω ใน TP-0
4. **PWR-B1:** ตัวหาร output ของ ADF4351 กินกระแส 6 mA ต่อการหาร 2 หนึ่งขั้น (DS-01 Table 1 p.3) เราหาร 16 จึงเพิ่ม 24 mA ซึ่งงบไฟเดิมไม่ได้รวมไว้ ต้องนำไปรวมใน WO-C1 และ R-12
5. **diode-OR:** จะทำให้ motorboating (G6-B2) แย่ลง เพราะแรงดันตกบนไดโอดหายไปเมื่อ boost หยุด ต้องแก้ UVLO ก่อน (DR-007)
6. **ค่าที่เปลี่ยนตอนปิด BOM** (DR-008 ข้อ 1 และ 5):
   - ตัวต้านทานปลาย RFOUT จาก 51 เป็น 49.9 Ω ใกล้ค่า 50 Ω ใน DS-01 p.14 มากกว่า
   - π pad ค่าตั้งต้น 220/20/220 Ω ได้ 3.69 dB (ยังเลือกค่าจริงตอนทดสอบเหมือนเดิม)
   - ตัวเหนี่ยวนำ boost เป็น Murata LQH44PN4R7MPRL รับกระแส 2050/1900 mA (DS-25)
   - ขั้วต่อ bench เป็น Dinkle ED350V-02P (DS-26)
   - ระบุ ES P/N ของ LP3470 (0086-0806-6) และ RXEF075
7. **การ checkout ใหม่:** `core.autocrlf=true` จะทำให้ test ที่เทียบไฟล์แบบ byte ล้มบนเครื่องอื่น แก้แล้วด้วย `.gitattributes`

## 4. รายการที่ยัง BLOCKED และสิ่งที่จะปลดล็อก

| รายการ | ปลดล็อกด้วย |
|---|---|
| S1 (8 แถว) | ทดสอบความต่อเนื่องของสวิตช์ตัวอย่าง (TP-IN IN-3) หรือเจ้าของยอมรับ DS-16 ไปก่อน (Q-B2) |
| เส้นทางแบต (B1, B2, WO-B12) | หาแบตที่มีวงจรป้องกัน และแก้ UVLO ก่อน (DR-005/007) |
| G6-B4 | เจ้าของอนุมัติ |
| RK-34 (บอร์ด MCU) | ผลเช็ก Nano แท้ในแล็บ |
| ตัวติดตั้ง ADI (DR-006) | analog.com ไม่ยอมให้โปรแกรมดาวน์โหลดอัตโนมัติ (connection reset/timeout) |

## 5. คำตอบ RK-31 (a)–(d) และสิ่งที่จะทำต่อ

- **(a)** H2 มาจากสวิตช์ไดโอดช่วง ramp แย่สุด −12.4 dBc (TI card, 8 จุด)
- **(b)** คิด LPF แล้ว (lumped, Q 35) ได้ 37.1 dB → −49.5 dBc
- **(c)** หลัง LPF ไม่มีอะไรที่ไม่เป็นเชิงเส้น แต่ PA อยู่ระหว่างสวิตช์กับ LPF และยังไม่ได้รวม H2 ของสองส่วนแบบเฟสเสริมกัน
- **(d)** ข้อมูลวันที่ 2026-12-16 (ECR-008) และ LPF ไม่เปลี่ยนตั้งแต่ M2
- **Phase C จะรันใหม่ด้วย model จริงตาม WO-C6/C7:** sweep TT/CJO, ramp ≥ 32 จุด, gain ของ PA ที่ 293.7 MHz, รวม H2 แบบเฟสเสริมกัน และ Monte Carlo เกณฑ์ผ่านคือ ≤ −46 dBc

## 6. Regression บน worktree สะอาด

รันบน worktree สะอาด (`git worktree add --detach` ที่ commit `368e60a`) ด้วยคำสั่ง `py tools/verify_all.py`:
- tool_smoke_test **PASS**, regression **PASS**, firmware_build **PASS**, overall **PASS** (log `simulation/results/verify/20261216T112253Z.log`)
- regression `simulation/results/regression/20261216T112257Z`: ทุก step ผ่าน รวมขั้นตอนใหม่ netlist_check, pin_matrix, critical_nets และ bom_check
- pytest **297 passed, 2 skipped**
- firmware hex SHA-256 `482d1b756ef557408b903ef351db64240347771a4f83c41092fc20a73de34944` ตรงกับ `firmware/BUILD_INFO.md`
- ผลอยู่ใน worktree ชั่วคราว ไม่ได้ commit เข้า branch (ตามแนวเดิม)

## 7. คำถามที่รวบไว้ (ไม่ขวางงาน Phase C)

- **Q-B1:** ช่วยดาวน์โหลด `ADF435x_v4_5_0.zip` จาก analog.com ด้วยตัวเองได้ไหม (เครื่องมือของผมโดนตัดการเชื่อมต่อ) เมื่อได้ไฟล์แล้วผมจะรายงาน signer และ SHA-256 ก่อนคุณกด UAC
- **Q-B2:** มีสวิตช์ SS-23-832C ในแล็บให้ทดสอบความต่อเนื่องไหม ถ้าไม่มี จะยอมรับ drawing DS-16 สำหรับ G6 แล้วย้ายการทดสอบไปไว้ตอนรับของได้ไหม
- **Q-B3:** RK-34: ผลเช็ก Nano แท้ในแล็บ
- **Q-B4:** ขั้วต่อ bench เป็นแบบขันสกรู ไม่มีกันเสียบกลับขั้ว (ES ไม่มี JST XH ในสต็อก) แม้ Q_REV1 จะกันกลับขั้วไว้แล้ว ยอมรับได้ไหม
- **Q-B5 (ไม่บังคับ):** datasheet FT232R จาก ftdichip.com (ไซต์ปฏิเสธ HTTP 403) ถ้าคุณดาวน์โหลดให้ ผมจะเปลี่ยนค่ากระแสที่สมมติไว้เป็นค่าจาก datasheet
- **การกระทำของคุณที่ยังค้าง:** ส่งอีเมลถึง TA (ข้อ 10a)
