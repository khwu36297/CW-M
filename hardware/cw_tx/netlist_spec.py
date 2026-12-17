"""Connectivity specification for the cw_tx KiCad schematic (single source of truth).

Every component (ref, library symbol, value, footprint, procurement fields) and every
net (name -> list of "REF.pin") is defined here.  ``gen_schematic.py`` draws the
schematic from this data and ``check_netlist.py`` proves that the netlist exported by
KiCad equals it.

Status vocabulary used in the ``Status`` field:
  PROPOSED  value/part from a project report or BOM row; not frozen (G6 open)
  TBD       part number or value still open (ES check, datasheet or select-on-test)

Net naming: ICD names for the Nano-side control signals (SPI_CLK, SPI_DATA, LE, CE,
ENV_PWM, KEY_GATE, KEY_REF, RF_ARM); the translated 3.3 V copies carry a ``_3V3``
suffix; LD and MUXOUT are the ADF4351-side (3.3 V) names and their buffered 5 V copies
carry ``_5V``.  RF1..RF5 are the ICD RF interfaces; RF4P is the PA output / LPF input.
"""
from __future__ import annotations

import json
from collections import OrderedDict

SHEETS = OrderedDict([
    ("power", "Power: input protection, source selector, UVLO, 5 V boost, LDOs"),
    ("mcu_interface", "Arduino Nano, level translation, safe-state pull-downs"),
    ("pll", "ADF4351 synthesizer, TCXO reference, loop filter, RF output"),
    ("rf_chain", "BPF -> pi pad -> double-pi switch + driver -> PA -> LPF -> J_ANT"),
])

# ---------------------------------------------------------------------------
# Part catalogue: key -> procurement data (MPN / ES P/N). SINGLE SOURCE of the BOM (ECR-023): tools/gen_bom.py
# generates bom/bom.csv from it; the old hand-written list is bom/legacy/bom_manual_M2_DEPRECATED.csv
# ---------------------------------------------------------------------------
R0603 = "Resistor_SMD:R_0603_1608Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
C1206 = "Capacitor_SMD:C_1206_3216Metric"
C1210 = "Capacitor_SMD:C_1210_3225Metric"
L0603 = "Inductor_SMD:L_0603_1608Metric"
L0805 = "Inductor_SMD:L_0805_2012Metric"
TP_FP = "TestPoint:TestPoint_Pad_D1.5mm"

ES_CHECK = "TBD (ES check)"

CAT = {
    # resistors ------------------------------------------------------------
    "R10": dict(value="10", fp=R0603, mfr="Royalohm", mpn="0603WAF100JT5E", es="0150-2826-7"),
    "R12": dict(value="12", fp=R0603, mfr="Royalohm", mpn="0603WAF120JT5E", es="0150-3869-6"),
    "R22": dict(value="22", fp=R0603, mfr="Royalohm", mpn="0603WAF220JT5E", es="0150-3053-6"),
    "R49R9": dict(value="49.9", fp=R0603, mfr="Royalohm", mpn="0603WAF499JT5E", es="0150-4273-8"),

    "R150": dict(value="150", fp=R0603, mfr="Royalohm", mpn="0603WAF1500T5E", es="0150-3209-4"),
    "R330": dict(value="330", fp=R0603, mfr="Royalohm", mpn="0603WAF3300T5E", es="0150-2825-4"),
    "R680": dict(value="680", fp=R0603, mfr="Royalohm", mpn="0603WAF6800T5E", es="0150-3281-2"),
    "R1k": dict(value="1k", fp=R0603, mfr="Royalohm", mpn="0603WAF1001T5E", es="0150-2454-3"),
    "R1k2": dict(value="1.2k", fp=R0603, mfr="Royalohm", mpn="0603WAF1201T5E", es="0150-3845-2"),
    "R2k2": dict(value="2.2k", fp=R0603, mfr="Royalohm", mpn="0603WAF2201T5E", es="0150-2233-2"),
    "R4k7": dict(value="4.7k", fp=R0603, mfr="Royalohm", mpn="0603WAF4701T5E", es="0150-3222-1"),
    "R100k": dict(value="100k", fp=R0603, mfr="Royalohm", mpn="0603WAF1003T5E", es="0150-3056-5",
                  note="ES lookup 2026-12-17: 25,278 pcs"),
    "R220k": dict(value="220k", fp=R0603, mfr="Royalohm", mpn="0603WAF2203T5E", es="0150-3851-7",
                  note="ES lookup 2026-12-17: 1,652 pcs"),
    "R10k": dict(value="10k", fp=R0603, mfr="Royalohm", mpn="0603WAF1002T5E", es="0150-2276-7",
                 note="ES lookup 2026-12-16 (bom/es_lookup_2026-12-16.json): 143,590 pcs"),
    "R232": dict(value="232", fp=R0603, mfr="ROHM", mpn="MCR03EZPFX2320", es="0176-1835-9"),
    "R1k62": dict(value="1.62k", fp=R0603, mfr="ROHM", mpn="MCR03EZPFX1621", es="0176-1829-4"),
    "RSET": dict(value="5.1k", fp=R0603, mfr="Royalohm", mpn="0603WAF5101T5E", es="0150-3071-8",
                 note="RSET 5.1 kOhm 1 % (design_parameters rset_ohm); ES lookup 2026-12-16 (bom/es_lookup_2026-12-16.json): 41,506 pcs"),
    "RDAMP": dict(value="0.15", fp="Resistor_SMD:R_0805_2012Metric", mfr="Susumu", mpn="KRL2012E-C-R150-F-T5",
                  es="0842-0054-7",
                  note="damping resistor of the 47 uF branch; RK-30 corners PASS with 0.15 ohm (R_opt 0.114-0.263 ohm, "
                       "simulation/power/run_rk30_damping.py); ES stock only 40 pcs (2026-12-16) -> ES ALTERNATE: "
                       "2 x ROHM LTR18EZPFLR300 (0.30 ohm 1 % 1 W 1206, ES 0176-0655-2, 5,502 pcs 2026-12-17) in "
                       "parallel = 0.15 ohm 2 W (layout LR-03)"),
    "RPAD_SH": dict(value="220", fp=R0603, mfr="Royalohm", mpn="0603WAF2200T5E", es="0150-2399-9",
                    note="pi pad shunt, select-on-test; 251 Ohm theoretical not at ES; 220/20/220 = 3.69 dB, "
                         "S11 -32 dB (CALCULATED); ES lookup 2026-12-16 (bom/es_lookup_2026-12-16.json)"),
    "RPAD_SE": dict(value="20", fp=R0603, mfr="Royalohm", mpn="0603WAF200JT5E", es="0150-3981-1",
                    note="pi pad series, select-on-test (20.7 Ohm theoretical; 22 Ohm 0603WAF220JT5E also at ES); "
                         "ES lookup 2026-12-16 (bom/es_lookup_2026-12-16.json)"),
    # capacitors -----------------------------------------------------------
    "C6p8": dict(value="6.8p", fp=C0603, mfr="Yageo", mpn="CC0603CRNPO0BN6R8", es="0151-0840-3"),
    "C10p": dict(value="10p", fp=C0603, mfr="Samsung", mpn="CL10C100JB8NNNC", es="0082-0168-1",
                 note="10 pF C0G 0603 HF decoupling; ES lookup 2026-12-16 (bom/es_lookup_2026-12-16.json): 19,601 pcs"),
    "C9p0": dict(value="9p", fp=C0603, mfr="Yageo", mpn="CC0603CRNPO9BN9R0", es="0151-0855-6",
                 note="9.0 pF +-0.25 pF C0G 0603; ECR-012 LPF tank; ES lookup 2026-12-16: 6,407 pcs"),
    "C18p": dict(value="18p", fp=C0603, mfr="KEMET", mpn="C0603C180J5GACTU", es="0306-0077-8"),
    "C22p": dict(value="22p", fp=C0603, mfr="Samsung", mpn="CL10C220JB8NNNC", es="0082-0200-6"),
    "C27p": dict(value="27p", fp=C0603, mfr="Walsin", mpn="0603N270J500CT", es="0328-0173-7",
                 note="27 pF +-5 % NP0 0603; ECR-012 LPF end caps; ES lookup 2026-12-16: 12,814 pcs"),
    "C33p": dict(value="33p", fp=C0603, mfr="Walsin", mpn="0603N330J500CT", es="0328-0211-9"),
    "C100p": dict(value="100p", fp=C0603, mfr="Walsin", mpn="0603N101J500CT", es="0328-0164-6"),
    "C680p": dict(value="680p", fp=C1206, mfr="Murata", mpn="GRM31B5C2J681JW01L", es="0160-0373-9"),
    "C1n": dict(value="1n", fp=C0805, mfr="Walsin", mpn="0805N102J500CT", es="0328-0182-8"),
    "C2n2": dict(value="2.2n", fp=C0805, mfr="Walsin", mpn="0805N222J500CT", es="0328-0180-4"),
    "C10n": dict(value="10n", fp=C0603, mfr="Samsung", mpn="CL10B103KB8NNNC", es="0082-0223-8"),
    "C47n": dict(value="47n", fp=C1206, mfr="Murata", mpn="GRM31M5C1H473JA01L", es="0160-1359-1"),
    "C100n": dict(value="100n", fp=C0603, mfr="Walsin", mpn="0603B104K500CT", es="0328-0024-9"),
    "C100nPEN": dict(value="100n PEN", fp=C1210, mfr="KEMET", mpn="LDEDB3100JA0N00", es="0306-0198-7"),
    "C330n": dict(value="330n", fp=C0805, mfr="Walsin", mpn="0805B334K500CT", es="0328-0205-4"),
    "C470n": dict(value="470n", fp=C0805, mfr="Walsin", mpn="0805B474K500CT", es="0328-0144-2"),
    "C1u": dict(value="1u", fp=C0805, mfr="Samsung", mpn="CL21B105KBFNNNE", es="0082-0165-2"),
    "C10u": dict(value="10u", fp=C0805, mfr="Murata", mpn="GRM21BR61C106KE15L", es="0160-0260-1",
                 note="10 uF 16 V X5R 0805; ES lookup 2026-12-16 (bom/es_lookup_2026-12-16.json): 1,160 pcs (CL21A106KAYNNNE 0 stock); DC-bias derating at 5 V "
                      "to include in the power re-run"),
    "C22u": dict(value="22u", fp="Capacitor_SMD:C_1206_3216Metric", mfr="TBD", mpn="TBD", es=ES_CHECK,
                 status="TBD", note="boost output capacitor (power_rail_simulation model 22 uF)"),
    "C47u": dict(value="47u", fp="Capacitor_SMD:C_1210_3225Metric", mfr="Murata", mpn="GRM32ER61C476ME15L",
                 es="0160-0237-1",
                 note="damping-branch capacitor 47 uF 16 V X5R 1210 (datasheet_notes_batch2.md 6a); DC bias at "
                      "5 V -41.8 % -> 27.4 uF (Murata SimSurfing, research/murata_dc_bias_simsurfing_notes.md; RK-30)"),
    "C_SRT": dict(value="100n", fp=C0603, mfr="Walsin", mpn="0603B104K500CT", es="0328-0024-9",
                  note="LP3470 SRT: tRP = 2000 x C1 = 200 ms with 100 nF (SNVS003G p.3 / 7.3.1)"),
    # inductors / beads ----------------------------------------------------
    "L33n": dict(value="33n", fp=L0603, mfr="Murata", mpn="LQW18AN33NJ10D", es="0160-1065-3"),
    "L56n": dict(value="56n", fp=L0603, mfr="Murata", mpn="LQW18AN56NG00D", es="0160-1354-1"),
    "L560n": dict(value="560n", fp=L0805, mfr="Murata", mpn="LQW2BASR56J00L", es="0160-0958-7"),
    "L_BOOST": dict(value="4.7u", fp="cw_tx:L_Murata_LQH44PN_4.0x4.0mm", mfr="Murata", mpn="LQH44PN4R7MPRL",
                    es="0160-1109-7",
                    note="boost inductor 4.7 uH +/-20 %: 2050 mA (inductance change) / 1900 mA (temperature rise), "
                         "DCR 0.065 Ohm (Murata JELF243A_0190B-01 p.1 3.) >= 1.8 A requirement; ES lookup 2026-12-16 (bom/es_lookup_2026-12-16.json): 6,131 pcs"),
    "FB": dict(value="BLM18PG121SN1D", fp="Inductor_SMD:L_0603_1608Metric", mfr="Murata",
               mpn="BLM18PG121SN1D", es="0160-1244-3",
               note="bead used in power_rail_simulation model; ES lookup 2026-12-16 (bom/es_lookup_2026-12-16.json): 24,000 pcs"),
}

