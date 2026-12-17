# Owner working assumptions in place of TA / INSTED answers (DR-014, owner Message 21, 2026-12-17)

The owner decided not to wait for TA/INSTED answers.

Rules:
- Each open question from `reports/ta_insted_questions_draft.md` (kept for reference only) gets a working assumption.
  The design and the tests follow that assumption.
- Where the question is about a **missing number** rather than a permission, the value is ASSUMED and labelled.
- Results that rest on ASSUMED numbers are at most PASS WITH CONDITIONS.

| # | Question (draft) | Working assumption | Rationale | Affected requirements / tests |
|---|---|---|---|---|
| 1 | GS antenna type, gain, polarisation | **GS antenna gain 0 dBi (ASSUMED, deliberately low).** Polarisation loss 3 dB: our linear dipole against a circular or roughly co-aligned linear GS antenna, with the operator setting the dipole orientation (TP-2). **Plus 20 dB terrestrial excess loss (ASSUMED)** for the 500 m ground path: two-ray / plane-earth loss at 1.5 m and ~15 m heights exceeds free space by ~11 dB; 20 dB covers that plus obstruction | Conservative low gain; the excess-loss term stops free-space optimism on a ground path | R-09; `calculations/link_budget.py` (`owner_assumed_case_DR014`) |
| 2 | Feed-line loss GS → RTL-SDR | **4 dB (ASSUMED).** Typical RG-58-class coax at ~150 MHz is in the order of 16–20 dB/100 m (generic manufacturer catalogue values, not fetched for this project), so 4 dB ≈ 20 m plus connectors | High, to be conservative | R-09 |
| 3 | Receiver sensitivity for the CW decoder | **−120 dBm (ASSUMED)** = −174 dBm/Hz + 10 log₁₀(2500 Hz) + NF 10 dB + required SNR 10 dB. 2.5 kHz is a wide audio passband (worse than a 500 Hz CW filter); NF 10 dB is pessimistic for an R820T-class RTL-SDR | Conservative bandwidth, NF and SNR | R-09 |
| 4 | Maximum safe RTL-SDR input (Stage 1b) | **Assume a 0 dBm damage limit and linear operation only below −40 dBm (ASSUMED, conservative).** TP-1B uses **≥ 70 dB of fixed attenuation** (first pad rated ≥ 1 W). At the +10 dBm worst-case transmitter output, the receiver input is then ≤ −60 dBm: 60 dB below the assumed damage limit, 20 dB below the linear limit | Strict safety margin; the attenuators come from INSTED or the lab (no purchase) | Stage 1b safety; `test/procedures/TP-1B_conducted_decode.md`; link_budget `stage1b_note` |
| 5 | Rise/fall ≈ 5 ms definition and tolerance | **Strictest reading:** 10–90 % of the RF **envelope amplitude** (voltage), target 5.0 ms, **accepted 4.5–5.5 ms** for both rise and fall. The 10–90 % of **power** is also reported | Amplitude-based 10–90 % is the usual keying definition; ±10 % is tighter than "≈" | R-04/R-05 keying; C9; TP-1A envelope step |
| 6 | OBW 99 % method | **Strictest reading:** 99 % power bandwidth of the **whole repeated message**, analyser in max-hold, RMS detector, RBW ≤ 100 Hz, span 20 kHz; limit 5 kHz (R-07). Simulation (C9) evaluates the full-message spectrum and also the worst single edge | Max-hold over the whole message is the worst case | R-07; C9; TP-1A |
| 7 | Morse timing tolerance | **±1 % on every element and gap** (dit 60 ms at 20 WPM) and ±1 % on the total message duration | Strict; the crystal-timed firmware meets it by a wide margin (firmware tests) | R-03/R-05; C14; TP-1B decode timing |
| 8 | Key-off carrier leakage | **≤ −50 dBc** at J_ANT in key-off (unchanged design target). Stricter than treating the residual carrier as a spurious emission at the R-08 −40 dBc limit | Strictest reasonable | C8; TP-1A key-off step |
| 9 | Must the PA be installed? | **Yes: the PA is fitted and tested as designed** (+3 dBm setpoint, ≤ +10 dBm worst case) | Covers the rubric either way; all PA analyses already assume it fitted | R-06; rubric PA |
| 10 | Does the diode RF switch count as "one other designed block"? | **Yes.** The double-π 1N4148W switch with its envelope driver is the designed block; design and simulation evidence in `reports/switch_pa_es_retune.md` and `simulation/rf_switch` | Design Instruction §5.2 lists "RF switch" among the student-designed blocks | Rubric |
| 10a | Bench DC supply acceptable as "own power supply" (R-12)? | **Yes (Configuration A, DR-005):** the transmitter runs from a bench DC supply at 4.0 V (3.7–4.2 V); battery path DNP; TX and idle currents are reported (R-12) | Owner decision; no protected 18650 at ES | R-12; G6 B1/B2; TP-0 |
| 11 | Group number | Placeholder `GroupXX` in file names until known | Not a design input | Report naming only |
| 12 | INSTED attenuators, dummy load, VNA | **Assume INSTED/lab provides fixed attenuators, a 50 Ω load and VNA access** (Design Instruction §7, §10.3). If not available, the test is BLOCKED (no purchase without owner approval) | Instruction text | TP-1A/1B/2 set-ups |
| 13 | Submission and test dates | No dates assumed; work continues to Design Freeze | — | Schedule |
| R-10 | Is an Arduino Nano permitted (R-10 "no prohibited modules")? | **Permitted (owner decision DR-014).** Source text agrees (Design Instruction v1.0, 2026-11-28): R-10 "Only one MCU shall be used, and no prohibited modules (Section 2)"; §2 item 1 prohibits "ready-made RF modules"; §2 item 3 "… and one MCU development board are allowed"; §5.1 "One MCU development board (e.g. Arduino, …)" | Explicit in the source | R-10 → PASS |

Link-budget result with assumptions 1–3: see `calculations/output/link_budget.json` → `owner_assumed_case_DR014`.
R-09 status: **PASS WITH CONDITIONS** at most (assumed data).
