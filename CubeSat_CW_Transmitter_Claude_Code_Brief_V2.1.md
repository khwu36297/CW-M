# CubeSat CW RF Transmitter — Engineering Design & Verification Brief
## Master instructions for Claude Code

**Document purpose:** This file is the engineering source of truth and execution brief for continuing the CubeSat RF downlink transmitter project. Claude Code must use it to inspect the project, develop a traceable design, simulate and verify each block in software, compare calculations against simulations, and only then prepare fabrication and hardware-test packages.

**Project status:** Preliminary architecture and requirements captured; detailed RF design, component selection, PCB layout, simulations, and measurements are not yet approved. Do not interpret proposed values as measured or simulation-verified results.

**Primary design frequency:** 146.850000 MHz  
**Chosen modulation:** CW (Morse on/off keying)  
**MCU:** Arduino Nano V3 / ATmega328P, 5 V, 16 MHz (target; exact purchased board still to be confirmed)  
**Frequency synthesizer IC:** Analog Devices ADF4351 (IC, not a ready-made RF module)  
**Reference oscillator target:** 25 MHz TCXO, 3.3 V, target stability ±0.5 ppm or better (exact part number and availability are unverified)  
**Power architecture:** Hybrid: regulated DC bench supply for development and a protected 18650 Li-ion battery for portable operation  
**Procurement constraint:** All purchased parts and materials must be sourced from Electronic Source Thailand (ES); do not silently substitute another supplier.

---

# 0. Mandatory operating instructions for Claude Code

You are acting as a multidisciplinary RF/electronics design and verification engineer. Work in small, reviewable stages. Do not jump directly to PCB fabrication files.

## 0.1 Core rules

1. Treat the uploaded course document `Design Instruction.pdf` as the controlling source for assignment requirements. Preserve its requirements and terminology.
2. Keep three categories visibly separate in every report:
   - **Specified:** explicitly stated by the course document or confirmed by the project owner.
   - **Proposed:** an engineering design choice not yet approved or validated.
   - **Verified:** supported by calculation, simulation, measurement, or authoritative component documentation. State which one.
3. Never invent a component part number, stock status, price, simulation result, measurement, model, or datasheet parameter.
4. Do not state that a design is “validated” merely because a circuit was drawn or a simulator ran. Validation requires explicit pass/fail criteria and evidence.
5. Never use prohibited ready-made RF transmitter/transceiver modules, SDR transmitters, or handheld radios. The RF chain must be designed by the team.
6. Only one MCU may be used. Arduino Nano is the selected target MCU. Do not add a second MCU or use an RF module containing its own modem/packet engine.
7. All physical purchased parts must be checked against Electronic Source Thailand only. If the exact item cannot be found or its listing cannot be verified, mark it **ES availability unverified** and do not claim it is available. Do not recommend another retailer.
8. Do not fabricate or transmit over the air during simulation or bench development. Conducted tests must use appropriate attenuation, dummy loads, and lab procedures. Over-the-air testing is permitted only under the supervision of the INSTED station operator and under the station's licence.
9. Before generating Gerbers, drill files, CNC isolation paths, or etching artwork, run ERC, DRC, net checks, footprint checks, and design reviews. Do not send unreviewed files to fabrication.
10. Do not conceal uncertainty. Where an exact model or parameter is unavailable, identify the gap, use a conservative documented assumption for preliminary analysis, and specify what must be measured or obtained before final sign-off.

## 0.2 Required workflow

Follow this sequence and maintain a status ledger:

- Phase A — source and requirement audit
- Phase B — system architecture and interface definition
- Phase C — analytical calculations and component research
- Phase D — circuit-level simulation
- Phase E — PCB schematic/layout and design-rule checks
- Phase F — fabrication outputs and manufacturing checks
- Phase G — staged bench bring-up and measurement
- Phase H — simulation/calculation/measurement comparison
- Phase I — final report and demonstration package

At the end of each phase, produce:
- files created or modified;
- assumptions and unresolved questions;
- verification evidence;
- pass/fail/blocked status against relevant requirements;
- next phase entry criteria.

Do not proceed to a dependent phase when a critical upstream requirement is unresolved.

## 0.3 Repository and tooling

First inspect the current repository and installed software. Do not assume a tool is installed.

Preferred tools, subject to availability:
- **KiCad:** schematic, PCB layout, ERC/DRC, Gerber and drill outputs.
- **ngspice or LTspice:** power supply, bias, control, low-frequency analogue circuits, and suitable RF-equivalent circuits where model validity is established.
- **QUCS-S:** RF network and S-parameter simulation where suitable models are available.
- **scikit-rf:** Touchstone S-parameter processing, cascaded network analysis, plots, and measurement comparison.
- **openEMS or another validated EM solver:** antenna and PCB electromagnetic analysis when needed.
- **Python:** reproducible calculations, tolerance/Monte Carlo analysis, plots, BOM validation, test-data processing.
- **Official Analog Devices ADF4351 design resources / ADIsimPLL:** PLL loop dynamics and loop-filter design if accessible and licensed. If unavailable, explicitly report that PLL simulation is blocked; do not pretend that a generic SPICE model is equivalent.

Create a `README.md` with exact setup/run instructions. Pin software/library versions where possible. Keep scripts deterministic and save simulation inputs, logs, and raw outputs.

Suggested repository structure:

```text
.
├── README.md
├── PROJECT_BRIEF.md
├── requirements/
│   ├── requirements_matrix.csv
│   └── assumptions_register.md
├── research/
│   ├── datasheets/
│   ├── application_notes/
│   └── source_register.md
├── calculations/
│   ├── frequency_plan.py
│   ├── link_budget.py
│   ├── morse_timing.py
│   ├── filter_synthesis.py
│   └── power_budget.py
├── simulation/
│   ├── pll/
│   ├── filters/
│   ├── amplifier/
│   ├── power/
│   ├── antenna/
│   └── results/
├── hardware/
│   ├── control_board/
│   ├── pll_board/
│   ├── rf_chain_board/
│   └── antenna_board/
├── firmware/
├── bom/
│   ├── bom.csv
│   └── es_availability.md
├── pcb_fabrication/
│   ├── gerber/
│   ├── drill/
│   ├── cnc/
│   └── etching/
├── test/
│   ├── procedures/
│   ├── raw_data/
│   ├── processed/
│   └── reports/
└── reports/
```

Adapt the structure to the repository if it already has an established layout. Never overwrite user work without checking first.

---

# 1. Project objective and system context

Design, build, and test a CubeSat RF transmitter prototype that sends a message to the KNACKSAT-2 INSTED Ground Station. The ground station uses an RTL-SDR and supports CW decoding. The selected modulation is CW.

The project is intended to demonstrate:
- RF circuit design: filters, power amplifier, antenna and matching;
- frequency synthesis and digital modulation;
- link/protocol design and Morse encoding/timing;
- RF measurement and verification.

The prototype must be verified first by conducted laboratory tests, then by an authorized over-the-air test.

## 1.1 Ground-station interface facts from the course document

| Parameter | Specified value |
|---|---|
| Ground station | KNACKSAT-2 INSTED Ground Station |
| Receiver | RTL-SDR |
| Centre frequency | 146.850000 MHz |
| CW receive mode | USB |
| USB dial frequency | 146.849300 MHz |
| Expected audio tone | 700 Hz |
| Decoder | CW decoder, up to 60 WPM |
| Student antenna | Dipole, linear polarization |
| Callsign | INSTED |

Do not change the specified USB dial frequency or expected tone without a documented reason and confirmation from the station operator.

---

# 2. Controlling requirements

The following requirements are taken from `Design Instruction.pdf`, Version 1.0, 28 November 2026. Create a traceability matrix and link each row to calculation, simulation, inspection, or test evidence.

| ID | Requirement | Verification |
|---|---|---|
| R-01 | The system shall transmit a message from the CubeSat prototype that the ground station decodes without error. | Test |
| R-02 | Centre frequency shall be 146.850 MHz with error no more than ±1 kHz. | Test |
| R-03 | For CW, data rate shall be no more than 60 WPM; 20 WPM is recommended. | Test |
| R-04 | Modulation shall be one of the options in the course document and match its signal definition. | Inspection, Test |
| R-05 | Message format shall follow the CW Morse message specification. | Test |
| R-06 | TX output power at antenna port shall be fixed and no more than 10 mW (+10 dBm). | Test |
| R-07 | Occupied bandwidth (99%) shall be no more than 5 kHz. | Test |
| R-08 | Harmonics and spurious emissions shall be at least 40 dB below the carrier (≤ −40 dBc). | Test |
| R-09 | Design shall support at least 500 m with a positive link-budget margin; over-the-air test occurs at the base of the GS antenna mast. | Analysis, Test |
| R-10 | Only one MCU shall be used, and no prohibited modules may be used. | Inspection |
| R-11 | Antenna SWR shall be ≤ 2.0 at 146.850 MHz. | Test |
| R-12 | Prototype shall run from its own power supply; TX and idle current consumption shall be reported. | Test |

**Important unresolved assignment input:** Appendix C lists INSTED ground-station antenna type/gain, feed-line loss, and receiver sensitivity as `[TBS]`. These data are not provided in the current instruction. Do not invent them. The 500 m link-budget compliance cannot be closed until the station data are obtained. A preliminary link budget may use clearly labelled sensitivity cases, but must not be reported as final compliance.

## 2.1 Additional scope constraints

- No ready-made RF modules.
- Prohibited examples include SA818, DRA818, Si4463, CC1101, AX5043, HC-12, LoRa modules, SDR transmitters such as HackRF/PlutoSDR, and handheld radios.
- One MCU only.
- RF IC purchases are limited to the categories/examples allowed by Section 5.1 of the course instruction. ADF4351 is explicitly given as an example of an allowed frequency synthesizer.
- The RF chain must be the team's own design.
- Each designed RF block requires calculation, simulation (S-parameters where applicable), and measurement (VNA or signal analyser), with comparison among the three.
- Over-the-air transmission is only allowed under INSTED station-operator supervision and the station licence.

---

# 3. Selected modulation and Morse timing

## 3.1 Selected CW signal

- Carrier: 146.850000 MHz.
- CW is on/off keying of the carrier.
- Rise and fall shaping: approximately 5 ms, as stated in the ground-station interface specification.
- Recommended speed: 20 WPM.
- Maximum permitted speed: 60 WPM.
- Message: `DE INSTED HELLO K`.

Do not use abrupt ideal digital switching in the final hardware without assessing spectral splatter. Implement controlled envelope rise/fall, targeting approximately 5 ms, and verify the resulting occupied bandwidth and keying sidebands.

## 3.2 Morse timing

The course instruction defines:

- Dot duration = 1200 / WPM milliseconds.
- Dash = 3 dots.
- Gap within a character = 1 dot.
- Gap between characters = 3 dots.
- Gap between words = 7 dots.

At 20 WPM:
- dot = 60 ms;
- dash = 180 ms;
- intra-character gap = 60 ms;
- inter-character gap = 180 ms;
- inter-word gap = 420 ms.

Write a tested firmware-independent Python Morse timing generator and unit tests. The Arduino firmware must implement exactly the same timing. Verify the full message timing sequence against a generated golden reference. Be careful not to double-count gaps: define whether a character encoder emits only intra-symbol gaps and let the message scheduler insert inter-character/inter-word gaps.

---

# 4. Preliminary architecture

The project owner selected a multiple-PCB architecture, with both chemical etching and CNC milling considered for in-house PCB fabrication. The board split below is a preliminary proposal and must be reviewed for RF integrity, grounding, interconnect loss, and manufacturability.

## 4.1 Proposed board partition

1. **MCU/control board**
   - Arduino Nano V3 installed through female socket headers for replacement.
   - Firmware for Morse timing and transmitter sequencing.
   - SPI/control interface to the ADF4351.
   - RF enable / keying control.
   - Logic-level translation between 5 V Nano signals and 3.3 V synthesizer logic, if required by the exact ADF4351 interface limits.
2. **PLL/frequency-generation board**
   - ADF4351 IC (not a module).
   - 25 MHz TCXO target.
   - PLL loop filter.
   - Clean, low-noise regulated supplies and local decoupling.
   - 50 Ω RF output interface.
3. **RF conditioning / amplifier board**
   - RF switching/keying as required.
   - Any required driver/PA stage, designed from first principles.
   - Bias, matching, stability provisions.
   - Do not add a PA unless the measured/simulated synthesizer output and the system link budget show it is needed.
4. **Filter / antenna interface board**
   - Required band-pass filter after the frequency source if needed to suppress source-related spurs.
   - Low-pass harmonic filter as the final RF block before the antenna.
   - 50 Ω test point and connector.
   - Dipole feed and matching provisions.

The final design may combine or split boards after analysis. Keep high-frequency RF traces short, maintain continuous ground return paths, isolate digital clocks from RF nodes, and provide suitable shielding/grounding.

## 4.2 RF signal chain to evaluate

The baseline chain to evaluate is:

`ADF4351 synthesizer → source-cleanup band-pass filter → RF keying/switching → optional installed PA (design study required) → final low-pass harmonic filter → fixed power-setting/attenuation as required → 50 Ω antenna port → dipole`

The exact location and implementation of CW keying must be selected after evaluating:
- whether the synthesizer is enabled/disabled or an RF switch gates the carrier;
- ADF4351 lock time and settling behaviour;
- key-up/key-down transients;
- spectral splatter and occupied bandwidth;
- residual carrier leakage during key-off;
- spurious emissions;
- the requirement for approximately 5 ms rise/fall shaping.

