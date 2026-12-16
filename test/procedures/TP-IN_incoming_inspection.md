# TP-IN Incoming inspection of pin-critical parts (before placement)

Status: Draft, NOT RUN. Added 2026-12-16 (owner Message 11, items 1–2). Runs on every reel or bag received, **before** any part is placed. It is the condition attached to the pin-matrix rows of AO3401 and 1N4148W, which use JEDEC/convention pin numbering (`reports/schematic_review_G6.md` §7.4).

Equipment: DMM with a diode range (record model, serial, and the diode-range test current from its manual), magnifier, ESD mat and wrist strap, tweezers. Record: date, operator, part, reel/lot code, ES invoice line, result per sample.

## IN-1 AO3401 P-channel MOSFET (Q_REV1; Q_REV2 is DNP under DR-005)

Pinout used in the design: pin 1 = G, pin 2 = S, pin 3 = D (KiCad `Transistor_FET:AO3401A`, footprint `SOT-23`; DS-11 AO3401 Rev 6.1 p.1 top view, the single lead = D, the lead next to the pin-1 dot = G).

1. Short G, S and D together briefly with tweezers to discharge the gate.
2. Diode range, **red (+) on D (single lead), black (−) on S**: the body diode conducts (P-channel body diode: anode = D, cathode = S). Pass: a diode drop, well below 1 V (DS-11 p.3 Fig. 6 "Body-Diode Characteristics").
3. Reverse the probes (red on S, black on D): Pass: open (OL).
4. G to S and G to D, both polarities: Pass: open (OL). A reading here means a damaged gate or a wrong pin assumption.
5. Sample size: 3 parts per lot. **Any failure: stop and quarantine the lot; report to the owner (the pin-matrix condition fails).**

## IN-2 1N4148W switching diode (D_SW1–5, D_SH1–2, D_KG1)

Pinout used: pin 1 = K (cathode), pin 2 = A; footprint `Diode_SMD:D_SOD-123F`, pad 1 on the silkscreen cathode mark (DS-05 Diotec version 2026-06-12, p.1: band = cathode).

1. Diode range, **red (+) on the end without the band, black (−) on the band end**: Pass: forward drop about 0.5–0.72 V (DS-05 p.2: VF < 0.715 V at 1 mA; DMM diode ranges test at about 1 mA, check the DMM manual).
2. Reverse the probes: Pass: open (OL).
3. Sample size: 3 parts per lot, plus the first part of each placement session. Any failure: quarantine the lot and report.
4. At placement: the **band goes on the silkscreen cathode mark** (pad 1). Photograph each placed diode for the build record.

## IN-3 SS-23-832C slide switch (S1): contact sequence

Needed because the drawing (DS-16) gives no contact numbers and does not state break-before-make; the footprint `cw_tx:SS-23-832C` assumes the slider bridges contacts k and k+1 of each row (`hardware/cw_tx/test_schematic.py::test_s1_footprint_switch_positions`).

1. Number the contacts of a loose sample as the footprint does: looking at the terminals, row A = contacts 1–4 in slide order, row B = 5–8 (5 beside 1).
2. Continuity (beep) range, for each knob position, test every pair in each row. Pass:
   - position at the contact-1 end ("BENCH"): 1–2 and 5–6 closed, all others open;
   - middle ("OFF"): 2–3 and 6–7 closed, all others open;
   - contact-4 end ("BATT"): 3–4 and 7–8 closed, all others open;
   - rows A and B never connected to each other.
3. Break-before-make (only relevant if the battery path is reinstated, DR-005): slide slowly with the beeper on 1–2 and then 3–4; record whether any intermediate point closes 1–2–3–4 together. With DR-005 (battery DNP) this is information only.
4. Any mismatch: **do not fit**; the footprint pad order and the pin-matrix S1 rows must be revised first.
