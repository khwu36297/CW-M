# Project brief (concise) — revision P0.5, 2026-12-15

**Goal:** a CW (Morse) transmitter prototype at 146.850000 MHz sending `DE INSTED HELLO K` at 20 WPM to the KNACKSAT-2 INSTED ground station:
- receiver: RTL-SDR, USB mode, dial 146.849300 MHz, 700 Hz tone, CW decoder;
- verification: Stage 1a/1b conducted tests in the lab, then Stage 2 over the air under INSTED supervision.

**Architecture (PROPOSED):**

`Arduino Nano → (level shift) → ADF4351 + 32 MHz TCXO (RDIV2 = 1, R = 1, PFD 16 MHz with 50 % duty, ECR-005; PLL always locked, frac-N INT 146 / FRAC 17 / MOD 20, ÷16) → BPF (3-pole Chebyshev) → select-on-test π pad → designed double-π 1N4148W switch with ~5 ms raised-cosine envelope → [PA 2SC3355, ≈ 6.9 dB; install TBD by TA] → LPF (7th-order Chebyshev) → J_ANT at +3 dBm → Ø 2 mm dipole ≈ 98 cm`

**Power:** bench DC supply, or a protected 18650 cell → 5 V boost/buck-boost for the Nano, plus a low-noise 3.3 V LDO for the RF section (topology OPEN).

**Status by gate:**

| Gate | Status |
|---|---|
| G0 source audit | PASS. The course PDF (14 pp) was read in full, a source register was created, and the ADF4351 facts are excerpt-level only |
| G1 requirements baseline | PASS (draft). R-01..R-12 are traced; open inputs are logged |
| G2 architecture | PROPOSED complete; awaiting owner/TA review |
| G3 component selection | OPEN. ADF4351 not on ES → owner exception ECR-002 (buy bare IC elsewhere). Reference = ES-listed 32 MHz TCXO (ECR-003) |
| G4 analytical design | Largely complete (CALCULATED): all blocks, firmware FW 0.1.0 compiles |
| G5 simulation | BLOCKED. No simulators installed; ADIsimPLL is needed for the loop filter |
| G6–G12 | NOT STARTED |

See [reports/engineering_review_M2.md](reports/engineering_review_M2.md) for the blockers and the decisions needed.