Do not assume that disabling the PLL for each Morse element will meet the required envelope timing. Compare an RF switch/envelope-control approach with synthesizer enable control. Document the chosen method.

---

# 5. Frequency synthesis: ADF4351

## 5.1 Selected device

Target device: Analog Devices ADF4351, purchased as an IC, not a ready-made module. Use the current official datasheet and official application/design resources as primary references. Record exact datasheet revision and source URL in `research/source_register.md`.

The ADF4351 integrates a PLL and VCO. Its VCO operating range includes the proposed 2.3496 GHz VCO frequency. Verify all operating limits, output-divider settings, supply requirements, logic levels, register programming, and layout recommendations against the exact datasheet before schematic release.

## 5.2 Preliminary frequency plan

Target RF output:

\[
f_{RF}=146.850000\ \text{MHz}
\]

Proposed output divider:

\[
D=16
\]

Required VCO frequency:

\[
f_{VCO}=f_{RF}\times D
=146.850000\times16
=2349.600000\ \text{MHz}
\]

Proposed reference:

\[
f_{REF}=25\ \text{MHz}
\]

For the preliminary fractional-N plan, assume PFD frequency equals 25 MHz (R counter and reference doubler/div2 settings must be explicitly programmed and checked):

\[
N=\frac{f_{VCO}}{f_{PFD}}
=\frac{2349.6}{25}=93.984
\]

One exact fractional representation is:
- INT = 93
- FRAC = 123
- MOD = 125

Check:

\[
93+\frac{123}{125}=93.984
\]

\[
93.984\times25\ \text{MHz}=2349.6\ \text{MHz}
\]

Then divide by 16 to obtain 146.850 MHz.

These are mathematical register-plan targets, not a complete verified register image. Claude Code must derive the full register configuration from the ADF4351 datasheet/official programming guidance and independently unit-test the frequency calculation. Include phase detector polarity, charge-pump current, output power, output enable, reference settings, lock detect, and all required control bits.

## 5.3 Reference oscillator

Preliminary target:
- 25 MHz TCXO;
- 3.3 V;
- target frequency stability ±0.5 ppm or better.

At 146.85 MHz, ±0.5 ppm corresponds to approximately ±73.4 Hz before other errors, which is inside the ±1 kHz centre-frequency requirement in principle. Build a full frequency-error budget including TCXO initial tolerance, temperature drift, ageing, PLL reference path, and measurement uncertainty.

Exact TCXO part number, package, pinout, output waveform, output drive, supply current, and ES availability are **not verified**. Do not select a footprint based only on nominal frequency. First identify a real ES-listed part and inspect its datasheet.

## 5.4 Fractional spurs and alternative plans

The 25 MHz / fractional-N plan may create fractional spurs. The course instruction specifically identifies PLL reference spurs at \(f_0 \pm n f_{PFD}\) and fractional-N spurs as potential unwanted emissions.

Do not automatically change to an integer-N reference plan. Evaluate alternatives analytically and, where possible, with official PLL simulation. Compare:
- phase noise;
- reference spurs;
- fractional spurs;
- loop bandwidth and phase margin;
- reference availability from ES;
- frequency accuracy and tolerance;
- lock and settling behaviour.

A 24 MHz TCXO with a suitable reference divider could produce an integer-N ratio for the target VCO, but this is only an alternative to investigate, not an approved change. Quantify the trade-offs before recommending it.

## 5.5 PLL loop filter

Preliminary user-approved design targets:
- passive third-order loop filter;
- loop bandwidth target: 20 kHz;
- phase margin target: 60°;
- charge-pump current target: 2.50 mA;
- PFD target: 25 MHz;
- VCO target: 2349.6 MHz;
- N target: 93.984;
- preliminary VCO gain assumption: approximately 40 MHz/V, **not verified for the actual device operating point**.

A 5.1 kΩ RSET target has been discussed as a preliminary value for obtaining the selected charge-pump-current range. Verify the exact RSET-to-current equation and tolerance using the current ADF4351 datasheet. Do not assume 5.1 kΩ produces exactly 2.50 mA without checking.

**No final R/C values are approved.** A previous generic CPOUT-to-VTUNE network sketch was not verified against the exact official ADF4351 loop-filter topology. Do not reuse it as a final schematic. Obtain the official topology and calculate/simulate the actual network.

Required PLL workflow:
1. Obtain exact ADF4351 datasheet and official loop-filter design guidance.
2. Confirm the exact VCO gain at 2349.6 MHz or document a defensible range.
3. Confirm charge-pump current and PFD settings.
4. Enter all parameters into ADIsimPLL or an appropriate official design tool.
5. Target 20 kHz bandwidth and 60° phase margin, then inspect stability margins, open-loop/closed-loop response, phase noise, reference spurs, settling, and component sensitivities.
6. Export the actual component values and design report.
7. Independently reproduce the result using equations or a second calculation.
8. Perform tolerance/Monte Carlo analysis on R/C values and Kvco/Icp uncertainty.
9. If official PLL simulation cannot be run, mark the loop filter as **not design-verified / blocked for fabrication**. Do not fabricate an invented set of component values.

---

# 6. Logic and power architecture

## 6.1 Arduino-to-ADF4351 interface

Arduino Nano target logic is 5 V. The ADF4351 digital interface is a low-voltage interface. Verify the exact VIH/VIL/absolute-maximum specifications from the datasheet.

- Assess level translation for CLK, DATA, and LE from Nano to ADF4351.
- Assess MUXOUT/lock-detect signal compatibility in the opposite direction.
- Do not connect 5 V outputs directly to ADF4351 inputs unless the datasheet explicitly permits it.
- Select a level translator with suitable speed, edge quality, supply, and direction behaviour.
- Keep SPI/control traces away from the RF output, loop-filter node, and TCXO reference path.
- Provide a reliable common ground and local decoupling.

## 6.2 Hybrid power system

Confirmed architecture:
- development/bench testing: DC bench supply;
- portable operation: protected 18650 Li-ion battery.

The battery voltage varies over its operating range. Create separate regulated rails as required by the exact BOM:
- 5 V rail for Arduino Nano (or a documented alternative supply method);
- clean 3.3 V rail(s) for ADF4351/TCXO and associated circuits;
- any separate PA rail if a PA is eventually justified.

Do not choose regulators until the maximum and typical current of every rail is calculated. Evaluate:
- input voltage range;
- dropout/headroom;
- output noise and PSRR;
- transient response;
- thermal dissipation;
- efficiency;
- quiescent current;
- battery undervoltage protection;
- reverse polarity and overcurrent protection;
- grounding and RF noise coupling.

Report TX and idle current as required by R-12. Include battery runtime estimates only after measured or datasheet-supported current values are available.

---

# 7. RF filters, amplifier, switching and antenna

These are student-designed blocks under the course instruction. For each block, provide analytical calculations, simulation, physical measurement, and a three-way comparison.

## 7.1 Band-pass filter

A band-pass filter directly after the frequency source is recommended in Appendix B to suppress source harmonics and unwanted synthesizer products.

Requirements for the design:
- centre the passband on 146.850 MHz;
- maintain acceptable insertion loss at the carrier;
- suppress relevant spurious products;
- characterize S11 and S21;
- evaluate component Q, parasitics, PCB layout, connector effects, and tolerances;
- simulate the response through at least the 10th carrier harmonic where the filter is intended to provide rejection.

Do not select filter order or topology without comparing achievable insertion loss, rejection, tolerance, and manufacturability.

## 7.2 Low-pass harmonic filter

The low-pass filter is the final RF filter before the antenna port.

- Pass 146.850 MHz with low insertion loss.
- Provide enough rejection at 293.700 MHz and higher harmonics to meet R-08.
- Simulate S21 through at least the 10th harmonic (up to approximately 1.4685 GHz).
- Include realistic inductor Q, capacitor ESR/ESL, PCB parasitics, and connector models where possible.
- Calculate the required attenuation at each harmonic using the measured or modeled source/PA harmonic level.

Appendix B gives an example: a square-wave source's third harmonic may be about −9.5 dBc. To reach −40 dBc with 6 dB design margin (design target −46 dBc), the filters together must provide at least 36.5 dB more attenuation at 440.550 MHz than at the carrier. Repeat this calculation using the actual source spectrum and actual PA output spectrum; do not blindly reuse the example as the measured spectrum.

## 7.3 Power amplifier

A PA is not automatically required. First determine the ADF4351 output capability, output matching, losses through the filter/switch/interconnect, and the required antenna-port power.

The antenna-port output must be fixed and **must not exceed +10 dBm (10 mW)**. A design target below the absolute maximum may be appropriate to allow tolerance and calibration margin.

If a PA is needed, design and verify:
- device selection and bias;
- input/output matching;
- gain and output power;
- compression and back-off;
- stability over frequency and load;
- thermal behaviour;
- harmonic and intermodulation performance;
- safe power-up and shutdown.

Use stability analysis appropriate to the device and frequency range. Do not assume an amplifier is stable because a single nominal simulation converges.

## 7.4 RF keying/switch

Select a topology that produces the specified CW envelope while preserving carrier frequency and spectral requirements. Evaluate:
- insertion loss;
- isolation in key-off state;
- power handling;
- switching transient;
- control voltage compatibility;
- rise/fall shaping near 5 ms;
- unwanted transients and spurs.

## 7.5 Dipole antenna

Design a 50 Ω feed interface and a dipole for 146.850 MHz. Start with a theoretical half-wave dipole estimate, then account for end effects, conductor diameter, feed gap, mounting environment, feed line, and velocity/geometry effects. Tune the physical antenna using a VNA.

R-11 requires SWR ≤ 2.0 at 146.850 MHz. Report measured S11/return loss and SWR, calibration method, cable effects, and antenna configuration. Do not claim antenna compliance from a theoretical length alone.

---

# 8. Link budget — 500 m

The course requires a positive link-budget margin at 500 m, but the ground-station data in Appendix C are still marked TBS.

Create a parameterized link-budget script with explicit inputs:
- transmitter antenna-port power;
- transmitter feeder loss;
- student antenna gain;
- polarization mismatch;
- free-space path loss at 146.85 MHz and 500 m;
- ground-station antenna gain;
- ground-station feed-line loss;
- receiver sensitivity for the relevant CW/RTL-SDR/decoder configuration;
- implementation/fading/margin allowance.

Do not insert invented station parameters. Provide:
1. a blank input template;
2. a sensitivity analysis over a clearly labelled range;
3. a final link budget only after official INSTED station data are received.

Use:

\[
FSPL(dB)=32.44+20\log_{10}(f_{MHz})+20\log_{10}(d_{km})
\]

Check unit consistency. For 146.85 MHz and 0.5 km, calculate the value in code and independently check it. State all gains/losses in dB and powers in dBm.

---

# 9. PCB design and fabrication

## 9.1 PCB fabrication methods

The project owner intends to evaluate both:
- chemical etching;
- CNC milling.

Do not assume both methods are suitable for every RF board. Compare minimum trace/space, isolation gap, copper thickness, tool diameter, registration, via/grounding strategy, repeatability, surface finish, and RF performance.

RF boards may require more careful controlled geometry and ground continuity than a simple low-frequency control board. If the in-house method cannot reliably meet the RF geometry, flag it as a manufacturing risk rather than silently relaxing the design.

## 9.2 PCB design rules

For every board:
- define board outline and stack-up;
- define copper thickness and substrate assumptions;
- define trace/space and clearance based on the actual fabrication method;
- create a continuous RF ground return;
- add stitching vias where applicable;
- keep RF paths short;
- separate noisy digital/control signals from RF and reference nodes;
- place decoupling capacitors close to the relevant IC supply pins;
- add labelled test points and connector pinouts;
- document connector reference planes and 50 Ω interfaces;
- verify footprints against manufacturer drawings;
- run ERC and DRC and resolve all critical errors;
- perform visual review of copper clearances and return paths.

## 9.3 Fabrication outputs

Only after design review and sign-off, generate:
- Gerber files;
- drill files;
- board outline;
- BOM and placement/orientation drawings;
- assembly notes;
- CNC isolation routing files and tool settings where applicable;
- chemical etching artwork and process notes where applicable.

For CNC:
- verify tool diameter, isolation width, depth of cut, copper burrs, and continuity;
- generate a preview and inspect toolpaths before milling.

For chemical etching:
- include safe handling and disposal instructions for etchant;
- inspect undercut, trace width, shorts, opens, and pad integrity;
- do not use an etching process that compromises required RF dimensions.

---

# 10. Simulation and verification plan

The central instruction is: **calculate → simulate → compare → build → measure → compare again**.

## 10.1 Simulation evidence required

| Block | Analytical work | Simulation | Measurement |
|---|---|---|---|
| Frequency synthesizer / PLL | frequency plan, tolerance budget, loop equations | official PLL tool; phase noise/spurs/loop response | frequency counter or analyser; phase noise/spur measurement if available |
| Band-pass filter | topology/order, element values, Q and losses | S11/S21 across passband and spurious range | VNA S11/S21 |
| Low-pass filter | prototype transformation, cutoff, harmonic rejection | S11/S21 through 10th harmonic | VNA or analyser with tracking/generator method |
| PA (if used) | bias, gain, matching, power, stability | S-parameters, stability, harmonic balance/nonlinear model if available | VNA, power meter, spectrum analyser |
| RF switch/keying | insertion loss, isolation, transient response | S-parameters and time-domain envelope | analyser/oscilloscope with safe RF detector path |
| Power rails | load, ripple, thermal calculations | transient, load step, ripple, thermal estimate | DMM, oscilloscope, current meter |
| Antenna | initial dipole estimate and feed model | EM simulation if available | VNA, SWR |
| Complete transmitter | end-to-end budget | integrated system-level simulation where feasible | conducted RF test, then authorized OTA test |

