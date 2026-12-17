# cw_tx firmware — FW 0.1.0

The controller firmware for the 146.850 MHz CW transmitter. It runs on an Arduino Nano (ATmega328P, 5 V, 16 MHz), which is the **only MCU** in the design. It programs the ADF4351 over SPI, waits for PLL lock, and keys `DE INSTED HELLO K` at 20 WPM with a raised-cosine envelope of about 5 ms.

This is an educational prototype. It is not flight software.

| Item | Status |
|---|---|
| Source and generated headers | Written 2026-12-15 |
| Compile, arduino-cli 1.6.0 / arduino:avr 1.8.8 | **PASS**: 0 warnings in sketch code (see [BUILD_INFO.md](BUILD_INFO.md)) |
| Host tests (`firmware/tests`) | **PASS**. Header checks plus a Python port of the scheduler. CALCULATED, not measured |
| Scheduler executed as C++ on the host | **NOT RUN**: no host C/C++ compiler is installed (`g++`, `gcc`, `clang` and `cl` are all absent) |
| Upload to hardware, logic-analyser timing (TP-FW) | **NOT RUN** |
| Fault injection on hardware (no lock, lock loss, jumper removal) | **NOT RUN** |
| RF envelope, OBW and key-off leakage | **NOT RUN**: needs the RF switch hardware |
| Nano variant (new Optiboot or old bootloader) | **OPEN**. Both FQBNs compile to the same application image |

Uploading to hardware needs human approval. **Never upload a build that can enable RF unless the RF output is terminated into a rated load or attenuator.** A normal-mode build only enables RF when the RF_ARM jumper is fitted.

## 1. Files

| File | Content |
|---|---|
| `cw_tx/cw_tx.ino` | State machine, power check, table self-test, LED and optional serial status |
| `cw_tx/config.h` | Version, compile-time options, pin map, timing constants |
| `cw_tx/cw_hal.{h,cpp}` | Reset-safe `.init3` pin setup, Timer1 4 kHz tick ISR (scheduler output and lock monitor), Timer2 PWM, emergency off |
| `cw_tx/cw_scheduler.{h,cpp}` | Morse/envelope scheduler core. Plain C++ with no AVR registers |
| `cw_tx/adf4351.{h,cpp}` | Hardware-SPI driver, programming sequence, RF enable/disable, CE |
| `cw_tx/adf4351_regs.h` | **GENERATED**: R0–R5, RF-on and safe R4, init sequence |
| `cw_tx/morse_table.h` | **GENERATED**: message element sequence (PROGMEM) and its SHA-256 |
| `cw_tx/envelope_table.h` | **GENERATED**: raised-cosine ramp table |
| `tools/gen_headers.py` | Header generator. It imports `calculations/adf4351_registers.py` and `morse_timing.py`, and cross-checks `calculations/output/*.json` |
| `tools/scheduler_model.py` | Python port of `cw_scheduler.cpp` that uses tables parsed from the headers. Writes `validation/scheduler_model_timing.json` |
| `tests/` | pytest suite |
| `BUILD_INFO.md` | Toolchain, flags, sizes, hex SHA-256 |

None of the register words or Morse data are typed by hand. A test fails if any 32-bit hex literal, register word or message text appears in the non-generated sources.

## 2. Pin map (PROPOSED — differs from ICD P0.1 for KEY; see §10)

