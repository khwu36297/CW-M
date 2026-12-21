"""Shared definitions: footprints, custom symbols, purchasing metadata."""
from __future__ import annotations

import copy
from pathlib import Path

import kisch
from kisch import box_symbol, Libs, S

ROOT = Path(__file__).resolve().parents[1]
KICAD = Path(r"C:\Users\ACER\AppData\Local\Programs\KiCad\10.0")
KICAD_CLI = KICAD / "bin" / "kicad-cli.exe"
KICAD_PY = KICAD / "bin" / "python.exe"

FP = {
    "R": "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
    "R05": "Resistor_THT:R_Axial_DIN0309_L9.0mm_D3.2mm_P12.70mm_Horizontal",
    "Cd": "Capacitor_THT:C_Disc_D3.0mm_W1.6mm_P2.50mm",
    "Cd5": "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm",
    "CP5": "Capacitor_THT:CP_Radial_D5.0mm_P2.00mm",
    "CP8": "Capacitor_THT:CP_Radial_D8.0mm_P3.50mm",
    "DO41": "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal",
    "DO35": "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal",
    "TO92": "Package_TO_SOT_THT:TO-92_Inline_Wide",
    "TO39": "Package_TO_SOT_THT:TO-39-3",
    "TO220": "Package_TO_SOT_THT:TO-220-3_Vertical",
    "LED": "LED_THT:LED_D3.0mm",
    "XTAL": "Crystal:Crystal_HC49-U_Vertical",
    "PTC": "Fuse:Fuse_Bourns_MF-RG500",
    "T2": "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal",
    "T3": "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-3_1x03_P5.00mm_Horizontal",
    "H2": "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
    "H3": "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",
    "SW": "Button_Switch_THT:SW_PUSH_6mm",
    "PICO": "Module:RaspberryPi_Pico_Common_THT",
    "DIP10": "Package_DIP:DIP-10_W7.62mm_Socket",
    "DIP8": "Package_DIP:DIP-8_W7.62mm_Socket",
    "TRIM": "Potentiometer_THT:Potentiometer_Bourns_3386P_Vertical",
    "MH": "MountingHole:MountingHole_3.2mm_M3_Pad",
    "TP": "TestPoint:TestPoint_THTPad_D2.0mm_Drill1.0mm",
    "RFC": "Inductor_THT:L_Axial_L5.3mm_D2.2mm_P10.16mm_Horizontal_Vishay_IM-1",
    "COIL5": "cwdiy:AirCoil_P5.08mm",
    "COIL7": "cwdiy:AirCoil_P7.62mm",
    "SMA": "cwdiy:SMA_EdgeLaunch_1.6mm_BCu",
    "MSOP10": "Package_SO:MSOP-10_3x3mm_P0.5mm",
    "RV254": "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P2.54mm_Vertical",
}


def _si5351():
    return box_symbol("Si5351A-B-GT", "U", "Si5351A-B-GT 10-MSOP clock generator on MSOP-10->DIP-10 adapter "
                      "(pinout RevA table 3.4 / Skyworks datasheet)",
                      left=[("2", "XA", "passive"), ("3", "XB", "passive")],
                      right=[("5", "SDA", "bidirectional"), ("4", "SCL", "input")],
                      top=[("1", "VDD", "power_in"), ("7", "VDDO", "power_in")],
                      bottom=[("10", "CLK0", "output"), ("9", "CLK1", "output"), ("6", "CLK2", "output"),
                              ("8", "GND", "power_in")], width=25.4, rows=4)


def _mrf4427():
    return box_symbol("MRF4427", "Q", "MRF4427 NPN RF transistor SO-8 Style 1 on SO-8->DIP-8 adapter: "
                      "E 1,4,5,8 / C 2,3 / B 6,7 (ASI datasheet) — CANDIDATE, procurement hold",
                      left=[("6", "B", "input"), ("7", "B", "input")],
                      right=[("2", "C", "passive"), ("3", "C", "passive")],
                      bottom=[("1", "E", "passive"), ("4", "E", "passive"), ("5", "E", "passive"),
                              ("8", "E", "passive")], width=15.24)


def _2n5109(libs):
    s = libs.flat("Transistor_BJT:2N3904")
    s = copy.deepcopy(s)
    s[1] = "2N5109"
    for it in s:
        if isinstance(it, list) and it and it[0] == "property":
            if it[1] == "Value":
                it[2] = "2N5109"
            elif it[1] == "Footprint":
                it[2] = FP["TO39"]
            elif it[1] == "Description":
                it[2] = "2N5109 NPN VHF/UHF, TO-39, pin 1 E, 2 B, 3 C (bottom view)"
    for sub in s:
        if isinstance(sub, list) and sub and sub[0] == "symbol":
            sub[1] = sub[1].replace("2N3904", "2N5109")
    return s


def _2sc1970(libs):
    """2SC1970 TO-220AB: pin 1 base, 2 collector (tab), 3 emitter (INCHANGE/isc datasheet p.1)."""
    s = copy.deepcopy(libs.flat("Transistor_BJT:2N3904"))
    s[1] = "2SC1970"
    remap = {"1": "3", "2": "1", "3": "2"}   # 2N3904 E,B,C -> 2SC1970 numbers
    for it in s:
        if isinstance(it, list) and it and it[0] == "property":
            if it[1] == "Value":
                it[2] = "2SC1970"
            elif it[1] == "Footprint":
                it[2] = FP["TO220"]
            elif it[1] == "Description":
                it[2] = "2SC1970 NPN VHF power transistor TO-220: 1 B, 2 C (tab), 3 E"
    for sub in s:
        if isinstance(sub, list) and sub and sub[0] == "symbol":
            sub[1] = sub[1].replace("2N3904", "2SC1970")
            for p in sub:
                if isinstance(p, list) and p and p[0] == "pin":
                    for q in p:
                        if isinstance(q, list) and q and q[0] == "number":
                            q[1] = remap[str(q[1])]
    return s


def make_libs():
    base = Libs()
    custom = {"cwdiy:Si5351A": _si5351(), "cwdiy:MRF4427": _mrf4427(), "cwdiy:2N5109": _2n5109(base),
              "cwdiy:2SC1970": _2sc1970(base)}
    return Libs(custom), custom


# ------------------------------------------------------------- shopping metadata (estimates)
# price_thb: ESTIMATED unit price in THB (check at purchase); shop: ES / Shopee group
SHOP = {
    "R": ("ES", 1.0, "ตัวต้านทาน คาร์บอนฟิล์ม 1/4W 5%"),
    "R05": ("ES", 2.0, "ตัวต้านทาน 1/2W"),
    "Cd": ("ES", 3.0, "ตัวเก็บประจุเซรามิก C0G/NP0 50V ขาห่าง 2.5 mm"),
    "Cd5": ("ES", 3.0, "ตัวเก็บประจุเซรามิก/MLCC 50V ขาห่าง 5 mm"),
    "CP5": ("ES", 4.0, "อิเล็กโทรไลต์ 105°C"),
    "CP8": ("ES", 8.0, "อิเล็กโทรไลต์ 105°C"),
    "DO41": ("ES", 3.0, ""), "DO35": ("ES", 2.0, ""),
    "TO92": ("ES", 3.0, ""), "LED": ("ES", 2.0, ""),
    "TO220": ("ES", 15.0, "ตัวคุมแรงดัน TO-220 + ฮีทซิงก์เล็ก"),
}