# ---------------------------------------------------------------------------
# Component and net builders
# ---------------------------------------------------------------------------
PARTS: "OrderedDict[str, dict]" = OrderedDict()
NETS: "OrderedDict[str, list]" = OrderedDict()
NO_CONNECT: list = []


def _add_node(net: str, node: str) -> None:
    NETS.setdefault(net, [])
    if node in NETS[net]:
        raise ValueError(f"duplicate node {node} on {net}")
    NETS[net].append(node)


def part(ref, sheet, lib_id, value, footprint, mfr="TBD", mpn="TBD", es="TBD", status="PROPOSED",
         note="", in_bom=True, pins=None, nc=(), dnp=False):
    """Add a component; ``pins`` maps pin number -> net name. ``dnp``: placed, not fitted."""
    if ref in PARTS:
        raise ValueError(f"duplicate ref {ref}")
    assert sheet in SHEETS, sheet
    PARTS[ref] = OrderedDict(ref=ref, sheet=sheet, lib_id=lib_id, value=value, footprint=footprint,
                             Manufacturer=mfr, MPN=mpn, ES_PN=es, Status=status, Note=note,
                             in_bom=in_bom, dnp=dnp)
    for pin, net in (pins or {}).items():
        _add_node(net, f"{ref}.{pin}")
    for pin in nc:
        NO_CONNECT.append(f"{ref}.{pin}")


def two(ref, sheet, kind, cat, n1, n2, note="", lib=None):
    """Two-terminal passive from the catalogue: pin 1 -> n1, pin 2 -> n2."""
    c = CAT[cat]
    lib_id = lib or {"R": "Device:R", "C": "Device:C", "L": "Device:L", "FB": "Device:FerriteBead"}[kind]
    notes = "; ".join(x for x in (c.get("note", ""), note) if x)
    part(ref, sheet, lib_id, c["value"], c["fp"], c["mfr"], c["mpn"], c["es"], c.get("status", "PROPOSED"),
         notes, pins={"1": n1, "2": n2})


def tp(ref, sheet, net, note=""):
    part(ref, sheet, "Connector:TestPoint", net, TP_FP, mfr="-", mpn="PCB test pad (no part)", es="-",
         status="PROPOSED", note=note, in_bom=False, pins={"1": net})


def decouple(prefix, sheet, net, n=1, caps=("C100n", "C10p"), note=""):
    """Local decoupling: one set of ``caps`` from ``net`` to GND per supply pin."""
    i = 0
    for k in range(n):
        for c in caps:
            i += 1
            two(f"{prefix}{i}", sheet, "C", c, net, "GND", note)


