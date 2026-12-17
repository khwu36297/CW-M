# Layout requirements collected before Phase D (inputs to the PCB layout; no Gerber/drill/position export)

| ID | Requirement | Source |
|---|---|---|
| LR-01 | Silkscreen at J_BENCH1 (screw terminal, not keyed): "+" and "−" next to the terminals and the text "**3.0–4.2 V MAX**" | DR-011 (owner Q-B4), owner Message 18 item 1 |
| LR-02 | LDL1117 (U_LDO_RF1) tab copper is VOUT (3V3_RF), not GND | DS-03 DS12022 Rev 7 Table 1; G6 review |
| LR-03 | Damping branch C_DAMP1 + R_DAMP1 placed at the LDO_RF input (5V0_RFLDO), short loop to GND. R_DAMP1 alternate (2 × LTR18EZPFLR300 in parallel, 1206) needs either two 1206 pads in parallel or a footprint that accepts both | RK-30, owner Message 17 item 2 |
| LR-04 | J_ANT1 footprint from DS-17 "Recommended P.C.B Layout" (Neltron 7087-SJ7501 rev D) | G6 review, Phase D first step |
