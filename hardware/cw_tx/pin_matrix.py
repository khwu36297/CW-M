"""Pin-to-pin verification matrix (G6) for every active part, connector and diode in the schematic.

Evidence is entered by hand from the datasheets listed in research/datasheets/MANIFEST.md (DS-xx IDs).
The *net* column is read from netlist_spec.py, which the KiCad-exported netlist is proven equal to
(check_netlist.py).  The rule (owner correction 3, 2026-12-16): a row whose pin number or pin function is
not confirmed from the exact manufacturer document of the exact MPN *and* package is BLOCKED.

Usage:  py hardware/cw_tx/pin_matrix.py   -> review/pin_matrix.csv and review/pin_matrix.md
"""
from __future__ import annotations

import csv
import sys
from collections import Counter, OrderedDict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import netlist_spec as spec  # noqa: E402

PASS, COND, BLOCKED = "PASS", "PASS WITH CONDITIONS", "BLOCKED"
# condition categories (owner correction 3)
LAYOUT = "layout-dependent"
MEAS = "measurement-dependent"
BOMTBD = "BOM TBD"
AMBIG = "datasheet ambiguity / value not stated"
DESIGN = "design choice beyond datasheet"
PINOUT = "pinout not confirmed from exact MPN/package document"
PENDING = "self-checked, pending owner visual confirmation"  # owner Message 8: stays BLOCKED until the owner confirms
INSPECT = "owner-confirmed; incoming inspection (TP-IN)"     # owner Message 11 item 2 + Message 12
RK34 = "owner-confirmed; MCU board not decided (RK-34)"      # owner Message 8 item 3 + Message 12
DS16 = "owner-accepted DS-16 (DR-010); TP-IN IN-3 continuity test"  # owner Message 17 Q-B2

# part evidence: ref -> (MPN, package, doc, {pin: (ds_name, required, page, tabfig, status, category, note)})
P = OrderedDict()


def add(refs, mpn, pkg, doc, pins):
    for r in refs:
        P[r] = (mpn, pkg, doc, pins)


