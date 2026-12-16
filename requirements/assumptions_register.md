# Assumptions and Open-Issues Register

Revision P0.2, 2026-12-15. Each row: what is assumed, why, impact if wrong, how it will be validated, owner and status. Nothing here is approved for fabrication.

Status key: **OPEN** = work outstanding · **BLOCKED** = an external input is needed · **ASSUMED** = a placeholder value is used in calculations · **CLOSED** = evidence exists.

## A. Course inputs and interpretations

| ID | Item | Assumption / gap | Impact | Validation | Owner | Status |
|---|---|---|---|---|---|---|
| A-01 | Appendix C GS data (antenna type/gain, feed loss, Rx sensitivity) | **[TBS] in course PDF p14.** Values are null in `design_parameters.json`. | R-09 cannot be closed | Formal request to TA/INSTED operator | TA / INSTED | BLOCKED |
| A-02 | Course PDF revision | v1.0 (28 Nov 2026), SHA-256 `d474915f…0653a`, 14 pages, all read | A later revision could change requirements | Compare any new upload with v1.0 | Team | CLOSED for v1.0 |
| A-03 | PA "where used" (s5.2) vs PA scored 2 pts (s8.1) | PA design study performed regardless; physical installation decided by analysis | Possible loss of 2 rubric points if the PA is omitted without TA approval | Written TA clarification | TA | OPEN |
| A-04 | "One other designed block" | RF switch chosen as the additional scored block | Rubric | TA confirmation at design review | Team | PROPOSED |
| A-05 | Schedule dates | All [TBD] in course PDF p7 | Planning | TA | TA | OPEN |
| A-06 | Group number | Unknown; needed for `Group<no>_DesignDocument.pdf` | File naming only | Project owner | Owner | OPEN |
| A-14 | Definition of "~5 ms rise/fall" | Proposed: 10–90 % RF **amplitude** envelope, 5 ms ± 1 ms; raised-cosine shape | R-04 and R-07 pass/fail | TA clarification | TA | OPEN |
| A-15 | OBW99 measurement method | Proposed: analyser OBW function, 99 % power, span ≈ 50 kHz, RBW ≤ 100 Hz, RMS detector, trace averaging, message repeating | R-07 pass/fail | TA clarification; INSTED analyser model | TA | OPEN |
| A-16 | Morse timing tolerance | Course gives no tolerance; proposed ±1 % on each element | R-03/R-05 pass/fail | TA | TA | PROPOSED |
| A-17 | Spurious boundary | ±12.5 kHz (250 % of 5 kHz) as stated in App. B.1 | R-08 classification | Course text (SPECIFIED) | — | CLOSED |
| A-18 | Stage 1b receiver overdrive | +6 dBm − 60 dB = −54 dBm at RTL-SDR input; RTL-SDR max safe input not verified | Possible receiver overload / damage | Ask INSTED for safe input level, add attenuation if needed | INSTED | OPEN |

## B. Hardware choices (project owner)

