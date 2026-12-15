# Student antenna design — half-wave dipole, 146.850 MHz (R-11)

Document status: **DRAFT for engineering review**. Date 2026-12-15.
Generator: `calculations/dipole.py` → `calculations/output/dipole.json`, `calculations/output/dipole_swr.png`. Tests: `calculations/tests/test_dipole.py`.

Status labels used: **SPECIFIED** (course/brief), **CALCULATED** (analytical model in code), **ASSUMED** (engineering assumption, to be confirmed), **PROPOSED** (design choice awaiting review), **OPEN** (missing input / decision), **MEASURED** (none yet).

> No EM solver is installed (openEMS/NEC not available), so EM simulation is **BLOCKED**. Every number below is **CALCULATED** from an analytical model. Nothing here is SIMULATED. **R-11 stays OPEN** until a calibrated VNA measurement shows SWR ≤ 2.0 at 146.850 MHz (Master Brief 7.5, V2.0.8).

## 1. Requirements and inputs

| Item | Value | Status |
|---|---|---|
| Operating frequency | 146.850 MHz | SPECIFIED |
| Antenna type | Dipole, linear polarization | SPECIFIED (course baseline, V2.0.8) |
| R-11 | SWR ≤ 2.0 at 146.850 MHz, measured by VNA | SPECIFIED |
| Reference impedance | 50 Ω (SMA) | SPECIFIED (V2.0.8) |
| Stage 2 OTA location | Base of the GS mast | SPECIFIED |
| GS antenna polarization / orientation | — | OPEN (Appendix C TBS) |
| Supplier rule | ES (Electronic Source Thailand) only | SPECIFIED |

## 2. Model and its limits

- **Self impedance**: Carter's induced-EMF method for a thin centre-fed dipole of total length L and conductor radius a, assuming a sinusoidal current. It uses the sine/cosine integrals (Balanis, *Antenna Theory*, eqs. 8.60a/8.61a, computed with `scipy.special.sici`). The result is referred to the feed terminals by 1/sin²(kL/2).
- **Textbook check (CALCULATED, tested)**: a thin λ/2 dipole gives Z = **73.08 + j42.52 Ω** (textbook value 73.1 + j42.5 Ω). Its directivity is 2.15 dBi.
- **Cross-check**: the ARRL field rule L(ft) = 468/f(MHz) gives 0.971 m. This rule includes end-insulator and wire effects, so it is a rule of thumb, not a model.
- **Ground**: a horizontal dipole above perfectly conducting (PEC) ground, using image theory: Z = Z₁₁ − Z₁₂(2h), with the side-by-side mutual impedance from Balanis eq. 8.71. PEC is a bounding case. Real soil changes the impedance less.
- **What the model does not capture**: feed-gap capacitance and the lead length on the feed board, the exact tip capacitance, insulation on the wire, the feed PCB and SMA body, common-mode current on the coax, nearby objects other than flat ground, and manufacturing tolerance. The model is good to roughly ±1–2 % in resonant length. That error is about ±2–3 MHz, comparable to the environment effects in §6. **For this reason the prototype is adjustable and is tuned on the VNA.**

## 3. Dipole dimensions (CALCULATED, free space)

λ = 2.0415 m and λ/2 = 1.0207 m. Each candidate is cut to its X = 0 (resonant) length at 146.850 MHz:

| Conductor Ø | L/D | Resonant length L (tip-to-tip) | L/λ | Shortening vs λ/2 | Z_in at resonance | SWR (50 Ω) | 2:1 SWR band | Bandwidth | df/dL (total) |
|---|---|---|---|---|---|---|---|---|---|
| 1.0 mm wire | 985 | 98.50 cm | 0.4825 | 3.50 % | 65.9 Ω | 1.32 | 142.1–151.4 MHz | 9.3 MHz | −1.48 MHz/cm |
| 1.6 mm wire | 614 | 98.21 cm | 0.4811 | 3.78 % | 65.4 Ω | 1.31 | 141.8–151.8 MHz | 10.0 MHz | −1.49 MHz/cm |
| **2.0 mm wire** | **490** | **98.06 cm** | **0.4803** | **3.93 %** | **65.1 Ω** | **1.30** | **141.6–152.0 MHz** | **10.4 MHz** | **−1.49 MHz/cm** |
| 3.0 mm rod | 326 | 97.75 cm | 0.4788 | 4.23 % | 64.5 Ω | 1.29 | 141.1–152.4 MHz | 11.3 MHz | −1.49 MHz/cm |
| 6.0 mm tube | 162 | 97.09 cm | 0.4756 | 4.88 % | 63.3 Ω | 1.27 | 140.3–153.3 MHz | 13.0 MHz | −1.50 MHz/cm |