T5 = ("7-8", "Table 5")
dec_note = "decoupling required close to pin; value not stated in DS-01 -> 100 nF + 10 pF PROPOSED"
add(["U_PLL1"], "ADF4351BCPZ", "LFCSP-32 CP-32-7", "DS-01 Rev. B", {
    "1": ("CLK", "CMOS input, VINH >= 1.5 V", *T5, PASS, "", "driven by 74LVC245 at 3.3 V (Table 1 p.3: VINH 1.5 V)"),
    "2": ("DATA", "CMOS input", *T5, PASS, "", ""),
    "3": ("LE", "CMOS input", *T5, PASS, "", "pull-downs both sides of translator"),
    "4": ("CE", "low = power-down, CP three-state", *T5, PASS, "", ""),
    "5": ("SW", "connect to loop filter only in fast-lock mode", *T5, COND, AMBIG,
          "fast-lock unused -> no-connect; DS-01 gives no explicit NC rule"),
    "6": ("VP", "= AVDD, decouple at pin", *T5, COND, AMBIG, dec_note),
    "7": ("CPOUT", "to external loop filter; filter output to VTUNE", *T5, PASS, "", "ES-B loop filter"),
    "8": ("CPGND", "ground", *T5, PASS, "", ""),
    "9": ("AGND", "ground", *T5, PASS, "", ""),
    "10": ("AVDD", "3.0-3.6 V, decouple at pin", *T5, COND, AMBIG, dec_note),
    "11": ("AGNDVCO", "VCO ground", *T5, PASS, "", ""),
    "12": ("RFOUTA+", "pull-up to VVCO (50 Ohm or shunt L) + AC coupling", "14, 28", "Fig. 22, Fig. 37", COND, MEAS,
           "49.9 Ohm + 1 nF (Fig. 37 shows 100 pF for GHz); output level at 146.85 MHz to be measured"),
    "13": ("RFOUTA-", "unused complementary output terminated like the used one", "14", "Output Stage text", PASS, "",
           "49.9 Ohm pull-up + 1 nF + 49.9 Ohm to GND"),
    "14": ("RFOUTB+", "aux output; may be powered down if unused", "14", "Output Stage text", COND, DESIGN,
           "aux disabled (R4 DB8 = 0); terminated identically anyway (design choice)"),
    "15": ("RFOUTB-", "aux complementary output", "14", "Output Stage text", COND, DESIGN, "as pin 14"),
    "16": ("VVCO", "3.0-3.6 V, decouple at pin", *T5, COND, AMBIG, dec_note),
    "17": ("VVCO", "3.0-3.6 V, decouple at pin", *T5, COND, AMBIG, dec_note),
    "18": ("AGNDVCO", "VCO ground", *T5, PASS, "", ""),
    "19": ("TEMP", "decouple at pin", *T5, COND, AMBIG, "value not stated -> 100 nF PROPOSED"),
    "20": ("VTUNE", "from loop-filter output", *T5, PASS, "", ""),
    "21": ("AGNDVCO", "VCO ground", *T5, PASS, "", ""),
    "22": ("RSET", "resistor to GND; ICP = 25.5/RSET; range 3.9-10 kOhm", "3, 7", "Table 1, Table 5", PASS, "",
           "5.1 kOhm (part TBD: BOM, not pin)"),
    "23": ("VCOM", "decouple at pin", *T5, COND, AMBIG, "value not stated -> 100 nF PROPOSED"),
    "24": ("VREF", "decouple at pin", *T5, COND, AMBIG, "value not stated -> 100 nF PROPOSED"),
    "25": ("LD", "lock-detect output", *T5, PASS, "", "to SN74LVC1T45 A input"),
    "26": ("PDBRF", "logic low mutes RF outputs", *T5, PASS, "", "10 kOhm pull-up to 3V3_RF (mute pin not used)"),
    "27": ("DGND", "ground", *T5, PASS, "", ""),
    "28": ("DVDD", "= AVDD, decouple at pin", *T5, COND, AMBIG, dec_note),
    "29": ("REFIN", "AC-coupled reference, 0.7 V p-p min, 100 kOhm, 10 pF", "3, 8", "Table 1, Table 5", COND, MEAS,
           "10 nF + 10 kOhm + 10 nF network PROPOSED, NOT electrically verified; measure level"),
    "30": ("MUXOUT", "multiplexer output", *T5, PASS, "", "to SN74LVC1T45 A input"),
    "31": ("SDGND", "ground", *T5, PASS, "", ""),
    "32": ("SDVDD", "= AVDD, decouple at pin", *T5, COND, AMBIG, dec_note),
    "33": ("EP", "must be connected to GND; thermal pad + vias", "8, 28", "Table 5; PCB guidelines", COND, LAYOUT,
           "via grid 1.2 mm, 0.3-0.33 mm (p.28) - layout"),
})
T31 = ("11", "Table 3-1 (MSOP, fixed)")
add(["U_BOOST1"], "MCP1642B-50I/MS", "MSOP-8", "DS-02 DS20005253A", {
    "1": ("EN", "logic high > 75 % VIN enables; < 20 % VIN disables; do not float", *T31, PASS, "",
          "LP3470 open-drain + 10 kOhm to VIN_SYS (p.5 VIH/VIL)"),
    "2": ("NC", "not connected (fixed version)", *T31, PASS, "", ""),
    "3": ("PG", "open-drain power good", *T31, PASS, "", "unused -> NC"),
    "4": ("VOUT", "output", *T31, PASS, "", ""),
    "5": ("SW", "inductor from VIN", *T31, PASS, "", "4.7 uH (part TBD: BOM, not pin)"),
    "6": ("PGND", "power ground, tie to SGND", *T31, PASS, "", "s.3.6 p.11"),
    "7": ("SGND", "signal ground", *T31, PASS, "", ""),
    "8": ("VIN", "input, >= 4.7 uF bypass", *T31, PASS, "", "10 uF + 100 nF"),
})
add(["U_LDO_RF1"], "LDL1117S33R", "SOT-223", "DS-03 DS12022 Rev 7", {
    "1": ("GND", "ground", "3", "Table 1", PASS, "", ""),
    "2": ("VOUT", "output; TAB = VOUT", "3", "Table 1 + note", COND, LAYOUT, "tab copper must be on 3V3_RF, not GND"),
    "3": ("VIN", "input", "3", "Table 1", PASS, "", ""),
})
add(["U_LDO_LOGIC1", "U_LDO_PA1"], "MCP1702T-3302E/MB", "SOT-89-3", "DS-08 DS22008E", {
    "1": ("GND", "ground", "11", "Table 3-1 (SOT-89 column)", PASS, "", ""),
    "2": ("VIN (and tab)", "input", "11", "Table 3-1", COND, LAYOUT, "tab = VIN: tab copper on 5V0"),
    "3": ("VOUT", "output, 1-22 uF", "11", "Table 3-1", PASS, "", "1 uF"),
})
add(["U_UVLO1"], "LP3470M5-3.08/NOPB", "SOT-23-5 (DBV)", "DS-07 SNVS003G", {
    "1": ("SRT", "cap to GND, tRP = 2000 x C1", "3", "Pin Functions", PASS, "", "100 nF -> 200 ms"),
    "2": ("GND", "ground", "3", "Pin Functions", PASS, "", ""),
    "3": ("VCC1", "always connect to VCC (pin 4)", "3", "Pin Functions", PASS, "", ""),
    "4": ("VCC", "supply and threshold monitor", "3", "Pin Functions", PASS, "", "VIN_SYS"),
    "5": ("Reset", "open-drain, active low, pull-up 0.68-68 kOhm", "3, 4, 6", "Pin Functions; 6.5; 7.3.3", PASS, "",
          "10 kOhm to VIN_SYS"),
})
P245 = ("3", "Pin Functions (PW)")
pins245 = {"1": ("DIR", "high = A to B", *P245, PASS, "", "tied to 3V3_LOGIC"),
           "10": ("GND", "ground", *P245, PASS, "", ""), "20": ("VCC", "1.65-3.6 V", *P245, PASS, "", "3V3_LOGIC"),
           "19": ("OE (active low)", "OE pull-up to VCC recommended for Hi-Z at power-up", "3, 9", "Pin Functions; 9.3",
                  COND, DESIGN, "tied to GND: safe because inputs and CE/LE outputs are pulled down and Ioff holds "
                                "outputs off at VCC = 0 (p.9)")}