| ID | Item | Assumption / gap | Impact | Validation | Owner | Status |
|---|---|---|---|---|---|---|
| B-01 | Arduino Nano variant | ES lists only a Nano-compatible stating ATmega328PB, 0 stock (E-6). **328PB is NOT assumed compatible** (owner review 2026-12-16): verify bootloader, clock, pin map, Timer1/Timer2-OC2B and the FW build before use (RK-34) | Supply, logic levels, footprint | Identify ES-listed board, inspect | Owner | OPEN |
| B-02 | ADF4351 orderable part | Bare IC ADF4351BCPZ (LFCSP-32). **ES 2026-12-15: NOT stocked in any form.** Owner approved buying the bare IC outside ES (ECR-002); module still prohibited | Fabrication blocked without part; module would violate R-10 | ES search + datasheet | Team | OPEN |
| B-03 | Reference TCXO | **Owner selected Epson TG2520SMN 32 MHz ±0.5 ppm (ES 005701398), ECR-003.** Output type/level, supply current, which tolerance the ±0.5 ppm denotes, ageing: not yet read from the datasheet | Reference interface, footprint, error budget | Read Epson datasheet | Team | OPEN (part chosen) |
| B-04 | TCXO error-budget terms | ASSUMED: initial ±2 ppm, temp ±0.5, supply/load ±0.2, ageing ±1, reflow ±1 ppm, instrument ±50 Hz → 740 Hz worst case (CALCULATED) | R-02 margin only 260 Hz on these assumptions | Replace with datasheet values | Team | ASSUMED |
| B-05 | Kvco | **30.46 MHz/V at 2349.6 MHz (ADIsimPLL V5.90 model, SIMULATED)**. The earlier 40 MHz/V excerpt value is superseded | Loop bandwidth / phase margin | Datasheet curve / ADIsimPLL | Team | OPEN |
| B-06 | RSET / Icp | 5.1 kΩ → code 7 = 2.50 mA using I_CP,max = 25.5/RSET (to be confirmed against datasheet) | Loop dynamics | Datasheet | Team | OPEN |
| B-07 | PLL loop filter | **ES-B (ECR-007), all parts ES-verified:** C1 4.4 nF (2 × 2.2 nF NP0), C2 147 nF (PEN ‖ C0G), C3 680 pF C0G, R2 232 Ω, R3 1.62 kΩ → 18.7 kHz / 61.1° (independent check on the ADIsimPLL design basis) | PLL stability | Measure lock and close-in spectrum | Team | PROPOSED — ES-verified |
| B-08 | Fundamental feedback (R4 DB23 = 1) | N counts the VCO; plan INT 146 / FRAC 17 / MOD 20 at PFD 16 MHz (RDIV2 = 1, R = 1, ECR-005) | Register image | Datasheet | Team | CALCULATED |
| B-09 | Level translation | Datasheet excerpt: digital I/O abs-max = VDD + 0.3 V, VINH 1.5 V → **5 V drive not allowed; translator REQUIRED** | IC damage risk | Re-confirm in PDF; select ES-listed translator | Team | OPEN (requirement established) |
| B-10 | Power tree | 1-cell 18650 (≈3.0–4.2 V) cannot feed Nano 5 V directly; boost or buck-boost to 5 V + low-noise LDO(s) for 3.3 V proposed | R-12, PLL spurs | Current budget + datasheets | Team | OPEN |
| B-11 | Charging | Charging out of scope: cell removed/charged externally with an approved charger | Battery safety | Owner confirmation | Owner | PROPOSED |
| B-12 | Board partition | 4 boards proposed by owner; RF boards may be merged to reduce interconnect loss | Loss/spurs | Layout study | Team | OPEN |

## C. RF design placeholders used in calculations

| ID | Item | Value used | Basis | Status |
|---|---|---|---|---|
| C-01 | BPF insertion loss | 3.0 dB | Allowance | ASSUMED |
| C-02 | RF switch insertion loss | 1.0 dB | Allowance | ASSUMED |
| C-03 | LPF insertion loss | 1.0 dB | Allowance | ASSUMED |
| C-04 | Interconnect loss | 0.5 dB | Allowance | ASSUMED |
| C-05 | ADF4351 output tolerance | ±3 dB | Allowance pending datasheet | ASSUMED |
| C-06 | PA gain tolerance | ±1 dB (resistor-set feedback gain, pa_study) | Conceptual model | ASSUMED |
| C-07 | Antenna-port setpoint | **+3 dBm** (ECR-004): worst case +8.3 dBm, +9.3 dBm with 1 dB measurement uncertainty | reports/pa_design_study.md | PROPOSED |
| C-08 | Even-harmonic level at source | −20 dBc placeholder | Duty-cycle error unknown | ASSUMED |
| C-09 | TX dipole gain | 2.15 dBi | Ideal half-wave dipole | CALCULATED (ideal) |
| C-10 | Polarisation allowance | 3 dB | Unknown orientation | ASSUMED |
| C-11 | TX feeder loss | 0.5 dB | Allowance | ASSUMED |

## D. Process, tools and lab

| ID | Item | Gap | Status |
|---|---|---|---|
| D-01 | Claude Code version / skills format | `claude` CLI not on PATH; running in the Claude desktop app. Project skills placed in `.claude/skills/<name>/SKILL.md` (supported format) | OPEN (version string not captured) |
| D-02 | Simulators | KiCad 10.0.9, ngspice 47, Qucs-S 26.2.0 installed and smoke-tested (2026-12-15). ADIsimPLL 5.90 installed by the owner 2026-12-16; no EM solver | PARTIAL — PLL design run pending (manual GUI run) |
| D-03 | PCB substrate | FR-4 thickness, εr at 150 MHz, copper weight unknown | OPEN |
| D-04 | CNC / etching capability | Minimum trace/space, isolation width, tool diameter unknown | OPEN — measure coupons |
| D-05 | Instruments | INSTED analyser/VNA models, calibration, uncertainty unknown | OPEN |
| D-06 | Attenuators / dummy loads | Ratings and calibration unknown | OPEN |
| D-07 | ES website access | Listing verification depends on site access (see `bom/es_availability.md`) | OPEN |

