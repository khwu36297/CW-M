"""Generate the board BOM from the schematic part catalogue (hardware/cw_tx/netlist_spec.py).

Usage:  py tools/gen_bom.py            -> bom/bom.csv (= bom/bom_from_schematic.csv), bom/bom_from_schematic.md,
                                          bom/bom_open_items.md
        py tools/gen_bom.py --check    -> exit 1 if a committed file differs, the ES-only rule fails, or the
                                          deprecated legacy BOM was edited / disagrees with the schematic

Single source of truth (ECR-023, owner Message 28 item 1): the schematic catalogue. bom/bom.csv is GENERATED and
byte-identical to bom/bom_from_schematic.csv, so the two cannot diverge. The hand-written M1/M2 summary is frozen
as bom/legacy/bom_manual_M2_DEPRECATED.csv (SHA-256 below); its TBD datasheet fields are carried as generated open
items (column "Datasheet" from research/datasheet_register.csv -> bom/bom_open_items.md).

Lines are grouped by (MPN, value, footprint, DNP). ES-only rule (work order, ECR-002): every fitted line must
carry an ES P/N, except the ADF4351 (procurement exception ECR-002). Lines that are DNP (DR-005) or depend on
an owner decision (RK-34 MCU board) are reported, not failed. Test pads (no part) are excluded.
"""
from __future__ import annotations

import csv
import io
import re
import sys
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "hardware" / "cw_tx"))
import netlist_spec as spec  # noqa: E402

COLS = ["Line", "Refs", "Qty", "Value", "Manufacturer", "MPN", "ES P/N", "Footprint", "Fitted", "Status", "Datasheet",
        "Notes"]
DS_REGISTER = ROOT / "research" / "datasheet_register.csv"
LEGACY = ROOT / "bom" / "legacy" / "bom_manual_M2_DEPRECATED.csv"
LEGACY_SHA256 = "154ff0c532ac37a9b23ae48b746630ed951fefb932ee87fddfa4158c057b9060"   # frozen 2026-12-17 (ECR-023), LF-normalised
EXCEPTION_MPN = "ADF4351BCPZ"          # ECR-002
OWNER_DECISION = {"A_MCU1": "RK-34 (MCU board: genuine Nano vs ES clone)"}

# Items outside the board count or outside ES. Review 2026-12-16 (work_order Message 15 item 1): keep visible.
NON_ES_ITEMS = [
    ("ADF4351BCPZ (U_PLL1)", "yes (fitted line 28)", "NOT at ES", "Owner exception ECR-002: bare IC from an authorised ADI channel"),
    ("Arduino Nano (A_MCU1)", "yes (fitted)", "ES listing says ATmega328PB, 0 stock", "RK-34 / Q-B3: genuine 328P Nano from lab stock or ES clone"),
    ("Battery path BH1, F1, F2, Q_REV2, R_QREV2", "yes, as DNP (not fitted)", "ES P/N for all except F1 (part TBD)", "DR-005 Configuration A; battery operation BLOCKED (RK-20 / G6-B1 / G6-B2)"),
    ("18650 cell BT1 (protected)", "no (not on the schematic)", "Protected cell NOT found at ES", "DNP under DR-005; owner/safety decision if the battery returns"),
    ("Antenna element wire / tube (dipole)", "no", "Not yet checked at ES", "OPEN: C12 antenna design picks the material; ES check then"),
    ("Coax feed line (50 ohm) and antenna-side SMA", "no", "Not yet checked at ES", "OPEN: C12"),
    ("Ferrite for the choke balun", "no", "Not yet checked at ES (impedance at 146.85 MHz needed)", "OPEN: C12"),
    ("Attenuators 30/60 dB and 50 ohm dummy loads", "no", "NOT found at ES", "Course: provided by INSTED; confirm with TA"),
    ("Copper-clad FR-4 laminate and etchant (ferric chloride)", "no", "NOT found at ES", "OPEN: owner decision; PCB fabrication route (CNC / etch) not chosen; no fabrication without approval"),
    ("SMA end-launch J_ANT1 (7087-SJ7501)", "yes (fitted)", "ES 061003148", "Footprint still a placeholder: draw from DS-17 at the start of Phase D"),
]


MANIFEST = ROOT / "research" / "datasheets" / "MANIFEST.md"


def _manifest():
    out = []
    if MANIFEST.exists():
        for line in MANIFEST.read_text(encoding="utf-8").splitlines():
            c = [x.strip() for x in line.split("|")]
            if len(c) > 6 and re.fullmatch(r"DS-\d+", c[1]):
                for tok in re.split(r"[ ,;/()]+", c[4]):
                    t = re.sub(r"[^A-Z0-9]", "", tok.upper())
                    if len(t) >= 5:
                        out.append((t, c[1], re.sub(r"\*", "", c[5])[:60]))
    return out