for i in range(1, 9):
    pins245[str(i + 1)] = (f"A{i}", "A port I/O" if i <= 4 else "unused input: hold at VCC or GND (p.5 note 1)",
                           *P245, PASS, "", "")
    pins245[str(19 - i)] = (f"B{i}", "B port I/O" if i <= 4 else "unused output", *P245, PASS, "", "")
add(["U_LVL1"], "SN74LVC245APWR", "TSSOP-20 (PW)", "DS-09 SCAS218X", pins245)
P1T = ("2", "Table 4-1 (DBV)")
add(["U_LD1", "U_MUX1"], "SN74LVC1T45DBVR", "SOT-23-6 (DBV)", "DS-10 SCES515N", {
    "1": ("VCCA", "1.65-5.5 V", *P1T, PASS, "", "3V3_LOGIC"),
    "2": ("GND", "ground", *P1T, PASS, "", ""),
    "3": ("A", "I/O referenced to VCCA", *P1T, PASS, "", "VIH 2 V at VCCI 3-3.6 V (5.3 pp.4-5)"),
    "4": ("B", "I/O referenced to VCCB", *P1T, PASS, "", "5 V side"),
    "5": ("DIR", "referenced to VCCA; low = B to A", *P1T, PASS, "", "tied to VCCA -> A to B"),
    "6": ("VCCB", "1.65-5.5 V", *P1T, PASS, "", "5V0"),
})
ao = ("1", "SOT23 top/bottom view (named, no numbers); DS-18 PO-00001 ver. N outline")
_ao_note = ("chain datasheet->symbol->footprint->net self-checked (review/pin_evidence/AO3401_chain.png, chain_check.md): "
            "G at pin-1 dot, D single lead = pad 3; no AOS document numbers the pins (DS-11, DS-12, DS-18, DS-19), "
            "so numbering rests on the JEDEC SOT-23 convention; owner confirmed the image (Message 12); condition: TP-IN IN-1 DMM body-diode test (anode D, cathode S) of each lot")