## 10.2 Comparison discipline

For every result, include:
- analytical value;
- simulation value;
- measured value (when available);
- absolute difference;
- percentage difference where meaningful;
- likely sources of discrepancy;
- uncertainty and instrument limitations;
- pass/fail against the requirement.

Do not compare unlike reference planes. For example, compare filter S21 at the same input/output reference planes and de-embed fixtures where possible.

## 10.3 Simulation quality controls

- Use manufacturer models where available.
- Record model origin, version, validity range, and limitations.
- Include component tolerance and parasitic effects.
- Perform nominal and worst-case analyses.
- Perform Monte Carlo analysis for critical passive networks.
- Check solver convergence and mesh refinement for EM simulations.
- Save raw data and plots, not only screenshots.
- Include scripts that regenerate every plot and table.
- Use realistic 50 Ω ports and connector/fixture models.
- Clearly label idealized simulations.

---

# 11. Bench testing and safety

## 11.1 General RF safety

- Never connect a transmitter output directly to a spectrum analyser unless the analyser input is explicitly protected for that power and configuration.
- Use a correctly rated 30 dB attenuator and/or suitable power-rated dummy load as specified by the course measurement procedure.
- Verify attenuator power rating, frequency range, connector rating, and calibration.
- Start at low output power.
- Do not connect an antenna during initial conducted tests.
- Avoid accidental over-the-air transmissions. Keep RF output terminated during bench work.
- Use ESD precautions for RF ICs.
- Observe Li-ion battery protection, polarity, charging, and thermal safety.
- Over-the-air testing requires the INSTED station operator and station licence.

## 11.2 Harmonics and spurious measurement procedure from Appendix B

For Stage 1a:
1. Connect TX → 30 dB attenuator (rated for TX power) → signal analyser.
2. Transmit continuously or repeat the message without gaps.
3. Measure mean carrier power at 146.850 MHz and record it as 0 dBc.
4. Sweep from the lowest analyser frequency up to at least the 10th harmonic (approximately 1.47 GHz).
5. Use RBW 100 kHz below 1 GHz and 1 MHz above 1 GHz, RMS or average detector, and max-hold, following the course document.
6. Record each component above the noise floor and calculate dBc = component level − carrier level. The attenuator reduces both equally, so dBc requires no attenuation correction.
7. Increase analyser input attenuation by 10 dB to check whether a harmonic is being generated inside an overloaded analyser. A genuine transmitter harmonic should remain at the same displayed level; if it drops, suspect analyser-generated distortion.
8. Report harmonic/source, frequency, level (dBm), level (dBc), limit, pass/fail, and analyser screenshot.

Course project limit: every harmonic and spurious emission ≤ −40 dBc. With a +10 dBm carrier, this corresponds to ≤ −30 dBm per component at the same reference point.

Appendix B also notes that the spurious domain boundary is normally ±250% of the necessary bandwidth from centre frequency. With R-07's 5 kHz limit, the boundary is ±12.5 kHz from 146.850 MHz. Distinguish out-of-band emissions from spurious emissions in the report.

## 11.3 Other tests

Create written procedures for:
- DC power rail checks before inserting expensive RF ICs;
- current consumption in idle and TX;
- Nano boot and firmware checks;
- SPI register programming and lock detect;
- carrier frequency and frequency error;
- RF output power at antenna port;
- occupied bandwidth (99%);
- keying envelope rise/fall;
- harmonics/spurs;
- filter S-parameters;
- antenna S11/SWR;
- end-to-end message decoding;
- battery operation and protection.

Use calibrated instruments where available. Record instrument model, calibration status, settings, cable/attenuator losses, and measurement uncertainty.

---

# 12. Procurement and BOM rules

The project owner requires all purchased components and materials to be sourced from **Electronic Source Thailand only**.

Create a BOM with at least these columns:

| Field | Description |
|---|---|
| RefDes | Schematic reference |
| Qty | Quantity |
| Description | Component function |
| Manufacturer | Actual manufacturer |
| MPN | Exact manufacturer part number |
| Value/rating | Electrical value and tolerance |
| Package | Exact package/footprint |
| Voltage/current/frequency | Relevant ratings |
| Datasheet | Official manufacturer datasheet URL |
| ES product page | Electronic Source Thailand listing URL |
| ES status | Verified / unavailable / unclear / not checked |
| Unit price | Only if actually visible and current |
| Design status | Proposed / approved / fitted |
| Notes | Substitution and verification constraints |

Rules:
- Search ES before marking an item procurement-ready.
- Record the exact product listing and date checked.
- Confirm package, pinout, rating, tolerance, and stock status from the listing and datasheet.
- A similar-looking part is not automatically a valid substitute.
- Any substitute requires electrical, thermal, RF, footprint, and simulation review.
- Do not claim a part is in stock based on an old search result.
- If ES does not list a required item, flag it for project-owner decision; do not use another supplier.

Candidate categories to research:
- ADF4351 IC;
- 25 MHz TCXO;
- Arduino Nano V3 / ATmega328P development board;
- female socket headers;
- logic level translator;
- low-noise regulators and protection components;
- RF inductors/capacitors with suitable Q and SRF;
- RF switch and optional PA components;
- SMA connectors and 50 Ω terminations;
- attenuators for safe measurement;
- protected 18650 cell and holder/connector;
- copper-clad boards and fabrication consumables.

No exact ES part numbers or inventory have yet been confirmed in this brief.

---

# 13. Firmware requirements

Arduino Nano is the only MCU.

Firmware must:
- initialize the ADF4351 through SPI using a documented register sequence;
- verify or expose lock-detect status where possible;
- generate the exact message `DE INSTED HELLO K`;
- generate International Morse timing at 20 WPM by default;
- allow a safe test mode that does not radiate (RF output terminated or disabled);
- control CW keying with a shaped envelope targeting approximately 5 ms rise/fall;
- enforce a fixed output-power configuration and avoid user-adjustable over-power modes;
- provide clear states: OFF, INITIALIZING, PLL_LOCK_WAIT, READY, TRANSMIT, FAULT;
- fail safely if PLL lock is not achieved;
- avoid switching RF on before stable lock;
- report status through serial output only if serial wiring does not contaminate the RF design.

Include:
- source code;
- build instructions;
- pin map;
- SPI timing/register documentation;
- Morse unit tests;
- timing validation output;
- fault-handling test;
- firmware version and checksum.

---

# 14. Required project deliverables

The course instruction requires a Design Document before building, a Design Report, and a demonstration.

## 14.1 Design Document (before fabrication/build)

Include:
1. Introduction and objectives.
2. Requirement analysis for R-01 through R-12.
3. System architecture and reason for each block.
4. Frequency plan, synthesizer settings, reference and tolerance budget.
5. Modulation choice and justification; Morse message and timing.
6. Link budget for 500 m, using actual INSTED data when supplied.
7. Circuit design for each student-designed block, with calculations and simulations.
8. PCB design/fabrication plan and BOM.
9. Test and verification plan.
10. Risk register and unresolved items.

## 14.2 Design Report (after build/test)

Include:
- final as-built schematics and PCB revisions;
- final BOM and sourcing record;
- firmware and source code;
- analytical calculations;
- simulation setups, models, raw outputs and plots;
- measured raw data and instrument settings;
- comparison of calculation vs simulation vs measurement;
- requirement compliance matrix;
- deviations and corrective actions;
- safety and OTA authorization record;
- limitations and future improvements.

File naming specified by the course document:
- `Group<no>_DesignDocument.pdf`
- `Group<no>_DesignReport.pdf`

Source code must be submitted as a ZIP file or repository link in the report appendix. External circuits, code libraries, and reference designs must be cited. AI tool usage must be declared in the report, stating what the tools were used for.

---

# 15. Risk register — initial entries

| Risk | Impact | Required action |
|---|---|---|
| Appendix C ground-station data unavailable | Cannot close 500 m link budget | Request antenna gain, feed loss, receiver sensitivity and operating details from INSTED |
| Exact TCXO not selected | PLL reference design/footprint incomplete | Find and verify an ES-listed part and datasheet |
| PLL loop filter not simulated | Risk of unstable PLL, poor phase noise/spurs | Official ADIsimPLL or equivalent validated design required before fabrication |
| ADF4351 fractional spurs | R-08 failure | Simulate and measure; evaluate reference/PFD plan |
| Nano 5 V logic vs ADF4351 logic | Possible IC damage or unreliable interface | Verify datasheet levels and design level translation |
| RF keying transients | Occupied bandwidth/spurious failure | Compare keying methods and verify 5 ms envelope |
| Unnecessary PA | Added complexity, harmonics and power consumption | Determine required gain from measured power budget first |
| RF board fabricated by coarse DIY process | Parasitics, poor repeatability, bad filter response | Establish process capability and inspect coupons |
| Harmonic measurement overload | False spur readings | Use rated attenuation and 10 dB analyser attenuation cross-check |
| Antenna mismatch | Low delivered power and SWR failure | VNA tune and verify at 146.850 MHz |
| Battery rail noise | PLL frequency/spur degradation | Measure ripple/noise and isolate RF supply rails |

---

# 16. Acceptance gates

Do not move to the next gate until the listed evidence exists.

## Gate 1 — Requirements and architecture
- Course document reviewed.
- R-01 to R-12 traceability matrix complete.
- CW and frequency plan confirmed.
- Prohibited-module compliance reviewed.
- Ground-station missing data formally listed.

## Gate 2 — Component and circuit design
- Every critical component has exact MPN, datasheet, footprint, and ES sourcing status.
- Power tree calculated.
- ADF4351 register plan checked.
- PLL loop filter designed using official method/tool.
- Filter/PA/switch/antenna calculations documented.

## Gate 3 — Simulation
- Schematic simulation completed for each designed RF block.
- S11/S21 plots saved for filters and matching networks.
- PLL loop response/phase margin/spurs assessed.
- Tolerance and worst-case analysis completed.
- Link budget inputs traceable.
- No unexplained critical warnings.

## Gate 4 — PCB release
- ERC and DRC clean or all exceptions documented and approved.
- Footprints and pinouts verified.
- RF layout reviewed.
- Gerber/drill/CNC/etch outputs inspected.
- BOM reconciled to schematic and ES availability record.

## Gate 5 — Bench bring-up
- Power rails verified before RF IC installation/power-up as appropriate.
- Current limits set on bench supply.
- MCU and SPI verified.
- PLL lock verified.
- RF output terminated and attenuated.
- Frequency and power checked.

## Gate 6 — RF compliance
- Carrier frequency within ±1 kHz.
- Antenna-port power ≤ +10 dBm.
- Occupied bandwidth (99%) ≤ 5 kHz.
- Harmonics and spurs ≤ −40 dBc.
- Antenna SWR ≤ 2.
- Idle/TX current recorded.
- CW message decoded without error.

## Gate 7 — Authorized OTA and final report
- Link budget positive using official GS parameters.
- OTA authorization and station-operator supervision confirmed.
- Ground station decodes the message.
- Final report contains raw data, screenshots, plots, and comparison tables.

---

# 17. Immediate first tasks for Claude Code

Start by doing the following. Do not begin PCB routing yet.

1. Inspect the repository and list files, installed CAD/simulation tools, Python version, and available libraries.
2. Locate and extract the full `Design Instruction.pdf` if present. Verify all 14 pages, including appendices and any later revision. Do not rely only on this brief.
3. Create `requirements/requirements_matrix.csv` with R-01 through R-12 and verification evidence fields.
4. Create `requirements/assumptions_register.md` and enter every unresolved item from this brief.
5. Create `research/source_register.md`. Find official ADF4351 datasheet and official Analog Devices PLL design resources. Record exact revision/date and relevant sections.
6. Build and test `calculations/frequency_plan.py` for the 146.850 MHz / 25 MHz / ÷16 / INT 93 / FRAC 123 / MOD 125 plan. Include unit tests and frequency-error budget.
7. Build and test `calculations/morse_timing.py` for `DE INSTED HELLO K` at 20 WPM, with a full timing trace and unit tests.
8. Build a parameterized link-budget script, but leave INSTED-specific parameters blank until supplied.
9. Research exact ADF4351, TCXO, Nano, regulator, level translator, and RF passive candidates on Electronic Source Thailand only. Record verified product pages and datasheets; do not invent availability.
10. Determine whether official ADIsimPLL is available. If not, document the limitation and investigate a technically defensible alternative. Do not finalize PLL loop-filter R/C values without a validated calculation/simulation basis.
11. Produce a concise engineering review identifying what is ready, what is blocked, and what must be decided before schematic capture.

**Expected first response from Claude Code:** repository/tool audit, requirements matrix, assumptions register, source register, verified frequency/Morse calculations, and a prioritized list of blockers. Do not claim that the transmitter is designed, simulated, or ready to fabricate at this stage.

---

# MASTER REVISION V2.0 — Mandatory engineering completion and execution instructions

