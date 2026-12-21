"""Tiny ngspice batch runner (ngspice-47 portable, see repo README)."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import numpy as np

NGSPICE = os.environ.get(
    "CW_NGSPICE", r"C:\Users\ACER\tools\ngspice-47\Spice64\bin\ngspice_con.exe")
ROOT = Path(__file__).resolve().parents[1]
SIMDIR = ROOT / "sim" / "spice"


def run(name: str, netlist: str, vectors: list[str], analysis: str, complex_out=False):
    """Write <name>.cir, run ngspice -b, return dict of numpy arrays.

    analysis: the analysis line, e.g. '.ac dec 400 10meg 2g' or '.tran ...' or '.dc ...'
    vectors: expressions for wrdata (first column = sweep variable automatically).
    """
    SIMDIR.mkdir(parents=True, exist_ok=True)
    out = SIMDIR / f"{name}.dat"
    if complex_out:
        exprs = []
        for v in vectors:
            exprs += [f"real({v})", f"imag({v})"]
    else:
        exprs = vectors
    cir = (f"* {name}\n{netlist}\n{analysis}\n.control\nset noaskquit\nset wr_singlescale\n"
           f"set wr_vecnames\noption numdgt=10\nrun\nwrdata {out.name} {' '.join(exprs)}\n"
           f".endc\n.end\n")
    (SIMDIR / f"{name}.cir").write_text(cir)
    r = subprocess.run([NGSPICE, "-b", f"{name}.cir"], cwd=SIMDIR, capture_output=True,
                       text=True, timeout=600)
    (SIMDIR / f"{name}.log").write_text(r.stdout + "\n" + r.stderr)
    if not out.exists():
        raise RuntimeError(f"ngspice failed for {name}:\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}")
    data = np.atleast_2d(np.loadtxt(out, skiprows=1))
    res = {"x": data[:, 0]}
    if complex_out:
        for i, v in enumerate(vectors):
            res[v] = data[:, 1 + 2 * i] + 1j * data[:, 2 + 2 * i]
    else:
        for i, v in enumerate(vectors):
            res[v] = data[:, 1 + i]
    return res