# ===========================================================================
# Sheet: power
# ===========================================================================
S = "power"
part("J_BENCH", S, "Connector_Generic:Conn_01x02", "BENCH 3.7V (<=5.5V)",
     "cw_tx:TerminalBlock_Dinkle_ED350V-02P_1x02_P3.50mm", mfr="DINKLE", mpn="ED350V-02P", es="0005-0104-2",
     note="bench input screw terminal 3.5 mm (DINKLE ED350V drawing, ES-hosted); pad 1 = +. Keyed JST XH not "
          "available at ES (B2B-XH-A 1 pc, S2B-XH-A 0 pc); not keyed, reverse polarity handled by Q_REV1; "
          "ES lookup 2026-12-16 (bom/es_lookup_2026-12-16.json): 7,035 pcs",
     pins={"1": "VIN_BENCH", "2": "GND"})
part("BH1", S, "Device:Battery_Cell", "PROTECTED 18650 required", "Battery:BatteryHolder_Keystone_1042_1x18650",
     mfr="ANDU", mpn="AD18650 (holder)", es="1749-0002-1", status="TBD",
     note="Holder AD18650 (footprint placeholder: Keystone 1042 pattern). Cell input expects a PROTECTED 18650 "
          "(or a verified 1-cell protection IC): BLOCKED pending sourcing (owner ruling 2026-12-16; ES NCR18650GA "
          "is unprotected). UVLO + PTC + fuse + reverse FET are additional system protection only",
     pins={"1": "VBAT", "2": "GND"})
part("F1", S, "Device:Fuse", "1A fast", "Fuse:Fuseholder_Clip-5x20mm_Littelfuse_100_Inline_P20.50x4.60mm_D1.30mm_Horizontal",
     mfr="TBD", mpn="TBD (1 A fast fuse + holder)", es=ES_CHECK, status="TBD",
     note="cell short-circuit fuse at the cell (power_tree_trade_study 6.4)", pins={"1": "VBAT", "2": "VBAT_F"})
part("F2", S, "Device:Polyfuse", "RXEF075 0.75A", "Fuse:Fuse_Bourns_MF-RHT750", mfr="Littelfuse",
     mpn="RXEF075", es="0214-0097-1", status="PROPOSED",
     note="0.75 A hold PTC; footprint placeholder (radial 5.1 mm pitch class) to confirm", pins={"1": "VBAT_F", "2": "VBAT_P"})
# Reverse-polarity P-FETs: drain toward the source, source toward the load, gate to GND via 10k
part("Q_REV1", S, "Transistor_FET:AO3401A", "AO3401", "Package_TO_SOT_SMD:SOT-23", mfr="AOS", mpn="AO3401",
     es="1554-0006-1", note="bench reverse-polarity FET", pins={"1": "QREV1_G", "3": "VIN_BENCH", "2": "VIN_BENCH_P"})
two("R_QREV1", S, "R", "R10k", "QREV1_G", "GND", "AO3401 gate pull-down")
# ECR-016 (owner Q-C1, Option B): bench overvoltage cut-off. Protected range -12 V ... +12 V (run_bench_ovp.py).
ZD = dict(mfr="Diotec", mpn="BZX84B10", es="1998-0157-5", status="PROPOSED")
part("D_GREV1", S, "Diode:BZX84Cxx", "BZX84B10", "Package_TO_SOT_SMD:SOT-23", **ZD,
     note="Q_REV1 |Vgs| clamp 9.8-10.2 V (DS-11 Vgs max 12 V); Diotec BZX84B2V4 series Version 2025-05-23: "
          "1 = anode, 2 = NC, 3 = cathode; ES lookup 2026-12-17: 2,765 pcs",
     pins={"1": "QREV1_G", "3": "VIN_BENCH_P"}, nc=("2",))
part("Q_OV1", S, "Transistor_FET:AO3401A", "AO3401", "Package_TO_SOT_SMD:SOT-23", mfr="AOS", mpn="AO3401",
     es="1554-0006-1", note="bench overvoltage cut-off P-FET (ECR-016): off above 4.95-5.25 V (sim trip 5.07 V)",
     pins={"1": "QOV_G", "2": "VIN_BENCH_P", "3": "VIN_BENCH_OV"})
two("R_GOV1", S, "R", "R100k", "QOV_G", "GND", "cut-off FET turn-on pull-down (soft start ~2-4 ms with C_GOV1)")
two("C_GOV1", S, "C", "C100n", "QOV_G", "VIN_BENCH_P", "holds Q_OV1 off at hot-plug until the detector decides")
part("D_GOV1", S, "Diode:BZX84Cxx", "BZX84B10", "Package_TO_SOT_SMD:SOT-23", **ZD,
     note="Q_OV1 |Vgs| clamp 9.8-10.2 V; 1 = anode, 3 = cathode", pins={"1": "QOV_G", "3": "VIN_BENCH_P"}, nc=("2",))
two("R_OVT1", S, "R", "R10k", "VIN_BENCH_P", "OV_REF", "OVP divider top (trip = 2.495 V x (1 + 10k / (10k || 220k)))")
two("R_OVB1", S, "R", "R10k", "OV_REF", "GND", "OVP divider bottom")
two("R_OVH1", S, "R", "R220k", "QOV_G", "OV_REF", "OVP hysteresis (trip 5.07 V / release 4.79 V simulated)")
part("U_OV1", S, "cw_tx:MMTL431A", "MMTL431A", "Package_TO_SOT_SMD:SOT-23", mfr="Diotec", mpn="MMTL431A",
     es="1998-0162-8", status="PROPOSED",
     note="2.495 V +-0.5 % shunt reference as comparator; Diotec Version 2026-08-07 p.1 pinning R(1) K(2) A(3) "
          "(differs from TI DBZ); ES lookup 2026-12-17: 8,415 pcs",
     pins={"1": "OV_REF", "2": "OV_K", "3": "GND"})
two("R_OVK1", S, "R", "R2k2", "OV_K", "OV_B", "PNP base drive from the TL431 cathode")
two("R_OVBE1", S, "R", "R1k", "VIN_BENCH_P", "OV_B", "PNP base-emitter: keeps Q_OVD1 off with the TL431 sub-threshold current")
part("Q_OVD1", S, "Transistor_BJT:MMBT3906", "MMBT3906", "Package_TO_SOT_SMD:SOT-23", mfr="onsemi",
     mpn="MMBT3906LT1G", es="0235-0223-4", status="PROPOSED",
     note="pulls Q_OV1 gate to source above the trip voltage; MMBT3906LT1/D Rev. 15 p.1: 1 = B, 2 = E, 3 = C; "
          "ES lookup 2026-12-17: 28,693 pcs",
     pins={"1": "OV_B", "2": "VIN_BENCH_P", "3": "QOV_G"})
part("Q_REV2", S, "Transistor_FET:AO3401A", "AO3401", "Package_TO_SOT_SMD:SOT-23", mfr="AOS", mpn="AO3401",
     es="1554-0006-1", note="battery reverse-polarity FET", pins={"1": "QREV2_G", "3": "VBAT_P", "2": "VBAT_PROT"})
