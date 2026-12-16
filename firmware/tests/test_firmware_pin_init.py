"""Host test of the MCU pin-init table (NANO-F1 / ECR-010, owner Message 11 item 3).

Parses cw_early_safe_init() in firmware/cw_tx/cw_hal.cpp and the bit defines in config.h, evaluates the
port/direction bytes, and checks them against the pin roles taken from the netlist (A_MCU1) and the
ATmega328P datasheet DS40002061B:
  * p.88 "Unconnected Pins": unused inputs need a defined level -> internal pull-up;
  * Table 19-1 p.171: MISO is an input in SPI master mode, so its pull-up is valid;
  * section 19.3.2 p.174: in master mode an SS pin configured as OUTPUT does not affect the SPI system;
    as an input it must be held high or MSTR is cleared. PB2 (SS) = D10 = LE must be an output.
If avr-objdump and the built ELF exist, the same bytes are also checked in the compiled code.
"""
from __future__ import annotations

import glob
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "firmware" / "cw_tx"
sys.path.insert(0, str(ROOT / "hardware" / "cw_tx"))

# Nano header name -> (port, bit), DS-20 NanoV3.3 schematic + DS-21 Figure 1-1
NANO_PORT = {"D0/RX": ("D", 0), "D1/TX": ("D", 1), "D2": ("D", 2), "D3": ("D", 3), "D4": ("D", 4), "D5": ("D", 5),
             "D6": ("D", 6), "D7": ("D", 7), "D8": ("B", 0), "D9": ("B", 1), "D10": ("B", 2), "D11": ("B", 3),
             "D12": ("B", 4), "D13": ("B", 5), "A0": ("C", 0), "A1": ("C", 1), "A2": ("C", 2), "A3": ("C", 3),
             "A4": ("C", 4), "A5": ("C", 5)}
KICAD_PIN = {"1": "D1/TX", "2": "D0/RX", "5": "D2", "6": "D3", "7": "D4", "8": "D5", "9": "D6", "10": "D7",
             "11": "D8", "12": "D9", "13": "D10", "14": "D11", "15": "D12", "16": "D13", "19": "A0", "20": "A1",
             "21": "A2", "22": "A3", "23": "A4", "24": "A5"}
INPUTS_DRIVEN = {"LD_5V", "MUXOUT_5V"}           # driven by SN74LVC1T45 outputs: no pull-up wanted
INPUT_PULLUP_NETS = {"RF_ARM"}                     # jumper to GND; open = SAFE TEST
SERIAL = {"D0/RX", "D1/TX"}                        # left to the FT232RL (DS-20); not initialised by firmware


def _defines():
    d = {}
    for line in (SRC / "config.h").read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*#define\s+(\w+_BIT)\s+(\d+)", line)
        if m:
            d[m.group(1)] = int(m.group(2))
    return d


def init_bytes():
    text = (SRC / "cw_hal.cpp").read_text(encoding="utf-8")
    body = text[text.index("void cw_early_safe_init(void) {"):]
    body = body[:body.index("\n}")]
    d = _defines()
    regs = {}
    for reg, expr in re.findall(r"\b((?:PORT|DDR)[BCD])\s*=\s*([^;]+);", body):
        expr = re.sub(r"/\*.*?\*/", "", expr).strip()
        for k, v in d.items():
            expr = re.sub(rf"\b{k}\b", str(v), expr)
        if expr == "0":
            regs[reg] = 0
            continue
        terms = [t.strip() for t in expr.split("|")]
        bits = [re.fullmatch(r"_BV\((\d)\)", t) for t in terms]
        assert all(bits), (reg, expr)               # only _BV(n) terms OR-ed together are allowed
        regs[reg] = sum(1 << int(b.group(1)) for b in set(bits) if b) if len({b.group(1) for b in bits}) == len(bits) else None
        assert regs[reg] is not None, (reg, "duplicate bit", expr)
    return regs


