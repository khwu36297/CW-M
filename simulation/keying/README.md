# simulation/keying — WO-C8 key-off isolation, WO-C9 envelope / OBW99 (ECR-018)

| Script | What | Run time |
|---|---|---|
| `derive_sim_switch_curve.py [--check]` | SIMULATED steady-state curve \|S21\|(PWM code) (ngspice DC sweep of the driver + TT 4 ns ASSUMED switch card) → `firmware/calibration/switch_attenuation_SIMULATED.csv`, the design input of the firmware envelope table while no MEASURED curve exists | ~5 s |
| `run_c8_c9_envelope.py [--lut f.json --tag t]` | Firmware table → AVR PWM + KEY_GATE/D_KG1 → ngspice driver transient (tmax and tmax/2) → three switch models → edges, Morse timing, full-message OBW99 (periodic DFT + analyser max-hold), key-off (static .ac at the simulated off bias + qucsator worst corner + layout bypass budget) | ~3 min |
| `run_c9_calibration_loop.py` | Model-spread study: table pre-distorted from each model's curve, evaluated on all models | ~10 min |
| `test_c8_c9.py` | Fast checks + result checks (pytest) | s |

Inputs: `firmware/cw_tx/envelope_table.h`, `simulation/rf_switch/results/rf_switch_sim.json` (SPICE .ac curves — run
`sim_rf_switch` first), `simulation/rf_switch/run_rf_switch.py` (driver netlist, diode cards, provenance).
Criteria: DR-014 / `reports/owner_assumptions.md` items 5, 6, 8. Report: `reports/c8_c9_keying.md`.
Status of every number: SIMULATED with ASSUMED / generic model cards; NOT MEASURED. Raw wrdata (~0.2 GB per run)
is deleted after reading; `results/raw/` is git-ignored.
