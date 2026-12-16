# In-house PCB process rules and test coupon — DRAFT (not for fabrication)

Revision D0.1, 2026-12-16. Skill: `pcb-cnc-etch-fabrication`. Master Brief §9, V2.0.9, V2.1.2-H.

**Status:** every number below is a **PROPOSED starting value**. The process is not measured yet, so no value is a capability. The rules become valid only after the coupon in §3 is made and measured with each method. Do not route RF boards until then (gate G7).

**Material gap:** ES lists no copper-clad FR-4 and no ferric chloride (E-5). The source of the board material is an owner decision. The substrate εr and thickness must come from that material's datasheet, or be measured.

## 1. 50 Ω microstrip widths (CALCULATED, Hammerstad–Jensen, zero-thickness copper)

| Substrate h | εr 4.2 | εr 4.5 | εr 4.8 |
|---|---|---|---|
| 1.6 mm | 3.17 mm | **3.01 mm** | 2.87 mm |
| 0.8 mm | 1.59 mm | 1.51 mm | 1.44 mm |

- On 1.6 mm FR-4 the line width is about the size of a 0603 pad, so use **short lines with tapered pads**. A grounded coplanar waveguide (GCPW) allows narrower lines. Size it with a field solver once the real εr is known.
- At 146.85 MHz, λ/4 in FR-4 is about 280 mm, so the RF runs on these boards (< 30 mm) are electrically short. Impedance matters mostly at the connector launches and for harmonic suppression.

## 2. Rule profiles (PROPOSED; replace with coupon results)

| Rule | CNC isolation milling | Chemical etching (toner transfer + FeCl₃) |
|---|---|---|
| Minimum trace | 0.30 mm (V-bit 30°, 0.1 mm tip) | 0.30 mm |
| Minimum isolation / space | 0.25 mm (cut width ≈ 0.15–0.20 mm plus margin) | 0.30 mm (undercut about 35 µm per edge for 35 µm copper) |
| Fine-pitch capability | LFCSP-32 at 0.5 mm pitch is **risky** (0.25 mm pads, 0.25 mm gaps) | LFCSP-32 is **risky** |
| Exposed pad (ADF4351) | Needs thermal/ground vias, which in-house vias (wire rivets) make hard | Same |
| Vias | Wire or rivet through-holes, ≥ 0.8 mm drill | Same |
| Ground stitching | Rivets every ≤ 5 mm along RF lines and around the PLL | Same |
| Solder mask | None, so wider clearances are needed around 0603 pads | None |

**Recommendation (PROPOSED):**
- Mill or etch the control board, power board and RF chain in-house.
- For the **PLL board** (0.5 mm-pitch LFCSP-32 with an exposed pad), ask the owner to approve one of these:
  - (a) a professionally made 2-layer board with plated vias. This needs an exception, because ES supplies no PCB service.
  - (b) a bare-PCB LFCSP-32 breakout adapter. This is still a bare IC, **not** a module, so R-10 is respected.
- Decide only after coupon section E (below) shows whether the 0.5 mm pitch can be made reliably.

## 3. Test coupon (one per process), about 60 × 40 mm

| Section | Content | Measure | Pass criterion (PROPOSED) |
|---|---|---|---|
| A | Trace ladder 0.15 / 0.20 / 0.25 / 0.30 / 0.40 / 0.50 mm, 20 mm long | Continuity, width under a microscope or calipers | Width within ±0.05 mm; no opens |
| B | Isolation ladder 0.15–0.50 mm between combs | Insulation with a DMM (> 10 MΩ) | No shorts; gap within ±0.05 mm |
| C | 50 mm 50 Ω microstrip (width per §1), SMA end-launch at both ends (ES 061003148) | VNA S11/S21 to 1.5 GHz; TDR if available | S11 ≤ −15 dB to 500 MHz; IL ≤ 0.3 dB at 147 MHz |
| D | 0603 and 0805 pad pairs; SOT-23, SOT-223, MSOP-8 and SOD-123F footprints | Solderability | Clean joints, no bridging |
| E | LFCSP-32 0.5 mm footprint with exposed pad (ADF4351) | Inspect; trial-solder a dummy or spare part | Decision input for the PLL board route |
| F | Via and rivet chain (10 in series) | Chain resistance | < 50 mΩ per via |

Record each result in `pcb_fabrication/<cnc|etching>/capability.md` with the date, tool or chemistry, measurements and photos. Then update §2 and the KiCad net-class and design rules.

## 4. Safety (course s10.3)
- Etch only in the designated area, with gloves and eye protection.
- Dispose of used etchant as chemical waste. **Never pour it down the drain.**
- CNC: use dust extraction when milling FR-4 (glass-fibre dust).
