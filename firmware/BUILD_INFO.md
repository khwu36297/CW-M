# cw_tx build record

| Field | Value |
|---|---|
| Firmware | cw_tx **FW 0.1.0** (`FW_VERSION` in `cw_tx/config.h`) |
| Date | 2026-12-15 (rebuilt 2026-12-17, ECR-017/018; ECR-020/021/022) |
| Build host | Windows 11 Home 10.0.26300 |
| arduino-cli | 1.6.0 (commit 50a0e80da) |
| Core | arduino:avr 1.8.8 |
| Compiler | avr-gcc / avr-g++ 7.3.0 (package `7.3.0-atmel3.6.1-arduino7`) |
| FQBN | `arduino:avr:nano` (ATmega328P, new bootloader). `arduino:avr:nano:cpu=atmega328old` also compiles with the same size; the Nano variant is **OPEN** |
| Configuration | defaults: CW_WPM = 20, CW_REPEAT = 1, CW_GAP_UNITS = 7, CW_FORCE_SAFE_TEST = 0 (RF_ARM jumper decides), CW_SAFE_REQUIRE_LOCK = 0, CW_SERIAL_STATUS = 0, CW_USE_MUXOUT_LD = 0, CW_USE_WATCHDOG = 1, CW_POWER_CHECK_VCC = 1, **CW_TEST_CARRIER = 0**, **CW_TEST_ENV_STEPS = 0**, **CW_KEYOFF_RF_MUTE = 1** (ECR-022: R4 DB5 off in the steady key-off window, delay 4 / lead 8 ticks) (build mode `DEFAULT`; the ECR-017 source change alone left this build byte-identical to ECR-011, hex `482d1b75…`) |
| Generated headers | from `firmware/tools/gen_headers.py`, parameter revision **P0.11**; envelope table = **minimax LUT, 40 ticks = 10 ms** (ECR-020, `firmware/calibration/envelope_lut_minimax_SIMULATED.json`; still UNCALIBRATED, RK-23: TP-1A section 7 replaces it with the MEASURED pre-distortion, `envelope_ramp_total_ms` 8.5 ms); `--check` = OK |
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
| Flash | **3640 B** of 30720 B (12 %) (ECR-020 40-tick table, ECR-022 key-off mute; was 3462 B at ECR-018) |
| RAM (static) | **88 B** of 2048 B (4 %) (ECR-022 mute state) |
| `cw_tx.ino.hex` SHA-256 | `3ff44d3bde6032909660f92dc5bf176c9dd6d2b7579b6bcf2771588d3d9ce25d`, ECR-020 (minimax table) + ECR-022 (key-off mute), P0.11, 2026-12-17. Previous: `0e3a55b599a267495faa134147983e37b5cf7f1379313f3dfac3640a9cf73a7c`, ECR-018 (envelope table), parameters P0.11, 2026-12-17. Previous: `482d1b75…` ECR-011 (RF safe-start), P0.9, 2026-12-16 (also = ECR-017 default build). Previous: `ef6685f2…` (ECR-010, pull-ups on unused inputs). Previous: `ced1ffd1…` (P0.9 / ECR-009, band-select 130). Previous: `e9cb4337…` (P0.5–P0.8). Previous: `8774823e…0121b9` (P0.2–P0.4) |
| `cw_tx.ino.elf` SHA-256 | `cb48f147e25f539aaceab305a365b1f1dd5b28775b90d90880774be457ced472` (ECR-020/022). Previous `b29790a27b835989f1bf72260da2002d3f97e04b895637db3b801b0d27226c29` (P0.11, ECR-018). Previous `7efb7af3…` (P0.9, ECR-011) |
| Early safe init | `cw_early_safe_init` is linked in `.init3` (checked with avr-objdump: DDRD = 0xB8, PORTB = 0x01) |
| Timer1 ISR (`__vector_11`) | 388 B of code (ECR-022 adds the R4 mute write: one ~45 µs SPI word per mute/unmute) |

## Variant builds (verification only, not released; all re-run 2026-12-16 for ECR-011)

| Flags | Result |
|---|---|
| `-DCW_SERIAL_STATUS=1` | PASS, 5246 B flash / 352 B RAM |
| `-DCW_FORCE_SAFE_TEST=1` | PASS, 3374 B / 86 B at ECR-022 (the RF-on word is not referenced; the mute path is compiled out). One `-Wunused-variable` (`g_arm_seen_open`, unused in the safe-only build; pre-existing, harmless) |
| `-DCW_WPM=60` | PASS, 3448 B / 85 B |
| `-DCW_WPM=5 -DCW_REPEAT=0 -DCW_USE_MUXOUT_LD=1` | PASS, 3450 B / 85 B |
| `-DCW_WPM=61` | **REFUSED as intended**: `static assertion failed: CW_WPM above 60 WPM is refused (R-03)` |
| FQBN `arduino:avr:nano:cpu=atmega328old` | PASS, 3448 B / 85 B |
| `-DCW_TEST_CARRIER=1` (ECR-017, 2026-12-17; **TEST build, not the demo build**) | PASS with the intended `#warning` "CW_TEST_CARRIER build: continuous-carrier TEST mode …" (plus the envelope warning); build mode `TEST_CARRIER`, carrier 60 s; 3624 B / 89 B (P0.11); hex SHA-256 `5b841c79d5cf05fd60be1584b34e771cf9e44ca0832c8984e9a912037c45aebf` (at P0.10: 3610 B, `99e6b3e7…`) |
| `-DCW_TEST_CARRIER=1 -DCW_SERIAL_STATUS=1` | PASS (+ warning), 5546 B / 356 B; banner prints `BUILD TEST_CARRIER CARRIER_S=60` |
| `-DCW_TEST_CARRIER=1` at ECR-020/022 | PASS (+ warning), 3800 B / 92 B, hex `43f8395ca0b39aea24fb4990b40873e59a0461411f5a581c3019f24ba20b3bf2` |
| `-DCW_TEST_CARRIER=1 -DCW_TEST_ENV_STEPS=1` (ECR-021, RK-23 calibration staircase, **TEST build**) | PASS with the intended `#warning` "CW_TEST_ENV_STEPS build: envelope-calibration code staircase …" (plus the envelope warning); build mode `TEST_ENV_STEPS`; 3964 B / 95 B; hex `c40cd4e2b97cfcea9103d55102400935715bd6021f35abac77a9df2c6c5961e0` |
| `-DCW_TEST_ENV_STEPS=1` alone | **REFUSED as intended**: `#error "CW_TEST_ENV_STEPS=1 needs CW_TEST_CARRIER=1"` |
| `-DCW_TEST_CARRIER=1 -DCW_FORCE_SAFE_TEST=1` | PASS (+ warning), 3412 B / 88 B (RF never enabled) |
| `-DCW_TEST_CARRIER=1 -DCW_TEST_CARRIER_S=61` | **REFUSED as intended**: `static assertion failed: CW_TEST_CARRIER_S must be 1..60 s` |

## Tests at this build

- `py -m pytest firmware/tests -q -p no:anyio`: **36 passed, 1 skipped**. The skipped test is the slow compile check, gated by `CW_FW_COMPILE_TESTS=1`. When run with that variable set it **passed**.
- `py -m pytest calculations/tests -q -p no:anyio`: 120 passed. These tests are unchanged.
- No hardware upload or measurement has been done. All hardware tests are **NOT RUN**.