_MAN = _manifest()


def datasheet_status(mpn: str) -> str:
    """READ (datasheet on file in research/datasheets/MANIFEST.md, cited by the G6 pin matrix, or register entry
    read) or OPEN, by MPN prefix match. MANIFEST first, then research/datasheet_register.csv."""
    keys = [re.sub(r"[^A-Z0-9]", "", k.upper()) for k in re.split(r"[ ,;/()+]+", mpn)]
    for key in (k for k in keys if len(k) >= 5):
        for t, ds, rev in _MAN:
            if key.startswith(t) or t.startswith(key):
                return f"READ ({ds}, {rev})"
    key = re.sub(r"[^A-Z0-9]", "", mpn.upper())
    if not DS_REGISTER.exists():
        return "OPEN (no datasheet register)"
    for r in csv.DictReader(DS_REGISTER.open(encoding="utf-8")):
        m = re.sub(r"[^A-Z0-9]", "", r["mpn"].upper())
        if len(m) >= 5 and m != "TBD" and (key.startswith(m) or m.startswith(key)):
            st = r["read_status"].strip()
            if st.upper().startswith("READ"):
                return f"READ ({r['revision'] or 'rev. n/a'})"
            return f"OPEN ({st})"
    return "OPEN (datasheet not read / not registered)"


def lines():
    groups = OrderedDict()
    for ref, p in spec.PARTS.items():
        if not p["in_bom"] or p["MPN"].startswith("PCB test pad"):
            continue
        key = (p["MPN"], p["value"], p["footprint"], bool(p.get("dnp")))
        g = groups.setdefault(key, {"refs": [], "p": p})
        g["refs"].append(ref)
    out = []
    for i, ((mpn, val, fp, dnp), g) in enumerate(groups.items(), 1):
        p = g["p"]
        refs = sorted(g["refs"], key=lambda r: (re.sub(r"\d+$", "", r), int(re.search(r"(\d+)$", r).group(1))
                                                 if re.search(r"(\d+)$", r) else 0))
        out.append({"Line": i, "Refs": " ".join(refs), "Qty": len(refs), "Value": val,
                    "Manufacturer": p["Manufacturer"], "MPN": mpn, "ES P/N": p["ES_PN"], "Footprint": fp,
                    "Fitted": "DNP (DR-005)" if dnp else "yes", "Status": p["Status"],
                    "Datasheet": datasheet_status(mpn),
                    "Notes": p["Note"].replace("\n", " ")})
    return out


def audit(rows):
    """Return (errors, notes) for the ES-only rule."""
    errors, notes = [], []
    for r in rows:
        es = str(r["ES P/N"])
        has_es = bool(re.search(r"\d{4}-\d{4}-\d", es))
        refs = r["Refs"].split()
        if r["MPN"] == EXCEPTION_MPN:
            notes.append(f"line {r['Line']} {r['MPN']}: outside ES under ECR-002 (owner exception)")
        elif r["Fitted"] != "yes":
            notes.append(f"line {r['Line']} {r['Refs']}: DNP under DR-005 ({'ES ' + es if has_es else 'part TBD'})")
        elif any(x in OWNER_DECISION for x in refs):
            notes.append(f"line {r['Line']} {r['Refs']}: {OWNER_DECISION[refs[0]]}; ES {es}")
        elif not has_es or "TBD" in r["MPN"]:
            errors.append(f"line {r['Line']} {r['Refs']} {r['MPN']}: no ES P/N")
    return errors, notes