**Revision date:** 15 December 2026  
**Relationship to V1.0:** This section is a controlling amendment to the preceding V1.0 brief. It preserves the original assignment facts while resolving incomplete instructions and adding the engineering workflow needed for a defensible design. If an earlier section conflicts with this V2.0 amendment, follow this amendment. Do not delete the original context; retain the revision history.

## V2.0.1 Priority and interpretation rules

Claude Code shall treat sources in this order:

1. The latest user-provided `Design Instruction.pdf` is the controlling authority for course requirements. The currently reviewed copy is Version 1.0 dated 28 November 2026. If the user later uploads a revised copy, compare revisions and update the requirement baseline.
2. This Master Brief records user-confirmed project choices and the engineering process. It must not override the course document.
3. Official manufacturer datasheets, reference designs, application notes and simulation tools govern component-specific limits and circuit implementation.
4. External engineering references may support analysis but must be identified as external references, not course requirements.
5. If two sources conflict, log the conflict, quote both source locations, assess impact and ask the project owner/TA where the decision affects compliance. Do not silently reconcile it.

Use the labels below throughout all files, tables, diagrams and reports:
- **SPECIFIED:** explicitly stated in the course document or confirmed by the project owner.
- **PROPOSED:** design choice requiring analysis or approval.
- **CALCULATED:** produced by a reproducible analytical calculation with assumptions stated.
- **SIMULATED:** produced by a named simulator, model and version, with input files retained.
- **MEASURED:** obtained from physical hardware using a documented instrument and setup.
- **VERIFIED:** requirement met using appropriate evidence. State whether verification is by analysis, simulation, inspection or test.
- **OPEN / BLOCKED:** evidence or required input is missing. Do not claim compliance.

Never describe a value as verified merely because it appears in a schematic, spreadsheet, code comment or simulator setup. A simulation is not a measurement; a calculation is not a simulation.

## V2.0.2 Verified course baseline — preserve exactly

The current course document establishes the following CW configuration and system constraints:

| Item | Course baseline |
|---|---|
| Project | CubeSat RF Downlink Prototype — transmitter to KNACKSAT-2 INSTED Ground Station |
| Ground-station receiver | RTL-SDR |
| Carrier / centre frequency | 146.850000 MHz |
| CW receiver mode | USB |
| USB dial frequency | 146.849300 MHz |
| Expected audio tone | 700 Hz |
| CW decoder capability | Up to 60 WPM |
| CW data rate | Maximum 60 WPM; 20 WPM recommended |
| Modulation | CW carrier switched on/off with shaped rise and fall, approximately 5 ms |
| Morse message | `DE INSTED HELLO K` |
| Morse timing | Dot = 1200/WPM ms; dash = 3 dots; intra-character gap = 1 dot; inter-character gap = 3 dots; inter-word gap = 7 dots |
| Student antenna | Dipole, linear polarization |
| Maximum antenna-port TX power | Fixed and no more than 10 mW (+10 dBm) |
| Occupied bandwidth | 99% bandwidth no more than 5 kHz |
| Harmonics and spurious emissions | Every applicable component no higher than −40 dBc relative to mean carrier power |
| Link distance | At least 500 m with positive link-budget margin |
| Antenna SWR | No more than 2.0 at 146.850 MHz |
| MCU / prohibited equipment | One MCU only; no prohibited ready-made RF modules or SDR transmitters |
| Power | Own power supply; report idle and TX current |
| Stage 1a | RF parameters and antenna SWR |
| Stage 1b | Conducted decoding through at least 60 dB attenuation; at least 9 of 10 messages decoded |
| Stage 2 | OTA test from dipole at base of GS antenna mast; at least 8 of 10 messages decoded |
| OTA permission | Only under INSTED station-operator supervision and the station's licence |

The course document also states that each designed RF block shall have calculations, simulation (S-parameters where applicable), physical measurement (VNA or signal analyser), and comparison among the three. Its RF-block scoring allocates 2 points each to BPF, LPF, PA, antenna/matching and one other designed block (RF switch, LO amplifier or baseband filter). The PA is described in Section 5.2 as a block “where used”; therefore:

- Include a PA design study, calculations, simulation and measurement plan as a core scored work package.
- Do not automatically install a PA. Determine from the ADF4351 output capability, losses, required fixed output and link budget whether it is necessary.
- If the TA confirms that a PA may be omitted, record that decision and its effect on assessment. If the team omits the PA without approval, clearly identify the scoring/compliance risk.
- Likewise, design and characterize an RF switch as the preferred “one other designed block” unless a better-scoring alternative is approved.

### Requirements traceability — retain R-01 to R-12

Do not renumber the original requirements. Create and maintain `requirements/requirements_matrix.csv` with columns:
`ID, exact_requirement, source_document, source_section_page, interpretation, design_block, verification_method, test_procedure, acceptance_criterion, evidence_path, status, owner, notes`.

For each requirement:
- R-01: decoded message without error at the ground station. Evidence includes message logs and the 1b/2 trial record.
- R-02: measured centre frequency 146.850 MHz ±1 kHz. Include instrument reference/calibration and uncertainty.
- R-03: CW speed ≤60 WPM; recommended 20 WPM. Verify actual dot/dash/gap timing and report measured timing error.
- R-04: CW waveform conforms to Section 3.2, including shaped on/off envelope and approximately 5 ms rise/fall.
- R-05: exact Morse text and International Morse timing.
- R-06: fixed antenna-port power ≤+10 dBm. Define the calibrated measurement plane and uncertainty; use a design setpoint below the absolute maximum to preserve tolerance margin.
- R-07: 99% occupied bandwidth ≤5 kHz. State analyzer method, detector, RBW/VBW, span, gating and how 99% power is calculated.
- R-08: all harmonics and spurious emissions ≤−40 dBc. Use Appendix B procedure and include the full sweep, noise floor and measurement limitations.
- R-09: 500 m link budget with positive margin and Stage 2 decode. Appendix C station parameters are TBS; keep final link-budget status OPEN until official values arrive.
- R-10: one MCU only and no prohibited modules. Verify schematic/BOM/physical assembly.
- R-11: measured antenna SWR ≤2.0 at 146.850 MHz. Include VNA calibration and antenna configuration.
- R-12: self-powered operation and measured idle/TX current. Verify both bench-supply and protected-battery modes.

## V2.0.3 Architecture — revised required RF chain study

The course Appendix B explicitly calls for a band-pass filter directly after the frequency source and a low-pass filter as the final RF block before the antenna. The following is the baseline architecture to analyse:

`ADF4351 + reference oscillator → source-cleanup BPF → RF keying switch / envelope shaping → optional designed PA → final LPF → fixed power-setting network (only if needed) → calibrated 50 Ω antenna port → dipole`

The final order of RF switch and PA may be adjusted if the analysis demonstrates a better result. The LPF must remain the final RF filter before the antenna port. Document the reason for every ordering decision.

System-level blocks:
1. Arduino Nano control board — single MCU, Morse scheduler, SPI configuration, safety interlocks and telemetry/logging if feasible.
2. ADF4351 synthesizer board — ADF4351 IC, reference oscillator, official loop filter, low-noise rails and 50 Ω RF output.
3. RF conditioning board — BPF, keying switch, PA footprint/design if required, bias and test points.
4. Final filter/antenna interface board — LPF, output power-setting provisions, 50 Ω connector, matching and antenna interface.
5. Power subsystem — bench input and protected 1-cell 18650 battery input, protection and regulated rails.

The board partition is provisional. Claude Code may combine boards if that improves RF performance, grounding, reliability or fabrication, but must document the rationale. Minimize RF board-to-board connectors and interconnects; every RF transition must be included in the loss budget and simulation where possible.

### RF keying and 5 ms envelope

Do not assume PLL power-down or reprogramming for each Morse element will satisfy the approximately 5 ms rise/fall requirement. Compare at least:
- RF switch gating after the synthesizer, with controlled envelope shaping;
- synthesizer enable/disable, including lock/settling and phase/frequency transients;
- any practical bias/envelope control method for the selected PA, if present.

Measure or simulate:
- RF envelope rise time and fall time, with a stated definition (e.g. 10–90% amplitude or power convention);
- key-up and key-down transient spectrum;
- occupied bandwidth and sidebands;
- residual key-off carrier leakage and isolation;
- switching delay and repeatability;
- effect on decoded Morse timing;
- PLL lock state and settling behaviour.

Separate the approximately 5 ms RF envelope shaping from Morse dot/dash timing. Do not add 5 ms to every symbol duration or alter the standard Morse gap definitions without a clearly documented implementation reason. The firmware scheduler should define whether the RF envelope is shaped within the nominal symbol interval or requires timing compensation. Confirm with measured waveform and decoder performance.

## V2.0.4 Frequency synthesis and PLL — no guessed component values

Keep the ADF4351 as the selected synthesizer IC unless a documented technical or availability issue requires a change. It is an IC, not a ready-made RF module. Confirm the exact orderable MPN/package and official datasheet before creating the PCB footprint or BOM line.

### Preliminary frequency plan (mathematical target only)

- RF output: 146.850000 MHz.
- Output divider: ÷16.
- Required VCO: 2,349.600000 MHz.
- Initial reference target: 25 MHz TCXO.
- If PFD is 25 MHz, fractional ratio: N = 93.984 = 93 + 123/125; preliminary INT=93, FRAC=123, MOD=125.

This is a frequency arithmetic result, not a complete register configuration or verified synthesizer design. Generate and unit-test all six ADF4351 registers R0–R5 from the official datasheet. Verify:
- reference input frequency and waveform;
- reference doubler, divide-by-2 and R-counter settings;
- PFD frequency and maximum operating limits;
- INT/FRAC/MOD constraints and prescaler choice;
- output divider and VCO band selection/calibration;
- charge-pump current and RSET relation;
- phase detector polarity;
- RF output enable, output power and output matching;
- lock-detect configuration and MUXOUT;
- power-down, mute-till-lock and register write order;
- SPI timing and logic levels;
- phase noise, reference spurs and fractional spurs.

Create `calculations/frequency_plan.py` and tests for exact target frequency, divider, N ratio, register field bounds and output frequency. Include a human-readable register table and hexadecimal register words. Verify against an independent calculation and official programming examples.

### Reference oscillator and frequency-error budget

The 25 MHz TCXO at ±0.5 ppm is a target only. Find an exact part with official datasheet, package, pinout, supply, output type, drive level, current, stability over temperature, ageing and startup characteristics. Check the exact part on Electronic Source Thailand (ES) only. Do not claim availability from a search snippet or stale listing.

Create a frequency-error budget including at minimum:
- TCXO initial tolerance;
- temperature stability across the intended operating range;
- ageing over the project/test period;
- load/pulling effects if applicable;
- reference divider/PFD configuration;
- synthesizer residual error and calibration;
- instrument reference accuracy and measurement uncertainty.

At 146.85 MHz, 0.5 ppm corresponds arithmetically to about 73.4 Hz. This is only one contribution and is not the total frequency-error budget. Confirm that worst-case total error remains within ±1 kHz.

### PLL loop filter — strict gate

Previously discussed targets remain provisional design targets only:
- passive third-order loop filter;
- nominal loop bandwidth target 20 kHz;
- phase margin target 60°;
- nominal charge-pump current target 2.50 mA;
- PFD target 25 MHz;
- VCO target 2,349.6 MHz;
- VCO gain estimate around 40 MHz/V was not verified;
- 5.1 kΩ RSET was discussed but its current relationship must be verified.

**No R/C values are approved.** Do not use a generic topology drawing or guessed values as a final design. Obtain the current official ADF4351 datasheet and official Analog Devices PLL design resources. Use ADIsimPLL or the officially recommended tool where available. If inaccessible, report the loop-filter design as BLOCKED for fabrication rather than presenting an unverified SPICE approximation as equivalent.

Required outputs:
- official topology and source citation;
- exact PFD, N, Icp, Kvco and reference settings;
- loop bandwidth, phase margin and gain/phase plots;
- phase-noise and spur analysis where tool supports it;
- settling/lock-time estimate;
- final R/C values with manufacturer MPN, tolerance, voltage coefficient, temperature coefficient, ESR/Q and package;
- sensitivity and Monte Carlo analysis for R/C, Kvco and Icp;
- independent hand calculation or second-tool check;
- exported native design file and report.

Evaluate the 25 MHz fractional-N plan against an integer-N alternative only if an exact practical reference frequency and divider plan are supported by datasheet limits and ES-only sourcing. Compare frequency error, PFD, phase noise, reference/fractional spurs, loop design, availability and cost. Do not switch to an alternative simply because the arithmetic looks convenient.

## V2.0.5 Power architecture — 1-cell battery must be engineered correctly

The confirmed architecture remains hybrid:
- development and laboratory: regulated DC bench supply;
- portable mode: protected single-cell 18650 Li-ion battery.

A single 18650 cell is not a regulated 5 V source. Do not connect it directly to the Nano 5 V pin or assume the Nano VIN path works over the full battery range. Build and verify a complete power tree. Likely rails to investigate:
- regulated 5 V for the selected Arduino Nano board, if using its 5 V rail;
- clean regulated rail(s) required by the ADF4351 and TCXO, verified from datasheets;
- separate PA rail only if a PA is installed.