two("R_QREV2", S, "R", "R10k", "QREV2_G", "GND", "AO3401 gate pull-down")
# SS-23-832C (JIALONG, ES 0047-0004-3): 2P3T vertical slide, 2 rows x 4 contacts, the slider bridges adjacent
# contacts (ES drawing "CIRCUIT"). Position 1 bridges 1-2, 2 bridges 2-3 (OFF), 3 bridges 3-4. BENCH (1) and BATT (4)
# are never bridged together. Both poles in parallel. Pin numbers are project-defined (drawing gives none).
part("S1", S, "cw_tx:SS-23-832C", "BENCH/OFF/BATT", "cw_tx:SS-23-832C",
     mfr="JIALONG", mpn="SS-23-832C", es="0047-0004-3", status="PROPOSED",
     note="2P3T slide 3 A; poles paralleled; contact order per ES drawing SS-23-832C.PDF (circuit view). "
          "Footprint cw_tx:SS-23-832C from DS-16 (pitch 6.5 mm, rows 8.2 mm, pads 1-4 one row, 5-8 the other; S1-F1 fixed); "
          "verify the bridging sequence with a continuity check before fitting",
     pins={"1": "VIN_BENCH_OV", "2": "VIN_SYS", "3": "VIN_SYS", "4": "VBAT_PROT",
           "5": "VIN_BENCH_OV", "6": "VIN_SYS", "7": "VIN_SYS", "8": "VBAT_PROT"})
# UVLO supervisor -> boost EN
part("U_UVLO", S, "cw_tx:LP3470M5-3.08", "LP3470M5-3.08", "Package_TO_SOT_SMD:SOT-23-5", mfr="TI",
     mpn="LP3470M5-3.08/NOPB", es="0086-0806-6", status="PROPOSED",
     note="UVLO 3.08 V +/-1 %, hysteresis 35 mV typ; open-drain active-low Reset -> boost EN; senses VIN_SYS. "
          "Pinout SNVS003G p.3 Pin Functions: 1 SRT, 2 GND, 3 VCC1 (tie to VCC), 4 VCC, 5 Reset",
     pins={"4": "VIN_SYS", "3": "VIN_SYS", "2": "GND", "5": "BOOST_EN", "1": "UVLO_SRT"})
two("C_SRT", S, "C", "C_SRT", "UVLO_SRT", "GND")
two("R_EN", S, "R", "R10k", "VIN_SYS", "BOOST_EN",
    "open-drain pull-up for boost EN; LP3470 requires 0.68-68 kOhm (SNVS003G 6.5 / 7.3.3); was 100k")
decouple("C_UV", S, "VIN_SYS", 1, ("C100n",), "LP3470 VCC bypass")
# Boost
part("U_BOOST", S, "cw_tx:MCP1642B-50", "MCP1642B-50", "Package_SO:MSOP-8_3x3mm_P0.65mm", mfr="Microchip",
     mpn="MCP1642B-50I/MS", es="0035-1846-2", status="PROPOSED",
     note="5 V boost 1 MHz, PWM pulse-skipping; pinout DS20005253A Table 3-1 (fixed -50: 1 EN, 2 NC, 3 PG, "
          "4 VOUT, 5 SW, 6 PGND, 7 SGND, 8 VIN); PG unused (NC); EN VIH >= 75 % VIN",
     pins={"8": "VIN_SYS", "1": "BOOST_EN", "5": "BOOST_SW", "6": "GND", "7": "GND", "4": "5V0"},
     nc=("2", "3"))
two("L_BOOST", S, "L", "L_BOOST", "VIN_SYS", "BOOST_SW")
two("C_BIN1", S, "C", "C10u", "VIN_SYS", "GND", "boost input")
two("C_BIN2", S, "C", "C100n", "VIN_SYS", "GND", "boost input HF")
two("C_BOUT1", S, "C", "C10u", "5V0", "GND", "boost output (DS20005253A 5.5: 2 x 10 uF recommended)")
two("C_BOUT3", S, "C", "C10u", "5V0", "GND", "boost output (DS20005253A 5.5: 2 x 10 uF recommended)")
two("C_BOUT2", S, "C", "C100n", "5V0", "GND", "boost output HF")
# RF LDO with bead + damping branch
two("FB1", S, "FB", "FB", "5V0", "5V0_RFLDO", "5V0 -> LDO_RF input filter")
two("C_RFI1", S, "C", "C10u", "5V0_RFLDO", "GND", "LDO_RF input ceramic (low ESR, keep)")
two("C_RFI2", S, "C", "C100n", "5V0_RFLDO", "GND", "LDO_RF input HF")
two("C_DAMP", S, "C", "C47u", "5V0_RFLDO", "DAMP_MID", "damping branch 47 uF + 0.15 Ohm (RK-30 PASS)")
two("R_DAMP", S, "R", "RDAMP", "DAMP_MID", "GND", "damping branch")
part("U_LDO_RF", S, "Regulator_Linear:LD1117S33TR_SOT223", "LDL1117S33R", "Package_TO_SOT_SMD:SOT-223-3_TabPin2",
     mfr="ST", mpn="LDL1117S33R", es="0083-0735-1", status="PROPOSED",
     note="RF LDO 3V3_RF (ADF4351 + TCXO only); LD1117 SOT-223 symbol used, pinout to verify vs LDL1117",
     pins={"3": "5V0_RFLDO", "2": "3V3_RF", "1": "GND"})
two("C_RFO1", S, "C", "C10u", "3V3_RF", "GND", "LDO_RF output")
two("C_RFO2", S, "C", "C100n", "3V3_RF", "GND", "LDO_RF output HF")
# Logic LDO
part("U_LDO_LOGIC", S, "Regulator_Linear:MCP1700x-330xxMB", "MCP1702-3.3", "Package_TO_SOT_SMD:SOT-89-3",
     mfr="Microchip", mpn="MCP1702T-3302E/MB", es="0035-0826-5", status="PROPOSED",
     note="3V3_LOGIC; MCP1700 SOT-89 symbol (MCP1702 pin-compatible, to verify)",
     pins={"2": "5V0", "3": "3V3_LOGIC", "1": "GND"})
two("C_LGI", S, "C", "C1u", "5V0", "GND", "LDO_LOGIC input")
two("C_LGO", S, "C", "C1u", "3V3_LOGIC", "GND", "LDO_LOGIC output")
# PA LDO (choice: MCP1702-3.3)
part("U_LDO_PA", S, "Regulator_Linear:MCP1700x-330xxMB", "MCP1702-3.3", "Package_TO_SOT_SMD:SOT-89-3",
     mfr="Microchip", mpn="MCP1702T-3302E/MB", es="0035-0826-5", status="PROPOSED",
     note="3V3_PA (PA ~35 mA, 250 mA part); MCP1702 chosen over a second LDL1117 (lower Iq, BOM reuse)",
     pins={"2": "5V0", "3": "3V3_PA", "1": "GND"})
two("C_PAI", S, "C", "C1u", "5V0", "GND", "LDO_PA input")
two("C_PAO", S, "C", "C1u", "3V3_PA", "GND", "LDO_PA output")
for net in ("VBAT", "VIN_BENCH", "VIN_SYS", "BOOST_EN", "5V0", "3V3_RF", "3V3_LOGIC", "3V3_PA"):
    tp(f"TP_{net}", S, net)
tp("TP_GND1", S, "GND")
tp("TP_GND2", S, "GND")

# DR-005 (owner, 2026-12-16): Configuration A (bench supply only) adopted PROVISIONALLY for G6.
# The battery path stays drawn; its parts are DNP. Battery operation BLOCKED by RK-20 / G6-B1 / G6-B2.
DR005_DNP = ("BH1", "F1", "F2", "Q_REV2", "R_QREV2")
for _r in DR005_DNP:
    PARTS[_r]["dnp"] = True

