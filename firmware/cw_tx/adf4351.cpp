// ADF4351 SPI driver - see adf4351.h and firmware/README.md (SPI timing section).
#include "adf4351.h"

#include <Arduino.h>
#include <util/atomic.h>

#include "adf4351_regs.h"
#include "config.h"

// ---- compile-time checks on the generated register image --------------------------------
static_assert((ADF4351_R0 & 7UL) == 0 && (ADF4351_R1 & 7UL) == 1 && (ADF4351_R2 & 7UL) == 2 &&
              (ADF4351_R3 & 7UL) == 3 && (ADF4351_R4_RF_ON & 7UL) == 4 &&
              (ADF4351_R4_RF_OFF & 7UL) == 4 && (ADF4351_R5 & 7UL) == 5,
              "register control bits wrong");
static_assert((ADF4351_R4_RF_ON ^ ADF4351_R4_RF_OFF) == (1UL << 5),
              "RF-on and safe R4 must differ only in DB5 (RF enable): output power is fixed");
static_assert((ADF4351_R4_RF_OFF & (1UL << 5)) == 0, "safe R4 must have RF output disabled");
static_assert((ADF4351_R4_RF_ON & (1UL << 10)) && (ADF4351_R4_RF_OFF & (1UL << 10)),
              "MTLD (mute till lock detect) must be set");
static_assert(ADF4351_INIT_SEQ_LEN == 6, "six registers");

#define LE_LOW()  (LE_PORT &= (uint8_t)~_BV(LE_BIT))
#define LE_HIGH() (LE_PORT |= (uint8_t)_BV(LE_BIT))
#define CE_LOW()  (CE_PORT &= (uint8_t)~_BV(CE_BIT))
#define CE_HIGH() (CE_PORT |= (uint8_t)_BV(CE_BIT))

void adf_spi_init() {
  // D10 (SS) is already an output (LE, low) from the early init, so master mode cannot be
  // dropped by SS and SPI.begin()'s "SS high" side effect (which would latch garbage) is avoided.
  LE_LOW();
  SPCR = _BV(SPE) | _BV(MSTR) | _BV(SPR0);  // enable, master, mode 0 (CPOL=0,CPHA=0), MSB first, f/16
  SPSR &= (uint8_t)~_BV(SPI2X);             // 16 MHz / 16 = 1 MHz
  (void)SPSR;
  (void)SPDR;
}

static void spi_xfer(uint8_t b) {
  SPDR = b;
  while (!(SPSR & _BV(SPIF))) {
  }
}

void adf_write(uint32_t w) {
  // Atomic (ECR-022): the tick ISR may also write R4, so a main-loop word is never interleaved (<= 45 us).
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
  LE_LOW();
  spi_xfer((uint8_t)(w >> 24));
  spi_xfer((uint8_t)(w >> 16));
  spi_xfer((uint8_t)(w >> 8));
  spi_xfer((uint8_t)w);
  delayMicroseconds(2);  // t6 LE setup after last CLK (>= 20 ns) + translator delay margin
  LE_HIGH();
  delayMicroseconds(2);  // t7 LE pulse width (>= 20 ns)
  LE_LOW();
  delayMicroseconds(2);  // gap before next word
  }
}

void adf_program_safe() {
  CE_LOW();
  // Pre-load while powered down (harmless if the part ignores it) so that CE rising cannot
  // re-activate an old RF-on image; then power up and write the full sequence.
  for (uint8_t i = 0; i < ADF4351_INIT_SEQ_LEN; ++i) adf_write(ADF4351_INIT_SEQ[i]);
  CE_HIGH();
  delay(1);
  for (uint8_t i = 0; i < ADF4351_INIT_SEQ_LEN; ++i) adf_write(ADF4351_INIT_SEQ[i]);  // R5..R0
}

bool adf_rf_enable(bool safe_mode) {
#if CW_FORCE_SAFE_TEST
  (void)safe_mode;
  return false;  // safe-only build: the RF-on word is not even referenced
#else
  if (safe_mode) return false;
  adf_write(ADF4351_R4_RF_ON);
  return true;
#endif
}

void adf_rf_disable() { adf_write(ADF4351_R4_RF_OFF); }

#if !CW_FORCE_SAFE_TEST
void adf_rf_mute_isr(bool rf_on) { adf_write(rf_on ? ADF4351_R4_RF_ON : ADF4351_R4_RF_OFF); }
#else
void adf_rf_mute_isr(bool) {}  // safe-only build: the RF-on word is never referenced
#endif

void adf_power_down() { CE_LOW(); }
