"""SIMULATED steady-state switch curve |S21|(PWM code) for the envelope LUT pre-distortion (C9 fix, ECR-018).

Same format as the MEASURED calibration file (firmware/calibration/switch_attenuation.csv, RK-23):
    code,s21_dB
Method: ngspice-47 DC sweep of the envelope driver (simulation/rf_switch driver netlist, MMBT2222A card,
KEY_GATE high so the D_KG1 clamp is reverse-biased) with the PWM pin replaced by its average
V = 5 (code+1)/256 (AVR fast PWM; code 0 = 0 V, 255 = 5 V); series-diode current -> |S21| through the
SPICE .ac curve of the double-pi with the ASSUMED TT 4 ns 1N4148W card (DS-05) - the design model of C9.
Output: firmware/calibration/switch_attenuation_SIMULATED.csv. gen_headers uses it ONLY when no MEASURED
file exists, and the header then still says UNCALIBRATED (ENV_TABLE_CALIBRATED 0, #warning kept).

Run:  py simulation/keying/derive_sim_switch_curve.py [--check]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import run_c8_c9_envelope as c9  # noqa: E402

rsw = c9.rsw
OUT = ROOT / "firmware" / "calibration" / "switch_attenuation_SIMULATED.csv"
CODES = sorted(set(range(0, 256, 5)) | {254, 255})


def dc_sweep() -> dict:
    base = rsw.driver_netlist("dcsweep", [], 0.0, vpwm_dc=0.0)
    i = base.index("op\nprint")
    j = base.index("\n", base.index("print", i)) + 1
    ctl = ("save v(vctl) @d.xd1.d1[id] @d.xd4.d1[id] @d.xd2.d1[id] @d.xd3.d1[id] @d.xd5.d1[id]\n"
           "dc VPWM 0 5 0.009765625\n"
           "wrdata dcs_curr.txt v(vctl) @d.xd1.d1[id] @d.xd4.d1[id] @d.xd2.d1[id] @d.xd3.d1[id] @d.xd5.d1[id]\n")
    net = base[:i] + ctl + base[j:]
    net = net.replace(".model QNPN", "VKG kg 0 DC 5\nXDKG vctl kg DIO\n.model QNPN", 1)
    c9.NET.mkdir(parents=True, exist_ok=True)
    c9.RAW.mkdir(parents=True, exist_ok=True)
    p = c9.NET / "driver_dc_sweep.cir"
    p.write_text(net, encoding="utf-8")
    rsw.ngspice(p, cwd=c9.RAW)
    w = rsw.read_wrdata(c9.RAW / "dcs_curr.txt")
    k = list(w.keys())
    return {"v": w[k[0]], "i_d1": w[k[2]] * 1e3, "i_d4": w[k[3]] * 1e3, "i_sh": (w[k[4]] + w[k[5]] + w[k[6]]) * 1e3}


def curve_rows(model: str = "TT4n") -> list[tuple[int, float]]:
    """|S21|(code) for one switch model: TT4n / TI (SPICE .ac curves) or PY (Python small-signal, nominal)."""
    s = dc_sweep()
    out = []
    for c in CODES:
        v = 0.0 if c == 0 else (5.0 if c >= 255 else 5.0 * (c + 1) / 256)
        dr = {k: np.array([float(np.interp(v, s["v"], s[k]))]) for k in ("i_d1", "i_d4", "i_sh")}
        a = c9.amplitudes(dr)[model][0]
        out.append((c, float(20 * np.log10(max(abs(a), 1e-12)))))
    return out


def render(rows) -> str:
    return "code,s21_dB\n" + "".join(f"{c},{s:.2f}\n" for c, s in rows)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--model", default="TT4n", choices=("TT4n", "TI", "PY"),
                    help="switch model; only TT4n (design model) writes the firmware file")
    ap.add_argument("--out", help="output CSV (required for --model TI/PY: model-spread study only)")
    a = ap.parse_args()
    txt = render(curve_rows(a.model))
    if a.model != "TT4n" or a.out:
        if not a.out:
            ap.error("--out is required for --model TI/PY")
        Path(a.out).write_text(txt, encoding="utf-8")
        print(f"wrote {a.out}")
        return 0
    if a.check:
        ok = OUT.exists() and OUT.read_text(encoding="utf-8") == txt
        print("switch_attenuation_SIMULATED.csv", "up to date" if ok else "STALE")
        return 0 if ok else 1
    OUT.write_text(txt, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
