// Morse keying scheduler core - see cw_scheduler.h. Python port: firmware/tools/scheduler_model.py
#include "cw_scheduler.h"

#include "config.h"
#include "envelope_table.h"
#if !ENV_TABLE_CALIBRATED
#warning "Envelope table UNCALIBRATED for the ECR-008 switch driver (RK-23): measure firmware/calibration/switch_attenuation.csv before RF tests"
#endif
#include "morse_table.h"

#if defined(__AVR__)
#include <avr/pgmspace.h>
#define RD8(p) pgm_read_byte(p)
#else
#define RD8(p) (*(p))
#endif

static_assert(ENV_TABLE_TICK_HZ == CW_TICK_HZ, "envelope table tick rate != CW_TICK_HZ");
static_assert(ENV_RAMP_TICKS % 2 == 0, "ramp must have an even number of ticks");
static_assert(MORSE_ELEMENT_COUNT < 255, "element index is uint8_t");

// K = ticks per unit * WPM = 1200 ms * TICK_HZ / 1000
static const uint32_t K_TICKS = 1200UL * CW_TICK_HZ / 1000UL;
// Shortest element (1 unit at CW_WPM, floor) must hold a full ramp so ramps never overlap.
static_assert(K_TICKS / CW_WPM >= (uint32_t)ENV_RAMP_TICKS + 1, "ramp longer than one Morse unit");
static const uint16_t HALF = ENV_RAMP_TICKS / 2;

// --- state (only touched from the tick ISR once started) ---
static uint8_t  s_idx;        // 0 = gap, 1..N = MORSE_SEQ[idx-1]
static uint8_t  s_state;      // key state of current element
static uint8_t  s_prev;       // key state of previous element (0 before the very first gap)
static uint8_t  s_next;       // key state of next element (0 after the final gap)
static uint16_t s_cum;        // cumulative units at start of current message element
static uint32_t s_len;        // length of current element in ticks
static uint32_t s_n;          // tick index within current element
static uint8_t  s_gap_units;
static bool     s_repeat;
static bool     s_finishing;  // current gap is the tail gap (no further message)
static bool     s_running;
static uint32_t s_cycles;
#if CW_TEST_CARRIER
static uint32_t s_carrier;   // 0 = Morse; else key-down ticks of the single carrier element
#endif
#if CW_TEST_CARRIER
#if CW_TEST_ENV_STEPS
// ECR-021 calibration staircase (mirrored by envelope_calibration.CAL_STEP_CODES; host test compares them)
static const uint8_t ENV_CAL_STEPS[] PROGMEM = {
    255, 255, 255, 255, 255, 0, 0, 0, 0, 0, 0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100, 105, 110, 115, 120, 125, 130, 135, 140, 145, 150, 155, 160, 165, 170, 175, 180, 185, 190, 195, 200, 205, 210, 215, 220, 225, 230, 235, 240, 245, 250, 254, 255};
static uint16_t s_step_n;    // ticks in the current step
static uint8_t  s_step_i;    // index into ENV_CAL_STEPS
#endif
#endif

uint32_t cw_ticks_of_units(uint32_t u) { return (u * K_TICKS + CW_WPM / 2) / CW_WPM; }

static uint8_t elem_byte(uint8_t i) { return RD8(&MORSE_SEQ[i]); }

static void enter(uint8_t idx, uint8_t prev_state) {
  s_idx = idx;
  s_n = 0;
  s_prev = prev_state;
  if (idx == 0) {
    s_state = 0;
    s_len = cw_ticks_of_units(s_gap_units);
    s_next = s_finishing ? 0 : 1;  // message always starts with a mark
  }
#if CW_TEST_CARRIER
  else if (s_carrier) {  // single carrier element, then the tail gap
    s_state = 1;
    s_len = s_carrier;
    s_next = 0;
  }
#endif
  else {
    uint8_t e = elem_byte(idx - 1);
    uint8_t u = e & 0x7F;
    s_state = (e & MORSE_STATE_BIT) ? 1 : 0;
    s_len = cw_ticks_of_units(s_cum + u) - cw_ticks_of_units(s_cum);
    s_next = (idx == MORSE_ELEMENT_COUNT) ? 0 : (uint8_t)!s_state;  // ends with a mark -> gap
  }
}