| Signal | Nano pin | AVR | Dir | Reset/boot state (firmware) | Required external part | Note |
|---|---|---|---|---|---|---|
| ADF4351 CLK | D13 (SCK) | PB5 | out | low | translator 5 V→3.3 V | hardware SPI, 1 MHz. The on-board Nano LED on D13 flickers during SPI writes |
| ADF4351 DATA | D11 (MOSI) | PB3 | out | low | translator | Timer2 OC2A is **never** connected (it shares D11) |
| (MISO) | D12 | PB4 | in | — | — | reserved by the SPI peripheral; not connected |
| ADF4351 LE | D10 (SS) | PB2 | out | low | translator + **pull-down** | latches on the rising edge. Kept an output so the SPI stays master |
| ADF4351 CE | D9 | PB1 | out | low | translator + **pull-down** | low = powered down |
| ADF4351 LD (digital lock detect) | D2 | PD2 | in, **no pull-up** | input | 3.3→5 V buffer + **pull-down** on the buffer output | V_IH(min) = 0.6·VCC = 3.0 V, so 3.3 V directly is marginal. Pull-down means "disconnected = unlocked" |
| ADF4351 MUXOUT (optional) | A0 | PC0 | in | input | buffer | used only with `CW_USE_MUXOUT_LD=1` (both LD and MUXOUT must be high) |
| ENV_PWM (envelope control) | D3 | PD3 (OC2B) | out | low | **pull-down**, ≥ 2nd-order RC/active LPF to the PIN-diode driver | Timer2 fast PWM, 62.5 kHz, 8-bit |
| KEY_GATE (RF switch / PA gate) | D4 | PD4 | out | low | **pull-down** | high while the envelope is ramping or on |
| KEY_REF (timing test point) | D5 | PD5 | out | low | — | nominal key command = golden edges. Probe it with the logic analyser for TP-FW |
| STATUS LED | D7 | PD7 | out | low | LED + resistor | off = init or complete; slow blink = safe test running; steady = RF armed and running; 4 Hz = FAULT |
| RF_ARM jumper | D8 | PB0 | in, pull-up | pull-up | jumper to GND | **Safe-start (ECR-011): RF is armed only after the jumper is seen open and then fitted since boot.** Fitted at boot (reset, upload, brown-out) = SAFE TEST. Opening it while armed → FAULT |
| Serial (optional) | D0/D1 | — | — | input | — | only with `CW_SERIAL_STATUS=1` (default off) |

Timer usage:
- Timer0 is left to Arduino `millis()`, which the state-machine timeouts use.
- Timer1 runs in CTC mode at a 4 kHz tick and drives all keying.
- Timer2 runs fast PWM on OC2B for the envelope.

D5/D6 (Timer0 PWM), as the ICD proposed, are not used for the envelope. Retuning Timer0 would break `millis()`, and 980 Hz PWM is too slow for a ~1 kHz-bandwidth envelope filter.

## 3. State machine

```
            reset / power-up (.init3: CE, LE, SPI, KEY_GATE, ENV, KEY_REF driven LOW)
                 │
            ┌────▼─────┐ RF_ARM: seen open since boot AND now fitted (5 samples each) → NORMAL, else SAFE_TEST
            │ SAFE_OFF │
            └────┬─────┘
            ┌────▼────────┐ wait 200 ms (rails/TCXO); VCC (bandgap) 4.2–5.8 V; Morse table self-test
            │ POWER_CHECK ├──── fail ───────────────────────────────────────────┐
            └────┬────────┘                                                      │
            ┌────▼────────┐ CE low: pre-load R5..R0 (safe R4) → CE high → 1 ms →  │
            │ PLL_PROGRAM │ R5, R4(RF OFF, MTLD), R3, R2, R1, R0                  │
            └────┬────────┘                                                      │
            ┌────▼──────┐ LD high for 10 ms continuously?                        │
            │ WAIT_LOCK ├──── no within 100 ms (NORMAL, or SAFE + REQUIRE_LOCK) ─┤
            └────┬──────┘ yes → NORMAL: write R4 (RF ON); arm lock-loss monitor  │
            ┌────▼──┐  20 ms settle (lock must hold)                             │
            │ READY ├──── LD low ≥ 1 ms (ISR) ───────────────────────────────────┤
            └────┬──┘                                                            │
            ┌────▼─────┐ ISR scheduler: KEY_UP (lead-in gap) ⇄ KEY_DOWN ...      │
            │ TRANSMIT ├──── LD low ≥ 1 ms (ISR) / RF_ARM opened / tick stall ───┤
            └────┬─────┘ CW_REPEAT=1: repeats forever (gap = CW_GAP_UNITS)       │
            ┌────▼─────┐ (CW_REPEAT=0) R4 RF OFF, CE low                    ┌────▼──┐
            │ COMPLETE │                                                    │ FAULT │ latched until reset:
            └──────────┘                                                    └───────┘ KEY/ENV low, CE low, LED 4 Hz
```