add(["Q_REV1", "Q_REV2", "Q_OV1"], "AO3401", "SOT-23", "DS-11 Rev 6.1 + DS-18 PO-00001 ver. N", {
    "1": ("G", "gate", *ao, COND, INSPECT, _ao_note),
    "2": ("S", "source", *ao, COND, INSPECT, "as pin 1"),
    "3": ("D", "drain", *ao, COND, INSPECT, "as pin 1"),
})
# ECR-016 bench OVP parts (owner Q-C1): pinouts read from the exact-MPN documents on 2026-12-17
tl = ("1", "SOT-23 pin diagram, version A/B (not AR/BR)")
add(["U_OV1"], "MMTL431A", "SOT-23", "DS-34 Diotec MMTL431A Version 2026-08-07", {
    "1": ("R", "reference input (divider)", *tl, PASS, "", "OV_REF; project symbol cw_tx:MMTL431A (KiCad TL431DBZ has K=1/REF=2 and is NOT used)"),
    "2": ("K", "cathode", *tl, PASS, "", "OV_K -> PNP base resistor"),
    "3": ("A", "anode", *tl, PASS, "", "GND"),
})
zd = ("1", "SOT-23 single-diode diagram BZX84Bxx")
add(["D_GREV1", "D_GOV1"], "BZX84B10", "SOT-23", "DS-35 Diotec BZX84B2V4...B47 Version 2025-05-23", {
    "1": ("anode", "anode", *zd, PASS, "", "to the FET gate"),
    "2": ("NC", "not connected", *zd, PASS, "", "no-connect flag"),
    "3": ("cathode", "cathode", *zd, PASS, "", "to the FET source"),
})
pn = ("1", "SOT-23 (TO-236) CASE 318 STYLE 6 pinout")
add(["Q_OVD1"], "MMBT3906LT1G", "SOT-23", "DS-36 onsemi MMBT3906LT1/D Rev. 15", {
    "1": ("BASE", "base", *pn, PASS, "", "OV_B"), "2": ("EMITTER", "emitter", *pn, PASS, "", "VIN_BENCH_P"),
    "3": ("COLLECTOR", "collector", *pn, PASS, "", "QOV_G"),
})
mm = ("1", "SOT-23 CASE 318 STYLE 6 pinout")
add(["Q_SW1", "Q_SW2"], "MMBT2222ALT1G", "SOT-23", "DS-13 Rev. 13", {
    "1": ("BASE", "base", *mm, PASS, "", ""), "2": ("EMITTER", "emitter", *mm, PASS, "", ""),
    "3": ("COLLECTOR", "collector", *mm, PASS, "", ""),
})
add(["Q_PA1"], "2SC3355G-AL3-R", "SOT-323 (AL3)", "DS-04 QW-R201-036.H", {
    "1": ("B", "base", "1", "Ordering table pin assignment", PASS, "", ""),
    "2": ("E", "emitter", "1", "Ordering table pin assignment", PASS, "", ""),
    "3": ("C", "collector", "1", "Ordering table pin assignment", PASS, "", ""),
})
add(["Y_REF1"], "X1G005421030514 (TG2520SMN)", "2.5 x 2.0 mm SMD", "DS-06 ver.2.0", {
    "1": ("N.C. (TCXO)", "keep open or GND; not a ground pin", "1, 13", "Pin information", PASS, "", "no-connect"),
    "2": ("GND", "ground", "1, 13", "Pin information", PASS, "", ""),
    "3": ("OUT", "clipped sine; DC-cut >= 0.01 uF; load 10 kOhm // 10 pF", "1, 3-4, 13", "Pin information; [3]/[5]",
          COND, MEAS, "REFIN network PROPOSED, NOT electrically verified"),
    "4": ("Vcc", "3.3 V +/-5 %, 0.01-0.1 uF bypass", "1, 13", "Pin information", PASS, "", ""),
})
s1 = ("1", "drawing: CIRCUIT view (2 x 4 contacts, no numbers); side views pitch 6.5 / rows 8.2 mm")
add(["S1"], "SS-23-832C", "2P3T vertical slide, THT", "DS-16 (ES-hosted drawing)",
    {str(i): (f"contact {i} (project numbering)", "bridging slider, adjacent contacts", *s1, COND, DS16,
              "contact order read from drawing; pin NUMBERS project-defined; break-before-make not stated; S1-F1 FIXED: project footprint cw_tx:SS-23-832C + test_s1_footprint_switch_positions; owner accepted DS-16 for G6 (DR-010, Message 17 Q-B2); condition: TP-IN IN-3 continuity test (bridging sequence) on the received parts before soldering (review/pin_evidence/SS-23-832C_chain.png)")
     for i in range(1, 9)})