# ===========================================================================
# Sheet: mcu_interface
# ===========================================================================
S = "mcu_interface"
part("A_MCU", S, "MCU_Module:Arduino_Nano_v3.x", "Arduino Nano V3", "Module:Arduino_Nano",
     mfr="N/A (compatible)", mpn="B0003", es="0999-3767-4", status="TBD",
     note="ATmega328P Nano v3 footprint kept; ES B0003 page says ATmega328PB - NOT assumed compatible (RK-34: bootloader, clock, pin map, timers, firmware to check); board variant OPEN; socketed",
     pins={"5": "LD_5V", "6": "ENV_PWM", "7": "KEY_GATE", "8": "KEY_REF", "10": "STATUS_LED", "11": "RF_ARM",
           "12": "CE", "13": "LE", "14": "SPI_DATA", "16": "SPI_CLK", "19": "MUXOUT_5V",
           "27": "NANO_5V", "4": "GND", "29": "GND"},
     nc=("1", "2", "3", "28", "9", "15", "17", "18", "20", "21", "22", "23", "24", "25", "26", "30"))
part("JP_5V", S, "Connector_Generic:Conn_01x02", "5V0->Nano link", "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
     mfr="NELTRON", mpn="2211S-12G (cut to 2 pins) + 2228BG shunt", es="0610-0164-5 + 0610-0073-2",
     note="removable link: Nano current measurement (R-12) and USB back-feed isolation while programming",
     pins={"1": "5V0", "2": "NANO_5V"})
# 74LVC245: A side = Nano 5 V signals (5 V tolerant inputs at VCC 3.3 V), B side -> ADF4351
part("U_LVL", S, "Logic_LevelTranslator:SN74LVC245APW", "SN74LVC245APWR", "Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm",
     mfr="TI", mpn="SN74LVC245APWR", es="0086-0412-6", status="PROPOSED",
     note="5 V -> 3.3 V for CLK/DATA/LE/CE; DIR high (A->B), OE# low; unused A inputs grounded",
     pins={"20": "3V3_LOGIC", "10": "GND", "1": "3V3_LOGIC", "19": "GND",
           "2": "SPI_CLK", "3": "SPI_DATA", "4": "LE", "5": "CE",
           "6": "GND", "7": "GND", "8": "GND", "9": "GND",
           "18": "SPI_CLK_3V3", "17": "SPI_DATA_3V3", "16": "LE_3V3", "15": "CE_3V3"},
     nc=("11", "12", "13", "14"))
decouple("C_LVL", S, "3V3_LOGIC", 1, ("C100n",), "U_LVL VCC")
# Safe-state pull-downs (HW-FW-1): MCU side and translator-output side
two("R_PD_CLK", S, "R", "R10k", "SPI_CLK", "GND", "keeps U_LVL input defined while Nano pins are Hi-Z")
two("R_PD_DATA", S, "R", "R10k", "SPI_DATA", "GND", "keeps U_LVL input defined while Nano pins are Hi-Z")
two("R_PD_LE", S, "R", "R10k", "LE", "GND", "HW-FW-1 pull-down, MCU side")
two("R_PD_CE", S, "R", "R10k", "CE", "GND", "HW-FW-1 pull-down, MCU side")
two("R_PD_LE3", S, "R", "R10k", "LE_3V3", "GND", "HW-FW-1 pull-down, translator output side")
two("R_PD_CE3", S, "R", "R10k", "CE_3V3", "GND", "HW-FW-1 pull-down, translator output side")
two("R_PD_KG", S, "R", "R10k", "KEY_GATE", "GND", "HW-FW-1 pull-down")
two("R_PD_ENV", S, "R", "R10k", "ENV_PWM", "GND",
    "HW-FW-1 pull-down; with D3 Hi-Z V_ctl = 1.48 V < V_ref 1.81 V -> key OFF")
# LD and MUXOUT 3.3 -> 5 V buffers (SN74LVC1T45, A = 3.3 V side, B = 5 V side, DIR high = A->B)
part("U_LD", S, "Logic_LevelTranslator:SN74LVC1T45DBV", "SN74LVC1T45DBVR", "Package_TO_SOT_SMD:SOT-23-6",
     mfr="TI", mpn="SN74LVC1T45DBVR", es="0086-1222-5", status="PROPOSED",
     note="mandatory LD buffer 3.3 -> 5 V (ATmega V_IH 3.0 V)",
     pins={"1": "3V3_LOGIC", "6": "5V0", "2": "GND", "5": "3V3_LOGIC", "3": "LD", "4": "LD_5V"})
two("R_PD_LD", S, "R", "R10k", "LD_5V", "GND", "missing/unpowered ADF4351 reads as unlocked")
decouple("C_LDA", S, "3V3_LOGIC", 1, ("C100n",), "U_LD VCCA")
decouple("C_LDB", S, "5V0", 1, ("C100n",), "U_LD VCCB")
part("U_MUX", S, "Logic_LevelTranslator:SN74LVC1T45DBV", "SN74LVC1T45DBVR", "Package_TO_SOT_SMD:SOT-23-6",
     mfr="TI", mpn="SN74LVC1T45DBVR", es="0086-1222-5", status="PROPOSED",
     note="MUXOUT buffer 3.3 -> 5 V to A0 (firmware CW_USE_MUXOUT_LD option)",
     pins={"1": "3V3_LOGIC", "6": "5V0", "2": "GND", "5": "3V3_LOGIC", "3": "MUXOUT", "4": "MUXOUT_5V"})
two("R_PD_MUX", S, "R", "R10k", "MUXOUT_5V", "GND", "missing chip reads as unlocked")
decouple("C_MXA", S, "3V3_LOGIC", 1, ("C100n",), "U_MUX VCCA")
decouple("C_MXB", S, "5V0", 1, ("C100n",), "U_MUX VCCB")
# Status LED and RF_ARM jumper
two("R_LED", S, "R", "R1k", "STATUS_LED", "LED_A", "LED current ~3 mA")
part("D_LED", S, "Device:LED", "LED green", "LED_SMD:LED_0603_1608Metric", mfr="Lite-On", mpn="LTST-C190KGKT",
     es="0013-0111-4", note="status LED (D7), green 0603; ES lookup 2026-12-16 (bom/es_lookup_2026-12-16.json): 55,825 pcs", pins={"2": "LED_A", "1": "GND"})
part("JP_ARM", S, "Connector_Generic:Conn_01x02", "RF_ARM", "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
     mfr="NELTRON", mpn="2211S-12G (cut to 2 pins) + 2228BG shunt", es="0610-0164-5 + 0610-0073-2",
     note="safe-start (ECR-011): RF armed only after open -> fitted since boot; Nano internal pull-up", pins={"1": "RF_ARM", "2": "GND"})
for net in ("SPI_CLK_3V3", "SPI_DATA_3V3", "LE_3V3", "CE_3V3", "LD_5V", "MUXOUT_5V", "KEY_REF", "KEY_GATE",
            "ENV_PWM", "NANO_5V"):
    tp(f"TP_{net}", S, net)
tp("TP_GND3", S, "GND")

# ===========================================================================
# Sheet: pll
# ===========================================================================
S = "pll"
part("U_PLL", S, "Timer_PLL:ADF4351", "ADF4351BCPZ", "Package_CSP:LFCSP-32-1EP_5x5mm_P0.5mm_EP3.25x3.25mm",
     mfr="Analog Devices", mpn="ADF4351BCPZ", es="N/A - owner exception ECR-002", status="PROPOSED",
     note="bare IC via authorised ADI channel; pin map ADF4351 Rev.B Table 5; EP to GND; PDBRF 10k pull-up to "
          "3V3_RF (RF mute pin unused; muting by R4 RF-enable + MTLD, CE pull-down holds power-down)",
     pins={"1": "SPI_CLK_3V3", "2": "SPI_DATA_3V3", "3": "LE_3V3", "4": "CE_3V3", "26": "PDBRF",
           "6": "3V3_RF", "10": "3V3_RF", "16": "3V3_RF", "17": "3V3_RF", "28": "3V3_RF", "32": "3V3_RF",
           "8": "GND", "9": "GND", "11": "GND", "18": "GND", "21": "GND", "27": "GND", "31": "GND", "33": "GND",
           "7": "CPOUT", "20": "VTUNE", "22": "RSET", "19": "PLL_TEMP", "23": "PLL_VCOM", "24": "PLL_VREF",
           "29": "REFIN", "25": "LD", "30": "MUXOUT",
           "12": "RFOUTA_P", "13": "RFOUTA_N", "14": "RFOUTB_P", "15": "RFOUTB_N"},
     nc=("5",))
