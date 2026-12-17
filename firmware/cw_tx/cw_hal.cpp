// Hardware layer - see cw_hal.h. ATmega328P @ 16 MHz.
#include "cw_hal.h"

#include <Arduino.h>
#include <avr/interrupt.h>
#include <avr/wdt.h>
#include <util/atomic.h>

#include "adf4351.h"
#include "config.h"
#include "cw_scheduler.h"

static_assert(F_CPU == 16000000UL, "timer setup assumes 16 MHz");
static_assert(F_CPU / 8UL % CW_TICK_HZ == 0, "tick must be an exact Timer1 division");
static_assert(F_CPU / 8UL / CW_TICK_HZ - 1UL <= 0xFFFFUL, "OCR1A range");

// -----------------------------------------------------------------------------------------
// Earliest possible safe state: runs from .init3, before C++ constructors, Arduino init(),
// setup(). Between reset and this point (a few us) and during the bootloader all pins are
// Hi-Z inputs, so the EXTERNAL pull-downs on CE, KEY_GATE, ENV and LE define the safe state.
extern "C" void cw_early_safe_init(void) __attribute__((naked, used, section(".init3")));
extern "C" void cw_early_safe_init(void) {
  MCUSR = 0;
  wdt_disable();  // a WDT reset leaves the WDT running; stop it before anything else
  // NANO-F1 (ECR-010): unused inputs get the internal pull-up so none floats
  // (ATmega328P DS40002061B p.88 "Unconnected Pins"): PD6, PB4 (MISO, still an input
  // in SPI master mode, Table 19-1) and PC1..PC5. PD0/PD1 stay with the USB-serial chip.
  PORTD = _BV(6); // D2..D5, D7 low / no pull-ups (D2 = LD input without pull-up); D6 spare: pull-up
  DDRD = _BV(ENV_BIT) | _BV(GATE_BIT) | _BV(KEYREF_BIT) | _BV(LED_BIT);
  PORTB = _BV(ARM_BIT) | _BV(4);  // RF_ARM pull-up (open = SAFE TEST); MISO pull-up; CE/LE/DATA/CLK low
  DDRB = _BV(CE_BIT) | _BV(LE_BIT) | _BV(3) /*MOSI*/ | _BV(5) /*SCK*/;
  PORTC = _BV(1) | _BV(2) | _BV(3) | _BV(4) | _BV(5);  // MUXOUT (PC0) input, no pull-up; PC1..PC5 spare: pull-ups
}

// -----------------------------------------------------------------------------------------
static volatile uint32_t g_ticks;
static volatile uint8_t g_ld_high;   // consecutive LD-high ticks (saturating)
static volatile uint8_t g_ld_low;    // consecutive LD-low ticks (saturating)
static volatile uint8_t g_monitor;   // lock-loss monitor armed
static volatile uint8_t g_tx;        // scheduler running in ISR
static volatile uint8_t g_fault;     // fault raised in ISR
static volatile uint8_t g_key_ref;
static CwOut g_next;                 // outputs for the coming tick interval (ISR only)
static volatile uint8_t g_rf_keyed;  // ECR-022: RF-on was written by adf_rf_enable(); cleared by every stop path
static uint8_t g_rf_state;           // ECR-022: last R4 word written by the ISR (1 = RF-on)

static inline void env_apply(uint8_t v) {
  if (v == 0) {
    // Fast PWM with OCR2B = 0 still emits a 1-clock spike every period: disconnect OC2B and
    // drive the pin low for a true zero (no key-off leakage from the drive).
    TCCR2A &= (uint8_t)~(_BV(COM2B1) | _BV(COM2B0));
    ENV_PORT &= (uint8_t)~_BV(ENV_BIT);
  } else {
    OCR2B = v;  // 255 = continuously high in fast PWM
    TCCR2A |= _BV(COM2B1);
  }
}

static inline void outputs_apply(const CwOut& o) {
  if (o.gate) GATE_PORT |= _BV(GATE_BIT); else GATE_PORT &= (uint8_t)~_BV(GATE_BIT);
  if (o.key_ref) KEYREF_PORT |= _BV(KEYREF_BIT); else KEYREF_PORT &= (uint8_t)~_BV(KEYREF_BIT);
  env_apply(o.env);
  g_key_ref = o.key_ref;
}

static inline void outputs_off_isr() {
  GATE_PORT &= (uint8_t)~_BV(GATE_BIT);
  KEYREF_PORT &= (uint8_t)~_BV(KEYREF_BIT);
  env_apply(0);
  g_key_ref = 0;
}

static inline bool ld_read() {
  bool ld = (LD_PINR & _BV(LD_BIT)) != 0;
#if CW_USE_MUXOUT_LD
  ld = ld && ((MUX_PINR & _BV(MUX_BIT)) != 0);
#endif
  return ld;
}

