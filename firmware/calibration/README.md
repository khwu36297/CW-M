# Envelope calibration (RK-23)

`TEMPLATE_switch_attenuation.csv` is **illustrative only** and is never used by the build.

The header generator uses a calibration only when a **measured** file is present at `firmware/calibration/switch_attenuation.csv`. Without it, `envelope_table.h` keeps the uncalibrated ramp, and its header says `UNCALIBRATED`.

## Files
| File | Role |
|---|---|
| `switch_attenuation.csv` | **MEASURED** curve (TP-1A section 7). When present, gen_headers pre-distorts the table from it and sets `ENV_TABLE_CALIBRATED 1`. Not present yet (RK-23 open). |
| `envelope_lut_minimax_SIMULATED.json` | DEFAULT uncalibrated table (ECR-020): minimax over the three simulated switch models, `simulation/keying/design_minimax_lut.py`. |
| `switch_attenuation_SIMULATED.csv` | single-model (TT4n) SIMULATED curve (ECR-018); used only if the minimax file is absent. |
| `TEMPLATE_switch_attenuation.csv` | illustrative only, never used. |

## Measurement: TP-1A section 7 (RK-23, ECR-021)
RTL-SDR + ≥ 70 dB fixed attenuation (DR-014). Staircase test build `-DCW_TEST_CARRIER=1 -DCW_TEST_ENV_STEPS=1`,
`rtl_sdr` capture, then:

    py firmware/tools/envelope_calibration.py curve  --iq cal_steps.cu8 --fs 1024000 --out firmware/calibration/switch_attenuation.csv
    py firmware/tools/gen_headers.py
    py firmware/tools/envelope_calibration.py verify --iq verify.cu8   --fs 1024000

Pass criteria, timing and records: `test/procedures/TP-1A_rf_parameters.md` section 7. Mandatory before the demo
(`test/procedures/DEMO_checklist.md` row 0).
