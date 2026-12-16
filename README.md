# CubeSat CW RF Transmitter — 146.850 MHz (KNACKSAT-2 INSTED GS)

An educational engineering prototype for the KMUTNB Space Communication group project. **It is not space-qualified or flight-qualified.** A real CubeSat deployment would need separate environmental, radiation, thermal-vacuum, vibration, EMC, reliability, safety and regulatory qualification.

**Controlling documents:**
- [Design Instruction v1.0](docs/source/Design_Instruction_v1.0_2026-11-28.pdf) for the course requirements;
- [Master Brief V2.1](CubeSat_CW_Transmitter_Claude_Code_Brief_V2.1.md) for the project choices and workflow.

**Current status:** [reports/engineering_review_M2.md](reports/engineering_review_M2.md). Design Document draft: [reports/design_document.md](reports/design_document.md).

## Environment (audited 2026-12-15)

| Tool | Version | Status |
|---|---|---|
| Windows 11 Home | 10.0.26300 | — |
| Python (`py` launcher) | 3.14.3 | OK (`python` resolves to the Store alias; use `py`) |
| numpy / scipy / pandas / matplotlib | 2.4.4 / 1.17.1 / 3.0.2 / 3.10.8 | OK |
| pytest / scikit-rf | 9.2.0 / 2.3.0 | installed 2026-12-15 from PyPI |
| Git | 2.56.1 | OK; the repository was initialised 2026-12-15 |
| arduino-cli (bundled with Arduino IDE) | 1.6.0, core arduino:avr 1.8.8 | OK |
| KiCad (per-user install) | 10.0.9 (`%LOCALAPPDATA%\Programs\KiCad\10.0\bin\kicad-cli.exe`) | OK. Smoke test PASS |
| ngspice (portable) | 47 (`C:\Users\ACER\tools\ngspice-47\Spice64\bin\ngspice_con.exe`) | Installed 2026-12-15 from the official SourceForge project; SHA-1/MD5 matched. RC smoke test PASS |
| Qucs-S (portable) | 26.2.0 (`C:\Users\ACER\tools\qucs-s-26.2.0\bin\`) | Installed 2026-12-15 from GitHub ra3xdh/qucs_s; SHA-256 matched the release digest. S-parameter smoke test PASS |
| ADIsimPLL | 5.90 (`C:\Program Files (x86)\Applied Radio Labs\ADIsimPLL Ver 5.90\bin\SimPLL_AD.exe`) | Installed by the owner 2026-12-16; detected by the smoke test. GUI tool: follow `simulation/pll/ADIsimPLL_entry_sheet.md`, then `py simulation/pll/compare_adisimpll.py` |
| LTspice, openEMS | — | Not installed (ngspice and Qucs-S cover SPICE/RF; the antenna uses the analytical Carter model) |

Tool smoke tests (override paths with `CW_NGSPICE`, `CW_QUCSATOR`, `CW_KICADCLI`):

```powershell
py tools/tool_smoke_test.py
```

## Setup

```powershell
py -m pip install -r requirements.txt
```

## Run

All calculations, archived as a timestamped regression run:

```powershell
py tools/run_regression.py
```

Unit tests only (calculations and firmware host tests):

```powershell
py -m pytest calculations/tests firmware/tests -q -p no:anyio
```

Firmware: regenerate the headers from the calculations, then compile (see `firmware/README.md`):

```powershell
py firmware/tools/gen_headers.py
```

```powershell
& "$env:LOCALAPPDATA\Programs\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe" compile --fqbn arduino:avr:nano --output-dir firmware/build firmware/cw_tx
```

Single calculation, for example:

```powershell
cd calculations; py frequency_plan.py
```

The scripts write to `calculations/output/`. This folder is git-ignored because its contents are regenerated; archived copies with hashes live under `simulation/results/regression/<UTC timestamp>/`.

Arduino CLI path (not on PATH):
`%LOCALAPPDATA%\Programs\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe`

## Layout

| Path | Content |
|---|---|
| `calculations/design_parameters.json` | **The single source of truth for design parameters.** Every value carries a status label |
| `calculations/*.py` | Frequency plan, ADF4351 registers, Morse golden reference, link budget, harmonic rejection, RF level plan, keying spectrum, PLL loop-filter cross-check, filter synthesis, RF switch, PA study, power budget, dipole |
| `calculations/tests/` | pytest suite |
| `requirements/` | Requirements traceability matrix, assumptions register, interface control document, change log, risk/FMEA |
| `research/` | Source register and datasheet register |
| `bom/` | BOM and the ES-only availability audit |
| `reports/` | Engineering reviews M1/M2, Design Document draft, V&V report, block design studies (filters, switch, PA, antenna, power, PLL cross-check), keying trade study, simulation plan |
| `test/procedures/` | Stage 0 / 1a / 1b / 2 and firmware procedures |
| `.claude/skills/` | 16 project Agent Skills (Master Brief V2.1.4) |
| `firmware/` | Arduino Nano firmware FW 0.1.0, header generator, host tests, build info |
| `hardware/`, `pcb_fabrication/` | Empty until the relevant gates pass (KiCad not installed) |
| `simulation/results/regression/` | Timestamped regression archives |

## Status labels

SPECIFIED · PROPOSED · ASSUMED · CALCULATED · SIMULATED · MEASURED · VERIFIED · OPEN · BLOCKED (Master Brief V2.0.1).
