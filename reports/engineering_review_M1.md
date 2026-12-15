# Engineering review: Milestone M1 (source audit, requirements, first calculations)

Date 2026-12-15 · Parameters revision P0.2 after ECR-002/003 — see latest run under `simulation/results/regression/`

The transmitter is **not designed, not simulated and not ready to fabricate**. This milestone establishes the requirements baseline, the analysis tools and the list of blockers.

## 1. Status

| Gate | Status | Basis |
|---|---|---|
| G0 Source audit | **PASS** | Course PDF v1.0 read in full: 14 pp including Appendix A figure, App. B and App. C. Archived with SHA-256. No conflicts found between the PDF and the brief (§3 below) |
| G1 Requirements baseline | **PASS (draft)** | `requirements/requirements_matrix.csv`: R-01..R-12, exact text, page refs, acceptance criteria |
| G2 Architecture | OPEN | Keying method recommended; power tree, PA decision and board partition still open |
| G3 Component selection | OPEN | ES (checked 2026-12-15): **ADF4351 not stocked in any form → owner exception ECR-002 approved (bare IC may be bought elsewhere)**; no 25 MHz TCXO → **reference changed to ES-listed 32 MHz TCXO (ECR-003)**; no attenuators, protected 18650, copper-clad or ferric chloride. Translators, LDOs, boost ICs, RF L/C, SMA, 32 MHz TCXO are listed (`bom/es_availability.md`) |
| G4 Analytical design | PARTIAL | §2 |
| G5 Simulation | **BLOCKED** | No simulators installed; loop filter needs ADIsimPLL |

## 2. Engineering results (all CALCULATED unless marked)

| Item | Result | Evidence |
|---|---|---|
| Frequency plan (baseline P0.2, ECR-003) | **32 MHz TCXO (Epson TG2520SMN, ES 005701398), R = 2, PFD 16 MHz, INT 146 / FRAC 17 / MOD 20**, VCO 2349.600000 MHz, ÷16 → **146.850000 MHz, 0 Hz arithmetic error**. 4/5 prescaler (INT 146 ≥ 23 OK). PFD 16 MHz is within the 32 MHz frac-N limit (excerpt). Band-select divider 128 → 125 kHz | `frequency_plan.py`, 15 tests, independent integer check |
| USB tone | 146.850000 − 146.849300 MHz = **700 Hz** = specified tone | test |
| Integer-boundary spur | VCO is 2.4 MHz from 147 × 16 MHz → spur at **±150 kHz** from the carrier (was ±25 kHz with the former 25 MHz plan). Still in the spurious domain, so it must be ≤ −40 dBc, but it lies far outside a 20 kHz loop bandwidth. Fractional channel spacing at the VCO = 16 MHz / 20 = 800 kHz → 50 kHz at the output. Levels OPEN until ADIsimPLL / measurement | `frequency_plan.json` |
| Reference trade (vs 16 MHz PFD baseline) | Former 25 MHz/R=1 plan: −1.9 dB in-band floor but spur at ±25 kHz and no ES TCXO. 32 MHz/R=1 (PFD 32 MHz): −3.0 dB but PFD exactly at the frac-N limit. **Owner chose 32 MHz / R = 2 (ECR-003)** | `frequency_plan.py` cases A–E |
| Integer-N alternatives | 25 MHz with R = 125 (PFD 200 kHz, N = 11748) or 24 MHz with R = 10 (PFD 2.4 MHz, N = 979): exact, but in-band floor +19.0 dB and +8.2 dB worse than the baseline, and no matching TCXO on ES. Not pursued | same |
| Frequency-error budget | ±1 kHz = ±6.81 ppm. With ASSUMED TCXO terms (2 + 0.5 + 0.2 + 1 + 1 ppm) plus a 50 Hz instrument allowance: worst case **740 Hz** → passes with 260 Hz margin, **on assumptions only** | same |
| ADF4351 registers (P0.2) | R5 0x00580005 · R4 0x00C8043C · R3 0x000004B3 · R2 0x18008E42 · R1 0x000080A1 · R0 0x00490088. Safe-mode R4 (RF off) 0x00C8041C. Write order R5 → R0 | `adf4351_registers.py`, 11 tests. Bit map partly excerpt-confirmed (see source register); **PROVISIONAL** |
| Morse | `DE INSTED HELLO K` = 129 units (57 key-down), 7.740 s at 20 WPM. Dot 60 / dash 180 / gaps 60, 180, 420 ms. Sequence SHA-256 f692c66b…; independently counted | `morse_timing.py`, 25 tests |
| Keying spectrum | Ideal OBW99 at 20 WPM: hard keying 215 Hz; ~5 ms raised-cosine 83–107 Hz. Power outside ±2.5 kHz: −34 dB (hard) vs −61 dB (shaped) | `keying_spectrum.py` |
| FSPL 500 m | **69.757 dB** (course formula). Independent Friis 69.765 dB; the 0.008 dB difference comes from the 32.44 constant | `link_budget.py` |
| Link budget | EIRP +7.65 dBm at a +6 dBm setpoint → −65.1 dBm at the GS antenna before GS gain and feed loss. **Status OPEN: Appendix C TBS** | `link_budget.json`, hypothetical sensitivity CSV |
| Harmonic rejection | With the App. B ideal square-wave source: 3f0 needs 36.5 dB (matches the App. B.6 example), 5f0 32.0 dB, 7f0 29.1 dB. With an ASSUMED −20 dBc for even harmonics, 2f0 needs 26 dB. **Ideal-Butterworth LPF screening:** only fc 180 MHz / 7th order meets all harmonics without help from the BPF; a 5th order at 200 MHz gives just 34.1 dB at 3f0 | `harmonic_rejection.py` |
| Level plan / PA | Without a PA: +5 dBm setting − 5.5 dB of assumed losses = −0.5 dBm at the antenna port. **A +6 dBm setpoint reached with a PA could be +12 dBm worst case** under the assumed tolerances (±3 dB source, ±1 dB loss, ±2 dB PA gain) → violates R-06. A setpoint ≤ +4 dBm, a saturated/limited PA stage, or a post-measurement fixed pad is required | `rf_level_plan.py` |