**Resistance at resonance.** The well-known 73 Ω applies at exactly λ/2. There the dipole is also inductive (+j42.5 Ω), so **an uncut 102.1 cm λ/2 dipole would give an SWR of 2.18 and fail R-11** (CALCULATED). The end-effect shortening is therefore required, not cosmetic. At the shortened resonant length the model gives R ≈ 63–66 Ω, which is an SWR of **≈ 1.27–1.32** without any matching. Even a purely resistive 73 Ω would only give an SWR of 1.46. Either way, a resonant dipole meets R-11 (≤ 2.0) with margin.

**Recommended (PROPOSED)**: Ø 2.0 mm bare solid copper wire, or brass/copper rod.
- Free-space resonant length is **98.1 cm** tip-to-tip. With a 10 mm feed gap, each arm is **48.5 cm**.
- At 146.85 MHz an SWR ≤ 2.0 holds for total lengths from **94.5 to 101.5 cm** (free space). This window is wide, so R-11 is not a tight requirement. The goal is still to centre the SWR minimum on 146.85 MHz, so the antenna keeps margin when the environment changes (§6).
- The minimum-SWR length (97.8 cm) is 0.2 cm shorter than the X = 0 length, because R changes with frequency.

**Tuning sensitivity (CALCULATED)**: −1.49 MHz per cm of total length, which is **≈ −3.0 MHz per cm trimmed from each arm** (both arms trimmed equally). A longer antenna resonates lower.

## 4. Matching decision

- **Decision (PROPOSED)**: **no matching network.** The predicted SWR is 1.30 with a mismatch loss of 0.08 dB. A network would add loss, tolerance and tuning complexity without any benefit for R-11.
- **Optional, only if the measured R is outside about 35–100 Ω** (CALCULATED for Z_L = 65.1 Ω): a low-pass L-network at the feed board.
  - Topology: shunt **C ≈ 9.1 pF** across the antenna terminals, then series **L ≈ 30 nH** towards the 50 Ω SMA. Loaded Q ≈ 0.55, so it is broadband and tolerant.
  - Parts: the C0G 0603 capacitors and Murata LQW18AN inductors listed on ES are suitable. The values must be checked against actual ES stock (OPEN), and component Q and SRF must be included per V2.0.8 before use.
  - A design that needs no extra parts would be a hairpin match: shorten the dipole so it is capacitive, then put a shunt inductor across the feed. This is not recommended for the course deliverable.

## 5. Feed, balun / choke and mechanics

### 5.1 Feed point (PROPOSED)
- Use a small feed board with an **SMA end-launch PCB jack** (ES 061003148, NELTRON 7087-SJ7501, VERIFIED-LISTED). The ES right-angle SMA-RR1005 (061001751) is an alternative.
  - Centre pin goes to arm A and the shield/ground pour to arm B, each through a pad about 5 mm long with an M3 screw clamp or solder joint.
  - **Feed gap 10 mm** between the inner ends of the arms. Keep the leads short: the lead length adds to the electrical length, and the tuning absorbs it.
- The board material is affected by E-5: copper-clad FR-4 is not on ES. Options are lab-stock FR-4 (owner decision, OPEN) or a dead-bug feed. For a dead-bug feed, bolt the SMA jack to a non-conductive block (acrylic, PVC or HDPE) and solder the arms directly to the centre pin and the flange.
- The SMA jack face is the **calibration and reference plane** (see §7).

### 5.2 Balun / common-mode choke
A dipole fed directly by coax is unbalanced. Current on the outside of the shield makes the feedline part of the antenna. It shifts the resonance, makes the S11 reading depend on how the cable is routed, and skews the pattern. Options:

