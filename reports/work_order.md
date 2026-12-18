# Work order and reviewer messages (verbatim record)

Verbatim copies of the owner's work order and every reviewer/owner instruction message, taken from the Claude Code session transcript (`aaf9f760-…jsonl`). Text is unchanged apart from removing the paste wrapper tags. Timestamps are UTC from the transcript. Short chat replies ("ทำต่อได้", "commit", approvals) are not reproduced here; the decisions they carry are logged in `requirements/engineering_change_log.md`.

Binding priority: the WORK ORDER (Message 2) applies, as amended by the later reviewer messages in date order.

---

# Message 1 — Owner review: G6 gate, battery protection, 328PB, ERC (pre-work-order)

Received: 2026-12-16T04:45:33.494Z


รับทราบครับ สถานะโครงการตอนนี้ชัดเจนแล้ว โดยมีจุดสำคัญคือ งานออกแบบยังอยู่ในขั้น G6 (Schematic) และยังไม่มีการ commit หรืออนุมัติผลิต PCB
ผมเห็นด้วยกับลำดับงานที่วางไว้ โดยมีข้อควรระวังเพิ่มเติม 4 เรื่อง:

1. วงจร TCXO → REFin: ให้ถือวงจร 10 nF + 10 kΩ + 10 nF เป็น design decision ที่รอการยืนยันจาก datasheet ก่อน อย่าเพิ่งถือว่าผ่าน electrical verification จนกว่าจะตรวจ input characteristics และระดับสัญญาณของ ADF4351 ครบ
2. Battery protection: UVLO + PTC + Fuse ไม่สามารถทดแทนวงจรป้องกันแบตเตอรี่ Li-ion แบบครบถ้วนได้ โดยเฉพาะ overcharge protection ควรใช้ protected 18650 หรือวงจรป้องกันที่ตรวจสอบคุณสมบัติครบทั้ง overcharge, overdischarge, overcurrent และ short circuit ก่อนใช้งานจริง
3. Arduino 328PB: อย่าสรุปว่าใช้แทน ATmega328P หรือ Arduino Nano ได้ทันที ต้องตรวจสอบ bootloader, clock, pin mapping, timer และ firmware compatibility
4. Schematic verification: การผ่าน ERC เพียงอย่างเดียวไม่เพียงพอ ต้องตรวจ pin-to-pin กับ datasheet และเทียบ netlist กับ requirement ด้วย โดยเฉพาะ ADF4351, PLL loop filter, RF output และ power domains

เกณฑ์ก่อนเสนอ commit

* Datasheet verification ครบทุก IC
* ADF4351 register configuration ตรงกับ datasheet
* KiCad ERC ผ่าน หรือมีรายการ warning ที่ตรวจสอบและอธิบายแล้ว
* Netlist ผ่านการตรวจเทียบกับ specification
* Simulation ใช้ค่าจริงแทน model assumptions ที่สำคัญแล้ว
* BOM และ ES sourcing status อัปเดต
* Regression tests ผ่านทั้งหมด
* รายงานข้อจำกัดและ unresolved issues ครบถ้วน

ข้อเสนอแนะ: เมื่อสองงานคู่ขนานเสร็จ ให้ Claude Code สร้าง `G6 Design Review Report` ก่อนเสนอ commit โดยแยกผลเป็น `PASS`, `PASS WITH CONDITIONS` และ `BLOCKED` พร้อมอ้างอิง datasheet, หน้า, ตารางหรือหมายเลขรูปที่ใช้ยืนยันแต่ละประเด็น
ตอนนี้ยังไม่ควรเริ่ม PCB layout หรือสั่งซื้อชิ้นส่วนจนกว่า schematic จะผ่านการตรวจสอบและคุณอนุมัติครับ

---

# Message 2 — WORK ORDER (authoritative)

Received: 2026-12-16T05:16:14.271Z


# WORK ORDER — CW Transmitter: Complete Design & Full Software Verification (pre-hardware)

## 0. Role, scope and hard rules

You are the design-and-verification engineer for this project. The phase goal is:
**design every block completely and verify everything that software can verify, so the design can be built and tested on hardware afterwards.**

Hard rules (do not break):
1. Do NOT fabricate PCBs, export/release Gerbers or drill files, or purchase anything. PCB layout DESIGN is allowed in this phase (user decision, record it as a decision record); manufacturing outputs are not.
2. Do NOT commit to the main branch or touch baseline `e7b855e`. Work on branch `wip/design-freeze` (create it if missing). Commit to that WIP branch at the end of each phase with a clear message. Proposing a merge to main requires user approval.
3. Procurement: Electronic Source Thailand (ES) only. Only exception: bare ADF4351 (ECR-002). Any other non-ES part → record a procurement conflict, do not silently substitute.
4. Never claim something was checked, simulated or passed without a file/command output that proves it. Every datasheet claim must cite: document, revision, page, table/figure.
5. Status vocabulary only: PASS / PASS WITH CONDITIONS / BLOCKED / NOT STARTED / NOT APPLICABLE. No evidence → BLOCKED.
6. Use REAL models, not ideal ones: vendor S-parameter files (Murata etc.), inductor SRF/Q, capacitor ESR/ESL, vendor SPICE models. A result that only passes with ideal parts is not PASS.
7. Use worst-case corners (min battery voltage, max temperature, component tolerances), not only typical values.
8. Every simulation/calculation must be reproducible by one command and wired into the regression suite (`make verify` or equivalent). Changing a BOM value must make the relevant test re-run and fail if out of spec.
9. Keep these visible and never downgrade without evidence: RK-20, RK-23, RK-29, RK-30, RK-31, RK-32, RK-34, R-09.
10. Report to the user in Thai. Keep files/reports in English or Thai consistently with the existing repo.

## 1. Phase A — Inventory (do first, report before continuing)

- `git status`, branch, `git log -10`; list all uncommitted files.
- Commit current uncommitted work to `wip/design-freeze` (no content changes) so nothing is lost.
- List what exists: KiCad project + 4 sheets, reports/, BOM, simulation files, firmware, tests, datasheets folder.
- Output: `reports/phaseA_inventory.md` with a table: item | path | exists? | status claimed | evidence present?

## 2. Phase B — Finish G6 schematic (continue the current job)

Close every BLOCKED row of the pin table: LP3470, MCP1702, SN74LVC245A, SN74LVC1T45, AO3401, MMBT2222A, Nano header, power-source switch, SMA. Plus all previously reviewed ICs (ADF4351 32 pins + EP, MCP1642B, LDL1117, 2SC3355, 1N4148W, Epson TCXO, Murata LQW18AN).

Specific checks — treat each as "must verify against datasheet", not as known fact:

**ADF4351**
- B1. Feedback Select bit (R4): confirm fundamental (VCO) feedback, because N = 2349.6/32 = 73.425 (INT 73, FRAC 17, MOD 40) is only valid for VCO feedback.
- B2. Prescaler: with INT = 73, confirm 4/5 is required (check minimum INT for 8/9) and set accordingly.
- B3. PFD = 32 MHz: confirm it is within the fractional-N limit; record margin.
- B4. Band-select clock: 8-bit divider max 255 → 32 MHz/255 ≈ 125.5 kHz. Check against the datasheet limit for each Band Select Clock Mode setting. If it exceeds the limit, fix (e.g., set mode high and choose a legal divider) and document.
- B5. Charge pump 2.5 mA code: confirm the code is valid for the actual RSET value in the schematic (expected 5.1 kΩ).
- B6. Unused complementary output (RFOUTA− and/or RFOUTB±): terminate/bias as datasheet requires; no floating outputs. Disable unused AUX output in registers.
- B7. RF output pull-up at 146.85 MHz: verify reactance of the chosen pull-up (resistor 50 Ω vs inductor). A small nH inductor is nearly a short at this frequency. Recompute expected output power for the chosen network.
- B8. DC-block = 1 nF C0G/NP0 (Xc ≈ 1.1 Ω at 146.85 MHz); confirm SRF above operating frequency.
- B9. EP connection, VCOM/VREF/VTUNE/TEMP/SW/RSET pins, all supply pins and decoupling per datasheet layout recommendations.

**Power / safety**
- B10. LP3470 reset output type (open-drain?). If open-drain: pull-up must go to a rail that exists BEFORE the boost starts (battery side), otherwise the boost can never enable. Verify threshold option (part suffix) matches intended Li-ion cutoff and has hysteresis. Verify it can drive MCP1642B EN (VIH/VIL, EN leakage).
- B11. MCP1642B "B" variant: document behaviour when EN is low (input-to-output bypass or disconnect) and its effect on UVLO intent.
- B12. Power-source selection: prove the bench supply can NEVER back-feed the Li-ion cell in any switch position or transition (break-before-make, ideal-diode OR, etc.). Add this to RK-20 if not proven.
- B13. AO3401 reverse-polarity FET: verify orientation (P-FET: drain to source input, source to load, gate to GND via resistor) and Vgs limit at max input.
- B14. RK-30 damping: 0.15 Ω must be in SERIES with 47 µF as a damping branch in parallel with the rail, not in the main current path. Verify part ratings and ES stock evidence.