# per-supply-pin decoupling (VP, AVDD, VVCO x2, DVDD, SDVDD): 100 nF + 10 pF each
for i, pin in enumerate(("VP", "AVDD", "VVCO16", "VVCO17", "DVDD", "SDVDD"), start=1):
    two(f"C_PLL{i}a", S, "C", "C100n", "3V3_RF", "GND", f"{pin} decoupling (at pin)")
    two(f"C_PLL{i}b", S, "C", "C10p", "3V3_RF", "GND", f"{pin} HF decoupling (at pin)")
two("C_TEMP", S, "C", "C100n", "PLL_TEMP", "GND", "TEMP decoupling: no datasheet value (Rev.B Table 5), PROPOSED")
two("C_VCOM", S, "C", "C100n", "PLL_VCOM", "GND", "VCOM decoupling: no datasheet value (Rev.B Table 5), PROPOSED")
two("C_VREF", S, "C", "C100n", "PLL_VREF", "GND", "VREF decoupling: no datasheet value (Rev.B Table 5), PROPOSED")
two("R_PDBRF", S, "R", "R10k", "3V3_RF", "PDBRF", "PDBRF pull-up (RF mute pin not used)")
two("R_SET", S, "R", "RSET", "RSET", "GND", "ICP,max = 25.5/RSET = 5.0 mA; CP code 7 = 2.5 mA")
# Loop filter ES-B (ECR-007): C1 = 2 x 2.2 nF, R2 + C2 (100 nF PEN || 47 nF C0G), R3, C3
two("C_LF1a", S, "C", "C2n2", "CPOUT", "GND", "loop filter C1 (2 x 2.2 nF = 4.4 nF)")
two("C_LF1b", S, "C", "C2n2", "CPOUT", "GND", "loop filter C1 (2 x 2.2 nF = 4.4 nF)")
two("R_LF2", S, "R", "R232", "CPOUT", "LF_C2", "loop filter R2 (ADIsimPLL R1)")
two("C_LF2a", S, "C", "C100nPEN", "LF_C2", "GND", "loop filter C2a 100 nF PEN film")
two("C_LF2b", S, "C", "C47n", "LF_C2", "GND", "loop filter C2b 47 nF C0G (C2 = 147 nF)")
two("R_LF3", S, "R", "R1k62", "CPOUT", "VTUNE", "loop filter R3 (ADIsimPLL R2)")
two("C_LF3", S, "C", "C680p", "VTUNE", "GND", "loop filter C3 680 pF C0G")
# TCXO reference path (main-agent decision: fit the 10 kOhm load)
part("Y_REF", S, "cw_tx:TG2520SMN", "TG2520SMN 32MHz", "Oscillator:Oscillator_SMD_SeikoEpson_TG2520SMN-xxx-xxxxxx-4Pin_2.5x2.0mm",
     mfr="EPSON", mpn="X1G005421030514 (TG2520SMN)", es="0057-0139-8", status="PROPOSED",
     note="32 MHz +/-0.5 ppm clipped sine; pins 1 NC, 2 GND, 3 OUT, 4 VCC (Epson datasheet, research notes)",
     pins={"4": "3V3_RF", "2": "GND", "3": "TCXO_OUT"}, nc=("1",))
two("C_Y1", S, "C", "C100n", "3V3_RF", "GND", "TCXO VCC bypass (0.01-0.1 uF, at pin 4)")
two("C_REF1", S, "C", "C10n", "TCXO_OUT", "REF_LOAD", "Epson DC-cut capacitor >= 10 nF")
two("R_REF", S, "R", "R10k", "REF_LOAD", "GND", "FITTED: Epson specified load 10 kOhm // 10 pF")
two("C_REF2", S, "C", "C10n", "REF_LOAD", "REFIN", "DC block to ADF4351 REFin (self-biased)")
# RF output: ADF4351 Rev.B p.28 Fig.37 resistive stage: 51 Ohm pull-up to VVCO + 100 pF series block.
# Complementary and (disabled) aux outputs are terminated identically into 51 Ohm (p.14).
for k, (pin_net, out_net, what) in enumerate((("RFOUTA_P", "RF1", "RFOUTA+ (used, to BPF)"),
                                              ("RFOUTA_N", "RFA_N_TERM", "RFOUTA- (complementary)"),
                                              ("RFOUTB_P", "RFB_P_TERM", "RFOUTB+ (aux, disabled in R4)"),
                                              ("RFOUTB_N", "RFB_N_TERM", "RFOUTB- (aux, disabled in R4)")), start=1):
    two(f"R_RFPU{k}", S, "R", "R49R9", "3V3_RF", pin_net, f"{what} 49.9 Ohm pull-up to VVCO (Fig. 37, 50 Ohm nominal)")
    two(f"C_OUT{k}", S, "C", "C1n", pin_net, out_net, f"{what} 1 nF C0G DC block (-j1.1 Ohm at 147 MHz)")
    if out_net != "RF1":
        two(f"R_RFT{k}", S, "R", "R49R9", out_net, "GND", f"{what} 49.9 Ohm termination (terminated like the used output)")
for net in ("LD", "MUXOUT", "VTUNE", "REF_LOAD"):
    tp(f"TP_{net}", S, net)
tp("TP_GND4", S, "GND")

# ===========================================================================
# Sheet: rf_chain
# ===========================================================================
S = "rf_chain"
# BPF-ES: series C01, shunt (L||C) R1, series C12, R2, series C23, R3, series C34
two("C_BPF01", S, "C", "C18p", "RF1", "BPF_N1", "BPF end coupling C01")
two("L_BPF1", S, "L", "L33n", "BPF_N1", "GND", "BPF resonator R1 inductor")
two("C_BPFR1", S, "C", "C18p", "BPF_N1", "GND", "BPF resonator R1 capacitor")
two("C_BPF12", S, "C", "C6p8", "BPF_N1", "BPF_N2", "BPF internal coupling C12")
two("L_BPF2", S, "L", "L33n", "BPF_N2", "GND", "BPF resonator R2 inductor")
two("C_BPFR2", S, "C", "C22p", "BPF_N2", "GND", "BPF resonator R2 capacitor")
two("C_BPF23", S, "C", "C6p8", "BPF_N2", "BPF_N3", "BPF internal coupling C23")
two("L_BPF3", S, "L", "L33n", "BPF_N3", "GND", "BPF resonator R3 inductor")
two("C_BPFR3", S, "C", "C18p", "BPF_N3", "GND", "BPF resonator R3 capacitor")
two("C_BPF34", S, "C", "C18p", "BPF_N3", "RF2", "BPF end coupling C34")
# select-on-test pi pad (~3.5 dB)
two("R_PAD1", S, "R", "RPAD_SH", "RF2", "GND", "pi pad shunt (input)")
two("R_PAD2", S, "R", "RPAD_SE", "RF2", "RF3", "pi pad series")
two("R_PAD3", S, "R", "RPAD_SH", "RF3", "GND", "pi pad shunt (output)")
# Double-pi 1N4148W switch (P0.2, switch_pa_es_retune.md / pi2_*_P02 netlist); V_A = 5V0
D = dict(lib_id="Diode:1N4148W", value="1N4148W", footprint="Diode_SMD:D_SOD-123F", mfr="DIOTEC",
         mpn="1N4148W", es="1998-0041-6")
