// cw_tx - CubeSat CW transmitter controller, FW 0.1.0
// Arduino Nano (ATmega328P, 5 V, 16 MHz) - the only MCU. Educational prototype, not flight code.
//
// State machine (Master Brief s13 / V2.0.14):
//   SAFE_OFF -> POWER_CHECK -> PLL_PROGRAM -> WAIT_LOCK -> READY -> TRANSMIT (KEY_DOWN/KEY_UP)
//            -> COMPLETE (CW_REPEAT=0)   | any state -> FAULT (latched until reset)
// Fail-safe: CE low, RF output disabled (R4 DB5=0, MTLD=1), key/gate/envelope low in reset,
// bootloader (external pull-downs), boot, COMPLETE and FAULT. RF-on R4 only after stable lock.
// See firmware/README.md for pin map, timing and fault handling.
#include <avr/wdt.h>

#include "adf4351.h"
#include "config.h"
#include "cw_hal.h"
#include "cw_scheduler.h"
#include "morse_table.h"

enum State : uint8_t {
  ST_SAFE_OFF, ST_POWER_CHECK, ST_PLL_PROGRAM, ST_WAIT_LOCK, ST_READY, ST_TRANSMIT,
  ST_COMPLETE, ST_FAULT
};

static State g_state = ST_SAFE_OFF;
static uint32_t g_state_ms;
static uint8_t g_fault = FAULT_NONE;
static bool g_safe_mode = true;      // SAFE TEST: ADF4351 RF output never enabled
// RF safe-start (ECR-011): RF may be armed only after the RF_ARM jumper has been seen OPEN and then
// FITTED since this boot. A reset, upload or brown-out with the jumper already fitted boots in SAFE TEST.
static bool g_arm_seen_open = false;
static bool g_require_lock = true;
static bool g_lock_seen = false;
static uint32_t g_last_tick;
static uint32_t g_last_tick_ms;

#if CW_SERIAL_STATUS
static const char* const STATE_NAMES[] = {"SAFE_OFF", "POWER_CHECK", "PLL_PROGRAM", "WAIT_LOCK",
                                          "READY", "TRANSMIT", "COMPLETE", "FAULT"};
#define LOG(x) Serial.print(x)
#define LOGLN(x) Serial.println(x)
#else
#define LOG(x) ((void)0)
#define LOGLN(x) ((void)0)
#endif

static void go(State s) {
  g_state = s;
  g_state_ms = millis();
#if CW_SERIAL_STATUS
  Serial.print(F("ST "));
  Serial.println(STATE_NAMES[s]);
#endif
}

static void fault(uint8_t code) {
  hal_emergency_off();  // key/gate/env low, CE low (ADF4351 powered down -> no RF)
  if (g_fault == FAULT_NONE) g_fault = code;
  LOG(F("FAULT "));
  LOGLN(g_fault);
  go(ST_FAULT);
}

#if CW_POWER_CHECK_VCC
// VCC from the internal 1.1 V bandgap measured against AVcc (uncalibrated, +/-10 %).
static uint16_t read_vcc_mv() {
  ADMUX = _BV(REFS0) | _BV(MUX3) | _BV(MUX2) | _BV(MUX1);  // AVcc ref, input = 1.1 V bandgap
  delay(2);
  uint16_t adc = 0;
  for (uint8_t i = 0; i < 2; ++i) {  // first conversion after mux change is discarded
    ADCSRA |= _BV(ADSC);
    while (ADCSRA & _BV(ADSC)) {
    }
    adc = ADC;
  }
  if (adc == 0) return 0;
  return (uint16_t)(1100UL * 1023UL / adc);
}
#endif

// Self-test of the generated Morse table (PROGMEM integrity, structural rules).
static bool morse_table_ok() {
  uint16_t total = 0, down = 0;
  uint8_t prev = 0;
  for (uint8_t i = 0; i < MORSE_ELEMENT_COUNT; ++i) {
    uint8_t e = pgm_read_byte(&MORSE_SEQ[i]);
    uint8_t s = (e & MORSE_STATE_BIT) ? 1 : 0;
    uint8_t u = e & 0x7F;
    if (s && !(u == 1 || u == 3)) return false;
    if (!s && !(u == 1 || u == 3 || u == 7)) return false;
    if (i == 0 && !s) return false;
    if (i > 0 && s == prev) return false;
    prev = s;
    total += u;
    if (s) down += u;
  }
  return prev == 1 && total == MORSE_TOTAL_UNITS && down == MORSE_KEY_DOWN_UNITS;
}