ISR(TIMER1_COMPA_vect) {
  // 1) apply the outputs computed in the previous tick -> constant latency, minimal jitter
  if (g_tx) outputs_apply(g_next);

  // 2) lock monitor
  if (ld_read()) {
    if (g_ld_high < 255) ++g_ld_high;
    g_ld_low = 0;
  } else {
    if (g_ld_low < 255) ++g_ld_low;
    g_ld_high = 0;
  }
  if (g_monitor && g_ld_low >= CW_LOCK_LOSS_TICKS) {
    CE_PORT &= (uint8_t)~_BV(CE_BIT);  // ADF4351 power-down: RF off within one tick
    outputs_off_isr();
    cw_sched_stop();
    g_tx = 0;
    g_rf_keyed = 0;
    g_monitor = 0;
    if (!g_fault) g_fault = FAULT_LOCK_LOST;
  }

  ++g_ticks;

  // 3) compute the next tick's outputs
  if (g_tx) {
    if (!cw_sched_step(&g_next)) {
      g_tx = 0;
      outputs_off_isr();
    }
#if CW_KEYOFF_RF_MUTE && !CW_FORCE_SAFE_TEST
    // 4) ECR-022 second key-off mechanism: one R4 write (~45 us) on each change of the mute request
    else if (g_rf_keyed && g_next.rf != g_rf_state) {
      adf_rf_mute_isr(g_next.rf != 0);
      g_rf_state = g_next.rf;
    }
#endif
  }
}

void hal_outputs_safe() {
  uint8_t sreg = SREG;
  cli();
  g_tx = 0;
  g_rf_keyed = 0;
  cw_sched_stop();
  GATE_PORT &= (uint8_t)~_BV(GATE_BIT);
  KEYREF_PORT &= (uint8_t)~_BV(KEYREF_BIT);
  TCCR2A &= (uint8_t)~(_BV(COM2B1) | _BV(COM2B0));
  ENV_PORT &= (uint8_t)~_BV(ENV_BIT);
  CE_PORT &= (uint8_t)~_BV(CE_BIT);
  g_key_ref = 0;
  SREG = sreg;
}

void hal_timers_init() {
  uint8_t sreg = SREG;
  cli();
  // Timer2: fast PWM, TOP = 0xFF, no prescaler -> 16 MHz / 256 = 62.5 kHz on OC2B (D3).
  // COM2A = 0: OC2A (D11) stays disconnected because D11 is SPI MOSI. COM2B = 0 until keying.
  TCCR2A = _BV(WGM21) | _BV(WGM20);
  TCCR2B = _BV(CS20);
  OCR2B = 0;
  TIMSK2 = 0;
  // Timer1: CTC (OCR1A), prescaler 8 -> 2 MHz; OCR1A = 499 -> 4 kHz tick (250 us).
  TCCR1A = 0;
  TCCR1B = _BV(WGM12) | _BV(CS11);
  TCNT1 = 0;
  OCR1A = (uint16_t)(F_CPU / 8UL / CW_TICK_HZ - 1UL);
  TIFR1 = _BV(OCF1A);
  TIMSK1 = _BV(OCIE1A);
  SREG = sreg;
}

uint32_t hal_ticks() {
  uint32_t t;
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) { t = g_ticks; }
  return t;
}

uint8_t hal_ld_high_ticks() { return g_ld_high; }
bool hal_ld_now() { return ld_read(); }

void hal_lock_monitor(bool armed) {
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
    g_ld_low = 0;
    g_monitor = armed ? 1 : 0;
  }
}

void hal_tx_start(uint8_t gap_units, bool repeat) {
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
    cw_sched_start(gap_units, repeat);
    cw_sched_step(&g_next);  // first interval's outputs, applied at the next tick
    g_tx = 1;
  }
}

#if CW_TEST_CARRIER
void hal_tx_start_carrier(uint8_t gap_units, uint32_t hold_ticks) {
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
    cw_sched_start_carrier(gap_units, hold_ticks);
    cw_sched_step(&g_next);
    g_tx = 1;
  }
}
#endif

bool hal_tx_active() { return g_tx != 0; }

void hal_tx_stop() {
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
    g_tx = 0;
    g_rf_keyed = 0;
    cw_sched_stop();
    outputs_off_isr();
  }
}

uint8_t hal_isr_fault() { return g_fault; }

void hal_emergency_off() {
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) { g_monitor = 0; }
  hal_outputs_safe();
}

bool hal_rf_arm_jumper() { return (ARM_PINR & _BV(ARM_BIT)) == 0; }

uint8_t hal_key_ref_now() { return g_key_ref; }

void hal_rf_keyed(bool keyed) {
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
    g_rf_keyed = keyed ? 1 : 0;
    g_rf_state = 1;  // adf_rf_enable() has just written the RF-on word
  }
}
