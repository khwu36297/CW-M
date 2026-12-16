"""ADF4351 register audit: decode the GENERATED R0-R5 words field by field, state the meaning,
cite the datasheet (DS-01 = ADF4351 Rev. B, research/datasheets/MANIFEST.md) and check each field
against the design intent and the datasheet rule. Also confirms or refutes the reviewer's
pre-check list (owner Phase A review, correction 4).

Run:  py calculations/register_audit.py   -> reports/register_audit.md + calculations/output/register_audit.json
Exit code 1 if any field fails.
"""
from __future__ import annotations

import json
from pathlib import Path

import adf4351_registers as ar
from params import P, ensure_output_dir, revision

ROOT = Path(__file__).resolve().parents[1]
FIG = {0: "Fig. 24 p.16", 1: "Fig. 25 p.16", 2: "Fig. 26 p.17", 3: "Fig. 27 p.17", 4: "Fig. 28 p.18", 5: "Fig. 29 p.18"}
CP_MA = [round((k + 1) * 25.5 / 5100 / 16 * 1000, 2) for k in range(16)]   # DS-01 p.20 + Fig.26 table
MUX = {0: "three-state", 1: "DVDD", 2: "DGND", 3: "R counter out", 4: "N divider out", 5: "analog LD", 6: "digital LD"}
RFDIV = {0: 1, 1: 2, 2: 4, 3: 8, 4: 16, 5: 32, 6: 64}
PWR = {0: -4, 1: -1, 2: 2, 3: 5}

