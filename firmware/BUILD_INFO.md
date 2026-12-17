# cw_tx build record

| Field | Value |
|---|---|
| Firmware | cw_tx **FW 0.1.0** (`FW_VERSION` in `cw_tx/config.h`) |
| Date | 2026-12-15 |
| Build host | Windows 11 Home 10.0.26300 |
| arduino-cli | 1.6.0 (commit 50a0e80da) |
| Core | arduino:avr 1.8.8 |
| Compiler | avr-gcc / avr-g++ 7.3.0 (package `7.3.0-atmel3.6.1-arduino7`) |
| FQBN | `arduino:avr:nano` (ATmega328P, new bootloader). `arduino:avr:nano:cpu=atmega328old` also compiles with the same size; the Nano variant is **OPEN** |
| Configuration | defaults: CW_WPM = 20, CW_REPEAT = 1, CW_GAP_UNITS = 7, CW_FORCE_SAFE_TEST = 0 (RF_ARM jumper decides), CW_SAFE_REQUIRE_LOCK = 0, CW_SERIAL_STATUS = 0, CW_USE_MUXOUT_LD = 0, CW_USE_WATCHDOG = 1, CW_POWER_CHECK_VCC = 1, **CW_TEST_CARRIER = 0** (build mode `DEFAULT`; ECR-017 source change leaves this build byte-identical, re-built 2026-12-17: hex `482d1b75…`, 3448 B / 85 B) |
| Generated headers | from `firmware/tools/gen_headers.py`, parameter revision P0.2; `--check` = OK |
| Morse sequence SHA-256 | `f692c66ba01f182499a03e6b6606ca7483984d0379c2a02f02a54f1b838b9668` |

## Command

```powershell
& "$env:LOCALAPPDATA\Programs\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe" compile --clean --fqbn arduino:avr:nano --warnings all --output-dir firmware/build firmware/cw_tx
```

## Flags (from the `--verbose` log)

- C++ (sketch):
  `avr-g++ -c -g -Os -Wall -Wextra -std=gnu++11 -fpermissive -fno-exceptions -ffunction-sections -fdata-sections -fno-threadsafe-statics -Wno-error=narrowing -MMD -flto -mmcu=atmega328p -DF_CPU=16000000L -DARDUINO=10607 -DARDUINO_AVR_NANO -DARDUINO_ARCH_AVR`
- C (core):
  `avr-gcc -c -g -Os -Wall -Wextra -std=gnu11 -ffunction-sections -fdata-sections -MMD -flto -fno-fat-lto-objects -mmcu=atmega328p ...`
- Link:
  `avr-gcc -Wall -Wextra -Os -g -flto -fuse-linker-plugin -Wl,--gc-sections -mmcu=atmega328p`

## Result

| Item | Value |
|---|---|
| Compile | **PASS**, exit code 0 |
| Warnings | **1 intentional `#warning` in sketch sources** (cw_scheduler.cpp: envelope table uncalibrated for the ECR-008 driver, RK-23); otherwise none. The 4 warnings are all `-Wunused-parameter` inside the Arduino core's `new.cpp`, which is not project code |
| Flash | **3448 B** of 30720 B (11 %) (ECR-011 safe-start) |
| RAM (static) | **85 B** of 2048 B (4 %) (ECR-011) |
| `cw_tx.ino.hex` SHA-256 | `482d1b756ef557408b903ef351db64240347771a4f83c41092fc20a73de34944`, ECR-011 (RF safe-start), parameters P0.9, 2026-12-16. Previous: `ef6685f2…` (ECR-010, pull-ups on unused inputs). Previous: `ced1ffd1…` (P0.9 / ECR-009, band-select 130). Previous: `e9cb4337…` (P0.5–P0.8). Previous: `8774823e…0121b9` (P0.2–P0.4) |
| `cw_tx.ino.elf` SHA-256 | `7efb7af372ecfff6ec5ee0429983079cd9e525ffc2739d2e571e1aeca3bac68e` (P0.9, ECR-011) |
| Early safe init | `cw_early_safe_init` is linked in `.init3` (checked with avr-objdump: DDRD = 0xB8, PORTB = 0x01) |
| Timer1 ISR (`__vector_11`) | 326 B of code |

## Variant builds (verification only, not released; all re-run 2026-12-16 for ECR-011)

| Flags | Result |
|---|---|
| `-DCW_SERIAL_STATUS=1` | PASS, 5246 B flash / 352 B RAM |
| `-DCW_FORCE_SAFE_TEST=1` | PASS, 3252 B / 84 B (the RF-on word is not referenced) |
| `-DCW_WPM=60` | PASS, 3448 B / 85 B |
| `-DCW_WPM=5 -DCW_REPEAT=0 -DCW_USE_MUXOUT_LD=1` | PASS, 3450 B / 85 B |
| `-DCW_WPM=61` | **REFUSED as intended**: `static assertion failed: CW_WPM above 60 WPM is refused (R-03)` |
| FQBN `arduino:avr:nano:cpu=atmega328old` | PASS, 3448 B / 85 B |
| `-DCW_TEST_CARRIER=1` (ECR-017, 2026-12-17; **TEST build, not the demo build**) | PASS with the intended `#warning` "CW_TEST_CARRIER build: continuous-carrier TEST mode …" (plus the envelope warning); build mode `TEST_CARRIER`, carrier 60 s; 3610 B / 89 B; hex SHA-256 `99e6b3e7df4a10e359fd462fb0d56397eacdfa7999a74a5862cfd9881fd7d731` |
| `-DCW_TEST_CARRIER=1 -DCW_SERIAL_STATUS=1` | PASS (+ warning), 5546 B / 356 B; banner prints `BUILD TEST_CARRIER CARRIER_S=60` |
| `-DCW_TEST_CARRIER=1 -DCW_FORCE_SAFE_TEST=1` | PASS (+ warning), 3412 B / 88 B (RF never enabled) |
| `-DCW_TEST_CARRIER=1 -DCW_TEST_CARRIER_S=61` | **REFUSED as intended**: `static assertion failed: CW_TEST_CARRIER_S must be 1..60 s` |

## Tests at this build

- `py -m pytest firmware/tests -q -p no:anyio`: **36 passed, 1 skipped**. The skipped test is the slow compile check, gated by `CW_FW_COMPILE_TESTS=1`. When run with that variable set it **passed**.
- `py -m pytest calculations/tests -q -p no:anyio`: 120 passed. These tests are unchanged.
- No hardware upload or measurement has been done. All hardware tests are **NOT RUN**.
