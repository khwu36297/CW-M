// cw_tx firmware configuration: version, compile-time options and pin map.
// Target: Arduino Nano (ATmega328P, 5 V, 16 MHz). Pin map is PROPOSED (see firmware/README.md).
#ifndef CW_CONFIG_H
#define CW_CONFIG_H

#include "morse_table.h"

#define FW_NAME    "cw_tx"
#define FW_VERSION "0.1.0"

// ---------------------------------------------------------------- compile-time options
// Morse speed (words per minute). Compile-time only; no runtime speed or power command exists.
#ifndef CW_WPM
#define CW_WPM MORSE_WPM_DEFAULT
#endif
static_assert(CW_WPM >= 1, "CW_WPM must be positive");
static_assert(CW_WPM <= MORSE_WPM_MAX && CW_WPM <= 60, "CW_WPM above 60 WPM is refused (R-03)");

// 1 = force SAFE TEST mode regardless of the RF_ARM jumper (ADF4351 RF output never enabled).
#ifndef CW_FORCE_SAFE_TEST
#define CW_FORCE_SAFE_TEST 0
#endif

// TEST BUILD ONLY (Message 26, ECR-017): 1 = continuous-carrier test mode for TP-0 step 0 (key-down supply
// drop at J_BENCH1) and C11 thermal checks, into a 50-ohm dummy load. Still behind RF_ARM safe-start
// (ECR-011): RF only after the jumper is seen open then fitted. One ramp-up, CW_TEST_CARRIER_S seconds of
// steady key-down, ramp-down, then COMPLETE in the safe state (RF disabled, CE low). A new carrier needs
// RF_ARM again (open -> fitted). The default/demo build MUST keep 0 (checked by firmware/tests); a build
// with 1 emits a #warning and is recorded in firmware/BUILD_INFO.md.
#ifndef CW_TEST_CARRIER
#define CW_TEST_CARRIER 0
#endif
#ifndef CW_TEST_CARRIER_S
#define CW_TEST_CARRIER_S 60UL            // auto-timeout of the steady carrier, seconds
#endif
static_assert(CW_TEST_CARRIER_S >= 1 && CW_TEST_CARRIER_S <= 60, "CW_TEST_CARRIER_S must be 1..60 s");
// TEST BUILD ONLY (ECR-021, RK-23 envelope calibration, TP-1A section 7): with CW_TEST_CARRIER=1, 1 = the steady
// key-down part of the carrier steps the envelope PWM code through ENV_CAL_STEPS (cw_scheduler.cpp; marker
// 255 x 0.5 s, 0 x 0.5 s, then codes 0,5,...,250,254,255, CW_ENV_STEP_TICKS each), repeating until the carrier
// timeout. Conducted measurement only (attenuators/dummy load): the code steps are not shaped.
// firmware/tools/envelope_calibration.py `curve` turns an RTL-SDR capture of it into switch_attenuation.csv.
#ifndef CW_TEST_ENV_STEPS
#define CW_TEST_ENV_STEPS 0
#endif
#define CW_ENV_STEP_TICKS 400U            // 100 ms per code at CW_TICK_HZ 4000
#if CW_TEST_ENV_STEPS
#if !CW_TEST_CARRIER
#error "CW_TEST_ENV_STEPS=1 needs CW_TEST_CARRIER=1"
#endif
#endif
#if CW_TEST_CARRIER
#if CW_TEST_ENV_STEPS
#warning "CW_TEST_ENV_STEPS build: envelope-calibration code staircase on the test carrier (RK-23, TP-1A section 7, conducted only). NOT the demo build."
#define FW_BUILD_MODE "TEST_ENV_STEPS"
#else
#warning "CW_TEST_CARRIER build: continuous-carrier TEST mode (auto-timeout CW_TEST_CARRIER_S, 50-ohm load only, needs RF_ARM). NOT the demo build."
#define FW_BUILD_MODE "TEST_CARRIER"
#endif
#else
#define FW_BUILD_MODE "DEFAULT"
#endif

// In safe test mode, 1 = still require PLL lock (lock timeout / loss -> FAULT), for PLL bring-up
// and fault-injection tests. 0 = lock is observed only, Morse keying runs without an ADF4351.
#ifndef CW_SAFE_REQUIRE_LOCK
#define CW_SAFE_REQUIRE_LOCK 0
#endif

// 1 = repeat the message forever (beacon); 0 = send once then COMPLETE (RF off, CE low).
#ifndef CW_REPEAT
#define CW_REPEAT 1
#endif

// Key-up gap before each message and between repeats, in Morse units (OPEN: TA/decoder choice).
// 7 units = one word gap, consistent with calculations/keying_spectrum.py.
#ifndef CW_GAP_UNITS
#define CW_GAP_UNITS 7
#endif
static_assert(CW_GAP_UNITS >= 1 && CW_GAP_UNITS <= 255, "CW_GAP_UNITS out of range");

// Serial status at 115200 baud on D0/D1. Default OFF (RF cleanliness: no UART activity, no
// USB-serial traffic coupling into the RF board).
#ifndef CW_SERIAL_STATUS
#define CW_SERIAL_STATUS 0
#endif

