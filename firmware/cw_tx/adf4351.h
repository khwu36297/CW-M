// ADF4351 driver: hardware SPI (mode 0, MSB first, 1 MHz), 32-bit words, LE latch pulse.
// All register words come from the generated adf4351_regs.h (no hand-typed values).
#ifndef CW_ADF4351_H
#define CW_ADF4351_H

#include <stdint.h>

void adf_spi_init();
void adf_write(uint32_t word);
// CE low pre-load + CE high + R5..R0 with the SAFE R4 (RF output disabled, MTLD set).
void adf_program_safe();
// Write the RF-on R4 word. Returns false (writes nothing) in safe mode or in a safe-only build.
bool adf_rf_enable(bool safe_mode);
void adf_rf_disable();  // write the safe R4 word (RF output disabled)
void adf_power_down();  // CE low
// ECR-022 keying-synchronous mute (tick ISR only, and only after adf_rf_enable() returned true):
// on = RF-on R4 word, off = safe R4 word. Compiled out in CW_FORCE_SAFE_TEST builds.
void adf_rf_mute_isr(bool rf_on);

#endif  // CW_ADF4351_H
