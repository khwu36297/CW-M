// Morse keying scheduler core. Plain C++ (no Arduino/AVR register access) so it can be compiled
// for a host if a host compiler becomes available; firmware/tools/scheduler_model.py is a line-by-
// line Python port used by firmware/tests.
//
// Timeline (one "cycle"): [gap: CW_GAP_UNITS key-up] [MORSE_SEQ elements ...]. With CW_REPEAT the
// cycle repeats forever; otherwise a final gap is sent (so the last fall ramp completes) and the
// scheduler stops. Element boundaries inside the message are at
//     t(u) = round(u * 1200 / WPM ms)  =  (u * K + WPM/2) / WPM ticks,  K = 1200 * TICK_HZ / 1000
// with u = cumulative units from the first mark, i.e. absolute (no accumulated drift); at WPM that
// divide 4800 (20, 60, ...) the boundaries equal the golden edges exactly.
//
// Envelope: raised-cosine ramp of ENV_RAMP_TICKS centred on every key-state boundary (half before,
// half after) -> 50 % point exactly at the nominal boundary, element durations unchanged.
// key_ref = nominal key state (golden edges); gate = 1 while the envelope is non-zero/ramping.
#ifndef CW_SCHEDULER_H
#define CW_SCHEDULER_H

#include <stdint.h>

#include "config.h"

struct CwOut {
  uint8_t key_ref;  // nominal key command (1 = key down)
  uint8_t gate;     // RF switch / PA gate (1 = path enabled)
  uint8_t env;      // envelope PWM level 0..ENV_FULL_SCALE
  uint8_t rf;       // ADF4351 RF output wanted (0 = steady key-off window: mute, ECR-022)
};

// Start a new transmission (lead-in gap first). Not ISR-safe by itself: call with the tick ISR
// not using the scheduler (see cw_hal.cpp).
void cw_sched_start(uint8_t gap_units, bool repeat);
// Compute the outputs for the current tick interval and advance one tick.
// Returns false (and all-off outputs) once the schedule has finished.
bool cw_sched_step(CwOut* out);
#if CW_TEST_CARRIER
// Continuous-carrier test (ECR-017): lead-in gap, ONE key-down element of hold_ticks, tail gap, stop.
// Same raised-cosine ramps as Morse keying; the timeout is the element length (counted in ISR ticks).
void cw_sched_start_carrier(uint8_t gap_units, uint32_t hold_ticks);
#endif
void cw_sched_stop();
bool cw_sched_running();
uint32_t cw_sched_cycles();  // completed message transmissions

// Boundary tick of cumulative unit count u (exposed for tests/README).
uint32_t cw_ticks_of_units(uint32_t u);

#endif  // CW_SCHEDULER_H