Mapping to Master Brief §13:
- OFF = SAFE_OFF
- INITIALIZING = POWER_CHECK + PLL_PROGRAM
- PLL_LOCK_WAIT = WAIT_LOCK
- READY, TRANSMIT and FAULT keep their names.

### Continuous-carrier TEST build (ECR-017, owner Messages 25/26)
`-DCW_TEST_CARRIER=1` replaces the Morse message by ONE steady key-down of `CW_TEST_CARRIER_S` seconds (default 60, max 60) between the normal raised-cosine ramps, for the TP-0 step 0 key-down voltage check and C11 thermal checks, **into a 50 Ω dummy load only**. RF is still armed only by the RF_ARM safe-start (open → fitted). After the timeout the firmware returns to the safe state (RF disabled, CE low); another carrier needs RF_ARM open → fitted again. The build prints a `#warning`, the serial banner reports `BUILD TEST_CARRIER`, and BUILD_INFO records it. The default/demo build has `CW_TEST_CARRIER = 0` (host test; hex unchanged).

## 4. Fault handling

| Code | Fault | Detected by | Response | Latency |
|---|---|---|---|---|
| 1 | VCC outside 4.2–5.8 V (internal bandgap, ±10 % uncalibrated) | POWER_CHECK | FAULT (CE was never raised) | — |
| 2 | Morse table self-test failed (sum ≠ 129, key-down ≠ 57, alternation, unit values) | POWER_CHECK | FAULT | — |
| 3 | No stable lock within 100 ms | WAIT_LOCK | FAULT. The RF-on R4 was never written | ≤ 100 ms |
| 4 | Lock lost in READY or TRANSMIT (LD low for 4 consecutive ticks) | Timer1 ISR | **in the ISR**: CE low, KEY_GATE/ENV/KEY_REF low, scheduler stopped | 1.0–1.25 ms |
| 5 | Tick ISR not advancing for > 50 ms | main loop | FAULT | ≤ 50 ms |
| 6 | RF_ARM jumper opened while armed | main loop | FAULT | one loop pass |
| 7 | Invalid state (defensive) | main loop | FAULT | — |
| 8 | Carrier test build only (ECR-017): carrier still on 2 s after `CW_TEST_CARRIER_S` | main loop | FAULT (backstop; the ISR scheduler normally ends the carrier) | ≤ timeout + 2 s |
| — | Main loop hang | watchdog (500 ms) | MCU reset → pins Hi-Z → external pull-downs → RF off | ≤ 500 ms |

The FAULT state is latched. It is left only by reset or power cycle; there is no automatic retry. In FAULT the main loop keeps serving the watchdog, so the part stays in FAULT rather than resetting.

On lock loss the ADF4351 MTLD bit (R4 DB10) also mutes RF inside the synthesizer, which gives a second, independent layer of protection. The emergency cut-off is a hard cut with no ramp. A key click in a fault is accepted.

**Reset/bootloader window.** From reset until `.init3` runs (a few µs), and for the whole bootloader time (about 1–2 s on the old bootloader, shorter on Optiboot), all pins are high-impedance. The safe state therefore relies on **external pull-downs** on CE, LE, KEY_GATE and ENV_PWM, plus a pull-down on the LD buffer output. Firmware cannot cover this window. This is hardware requirement HW-FW-1 (§10).

**Watchdog and old bootloader.** The ATmega328 "old bootloader" does not clear the watchdog after a WDT reset, so it can boot-loop. In that loop the pins stay high-impedance, so it is RF-safe, but the board does not recover until power-cycled. To disable the watchdog, build with `-DCW_USE_WATCHDOG=0`.

There is no antenna, VSWR, battery or PA sensing. The firmware does **not** claim to detect a load. The only feedback it has is lock detect, plus VCC measured against the internal bandgap.

## 5. ADF4351 SPI interface and register sequence

**Bus.** ATmega328P hardware SPI:
- master, mode 0 (CPOL = 0, CPHA = 0; ADF4351 clocks data on the CLK rising edge);
- MSB first;
- f_SCK = 16 MHz / 16 = **1 MHz** (period 1 µs, far slower than the datasheet minimum CLK period).

The SPI library is not used, because `SPI.begin()` can drive SS (LE) high and latch garbage.