static bool __attribute__((unused)) read_arm_jumper_stable() {
  for (uint8_t i = 0; i < 5; ++i) {  // must read "fitted" 5 times over ~5 ms
    if (!hal_rf_arm_jumper()) return false;
    delay(1);
  }
  return true;
}

static bool __attribute__((unused)) read_arm_open_stable() {
  for (uint8_t i = 0; i < 5; ++i) {  // must read "open" 5 times over ~5 ms
    if (hal_rf_arm_jumper()) return false;
    delay(1);
  }
  return true;
}

static void led_update() {
  bool on;
  if (g_state == ST_FAULT) {
    on = (millis() / 125) & 1;  // 4 Hz blink
  } else if (g_state == ST_READY || g_state == ST_TRANSMIT) {
    on = g_safe_mode ? ((millis() / 1000) & 1) : true;  // slow blink = safe test, steady = RF armed
  } else {
    on = false;
  }
  if (on) LED_PORT |= _BV(LED_BIT); else LED_PORT &= (uint8_t)~_BV(LED_BIT);
}

void setup() {
  hal_outputs_safe();  // first action: RF-off state (already set in .init3, re-asserted)
#if CW_USE_WATCHDOG
  wdt_enable(WDTO_500MS);
#endif
#if CW_SERIAL_STATUS
  Serial.begin(115200);
  Serial.print(F(FW_NAME " FW " FW_VERSION " WPM="));
  Serial.println(CW_WPM);
  Serial.println(F("MSG " MORSE_MESSAGE " SHA256 " MORSE_SEQUENCE_SHA256));
  Serial.print(F("BUILD " FW_BUILD_MODE));
#if CW_TEST_CARRIER
  Serial.print(F(" CARRIER_S="));
  Serial.print(CW_TEST_CARRIER_S);
#endif
  Serial.println();
#endif
  adf_spi_init();
  hal_timers_init();
  g_last_tick = hal_ticks();
  g_last_tick_ms = millis();
  go(ST_SAFE_OFF);
}