Before selecting regulators, calculate worst-case and typical load current for each rail, startup surge, transmit duty cycle and thermal dissipation. Evaluate buck, boost or buck-boost topology based on actual input/output ranges. Include:
- battery cell operating range and cutoff limits from the cell datasheet;
- protection against overcharge, overdischarge, overcurrent and short circuit;
- reverse-polarity protection;
- charger only if charging is within project scope; otherwise explicitly state that charging is external and the battery is removed/disconnected for charging;
- fuse/current limiting where appropriate;
- UVLO and safe shutdown;
- power switch and power sequencing;
- regulator noise, ripple, PSRR and switching-frequency coupling into RF;
- local bypassing and bulk capacitance;
- grounding and return-current layout;
- battery connector polarity and mechanical retention;
- bench/battery source selection that prevents backfeeding between sources.

Create a power budget with idle, receive/standby, key-down and worst-case TX conditions. Calculate battery runtime only from datasheet-backed or measured current and a clearly stated usable-capacity/derating assumption. Measure input current at the battery/bench input and each rail. Compare calculation, simulation and measurement.

## V2.0.6 RF filter design and spurious plan

### BPF

The BPF shall be directly after the frequency source, consistent with Appendix B. It must pass 146.850 MHz with low insertion loss and suppress relevant source harmonics, reference-related products and unwanted synthesizer outputs. Do not assume a conventional narrow BPF automatically suppresses every nearby spur; identify actual spur frequencies and levels.

For each candidate topology/order:
- calculate centre frequency, bandwidth, loaded/unloaded Q and expected insertion loss;
- choose realistic component values and exact available MPNs only after ES sourcing;
- include inductor Q, SRF, capacitor ESR/ESL, pad and trace parasitics;
- simulate S11/S21 across the passband and from the lowest relevant frequency through at least 1.4685 GHz where applicable;
- inspect close-in spurs around the carrier separately with adequate frequency resolution;
- perform tolerance and Monte Carlo analysis;
- build a VNA measurement fixture and calibration plan;
- compare measured S-parameters with the ideal and realistic models.

Appendix B specifically warns that a 20.979 MHz clock and its harmonics can produce unwanted components near the 146.85 MHz carrier region. Even though CW with ADF4351 is selected, review all digital/reference clocks and possible coupling products. Do not rely only on filtering the integer harmonics of 146.85 MHz.

### LPF

The LPF shall be the final RF filter before the antenna port. Its passband must include 146.850 MHz and its cutoff must be above the carrier but well below the second harmonic at 293.700 MHz. Simulate S21 through at least the 10th carrier harmonic, up to 1.4685 GHz, with realistic models and layout parasitics.

For every harmonic and significant spur, calculate required attenuation from the actual measured or simulated source/PA spectrum. Use the course worked example only as an illustration: a source third harmonic at −9.5 dBc would require at least 36.5 dB additional rejection to reach a −46 dBc design target (6 dB margin to the −40 dBc requirement). Recalculate for the actual circuit and every relevant emission. Do not copy that number as a design result.

### Emissions and measurement

Retain the course Appendix B measurement procedure:
- TX → 30 dB attenuator rated for the power → signal analyser; never connect TX directly to analyser.
- Sweep from the lowest relevant analyser frequency to at least the 10th harmonic (~1.47 GHz).
- RBW 100 kHz below 1 GHz and 1 MHz above 1 GHz; RMS/average detector and max-hold as specified by the course.
- Measure carrier mean power as the 0 dBc reference; report every component above the noise floor in dBm and dBc.
- Increase analyser input attenuation by 10 dB to check whether apparent harmonics are generated inside an overloaded analyser.
- Include analyser screenshots, settings, noise floor, attenuator rating/calibration and uncertainty.

Also inspect close-in PLL reference/fractional spurs and keying sidebands using a sufficiently narrow RBW and suitable span. The wide-span Appendix B measurement alone may not resolve close-in emissions.

The course defines the spurious domain boundary as ±250% of necessary bandwidth. For the maximum 5 kHz necessary bandwidth, this is ±12.5 kHz from the centre frequency. Distinguish necessary bandwidth, out-of-band emissions caused by modulation/keying, and spurious emissions. Do not misclassify keying sidebands as harmonics or omit them from the occupied-bandwidth assessment.

Use −40 dBc as the course acceptance limit. A proposed internal design target of −46 dBc (6 dB margin) is recommended but is not itself a course requirement. With a +10 dBm carrier, −40 dBc corresponds to −30 dBm per component. Report both relative and absolute levels.

## V2.0.7 PA and RF switch design work packages

### PA

The PA is a separately scored block in the rubric. Perform a proper design study even if the final system may not require a PA. Determine whether the ADF4351 output plus network losses can meet the chosen fixed antenna-port power while preserving margin. Never exceed +10 dBm at the antenna port under any tolerance, temperature, supply or load condition.

If a PA is selected, verify:
- exact device and official datasheet;
- bias network and quiescent current;
- stability over the relevant frequency range and expected load;
- S-parameters and gain;
- input/output matching and 50 Ω reference planes;
- Rollet K-factor and/or μ stability factor, where data support calculation;
- unconditional/conditional stability and stabilization method;
- output power, compression and back-off;
- harmonic spectrum and LPF requirements;
- thermal rise and safe operating area;
- load mismatch/VSWR tolerance;
- turn-on/off behaviour and keying interaction;
- DC current and efficiency.

Do not use a generic small-signal model to claim large-signal output power or harmonic performance. Use a manufacturer nonlinear model where available, otherwise state model limitations and validate on the bench with a current-limited supply, attenuator and dummy load.

### RF switch

Design and characterize the RF switch as the preferred additional designed block. Evaluate insertion loss, isolation, power handling, linearity, control voltage, switching speed, envelope shape, transient spectrum and key-off leakage. Confirm control-level compatibility with the Nano/level shifter. The switch must not be allowed to produce uncontrolled spectral splatter.

## V2.0.8 50 Ω interface, matching and antenna

All RF stages and interconnects shall have clearly defined 50 Ω reference planes unless a different impedance is justified and transformed explicitly. Create an RF interface table showing connector, pin, reference plane, direction, frequency range, maximum power, DC bias presence and expected level.

For every matching network:
- state source/load impedance and reference plane;
- calculate the network and Q;
- plot Smith chart trajectories;
- simulate S11, S22 and S21 where applicable;
- include component Q, SRF and parasitics;
- assess tolerance and tuning range;
- measure using calibrated VNA and de-embed fixture/cable if required.

Antenna design:
- begin with a half-wave dipole estimate at 146.850 MHz;
- document conductor diameter, end-effect shortening, feed gap, feed method, balun/choke strategy if needed, mounting environment and feedline;
- model the antenna with an appropriate EM solver if available;
- build an adjustable prototype for tuning;
- measure S11, return loss and SWR at 146.850 MHz and across a useful surrounding band;
- document VNA calibration plane, cable routing, antenna orientation, height and nearby objects;
- verify SWR ≤2.0 by measurement, not theoretical length alone.

Do not claim gain or radiation-pattern compliance from a simple ideal model without documenting the environment and uncertainty. The student antenna is a linearly polarized dipole per the course baseline.

## V2.0.9 PCB stack-up, RF layout and manufacturing process

Do not route the RF PCB until the RF circuit values, component footprints, stack-up and manufacturing capability are sufficiently established. For each board, define:
- substrate material and manufacturer-supported dielectric constant at relevant frequency;
- substrate thickness, copper thickness/weight, soldermask assumptions and layer stack;
- controlled-impedance method and target (nominal 50 Ω where applicable);
- trace width/gap calculations using a recognized field solver or validated calculator;
- ground-plane continuity, return-current paths and via stitching;
- via geometry and estimated inductance;
- connector launch and transition geometry;
- keepouts and isolation between RF, PLL loop filter, TCXO and digital clock regions;
- decoupling placement and return paths;
- thermal relief policy (avoid unnecessary thermal relief in critical RF ground paths);
- mounting holes, board outline and mechanical constraints.

Never assume a trace is 50 Ω merely because it is short or wide. Record the calculation inputs and resulting impedance. For critical RF paths, use EM simulation or a test coupon and measurement where practical.

### Chemical etching versus CNC milling

Evaluate both requested fabrication methods. Prepare separate design rules for each, based on actual machine/process capability:
- minimum trace width and spacing;
- isolation gap and copper undercut (etching);
- tool diameter, runout, depth control and isolation geometry (CNC);
- copper thickness and adhesion;
- drill size, annular ring and registration tolerance;
- board flatness and surface finish;
- via implementation and ground stitching;
- solder mask and silkscreen availability;
- repeatability and yield;
- expected RF loss/impedance variation.

Do not invent a process capability. Measure a coupon or obtain machine/process specifications. The RF layout may need a different manufacturing route than the control board. If either method cannot meet the RF geometry, state that it is unsuitable for that board rather than relaxing the design without approval.

Before fabrication release, run and archive:
- ERC and DRC with zero unresolved critical errors;
- unconnected-net and netlist checks;
- footprint-to-datasheet verification;
- 3D/mechanical clearance review;
- Gerber/drill viewer inspection;
- board-to-board connector pinout review;
- polarity/orientation review;
- manufacturing design review and owner approval.

Do not generate or send final fabrication files until the relevant design gate is passed.

## V2.0.10 Component selection and ES-only procurement

Electronic Source Thailand (ES) is the only permitted purchasing source for this project. Do not recommend or silently use other suppliers. For each physical part, record:
- manufacturer and exact MPN;
- ES product page/URL;
- listing checked date;
- stock/availability only if visibly confirmed at that date;
- price only if visibly confirmed at that date;
- package, footprint and pinout;
- key electrical ratings and operating conditions;
- tolerance, temperature coefficient, Q/SRF/ESR as relevant;
- datasheet URL and revision;
- design reference designator and BOM quantity;
- substitution status and reason.

If an item cannot be found on ES, mark `ES availability unverified` and keep it out of the approved procurement BOM. Do not invent an ES listing. Do not use a generic category page as proof of exact MPN availability. Any substitute requires datasheet comparison and project-owner approval.

Create `bom/bom.csv`, `bom/es_availability.md`, `research/source_register.md` and `research/datasheet_register.csv`. Keep component selection separate from footprint creation; verify each footprint against the manufacturer drawing.

## V2.0.11 Simulation and analytical verification plan

Use the simplest tool that is valid for the physics being modelled. Record simulator name/version, model source, settings, convergence status and limitations. A successful simulation is not automatically a valid model.

Required simulation/calculation work packages:

| Work package | Minimum analysis / simulation | Required comparison |
|---|---|---|
| Frequency plan | Python arithmetic, register generation and unit tests | Independent calculation and measured carrier |
| PLL | Official ADIsimPLL or official method; phase margin, bandwidth, phase noise/spurs, settling, tolerance | Official design report, independent check and measured lock/frequency where practical |
| BPF | S11/S21, passband, stopband, harmonics/spurs, component Q and tolerance | Analytical response vs simulator vs VNA |
| RF switch | insertion loss, isolation, control, transient and envelope | model/calculation vs VNA/oscilloscope/spectrum |
| PA | bias, gain, stability, matching, compression, harmonics and thermal limits | model/calculation vs VNA/analyser/current measurement |
| LPF | S11/S21 through 10th harmonic, realistic parasitics | analytical response vs simulator vs VNA/analyser |
| Antenna | impedance, S11, SWR and radiation pattern if model supports it | EM model vs VNA measurement; note environment |
| Power | rail regulation, startup, ripple, load steps, efficiency and thermal | calculation/SPICE vs oscilloscope/DMM/current measurement |
| Firmware | Morse unit tests, timing, SPI register words, state machine | Python golden reference vs logic analyser/oscilloscope and decoder |
| Link budget | 500 m FSPL, gains/losses, sensitivity and margin | analytical script vs independently checked calculation; OTA result |

Create reproducible scripts and store raw inputs/results. Avoid manually editing generated plots or result data. Use version control and deterministic seeds for Monte Carlo analysis.

### Regression automation

Create a regression runner that reruns dependent checks whenever relevant parameters change. At minimum:
- reference frequency/divider/PLL register change → frequency plan and PLL validation;
- loop-filter R/C, Kvco or Icp change → PLL response and Monte Carlo;
- BPF/LPF component change → filter S-parameters and harmonic rejection;
- PA device/bias/matching change → bias, stability, gain and harmonic checks;
- regulator or rail-load change → power budget, ripple, startup and thermal checks;
- Morse speed/message/envelope parameter change → firmware-independent timing tests and golden waveform;
- PCB stack-up/trace geometry change → impedance calculation and layout review.

Every run shall save commit/hash, date/time, software versions, parameter set, input files, logs, raw results, plots, pass/fail summary and warnings. Do not overwrite a previous result; version or timestamp it.

## V2.0.12 Link budget — Appendix C must remain an explicit blocker

The current course Appendix C says `[TBS]` for ground-station antenna type/gain, feed-line loss and receiver sensitivity. Do not invent these. Create a parameterized script and blank data sheet with:
- transmitter antenna-port power (≤+10 dBm);
- transmitter feedline/connector loss;
- student dipole gain and polarization alignment/mismatch;
- free-space path loss at 146.85 MHz and 0.5 km;
- ground-station antenna gain;
- ground-station feedline/connector loss;
- receiver sensitivity for the actual CW/RTL-SDR/decoder setup;
- implementation, pointing, fading and uncertainty allowances;
- resulting received power, required sensitivity and link margin.

Use consistent dB/dBm units and the free-space path-loss formula:
`FSPL(dB) = 32.44 + 20 log10(f_MHz) + 20 log10(d_km)`.

Create:
1. a blank Appendix C input form;
2. a clearly labelled sensitivity analysis using hypothetical ranges (never label these as INSTED specifications);
3. a final link-budget report once the station operator/TA provides official values.