**Word.** Each 32-bit word goes out as 4 bytes, MSB first, with LE low throughout. Then:
- wait 2 µs (t6, LE setup after the last CLK, ≥ 20 ns, plus translator delay);
- LE high for 2 µs (t7, pulse width ≥ 20 ns);
- LE low;
- wait 2 µs before the next word.

The 3 control bits (DB2:0) of each word select the register. The interrupt-driven tick may stretch the gaps between bytes; that is harmless.

**Sequence** (`ADF4351_INIT_SEQ`, generated):
1. CE low. Write R5, R4_RF_OFF, R3, R2, R1, R0 (a pre-load while powered down; harmless if ignored).
2. CE high, wait 1 ms.
3. Write R5, R4_RF_OFF, R3, R2, R1, R0 again. R0 goes last because it starts VCO band select.
4. Wait for LD high for 10 ms, with a 100 ms timeout.
5. NORMAL mode only: write **R4_RF_ON**.
6. COMPLETE: write R4_RF_OFF, then CE low.

Current words (parameter revision P0.2, CALCULATED / PROVISIONAL; see `adf4351_regs.h`):

| Reg | Word | Key fields |
|---|---|---|
| R5 | 0x00580005 | LD pin = digital lock detect |
| R4 (safe) | 0x00C8241C | RF divider /16, band-select div 128, **MTLD = 1, RF_EN = 0**, +5 dBm power code |
| R4 (RF on) | 0x00C8243C | same, with RF_EN = 1. A test and a `static_assert` check that **only DB5 differs** |
| R3 | 0x000004B3 | clock divider 150 |
| R2 | 0x19004E42 | MUXOUT = digital LD, RDIV2 = 1, R = 1 (ECR-005), CP code 7, PD polarity positive |
| R1 | 0x000080A1 | phase 1, MOD = 20, prescaler 4/5 |
| R0 | 0x00490088 | INT = 146, FRAC = 17 → 2349.6 MHz / 16 = **146.850000 MHz** (f_PFD 16 MHz) |

**Fixed output power.** The power code is part of the generated words. No runtime path changes it. The only runtime R4 change is DB5 (RF enable), enforced at compile time.

**RF safe-start (ECR-011, owner Messages 13–14).** The firmware never arms RF straight after a reset, an upload or a brown-out. To transmit: power up (or reset) with the RF_ARM jumper **open**, wait for the slow blink (SAFE TEST), then **fit** the jumper. The firmware stops the safe-test run, powers the PLL down and restarts in NORMAL. If the jumper is already fitted at boot, the board runs SAFE TEST until the jumper is removed and fitted again. Host checks: `firmware/tests/test_firmware_safe_start.py` (model + source structure); bench check: TP-0 step 5.

**Safe test mode** (RF_ARM jumper open or not yet armed, or `-DCW_FORCE_SAFE_TEST=1`):
- The PLL is programmed with the safe R4, and the RF-on word is never written. In a `CW_FORCE_SAFE_TEST=1` build, that word is not even referenced.
- Lock is observed but not required, unless `CW_SAFE_REQUIRE_LOCK=1`, which is the bench fault-injection build for lock timeout and lock loss without RF.
- KEY_REF, KEY_GATE and ENV_PWM run the normal Morse timing.

## 6. Morse timing

**Source.** `morse_table.h` is generated from `calculations/morse_timing.py`:
- 69 elements, 129 units, 57 key-down units;
- SHA-256 `f692c66b…8b9668`, identical to `morse_golden_20wpm.json`.

**Speed.** `CW_WPM` defaults to `MORSE_WPM_DEFAULT` = 20. It is compile-time only, and `static_assert(CW_WPM <= 60)` enforces the limit. A build with `-DCW_WPM=61` fails with "CW_WPM above 60 WPM is refused (R-03)".

**Timebase.** Timer1 CTC, 16 MHz / 8 / 500 = **4000 Hz** (250 µs tick), from the Nano crystal or resonator. Accuracy is that of the clock source (not measured). It does not depend on `millis()` or `delay()`, and serial or loop activity cannot stretch elements.