for ref, a, k, note in (("D_SW1", "SW_A1", "SW_MP", "series diode D1 (A' island -> M')"),
                        ("D_SW2", "SW_A", "SW_K2", "shunt diode D2 at node A"),
                        ("D_SW3", "SW_M", "SW_K3", "shunt diode D3 at node M"),
                        ("D_SW4", "SW_MPP", "SW_BP", "series diode D4 (M'' -> B')"),
                        ("D_SW5", "SW_B", "SW_K5", "shunt diode D5 at node B"),
                        ("D_SH1", "5V0", "VSH_MID", "V_SH dropper 1"),
                        ("D_SH2", "VSH_MID", "V_SH", "V_SH dropper 2 (V_SH = V_A - 2 VF)")):
    part(ref, S, D["lib_id"], D["value"], D["footprint"], D["mfr"], D["mpn"], D["es"], "PROPOSED", note,
         pins={"2": a, "1": k})
two("C_SW1", S, "C", "C1n", "RF3", "SW_A", "switch input DC block")
two("C_SW2", S, "C", "C1n", "SW_K2", "GND", "D2 cathode RF bypass (at via)")
two("C_SW3", S, "C", "C1n", "SW_A", "SW_A1", "A -> A' island block")
two("C_SW4", S, "C", "C1n", "SW_MP", "SW_M", "M' -> M block")
two("C_SW5", S, "C", "C1n", "SW_M", "SW_MPP", "M -> M'' block")
two("C_SW6", S, "C", "C1n", "SW_K3", "GND", "D3 cathode RF bypass")
two("C_SW7", S, "C", "C1n", "SW_BP", "SW_B", "B' -> B block")
two("C_SW8", S, "C", "C1n", "SW_K5", "GND", "D5 cathode RF bypass")
two("C_SW9", S, "C", "C1n", "SW_B", "RF4", "switch output DC block")
two("C_SW10", S, "C", "C1n", "V_SH", "GND", "V_SH RF bypass")
two("C_SW11", S, "C", "C1n", "5V0", "GND", "V_A RF bypass")
two("C_SW12", S, "C", "C10n", "V_SH", "GND", "V_SH LF bypass")
two("C_SW13", S, "C", "C10n", "5V0", "GND", "V_A LF bypass")
two("L_SW1", S, "L", "L560n", "V_SH", "SW_A", "RFC V_SH -> A")
two("L_SW2", S, "L", "L560n", "5V0", "SW_A1", "RFC V_A -> A'")
two("L_SW3", S, "L", "L560n", "SW_MP", "SW_MPP", "stacking RFC M' -> M''")
two("L_SW4", S, "L", "L560n", "V_SH", "SW_M", "RFC V_SH -> M")
two("L_SW5", S, "L", "L560n", "SW_BP", "Q1C", "RFC B' -> Q1 collector")
two("L_SW6", S, "L", "L560n", "V_SH", "SW_B", "RFC V_SH -> B")
two("R_BLEED", S, "R", "R1k", "V_SH", "GND", "V_SH bleed (14 mW)")
two("R_PU1", S, "R", "R4k7", "5V0", "SW_MP", "island pull-up M'")
two("R_PU2", S, "R", "R4k7", "5V0", "SW_K2", "cathode pull-up D2")
two("R_PU3", S, "R", "R4k7", "5V0", "SW_K3", "cathode pull-up D3")
two("R_PU4", S, "R", "R4k7", "5V0", "SW_BP", "island pull-up B'")
two("R_PU5", S, "R", "R4k7", "5V0", "SW_K5", "cathode pull-up D5")
two("R_BAL2", S, "R", "R22", "SW_K2", "Q2C", "shunt ballast D2")
two("R_BAL3", S, "R", "R22", "SW_K3", "Q2C", "shunt ballast D3")
two("R_BAL5", S, "R", "R22", "SW_K5", "Q2C", "shunt ballast D5")
# Envelope driver: ENV_PWM -> RC-RC -> level shift -> steering pair
two("R_D1", S, "R", "R330", "ENV_PWM", "DRV_N1", "RC pole 1 R")
two("C_D1", S, "C", "C470n", "DRV_N1", "GND", "RC pole 1 C")
two("R_Da", S, "R", "R2k2", "DRV_N1", "VCTL", "RC pole 2 R")
two("C_D2", S, "C", "C330n", "VCTL", "GND", "RC pole 2 C")
two("R_Db", S, "R", "R2k2", "5V0", "VCTL", "level shift to 5 V")
two("R_Dc", S, "R", "R1k", "VCTL", "GND", "level shift to GND")
two("R_Rr1", S, "R", "R1k2", "5V0", "VREF_SW", "Q2 reference top (1.81 V)")
two("R_Rr2", S, "R", "R680", "VREF_SW", "GND", "Q2 reference bottom")
part("D_KG1", S, "Diode:1N4148W", "1N4148W", "Diode_SMD:D_SOD-123F", "DIOTEC", "1N4148W", "1998-0041-6", "PROPOSED",
     "KEY_GATE hard key-off clamp: anode V_CTL, cathode KEY_GATE. KEY_GATE low (MCU low or pull-down) clamps "
     "V_CTL to ~0.65 V < V_ref 1.81 V -> shunts on, key OFF; KEY_GATE high (5 V) reverse-biases it (V_CTL <= 2.3 V). "
     "SIMULATED ngspice-47 DC op (review/key_gate_clamp_sim): V_CTL 0.66 V, series I 0, shunt 5.4 mA each", pins={"2": "VCTL", "1": "KEY_GATE"})
Q = dict(lib_id="Transistor_BJT:MMBT2222A", value="MMBT2222A", footprint="Package_TO_SOT_SMD:SOT-23",
         mfr="onsemi", mpn="MMBT2222ALT1G", es="0235-0237-0")
part("Q_SW1", S, Q["lib_id"], Q["value"], Q["footprint"], Q["mfr"], Q["mpn"], Q["es"], "PROPOSED",
     "steering Q1: series diodes (key ON)", pins={"1": "VCTL", "3": "Q1C", "2": "Q1E"})
part("Q_SW2", S, Q["lib_id"], Q["value"], Q["footprint"], Q["mfr"], Q["mpn"], Q["es"], "PROPOSED",
     "steering Q2: shunt diodes (key OFF)", pins={"1": "VREF_SW", "3": "Q2C", "2": "Q2E"})
two("R_E1", S, "R", "R10", "Q1E", "TAIL", "emitter degeneration Q1")
two("R_E2", S, "R", "R10", "Q2E", "TAIL", "emitter degeneration Q2")
two("R_T", S, "R", "R49R9", "TAIL", "GND", "steering tail (32 mW)")
# PA: 2SC3355 CE with shunt-series feedback (pa netlist gp_sp_nom.cir)
two("C_PAIN", S, "C", "C1n", "RF4", "PA_BX", "PA input DC block")
two("R_PASTAB", S, "R", "R10", "PA_BX", "PA_B", "PA base stabiliser")
part("Q_PA", S, "Transistor_BJT:Q_NPN_BEC", "2SC3355", "Package_TO_SOT_SMD:SOT-323_SC-70", mfr="UTC",
     mpn="2SC3355G-AL3-R", es="0282-0120-4", status="PROPOSED",
     note="install TBD by TA (A-03); package SOT-323 and pinout (B=1,E=2,C=3) UNVERIFIED",
     pins={"1": "PA_B", "3": "PA_C", "2": "PA_E"})