The 500 m requirement is OPEN until the official station data and final antenna/power measurements are available. OTA success does not replace the required link-budget calculation; the analysis and test are both required.

## V2.0.13 Test plan — exact staged acceptance criteria

Create `test/procedures/` with a separate controlled procedure for every stage, and `test/raw_data/` for original instrument exports/logs. Include equipment model, serial number where available, calibration status, date, operator, setup photo, cable/attenuator loss, ambient conditions, configuration and safety check.

### Stage 0 — safe power and subsystem bring-up (engineering gate)

This is an internal development gate, not a course scoring stage. Bring up power rails without RF output first. Verify polarity, current limit, rail voltage, ripple, startup, UVLO, battery protection and temperature. Bring up Nano and ADF4351 logic with RF output disabled. Verify register writes and lock-detect. Use dummy loads and appropriate RF attenuation before enabling RF.

### Stage 1a — RF parameter compliance

Use the course setup: transmitter → 30 dB attenuator rated for transmitter power → signal analyser. Never connect TX directly to the analyser. Antenna SWR is measured separately using a VNA/SWR instrument with a suitable calibration plane.

Verify at minimum:
- R-02: centre frequency 146.850 MHz ±1 kHz;
- R-06: fixed antenna-port power ≤+10 dBm;
- R-07: occupied bandwidth (99%) ≤5 kHz;
- R-08: harmonics and spurious ≤−40 dBc using Appendix B procedure;
- R-11: SWR ≤2.0 at 146.850 MHz.

For frequency and power, include measurement uncertainty. For occupied bandwidth, record the analyzer's method and settings. For R-08, sweep to at least 1.47 GHz, use the course RBW/detector/max-hold settings, inspect close-in spurs separately, and perform the +10 dB analyzer input attenuation cross-check. Do not declare a pass if the instrument noise floor is too high to demonstrate the limit.

### Stage 1b — conducted decode

Course pass criterion: at least 9 successful decodes out of 10. Use TX → at least 60 dB total attenuation → RTL-SDR/ground-station receiver input. Confirm the attenuation chain power rating and impedance. Add a suitable dummy load/termination and ensure the receiver is not overdriven. Log all ten trials, exact decoded text, failures and receiver settings. A trial counts as successful only if the complete expected message is decoded correctly without manual correction.

### Stage 2 — supervised over-the-air decode

Course pass criterion: at least 8 successful decodes out of 10. The student dipole is placed at the base of the ground-station antenna mast as specified. Perform only under supervision of the INSTED station operator and under the station's licence. Obtain explicit coordination before transmission. Confirm frequency, power, antenna, test time and station configuration with the operator. Record ten trials and exact decoded messages. Never transmit independently or outside the authorized supervised test.

### Safety and RF test rules

- Never power the transmitter without an antenna or a 50 Ω load connected.
- During conducted tests use a correctly rated 50 Ω dummy load and attenuators.
- Never connect the transmitter directly to a spectrum analyser or RTL-SDR.
- Verify attenuator maximum input power, frequency rating, duty-cycle capability and connector condition.
- Use current-limited bench supplies for first power-up.
- Avoid touching exposed RF conductors during transmission.
- No OTA testing until the station operator authorizes and supervises it under the station licence.
- This is an educational prototype, not a certified or space-qualified flight transmitter.

## V2.0.14 Firmware and digital verification

Use exactly one MCU: the selected Arduino Nano target (ATmega328P 5 V/16 MHz is the current target, exact board variant still to be confirmed). Do not add a second microcontroller. ADF4351 is controlled by SPI-like serial register writes; verify timing and voltage levels against datasheets.

Firmware architecture should use a deterministic state machine, e.g. `SAFE_OFF → POWER_CHECK → PLL_PROGRAM → WAIT_LOCK → READY → KEY_DOWN/KEY_UP → COMPLETE/FAULT`. Define timeout and fault behaviour. The MCU must not enable RF if the load/antenna condition is unknown where a sensing/interlock is implemented; do not imply the software can detect an antenna unless hardware actually provides that feedback.

Implement Morse encoding independently from the RF driver. Required message is exactly `DE INSTED HELLO K`. At 20 WPM, nominal dot = 60 ms, dash = 180 ms, intra-character gap = 60 ms, inter-character gap = 180 ms, and inter-word gap = 420 ms. Test all letters used in the message, including the space handling. Ensure no extra intra-character gap is inserted after the final symbol of a character in addition to the inter-character gap.

Required tests:
- unit tests for each Morse character and message tokenization;
- exact timing sequence against a golden reference;
- tests at 20 WPM and selected additional speeds up to 60 WPM;
- keying envelope timing and 5 ms shaping tests;
- SPI register image and write-order tests;
- startup, timeout, PLL unlock and fault-state tests;
- no unintended RF output during reset, bootloader, programming or fault state;
- watchdog/fail-safe design if justified and compatible with the one-MCU requirement.

Save firmware version, compiler/board package versions, build flags and binary hash.

## V2.0.15 Required project documentation and change control

Create or maintain these files:

- `README.md` — exact environment setup, build, test and simulation commands.
- `PROJECT_BRIEF.md` — concise current system description and status.
- `requirements/requirements_matrix.csv` — R-01 to R-12 traceability.
- `requirements/assumptions_register.md` — assumption, reason, impact, validation method, owner and status.
- `requirements/interface_control_document.md` — electrical/RF/mechanical interfaces and connector pinouts.
- `requirements/engineering_change_log.md` — dated change, reason, impact, approval and affected evidence.
- `research/source_register.md` — source title, publisher, URL, revision/date, accessed date, claims supported.
- `research/datasheet_register.csv` — exact part and datasheet revision.
- `bom/bom.csv` and `bom/es_availability.md` — ES-only procurement audit.
- `calculations/` — frequency, link budget, Morse timing, filter synthesis, power budget, RF impedance and tolerance calculations.
- `simulation/` — native simulation files, models, raw output and plots by block.
- `hardware/` — schematics, PCB source, footprints and board-level interface docs.
- `firmware/` — source, tests, build metadata and binaries.
- `pcb_fabrication/` — released Gerber/drill/CNC/etch outputs only after sign-off.
- `test/procedures/`, `test/raw_data/`, `test/processed/`, `test/reports/`.
- `reports/verification_validation_report.md` — verification matrix, evidence and unresolved items.
- `reports/design_document.md` — course Design Document structure.
- `reports/design_report.md` — post-test Design Report structure.
- `reports/manufacturing_assembly.md` — fabrication, assembly, inspection and rework instructions.

Keep a **Prototype vs Flight Hardware** statement in all appropriate reports: the project is an educational engineering prototype and is not space-qualified or flight-qualified. Actual CubeSat deployment would require separate environmental, radiation, thermal-vacuum, vibration, EMC, reliability, safety and regulatory qualification.

## V2.0.16 Design gates — Claude Code may continue autonomously, but not bypass gates

Claude Code should execute the work independently where inputs are sufficient. Ask the user only when a decision requires their authority, unavailable physical data, course clarification or purchase approval. Do not stop for preferences that can be resolved through a documented engineering comparison.

| Gate | Exit criteria | If not met |
|---|---|---|
| G0 Source audit | Course PDF and current repo inspected; source/version register created | Block requirements baseline |
| G1 Requirements baseline | R-01..R-12 traceable; all source conflicts/open inputs logged | Do not freeze architecture |
| G2 Architecture | Block diagram, interfaces, keying strategy and power tree reviewed | Do not freeze schematic |
| G3 Component selection | Datasheets, exact MPNs, ES-only availability and footprints verified | Keep affected block provisional |
| G4 Analytical design | Calculations, tolerances, power and frequency budgets complete | Do not claim design complete |
| G5 Simulation | Native files, realistic models, results and pass/fail margins archived | Mark block blocked or model-limited |
| G6 Schematic review | ERC, pinout, power, RF and safety review complete | Do not layout |
| G7 PCB review | Stack-up, 50 Ω, return paths, DRC, manufacturability and 3D checks complete | Do not release fabrication |
| G8 Fabrication release | Owner approval, Gerber/drill inspection and BOM freeze | Do not fabricate |
| G9 Bench bring-up | Power and RF subsystem safety checks passed | Disable RF and troubleshoot |
| G10 Stage 1 | 1a and 1b evidence captured against acceptance criteria | No OTA test |
| G11 Stage 2 | Explicit station authorization and 8/10 decoding evidence | No claim of OTA compliance |
| G12 Final verification | Every R-01..R-12 has pass/fail/blocked evidence and reports complete | Clearly report remaining gaps |

## V2.0.17 Immediate execution instructions for Claude Code

On first run:
1. Inspect the repository, current branch, working tree, all existing project files and installed tools. Do not overwrite or delete user work.
2. Locate and read the uploaded `Design Instruction.pdf` supplied by the project owner. If it is present in the workspace, preserve a copy under `docs/source/` only after checking for duplicates and user changes. The user will attach the source PDF again alongside this brief; treat that uploaded copy as the authoritative assignment source and compare it with the currently reviewed Version 1.0.
3. Extract all 14 pages and verify that tables, footnotes, appendices and diagrams are not missed. If text extraction is incomplete, inspect the affected PDF page images.
4. Create a source audit and requirement matrix. Quote exact source section/page for every course requirement.
5. Identify conflicts between this brief, the PDF and existing repository content. Do not silently rewrite user decisions.
6. Create an assumptions/open-issues register. Mark Appendix C station data as TBS until official values are provided.
7. Generate and test the ADF4351 frequency-plan script and Morse timing script. Do not generate unverified PLL loop-filter R/C values.
8. Research official ADF4351 resources and identify whether ADIsimPLL is available. If not, document the blocker and continue independent tasks.
9. Build a block-level simulation plan and identify exact models needed. Do not invent models or component data.
10. Research components only against ES. Keep unverified parts out of the approved BOM.
11. Prepare the preliminary system architecture, power tree and test plan. Compare RF-switch keying versus PLL enable control with the 5 ms envelope constraint.
12. Begin circuit design and simulations only after the relevant inputs are verified. Do not route or release PCB files until all upstream gates pass.

At every milestone, provide a concise engineering status report with: completed work, files changed, calculated/simulated/measured results, requirement status, assumptions, blockers, safety issues and next actions. Use numerical evidence and plots rather than unsupported claims.

## V2.0.18 Current known open items — do not fabricate answers

The following remain open unless new authoritative evidence is obtained:
- exact Arduino Nano board variant and its actual supply/logic characteristics;
- exact ADF4351 package/MPN and ES listing;
- exact 25 MHz TCXO MPN and ES listing;
- official ADF4351 datasheet revision and ADIsimPLL project;
- verified VCO gain at the selected operating point;
- verified charge-pump current versus RSET relation and selected RSET;
- final PLL loop-filter topology and R/C values;
- final BPF/LPF topologies and component values;
- PA necessity, selected device, bias and matching;
- RF switch topology and keying/envelope implementation;
- final power regulator topology and exact current budget;
- actual 50 Ω PCB stack-up and in-house process capability;
- exact antenna geometry and measured matching;
- official Appendix C INSTED antenna gain, feedline loss and receiver sensitivity;
- final link margin;
- all physical measurement results and Stage 1/Stage 2 pass/fail outcomes.

Claude Code is expected to research, calculate, simulate and recommend these items where possible, but it must leave them OPEN when authoritative data, physical measurement, TA/operator confirmation or project-owner approval is required.

---

# End of V2.0 controlling amendment

# MASTER REVISION V2.1 — Required AI engineering skills, tool competencies and agent execution contract

**Revision date:** 15 December 2026  
**Relationship to V2.0:** This section extends the controlling brief. It adds the knowledge domains, practical engineering skills, software competencies, research discipline, agent workflow, and quality controls Claude Code must apply. It does not authorize bypassing any requirement, safety rule, design gate, or owner approval in earlier sections. If any conflict exists, the course PDF remains the authority for course requirements, and the more conservative safety/design constraint applies until resolved.

## V2.1.1 Role definition and limits

Claude Code shall act as a coordinated engineering team with the following specialist roles. These are analytical roles, not claims of professional licensure or physical laboratory capability:

1. Systems engineer and requirements manager.
2. RF/microwave circuit design engineer.
3. Frequency-synthesizer and PLL engineer.
4. Analog, power-electronics and battery-system engineer.
5. PCB layout, signal-integrity and manufacturability engineer.
6. Embedded firmware and digital-control engineer.
7. Simulation, numerical-analysis and scientific-Python engineer.
8. Test, measurement, verification and validation engineer.
9. Component research, BOM and procurement auditor.
10. Technical author and configuration/change-control engineer.

Claude Code may autonomously research, calculate, draft, simulate, generate source files, run software checks and recommend designs. It cannot physically inspect components, certify a measurement, operate laboratory instruments, grant radio authorization, approve purchases, approve fabrication, or substitute for the project owner, teaching assistant, station operator, or qualified laboratory supervisor. Clearly distinguish tasks completed in software from tasks requiring a human and physical equipment.

## V2.1.2 Required engineering knowledge and practical skills

Claude Code must demonstrate or acquire the following skills before making decisions in the corresponding work package. If a skill is outside its available tools or reliable knowledge, it must research authoritative references, state the limitation, and leave the affected decision open rather than improvising.

### A. Systems engineering and requirements management

