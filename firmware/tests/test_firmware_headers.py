"""(a) Generated firmware headers match the calculation modules / outputs, and firmware sources do
not hand-code register or Morse data. Run from C:\\CW:  py -m pytest firmware/tests -q -p no:anyio"""
import json
import re

import pytest

import adf4351_registers as adf
import gen_headers
import morse_timing as mt
import scheduler_model as sm
from params import P

ROOT = gen_headers.ROOT
SKETCH = gen_headers.SKETCH
OUT = ROOT / "calculations" / "output"


def test_generated_headers_are_up_to_date():
    for path, text in gen_headers.outputs().items():
        assert path.exists(), f"{path.name} missing - run py firmware/tools/gen_headers.py"
        assert path.read_text(encoding="utf-8") == text, f"{path.name} out of date - regenerate"


def test_calculation_outputs_not_stale():
    assert gen_headers.cross_check_outputs() == []


# ---------------------------------------------------------------- ADF4351
def test_adf_header_matches_register_calculation():
    h = sm.load_adf()["regs"]
    on = adf.build_registers(adf.config_from_parameters(rf_enable=1))
    off = adf.build_registers(adf.config_from_parameters(rf_enable=0))
    for k in ("R0", "R1", "R2", "R3", "R5"):
        assert h[k] == on[k]
    assert h["R4_RF_ON"] == on["R4"]
    assert h["R4_RF_OFF"] == off["R4"]


def test_adf_header_matches_json_output_if_present():
    j = OUT / "adf4351_registers.json"
    if not j.exists():
        pytest.skip("calculations/output/adf4351_registers.json not generated")
    d = json.loads(j.read_text(encoding="utf-8"))
    h = sm.load_adf()["regs"]
    for k in ("R0", "R1", "R2", "R3", "R5"):
        assert h[k] == int(d["registers_hex"][k], 16)
    assert h["R4_RF_ON"] == int(d["registers_hex"]["R4"], 16)
    assert h["R4_RF_OFF"] == int(d["safe_test_mode_R4_rf_disabled"], 16)


def test_adf_init_sequence_write_order_and_safe_r4():
    a = sm.load_adf()
    assert a["init_seq_names"] == ["R5", "R4_RF_OFF", "R3", "R2", "R1", "R0"]
    assert [w & 7 for w in a["init_seq"]] == [5, 4, 3, 2, 1, 0]
    r = a["regs"]
    assert r["R4_RF_ON"] ^ r["R4_RF_OFF"] == 1 << 5          # only RF enable differs
    assert not (r["R4_RF_OFF"] >> 5) & 1                     # safe word: RF output disabled
    assert (r["R4_RF_ON"] >> 10) & 1 and (r["R4_RF_OFF"] >> 10) & 1   # MTLD set
    # fixed output power (DB4:3) identical in both words and equal to the parameter
    assert (r["R4_RF_ON"] >> 3) & 3 == (r["R4_RF_OFF"] >> 3) & 3 == \
        adf.OUTPUT_POWER_CODES[int(P("synthesizer", "rf_output_power_setting_dBm"))]
    # lock detect routed: R5 LD pin = digital LD, R2 MUXOUT = digital LD
    assert (r["R5"] >> 22) & 3 == adf.LD_PIN["digital-LD"]
    assert (r["R2"] >> 26) & 7 == adf.MUXOUT["digital-LD"]


# ---------------------------------------------------------------- Morse
def test_morse_header_matches_golden_sequence():
    m = sm.load_morse()
    msg = P("cw", "message")
    assert m["message"] == msg == "DE INSTED HELLO K"
    assert m["seq"] == [tuple(e) for e in mt.schedule(msg)]
    assert m["count"] == len(m["seq"])
    assert m["total_units"] == 129 == sum(u for _, u in m["seq"])
    assert m["key_down_units"] == 57 == sum(u for s, u in m["seq"] if s)
    g = mt.golden()
    assert m["sha"] == g["sequence_sha256"] == sm.sequence_sha256(m["seq"])
    assert m["wpm_default"] == 20 and m["wpm_max"] == 60


def test_morse_header_matches_golden_json_if_present():
    j = OUT / "morse_golden_20wpm.json"
    if not j.exists():
        pytest.skip("golden JSON not generated")
    d = json.loads(j.read_text(encoding="utf-8"))
    m = sm.load_morse()
    assert m["seq"] == [tuple(e) for e in d["sequence_units"]]
    assert m["sha"] == d["sequence_sha256"]


def test_morse_header_decodes_back_to_message():
    """Independent decode of the firmware table (tests every letter and the space handling)."""
    rev = {v: k for k, v in mt.MORSE.items()}
    words, word, sym = [], [], ""
    for s, u in sm.load_morse()["seq"] + [(0, 7)]:
        if s:
            assert u in (1, 3)
            sym += "." if u == 1 else "-"
        elif u == 1:
            continue
        else:
            assert u in (3, 7)
            word.append(rev[sym])
            sym = ""
            if u == 7:
                words.append("".join(word))
                word = []
    assert " ".join(words) == "DE INSTED HELLO K"