| Option | Parts | Status |
|---|---|---|
| **A. Coiled-coax choke (1:1 current balun)**: RG-316 close-wound on a Ø 20 mm former, placed ≤ 5 cm from the feed point | Only the coax itself | **PROPOSED baseline** |
| B. Ferrite clamp-on / bead balun (e.g. #43 or #61 material, several beads on the coax) | Ferrite | **OPEN**: no ferrite cores or clamp-ons are recorded on ES. Availability must be checked by the BOM audit |
| C. No choke | — | Not recommended. If used, route the cable perpendicular to the dipole for ≥ 1 m and show by measurement that S11 does not change when the cable is moved |

Choke estimate (CALCULATED: Wheeler inductance plus Medhurst self-capacitance; a coax-shield coil is approximated as a wire solenoid):

| Turns (Ø 20 mm former, RG-316) | L | C_self | SRF | Estimated common-mode impedance at 146.85 MHz |
|---|---|---|---|---|
| 3 | 0.25 µH | 1.3 pF | ~275 MHz | ~330 Ω |
| 4 | 0.40 µH | 1.2 pF | ~230 MHz | ~620 Ω |
| **5** | **0.55 µH** | **1.1 pF** | **~200 MHz** | **~1.1 kΩ** |
| 6 | 0.71 µH | 1.1 pF | ~180 MHz | ~2 kΩ (close to SRF, sensitive) |

- **PROPOSED: 5 turns.** This keeps the SRF estimated well above 146.85 MHz, so the choke stays inductive and the result does not depend on hitting the SRF exactly.
- With 7 or more turns on a 25 mm former, the estimated SRF falls below 146.85 MHz and the choke becomes capacitive. Avoid that.
- **Verify** the choke before use: wind it, then measure the shield-to-shield common-mode S21 on the VNA. Target |Z_cm| ≥ 500 Ω at 146.85 MHz (≥ 10 × the antenna impedance).

### 5.3 Coax and connectors
- **RG-316** (Ø 2.5 mm, flexible, suits SMA and a small choke) or RG-58. Typical loss at 150 MHz is about 0.30 dB/m for RG-316 and about 0.16 dB/m for RG-58 (ASSUMED, typical datasheet values; verify against the actual cable datasheet).
- Coax cable and SMA plug/cable assemblies are **not recorded in `es_availability.md` → OPEN** for the ES audit. INSTED/lab VNA cables may be usable for measurement (confirm with the TA).

### 5.4 Mechanical (PROPOSED)
- The arms are straight Ø 2.0 mm solid bare copper wire or brass rod, cut long (§7), on a non-conductive boom/T-bar (PVC pipe or wood).
- Keep metal brackets ≥ 10 cm from the arm tips.
- Tuning options:
  - **Preferred, reversible**: fold-back tips. Bend the extra tip length back along the arm and secure it. This lowers the effective length a little less than an equal cut does, so confirm on the VNA and cut once the result is known.
  - **Alternative**: a short sliding brass tube sleeve on each tip, about 4 cm long, with a set screw.
- Telescopic whip arms are possible, but their diameter steps and contact resistance add uncertainty. Not baseline.
- **Use bare wire.** Insulated wire lowers the velocity factor, which typically makes the resonant length a further 2–5 % shorter (ASSUMED). If insulated wire is used, cut long as described and let the VNA tuning absorb the difference.
- Wire, rod, tube and the PVC boom are not on the ES list. **OPEN**: sourcing under the ES-only rule needs an owner decision (ES search or lab stock).

#### Build drawing (text, not to scale; free-space starting dimensions for Ø 2.0 mm)

```
                         tip-to-tip START CUT = 101.1 cm  (resonant free-space est. 98.1 cm)
 |<---------------- arm A 50.0 cm ---------------->|<10mm>|<---------------- arm B 50.0 cm ---------------->|
 o=================================================[ FEED ]=================================================o
 ^ tip (fold-back /                                 |SMA |                                  tip (fold-back /  ^
   trim here, equal both arms)                      |jack|                                  trim here)
                                                    +-||-+  <- calibration / reference plane = SMA jack face
                                                      ||
                                                   (choke) 5 turns RG-316 on Ø20 mm former, <=5 cm below feed
                                                      ||
                                                      ||  coax runs PERPENDICULAR to the dipole for >= 1 m
                                                      ||
                                                   SMA -> VNA port 1 (cal at this cable end) / transmitter
 Arm A = SMA centre pin, Arm B = SMA shield. Non-conductive boom/T-bar; no metal within ~0.5 m (>= lambda/4) of the arms.
```

## 6. Environment effects (CALCULATED where analytical)

Horizontal dipole (resonant length 98.1 cm) over **perfect** ground (PEC bound; real ground gives a smaller effect):

| Height h | h/λ | Z_in | SWR | Shift of resonance |
|---|---|---|---|---|
| 0.5 m | 0.24 | 76.0 + j31.1 Ω | 1.91 | −4.7 MHz |
| 1.0 m | 0.49 | 63.3 − j18.4 Ω | 1.49 | +2.5 MHz |
| 1.5 m | 0.73 | 64.6 + j12.7 Ω | 1.40 | −1.8 MHz |
| 2.0 m | 0.98 | 66.4 − j9.5 Ω | 1.39 | +1.3 MHz |
| 3.0 m | 1.47 | 67.0 − j6.2 Ω | 1.37 | +0.9 MHz |
| 5.0 m | 2.45 | 67.2 − j3.2 Ω | 1.35 | +0.5 MHz |

Consequences:
- **Tune the antenna at the height and orientation it will be used in**, ideally ≥ 1.5 m (≥ 0.75 λ) above ground and away from benches. Do not tune it lying on a bench or the floor: 0.5 m is the worst case above, at SWR 1.9.
- Even the worst PEC case stays under SWR 2.0. Expect a resonance shift of up to about ±2–5 MHz between the lab and the mast site, which is less than the ±5 MHz half-bandwidth.
- **Nearby metal** (qualitative): a parallel conductor (mast, rack, rebar) closer than about λ/4 (0.5 m) detunes the dipole and distorts the pattern strongly. At ≥ λ/2 (1 m) the effect is minor.
- At the GS mast base, keep the dipole ≥ 1 m from the mast. Do not mount the dipole parallel to the mast within 1 m. Choose the orientation (horizontal or vertical) to match the GS antenna polarization, which is **OPEN** until Appendix C/INSTED provides it.
- The link budget's 3 dB polarization allowance (ASSUMED) covers an unknown orientation only roughly. Crossed linear polarizations can lose > 20 dB.

## 7. Tuning and VNA procedure (PROPOSED; VNA-level power only, no radiating test)

1. **Starting cut**: total 101.1 cm (arms 50.0 cm each plus a 10 mm gap). This is **3 cm longer than the free-space resonant length**. The predicted resonance is about 142.5 MHz, inside the 140–154 MHz sweep, so the first measurement always shows the dip.
2. **VNA set-up**: start 140 MHz, stop 154 MHz, ≥ 1401 points, IF bandwidth ≤ 1 kHz, source power at the VNA default (≤ 0 dBm). Let the VNA warm up as the manufacturer specifies.
3. **Calibration**: SOL (or SOLT) one-port calibration at the **end of the test cable** that will connect to the antenna's SMA jack. Use the cal kit's correct definitions. The calibration plane is then the SMA jack face on the feed board. The remaining feed-board path is a few mm, which is negligible at 147 MHz.
   - Never read SWR through an uncalibrated cable. For example, 1 dB of cable loss makes a true SWR of 2.0 read as 1.72 (CALCULATED, `dipole.json`).
   - Verify the calibration by re-measuring the Load: return loss should be ≥ 30 dB across the band.
4. **Mount**: put the antenna in its intended orientation at ≥ 1.5 m height (record the height), with the choke fitted and the coax perpendicular to the dipole for ≥ 1 m. Keep people and metal ≥ 1 m away. The operator stands back during sweeps.
5. **Measure** S11 and save a Touchstone file `test/raw_data/antenna_S11_<date>_<run>.s1p`. Read f_min (the frequency of minimum SWR), the SWR at 146.850 MHz, return loss, and Z (Smith chart).
6. **Trim**: required total change ΔL_total (cm) = (f_min − 146.85 MHz) / (−1.49 MHz/cm). Trim **ΔL_total / 2 from each arm**, which is about 3 MHz per cm per arm. Remove only **about 70 %** of the computed amount per step, so the antenna is approached from the long side. Re-measure after each trim. Stop when f_min is within ±0.5 MHz of 146.85 MHz.
   - Example: f_min = 142.5 MHz → ΔL_total ≈ −2.9 cm → the first step trims about 1.0 cm per arm.
7. **Common-mode check**: move or re-route the coax and touch the shield about 30 cm below the choke. f_min should move by < 0.5 MHz and the SWR at 146.85 MHz by < 0.1. If it moves more, the choke is not working: add turns, but keep the SRF in mind (see the table in §5.2).
8. **Final record**: three repeat sweeps with the antenna disconnected and reconnected each time, and a photo of the set-up.
9. **Repeat at the site**: if a VNA is permitted at the mast base, re-check S11 in place before Stage 2. The site differs from the lab (§6).
10. **Processing**: use scikit-rf to read the `.s1p` and plot SWR, RL and the Smith chart. Report the SWR at 146.850 MHz with the uncertainty taken from the calibration-verification residual.

Record sheet fields: date/time, operator, VNA model and serial, firmware, cal kit and its definition, calibration time, cal-plane description, IF bandwidth, power, points, temperature, antenna serial and arm lengths (each arm measured to ±1 mm), wire Ø, feed gap, choke turns, height above ground, orientation (H/V, azimuth), distance to nearest metal and people, cable routing, file names, photos.

**R-11 pass criterion**: MEASURED SWR ≤ 2.0 at 146.850 MHz with a valid calibration record. Guard band (PROPOSED): aim for an SWR ≤ 1.6 in the lab, to cover the shift at the site.

## 8. Gain and efficiency

| Term | Value | Status |
|---|---|---|
| Directivity, ideal λ/2 | 2.15 dBi | CALCULATED (textbook) |
| Directivity at the resonant length (0.480 λ) | 2.12 dBi | CALCULATED |
| Copper loss (Ø 2 mm, σ = 5.8 × 10⁷ S/m) | 0.25 Ω → efficiency 99.6 % (−0.02 dB) | CALCULATED (copper σ ASSUMED) |
| Mismatch loss at SWR 1.30 | 0.08 dB | CALCULATED |
| Realized gain, free space | ≈ 2.0 dBi | CALCULATED |
| Feedline, 1 m RG-316 + 2 SMA mates | ≈ 0.4 dB | ASSUMED (the link budget currently uses 0.5 dB, consistent) |
| Choke loss | ≈ 0 dB extra (only the cable in the coil, already counted in the length) | ASSUMED |
| Environment (ground reflection lobes, mast, people) | Can be ±several dB in any given direction | OPEN: not modelled |

The 2.15 dBi is a free-space ideal. It is **not** a claim about the gain at the site (V2.0.8). Keep `tx_antenna_gain_dBi` = 2.15 labelled "ideal" in the link budget, and treat the environment as part of the implementation margin.

## 9. Open items

1. **R-11 OPEN**: needs a MEASURED calibrated S11/SWR at 146.850 MHz.
2. EM simulation is BLOCKED (no solver). If NEC2 or openEMS becomes available, cross-check the resonant length and the effect of the feed gap and board.
3. ES availability not recorded:
   - coax (RG-316 or RG-58)
   - SMA plugs or cable assemblies
   - ferrite cores or clamp-ons (Option B)
   - copper/brass wire or rod
   - PVC/acrylic boom
   - copper-clad board (E-5)
4. GS antenna polarization and orientation (Appendix C TBS) decide whether the dipole is horizontal or vertical at Stage 2.
5. Mounting arrangement at the GS mast base (distance to the mast, height, who holds the antenna) must be agreed with the INSTED operator and TA.
6. VNA type, cal kit and availability (lab or INSTED) must be confirmed.
7. The coax-choke impedance and SRF are estimates. Measure them.

## 10. Assumptions and limitations (summary)

- The current distribution is sinusoidal and the wire is thin (L/D ≥ ~100). Accuracy is about ±1–2 % in resonant length.
- Free space unless stated. The ground model is PEC with a horizontal dipole only.
- Feed-gap capacitance, the SMA body and the feed leads are not modelled. Tuning absorbs them.
- Coax loss values are typical (ASSUMED), not taken from a datasheet for a specific ES part.
- No result in this report is SIMULATED or MEASURED.