**Boundaries.** Boundaries are computed from absolute cumulative units:
`t(u) = round(u · 1200/WPM ms) = (u·4800 + WPM/2) / WPM ticks`.
There is no accumulated drift. Wherever 4800/WPM is an integer (20 WPM = 240 ticks per unit; also 60, 48, 40, 30, 25 …) the edges equal the golden reference **exactly**. At other speeds each edge is within ±0.125 ms.

**Frame.** Each transmission is [gap of `CW_GAP_UNITS` = 7 units, key up] + message.
- With `CW_REPEAT=1` (default) the frame repeats. The period is (7 + 129) units = 8.16 s at 20 WPM.
- With `CW_REPEAT=0` a final 7-unit gap is sent, then COMPLETE.

The repeat gap length is **OPEN** (a TA or decoder choice).

**Output timing.** The ISR first writes the outputs that were computed in the previous tick, then computes the next ones. The latency is therefore constant (one tick plus a few µs of ISR entry). Jitter comes only from interrupt nesting with the Timer0 or UART ISRs: a few µs (estimated, not measured).

## 7. Envelope timing (convention)

**Convention.** A raised-cosine ramp of **5.0 ms total (0→100 %)**, 20 ticks of 250 µs, is centred on every nominal key boundary. It starts 2.5 ms (10 ticks) before the boundary and ends 2.5 ms after it.
- Sample k is 255 · ½(1 − cos(π(k+½)/20)). The table is symmetric (e_k + e_{19−k} = 255), so the **50 % point is exactly at the golden edge**.
- Every element measured 50 %-to-50 % is exactly its nominal length, and the total message length is unchanged. Nothing is added to the symbols.
- The 10–90 % rise of this shape is 0.59 × 5 ms = **2.95 ms**. This matches the "total 5 ms" case of `reports/keying_trade_study.md`.
- If the TA settles A-14 as "10–90 % = 5 ms", set `cw.rise_fall_time_ms` (the total) to 8.47 ms and regenerate. The ramp then becomes 34 ticks, still shorter than one 60 WPM unit (80 ticks).

**Fitting at 60 WPM.** At 60 WPM a dot is 80 ticks: a 10-tick ramp tail, a 60-tick plateau, then a 10-tick ramp head. A static_assert requires that one unit holds a whole ramp, so ramps can never overlap.

**Outputs:**
- **KEY_REF** (D5) = the nominal key (golden edges).
- **KEY_GATE** (D4) rises 2.5 ms before each key-down and falls 2.5 ms after each key-up. It covers the whole non-zero envelope.
- **ENV_PWM** (D3):
  - In steady key-up the OC2B output is *disconnected* and the pin driven low. Fast-PWM with OCR = 0 would still emit a 62 ns spike every 16 µs.
  - In steady key-down the duty is 255/255 (constantly high).

**Hardware filter.** The 4 kHz staircase and the 62.5 kHz carrier need a ≥ 2nd-order low-pass between D3 and the PIN-diode driver. A corner of about 1 kHz is suggested: the ramp's content is below about 400 Hz. The filter's group delay shifts rising and falling edges equally, so element lengths are preserved. The RF envelope (10–90 %, OBW, key-off leakage) has to be **MEASURED** with the real switch.

## 8. Build and test

From `C:\CW` (PowerShell):

```powershell
cd calculations; py adf4351_registers.py; py morse_timing.py; cd ..   # refresh outputs (git-ignored)
py firmware/tools/gen_headers.py            # regenerate headers (deterministic)
py firmware/tools/gen_headers.py --check    # verify headers are current
py -m pytest firmware/tests -q -p no:anyio  # host tests
$env:CW_FW_COMPILE_TESTS="1"; py -m pytest firmware/tests -q -p no:anyio -k compile   # optional: WPM 61 must fail to compile
py firmware/tools/scheduler_model.py        # writes firmware/validation/scheduler_model_timing.json
$cli = "$env:LOCALAPPDATA\Programs\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe"
& $cli compile --fqbn arduino:avr:nano --warnings all --output-dir firmware/build firmware/cw_tx
#   old-bootloader Nano: --fqbn arduino:avr:nano:cpu=atmega328old   (variant OPEN)
#   options: --build-property "compiler.cpp.extra_flags=-DCW_SERIAL_STATUS=1 -DCW_FORCE_SAFE_TEST=1"
#   TEST build only: --build-property "compiler.cpp.extra_flags=-DCW_TEST_CARRIER=1"   (continuous carrier, 60 s, ECR-017)
certutil -hashfile firmware/build/cw_tx.ino.hex SHA256
```