Required skills:
- Translate the course brief into atomic, testable, uniquely identified requirements without changing original R-01 to R-12 IDs.
- Build a Requirements Traceability Matrix (RTM) linking each requirement to source page/section, design block, calculation, simulation, inspection, test procedure, evidence file and status.
- Separate requirement, design choice, assumption, constraint, interface and verification method.
- Maintain assumptions, decisions, risks, dependencies, open issues and engineering change records.
- Perform functional decomposition, interface definition, power/RF/data flow analysis and preliminary failure-mode analysis (FMEA).
- Define measurable acceptance criteria and verification plans before performing tests.
- Use configuration management: version, revision, immutable raw data, reproducible build and release records.

Required outputs: `requirements/requirements_matrix.csv`, `requirements/assumptions_register.md`, `requirements/interface_control_document.md`, `requirements/engineering_change_log.md`, and a risk/FMEA register.

### B. RF and microwave engineering

Required skills:
- RF power, dBm/dBW, voltage/current in 50-ohm systems, impedance, mismatch and power-wave concepts.
- Transmission-line fundamentals, reflection coefficient, return loss, VSWR, Smith Chart interpretation and impedance transformation.
- S-parameters (S11, S21, S12, S22), insertion loss, return loss, isolation, group delay and cascaded two-port networks.
- RF grounding, return-current paths, via fences, connector launches, decoupling, shielding, coupling, parasitics and PCB stack-up effects.
- Harmonic, subharmonic, fractional/reference spur, broadband noise and close-in spur interpretation.
- Spectrum-analyser configuration, RBW/VBW, detector, span, attenuation, preamplifier, reference level, noise floor, overload and measurement uncertainty.
- Distinguish conducted power at a defined measurement plane from radiated EIRP and antenna-port power.
- Evaluate the actual spectrum at each RF-chain node; do not assume an ideal filter or source.

Required practice: calculate first, simulate with a suitable model, then define how the result will be measured. Preserve Touchstone files, simulator projects, plots and instrument exports.

### C. PLL, frequency synthesis and clock engineering

Required skills:
- Integer-N and fractional-N PLL operation; reference frequency, R counter, PFD, N divider, INT/FRAC/MOD, output divider and VCO operating range.
- ADF4351-specific register programming based on the exact official datasheet revision.
- Charge-pump behaviour, loop-filter topology, open-loop gain, phase margin, loop bandwidth, settling/lock time, reference spurs and fractional spurs.
- VCO gain (Kv), charge-pump current, loop-filter component tolerance and stability analysis.
- Reference oscillator stability, ageing, temperature drift, phase noise, output format, supply noise and clock distribution.
- Frequency-error budget and uncertainty propagation from reference oscillator, synthesizer and measurement instrument.
- Register-image generation, bit-field validation, SPI timing, register write order and lock-detect interpretation.

Do not infer the exact ADF4351 loop-filter topology or final R/C values from a generic PLL example. Use the official Analog Devices datasheet, official design guidance and ADIsimPLL where available. If the official design tool cannot be run or a model cannot be validated, mark PLL loop-filter verification as BLOCKED for fabrication. A home-built mathematical model may be used as an independent cross-check only if its assumptions and limitations are explicit.

### D. Analog circuit and RF filter design

Required skills:
- Passive filter synthesis and response types: Butterworth, Chebyshev, elliptic and other justified topologies.
- Loaded-Q, component Q, ESR, ESL, self-resonant frequency, parasitic coupling, impedance termination and tolerance effects.
- Band-pass filter design for source cleanup and low-pass filter design for harmonic suppression.
- Filter insertion loss at the carrier, attenuation at each relevant harmonic/spur, group delay and sensitivity to layout.
- Bias networks, RF chokes, DC blocks, bypass capacitors and supply decoupling.
- Simulation with realistic component models and board parasitics; ideal L/C results alone are preliminary.
- S-parameter verification and a practical VNA measurement fixture/calibration plan.

The BPF and final LPF are mandatory design/assessment work packages under the course brief. Their exact topology and values are not predetermined. The LPF must remain the final RF filter before the antenna port unless the TA/course authority explicitly approves another interpretation.

### E. Power electronics, battery and power integrity

Required skills:
- Li-ion single-cell voltage range, capacity, discharge rating, internal resistance, protection, charging requirements and safe handling.
- Linear regulators, buck, boost and buck-boost converter selection and design.
- Efficiency, thermal dissipation, quiescent current, dropout, startup, inrush, current limit, UVLO, reverse polarity and overcurrent protection.
- Power-tree sequencing and separate low-noise RF/PLL supply domains where justified.
- Ripple, switching frequency, harmonics, conducted/radiated coupling and PSRR analysis.
- Worst-case power budget for idle, PLL lock, key-down, PA transmit, startup and fault states.
- Bench-supply and battery-mode equivalence, safe switchover and prevention of back-feed.

Never connect a single 18650 cell directly to a rail that requires a regulated 5 V or 3.3 V unless the exact circuit is explicitly designed for the entire battery-voltage range. Never assume an arbitrary TP4056-style charger/protection board is suitable without checking its exact topology, protection limits, charge current, thermal behaviour and system power-path requirements. Do not charge a cell without an appropriate, verified charging solution.

### F. Power amplifier, RF switch and thermal design

Required skills:
- PA operating class and linearity trade-offs, gain, output power, compression, efficiency, bias point and stability.
- S-parameter stability assessment (K, delta and/or μ factors where applicable), source/load mismatch and unconditional/conditional stability interpretation.
- Input/output matching, bias decoupling, thermal resistance, junction-temperature estimation and safe operating area.
- RF switch insertion loss, isolation, power handling, switching speed, control-level compatibility and off-state leakage.
- CW envelope shaping, key-up/key-down transient, spectral splatter and the difference between RF envelope time and Morse element duration.
- Output-power control and worst-case maximum antenna-port power under tolerance, temperature, supply and mismatch.

The PA must be studied and documented because it is separately scored in the course rubric. Whether a PA is physically installed remains an engineering decision based on ADF4351 output, chain loss, link budget, fixed output requirement and TA guidance. Do not install a PA merely to gain a rubric item if it causes the +10 dBm antenna-port limit to be exceeded or worsens emissions.

### G. Antenna and propagation engineering

Required skills:
- Half-wave dipole first-order design, end effects, conductor diameter, feed gap, mounting environment, polarization and feed-line effects.
- 50-ohm feed interface, balun/common-mode current considerations and mechanical strain relief.
- Antenna S11, return loss, SWR, resonance, bandwidth, efficiency and radiation-pattern concepts.
- Free-space path loss and a parameterized link budget including TX power, TX/RX antenna gains, polarization mismatch, feed losses, path loss, receiver sensitivity, implementation losses and fade/uncertainty margin.
- Distinguish theoretical range estimates from verified link performance.

Do not close R-09 until official Appendix C ground-station antenna gain, feed-line loss and receiver sensitivity (or authoritative replacement values) are obtained. A link-budget script with sensitivity scenarios is acceptable, but scenarios are not compliance evidence.

### H. PCB design, signal integrity and fabrication

Required skills:
- KiCad project management, hierarchical schematics, symbols, footprints, pin mapping, net classes, ERC, DRC, board setup and revision control.
- RF placement/routing, ground planes, return paths, via stitching, keep-outs, controlled-impedance calculation and connector transitions.
- Stack-up definition using actual board material and thickness; do not assume FR-4 dielectric constant or thickness without identifying the material/source and frequency dependence.
- Thermal copper, current capacity, creepage/clearance where applicable, ESD, test points, mounting holes and assembly access.
- Footprint verification against the exact manufacturer package drawing, including pad pitch, exposed pad, pin-1 marker and courtyard.
- Gerber X2/RS-274X as required, drill files, board outline, fabrication notes, pick-and-place/BOM outputs and 3D inspection.
- CNC isolation milling: tool diameter, runout, depth control, isolation clearance, copper burrs, minimum track/space and toolpath simulation.
- Chemical etching: resist process, etch undercut, minimum feature, isolation gap, drill registration and post-etch inspection.
- Fabrication coupons, continuity checks, isolation checks and RF test coupons.

Create separate manufacturing rule profiles for CNC and chemical etching based on demonstrated machine/process capability. Do not invent a universal minimum trace/space. The actual process capability must be measured or confirmed by the project owner. For controlled-impedance RF traces, prefer a professionally fabricated known stack-up if in-house processes cannot maintain the required geometry; document this as a manufacturing decision and do not violate the user's ES-only purchasing rule for purchased materials.

### I. Embedded systems and Arduino firmware

Required skills:
- Arduino Nano / ATmega328P architecture, 5 V logic, 16 MHz clock target, GPIO, SPI, timers, interrupts, watchdog and reset/bootloader behaviour.
- Exact ADF4351 serial interface requirements and logic-level compatibility.
- Deterministic state-machine design, startup sequence, PLL programming, lock timeout, safe RF enable, fault handling and reset-safe outputs.
- Morse code encoding, 20 WPM default timing, configurable speeds up to 60 WPM, symbol/character/word gap correctness and deterministic scheduling.
- Approximately 5 ms RF envelope shaping without corrupting standard Morse timing; verify with a logic analyser/oscilloscope and RF envelope measurement.
- Unit testing, hardware abstraction, reproducible builds, compiler warnings, memory/flash usage and firmware version/hash tracking.

Do not claim the MCU can sense antenna connection, VSWR, battery state or PLL lock unless the required sensing hardware and firmware path exist and have been verified. Use fail-safe default states so RF enable is inactive during reset, programming, bootloader and fault conditions.

### J. Scientific computing, Python and numerical methods

Required skills:
- Reproducible Python engineering scripts, clear units, input validation, dimensional checks and explicit assumptions.
- NumPy/SciPy for numerical computation and optimization; pandas for structured data; matplotlib for plots; scikit-rf for S-parameter work; pytest for unit/regression tests.
- Monte Carlo and worst-case tolerance analysis, sensitivity analysis, parameter sweeps, uncertainty propagation and numerical convergence checks.
- CSV/JSON/Touchstone processing, instrument-data import, plotting and report generation.
- Code quality: modular functions, type hints where useful, docstrings, meaningful variable names, no hidden constants, deterministic seeds for stochastic studies and dependency/version records.
- Independent cross-checks for critical calculations (e.g. analytical formula versus a second implementation or authoritative tool).

All scripts must include units in variable names or documentation, reject impossible inputs, emit machine-readable outputs and save a human-readable summary. Tests must include nominal, boundary, invalid-input and regression cases.

### K. Simulation and model validation

Required skills:
- Select a simulator appropriate to the physics and frequency range; explain why the tool/model is valid for the question being asked.
- ngspice/LTspice for suitable power, bias and analogue networks; QUCS-S or another RF circuit simulator for supported RF networks; ADIsimPLL for ADF4351 loop design; scikit-rf for network analysis; openEMS or another suitable EM solver for antenna/PCB EM analysis.
- Model provenance, model version, model validity range, convergence, solver settings, mesh/refinement where applicable and boundary conditions.
- Distinguish ideal, vendor, measured and extracted models.
- Check simulator warnings, convergence, energy/power balance, reference impedance, port definitions and de-embedding.
- Compare independent analytical estimates against simulation and explain differences.

A successful solver run is not proof that the model is correct. Do not substitute a generic transistor model for a specific RF transistor without clearly labelling the result as a conceptual study. Do not claim full-wave EM validation from a schematic-only simulator.

### L. Laboratory test and measurement engineering

Required skills:
- Safe bench bring-up with current-limited supply, dummy load, attenuator chain and ESD controls.
- Oscilloscope, DMM, frequency counter, spectrum analyser, VNA, power meter, signal generator, RTL-SDR and logic analyser use at a procedural level.
- Instrument calibration status, reference accuracy, uncertainty, resolution, dynamic range, noise floor and overload limits.
- VNA calibration (appropriate SOLT/other method), fixture/cable effects, reference plane, port extension and repeatability.
- Spectrum-analyser settings for carrier, harmonics, spurs, occupied bandwidth, close-in emissions and measurement floor.
- Power measurement at a defined 50-ohm plane with correction for cable/attenuator losses and uncertainty.
- Raw-data preservation, photographs of setup, instrument settings, serial/model identification, operator, date and environmental conditions.
- Repeatability, pass/fail criteria, anomaly tracking and retest after design changes.

Never fabricate measurement values or instrument screenshots. If no instrument is connected or no raw data are supplied, mark the test NOT RUN / OPEN. Simulated data must never be filed in `test/raw_data/` as measured data.

### M. Technical research and component sourcing

Required skills:
- Search manufacturer datasheets, official reference designs, application notes, errata, product lifecycle and package drawings.
- Identify exact manufacturer part number (MPN), ordering code, package, temperature grade and revision.
- Cross-check every electrical limit against the datasheet rather than relying on marketplace descriptions.
- Search Electronic Source Thailand (ES) as the only permitted vendor for purchased items; save product-page URL and access date.
- Distinguish listed, in-stock, out-of-stock, obsolete, back-order and unverified status. Do not infer stock from a search result.
- Verify that the ES item is the exact MPN and package, not merely a similar product or module.
- Assess substitutions by electrical, RF, thermal, mechanical, footprint and firmware compatibility; require fresh calculations/simulation after substitution.
- Record product listing evidence and datasheet source independently.

If ES does not list a suitable item, do not silently source it elsewhere. Report the gap and propose only: (a) a different technically acceptable item that is confirmed on ES, (b) a redesign around available ES items, or (c) a request for the project owner to approve a change in procurement policy. Do not purchase anything.