## 3. Requirement impact

| R | Status | Note |
|---|---|---|
| R-01 | OPEN | Hardware needed |
| R-02 | OPEN | Plan is exact; TCXO not selected |
| R-03 / R-05 | OPEN | Golden reference ready; firmware not written |
| R-04 | OPEN | Rise/fall definition needs the TA (A-14) |
| R-06 | OPEN — **design risk** | Setpoint and tolerance strategy must change |
| R-07 | OPEN | Ideal model passes by a wide margin; measurement method needs the TA (A-15) |
| R-08 | OPEN | 150 kHz integer-boundary and 50 kHz-spaced fractional spurs; LPF order |
| R-09 | **BLOCKED** | Appendix C TBS |
| R-10 | OPEN | Design-intent compliant; ADF4351 must be a bare IC |
| R-11 | OPEN | Antenna not designed |
| R-12 | OPEN | ADF4351 alone draws about 112 mA typical / 133 mA max at 3.3 V (excerpt), so the 3.3 V rail must be sized ≥ 150 mA plus TCXO and translator |

No conflicts were found between the course PDF and the brief. Two points the brief flags are confirmed in the PDF:
- the PA is "where used" in s5.2 but still scored 2 pts in s8.1;
- App. C is TBS.

Both are logged (A-01, A-03).

## 4. Safety-relevant findings

1. **5 V Nano logic must not drive the ADF4351.** Digital abs-max is VDD + 0.3 V and VINH is 1.5 V (excerpt). A level translator is mandatory.
2. Over-power risk at the antenna port (R-06) if a PA is added without tolerance control.
3. Stage 1b: RTL-SDR input is up to −50 dBm after 60 dB attenuation; its safe input level must be confirmed with INSTED (A-18).
4. A single 18650 cell (3.0–4.2 V) cannot supply 5 V or run an LDO at 3.3 V near the end of discharge. A boost/buck-boost stage is needed.

## 5. Next actions

**Can proceed autonomously:**
1. Lumped-element BPF/LPF synthesis and scikit-rf analysis (labelled CALCULATED), with Monte Carlo over Q/tolerance, to choose topology and order.
2. Independent 3rd-order passive loop-filter calculation (cross-check only; **not** a fabrication basis).
3. Power budget from datasheet currents; power-tree trade study (boost vs buck-boost, LDO headroom).
4. Arduino firmware skeleton: state machine, SPI writer, Morse scheduler generated from the golden table, safe mode. Compile with arduino-cli; host-side timing test.
5. Dipole first-cut dimensions and matching/balun study.
6. RF switch (PIN attenuator) design calculations.

**Needs owner / TA / operator decision:**
1. **Install ADIsimPLL, KiCad, ngspice/LTspice and QUCS-S** (free, official sources). Owner approval is needed; nothing was installed except pytest and scikit-rf from PyPI.
2. **Request Appendix C data** from the TA/INSTED: GS antenna gain, feed loss and receiver sensitivity, plus the RTL-SDR safe input level.
3. **Ask the TA:**
   - whether a PA must be physically installed;
   - the definition of the 5 ms rise/fall;
   - the OBW99 method;
   - the Morse timing tolerance;
   - the group number.
4. **ES procurement:** (a) ADF4351 — RESOLVED by owner exception ECR-002; (b) reference — RESOLVED: 32 MHz ES TCXO (ECR-003); its Epson datasheet must still be read (output type/level vs REFin ≥ 0.7 Vpp, which ppm the listing quotes); (c) Arduino Nano on ES is a 328PB-compatible with 0 stock — wait, accept, or choose another ES board; (d) protected 18650, copper-clad, ferric chloride and attenuators are not on ES (INSTED provides attenuators/loads per s7/s10.3 — confirm).
5. Someone with working access to analog.com should download the ADF4351 Rev. B PDF into `research/datasheets/` so the unconfirmed register bits can be closed.