# (register, field, lsb, width, meaning(value)->str, check(value)->bool, datasheet text location, rule)
FIELDS = [
    (0, "INT", 15, 16, lambda v: f"INT = {v}", lambda v: v == 146, "p.19 '16-Bit Integer Value'", "INT ≥ 23 for 4/5 prescaler (Table 1, p.4)"),
    (0, "FRAC", 3, 12, lambda v: f"FRAC = {v}", lambda v: v == 17, "p.19 '12-Bit Fractional Value'", "0 ≤ FRAC < MOD"),
    (1, "Phase adjust", 28, 1, lambda v: "off" if v == 0 else "on", lambda v: v == 0, "p.19 'Phase Adjust'", "off"),
    (1, "Prescaler", 27, 1, lambda v: "4/5" if v == 0 else "8/9", lambda v: v == 0, "p.19 'Prescaler Value'", "4/5 allowed ≤ 3.6 GHz, INT ≥ 23 (Table 1 p.4)"),
    (1, "Phase", 15, 12, lambda v: f"{v}", lambda v: v == 1, "p.19 '12-Bit Phase Value'", "1 recommended"),
    (1, "MOD", 3, 12, lambda v: f"MOD = {v}", lambda v: v == 20, "p.19 '12-Bit Modulus Value'", "2 ≤ MOD ≤ 4095"),
    (2, "Noise mode", 29, 2, lambda v: {0: "low noise", 3: "low spur (dither)"}.get(v, "reserved"), lambda v: v == 0, "p.19 'Low Noise and Low Spur Modes'", "00 = low noise"),
    (2, "MUXOUT", 26, 3, lambda v: MUX.get(v, "reserved"), lambda v: v == 6, "p.20 'MUXOUT'", "110 = digital lock detect"),
    (2, "Ref doubler", 25, 1, lambda v: "on" if v else "off", lambda v: v == 0, "p.20 'Reference Doubler'", "off"),
    (2, "RDIV2", 24, 1, lambda v: "on" if v else "off", lambda v: v == 1, "p.20 'RDIV2'", "on (ECR-005)"),
    (2, "R counter", 14, 10, lambda v: f"R = {v}", lambda v: v == 1, "p.20 '10-Bit R Counter'", "1..1023"),
    (2, "Double buffer", 13, 1, lambda v: "on" if v else "off", lambda v: v == 0, "p.20 'Double Buffer'", "off (no RF divider change)"),
    (2, "CP current", 9, 4, lambda v: f"code {v:04b} = {CP_MA[v]} mA (RSET 5.1 kΩ)", lambda v: v == 7, "p.20 'Charge Pump Current Setting', Fig.26", "0111 = 2.50 mA"),
    (2, "LDF", 8, 1, lambda v: "FRAC-N (40 cycles)" if v == 0 else "INT-N (5 cycles)", lambda v: v == 0, "p.20 'Lock Detect Function'", "0 recommended for fractional-N"),
    (2, "LDP", 7, 1, lambda v: "10 ns" if v == 0 else "6 ns", lambda v: v == 0, "p.20 'Lock Detect Precision'", "10 ns with LDF=0"),
    (2, "PD polarity", 6, 1, lambda v: "positive" if v else "negative", lambda v: v == 1, "p.20 'Phase Detector Polarity'", "1 for passive loop filter"),
    (2, "Power-down", 5, 1, lambda v: "PD" if v else "normal", lambda v: v == 0, "p.20 'Power-Down (PD)'", "0"),
    (2, "CP three-state", 4, 1, lambda v: "3-state" if v else "normal", lambda v: v == 0, "p.20", "0"),
    (2, "Counter reset", 3, 1, lambda v: "reset" if v else "normal", lambda v: v == 0, "p.20", "0"),
    (3, "Band select clock mode", 23, 1, lambda v: "fast (≤500 kHz)" if v else "normal (≤125 kHz)", lambda v: v == 0, "p.21 'Band Select Clock Mode', p.13", "0 with divider 130 (DR-003)"),
    (3, "ABP", 22, 1, lambda v: "3 ns (INT-N)" if v else "6 ns (FRAC-N)", lambda v: v == 0, "p.21 'Antibacklash Pulse Width'", "6 ns for fractional-N"),
    (3, "Charge cancel", 21, 1, lambda v: "on" if v else "off", lambda v: v == 0, "p.21 'Charge Cancelation'", "0 in fractional-N"),
    (3, "CSR", 18, 1, lambda v: "on" if v else "off", lambda v: v == 0, "p.21 'CSR Enable'", "off (not required; possible with RDIV2 50 % duty)"),
    (3, "Clock div mode", 15, 2, lambda v: {0: "off", 1: "fast lock", 2: "resync"}.get(v, "reserved"), lambda v: v == 0, "p.21 'Clock Divider Mode'", "off"),
    (3, "Clock divider", 3, 12, lambda v: f"{v}", lambda v: True, "p.21 '12-Bit Clock Divider Value'", "unused while mode off"),
    (4, "Feedback select", 23, 1, lambda v: "fundamental (VCO)" if v else "divided", lambda v: v == 1, "p.21 'Feedback Select'", "1: N counts the VCO (N = 2349.6 MHz / 16 MHz)"),
    (4, "RF divider", 20, 3, lambda v: f"÷{RFDIV.get(v, '?')}", lambda v: v == 4, "p.21 'RF Divider Select', Fig.28", "100 = ÷16"),
    (4, "Band select divider", 12, 8, lambda v: f"{v} → {16e6 / v / 1e3:.2f} kHz", lambda v: v == 130 and 16e6 / v <= 125e3, "p.21 'Band Select Clock Divider Value', p.13", "≤125 kHz in normal mode"),
    (4, "VCO power-down", 11, 1, lambda v: "down" if v else "up", lambda v: v == 0, "p.21 'VCO Power-Down'", "0"),
    (4, "MTLD", 10, 1, lambda v: "on" if v else "off", lambda v: v == 1, "p.21 'Mute Till Lock Detect'", "on"),
    (4, "AUX select", 9, 1, lambda v: "VCO fundamental" if v else "divided", lambda v: True, "p.21 'AUX Output Select'", "don't care (AUX off)"),
    (4, "AUX enable", 8, 1, lambda v: "on" if v else "off", lambda v: v == 0, "p.21 'AUX Output Enable'", "off (WO-B6)"),
    (4, "AUX power", 6, 2, lambda v: f"{PWR[v]} dBm", lambda v: True, "p.21 'AUX Output Power'", "don't care (AUX off)"),
    (4, "RF output enable", 5, 1, lambda v: "on" if v else "off", lambda v: v == 1, "p.21 'RF Output Enable'", "on in the RF-on word; off in the safe word"),
    (4, "Output power", 3, 2, lambda v: f"{PWR[v]:+d} dBm", lambda v: v == 3, "p.21 'Output Power'", "+5 dBm (ECR-004)"),
    (5, "LD pin mode", 22, 2, lambda v: {0: "low", 1: "digital LD", 2: "low", 3: "high"}[v], lambda v: v == 1, "p.22 'Lock Detect Pin Operation', Fig.29", "01 = digital lock detect"),
    (5, "Reserved DB20:19", 19, 2, lambda v: f"{v:02b}", lambda v: v == 3, "Fig.29 p.18", "must be 11"),
]

PRECHECK = [  # reviewer's claims (owner Phase A review, correction 4)
    ("R=1", 2, "R counter"), ("RDIV2=1", 2, "RDIV2"), ("doubler off", 2, "Ref doubler"), ("CP=0111 (2.5 mA)", 2, "CP current"),
    ("LDF=FRAC-N", 2, "LDF"), ("LDP=10 ns", 2, "LDP"), ("PD polarity positive", 2, "PD polarity"),
    ("MUXOUT=digital LD", 2, "MUXOUT"), ("low-noise mode", 2, "Noise mode"), ("feedback fundamental", 4, "Feedback select"),
    ("divider 16", 4, "RF divider"), ("band-select 128 (now 130 per DR-003)", 4, "Band select divider"),
    ("RFout on", 4, "RF output enable"), ("+5 dBm", 4, "Output power"), ("AUX off", 4, "AUX enable"), ("MTLD on", 4, "MTLD"),
]