two("R_PAE1", S, "R", "R12", "PA_E", "PA_X", "unbypassed emitter")
two("R_PAE2", S, "R", "R22", "PA_X", "GND", "bypassed emitter")
two("C_PAE", S, "C", "C10n", "PA_X", "GND", "emitter bypass")
two("R_PAF1", S, "R", "R150", "PA_C", "PA_F1", "feedback Rf part 1 (Rf = 150 + 10)")
two("R_PAF2", S, "R", "R10", "PA_F1", "PA_F2", "feedback Rf part 2")
two("C_PAF", S, "C", "C1n", "PA_F2", "PA_BX", "feedback DC block")
two("R_PA1", S, "R", "R680", "3V3_PA", "PA_B", "base divider top")
two("R_PA2", S, "R", "R1k", "PA_B", "GND", "base divider bottom")
two("R_PADAMP", S, "R", "R10", "3V3_PA", "PA_VS", "RFC supply damping")
two("C_PAD1", S, "C", "C100p", "PA_VS", "GND", "PA RF decoupling")
two("C_PAD2", S, "C", "C100n", "PA_VS", "GND", "PA decoupling")
two("C_PAD3", S, "C", "C1u", "3V3_PA", "GND", "PA bulk decoupling")
two("L_PA", S, "L", "L560n", "PA_VS", "PA_C", "collector RFC")
two("C_PAOUT", S, "C", "C1n", "PA_C", "RF4P", "PA output DC block")
# LPF-C7E (ECR-012, RK-31 fix): shunt-C first 27p / 56n / 33p / (33n || 9.0p, zero at 2f0) / 33p / 56n / 27p
two("C_LPF1", S, "C", "C27p", "RF4P", "GND", "LPF C1")
two("L_LPF2", S, "L", "L56n", "RF4P", "LPF_N2", "LPF L2")
two("C_LPF3", S, "C", "C33p", "LPF_N2", "GND", "LPF C3")
two("L_LPF4", S, "L", "L33n", "LPF_N2", "LPF_N3", "LPF L4: elliptic tank inductor (ECR-012)")
two("C_LPF4", S, "C", "C9p0", "LPF_N2", "LPF_N3", "LPF tank capacitor across L4, zero at 2f0 = 293.7 MHz (ECR-012)")
two("C_LPF5", S, "C", "C33p", "LPF_N3", "GND", "LPF C5")
two("L_LPF6", S, "L", "L56n", "LPF_N3", "RF5", "LPF L6")
two("C_LPF7", S, "C", "C27p", "RF5", "GND", "LPF C7 (last element before J_ANT)")
part("J_ANT", S, "Connector:Conn_Coaxial", "SMA J_ANT", "Connector_Coaxial:SMA_Samtec_SMA-J-P-H-ST-EM1_EdgeMount",
     mfr="NELTRON", mpn="7087-SJ7501", es="0610-0314-8", status="PROPOSED",
     note="end-launch SMA; flange = R-06 measurement plane; footprint placeholder (Samtec edge-mount) "
          "to replace with the 7087-SJ7501 drawing",
     pins={"1": "RF5", "2": "GND"})
for net in ("VCTL", "V_SH", "Q1C", "Q2C"):
    tp(f"TP_{net}", S, net)
tp("TP_GND5", S, "GND")

# ---------------------------------------------------------------------------
# Consistency
# ---------------------------------------------------------------------------
POWER_NETS = ["GND", "VBAT", "VIN_BENCH", "VIN_SYS", "5V0", "5V0_RFLDO", "3V3_RF", "3V3_LOGIC", "3V3_PA",
              "NANO_5V", "V_SH"]

NANO_PIN_MAP = {  # firmware/README.md FW 0.1.0 -> (Nano symbol pin number, net)
    "D13": ("16", "SPI_CLK"), "D11": ("14", "SPI_DATA"), "D10": ("13", "LE"), "D9": ("12", "CE"),
    "D2": ("5", "LD_5V"), "A0": ("19", "MUXOUT_5V"), "D3": ("6", "ENV_PWM"), "D4": ("7", "KEY_GATE"),
    "D5": ("8", "KEY_REF"), "D7": ("10", "STATUS_LED"), "D8": ("11", "RF_ARM"),
}

# Pin assignments not verified against a datasheet (taken from KiCad symbol or custom symbol)
UNVERIFIED_PINS = [
    ("A_MCU1", "Arduino Nano V3 (B0003)", "KiCad header numbering; A000005 datasheet confirms 5V = pin 27 and VIN = "
     "pin 30 only; its connector tables are inconsistent; clone/328PB board OPEN (RK-34)"),
    ("S1", "SS-23-832C", "pin numbers project-defined (ES drawing gives contact layout, no numbers)"),
    ("J_ANT1", "7087-SJ7501", "1 centre, 2 shell; ES drawing not rendered/extracted (vector, no text)"),
    ("D_SW*/D_SH*/D_KG1", "1N4148W SOD-123F", "pad 1 = cathode (KiCad convention); drawing not checked"),
    ("J_BENCH1/JP_5V1/JP_ARM1/F1/F2/BH1", "connectors, fuse, PTC, holder", "2-pin parts; parts TBD"),
]


# ---------------------------------------------------------------------------
# KiCad annotation: every reference must end in a digit.  BOM-style names are kept as the
# prefix; letter suffixes become digits and a trailing "1" is appended where needed.
# BOM_REF maps the schematic reference back to the bom.csv / report name.
# ---------------------------------------------------------------------------
_EXPLICIT = {"C_LF1a": "C_LF11", "C_LF1b": "C_LF12", "C_LF2a": "C_LF21", "C_LF2b": "C_LF22",
             "R_Da": "R_D2", "R_Db": "R_D3", "R_Dc": "R_D4"}
for _i in range(1, 7):
    _EXPLICIT[f"C_PLL{_i}a"] = f"C_PLL{_i}1"
    _EXPLICIT[f"C_PLL{_i}b"] = f"C_PLL{_i}2"


def _new_ref(r: str) -> str:
    if r in _EXPLICIT:
        return _EXPLICIT[r]
    return r if r[-1].isdigit() else r + "1"


def _apply_rename() -> dict:
    global PARTS
    ren = {r: _new_ref(r) for r in PARTS}
    assert len(set(ren.values())) == len(ren), "reference collision after rename"
    PARTS = OrderedDict((ren[r], OrderedDict(p, ref=ren[r])) for r, p in PARTS.items())
    for net in NETS:
        NETS[net] = [ren[n.split(".")[0]] + "." + n.split(".")[1] for n in NETS[net]]
    NO_CONNECT[:] = [ren[n.split(".")[0]] + "." + n.split(".")[1] for n in NO_CONNECT]
    return {new: old for old, new in ren.items() if new != old}


BOM_REF = _apply_rename()   # schematic ref -> original (BOM/report) name


def validate() -> None:
    connected = {n for nodes in NETS.values() for n in nodes}
    for n in NO_CONNECT:
        assert n not in connected, f"{n} both connected and NC"
    for net, nodes in NETS.items():
        assert len(nodes) >= 1, net
        for node in nodes:
            assert node.split(".")[0] in PARTS, node
    for ref, p in PARTS.items():
        if p["in_bom"]:
            assert p["MPN"], ref


validate()


def as_dict() -> dict:
    return {"sheets": dict(SHEETS), "parts": list(PARTS.values()), "nets": dict(NETS),
            "no_connect": list(NO_CONNECT), "bom_ref": dict(BOM_REF)}


if __name__ == "__main__":
    print(json.dumps(as_dict(), indent=1))