add(["J_ANT1"], "7087-SJ7501", "SMA end-launch PCB", "DS-17 rev D", {
    "1": ("centre contact", "50 Ohm signal", "1", "drawing views", COND, LAYOUT,
          "footprint per drawing 'Recommended P.C.B Layout' (G7)"),
    "2": ("body / ground legs", "ground", "1", "drawing views + recommended layout", COND, LAYOUT, "as pin 1"),
})
NANO = {"1": "D1/TX", "2": "D0/RX", "3": "RESET", "4": "GND", "5": "D2", "6": "D3", "7": "D4", "8": "D5", "9": "D6",
        "10": "D7", "11": "D8", "12": "D9", "13": "D10", "14": "D11", "15": "D12", "16": "D13", "17": "+3V3",
        "18": "AREF", "19": "A0", "20": "A1", "21": "A2", "22": "A3", "23": "A4", "24": "A5", "25": "A6", "26": "A7",
        "27": "+5V", "28": "RESET", "29": "GND", "30": "VIN"}
nano_pins = {}
# Official sources (Message 8): DS-20 Arduino NanoV3.3 schematic (J1/J2, IC3) + DS-21 ATmega328P DS40002061B Fig. 1-1.
# Chain evidence: review/pin_evidence/Nano_chain.png and chain_check.md. All rows conditional on RK-34.
NANO_USED = {"4": "GND", "5": "PD2 in, LD from U_LD1 (5 V side)", "6": "PD3/OC2B out, envelope PWM",
             "7": "PD4 out, KEY_GATE", "8": "PD5 out, KEY_REF", "10": "PD7 out, status LED",
             "11": "PB0 in with pull-up, RF_ARM", "12": "PB1 out, CE", "13": "PB2 out (SS must be output), LE",
             "14": "PB3/MOSI out, DATA", "16": "PB5/SCK out, CLK", "19": "PC0 digital in, MUXOUT from U_MUX1",
             "27": "+5V supply input (board 5V0 -> NANO_5V; NANO-N1)", "29": "GND"}
NANO_NC = {"1": "D1/TX: USART unused; FT232RL drives it via 1k (DS-20); needed for upload only",
           "2": "D0/RX: as D1", "3": "RESET: on-board pull-up and button (DS-20); not used by the design",
           "28": "RESET: as pin 3", "9": "D6/PD6 spare; internal pull-up (NANO-F1, ECR-010)",
           "15": "D12/PB4/MISO: ADF4351 has no readback; SPI master input with internal pull-up (ECR-010)",
           "17": "3V3 (FT232RL 3V3OUT): not used as a supply", "18": "AREF: ADC unused; C1 100 nF on board",
           "20": "A1/PC1 spare; internal pull-up (ECR-010)", "21": "A2/PC2 spare; internal pull-up (ECR-010)", "22": "A3/PC3 spare; internal pull-up (ECR-010)",
           "23": "A4/PC4 spare; internal pull-up (ECR-010)", "24": "A5/PC5 spare; internal pull-up (ECR-010)",
           "25": "A6: ADC-only, no digital buffer", "26": "A7: ADC-only, no digital buffer",
           "30": "VIN: board powers the Nano at +5V (pin 27), LM1117 input left open (NANO-N1)"}
for k, nm in NANO.items():
    note = (NANO_USED.get(k) or "intentional NC: " + NANO_NC[k]) + \
        "; owner confirmed the image (Message 12); condition: RK-34 (board actually bought)"
    nano_pins[k] = (nm, "used" if k in NANO_USED else "unused (NC)", "DS-20 sheet 1; DS-21 p.12",
                    "J1/J2 + IC3; Fig. 1-1", COND, RK34, note)