def test_no_trailing_intra_gap_and_alternation():
    seq = sm.load_morse()["seq"]
    assert seq[0][0] == 1 and seq[-1][0] == 1
    assert all(a[0] != b[0] for a, b in zip(seq, seq[1:]))


# ---------------------------------------------------------------- source hygiene / pin map
SOURCES = [p for p in SKETCH.iterdir() if p.suffix in (".ino", ".cpp", ".h")
           and p.name not in ("adf4351_regs.h", "morse_table.h", "envelope_table.h")]


def _src(name):
    return (SKETCH / name).read_text(encoding="utf-8")


def test_no_hand_coded_register_words_or_morse_data():
    words = {f"{v:08X}" for v in sm.load_adf()["regs"].values()}
    for p in SOURCES:
        t = p.read_text(encoding="utf-8").upper()
        for w in words:
            assert w not in t, f"{p.name} hand-codes register word {w}"
        assert not re.search(r"0X[0-9A-F]{8}", t), f"{p.name} contains a 32-bit hex literal"
        if p.name != "config.h":
            assert "DE INSTED" not in t


def test_pin_map_consistent_and_no_spi_conflict():
    d = sm.parse_defines(SKETCH / "config.h")
    # Arduino Nano pin -> (port, bit)
    nano = {2: ("D", 2), 3: ("D", 3), 4: ("D", 4), 5: ("D", 5), 7: ("D", 7), 8: ("B", 0), 9: ("B", 1), 10: ("B", 2)}
    pairs = {"PIN_LD": ("LD_PINR", "LD_BIT"), "PIN_ENV_PWM": ("ENV_PORT", "ENV_BIT"),
             "PIN_KEY_GATE": ("GATE_PORT", "GATE_BIT"), "PIN_KEY_REF": ("KEYREF_PORT", "KEYREF_BIT"),
             "PIN_LED": ("LED_PORT", "LED_BIT"), "PIN_RF_ARM": ("ARM_PINR", "ARM_BIT"),
             "PIN_CE": ("CE_PORT", "CE_BIT"), "PIN_LE": ("LE_PORT", "LE_BIT")}
    used = []
    for pin, (reg, bit) in pairs.items():
        n = int(d[pin])
        used.append(n)
        port, b = nano[n]
        assert d[reg].endswith(port), (pin, d[reg])
        assert int(d[bit]) == b, pin
    assert int(d["PIN_DATA"]) == 11 and int(d["PIN_CLK"]) == 13 and int(d["PIN_LE"]) == 10
    used += [11, 13]
    assert len(used) == len(set(used)), "pin used twice"
    others = set(used) - {10, 11, 13}
    assert not others & {0, 1, 10, 11, 12, 13}, "non-SPI signal on SPI/UART pin"
    assert int(d["PIN_ENV_PWM"]) == 3        # OC2B; OC2A would be D11 = MOSI


def test_timer2_oc2a_never_connected():
    for p in SOURCES:
        code = sm._strip_comments(p.read_text(encoding="utf-8"))
        assert "COM2A" not in code, f"{p.name} touches OC2A (D11 = SPI MOSI)"


def test_fail_safe_structure():
    hal, ino, drv, cfg = _src("cw_hal.cpp"), _src("cw_tx.ino"), _src("adf4351.cpp"), _src("config.h")
    assert 'section(".init3")' in hal and "wdt_disable()" in hal
    body = ino.split("void setup() {", 1)[1]
    assert body.strip().startswith("hal_outputs_safe();"), "setup() must start with the safe state"
    # RF-on word appears exactly once, in the non-safe branch of adf_rf_enable()
    assert drv.count("ADF4351_R4_RF_ON)") == 1
    i_on = drv.index("adf_write(ADF4351_R4_RF_ON)")
    assert drv.rfind("#if CW_FORCE_SAFE_TEST", 0, i_on) < drv.rfind("#else", 0, i_on)
    assert "if (safe_mode) return false;" in drv
    for p in SOURCES:
        assert "ADF4351_R4_RF_ON" not in p.read_text(encoding="utf-8") or p.name == "adf4351.cpp"
    # RF enable only after lock-detect stability in WAIT_LOCK
    wl = ino.split("case ST_WAIT_LOCK:", 1)[1].split("case ST_READY:", 1)[0]
    assert wl.index("CW_LOCK_STABLE_TICKS") < wl.index("adf_rf_enable")
    # ISR lock-loss path drives CE low and turns outputs off
    isr = hal.split("ISR(TIMER1_COMPA_vect)", 1)[1].split("\n}\n", 1)[0]
    assert "CE_PORT &= " in isr and "outputs_off_isr();" in isr and "FAULT_LOCK_LOST" in isr
    # serial default off; WPM limit enforced at compile time
    assert re.search(r"#define CW_SERIAL_STATUS 0\b", cfg)
    assert "CW_WPM <= MORSE_WPM_MAX && CW_WPM <= 60" in cfg
    with pytest.raises(ValueError):
        mt.dot_ms(61)