def render(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    errors, notes = audit(rows)
    md = ["# Board BOM generated from the schematic catalogue", "",
          "Generated by `py tools/gen_bom.py` from `hardware/cw_tx/netlist_spec.py` (the same data that produces the "
          "KiCad schematic). **Authoritative** for the cw_tx board; `bom/bom.csv` is the same file (generated, "
          "byte-identical). The hand-written M1/M2 summary is frozen and DEPRECATED in `bom/legacy/` (ECR-023). "
          "Open datasheet-detail items: `bom/bom_open_items.md`.", "",
          f"{len(rows)} lines, {sum(r['Qty'] for r in rows)} parts "
          f"({sum(r['Qty'] for r in rows if r['Fitted'] == 'yes')} fitted). ES-only audit: "
          f"**{'PASS' if not errors else 'FAIL'}** ({len(errors)} errors).", ""]
    if errors:
        md += ["Errors:", ""] + [f"- {e}" for e in errors] + [""]
    md += ["Reported (not errors):", ""] + [f"- {n}" for n in notes] + [""]
    md += ["## Scope of the count and the non-ES / unresolved procurement list", "",
           "The count above covers **only the parts placed on the cw_tx schematic** (fitted and DNP). "
           "\"ES-only audit PASS\" means every fitted line has an ES P/N **except the ADF4351 (ECR-002)**; it "
           "does NOT mean the whole project can be bought at ES. Kept visible here (source: the deprecated M1/M2 summary, "
           "`bom/es_stock_check_2026-12-16.md`):", "",
           "| Item | In the count above? | ES status | State |", "|---|---|---|---|"]
    md += [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in NON_ES_ITEMS] + [""]
    md += ["## Board lines", "",
           "| " + " | ".join(COLS[:-1]) + " |", "|" + "---|" * (len(COLS) - 1)]
    for r in rows:
        md.append("| " + " | ".join(str(r[c]).replace("|", "/") for c in COLS[:-1]) + " |")
    return buf.getvalue(), "\n".join(md) + "\n", errors


def legacy_check(rows) -> list[str]:
    """The frozen legacy file must be unchanged, and every MPN it shares with the schematic BOM must carry the same
    ES P/N (digits). Returns error strings."""
    import hashlib
    err = []
    if not LEGACY.exists():
        return [f"{LEGACY.relative_to(ROOT)} missing"]
    raw = LEGACY.read_bytes().replace(b"\r\n", b"\n")    # immune to git autocrlf on checkout
    if hashlib.sha256(raw).hexdigest() != LEGACY_SHA256:
        err.append("deprecated legacy BOM was edited (SHA-256 changed): edit netlist_spec.py instead")
    text = raw.decode("utf-8")
    if not text.startswith("# DEPRECATED"):
        err.append("legacy BOM lost its DEPRECATED header")
    sch = {}
    for r in rows:
        sch.setdefault(r["MPN"], set()).add(re.sub(r"\D", "", str(r["ES P/N"])))
    body = io.StringIO(text.split("\n", 1)[1])
    for r in csv.DictReader(body):
        leg = set(re.findall(r"Prod=(\d{9})", r["ES product page"])) | {
            re.sub(r"\D", "", x) for x in re.findall(r"\d{4}-\d{4}-\d", r["ES product page"] + r["ES status"])}
        for m in (t.strip().split(" ")[0] for t in re.split(r"/|;", r["MPN"]) if t.strip()):
            if m in sch and leg and not (sch[m] & leg):
                err.append(f"legacy row {r['RefDes']} {m}: ES P/N {sorted(leg)} != schematic {sorted(sch[m])}")
    return err


def render_open_items(rows) -> str:
    open_ = [r for r in rows if r["Fitted"] == "yes" and not r["Datasheet"].startswith("READ")]
    md = ["# BOM open items (generated)", "",
          "Generated by `py tools/gen_bom.py` from the schematic catalogue and `research/datasheet_register.csv` "
          "(ECR-023). These are the datasheet-detail fields that were \"TBD\" in the deprecated hand-written BOM: "
          "a fitted line stays OPEN until its datasheet is read and registered. Procurement is not authorised by "
          "this file (no purchase without owner approval).", "",
          f"Fitted lines: {sum(1 for r in rows if r['Fitted'] == 'yes')}; datasheet READ: "
          f"{sum(1 for r in rows if r['Fitted'] == 'yes' and r['Datasheet'].startswith('READ'))}; **OPEN: {len(open_)}**.", "",
          "| Line | Refs | MPN | ES P/N | Datasheet |", "|---|---|---|---|---|"]
    md += [f"| {r['Line']} | {r['Refs']} | {r['MPN']} | {r['ES P/N']} | {r['Datasheet']} |" for r in open_]
    md += ["", "Outside the board count (procurement/decision items):", ""]
    md += [f"- {a}: {c}; {d}" for a, b, c, d in NON_ES_ITEMS]
    return "\n".join(md) + "\n"


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    rows = lines()
    csv_text, md_text, errors = render(rows)
    out_csv, out_md = ROOT / "bom" / "bom_from_schematic.csv", ROOT / "bom" / "bom_from_schematic.md"
    out_main, out_open = ROOT / "bom" / "bom.csv", ROOT / "bom" / "bom_open_items.md"
    open_text = render_open_items(rows)
    files = {out_csv: csv_text, out_main: csv_text, out_md: md_text, out_open: open_text}
    if "--check" in argv:
        stale = [f.name for f, t in files.items() if not f.exists() or f.read_text(encoding="utf-8") != t]
        leg = legacy_check(rows)
        print("stale " + ", ".join(stale) if stale else "current", "; ES-only", "FAIL" if errors else "PASS",
              "; legacy", "FAIL" if leg else "frozen + consistent")
        for e in leg:
            print("ERROR", e)
        return 1 if (stale or errors or leg) else 0
    for f, t in files.items():
        f.write_text(t, encoding="utf-8", newline="\n")
    for e in legacy_check(rows):
        print("ERROR", e)
    print(f"{len(rows)} lines; ES-only {'FAIL' if errors else 'PASS'}")
    for e in errors:
        print("ERROR", e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