**Control / keying**
- B15. KEY_GATE must cut RF in hardware. During MCU reset/bootloader pins are hi-Z: add pull resistors so RF switch = OFF and 74LVC245 OE = safe state by default. Document the reset-state of every control net.
- B16. Key-off leakage target −50 dBc: use at least two mechanisms (e.g., diode switch + PDBRF or RF output disable). Justify by simulation in Phase C.
- B17. Level shifting: 3.3 V → 5 V MCU inputs via SN74LVC1T45 (ATmega VIH = 0.6·VCC = 3.0 V at 5 V); check VCCA/VCCB sides and DIR. 5 V → 3.3 V via LVC245 powered from 3.3 V; check Ioff/partial power-down when 3.3 V is off.

Deliverables for Phase B (as listed in the handover §10): ERC report with every warning justified, netlist, schematic PDF, pin-to-pin matrix (refdes, MPN, package, pin, datasheet name, net, required connection, doc+rev, page, table/figure, status, note), register audit, power-domain review incl. reset states.

Note: the netlist-to-spec check is circular if the spec was written by the same agent. Additionally produce a list of the 20 most critical nets and justify each one directly from datasheets.

## 3. Phase C — Full software verification, per block

Create `sim/` subfolders per block, each with: model files, run script, result file, and a short `README.md` stating assumptions and model sources.

| ID | Block | Do | Tool | Pass criterion |
|---|---|---|---|---|
| C1 | Power | Startup, UVLO trip/recovery, load step at key-down (PA current step), ripple on every rail, input-filter stability (RK-30) | ngspice (averaged boost model if no vendor model) | All rails within every connected device's min/max; no overshoot above abs-max; stable (no sustained ringing) |
| C2 | Ripple→RF | Rail ripple × ADF4351 VCO pushing (and LDO PSRR) → spur level/FM on carrier | Python | Resulting spurs ≤ −40 dBc with margin stated in dB |
| C3 | PLL | Loop filter: phase margin, bandwidth, lock time, phase noise, fractional spurs (offset f_PFD/MOD) and integer-boundary distance | ADIsimPLL (export results) | PM 45–60°, lock time compatible with keying scheme; spurs documented |
| C4 | Registers | Python generator: frequency plan → R0–R5. Compare byte-for-byte with ADI ADF435x software output AND with firmware constants | Python + ADI software | 100% match; all register constraints asserted in code (prescaler/INT, PFD, band-select clock, MOD range) |
| C5 | TCXO→REFin | Corners: min TCXO amplitude, component tolerances, probe loading | ngspice | REFin amplitude above datasheet minimum with margin in dB; keep PASS WITH CONDITIONS until measured |
| C6 | RF chain | BPF/LPF/switch with vendor S2P; PA 2SC3355 vendor SPICE model; harmonics at output | Qucs-S + ngspice | H2, H3 ≤ −40 dBc with ≥ 6 dB margin. Current RK-31 margin (3.5 dB) is insufficient → redesign (extra LPF pole or 2f trap at 293.7 MHz) and re-simulate |
| C7 | 560 nH choke | Use Murata S-parameters, not ideal L; impedance at f0 and 2f0 (RK-32) | Qucs-S | Documented impedance; no harmonic degradation vs C6 |
| C8 | Key-off isolation | Switch OFF + PLL output disabled path | Qucs-S | ≤ −50 dBc |
| C9 | Envelope / OBW | Take the actual firmware envelope table (5 ms rise/fall), build the RF envelope, FFT → OBW99 and key-click spectrum. Include switch nonlinearity from C6 | Python | OBW99 ≤ 5 kHz; document margin |
| C10 | Monte Carlo | Tolerances on LPF, BPF, PA bias, loop filter | ngspice / Qucs-S | ≥ 95% of runs meet spec; report failing cases |
| C11 | Thermal | Dissipation of 2SC3355, LDOs, boost; Tj | Calculation | Tj below datasheet max with derating |
| C12 | Antenna | Impedance/VSWR, gain, pattern; sweep element length ±3% for build tolerance | 4nec2/PyNEC or openEMS | VSWR < 2 at 146.85 MHz |
| C13 | Link budget | Parameterised script; sensitivity analysis of required station gain / receiver sensitivity to close 500 m | Python | R-09 stays BLOCKED until INSTED Appendix C; script must accept the real values when they arrive |
| C14 | Firmware | Build with warnings as errors; host unit tests; simavr for Morse timing, SPI write sequence, and power-on state = key-off; registers must equal C4 output | avr-gcc + simavr | Timing within tolerance; register bytes match; safe reset state proven |
| C15 | MCU (RK-34) | If ATmega328PB path: build with MiniCore, check SPI pins, Timer1/Timer2/OC2B mapping. Hardware run test remains pending | avr-gcc | PASS WITH CONDITIONS at most until hardware test |

## 4. Phase D — PCB layout DESIGN (no manufacturing outputs)

- Define stackup and fabrication assumptions; compute 50 Ω trace geometry; record calculator inputs.
- Layout all boards; DRC 0 errors; review RF placement (short REFin, short VTUNE, EP vias to ground, decoupling placement per ADF4351 datasheet).
- Design the test coupon (trace width, 50 Ω line, LFCSP-32 0.5 mm footprint test).
- If feasible: simulate LPF layout parasitics (openEMS) and re-run C6.
- Do NOT export Gerbers/drill/position files. Note in the report that the PLL board (LFCSP-32 with EP) likely needs professional fabrication → this requires a future ECR; just document it.

## 5. Phase E — Traceability, test plan, design freeze report

1. `reports/traceability_matrix.md`: one row per requirement R-01…R-12 → calculated value | simulated value (file + command) | margin | hardware test procedure | pass criterion | status.
2. `reports/hardware_test_plan.md`: Stage 0 → PLL → VNA per block → envelope calibration → antenna → Stage 1a/1b/2. Each test: equipment, setup, safety notes (incl. RTL-SDR max input, attenuators), expected value from simulation, pass criterion. Include everything software cannot prove: real reference spur (RK-29), PCB parasitics, inter-board coupling, real switch isolation, antenna in real environment.
3. `reports/design_freeze_review.md`: overall status per block, all BLOCKED / PASS WITH CONDITIONS items, updated risk register, procurement conflicts, regression results (exact commands + output).
4. Run the full regression suite; attach output.
5. Commit to `wip/design-freeze`. Then STOP.

## 6. Stop points — report to the user (in Thai) and wait

- After Phase A (inventory).
- Whenever a fix changes architecture, BOM part, or a requirement interpretation.
- Whenever a needed part is not available from ES.
- After Phase E: present summary, critical open items, evidence, proposed merge. Do not merge to main, release manufacturing files, or buy anything without explicit approval.

## 7. Report format for each stop

1. What was done (with file paths)
2. Results table with status + evidence link
3. Issues found and fixes made (with reason and datasheet citation)
4. Still BLOCKED and what is needed to unblock
5. Questions for the user (if any)

---

# Message 3 — Reviewer: Notes for Phase A report

Received: 2026-12-16T05:20:07.704Z


## Notes for Phase A report (no need to stop now — continue as planned)

1. `make` is not required. Implement the regression entry point as a single Python script (e.g. `tools/verify_all.py`) that runs every check and returns non-zero on any failure. Do not install make.
2. avr-gcc: do not modify the system PATH. Reference the Arduino toolchain path through a config variable (e.g. in a local config file or environment variable read by the build script), and document it.
3. Datasheets are gitignored, so add a committed `datasheets/MANIFEST.md`: filename | manufacturer | MPN | document number + revision/date | official source URL | SHA-256 of the PDF. All pin-matrix and report citations must refer to entries in this manifest.
4. Compare the 17 datasheets against every part that Phase B must verify (ADF4351, MCP1642B, LDL1117, 2SC3355, 1N4148W, Epson TCXO, LQW18AN, LP3470, MCP1702, SN74LVC245A, SN74LVC1T45, AO3401, MMBT2222A, Arduino Nano / ATmega328P(B), power-source switch, SMA connector, damping parts, and any passive with an RF-critical model such as the 1 nF C0G and filter L/C). List missing ones with the official source to download from. Do not download yet.
5. When the regression finishes, save its full log with timestamp and the source state (commit hash + "uncommitted changes present") into the inventory report, and state clearly which output files are generated by the regression vs. hand-written.

---

# Message 4 — Reviewer: Phase A review - ACCEPTED, decisions DR-003/DR-004, corrections, priorities

Received: 2026-12-16T05:22:13.478Z


## Phase A review — ACCEPTED. Proceed to Phase B with the following

### Decisions (owner)
- DR-003: Change band-select clock divider 128 → 130 (≈123.1 kHz) for margin below 125 kHz. Expected R4 = 0x00C8243C — verify by your register generator, not by trusting this value. Also verify the Band Select Clock Mode bit in R3 and cite the datasheet limit for that mode. Update firmware constants, generator, tests and design_parameters.json together; record as ECR.
- DR-004 tools: APPROVED — ADI ADF435x software (analog.com only), MiniCore (official MCUdude GitHub / Boards Manager URL only). NEC: try PyNEC in a Python venv first (no admin); if that fails, 4nec2 from its official site. simavr/WSL2: NOT approved for now — for C14 use host unit tests + static timing analysis (cycle counts from the compiled .elf/.lst), status at most PASS WITH CONDITIONS, add a logic-analyzer timing test to the hardware test plan. Report each installer URL before running anything that triggers UAC.

