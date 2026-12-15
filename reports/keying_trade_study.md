# CW keying trade study: RF switch/envelope vs synthesizer enable

Revision P0.1, 2026-12-15. Status: **PROPOSED recommendation**, backed by CALCULATED envelope-spectrum results. No hardware has been simulated or measured.

## 1. Requirement context

| Item | Value | Status |
|---|---|---|
| Signal | Carrier 146.850000 MHz switched on/off, shaped rise and fall ≈ 5 ms | SPECIFIED (s3.2) |
| OBW99 | ≤ 5 kHz (R-07) | SPECIFIED |
| Spurious boundary | ±12.5 kHz | SPECIFIED (App. B.1) |
| Morse timing | dot = 60 ms at 20 WPM, 20 ms at 60 WPM | SPECIFIED |
| Rise/fall definition | 10–90 % amplitude proposed | OPEN (A-14) |

## 2. CALCULATED envelope spectrum (`calculations/keying_spectrum.py`)

Model: ideal oscillator, the message repeating with a 7-unit gap, edges centred on the nominal boundaries (the 50 % points, so Morse timing is unchanged), fs = 20 kHz.

| Case | OBW99 @ 20 WPM | OBW99 @ 60 WPM | Power outside ±2.5 kHz @ 20 WPM |
|---|---|---|---|
| Hard keying | 215 Hz | 644 Hz | −34.1 dB |
| Raised cosine, total edge 5 ms (10–90 % = 2.95 ms) | 107 Hz | 153 Hz | −61.6 dB |
| Raised cosine, 10–90 % = 5 ms (total 8.47 ms) | 83 Hz | 150 Hz | −61.4 dB |

What this shows:
- Even hard keying meets OBW99 in the ideal model. **So OBW99 is not the main risk.**
- The real risks are:
  - key clicks, which are broadband sidebands about 27 dB stronger with hard keying;
  - transients from the synthesizer itself;
  - phase noise and spurs, which this model leaves out.
- A shaped edge is required by s3.2 anyway.
- At 60 WPM the 8.47 ms edge still fits inside a 20 ms dot. The plateau is only about 11.5 ms, though, so 60 WPM is the limiting case for edge length.

The −61 dB floor for the shaped cases may be limited by the numerical method (sampling and convolution). It is not a predicted emission level.

## 3. Options compared

| Criterion | A. RF switch / variable attenuator after BPF, PLL always locked | B. ADF4351 RF-output enable (R4 DB5) or CE / power-down | C. ADF4351 output-power steps | D. PA bias / supply envelope (if PA fitted) |
|---|---|---|---|---|
| Envelope shaping ≈ 5 ms | Yes: an analog control current through a PIN-diode attenuator can follow a raised-cosine drive | **No**: a digital on/off with fast edges, i.e. hard keying | No: only 4 steps over 9 dB | Partly: shaping is possible, but gain and phase change with bias |
| Frequency transients | None, since the PLL stays locked | CE/power-down forces re-lock: band select ≥ 20–80 µs plus PLL settling, with frequency chirp on every element | None | Possible load pulling of the PLL |
| Key-off isolation | Set by the switch, typically 30–60 dB per stage (to be designed and measured); can cascade | High (the output is off) | Not keying | Low: feed-through through the off PA |
| Morse timing accuracy | Exact; firmware drives the shaping | Lock time adds jitter | — | Exact |
| Course scoring | Becomes the **"RF switch" designed block** (2 pts) | No designed block | — | Part of the PA block |
| Complexity | Moderate (driver plus attenuator) | Lowest | Low | Moderate–high |

## 4. Recommendation (PROPOSED)

**Option A: keep the ADF4351 locked continuously and key with a student-designed PIN-diode RF switch / attenuator placed after the BPF.**

- **Drive:** a shaped (raised-cosine) bias current, made from an Arduino Timer1 PWM table (for example 31.25 kHz carrier, 1 ms update steps) followed by a ≥ 2nd-order RC/active low-pass, or an equivalent shaping network.
- **Isolation:** if one stage gives too little, use a second series/shunt stage, or gate the PA bias (if a PA is fitted) as a back-up.
- **Firmware:** at start-up, MTLD (mute-till-lock) and the ADF4351 RF output stay disabled until digital lock detect is seen. After that, R4 RF-enable is used **only** as a slow safety gate, never for keying.

**Required isolation (to be confirmed):** the course does not set a key-off level. Proposed target: key-off carrier ≤ −50 dBc at the antenna port, so the RTL-SDR CW decoder sees clean gaps after the 60 dB conducted path. This target is PROPOSED and needs TA agreement.

## 5. Verification needed before freeze

1. Switch S21/S11 in the on and off states (simulation once QUCS-S or ngspice is installed, then VNA). Isolation must meet ≥ 50 dB or the agreed figure.
2. Envelope rise and fall time on an oscilloscope through a detector, with the 10–90 % definition agreed (A-14).
3. Close-in spectrum: OBW99 and keying sidebands with narrow RBW (A-15).
4. PLL lock stays continuous during keying: MUXOUT digital LD logged.
5. Decoder test: 10/10 at 20 WPM in the bench conducted setup before Stage 1b.