add(["A_MCU1"], "Arduino Nano A000005 (ES B0003 clone OPEN, RK-34)", "2 x 15 header, 15.24 mm row", "DS-20 NanoV3.3 + DS-21 DS40002061B", nano_pins)
_d_note = ("chain self-checked for all 8 (review/pin_evidence/1N4148W_chain.png, chain_check.md): DS-05 p.1 band = "
           "cathode; symbol pin 1 = K; D_SOD-123F (not generic SOD-123) pad 1 carries the cathode mark; DS-05 p.2 "
           "outline fits the pads; owner confirmed the image (Message 12); conditions: TP-IN IN-2 DMM test (band = cathode) of each lot; IPC-7351 land pattern at G7")
diode = {"1": ("K (cathode)", "cathode", "1-2", "p.1 3D view + symbol; p.2 Dimensions", COND, INSPECT, _d_note),
         "2": ("A (anode)", "anode", "1-2", "p.1 3D view + symbol; p.2 Dimensions", COND, INSPECT, "as pin 1")}
add(["D_SW1", "D_SW2", "D_SW3", "D_SW4", "D_SW5", "D_SH1", "D_SH2", "D_KG1"], "1N4148W", "SOD-123F",
    "DS-05 v2026-06-12", diode)

COLUMNS = ["refdes", "MPN", "package", "pin", "datasheet pin name", "net", "required connection", "doc ID+rev",
           "page", "table/figure", "status", "category", "note"]


def rows():
    pinnet = {}
    for net, nodes in spec.NETS.items():
        for n in nodes:
            r, p = n.split(".")
            pinnet[(r, p)] = net
    nc = set(spec.NO_CONNECT)
    out = []
    for ref, (mpn, pkg, doc, pins) in P.items():
        assert ref in spec.PARTS, ref
        for pin in sorted(pins, key=lambda x: (len(x), x)):
            ds, req, page, tf, st, cat, note = pins[pin]
            net = pinnet.get((ref, pin), "no-connect" if f"{ref}.{pin}" in nc else "?")
            assert net != "?", (ref, pin)
            out.append([ref, mpn, pkg, pin, ds, net, req, doc, page, tf, st, cat, note])
    return out


def main():
    rs = rows()
    rev = HERE / "review"
    rev.mkdir(exist_ok=True)
    with open(rev / "pin_matrix.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        w.writerows(rs)
    cnt = Counter(r[10] for r in rs)
    cat = Counter((r[10], r[11]) for r in rs if r[10] != PASS)
    lines = [f"Totals: {cnt[PASS]} PASS, {cnt[COND]} PASS WITH CONDITIONS, {cnt[BLOCKED]} BLOCKED ({len(rs)} rows)", "",
             "| Status | Category | Rows |", "|---|---|---|"]
    for (st, c), n in sorted(cat.items()):
        lines.append(f"| {st} | {c} | {n} |")
    lines += ["", "| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    for r in rs:
        lines.append("| " + " | ".join(str(x).replace("|", "/") for x in r) + " |")
    (rev / "pin_matrix.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    # Per-IC summary (owner review: IC | MPN | package | rows BLOCKED | reason | exact document needed)
    per = OrderedDict()
    for r in rs:
        k = (r[0].rstrip("0123456789"), r[1], r[2])
        e = per.setdefault(k, {"refs": set(), "n": Counter(), "why": Counter(), "doc": r[7]})
        e["refs"].add(r[0]); e["n"][r[10]] += 1
        if r[10] != PASS:
            e["why"][f"{r[11]}: {r[12][:90]}"] += 1
    s = ["| Part (refs) | MPN | Package | PASS | COND | BLOCKED | Reasons (category: note) | Document used |", "|---|---|---|---|---|---|---|---|"]
    for (base, mpn, pkg), e in per.items():
        why = "<br>".join(f"{n}× {w}" for w, n in e["why"].most_common()) or "—"
        s.append(f"| {base} ({', '.join(sorted(e['refs']))}) | {mpn} | {pkg} | {e['n'][PASS]} | {e['n'][COND]} | "
                 f"{e['n'][BLOCKED]} | {why.replace('|', '/')} | {e['doc']} |")
    (rev / "pin_matrix_summary.md").write_text("\n".join(s) + "\n", encoding="utf-8")
    print(lines[0])
    for line in lines[4:4 + len(cat)]:
        print(line)
    return rs


if __name__ == "__main__":
    main()