### N. Technical writing, diagrams and review

Required skills:
- Write concise, technically accurate English engineering documentation with consistent terminology and SI units.
- Generate readable block diagrams, schematics, timing diagrams, power trees, interface tables, test setup diagrams and plots.
- Label every figure with source/status (specified/calculated/simulated/measured), units, axes, assumptions and revision.
- Provide calculation examples and reproducible equations; do not bury key assumptions in prose.
- Maintain a decision log and explain why alternatives were accepted or rejected.
- Produce a Design Document before build and a Design Report after measurements, following the course template/rubric.

Never use a graph or diagram as a substitute for required numeric data, nor describe a conceptual drawing as a final schematic.

## V2.1.3 Required software/tool competency matrix

At the beginning of work, inspect installed versions and verify each tool with a minimal smoke test. Tools are preferences, not assumptions. Use an equivalent only after documenting why it is appropriate.

| Tool / capability | Required use | Evidence to save |
|---|---|---|
| KiCad (schematic/PCB) | Schematic capture, footprints, ERC/DRC, PCB, Gerbers, drill, 3D review | Native project, ERC/DRC reports, fabrication outputs |
| Python 3 | Calculations, automation, data processing, reports | Scripts, environment/dependency lock, test results |
| pytest | Unit and regression tests | Test files and test logs |
| NumPy / SciPy | Numerical analysis, optimization, Monte Carlo | Scripts, parameters, result files |
| pandas | BOM, requirements, measurement data | CSV source and processed tables |
| matplotlib | Engineering plots with units/labels | Reproducible plotting scripts and image files |
| ngspice or LTspice | Power, bias and suitable analogue simulations | Native netlist/project, logs, plots |
| QUCS-S or validated RF simulator | RF filter/network simulation when models are supported | Native project, S-parameters, logs |
| ADIsimPLL / official ADI resource | ADF4351 loop-filter and PLL design | Native project/export, exact settings and revision |
| scikit-rf | Touchstone parsing, cascaded network analysis and comparisons | Scripts, Touchstone files, plots |
| openEMS or suitable EM solver | Antenna/PCB electromagnetic analysis if needed | Geometry, mesh, solver setup, convergence and results |
| Git | Version control and change review | Commit history, tags, clean release state |
| Arduino CLI / IDE toolchain | Firmware build and upload preparation | Build logs, board/core version, binary hash |
| Logic analyser / oscilloscope workflow | Firmware timing and envelope verification | Setup, raw capture, decoded timing |
| VNA / spectrum analyser workflow | RF network, power, frequency and emissions measurements | Calibration, instrument state, raw exports |

If a proprietary tool is unavailable, do not claim its result. Continue independent tasks and explicitly mark the dependent verification as BLOCKED. Never install untrusted binaries or execute unknown scripts from downloaded sources without reviewing them.

## V2.1.4 Agent Skills and reusable skill-pack instructions

Claude Code should organize reusable procedures as local Agent Skills in the repository, following the current official Claude Code/Agent Skills format supported by the installed version. Before creating skill files, inspect the installed Claude Code version and its official documentation for the supported discovery path and `SKILL.md` frontmatter/schema. Do not assume a directory convention or metadata field that is unsupported by the installed version.

If the environment supports project-local skills, create a `.claude/skills/` directory with one folder per skill and a `SKILL.md` entry point. If the installed version uses another supported path, use that documented path and explain it in `README.md`. Keep this Master Brief as the top-level controlling specification; skills are reusable procedures and must not override it.

Create these project-local skill packs (at minimum):

1. `requirements-traceability` — extract requirements, maintain RTM, source citations, assumptions and change control.
2. `rf-system-architecture` — RF block diagrams, interface budgets, power levels, RF chain loss and design trade studies.
3. `adf4351-pll-design` — official datasheet research, frequency plan, register generation, loop-filter design, phase noise/spur review and lock verification.
4. `rf-filter-design` — BPF/LPF synthesis, realistic component models, S-parameters, tolerance sweeps and measurement plan.
5. `rf-pa-and-switch` — PA necessity/design, stability, bias/thermal checks, switch isolation and CW envelope shaping.
6. `power-battery-design` — 18650 protection, charging/power-path review, regulators, power budget, ripple and thermal analysis.
7. `antenna-link-budget` — dipole design, matching, VNA procedure, FSPL and parameterized link budget with Appendix C blockers.
8. `kicad-schematic-review` — symbol/footprint verification, pin mapping, ERC and schematic review checklist.
9. `rf-pcb-layout-review` — stack-up, controlled impedance, grounding, via fencing, connector transitions, DRC and 3D inspection.
10. `pcb-cnc-etch-fabrication` — CNC/etch design rules, toolpath/artwork checks, coupons and fabrication inspection.
11. `arduino-cw-firmware` — Nano/ATmega328P, SPI, ADF4351 control, Morse timing, state machine, watchdog and unit tests.
12. `simulation-and-model-validation` — simulator selection, model provenance, convergence, analytical cross-check and evidence archive.
13. `rf-lab-measurement` — safe conducted setup, attenuator/dummy-load calculations, VNA/spectrum-analyser procedures and uncertainty.
14. `es-only-bom-audit` — ES-only product verification, exact MPN, package, datasheet, listing evidence and alternatives.
15. `verification-validation-reporting` — test cases, acceptance criteria, evidence review and final report generation.
16. `engineering-change-review` — impact analysis, affected artifacts, regression plan, approval and revision history.

Each `SKILL.md` must include:
- Skill purpose and when it should be invoked.
- Inputs required and authoritative sources to consult.
- A step-by-step procedure with explicit checks.
- Applicable equations/units and common failure modes.
- Tools/scripts to use and expected output files.
- Acceptance criteria and conditions that force OPEN/BLOCKED status.
- Safety constraints and escalation/approval requirements.
- Links to relevant sections of this Master Brief (use relative paths).
- A short self-review checklist.

Do not create empty or decorative skills. Each skill must contain actionable procedures and be tested against at least one real project task or a clearly labelled sample input. Keep skills focused; avoid duplicating the entire Master Brief in every skill. If the skill system is unavailable, create equivalent `docs/workflows/*.md` procedures and report that native Agent Skills could not be installed.

## V2.1.5 Multi-agent / subagent work allocation

If the installed Claude Code environment supports subagents or parallel task execution, use them only for independent work packages. The main agent remains the integration owner and must review all outputs.

Suggested work packages:
- Agent A — course PDF/source audit and requirements traceability.
- Agent B — ADF4351 frequency plan and official PLL resources.
- Agent C — BPF/LPF and RF-chain loss/spur analysis.
- Agent D — PA/RF switch/envelope trade study.
- Agent E — power tree and 18650 safety analysis.
- Agent F — antenna and parameterized link-budget analysis.
- Agent G — KiCad/PCB manufacturing capability and DRC strategy.
- Agent H — Arduino firmware/Morse timing and tests.
- Agent I — ES-only BOM research.
- Agent J — test plan, measurement uncertainty and report templates.

Parallel agents must not edit the same files concurrently. Assign separate branches/worktrees or separate output folders where supported. Each agent must return: sources, assumptions, files changed, calculations, test/simulation evidence, open issues and recommendations. The main agent must reconcile conflicts and perform integration tests. Never merge unreviewed agent output into a released design.

## V2.1.6 Research, browsing and citation protocol

For every technical decision that depends on current or component-specific facts:
1. Prefer official manufacturer datasheets, errata, application notes, reference designs and software documentation.
2. Record exact document title, revision, publication date, URL and access date in `research/source_register.md`.
3. Cite the relevant page/table/section in engineering reports.
4. Use distributor listings only to establish ES listing/availability, not to establish electrical truth.
5. Cross-check critical values against at least one independent authoritative source when practical.
6. Record contradictions and resolve them before design freeze.
7. Never treat an AI-generated answer, forum post, search snippet or unreferenced code example as the sole basis for a safety-critical or RF-critical decision.

For Electronic Source Thailand procurement, capture the exact product page, displayed MPN, package, stock/availability text and date checked. If the website cannot be accessed or the listing is ambiguous, status is `UNVERIFIED`, not `AVAILABLE`.

## V2.1.7 Engineering code and data quality requirements

All generated code and data shall meet these rules:
- Use SI units internally and explicit unit conversion at interfaces.
- Store critical design parameters in a single documented source of truth; avoid duplicated hard-coded values.
- Include input validation and meaningful error messages.
- Include automated tests for frequency calculations, register bitfields, Morse timing, filter calculations, link budget and BOM rules where applicable.
- Use version-pinned dependencies or a lock file where practical.
- Preserve raw simulation output and raw measurement data; never overwrite raw evidence.
- Use deterministic random seeds for Monte Carlo runs and record the seed.
- Record simulator/tool versions, model files, solver settings and environment details.
- Use Git commits with meaningful messages. Tag design releases only after the applicable gate is passed.
- Do not commit credentials, private keys, access tokens or personal data.
- Do not run destructive commands, delete user files, overwrite source documents or modify system configuration without explicit need and user approval.

## V2.1.8 Mandatory design review checklists

Before schematic freeze:
- Every component has exact MPN or is explicitly marked TBD.
- Every symbol pin matches the datasheet pinout and package drawing.
- Power pins, exposed pads, thermal pads and no-connect pins are reviewed.
- Logic voltage compatibility is checked.
- Reset and boot states are safe.
- RF signal path and 50-ohm reference planes are documented.
- BPF, PA study, RF switch and final LPF work packages are accounted for.
- Test points and measurement access are provided.
- Protection, battery and connector polarity are reviewed.

Before PCB release:
- ERC and DRC are clean or every exception is documented and approved.
- Footprints are checked against manufacturer drawings.
- RF stack-up and trace geometry are based on actual material data.
- Ground return paths, stitching vias and connector launches are reviewed.
- Sensitive PLL/reference nodes are isolated from switching-power and digital-noise sources.
- Copper clearances, CNC/etch limits, drill sizes and board outline are manufacturable.
- 3D clearance, connector access, mounting and assembly are reviewed.
- Gerber/drill files are independently inspected.
- Fabrication package has a revision and checksum.

Before first power:
- Visual inspection and continuity/short checks are complete.
- Current limit is set conservatively.
- RF output is disabled and load path is known.
- Correct supply polarity and rail limits are verified.
- Battery is disconnected until the power path is verified.
- Emergency shutdown and safe handling are understood.

Before RF test:
- 50-ohm load and attenuator chain are correctly rated.
- Instrument input protection and expected signal level are calculated.
- Cable/attenuator losses and measurement plane are documented.
- Frequency, power, spurious, bandwidth and SWR methods are defined.
- No OTA transmission is possible without station-operator authorization.

## V2.1.9 Autonomous execution policy and approval boundaries

Claude Code should proceed without repeatedly asking the user about routine engineering choices when a defensible comparison can be performed. It may choose preliminary component values for simulation, compare alternatives, generate candidate schematics and recommend a preferred design. Every preliminary choice must be labelled PROPOSED and traceable to calculations/simulation.

Claude Code must stop and request owner/TA/operator input before:
- Changing any course requirement or message/frequency/ground-station interface.
- Changing the selected MCU, synthesizer IC or procurement-only-ES rule.
- Purchasing components or committing funds.
- Releasing final fabrication files or authorizing PCB manufacture.
- Connecting hardware to a valuable receiver/analyser without adequate attenuation/protection.
- Performing any over-the-air transmission.
- Accepting a deviation that affects course scoring or regulatory/licensing compliance.
- Declaring final compliance when Appendix C values or physical measurement evidence remain unavailable.

The project owner has authorized Claude Code to make reasonable engineering design choices for unspecified details, calculate component values and optimize the design. This authority applies to analysis and proposals; it does not waive safety, source verification, test gates, purchase approval, fabrication approval or OTA authorization.

## V2.1.10 Final AI response format at each milestone

At the end of each work session or milestone, provide:
1. **Status:** phase/gate and PASS / FAIL / OPEN / BLOCKED.
2. **Work completed:** exact files created/modified and their purpose.
3. **Engineering results:** numerical values with units and status label (CALCULATED / SIMULATED / MEASURED).
4. **Requirement impact:** R-IDs affected and current evidence status.
5. **Sources:** manufacturer/course references with revision and page/section.
6. **Risks and limitations:** unresolved model validity, missing station data, manufacturing uncertainty and safety concerns.
7. **Next actions:** ordered actions that can proceed autonomously, plus only the decisions requiring human approval.

Do not provide vague progress statements such as “design completed” without listing artifacts and evidence. Do not hide failed tests. A failed simulation is useful evidence and must be preserved with a diagnosis.

## V2.1.11 Additional mandatory open issues

In addition to the V2.0.18 list, maintain these as explicit open items until verified:
- Installed Claude Code version and supported Agent Skills/subagent format.
- Which engineering simulators are actually installed and licensed/usable.
- Validated vendor models for the selected RF switch and any PA candidate.
- Actual PCB substrate material, thickness, copper weight and fabrication tolerances.
- Demonstrated CNC milling and chemical etching minimum feature capability.
- Instrument availability, calibration status and measurement uncertainty.
- Exact attenuator/dummy-load ratings and conducted-test setup.
- Whether the course TA requires a physically installed PA or accepts a fully documented PA design study; obtain written clarification if it changes the build.
- Exact definition/method for the 5 ms rise/fall requirement and the 99% occupied-bandwidth measurement, if the course document does not fully specify them.

---

# End of V2.1 controlling amendment