### Corrections
1. Rename work-order items to WO-B1…WO-B17 and WO-C1…WO-C15 to avoid collision with G6 blockers B1–B4.
2. Do NOT perform checks on the obsolete 32 MHz-PFD variant. Verify only the current plan.
3. Pin matrix: 82 rows are COND and 0 BLOCKED, although LP3470 pinout was previously "assumed". Produce a breakdown of the 82 conditions grouped by condition type (e.g. layout-dependent, measurement-dependent, BOM TBD, datasheet ambiguity, pinout not yet confirmed). Any row whose pinout/function is not confirmed from the exact manufacturer datasheet of the exact MPN/package must be BLOCKED, not COND. "Re-checked by the main agent" is not independent; call it a self-check.
4. Register decode cross-check: decode R0–R5 field by field into a table (field, bits, value, meaning, datasheet page/table). Pre-check from reviewer for R2 = 0x19004E42 and R4 = 0x00C8043C: R=1, RDIV2=1, doubler off, CP=0111 (2.5 mA), LDF=FRAC-N, LDP=10 ns, PD polarity positive, MUXOUT=digital LD, low-noise mode; feedback fundamental, divider 16, band-select 128, RFout on +5 dBm, AUX off, MTLD on. Confirm or refute each against the datasheet.

### Priority inside Phase B / C
1. Close BOM TBD (46 refs) first: real-model simulation (rule 6) needs exact ES-stocked MPNs. For each passive in RF/PLL paths, obtain the vendor model of the exact stocked MPN (Murata/KEMET/TDK/Vishay S2P or SPICE). Download LQW2BASR56J00L S2P (C7) only after confirming it is the ES-stocked part.
2. 2SC3355: search for manufacturer S-parameters (Renesas/CEL/NEC). If none: fit a Gummel-Poon model to datasheet fT, Cob, hFE, Vce(sat), state the fit, and run sensitivity sweeps (fT ±30%, Cob ±30%, hFE min/max). Status at most PASS WITH CONDITIONS.
3. Diode switch: use 1N4148W (Diotec) datasheet Cj/rd/trr; sweep Cj min–max for OFF isolation (WO-B16/WO-C8).
4. Power WO-C1: include UVLO trip/recovery with hysteresis (ties to G6 blocker B2) and min-battery corner.
5. After Phase B, confirm the regression reproduces on a clean checkout of the WIP branch (fresh clone or `git stash`-free worktree), not only in the working directory.

Stop points unchanged.

---

# Message 5 — Reviewer: integration order, WO-C1 motorboating, Configuration A, RK-31, power corners, antenna, TA email

Received: 2026-12-16T05:29:37.205Z


งานเดินหน้าดีครับ จุดที่ควรชื่นชม: agent คำนวณ R4 ด้วย generator ของตัวเองแทนที่จะเชื่อเลขจากผม และมีการตรวจขีดจำกัดของแต่ละโหมดอยู่ในโค้ด ส่วน "R4 แบบปลอดภัย" = 0x00C8241C ต่างจากค่าปกติแค่บิตเปิด RF output (บิต 5) จึงสมเหตุสมผล
มีห้าเรื่องที่ควรสั่งเพิ่มตอนนี้
1. G6-B2: hysteresis ของ UVLO 35 mV อันตรายกว่าที่เห็น
ปัญหาไม่ได้อยู่ที่ "ไม่ถึงเป้า" อย่างเดียว ตอนกด key กระแสที่ PA ดึงจะทำให้แรงดันแบตตกผ่านความต้านทานภายในของเซลล์ ซึ่งมากกว่า 35 mV แน่นอน เมื่อแบตใกล้ threshold ระบบจะปิด แล้วแรงดันกลับขึ้น แล้วเปิดใหม่วนไปเรื่อย ๆ (motorboating) ให้ WO-C1 simulate กรณีนี้โดยใส่ความต้านทานภายในของเซลล์ด้วย
2. ทางลัดสำคัญ: แยกโหมด bench supply ออกจากเรื่องแบต
G6-B1 กับ G6-B2 เป็นเรื่องแบตทั้งคู่ ถ้าให้วงจรส่วนแบตเป็น DNP (ไม่ประกอบ) ใน configuration แรก G6 อาจผ่านแบบ PASS WITH CONDITIONS สำหรับโหมด bench supply ได้เลยโดยไม่ต้องรอ ES เรื่อง RK-20 ยังคงเห็นอยู่ เพราะถูกบันทึกเป็นเงื่อนไขชัดเจน ไม่ได้ซ่อน วิธีนี้ไม่ขัดกับ handover เรื่องนี้คุณเป็นคนตัดสิน และควรถามใน TA email ด้วยว่าการสาธิตบังคับให้ใช้แบตหรือไม่
3. RK-31: ต้องหาก่อนว่า H2 เกิดที่ไหน
LPF เป็น Chebyshev อันดับ 7 ที่ fc 200 MHz ปกติที่ 293.7 MHz ควรลด H2 ได้มาก margin ไม่น่าเหลือแค่ 3.5 dB จึงต้องถามว่า:

* ตัวเลข 3.5 dB วัดที่ตำแหน่งไหนในสาย และรวม LPF แล้วหรือยัง
* มีตัวไม่เชิงเส้น (switch, PA) อยู่หลัง LPF หรือไม่
* ตัวเลขนี้คำนวณก่อนจะมี LPF ตัวนี้หรือเปล่า

นอกจากนี้ เมื่อเปลี่ยน L ใน LPF จากค่าอุดมคติเป็น S2P จริง ค่าลดทอนที่ 2f อาจแย่ลงเพราะ SRF ของ inductor จึงต้องรัน WO-C6 กับ WO-C7 ด้วยกัน
4. สายอากาศ

* balun: dipole ที่ป้อนด้วย coax ต้องมี choke balun (ferrite ในรายการวัสดุที่ยังหาไม่ได้น่าจะเป็นตัวนี้) ถ้าไม่มี กระแส common-mode บนสายจะทำให้ VSWR และ pattern เพี้ยน
* ground: ต้อง model เหนือพื้นที่ความสูง ≥ 1.5 m ด้วย ไม่ใช่ใน free space อย่างเดียว
* smoke test: ค่า 81.6 + j46.5 Ω ยังเชื่อไม่ได้จนกว่าจะทำ convergence test คือเพิ่มจำนวน segment เป็นสองเท่าแล้วผลต้องเปลี่ยนไม่ถึง 1% และต้องทดสอบที่รัศมีจริง 1 mm (Ø 2 mm) ด้วย

5. งานสองชิ้นที่รันพร้อมกันแก้ไฟล์ชุดเดียวกัน
งานจัดตาราง pin กับงานปิด BOM ต่างก็แก้ schematic/BOM ถ้ารวมผลไม่ดีจะได้สถานะที่ขัดกันเอง ควรรวมผลทีละงาน แล้วรัน netlist check กับ test ใหม่หลังรวมแต่ละครั้ง
สิ่งที่รอคุณมาหลายรอบแล้ว: อีเมลถึง TA ยังไม่ได้ส่ง และตอนนี้มันกั้น R-09, เลขกลุ่ม, วันส่ง และอาจปลดเรื่องแบตได้ด้วย ควรเพิ่มคำถาม "การสาธิตบังคับใช้แบตหรือไม่" แล้วส่งวันนี้ครับ
ข้อความตอบกลับ agent:

```markdown
## Review of Phase B progress — continue, with these additions

1. Parallel jobs: the pin-table job and the BOM job both modify schematic/BOM. Integrate them sequentially (pin-table first, then BOM), re-run netlist check + schematic tests + verify_all.py after EACH integration. Report any conflict instead of resolving silently.

2. G6-B2 / WO-C1: simulate UVLO behaviour with realistic cell internal resistance (from cell datasheet, at low SoC and low temperature) and the key-down load step of the PA. With ~35 mV hysteresis, determine whether the system oscillates on/off near threshold (motorboating). Report trip/release voltages and whether oscillation occurs. Propose fixes available from ES (e.g. external hysteresis, a different supervisor/comparator), each with datasheet evidence. Do not change the design without stopping.

3. Prepare (do not apply yet) an option for owner decision: "Configuration A — bench-supply only": battery path components marked DNP, with a clear G6 condition that battery operation is BLOCKED by RK-20/G6-B1/G6-B2. Assess what G6 status would be achievable for Configuration A and list exactly which conditions remain. Keep RK-20 visible.

4. RK-31: before redesigning, report: (a) where in the chain the 3.5 dB H2 margin was computed, (b) whether that figure includes the current 7th-order Chebyshev LPF (fc 200 MHz), (c) whether any nonlinear element (diode switch, PA) sits after the LPF, (d) the date/version of the analysis vs the LPF version. Then run WO-C6 with real S2P/SPICE models for LPF inductors and capacitors together with WO-C7 (560 nH choke), because inductor SRF can reduce LPF attenuation at 293.7 MHz.

5. Output power: report the minimum-power corner too (not only typical +3 dBm and worst-case max +7.5 dBm), and confirm max stays ≤ +10 dBm across Monte Carlo.

6. Antenna (WO-C12):
   - Convergence test: double the segment count; impedance change must be < 1%.
   - Use the actual wire radius (1 mm, Ø 2 mm).
   - Model over real ground at the test height (≥ 1.5 m, confirm from course source), not only free space.
   - Include a choke balun in the design (ferrite type/turns, with datasheet evidence for impedance at 146.85 MHz) and in the BOM/procurement list.
   - Report resonant length, impedance at 146.85 MHz, VSWR vs 50 Ω, and bandwidth for VSWR < 2.

Stop points unchanged. In the Phase B report, include the breakdown of the 82 COND rows as requested earlier.
```

