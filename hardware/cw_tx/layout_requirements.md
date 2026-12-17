# Layout requirements collected before Phase D (inputs to the PCB layout; no Gerber/drill/position export)

| ID | Requirement | Source |
|---|---|---|
| LR-01 | Silkscreen at J_BENCH1 (screw terminal, not keyed): "+" and "−" next to the terminals and the text "**SET 4.0 V (3.8–4.2 V) — PROTECTED −12…+12 V ONLY**" | DR-011 (owner Q-B4), owner Messages 18 item 1, 19 item 4 (ECR-016) 21 and 22 (range 4.0 V / 3.8–4.2 V) |
| LR-02 | LDL1117 (U_LDO_RF1) tab copper is VOUT (3V3_RF), not GND | DS-03 DS12022 Rev 7 Table 1; G6 review |
| LR-03 | Damping branch C_DAMP1 + R_DAMP1 placed at the LDO_RF input (5V0_RFLDO), short loop to GND. R_DAMP1 alternate (2 × LTR18EZPFLR300 in parallel, 1206) needs either two 1206 pads in parallel or a footprint that accepts both | RK-30, owner Message 17 item 2 |
| LR-04 | J_ANT1 footprint from DS-17 "Recommended P.C.B Layout" (Neltron 7087-SJ7501 rev D) | G6 review, Phase D first step |
| LR-05 | Bench OVP (ECR-016): Q_REV1, Q_OV1, U_OV1, Q_OVD1, D_GREV1, D_GOV1 close together next to J_BENCH1; gate clamps directly across each FET G-S; C_GOV1 at the Q_OV1 gate; S1 fed only from VIN_BENCH_OV | ECR-016 |
| LR-06 | RF keying switch isolation (updated ECR-022, `reports/envelope_robustness_lr06.md` §4): coupling from any full-signal node upstream of the switch (π pad input, BPF, ADF4351 output) to the switch output / PA input copper **≤ 5.7 fF** (key-off ≤ −56 dBc with the worst diode corner; −50 dBc at 21 fF). Estimated 3.9 fF for ≤ 5 mm exposure at ≥ 5 mm spacing with a grounded, via-fenced guard strip. Stray across the switch's own input/output nodes is not critical (shunted in key-off, SPICE ≤ −80 dBc at 0.3 pF). Keep input and output traces apart with a grounded via-fenced strip; no parallel runs; shunt-diode ground returns via-to-plane at each pad. With the ECR-022 ADF4351 mute the key-off limit itself holds up to ~6 pF; LR-06 stays for margin | WO-C8, `simulation/keying/run_lr06_stray_sweep.py` |
