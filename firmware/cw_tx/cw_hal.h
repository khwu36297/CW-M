// Hardware layer: reset-safe pin init, Timer1 4 kHz tick ISR (scheduler + lock monitor),
// Timer2 62.5 kHz fast PWM envelope on D3 (OC2B), emergency RF-off.
#ifndef CW_HAL_H
#define CW_HAL_H

#include <stdint.h>

#include "config.h"

enum FaultCode : uint8_t {
  FAULT_NONE = 0,
  FAULT_VCC_RANGE = 1,      // POWER_CHECK: bandgap-measured VCC outside window
  FAULT_TABLE = 2,          // POWER_CHECK: Morse table self-test failed
  FAULT_LOCK_TIMEOUT = 3,   // WAIT_LOCK: no stable lock within CW_LOCK_TIMEOUT_MS
  FAULT_LOCK_LOST = 4,      // READY/TRANSMIT: LD low for CW_LOCK_LOSS_TICKS (ISR)
  FAULT_TICK_STALL = 5,     // tick ISR stopped advancing
  FAULT_ARM_REMOVED = 6,    // RF_ARM jumper opened while RF armed
  FAULT_BAD_STATE = 7,      // defensive default
  FAULT_CARRIER_GUARD = 8,  // carrier test (ECR-017): main-loop backstop, ISR timeout did not end the carrier
};

void hal_outputs_safe();          // key/gate/env/CE low (callable any time, also from ISR)
void hal_timers_init();           // Timer2 PWM (output disconnected) + Timer1 tick ISR
uint32_t hal_ticks();             // atomic read of tick counter
uint8_t hal_ld_high_ticks();      // consecutive ticks with lock detect high (saturating)
bool hal_ld_now();
void hal_lock_monitor(bool armed);
void hal_tx_start(uint8_t gap_units, bool repeat);
#if CW_TEST_CARRIER
void hal_tx_start_carrier(uint8_t gap_units, uint32_t hold_ticks);  // test build only (ECR-017)
#endif
bool hal_tx_active();
void hal_tx_stop();               // stop scheduler and force outputs off
uint8_t hal_isr_fault();          // fault raised by the ISR (FAULT_NONE if none)
void hal_emergency_off();         // stop TX, outputs off, CE low (main-loop helper)
bool hal_rf_arm_jumper();         // true = RF_ARM jumper fitted (pin low)
uint8_t hal_key_ref_now();        // current applied key_ref (status/LED)
void hal_rf_keyed(bool keyed);    // ECR-022: RF-on R4 was written (adf_rf_enable true) -> ISR may mute/unmute

#endif  // CW_HAL_H