def roles():
    import netlist_spec as spec
    net = {}
    for n, nodes in spec.NETS.items():
        for x in nodes:
            r, p = x.split(".")
            if r == "A_MCU1":
                net[p] = n
    out = {}
    for pin, name in KICAD_PIN.items():
        out[name] = net.get(pin)                   # None = intentional no-connect
    return out


def test_every_register_written_once():
    regs = init_bytes()
    assert set(regs) == {"PORTB", "DDRB", "PORTC", "PORTD", "DDRD"}
    # DDRC is never written: port C stays all-input (reset value 0, DS-21 register description)
    for f in list(SRC.glob("*.cpp")) + list(SRC.glob("*.ino")):
        t = f.read_text(encoding="utf-8")
        n = len(re.findall(r"\bDDR[BCD]\s*=[^=]", t))
        assert n == (2 if f.name == "cw_hal.cpp" else 0), (f.name, n)   # DDRB, DDRD


def test_pin_roles_match_init():
    regs = init_bytes()
    for name, (port, bit) in NANO_PORT.items():
        if name in SERIAL:
            continue
        net = roles()[name]
        ddr = (regs.get("DDR" + port, 0) >> bit) & 1
        pull = (regs.get("PORT" + port, 0) >> bit) & 1
        if net is None:                             # unused: input with pull-up (NANO-F1)
            assert (ddr, pull) == (0, 1), f"{name} unused must be INPUT_PULLUP"
        elif net in INPUTS_DRIVEN:
            assert (ddr, pull) == (0, 0), f"{name} ({net}) driven input, no pull-up"
        elif net in INPUT_PULLUP_NETS:
            assert (ddr, pull) == (0, 1), f"{name} ({net}) input with pull-up"
        else:                                       # outputs start LOW (safe state)
            assert (ddr, pull) == (1, 0), f"{name} ({net}) output, initially low"


def test_ss_is_output_before_spi_master():
    regs = init_bytes()
    assert regs["DDRB"] & (1 << 2), "PB2/SS must be an output (DS-21 19.3.2 p.174)"
    assert roles()["D10"] == "LE"
    spi = (SRC / "adf4351.cpp").read_text(encoding="utf-8")
    assert "_BV(MSTR)" in spi                       # master mode is enabled only after .init3 has run
    assert 'section(".init3")' in (SRC / "cw_hal.cpp").read_text(encoding="utf-8")


def _objdump():
    base = Path(os.environ.get("LOCALAPPDATA", "")) / "Arduino15" / "packages" / "arduino" / "tools" / "avr-gcc"
    hits = sorted(glob.glob(str(base / "*" / "bin" / "avr-objdump.exe")))
    return hits[0] if hits else None


@pytest.mark.skipif(_objdump() is None or not (ROOT / "firmware/build/cw_tx.ino.elf").exists(),
                    reason="avr-objdump or built ELF not available")
def test_compiled_init_matches_source():
    dis = subprocess.run([_objdump(), "-d", str(ROOT / "firmware/build/cw_tx.ino.elf")],
                         capture_output=True, text=True, check=True).stdout
    block = dis[dis.index("<cw_early_safe_init>:"):]
    block = block[:block.index("\n\n")]
    io = {"PORTB": 0x05, "DDRB": 0x04, "PORTC": 0x08, "DDRD": 0x0A, "PORTD": 0x0B}   # DS-21 register summary
    got, last = {}, None
    for line in block.splitlines():
        m = re.search(r"ldi\s+r24, 0x([0-9A-Fa-f]+)", line)
        if m:
            last = int(m.group(1), 16)
        m = re.search(r"out\s+0x([0-9A-Fa-f]+), r(1|24)\b", line)
        if m:
            got[int(m.group(1), 16)] = 0 if m.group(2) == "1" else last
    regs = init_bytes()
    for name, addr in io.items():
        assert got.get(addr) == regs[name], (name, got.get(addr), regs[name])