`firmware/build/` is git-ignored. Record every released build in `BUILD_INFO.md`.

**What the tests cover:**
- The headers equal the generator output and the calculation modules and JSON outputs.
- Register write order and the safe/RF-on R4 difference.
- Fixed power code and MTLD.
- The Morse table decodes back to the exact message and matches the golden SHA-256.
- The scheduler port gives **exact** golden edges at 20 WPM (and at 60), and ±0.125 ms at 13 other speeds from 5 to 60 WPM.
- Envelope symmetry: the 50 % points are at the boundaries, and the gate covers the ramps.
- Lead-in, tail and repeat periods.
- Pin-map consistency, and no SPI or UART conflicts.
- OC2A is never connected.
- Fail-safe code structure: `.init3` init, `setup()` starts in the safe state, RF-on only after a stable lock, and the ISR lock-loss path drops CE.

**Limits.** The scheduler test runs a *Python port*, not the compiled C++. Fault handling is checked structurally (static source checks), not executed. Both have to be closed by hardware tests (TP-FW, plus the fault injection in §9).

## 9. Hardware verification still to do (all NOT RUN)

1. **TP-FW.** Use a logic analyser on KEY_REF in safe test mode at 20, 60 and 25 WPM. Compare against `validation/scheduler_model_timing.json` and the golden JSON. Also measure crystal error.
2. **Reset safety.** Use a scope on CE, KEY_GATE, ENV and LE during power-up, reset, the bootloader and USB upload. They must stay low with the pull-downs fitted.
3. **Faults.** With `-DCW_SAFE_REQUIRE_LOCK=1` and RF disabled, test:
   - LD held low → FAULT 3 within 100 ms;
   - LD pulled low during TX → FAULT 4, with KEY_GATE low in ≤ 1.25 ms;
   - RF_ARM removed (normal build into a dummy load) → FAULT 6.
4. **SPI.** Use the logic analyser on CLK/DATA/LE at the ADF4351 side of the translator. Check the words and order against `adf4351_regs.h`, and the timing against the datasheet.
5. **Envelope.** Check ENV after the RC filter on a scope. Then check the RF envelope through a detector: 10–90 % times, 50 % points and key-off leakage.
6. **Lock.** Confirm that LD stays high throughout keying (trade study, verification item 4).

## 10. Open items and proposed shared-document changes (not edited here)

- **ICD §3 KEY row.** Replace "D5/D6 (Timer0 PWM) or RC shaper" with three rows: ENV_PWM = D3 (Timer2 OC2B, 62.5 kHz), KEY_GATE = D4, KEY_REF = D5 (test point). Add STATUS_LED = D7 and RF_ARM jumper = D8 (fitted = armed).
- **HW-FW-1.** External pull-downs (about 10–100 kΩ) on CE, LE, KEY_GATE and ENV_PWM, placed on the MCU side *and* holding the translator outputs low when the translator is unpowered or disabled. Also a pull-down on the LD buffer output, so that a missing or unpowered ADF4351 reads as "unlocked".
- **LD buffer.** This firmware treats a 3.3 V LD fed straight into a 5 V input as unsupported: V_IH(min) = 3.0 V leaves only 0.3 V of margin. Fit the planned buffer (for example a 5 V-supply gate with TTL-level inputs).
- **Level translator.** Its direction and output-enable behaviour must not float LE or CLK high at power-up.
- **Nano variant.** New or old bootloader is OPEN. It affects the FQBN (upload only) and the watchdog boot-loop behaviour.
- **Repeat gap** (`CW_GAP_UNITS` = 7) and the envelope convention (A-14): OPEN.
- **ADF4351 datasheet checks.** Is CE-low register loading accepted? What are the exact t1–t7 timings? What is the lock-detect behaviour in FRAC-N mode?
- **Clock source.** The Nano clock (crystal or ceramic resonator) sets the Morse timing accuracy (resonator about ±0.5 %). This has to be measured.