## E. Added at milestone M2 (2026-12-15)

| ID | Item | Value used / gap | Source | Status |
|---|---|---|---|---|
| E-01 | Inductor Q at 147 MHz (Murata LQW18AN) | **Murata S2P: 33 nH Q 45.5, 56 nH Q 35.8** (models still use the conservative Q 35) | research/murata_lqw18an_q_notes.md | SPECIFIED (typical) — closed |
| E-02 | Capacitor ESR / ESL, ground return, pad capacitance | 0.2 Ω, 0.6 nH, 0.5 nH per shunt, 0.15 pF per node | filter_synthesis.py | ASSUMED |
| E-03 | Stop-band credibility ceiling | 60 dB maximum credited rejection | filter_design.md | ASSUMED |
| E-04 | 1N4148W carrier lifetime / RF resistance | τ 2–20 ns; Rs = K/I^x ranges | rf_switch.py | ASSUMED. Measure on VNA |
| E-05 | Switch layout isolation floor | 60 dB | rf_switch.py | ASSUMED |
| E-06 | 2SC3355 model (β, fT, Cμ, rb, Le) | generic conceptual set; no S-parameters | pa_study.py | ASSUMED |
| E-07 | Power measurement uncertainty | 1 dB | pa_study.py | ASSUMED |
| E-08 | TCXO supply current; Nano board current; switch and PA currents | ≤ 2 mA; 20–30 mA; ~25 mA; ~34 mA | power_budget.py | ASSUMED |
| E-09 | Boost efficiency, battery usable capacity | datasheet-typical / 80 % of 3.3 Ah | power_budget.py | ASSUMED |
| E-10 | Morse repeat gap | 7 units between messages | firmware config.h | PROPOSED |
| E-11 | ADF4351 accepts register writes with CE low | used for pre-load; firmware rewrites after CE high anyway | firmware | OPEN (datasheet) |
| E-12 | Envelope table | linear raised cosine now. **Must be pre-distorted from the measured switch curve**: the linear table gives −2.47 ms element error at 60 WPM | rf_switch_design.md | OPEN |
| E-13 | Dipole environment | free-space Carter model; ground effect at 0.5 m raises SWR to 1.91 | antenna_design.md | CALCULATED. Tune at ≥ 1.5 m |
| E-14 | GS antenna polarisation | decides horizontal/vertical dipole at Stage 2 | Appendix C TBS | OPEN |

## F. Simulation models (added 2026-12-16)

| ID | Item | Value / source | Status |
|---|---|---|---|
| F-01 | FR-4 substrate for layout-aware filter simulation | εr 4.5, h 1.6 mm, t 35 µm, tanδ 0.02; 0.9 mm traces, 2.5 mm segments, 2 × 0.3 mm vias per shunt part | ASSUMED |
| F-02 | 1N4148 SPICE card | `D_1N4148_1` from TI TLC555.LIB (2011) in the ngspice-47 examples; generic DO-35, not Diotec 1N4148W. Extra Rb 1 Ω and Ls 1 nH added | Third-party generic |
| F-03 | Diode transit time range | 2–26 ns | ASSUMED |
| F-04 | Steering-pair NPN | PN2222 (Fairchild card from the ngspice examples) as a stand-in | Generic |
| F-05 | 2SC3355 large-signal model | No citable SPICE model found (2026-12-16). Conceptual Gummel-Poon card fitted to the pa_study assumptions | CONCEPTUAL |
| F-06 | RF choke DCR | 2 Ω (switch), 1 Ω (PA) | ASSUMED |

## G. Power-rail behavioral model (2026-12-16)

| ID | Item | Value | Status |
|---|---|---|---|
| G-01 | MCP1642B ripple / Rout / Cout / soft-start | 50 mV p-p typical, 150 mV p-p worst / 0.1 Ω / 22 µF / 1 ms | ASSUMED |
| G-02 | BLM18PG121SN1D low-frequency model | 1 µH ∥ 120 Ω, 50 mΩ DCR | ASSUMED |
| G-03 | LDL1117 PSRR | 65 dB DC, 35 dB above 50 kHz; Rout 30 mΩ | ASSUMED (datasheet not read) |
| G-04 | ADF4351 VCO supply pushing | 1–10 MHz/V | ASSUMED |