void loop() {
#if CW_USE_WATCHDOG
  wdt_reset();
#endif
  // --- global checks -------------------------------------------------------------------
  uint32_t now = millis();
  uint32_t t = hal_ticks();
  if (t != g_last_tick) {
    g_last_tick = t;
    g_last_tick_ms = now;
  } else if (g_state != ST_FAULT && now - g_last_tick_ms > CW_TICK_STALL_MS) {
    fault(FAULT_TICK_STALL);
  }
  if (g_state != ST_FAULT && hal_isr_fault() != FAULT_NONE) fault(hal_isr_fault());
  if (!g_safe_mode && g_state != ST_FAULT && g_state != ST_SAFE_OFF && !hal_rf_arm_jumper()) {
    fault(FAULT_ARM_REMOVED);
  }
#if !CW_FORCE_SAFE_TEST
  // Safe-start (ECR-011): in SAFE TEST, the explicit start is the jumper going open -> fitted.
  if (g_safe_mode && g_state != ST_FAULT && g_state != ST_SAFE_OFF) {
    if (!g_arm_seen_open) {
      if (read_arm_open_stable()) g_arm_seen_open = true;
    } else if (read_arm_jumper_stable()) {
      hal_tx_stop();               // abandon the safe-test run (RF was never enabled in it)
      hal_lock_monitor(false);
      adf_power_down();
      LOGLN(F("ARM: jumper open -> fitted, restarting in NORMAL"));
      go(ST_SAFE_OFF);
      return;
    }
  }
#endif
  led_update();

  uint32_t dt = now - g_state_ms;
  switch (g_state) {
    case ST_SAFE_OFF:
      hal_outputs_safe();
#if CW_FORCE_SAFE_TEST
      g_safe_mode = true;
#else
      if (read_arm_open_stable()) g_arm_seen_open = true;
      g_safe_mode = !(g_arm_seen_open && read_arm_jumper_stable());  // safe-start (ECR-011)
#endif
      g_require_lock = !g_safe_mode || CW_SAFE_REQUIRE_LOCK;
      LOG(F("MODE "));
      LOGLN(g_safe_mode ? F("SAFE_TEST (RF output disabled)") : F("NORMAL (RF armed)"));
      go(ST_POWER_CHECK);
      break;

    case ST_POWER_CHECK:
      if (now < CW_POWERUP_SETTLE_MS) break;  // rails / TCXO settle after power-up
      {
#if CW_POWER_CHECK_VCC
        uint16_t mv = read_vcc_mv();
        LOG(F("VCC_mV "));
        LOGLN(mv);
        if (mv < CW_VCC_MIN_MV || mv > CW_VCC_MAX_MV) {
          fault(FAULT_VCC_RANGE);
          break;
        }
#endif
        if (!morse_table_ok()) {
          fault(FAULT_TABLE);
          break;
        }
      }
      go(ST_PLL_PROGRAM);
      break;

    case ST_PLL_PROGRAM:
      adf_program_safe();  // CE high, R5..R0 with R4 = RF disabled (MTLD set)
      go(ST_WAIT_LOCK);
      break;

    case ST_WAIT_LOCK:
      if (hal_ld_high_ticks() >= CW_LOCK_STABLE_TICKS) {
        g_lock_seen = true;
        LOGLN(F("LOCK"));
        if (adf_rf_enable(g_safe_mode)) {  // normal mode only
          hal_rf_keyed(true);              // ECR-022: the ISR may now mute/unmute R4 DB5 in key-off windows
          LOGLN(F("RF_EN"));
        }
        hal_lock_monitor(g_require_lock);
        go(ST_READY);
      } else if (dt > CW_LOCK_TIMEOUT_MS) {
        if (g_require_lock) {
          fault(FAULT_LOCK_TIMEOUT);
        } else {
          LOGLN(F("NO_LOCK (safe test: continuing, RF output disabled)"));
          hal_lock_monitor(false);
          go(ST_READY);
        }
      }
      break;

    case ST_READY:
      if (dt >= CW_READY_SETTLE_MS) {  // lock must hold (ISR monitor) before the first key
#if CW_TEST_CARRIER
        hal_tx_start_carrier(CW_GAP_UNITS, CW_TEST_CARRIER_S * CW_TICK_HZ);  // ECR-017 test build
#else
        hal_tx_start(CW_GAP_UNITS, CW_REPEAT != 0);
#endif
        go(ST_TRANSMIT);
      }
      break;

    case ST_TRANSMIT:  // KEY_DOWN / KEY_UP sub-states are run by the tick ISR scheduler
#if CW_TEST_CARRIER
      // Backstop: the ISR ends the carrier after CW_TEST_CARRIER_S; if it has not, latch a fault.
      if (dt > CW_TEST_CARRIER_S * 1000UL + CW_CARRIER_GUARD_MS) {
        fault(FAULT_CARRIER_GUARD);
        break;
      }
#endif
      if (!hal_tx_active()) {
        hal_tx_stop();
        hal_lock_monitor(false);
        if (!g_safe_mode) adf_rf_disable();
        adf_power_down();
#if CW_TEST_CARRIER
        // Auto-timeout done: back to the safe state. A new carrier needs RF_ARM again (open -> fitted),
        // handled by the safe-start block at the top of loop() (ECR-011 / ECR-017).
        g_safe_mode = true;
        g_arm_seen_open = false;
        LOGLN(F("CARRIER TIMEOUT -> SAFE (re-arm: RF_ARM open then fitted)"));
#endif
        go(ST_COMPLETE);
      }
      break;

    case ST_COMPLETE:
      break;  // RF off, CE low; reset to send again

    case ST_FAULT:
      hal_outputs_safe();  // latched: stays RF-off until reset / power cycle
      break;

    default:
      fault(FAULT_BAD_STATE);
      break;
  }
}