void cw_sched_start(uint8_t gap_units, bool repeat) {
  s_gap_units = gap_units;
  s_repeat = repeat;
  s_finishing = false;
  s_cum = 0;
  s_cycles = 0;
#if CW_TEST_CARRIER
  s_carrier = 0;
#endif
  enter(0, 0);
  s_running = true;
}

#if CW_TEST_CARRIER
void cw_sched_start_carrier(uint8_t gap_units, uint32_t hold_ticks) {
  s_gap_units = gap_units;
  s_repeat = false;
  s_finishing = false;
  s_cum = 0;
  s_cycles = 0;
  s_carrier = hold_ticks > (uint32_t)ENV_RAMP_TICKS ? hold_ticks : (uint32_t)ENV_RAMP_TICKS + 1;
#if CW_TEST_ENV_STEPS
  s_step_n = 0;
  s_step_i = 0;
#endif
  enter(0, 0);
  s_running = true;
}
#endif

void cw_sched_stop() { s_running = false; }
bool cw_sched_running() { return s_running; }
uint32_t cw_sched_cycles() { return s_cycles; }

bool cw_sched_step(CwOut* o) {
  if (!s_running) {
    o->key_ref = 0; o->gate = 0; o->env = 0; o->rf = 0;
    return false;
  }
  uint8_t level;
  bool ramp = false;
  if (s_next != s_state && s_n + HALF >= s_len) {          // first half of the ramp into next
    uint16_t k = (uint16_t)(s_n + HALF - s_len);           // 0..HALF-1
    level = RD8(&ENV_RAMP_UP[s_next ? k : (ENV_RAMP_TICKS - 1 - k)]);
    ramp = true;
  } else if (s_prev != s_state && s_n < HALF) {            // second half of the ramp from prev
    uint16_t k = (uint16_t)(s_n + HALF);                   // HALF..RAMP-1
    level = RD8(&ENV_RAMP_UP[s_state ? k : (ENV_RAMP_TICKS - 1 - k)]);
    ramp = true;
  } else {
    level = s_state ? ENV_FULL_SCALE : 0;
#if CW_TEST_CARRIER
#if CW_TEST_ENV_STEPS
    if (s_carrier && s_state) {                            // steady part of the test carrier: code staircase
      level = RD8(&ENV_CAL_STEPS[s_step_i]);
      if (++s_step_n >= CW_ENV_STEP_TICKS) {
        s_step_n = 0;
        if (++s_step_i >= sizeof(ENV_CAL_STEPS)) s_step_i = 0;
      }
    }
#endif
#endif
  }
  o->key_ref = s_state;
  o->gate = (s_state || ramp) ? 1 : 0;
  o->env = level;
  // ECR-022: RF output muted only inside the steady key-off window of a space/gap: >= CW_MUTE_DELAY_TICKS after
  // the fall ramp, and >= CW_UNMUTE_LEAD_TICKS before the next rise ramp starts.
  o->rf = (s_state || ramp || s_n < (uint32_t)HALF + CW_MUTE_DELAY_TICKS ||
           (s_next && s_n + HALF + CW_UNMUTE_LEAD_TICKS >= s_len)) ? 1 : 0;

  // advance one tick
  if (++s_n >= s_len) {
    uint8_t st = s_state;
    if (s_idx == 0) {
      if (s_finishing) {
        s_running = false;
      } else {
        s_cum = 0;
        enter(1, st);
      }
    }
#if CW_TEST_CARRIER
    else if (s_carrier) {  // carrier element done -> tail gap -> stop (auto-timeout)
      ++s_cycles;
      s_finishing = true;
      enter(0, st);
    }
#endif
    else if (s_idx < MORSE_ELEMENT_COUNT) {
      s_cum += elem_byte(s_idx - 1) & 0x7F;
      enter(s_idx + 1, st);
    } else {  // end of message
      ++s_cycles;
      s_finishing = !s_repeat;
      enter(0, st);
    }
  }
  return true;
}
