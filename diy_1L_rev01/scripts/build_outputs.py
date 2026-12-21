"""Fabrication outputs: 1-layer Gerber zips, drill files, schematic PDF/SVG, schematics_all.pdf,
F.Cu emptiness check.  Run with system python (calls kicad-cli)."""
from __future__ import annotations

import json
import re
import shutil
import zipfile
from pathlib import Path

from pypdf import PdfWriter, PdfReader

import build_sch
from common import ROOT

MODS = ["mod1_power_mcu_clock", "mod2_rf_chain", "mod3_lpf"]
SHEETS = MODS + ["system_full", "system_interconnect"]
OUT = ROOT / "outputs"


def schematic_files():
    pdfs = []
    for p in SHEETS:
        d = ROOT / p
        sch = d / f"{p}.kicad_sch"
        pdf = d / f"{p}_schematic.pdf"
        build_sch.cli("sch", "export", "pdf", "-o", pdf, sch)
        svgdir = d / "svg"
        if svgdir.exists():
            shutil.rmtree(svgdir)
        build_sch.cli("sch", "export", "svg", "-o", svgdir, sch)
        for f in svgdir.glob("*.svg"):
            f.replace(d / f"{p}_schematic.svg")
        shutil.rmtree(svgdir, ignore_errors=True)
        pdfs.append(pdf)
    w = PdfWriter()
    for f in [ROOT / "system_full" / "system_full_schematic.pdf",
              ROOT / "system_interconnect" / "system_interconnect_schematic.pdf"] + \
             [ROOT / m / f"{m}_schematic.pdf" for m in MODS]:
        for page in PdfReader(str(f)).pages:
            w.add_page(page)
    OUT.mkdir(exist_ok=True)
    with open(OUT / "schematics_all.pdf", "wb") as fh:
        w.write(fh)
    return pdfs


def gerbers():
    res = {}
    for p in MODS:
        d = ROOT / p
        g = d / "gerber"
        if g.exists():
            shutil.rmtree(g)
        g.mkdir()
        pcb = d / f"{p}.kicad_pcb"
        build_sch.cli("pcb", "export", "gerbers", "-l", "B.Cu,F.SilkS,Edge.Cuts,B.Mask,F.Cu", "-o", g, pcb)
        build_sch.cli("pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th",
                      "--generate-map", "--map-format", "pdf", "-o", g, pcb)
        fcu = next(g.glob("*F_Cu*"))
        txt = fcu.read_text()
        flashes = len(re.findall(r"D03\*", txt))
        draws = len(re.findall(r"D0[12]\*", txt))
        res[p] = {"F.Cu_flashes": flashes, "F.Cu_draws": draws}
        zp = d / f"{p}_gerbers_1L.zip"
        with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(g.iterdir()):
                if "F_Cu" in f.name:
                    continue           # single-sided package: B.Cu, F.SilkS, Edge.Cuts, B.Mask, drills
                z.write(f, f.name)
        res[p]["zip"] = zp.name
        res[p]["files"] = sorted(f.name for f in g.iterdir() if "F_Cu" not in f.name)
    return res


if __name__ == "__main__":
    schematic_files()
    r = gerbers()
    (OUT / "fab_check.json").write_text(json.dumps(r, indent=1))
    print(json.dumps(r, indent=1))
