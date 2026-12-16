# ร่างอีเมลถึง TA / INSTED (DRAFT — ผู้ใช้ตรวจและส่งเอง)

**ถึง:** TA Kanin Kiatkajornwit (ที่อยู่อีเมลตาม Design Instruction ข้อ 10.7)
**สำเนาถึง (ถ้าเหมาะสม):** เจ้าหน้าที่ INSTED Ground Station
**เรื่อง:** [Group __] CubeSat CW Transmitter — ขอข้อมูล Appendix C และคำชี้แจงเกณฑ์การทดสอบ

---

เรียน คุณ Kanin

กลุ่ม __ เลือก modulation แบบ **CW** (ส่งข้อความ `DE INSTED HELLO K` ที่ 146.850 MHz, 20 WPM) ขณะนี้ออกแบบและ simulate วงจรครบทุกบล็อกแล้ว ก่อนส่ง Design Document และเริ่มประกอบ กลุ่มขอสอบถาม/ขอข้อมูลดังนี้ครับ

### ก. ข้อมูลสถานี (Appendix C ยังเป็น [TBS])
1. ชนิดสายอากาศของ GS, gain (dBi) และ **polarisation** (แนวตั้ง/แนวนอน)
2. Feed-line loss จากสายอากาศถึง RTL-SDR (dB)
3. Receiver sensitivity ที่ใช้คำนวณ link budget สำหรับ CW decoder (dBm หรือ SNR ขั้นต่ำ + noise figure)
4. **ระดับสัญญาณสูงสุดที่ปลอดภัย** ที่ขาเข้า RTL-SDR สำหรับ Stage 1b (เราคาดว่าหลัง attenuation ≥ 60 dB จะได้ไม่เกินประมาณ −50 dBm)

### ข. คำชี้แจงเกณฑ์ผ่าน
5. **Rise/fall ≈ 5 ms (ข้อ 3.2):** นิยามแบบใด เช่น 10–90 % ของ amplitude หรือของ power และยอมรับค่าคลาดเคลื่อนได้เท่าไร
6. **Occupied bandwidth 99 % (R-07):** ใช้ฟังก์ชัน OBW ของ analyser ที่ RBW/span/detector เท่าใด และวัดตอนส่งข้อความซ้ำต่อเนื่องใช่หรือไม่
7. **ความคลาดเคลื่อนของจังหวะ Morse (R-03/R-05):** มีเกณฑ์หรือไม่ (เราเสนอ ±1 % ต่อ element)
8. **การรั่วของ carrier ขณะปิดคีย์:** มีเกณฑ์หรือไม่ (เราออกแบบไว้ ≤ −50 dBc)

### ค. Rubric
9. **Power amplifier:** จำเป็นต้องติดตั้ง PA จริงหรือไม่ ระบบเราไม่ต้องใช้ PA ก็ส่งได้ (ประมาณ −0.5 dBm ที่ขาสายอากาศ) แต่เราออกแบบ PA ไว้แล้ว (gain ≈ 6.9 dB, ตั้งกำลังที่ +3 dBm, กรณีแย่สุดไม่เกิน +10 dBm) ถ้าไม่ติดตั้ง จะได้คะแนนส่วน PA จากการออกแบบ + simulate หรือไม่
10. **"One other designed block":** เราใช้ **RF switch** ที่ออกแบบเองจากไดโอด (double-π + วงจรขับ envelope) นับเป็นบล็อกนี้ได้ใช่หรือไม่

### ค2. การจ่ายไฟ
10a. **การสาธิต (Stage 1/2) บังคับให้เครื่องส่งใช้แบตเตอรี่ของตัวเองหรือไม่** หรือใช้ bench power supply (DC) ได้ — R-12 ระบุ "own power supply" เราออกแบบรองรับทั้ง bench supply และ 18650 แต่ ES ไม่มีเซลล์ 18650 แบบมีวงจรป้องกัน/IC ป้องกัน Li-ion จึงอยากทราบว่าโหมด bench supply อย่างเดียวผ่านเกณฑ์หรือไม่

### ง. อื่น ๆ
11. **เลขกลุ่ม** ของเรา (ใช้ตั้งชื่อไฟล์ `Group<no>_DesignDocument.pdf`)
12. INSTED มี **attenuator และ 50 Ω dummy load** ให้ยืมตามข้อ 7/10.3 รุ่น/พิกัดกำลังเท่าใด และมี **VNA** ให้ใช้วัด filter และสายอากาศหรือไม่ (ต้องจองล่วงหน้าอย่างไร)
13. วันกำหนดส่งและวันทดสอบ (ข้อ 9 ยังเป็น [TBD])

ขอบคุณครับ
[ชื่อ] — Group __

---

## English version (optional)

Subject: [Group __] CubeSat CW transmitter — Appendix C data and test-criteria clarifications

Dear Khun Kanin,

Our group chose **CW** (`DE INSTED HELLO K`, 146.850 MHz, 20 WPM). All blocks are designed and simulated. Before submitting the Design Document, could you please provide or clarify the following:

**A. Appendix C station data**
1. GS antenna type, gain and polarisation.
2. Feed-line loss.
3. Receiver sensitivity (or minimum SNR and noise figure) for the CW decoder.
4. The maximum safe input level at the RTL-SDR for Stage 1b. We expect ≤ −50 dBm after ≥ 60 dB of attenuation.

**B. Definitions**
5. The definition and tolerance of the ≈ 5 ms rise/fall (10–90 % of amplitude or of power?).
6. The OBW-99 % measurement method (RBW, span, detector, repeated message?).
7. Is there a Morse timing tolerance? We propose ±1 % per element.
8. Is there a key-off carrier leakage limit? We designed for ≤ −50 dBc.

**C2. Power**
10a. Must the demonstration (Stage 1/2) run from the transmitter's own battery, or is a DC bench supply acceptable as "own power supply" (R-12)? Our design supports both, but ES stocks no protected 18650 cell or Li-ion protection IC.

**C. Rubric**
9. Must the PA be physically installed? Our chain meets the requirements without it; the PA is designed and simulated (≈ 6.9 dB gain, +3 dBm setpoint, ≤ +10 dBm worst case).
10. Does our self-designed diode RF switch (double-π with envelope driver) count as the "one other designed block"?

**D. Other**
11. Our group number.
12. INSTED attenuators and dummy loads (models and power ratings), and VNA availability and booking.
13. The submission and test dates.

Best regards,
[name] — Group __