def audit() -> dict:
    regs = ar.build_registers(ar.config_from_parameters())
    safe = ar.build_registers(ar.config_from_parameters(rf_enable=0))
    rows = []
    for r, name, lsb, w, meaning, check, where, rule in FIELDS:
        v = ar.decode_field(regs[f"R{r}"], lsb, w)
        rows.append({"reg": f"R{r}", "field": name, "bits": f"DB{lsb + w - 1}:DB{lsb}" if w > 1 else f"DB{lsb}",
                     "value": v, "meaning": meaning(v), "datasheet": f"DS-01 {where}; map {FIG[r]}", "rule": rule,
                     "status": "PASS" if check(v) else "FAIL"})
    for r in range(6):  # control bits
        ok = regs[f"R{r}"] & 7 == r
        rows.append({"reg": f"R{r}", "field": "Control bits", "bits": "DB2:DB0", "value": regs[f"R{r}"] & 7,
                     "meaning": f"selects R{r}", "datasheet": f"DS-01 map {FIG[r]}", "rule": f"= {r}", "status": "PASS" if ok else "FAIL"})
    by = {(row["reg"], row["field"]): row for row in rows}
    pre = []
    for claim, r, field in PRECHECK:
        row = by[(f"R{r}", field)]
        pre.append({"claim": claim, "decoded": row["meaning"], "result": "CONFIRMED" if row["status"] == "PASS" else "REFUTED"})
    fvco = 16e6 * (ar.decode_field(regs["R0"], 15, 16) + ar.decode_field(regs["R0"], 3, 12) / ar.decode_field(regs["R1"], 3, 12))
    derived = {"f_PFD_Hz": 32e6 * 1 / (1 * 2), "f_VCO_Hz": fvco, "f_RF_Hz": fvco / 16,
               "band_select_time_us": 10 * 130 / 16e6 * 1e6,
               "safe_word_differs_only_in_DB5": (safe["R4"] ^ regs["R4"]) == 1 << 5}
    return {"parameter_revision": revision(), "registers": {k: f"0x{v:08X}" for k, v in regs.items()},
            "safe_R4": f"0x{safe['R4']:08X}", "fields": rows, "precheck": pre, "derived": derived,
            "all_pass": all(x["status"] == "PASS" for x in rows) and derived["safe_word_differs_only_in_DB5"]
                        and abs(derived["f_RF_Hz"] - 146.85e6) < 1e-3}


def write_md(a: dict) -> str:
    L = ["# ADF4351 register audit (generated by `py calculations/register_audit.py`)", "",
         f"Parameters {a['parameter_revision']}. Source of words: `calculations/adf4351_registers.py`. "
         "Datasheet: **DS-01 ADF4351 Rev. B** (research/datasheets/MANIFEST.md).", "",
         "Words: " + ", ".join(f"{k} = {v}" for k, v in a["registers"].items()) + f"; safe R4 = {a['safe_R4']}.", "",
         f"Derived: f_PFD 16 MHz (32 MHz / RDIV2), f_VCO {a['derived']['f_VCO_Hz']/1e6:.6f} MHz, "
         f"f_RF {a['derived']['f_RF_Hz']/1e6:.6f} MHz, band-select time {a['derived']['band_select_time_us']:.2f} µs, "
         f"safe word differs only in DB5: {a['derived']['safe_word_differs_only_in_DB5']}.", "",
         "| Reg | Field | Bits | Value | Meaning | Rule / intent | Datasheet (DS-01) | Status |", "|---|---|---|---|---|---|---|---|"]
    for r in a["fields"]:
        L.append(f"| {r['reg']} | {r['field']} | {r['bits']} | {r['value']} | {r['meaning']} | {r['rule']} | {r['datasheet']} | {r['status']} |")
    L += ["", "## Reviewer pre-check (owner Phase A review, correction 4)", "", "| Claim | Decoded | Result |", "|---|---|---|"]
    L += [f"| {p['claim']} | {p['decoded']} | {p['result']} |" for p in a["precheck"]]
    L += ["", f"**Overall: {'PASS' if a['all_pass'] else 'FAIL'}** (field positions per DS-01 Figs. 24–29; "
          "hardware behaviour NOT yet measured, so lock/frequency stays PASS WITH CONDITIONS at system level).", ""]
    return "\n".join(L)


def main() -> int:
    a = audit()
    (ensure_output_dir() / "register_audit.json").write_text(json.dumps(a, indent=2), encoding="utf-8")
    (ROOT / "reports" / "register_audit.md").write_text(write_md(a), encoding="utf-8")
    fails = [f"{r['reg']}.{r['field']}" for r in a["fields"] if r["status"] != "PASS"]
    print(f"Register audit: {len(a['fields'])} fields, fails {fails or 'none'}; "
          f"pre-check {sum(p['result'] == 'CONFIRMED' for p in a['precheck'])}/{len(a['precheck'])} confirmed")
    return 0 if a["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