// Also require MUXOUT (R2 MUXOUT = digital LD) on A0 in addition to the LD pin.
#ifndef CW_USE_MUXOUT_LD
#define CW_USE_MUXOUT_LD 0
#endif

// AVR watchdog (500 ms). A WDT reset releases all pins (inputs) -> external pull-downs -> RF off.
// NOTE: with the OLD Nano bootloader a WDT reset can boot-loop; that loop is RF-safe (pins Hi-Z).
#ifndef CW_USE_WATCHDOG
#define CW_USE_WATCHDOG 1
#endif

// Supply check in POWER_CHECK via the internal 1.1 V bandgap (+/-10 % uncalibrated -> wide window).
#ifndef CW_POWER_CHECK_VCC
#define CW_POWER_CHECK_VCC 1
#endif
#define CW_VCC_MIN_MV 4200U
#define CW_VCC_MAX_MV 5800U

// ---------------------------------------------------------------- timing
#define CW_TICK_HZ 4000UL                 // Timer1 CTC tick: 250 us (== ENV_TABLE_TICK_HZ, asserted)
#define CW_POWERUP_SETTLE_MS     200U     // let 3.3 V RF rails / TCXO start before programming
#define CW_LOCK_TIMEOUT_MS       100U     // WAIT_LOCK -> FAULT if no stable lock
#define CW_LOCK_STABLE_TICKS     40U      // LD high continuously for 10 ms = "locked"
#define CW_LOCK_LOSS_TICKS       4U       // LD low for 1 ms while armed -> FAULT (ISR, immediate RF off)
#define CW_READY_SETTLE_MS       20U      // after RF-on R4 write, lock must hold before first key
#define CW_TICK_STALL_MS         50U      // main loop: tick ISR not advancing -> FAULT
#define CW_CARRIER_GUARD_MS      2000U    // carrier test: main-loop backstop beyond the ISR timeout -> FAULT

// Second key-off isolation mechanism (WO-B16, ECR-022): during the steady key-off part of every space/gap the
// tick ISR writes the existing safe R4 word (DB5 = 0, RF output disabled; ADF4351 Rev. B p. 21) and writes the
// RF-on R4 word again CW_UNMUTE_LEAD_TICKS before the next rise ramp starts. Only after adf_rf_enable() succeeded
// (safe-start, ECR-011); never in safe test or in a CW_FORCE_SAFE_TEST build. 0 = diagnosis only (TP-1A key-off).
#ifndef CW_KEYOFF_RF_MUTE
#define CW_KEYOFF_RF_MUTE 1
#endif
#define CW_MUTE_DELAY_TICKS      4U       // mute 1 ms after the fall ramp ends (switch already off)
#define CW_UNMUTE_LEAD_TICKS     8U       // unmute 2 ms before the rise ramp starts (PLL BW 20 kHz: settles in << 1 ms)

// ---------------------------------------------------------------- pin map (PROPOSED)
// Arduino pin numbers and the matching AVR port bits (ISR uses direct port access).
// SPI to ADF4351 uses the hardware SPI pins: D13 SCK, D11 MOSI, D10 LE; D12 (MISO) is reserved.
#define PIN_LD        2   // PD2 in  ADF4351 LD (digital lock detect) via 3.3->5 V buffer; NO pull-up
#define PIN_ENV_PWM   3   // PD3 out Timer2 OC2B fast PWM 62.5 kHz, raised-cosine envelope control
#define PIN_KEY_GATE  4   // PD4 out RF switch / PA gate: high while envelope is non-zero
#define PIN_KEY_REF   5   // PD5 out nominal key command (golden edges) - logic-analyser test point
#define PIN_LED       7   // PD7 out status LED (external): on = RF armed OK, blink = FAULT
#define PIN_RF_ARM    8   // PB0 in  RF_ARM jumper to GND = normal mode; open = SAFE TEST (pull-up)
#define PIN_CE        9   // PB1 out ADF4351 CE (low = powered down)
#define PIN_LE       10   // PB2 out ADF4351 LE (latch on rising edge); also AVR SS -> must be output
#define PIN_DATA     11   // PB3 out ADF4351 DATA (MOSI)
#define PIN_CLK      13   // PB5 out ADF4351 CLK (SCK); also drives the Nano on-board LED
#define PIN_MUXOUT   A0   // PC0 in  ADF4351 MUXOUT (optional, CW_USE_MUXOUT_LD)

// Port/bit equivalents (checked by firmware/tests).
#define LD_PINR      PIND
#define LD_BIT       2
#define ENV_PORT     PORTD
#define ENV_BIT      3
#define GATE_PORT    PORTD
#define GATE_BIT     4
#define KEYREF_PORT  PORTD
#define KEYREF_BIT   5
#define LED_PORT     PORTD
#define LED_BIT      7
#define ARM_PINR     PINB
#define ARM_BIT      0
#define CE_PORT      PORTB
#define CE_BIT       1
#define LE_PORT      PORTB
#define LE_BIT       2
#define MUX_PINR     PINC
#define MUX_BIT      0

#endif  // CW_CONFIG_H