---

# Message 6 — Reviewer: Usage-limit guidance

Received: 2026-12-16T09:40:53.291Z


## Usage-limit guidance (apply from now on)

1. Minimise subagents. Do the pin-table job and the BOM job SEQUENTIALLY in the main session. Use a subagent only for a large read-only search, and give it a narrow, self-contained brief.
2. Checkpoint often: after each completed sub-task (e.g. one IC's pin rows, one BOM group, one simulation), run the relevant tests and commit to `wip/design-freeze` with a clear message. If the session stops, nothing should be lost.
3. Keep a short `reports/phaseB_progress.md`: done / in progress / next, updated at each checkpoint, so work can resume immediately after a limit reset.
4. Avoid re-reading whole datasheets or large files repeatedly; use the notes and MANIFEST already in the repo, and read only the pages needed.
5. Before starting, state which task you are resuming and from which checkpoint.

---

# Message 7 — Reviewer: Phase B progress review (pin matrix, RK-31 physics, BOM scope, ADI software)

Received: 2026-12-16T09:46:04.989Z


สรุป: งานเดินถูกทางและรายงานซื่อตรง ตาราง pin ตอนนี้แสดงสถานะจริงแล้ว (58 BLOCKED) ส่วนข้อมูล RK-31 ที่ได้มาทำให้ปัญหาดูเบาลง แต่ก็ชี้ให้เห็นต้นเหตุที่ชัดขึ้น ยังไม่ต้องออกแบบใหม่ตอนนี้ ให้รัน simulation ด้วย model จริงก่อน
(คำสั่ง `/model` ใช้ในแชตนี้ไม่ได้ ต้องเปลี่ยนจากตัวเลือก model ในหน้าจอ ถ้าตั้งใจจะเปลี่ยน model ของ agent ให้พิมพ์ `/model` ใน Claude Code ที่ตัว agent รันอยู่)
1. ตาราง pin: 82 PASS / 22 COND / 58 BLOCKED
การที่ตัวเลขเปลี่ยนจาก "0 BLOCKED" เป็น 58 แปลว่าการจัดหมวดรอบก่อนกลบปัญหาไว้จริง ข่าวดีคือสาเหตุส่วนใหญ่น่าจะเป็นแค่ "ยังไม่มี datasheet ของ MPN/package ตรงตัว" ซึ่งแก้ได้เร็วด้วยการดาวน์โหลด datasheet ที่ขาด ไม่ต้องแก้แบบวงจร แต่ generator จัดหมวดด้วยกฎอัตโนมัติ จึงต้องสรุปแยกราย IC มาให้ดูว่ากฎไม่ได้จัดผิดหมวด
2. RK-31: ไม่วิกฤตเท่าที่คิด

* ตัวเลข 3.5 dB เป็น margin เทียบกับ เป้าภายใน −46 dBc ถ้าเทียบกับ ข้อกำหนดจริง −40 dBc จะเหลือ margin 9.5 dB ซึ่งเกิน 6 dB ที่ผมตั้งไว้แล้ว
* แต่ตัวเลขนี้ยังมาจาก LPF แบบ lumped model (Q 35) ถ้าใช้ S2P จริงแล้ว rejection ที่ 2f₀ ลดลง margin จะหายเร็ว
* เกณฑ์ผ่านที่ควรใช้: H2 ≤ −46 dBc ใน simulation ที่ใช้ model จริงและผ่าน Monte Carlo

3. ต้นเหตุทางฟิสิกส์ของ H2 (ประเด็นสำคัญที่สุด)
1N4148 เป็น switching diode ไม่ใช่ PIN diode PIN diode ทำตัวเป็นตัวต้านทานเชิงเส้นที่ควบคุมด้วยกระแสได้ ก็ต่อเมื่อ carrier lifetime ยาวกว่าคาบของสัญญาณมาก แต่ 1N4148 มี trr ราว 4 ns ใกล้กับคาบของ 146.85 MHz (6.8 ns) ระหว่าง ramp ที่ไบอัสต่ำ มันจึงทำตัวเหมือนตัว rectify และสร้าง H2 ออกมามาก
ผลที่ตามมามีสามข้อ:

* ค่า TT (transit time) ใน SPICE model ส่งผลต่อ H2 โดยตรง การใช้ card ทั่วไปของ TI ทำให้ผลยังเชื่อไม่ได้ ต้อง sweep TT
* สุ่ม 8 จุดของ ramp น้อยเกินไป จุดที่แย่ที่สุดอาจตกอยู่ระหว่างจุดที่สุ่ม ควรใช้ ≥ 32 จุด หรือ sweep ไบอัสต่อเนื่อง
* H2 จาก switch ผ่าน PA ก่อนถึง LPF ต้องตรวจว่ารวม gain ของ PA ที่ 293.7 MHz แล้วหรือยัง ค่านี้อาจไม่ใช่ 6.9 dB เหมือนที่ f₀ ส่วน H2 ของ PA เอง (−43 dBc ก่อน LPF) ลดลงเหลือราว −80 dBc หลัง LPF จึงไม่ใช่ตัวหลัก

ถ้าผลจาก model จริงไม่ผ่าน ทางแก้เรียงจากถูกไปแพง:

1. เพิ่ม trap ที่ 2f₀ ใน LPF
2. ลดระดับ RF ที่ผ่าน switch (H2 แบบสัมพัทธ์จะลดตามแอมพลิจูด)
3. เปลี่ยนเป็น PIN diode จริง (ต้องดูว่า ES มีหรือไม่)

4. BOM
ไม่ต้องหา vendor model ให้ทุกตัว ให้หาเฉพาะชิ้นส่วนใน เส้นทาง RF/PLL/REFin ตัวต้านทานใน DC, bias หรือ logic ใช้ค่า tolerance ทั่วไปก็พอ ประหยัดเวลาและโควตาได้มาก
5. ซอฟต์แวร์ ADI (รอคุณตัดสิน)
URL ที่ agent เสนอมาจาก analog.com จริง ผมแนะนำให้อนุมัติ แต่เรื่องนี้ไม่เร่งด่วน เพราะ register audit 43 field ผ่านแล้ว ตัวนี้เป็นแค่การตรวจซ้ำชั้นที่สอง
ข้อความส่ง agent:

```markdown
## Review of Phase B progress — continue with the next steps, plus these points

### Pin matrix (58 BLOCKED)
- In `schematic_review_G6.md`, summarise BLOCKED/COND per IC (IC | MPN | package | rows BLOCKED | reason | exact document needed + official URL).
- Spot-check that the generator rules did not misclassify: for 3 ICs, show the rule that fired for each row.
- If the cause is a missing exact-MPN datasheet, list the downloads needed (official manufacturer URLs). Download and add to MANIFEST, then re-run.

### RK-31 — clarify and re-analyse (no redesign yet)
1. Pass criterion: H2 ≤ −46 dBc at J_ANT (≥ 6 dB margin to the −40 dBc limit), with real models and Monte Carlo.
2. 1N4148W is a switching diode, not a PIN diode. Its carrier lifetime (trr ~ ns) is comparable to the 6.8 ns period at 146.85 MHz, so it rectifies at low bias during the ramp. Therefore:
   - Use a Diotec-based model, or document the model parameters. Sweep TT (transit time) and CJO over a justified range, citing the trr and Cj in the datasheet.
   - Increase ramp sampling to ≥ 32 points (or a continuous bias sweep), and report the worst point.
3. Confirm whether the switch H2 path includes PA gain at 2f0 (293.7 MHz), which is not the same as 6.9 dB at f0. Combine switch H2 and PA H2 with worst-case (coherent) phase.
4. Re-run with real LPF/choke models (WO-C6 + WO-C7) before deciding.
5. If it still fails, compare these fixes, cheapest first. For each, give expected margin, BOM/ES impact and affected requirements: (a) 2f0 trap in the LPF, (b) lower RF level through the switch, (c) a real PIN diode if ES stocks one. STOP for owner decision before applying.

### BOM / vendor models — scope
Get vendor RF models (S2P/SPICE) only for parts in the RF, PLL, loop-filter and REFin paths. DC/bias/logic passives: use generic tolerance only. Do the BOM groups in this order: RF path → PLL/REFin → power → the rest.

### ADI ADF435x software
The owner will confirm separately. Do not install until told. It is not on the critical path, since the register audit already passed.
```

---

# Message 8 — Reviewer: pin-matrix BLOCKED closure (symbol/footprint chain, Nano, SS-23-832C back-feed)

Received: 2026-12-16T09:49:49.394Z


สรุป: รอบนี้ดีขึ้นมาก BLOCKED ทั้ง 58 แถวมาจากชิ้นส่วนแค่ 4 ตัว และเป็นปัญหาการอ่านรูป drawing ไม่ใช่วงจรผิด ปิดได้เร็ว แต่มีจุดที่ agent ยังมองไม่เห็นอยู่สองจุด
1. จุดเสี่ยงจริงอยู่ที่ symbol กับ footprint ไม่ใช่ datasheet
AO3401 (SOT-23) กับ 1N4148W (SOD-123) เป็น package มาตรฐานที่ผิดกันบ่อยที่สุดในขั้น ผูก symbol ↔ footprint ใน KiCad ไม่ได้ผิดเพราะอ่าน datasheet พลาด:

* AO3401: KiCad มี symbol PMOS หลายแบบ (GSD, GDS, SGD …) ถ้าเลือก symbol ผิดตัว ERC และ netlist จะยังผ่านทั้งคู่ แต่บอร์ดจริงต่อขาสลับกัน
* 1N4148W: ต้องยืนยันว่าขา 1 ของ footprint อยู่ด้านแถบ cathode และ symbol ก็ใช้ขา 1 = K เหมือนกัน

ดังนั้นการตรวจที่ถูกต้องคือไล่เป็นสายเดียว: drawing ใน datasheet → ขา symbol → ขา footprint → net
2. สวิตช์ SS-23-832C: ออกแบบให้ไม่ต้องพึ่งคุณสมบัติ break-before-make
ถ้า datasheet ไม่รับประกันเรื่อง break-before-make ความปลอดภัย (ไม่ให้ bench supply จ่ายไฟย้อนเข้าแบต) ไม่ควรขึ้นกับตัวสวิตช์เลย ทางที่ทนทานกว่าคือใส่ Schottky diode-OR (หรือ ideal diode) ให้แต่ละแหล่งไฟจ่ายเข้าโหลดได้ทางเดียว ผลคือเรื่องนี้จะปลอดภัยไม่ว่าสวิตช์ตัวไหน ราคาที่ต้องจ่ายคือแรงดันตกบนเส้นทางแบตราว 0.3 V ซึ่งต้องตรวจกับ UVLO และกับแรงดันขาเข้าต่ำสุดของ MCP1642B การแก้นี้เปลี่ยนแบบวงจร จึงต้องให้ agent ประเมินแล้วหยุดรอคุณตัดสินใจ ถ้าคุณเลือก Configuration A (bench supply อย่างเดียว) เรื่องนี้จะเลื่อนออกไปได้
3. Nano 28 แถว
ให้ใช้ schematic ทางการของ Arduino Nano Rev3 ร่วมกับ datasheet ATmega328P เป็นแหล่งข้อมูลจริง ไม่ใช้รูป pinout แบบ infographic และตรวจละเอียดเฉพาะขาที่ใช้จริง (SPI, D10/LE, D3/OC2B, ขาไฟ, ขาอนาล็อกที่ใช้) ขาที่ไม่ได้ใช้ให้ระบุเป็น NC พร้อมเหตุผล เรื่องบอร์ด MCU ยังไม่ได้ตัดสิน (RK-34) ดังนั้นแถว Nano ทั้งหมดยังต้องผูกเงื่อนไขกับ RK-34 อยู่
4. ให้คุณตรวจด้วยตาเองสัก 5 นาที
agent กำลังจะ render drawing แล้ว "ดูเอง" ซึ่งยังเป็นการตรวจตัวเอง ถ้ามันเก็บภาพที่ crop แล้ววางเทียบกับ footprint ไว้ในโฟลเดอร์ review คุณจะตรวจทั้ง 4 ตัวได้ภายในไม่กี่นาที และนับเป็นการตรวจอิสระจริง
ข้อความส่ง agent:

```markdown
## Review — pin-matrix BLOCKED closure

1. Verify the full chain for each discrete part, not only the datasheet drawing:
   datasheet pin drawing → KiCad symbol pin number/name → KiCad footprint pad number/position → schematic net.
   - AO3401: confirm the symbol variant (GSD/GDS/SGD…) matches the AOS SOT-23 pin assignment and the footprint pads. ERC/netlist cannot catch this.
   - 1N4148W (SOD-123): confirm footprint pad 1 is on the cathode-band side and the symbol's pin 1 = K. Check all 8 instances.
2. Save evidence for owner visual check: for each of the 4 parts, save a cropped render of the datasheet drawing next to a render/screenshot of the KiCad symbol pins and footprint pads, in `hardware/cw_tx/review/pin_evidence/`. Mark these rows "self-checked, pending owner visual confirmation" until I confirm.
3. Nano: source of truth = official Arduino Nano Rev3 schematic + ATmega328P datasheet (cite both). Verify in detail only the pins actually used (SPI MOSI/MISO/SCK, LE/D10, CE, OC2B/D3, KEY_GATE, MUXOUT/LD input, power, any analog inputs). Mark unused pins as intentional NC with a reason. All Nano rows stay conditional on RK-34 (MCU board not decided).
4. SS-23-832C: keep BLOCKED for break-before-make. In addition, evaluate (do NOT apply) a design change that makes back-feed protection independent of the switch: Schottky diode-OR or an ideal-diode controller from ES. Report: ES MPN + datasheet, forward drop at max load, effect on UVLO thresholds and on the MCP1642B minimum input voltage, power loss, and what it does to G6-B1/B2. Then STOP for owner decision. Note: if the owner chooses Configuration A (bench-only, battery DNP), this can be deferred.
```

---

# Message 9 — Owner: pre-compaction checkpoint instruction

Received: 2026-12-16T09:53:28.566Z


Before I compact the context: finish or pause the current sub-task at a safe point, update reports/phaseB_progress.md (done / in progress / exact next step, current commit hash, open owner decisions), run the relevant tests, and commit a checkpoint to wip/design-freeze. Reply "READY TO COMPACT" with the commit hash.


---

# Message 10 — Reviewer/owner: resume confirmed; DR-005 (Configuration A provisional), DR-006 (ADI software approved), SOD-123F check

Received: 2026-12-16 (after context compaction; pasted by the owner)


**สรุป:** compact สำเร็จครับ agent จำได้ครบและจุดที่จะทำต่อตรงกับรายงานล่าสุด สั่งให้เริ่มงานได้เลย จำนวนแถวก็ตรงกัน: AO3401 2 ตัว × 3 ขา = 6 และ 1N4148W 8 ตัว × 2 ขา = 16

มีจุดเดียวที่ควรเพิ่มให้ agent: datasheet ของ Diotec ระบุ package เป็น **SOD-123F** ซึ่งขนาด pad ไม่เท่ากับ SOD-123 ธรรมดา ต้องตรวจว่าใน KiCad เลือก footprint ตรงกับ package นี้

---

## เรื่องที่ต้องตัดสินใจ (คำแนะนำของผม)

| เรื่อง | คำแนะนำ | เหตุผล |
|---|---|---|
| 1. Configuration A | **ใช้เป็นการชั่วคราว** โดยยังวาดวงจรส่วนแบตไว้ใน schematic แต่ตั้งเป็น DNP | ไม่ต้องลบอะไรออก G6 เดินต่อได้โดยไม่ต้องรอ ES/TA และถ้า TA ตอบว่าต้องใช้แบต ก็แค่เปลี่ยนกลับ |
| 2. diode-OR | **ประเมินไว้ แต่ยังไม่ต้องใส่ในแบบ** | เลื่อนได้ถ้าใช้ Configuration A |
| 3. ซอฟต์แวร์ ADI | **อนุมัติ** | ไฟล์ zip จาก analog.com ใช้เวลาไม่มาก และได้การตรวจซ้ำจากผู้ผลิตโดยตรง (ถ้าไม่อยากติดตั้ง ข้ามได้ ไม่กระทบเส้นทางวิกฤต) |
| 4. RK-31 | **ยืนยันแผนตามที่ agent เสนอ** | ตรงกับที่สั่งไว้แล้ว |
| 5. RK-34 | **ถามแล็บก่อนว่ามี Nano 328P ในสต็อกหรือไม่** | ถ้ามีจะปิด RK-34 ได้ทันที ถ้าไม่มีให้คงเงื่อนไขไว้ |

ข้อความยืนยันส่ง agent (ถ้าไม่เห็นด้วยกับข้อไหน ลบหรือแก้บรรทัดนั้นได้เลย):

```markdown
Confirmed. Resume Phase B as stated, starting from 6d6228a.

Addition: 1N4148W (Diotec) is SOD-123F. Verify the KiCad footprint matches SOD-123F pad dimensions from the Diotec drawing (not generic SOD-123), as part of the datasheet→symbol→footprint→net chain.

Owner decisions:
- DR-005: Adopt Configuration A (bench-supply only) PROVISIONALLY for G6. Keep the battery path in the schematic, mark battery-path parts DNP, and add a G6 condition: "battery operation BLOCKED by RK-20 / G6-B1 / G6-B2". Reversible if the TA requires the battery. Record in the change log.
- Diode-OR back-feed: evaluate and document only; do not apply (deferred under DR-005).
- DR-006: ADI ADF435x software install APPROVED from the reported analog.com URL only. Use it as a second cross-check of R0–R5 after the pin-matrix work. Not on the critical path.
- RK-31: plan confirmed as you stated.
- RK-34: owner will check lab stock for a genuine Nano (ATmega328P). Keep all Nano rows conditional on RK-34 until then.

Checkpoint and commit after each sub-task, as before.
```

ระหว่างที่ agent ทำงาน คุณยังมีงานที่ทำเองได้สามอย่าง: **ส่งอีเมลถึง TA**, ถามแล็บเรื่อง Nano และตรวจภาพ pin_evidence ของ AO3401 ตามที่บอกไว้ก่อนหน้า

---

# Message 11 — Reviewer: Phase B checkpoint bb05ff2 (S1-F1 fix now, incoming inspection, NANO-F1/N1, diode-OR deferred, ADI signature)

Received: 2026-12-16 (pasted by the owner mid-turn). The final "Owner visual check" line was the unfilled template, so it is **not** an owner confirmation.

**สรุป:** รอบนี้ agent เจอข้อผิดพลาดจริงที่สำคัญหนึ่งจุด คือ footprint ของสวิตช์ S1 เรียงเลข pad สลับกัน ถ้าทำ layout ไปโดยไม่รู้ บอร์ดจริงจะต่อแบตกับ bench supply ผิดตำแหน่ง นี่คือเหตุผลที่ต้องไล่ตรวจตั้งแต่ datasheet ถึง footprint ให้ agent แก้ footprint นี้ทันทีแม้ส่วนแบตจะเป็น DNP อยู่ก็ตาม ส่วนเรื่อง diode-OR ผมเห็นด้วยว่าให้เลื่อนไว้

(ความเห็นทีละข้อ: S1-F1 แก้ทันที + regression test ตำแหน่งสวิตช์; AO3401/1N4148W ใช้ JEDEC ได้ → PASS WITH CONDITIONS เมื่อเจ้าของยืนยันภาพ, เงื่อนไขตรวจชิ้นส่วนจริงด้วย DMM diode test; NANO-F1 แก้ใน firmware และตรวจว่า SS (D10) เป็น output; NANO-N1 ใส่ใน test plan; diode-OR เลื่อนภายใต้ DR-005 และต้องแก้ UVLO ก่อน; ตัวติดตั้ง ADI ต้องเป็น Verified publisher Analog Devices)

```markdown
## Review — Phase B checkpoint bb05ff2

1. S1-F1: Fix now, do not wait for layout. Create a project-local footprint for SS-23-832C from the manufacturer drawing (pitch 6.5 mm, row spacing 8.2 mm; cite page/figure), with correct pad numbering. Add a regression test that checks, for each switch position (OFF / BENCH / BATT), exactly which nets are connected, using the contact table in the datasheet. Re-render SS-23-832C_chain.png for owner review. Commit.
2. AO3401 / 1N4148W: JEDEC-based pin numbering accepted, conditional on incoming inspection. Mark as PASS WITH CONDITIONS once I confirm the images. Condition: DMM diode test of each part before placement (P-FET body diode: anode = D, cathode = S; 1N4148W band = cathode). Add this step to the hardware test plan (incoming inspection section). Land pattern for SOD-123F: use IPC-7351 calculation, condition for G7.
3. NANO-F1: Fix in firmware now: unused pins (D6, D12/MISO, A1–A5) → INPUT_PULLUP (or OUTPUT LOW where safer; justify). Also verify and cite that D10 (SS) is configured as OUTPUT before enabling SPI master mode, so SPI cannot drop into slave mode. Add a host test for the pin-init table. Commit.
4. NANO-N1: Add to the hardware test plan as an operating procedure (USB connected only during programming, with external supply off, unless proven safe from the Nano schematic).
5. Diode-OR: DEFERRED under DR-005 (owner decision). Record: "If the battery path is reinstated, UVLO hysteresis (G6-B2) must be fixed BEFORE adding diode-OR, because the diode drop collapse at boost shutdown worsens motorboating."
6. ADI installer: before I approve UAC, report the publisher name shown in the file's digital signature (`Get-AuthenticodeSignature` on the installer) and the file's SHA-256. Proceed only if the signer is Analog Devices.

Owner visual check: [AO3401: OK / NOT OK] [1N4148W: OK / NOT OK] [Nano: OK / NOT OK]. SS-23-832C will be checked again after the footprint fix.
```

---

# Message 12 — Owner: visual check of the pin-evidence images

Received: 2026-12-16 (chat, button answer to "What is your visual check result for the AO3401, 1N4148W and Nano images?").

All three OK

Follow-up message, same session (verbatim):

Owner visual check: AO3401 OK, 1N4148W OK, Nano OK

(Interpretation recorded by the agent: AO3401_chain.png, 1N4148W_chain.png and Nano_chain.png confirmed by the owner. Per Message 11 item 2 these rows become PASS WITH CONDITIONS: AO3401 and 1N4148W conditional on incoming inspection TP-IN IN-1/IN-2 (and the SOD-123F land pattern at G7); Nano conditional on RK-34. SS-23-832C is not covered by this confirmation.)

---

# Message 13 — Reviewer: checkpoint 5bd99da, NANO-N2 follow-up, continue Phase B

Received: 2026-12-16 (pasted by the owner mid-turn; the owner's visual check had already arrived as Message 12).

## Review — checkpoint 5bd99da: good work, continue

NANO-N2 follow-up (add before continuing the remaining Phase B tasks):
1. Compute the 5V0-rail current budget in the USB-powered programming state (MCU + LDO + ADF4351 + PA bias + switch driver + anything else on 5V0), using datasheet max values. Compare with the USB limit and the Nano D1 rating (cite). Report the margin.
2. RF safety in USB state: after upload the firmware runs immediately. Either (a) add to TP-0 a mandatory rule "50 Ω dummy load / attenuator on J_ANT whenever USB or any supply is connected", and/or (b) evaluate a firmware safe-start: RF output disabled (R4 safe = 0x00C8241C, KEY_GATE off) until an explicit start condition. Recommend one; do not change firmware without reporting.

Then continue: critical-nets report → WO-B6, B9–B17 → BOM TBD closure (RF → PLL/REFin → power → rest) → Configuration A G6 assessment → clean-worktree regression → Phase B report and STOP.

Owner visual check will be sent separately.

---

# Message 14 — Owner: standing authorization, run to Design Freeze (end of Phase E)

Received: 2026-12-16 (pasted by the owner mid-turn). Recorded as DR-008.

## Standing authorization — run to Design Freeze (end of Phase E)

Goal: complete the remaining work order (Phase B rest → C1–C15 → D layout design → E) in one continuous run, with minimal stops. Follow reports/work_order.md; this message overrides only the stop-point rules below.

### Pre-authorized (decide, record in change log as DR/ECR, continue — do NOT stop)
1. Component value changes inside an existing block that keep the same part family, use ES-stocked parts, and pass all affected tests/simulations.
2. RK-31: if the real-model re-run fails H2 ≤ −46 dBc, apply the cheapest fix that passes: first a 2f0 (293.7 MHz) trap or extra LPF section using ES parts; then reduce RF level through the switch. Re-run C6/C9/C10 and output power. (A PIN diode change needs a stop, see below.)
3. Firmware fixes that do not change Morse content, timing spec, or register plan. Includes adding an RF safe-start (RF output disabled until explicit start), if you recommend it.
4. Documentation, test, model, and tooling fixes. Installing tools from official sources that need no admin rights.
5. Choosing between equivalent ES parts (same function and rating; the better-documented one wins).
6. Layout design decisions (placement, stackup assumptions, trace widths), following datasheet layout guidance.

### Still STOP and ask (batch these: keep working on everything else, then ask all questions together at the end of a phase)
- Any part not available from ES, or any architecture/topology change (including a PIN diode or a different PA/switch topology).
- Anything that affects safety (battery, mains, RF exposure), or a requirement interpretation (R-xx meaning).
- A UAC/admin installer (report the signer + SHA-256 first).
- Hard rules unchanged: no Gerber/drill/position export, no fabrication, no purchase, no merge to master.

### Working rules
- Commit a checkpoint after every sub-task and update reports/phaseB_progress.md (rename it to reports/progress.md when Phase C starts).
- If the context gets large, checkpoint first, then continue (the owner will run /compact when you say "READY TO COMPACT").
- Owner-dependent items (visual checks, TA answers, lab Nano stock) must NOT block other work. Keep them marked pending and continue.
- At the end of Phase E: full regression on a clean worktree, then one final report in Thai containing: status per block and requirement (traceability matrix), every DR/ECR made under this authorization, all BLOCKED / PASS WITH CONDITIONS items, the batched owner questions, and the proposed merge. Then STOP.

---

# Message 15 — Owner review: Phase B closed, Phase C RK-31 in progress

Received: 2026-12-16 (pasted by the owner mid-turn). Agent part verbatim:

## Review — Phase B closed, Phase C RK-31 in progress: continue, add these

1. BOM claim "all 185 parts from ES": state explicitly whether this includes/excludes ADF4351 (ECR-002 exception), DNP battery parts, antenna materials (coax, SMA, ferrite/balun, wire), PCB material/etchant, and the PLL board route. Keep a separate "non-ES / unresolved procurement" list visible in the BOM report.
2. Report all harmonics, not only H2: H2, H3, H4, H5 at J_ANT, each vs −40 dBc (and vs the −46 dBc design target). Note that the choke SRF (~440 MHz typ.) ≈ 3f0 (440.55 MHz); include both SRF corners.
3. Diode TT range: cite the DS-05 trr test conditions (IF, IR, recovery current) and the trr→TT formula used. State which TT end is worst for H2 (expected: short TT, less PIN-like) and justify that the sweep covers it.
4. LPF fit from S2P: report the fit error (|S21| dB and phase) at f0, 2f0, 3f0. If the error at 2f0 or 3f0 is > 1 dB, use the S2P directly (e.g. Qucs-S harmonic-balance/S-parameter path) or refit.
5. ECR-011 RF_ARM: add the arming step to every RF-transmitting procedure (TP-1A, TP-1B, TP-2) and the demo checklist. Confirm jumper debounce in firmware, and confirm that with the jumper absent at boot, RF stays disabled (host test).

Continue with the standing authorization. Q-B1–Q-B5 will be answered separately.

(Owner-side note in the same paste: the owner will download the ADI zip manually from the EVAL-ADF4351 page on analog.com if the agent cannot, and place it in the folder the agent names.)

---

# Message 16 — Owner review: RK-31 in progress

Received: 2026-12-16 (pasted by the owner mid-turn). Verbatim:

## Review — RK-31 in progress

1. Design corner: use the layout-degraded LPF rejection (33.1 dB at 2f0) as the pass/fail corner, not 34.9 dB. Layout does not exist yet. Note: −12.4 dBc − 33.1 dB = −45.5 dBc already fails −46 dBc with the TI card.
2. The TI card (TT 25.9 ns) is the most PIN-like case and likely the BEST case for H2, not the worst. Do not report −47.8 dBc as representative; report the worst over the full TT × CJO sweep.
3. If the result fails (expected), apply the fix under DR-008 item 2. Preferred: convert part of LPF-C7 to an elliptic (Cauer) section with a transmission zero at 2f0 (293.7 MHz), instead of a separate trap. Requirements:
   - Monte Carlo with actual ES part tolerances (L and C). The notch shifts about ±2.5% for ±5% L. Pass criterion must hold across the MC spread: H2 ≤ −46 dBc at the 33.1-dB-equivalent layout corner, ≥ 95% yield.
   - Use S2P/vendor models for the new parts (SRF of the new inductor must be well above 2f0).
   - Report IL at f0 (impact on output power and the min-power corner), H3–H5, and the return loss at f0.
   - Re-run C9 (OBW/envelope) if the filter group delay changes.
4. Record as ECR, update BOM via gen_bom.py, re-run full regression, commit.

Answers to Q-B1–Q-B5 are in the owner's separate message.

---

## Message 17 (2026-12-17) — Owner answers Q-B1 to Q-B5, and review items for WO-C1

## Owner answers — Q-B1 to Q-B5

- Q-B1: DR-006 CANCELLED. The register audit (43 fields PASS) is sufficient; no ADI installer. Record the cancellation. (If the owner later places the zip in C:\Users\ACER\tools\adi_download\, treat it as optional.)
- Q-B2: ACCEPT DS-16 for G6. Change the 8 S1 rows to PASS WITH CONDITIONS; condition = TP-IN IN-3 continuity test on received parts before soldering.
- Q-B3: Lab Nano check is pending. Keep RK-34 and all Nano rows conditional. Do not block other work.
- Q-B4: ACCEPTED with conditions: (1) clear +/− polarity marking on the silkscreen at the bench terminal; (2) verify Q_REV1 ratings against max bench voltage and the current-limit setting, citing the datasheet; (3) TP-0 must require setting the bench current limit before connecting. Record as DR.
- Q-B5: SKIPPED. The USB budget margin is insensitive to the FT232R current. Keep the assumed value, labelled as assumed.

## Additional review items (for WO-C1)
1. RK-30: do DC-bias derating FIRST in C1. Use the manufacturer's DC-bias curve for the exact 47 µF MPN at 5 V (and temperature). Recompute the input-filter resonance and the optimal damping R (≈ √(L/C_eff)). If 0.15 Ω is no longer appropriate, select a new ES value under DR-008.
2. 0.15 Ω stock is only 40 pcs: add an ES alternate (e.g. a parallel pair giving the same value and power rating) to the BOM.
3. For the notch-setting parts (33 nH, 9.0 pF), add manufacturer datasheets confirming the tolerance codes to MANIFEST (ES pages alone are not sufficient evidence).

Owner also noted: G6-B4 (G6 approval) is needed before Phase D; owner will review `reports/G6_config_A_assessment.md`. TA email still to be sent by the owner.

---

## Message 18 (2026-12-17) — Review: Q-B decisions and RK-30 data accepted; two additions

1. Bench input overvoltage (safety, under Config A the bench supply is the main source): a mis-set supply (5 V or 12 V are common lab settings) would exceed the MCP1642B max input (cite DS-02 abs-max) before reaching the Q_REV1 Vgs limit. Evaluate, without applying, an overvoltage protection using ES parts, e.g. TVS/Zener clamp + PTC or fuse (crowbar) at the bench input. Report: clamp voltage vs MCP1642B abs-max and vs 4.2 V max operating, fault current and PTC trip time, power ratings, effect on normal operation (leakage at 4.2 V). Also add "3.0–4.2 V MAX" silkscreen marking at the bench terminal (documentation-level, apply). The protection circuit itself is a safety-related design change → STOP for owner decision after the evaluation (batched with the other questions is fine).
2. RK-30 sweep: include the ferrite bead (BLM18PG121SN1) DC-bias behaviour at the actual rail load current (Murata data), not only its small-signal L. Also check the bead + C_RFI1 (derated 4.8 µF) resonance (~100 kHz estimate with 0.5 µH) in addition to the input-filter resonance. Pass criterion: no peaking above the boost/LDO stability limit, and ripple at the ADF4351 supply within the WO-C2 ripple→spur budget.

Continue as planned after the regression finishes.

---

## Message 19 (2026-12-17) — Owner decision Q-C1: Option B APPROVED in principle, with conditions

Apply Option B (series cut-off) under these conditions, then report:
1. Threshold window: set the trip threshold around 5.0 V (not 4.3 V). Show with zener tolerance, knee behaviour at the actual bias current, transistor Vbe spread and temperature that: (a) no trip at 4.2 V + bench tolerance; (b) guaranteed cut-off below 6.0 V minus margin (LP3470 abs-max, DS-07 §6.1). Choose the ES zener/divider to meet this.
2. Hot-plug transient: simulate connecting a supply already set to 5.5, 6, 9 and 12 V (fast edge, realistic cable inductance). Peak VIN_SYS must stay < 6.0 V at all times, including before the FET turns off. Include the downstream capacitance.
3. Vgs limits: show |Vgs| ≤ rating (DS-11) for BOTH AO3401 (Q_REV1 and the new cut-off FET) at up to 12 V input. Add gate zener clamps if needed.
4. Define the protected range explicitly (e.g. −12 V to +12 V including reverse polarity with Q_REV1). State what happens above it, and add that statement to TP-0 and the silkscreen note.
5. ES parts only; record as ECR; update schematic/netlist/BOM; tests + regression.

## Process note
The 45-min regression caught a missed header regeneration only after commit. Add a fast pre-commit check script (headers, netlist, pin matrix, unit tests; a few minutes) and run it before every checkpoint commit. Keep the full regression for phase ends and major ECRs.

RK-30 / ECR-015: accepted. The change to criterion (c) was disclosed and justified. Keep the bead DC-bias corners labelled ASSUMED.

Owner note: approve G6 after the Q-C1 ECR is in; the owner will review `reports/G6_config_A_assessment.md`. TA email still pending.

---

## Message 20 (2026-12-17) — Owner decision G6-B4: CONDITIONAL APPROVAL (Configuration A)

G6 = PASS WITH CONDITIONS for Configuration A is approved, and takes effect automatically when ALL of the following are met and recorded:
1. WO-C1: no UVLO restart cycling on bench supply. The path impedance must include lead resistance + Q_REV1 + Q_OV1 Rds(on) (at actual Vgs) + PTC resistance, with the PA key-down load step, at the bench setpoint range below.
2. ECR-016 follow-ups pass: normal start-up at 3.7/4.0/4.2 V (Q_OV1 turns on, boost starts, timing reported) and slow-ramp 0→12→0 V (cut-off < 6.0 V, clean recovery, no oscillation).
3. Document fixes in G6_config_A_assessment.md:
   - Make the bench range consistent everywhere (TP-0, silkscreen LR-01, B2): setpoint 4.0 V, allowed 3.7–4.2 V at the board. Justify against the 3.08 V UVLO threshold.
   - Complete the truncated "Protection and battery" row.
4. R-10 "No modules": quote the exact R-10 wording from the course source and confirm that an Arduino Nano is permitted. If the wording is ambiguous, mark R-10 PASS WITH CONDITIONS (pending TA confirmation), and add this question to reports/ta_insted_questions_draft.md.

If any item fails, the approval is void: STOP and report.
When all pass: record G6-B4 as approved (DR entry, date, conditions carried to G7 as listed in §3), then continue with Phase C. Phase D (layout) may start only after G6-B4 is recorded AND Phase C is complete, per the work order.

Owner note: the R-10 / Nano question should be added to the TA email and sent soon.

---

## Message 21 (2026-12-17) — Owner decisions: G6-B4 conditional approval (restated) + DR-014

### G6-B4 — CONDITIONAL APPROVAL (Configuration A)
G6 = PASS WITH CONDITIONS for Configuration A is approved. It takes effect automatically when ALL of the following are met and recorded:
1. WO-C1: no UVLO restart cycling on bench supply. Path impedance = lead resistance + Q_REV1 + Q_OV1 Rds(on) (at actual Vgs) + PTC resistance, with the PA key-down load step, over the bench setpoint range below.
2. ECR-016 follow-ups pass: normal start-up at 3.7/4.0/4.2 V (Q_OV1 turns on, boost starts, timing reported); slow ramp 0→12→0 V (cut-off < 6.0 V, clean recovery, no oscillation).
3. Document fixes in G6_config_A_assessment.md: bench range consistent everywhere (TP-0, silkscreen LR-01, B2): setpoint 4.0 V, allowed 3.7–4.2 V at the board, justified against the 3.08 V UVLO threshold. Complete the truncated "Protection and battery" row.
If any item fails, the approval is void: STOP and report. When all pass, record G6-B4 as approved (DR entry, date, conditions carried to G7), then continue Phase C. Phase D starts only after G6-B4 is recorded AND Phase C is complete.

### DR-014 — proceed without TA/INSTED answers
- R-10: an Arduino Nano is PERMITTED (owner decision). Mark R-10 PASS.
- Do not wait for TA/INSTED answers on any item. For each open TA question, record the owner-chosen working assumption in reports/owner_assumptions.md (question, assumption, rationale, affected requirements/tests) and proceed.
- Items an owner decision cannot settle (missing numbers, not permissions):
  - R-09 link budget: use conservative, clearly labelled ASSUMED values (low station antenna gain, high feed loss, conservative receiver sensitivity; cite any generic source used). Report the margin and break-even values. Status PASS WITH CONDITIONS at most; never PASS on assumed data.
  - RTL-SDR max input (Stage 1b safety): assume a conservative limit, and require enough fixed attenuation in TP-1B to keep the receiver input well below it at max transmit power (+10 dBm). Document the attenuator value.
  - Rise/fall 5 ms definition, OBW99 method, Morse timing tolerance, key-off criterion: use the strictest reasonable interpretation, and design/test to it.
- Keep the TA email draft in the repo for reference only; no owner action is required on it.

---

## Message 22 (2026-12-17) — Owner answer Q-G6-1

"Range 3.8–4.2 V + leads": options (b) + (a). Bench setpoint 4.0 V, allowed range **3.8–4.2 V at the board**, and the
TP-0 test-lead constraint (lead loop resistance ≤ 0.2 Ω including terminals; no PTC in the bench path, as designed).

---

## Message 23 (2026-12-17) — Owner decision Q-G6-1, options (a) + (b) (detailed)

1. (b) Bench range changed to 3.8–4.2 V at the board, setpoint 4.0 V. Update TP-0, silkscreen LR-01, G6 assessment B2, owner_assumptions and any other reference consistently.
2. (a) In TP-0, replace the lead-resistance requirement with a practical check: during key-down transmission (PA at full drive), the voltage measured at the board's bench terminals must be ≥ V_min_board, where V_min_board is derived from WO-C1 with margin. Also state: no PTC/fuse in the bench leads, and the max total loop resistance the design tolerates at 3.8 V (from simulation), for reference.
3. Re-run WO-C1 over the new range (3.8/4.0/4.2 V × leads 0.1–0.3 Ω, no PTC, hot corner). Keep the PTC rows as an informational stress table only.
4. Note in TP-0: the boost may restart once while the supply passes ~3.5 V during a slow ramp-up. This is expected and harmless; set the voltage before connecting (step 0).
5. Battery-path backlog (DR-007): add (i) UVLO hysteresis fix, (ii) hold-up capacitance, (iii) lower-threshold supervisor variant, as items to evaluate before any battery reinstatement. Cell internal resistance + PTC will make cycling worse than these bench results.

If the re-run passes: G6-B4 conditions 1–3 are met → record G6-B4 APPROVED (PASS WITH CONDITIONS, Configuration A) with date and carried conditions, then continue Phase C (C8, C9, C10…). If it does not pass: STOP and report.

## Message 24 (2026-12-17) — Two checks before recording G6-B4

1. TP-0 practical check: a DMM cannot reliably measure ≤ 0.2 Ω (lead resistance and resolution are of the same order). Make the PRIMARY acceptance check: "During key-down at full PA drive, the voltage at J_BENCH1 terminals ≥ V_min_board", with V_min_board derived from WO-C1 with margin. Keep the loop-resistance figure as reference only (or specify a 4-wire / voltage-drop-at-known-current method if you keep it).
2. Time-step validity: the boost start-up surge and key-down step are fast events. With the coarser step, either (a) limit the max step only around the fast events (boost enable, key-down edges), or (b) split the slow 0→12→0 V ramp into its own simulation and keep the fine step for the UVLO-cycling cases. Show convergence: the minimum VIN_SYS at the worst pass case changes by < 5 mV when the max step is halved. Only then record G6-B4.

---

## Message 25 (2026-12-17) — Owner review after DR-015 (pasted before compaction)

G6 approval (DR-015) acknowledged. Addition for TP-0 (to do after compaction): the key-down voltage criterion (drop ≤ 0.07 V) needs a steady carrier long enough for a DMM reading. Confirm the firmware has a continuous-carrier test mode (into a 50 Ω dummy load, requires RF_ARM). If it does not, add one under DR-008 item 3 (with host tests) and reference it in TP-0.

Lesson carried forward: for every simulation with fast events (C8 key-off edges, C9 envelope, C10), show time-step convergence before reporting PASS.

## Message 26 (2026-12-17) — Requirements for the continuous-carrier test mode

1. Auto-timeout: carrier stops automatically after a fixed time (e.g. 60 s) and returns to the safe state. Restarting requires RF_ARM again. Add a host test.
2. Build guard: a build with this mode enabled must emit a build-time warning (same mechanism as the uncalibrated-envelope warning), and BUILD_INFO must record the mode. The default/demo build must have it disabled. Add a test that the default build excludes it.
3. Thermal: include the 100%-duty continuous-carrier case (for the timeout duration) in WO-C11 for the PA (2SC3355), LDO and boost, in addition to the normal Morse duty cycle.

## Message 27 (2026-12-17) — Process note
DR-013 says run precommit_check before every commit. Either run it for documentation-only commits too (35 s), or record an explicit exception rule in DR-013 and follow it consistently. → Decision recorded: no exceptions (DR-013 clarified).

## Message 28 (2026-12-17) — Notes while continuing (pasted mid-task)

1. BOM single source of truth: bom/bom.csv still has 45 "TBD" fields, while bom/bom_from_schematic.md (gen_bom.py) passes ES-only. Make ONE file authoritative, generated from the schematic. Either regenerate bom.csv from the same source, or mark it DEPRECATED (header line + README) and remove it from any procurement reference. The remaining TBD datasheet-detail fields must be listed in the open-items report, not hidden in a legacy file. Add a regression check that the two cannot diverge.

2. Key-off RF disable via R4 DB5 (second isolation mechanism):
   - Sequence: write R4 with RF out OFF only after the envelope ramp-down has fully completed (switch fully off). Write RF out ON, then wait a settle time, then start the ramp-up. Never toggle DB5 while the switch is conducting.
   - Measure/simulate or bound the VCO frequency transient (load pulling) when the output stage turns on. Choose a settle time so the carrier is within tolerance before ramp-up. Cite datasheet data if available; otherwise mark it ASSUMED and add a hardware check (TP: close-in spectrum at element start).
   - Timing budget at 20 WPM: shortest key-off gap (60 ms) ≥ SPI write time + settle + ramp-down/up. Report the budget.
   - Confirm MTLD/lock-detect is not affected, and re-run C8/C9 (key-off and OBW) with this sequence, showing time-step convergence.

## Message 29 (2026-12-17) — Before/with C10 (after compaction)

Read reports/progress.md, reports/work_order.md and git log -5, state the resume point in Thai, then continue without waiting. Before/with C10:

1. Regression hygiene: the regression run marks the tree "+dirty" because simulators rewrite committed result files. Change this so the regression writes only to its archive (git-ignored) and COMPARES regenerated results against the committed ones (byte-identical, or within a stated numeric tolerance per file). Updating committed results must be a separate explicit command (e.g. tools/update_results.py), never a side effect. A clean-worktree regression must end with an unchanged tree. Record as ECR.
2. Loop filter: re-run ADIsimPLL (or the independent cross-check if ADIsimPLL cannot be scripted, with the owner doing a manual run if needed) with the snapped ES loop-filter values. Report phase margin, bandwidth, lock time and phase noise vs the original 61.1° / 18.7 kHz design. Use the snapped values as nominal in the C10 loop-filter Monte Carlo.
3. Keying sidebands (C9 addendum): with the minimax LUT, report the keying-sideband level (max-hold, RBW 100 Hz) at ±2.5, ±5 and ±10 kHz offsets relative to the carrier, for all three switch models, vs −40 dBc.
4. Run the full regression on f83506c (or the next checkpoint) before closing C10.

Then C10: Monte Carlo for LPF-C7E (qucsator), BPF, PA bias and loop filter, ≥ 95 % yield, actual ES tolerances.
