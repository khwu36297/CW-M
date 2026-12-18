"""pytest suite for the cw_tx schematic.

Run from C:\\CW:  py -m pytest hardware/cw_tx -q -p no:anyio
Tests that need kicad-cli or the KiCad symbol libraries are skipped when they are missing.
"""
from __future__ import annotations

import copy
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import check_netlist  # noqa: E402
import gen_schematic  # noqa: E402
import netlist_spec as spec  # noqa: E402

KICAD_CLI = Path(os.environ.get(
    "KICAD_CLI", r"C:\Users\ACER\AppData\Local\Programs\KiCad\10.0\bin\kicad-cli.exe"))
SHARE = gen_schematic.DEFAULT_SHARE
GENERATED = ["cw_tx.kicad_sch", "power.kicad_sch", "mcu_interface.kicad_sch", "pll.kicad_sch",
             "rf_chain.kicad_sch", "cw_tx.kicad_pro", "cw_tx.kicad_sym", "sym-lib-table",
             "fp-lib-table", "cw_tx.pretty/SS-23-832C.kicad_mod",
             "cw_tx.pretty/L_Murata_LQH44PN_4.0x4.0mm.kicad_mod",
             "cw_tx.pretty/TerminalBlock_Dinkle_ED350V-02P_1x02_P3.50mm.kicad_mod"]

need_libs = pytest.mark.skipif(not (SHARE / "symbols" / "Device.kicad_sym").exists(),
                               reason="KiCad symbol libraries not installed")
need_cli = pytest.mark.skipif(not KICAD_CLI.exists() and shutil.which("kicad-cli") is None,
                              reason="kicad-cli not installed")


def _cli():
    return str(KICAD_CLI) if KICAD_CLI.exists() else shutil.which("kicad-cli")


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    if not (SHARE / "symbols" / "Device.kicad_sym").exists():
        pytest.skip("KiCad symbol libraries not installed")
    out = tmp_path_factory.mktemp("sch")
    gen_schematic.build(SHARE, out)
    return out


# --- spec-only tests ---------------------------------------------------------
def test_spec_validates():
    spec.validate()
    assert len(spec.PARTS) > 150 and len(spec.NETS) > 50


def test_every_ref_is_annotated():
    for ref in spec.PARTS:
        assert re.fullmatch(r"[A-Za-z_0-9]*[0-9]", ref), ref


def test_bom_parts_have_mpn_or_tbd():
    for ref, p in spec.PARTS.items():
        if not p["in_bom"]:
            continue
        assert p["MPN"], ref
        assert p["Status"] in ("PROPOSED", "TBD"), ref
        if p["MPN"].startswith("TBD") or p["ES_PN"].startswith("TBD"):
            assert p["Status"] == "TBD", f"{ref}: TBD part number but status {p['Status']}"


def test_firmware_pin_map_matches_nano():
    nano = next(r for r, p in spec.PARTS.items() if p["lib_id"] == "MCU_Module:Arduino_Nano_v3.x")
    pin_net = {n.split(".")[1]: net for net, nodes in spec.NETS.items() for n in nodes if n.startswith(nano + ".")}
    expected = {"D13": "SPI_CLK", "D11": "SPI_DATA", "D10": "LE", "D9": "CE", "D2": "LD_5V", "A0": "MUXOUT_5V",
                "D3": "ENV_PWM", "D4": "KEY_GATE", "D5": "KEY_REF", "D7": "STATUS_LED", "D8": "RF_ARM"}
    # Nano v3 symbol: D0..D13 -> pins 2,1,5..16 ; A0 -> 19
    sym_pin = {f"D{i}": str(i + 3) for i in range(2, 14)}
    sym_pin["A0"] = "19"
    for sig, net in expected.items():
        assert spec.NANO_PIN_MAP[sig] == (sym_pin[sig], net)
        assert pin_net.get(sym_pin[sig]) == net, sig


def test_firmware_config_agrees():
    cfg = ROOT / "firmware" / "cw_tx" / "config.h"
    if not cfg.exists():
        pytest.skip("firmware config.h not present")
    text = cfg.read_text(encoding="utf-8")
    defs = dict(re.findall(r"#define\s+(PIN_\w+)\s+(A?\d+)", text))
    want = {"PIN_CLK": "D13", "PIN_DATA": "D11", "PIN_LE": "D10", "PIN_CE": "D9", "PIN_LD": "D2",
            "PIN_MUXOUT": "A0", "PIN_ENV_PWM": "D3", "PIN_KEY_GATE": "D4", "PIN_KEY_REF": "D5",
            "PIN_LED": "D7", "PIN_RF_ARM": "D8"}
    for k, sig in want.items():
        v = defs[k]
        assert (v if v.startswith("A") else f"D{v}") == sig, k


def test_safe_state_pulldowns():
    """HW-FW-1: CE, LE (both sides), KEY_GATE, ENV_PWM, LD_5V, MUXOUT_5V each have a resistor to GND."""
    for net in ("CE", "CE_3V3", "LE", "LE_3V3", "KEY_GATE", "ENV_PWM", "LD_5V", "MUXOUT_5V"):
        found = False
        for node in spec.NETS[net]:
            ref, pin = node.split(".")
            p = spec.PARTS[ref]
            if p["lib_id"] == "Device:R":
                other = f"{ref}.{'2' if pin == '1' else '1'}"
                found |= other in spec.NETS["GND"]
        assert found, net


def test_loop_filter_topology():
    def between(ref):
        return sorted(net for net, nodes in spec.NETS.items() for n in nodes if n.split(".")[0] == ref)
    assert spec.PARTS["R_LF2"]["value"] == "232" and spec.PARTS["R_LF3"]["value"] == "1.62k"
    assert between("R_LF2") == ["CPOUT", "LF_C2"]
    assert between("R_LF3") == ["CPOUT", "VTUNE"]
    assert between("C_LF3") == ["GND", "VTUNE"]
    assert between("C_LF11") == between("C_LF12") == ["CPOUT", "GND"]
    assert between("C_LF21") == between("C_LF22") == ["GND", "LF_C2"]
    assert "U_PLL1.7" in spec.NETS["CPOUT"] and "U_PLL1.20" in spec.NETS["VTUNE"]


def test_rf_chain_order():
    """RF1 -> BPF -> RF2 -> pad -> RF3 -> switch -> RF4 -> PA -> RF4P -> LPF -> RF5 -> J_ANT."""
    assert "C_OUT1.2" in spec.NETS["RF1"] and "C_BPF01.1" in spec.NETS["RF1"]
    assert "C_BPF34.2" in spec.NETS["RF2"] and "R_PAD2.1" in spec.NETS["RF2"]
    assert "R_PAD2.2" in spec.NETS["RF3"] and "C_SW1.1" in spec.NETS["RF3"]
    assert "C_SW9.2" in spec.NETS["RF4"] and "C_PAIN1.1" in spec.NETS["RF4"]
    assert "C_PAOUT1.2" in spec.NETS["RF4P"] and "L_LPF2.1" in spec.NETS["RF4P"]
    assert sorted(spec.NETS["RF5"]) == sorted(["L_LPF6.2", "C_LPF7.1", "J_ANT1.1"])


def test_power_domains_separate():
    """3V3_RF feeds only the ADF4351, TCXO and their passives (power_tree option C)."""
    for node in spec.NETS["3V3_RF"]:
        ref = node.split(".")[0]
        assert spec.PARTS[ref]["sheet"] in ("pll", "power"), node
        if spec.PARTS[ref]["sheet"] == "power":
            assert ref.startswith(("U_LDO_RF", "C_RFO", "TP_3V3_RF")), node
    for a in ("3V3_RF", "3V3_LOGIC", "3V3_PA", "5V0"):
        for b in ("3V3_RF", "3V3_LOGIC", "3V3_PA", "5V0"):
            if a < b:
                assert not set(spec.NETS[a]) & set(spec.NETS[b])


# --- generator / KiCad tests -------------------------------------------------
@need_libs
def test_generator_deterministic(built, tmp_path):
    gen_schematic.build(SHARE, tmp_path)
    for name in GENERATED:
        assert (built / name).read_bytes() == (tmp_path / name).read_bytes(), name


@need_libs
def test_committed_files_are_current(built):
    for name in GENERATED:
        assert (HERE / name).read_bytes() == (built / name).read_bytes(), f"{name} is stale: re-run gen_schematic.py"


@need_cli
@need_libs
def test_erc_zero_errors(built, tmp_path):
    out = tmp_path / "erc.json"
    subprocess.run([_cli(), "sch", "erc", "--severity-all", "--format", "json", "-o", str(out),
                    str(built / "cw_tx.kicad_sch")], check=True, capture_output=True)
    rep = json.loads(out.read_text(encoding="utf-8"))
    viol = [v for s in rep["sheets"] for v in s["violations"]]
    errors = [v for v in viol if v["severity"] == "error"]
    assert not errors, errors
    # documented warnings only: U_LVL unused A5..A8 (bidirectional) tied to the PWR_FLAG'd GND net
    for v in viol:
        assert v["type"] == "pin_to_pin", v
        assert any(re.search(r"U_LVL1 Pin [6-9] ", i["description"]) for i in v["items"]), v
    assert len(viol) == 4


@need_cli
@need_libs
def test_netlist_matches_spec(built, tmp_path):
    net = tmp_path / "cw_tx.net"
    subprocess.run([_cli(), "sch", "export", "netlist", "--format", "kicadsexpr", "-o", str(net),
                    str(built / "cw_tx.kicad_sch")], check=True, capture_output=True)
    res = check_netlist.compare(net)
    assert res["result"] == "PASS", res["errors"][:10]
    # the checker must detect a deliberate mismatch
    saved = copy.deepcopy(spec.NETS)
    try:
        spec.NETS["VTUNE"] = [n for n in spec.NETS["VTUNE"] if not n.startswith("C_LF3")]
        bad = check_netlist.compare(net)
        assert bad["result"] == "FAIL"
    finally:
        spec.NETS.clear()
        spec.NETS.update(saved)


def test_key_gate_clamp_and_uvlo_pinout():
    """KEY_GATE forces key-off via D_KG1; LP3470 wired per TI SNVS003G p.3; EN pull-up within 0.68-68 kOhm."""
    assert "D_KG1.2" in spec.NETS["VCTL"] and "D_KG1.1" in spec.NETS["KEY_GATE"]
    assert {"U_UVLO1.3", "U_UVLO1.4"} <= set(spec.NETS["VIN_SYS"])
    assert "U_UVLO1.5" in spec.NETS["BOOST_EN"] and "U_UVLO1.1" in spec.NETS["UVLO_SRT"]
    assert "U_BOOST1.1" in spec.NETS["BOOST_EN"]
    assert spec.PARTS["R_EN1"]["value"] == "10k"
    for k in range(1, 5):
        assert spec.PARTS[f"C_OUT{k}"]["MPN"] == "0805N102J500CT"


def test_dr005_battery_path_dnp():
    """DR-005 (owner, 2026-12-16): Configuration A provisional; battery-path parts are DNP, still drawn."""
    import netlist_spec as spec
    dnp = sorted(r for r, p in spec.PARTS.items() if p.get("dnp"))
    assert dnp == sorted(spec.DR005_DNP) == ["BH1", "F1", "F2", "Q_REV2", "R_QREV2"]
    for r in dnp:   # drawn and connected, only not fitted
        assert any(n.startswith(r + ".") for nodes in spec.NETS.values() for n in nodes), r
    sch = (HERE / "power.kicad_sch").read_text(encoding="utf-8")
    assert sch.count("(dnp yes)") == len(dnp)


# --- S1-F1 (owner Message 11 item 1): switch-position connectivity from footprint geometry ------------
# DS-16 (JIALONG 11-SS-23-832C rev A0) CIRCUIT view: 2 rows x 4 contacts; the slider of each pole bridges two
# ADJACENT contacts of its row. Knob position k (1 = BENCH, 2 = OFF, 3 = BATT) bridges contacts k and k+1,
# counted along the row from the contact-1 end. The sequence itself still needs a continuity test of a sample.
EXPECTED_POSITIONS = {"BENCH": {"VIN_BENCH_OV", "VIN_SYS"}, "OFF": {"VIN_SYS"}, "BATT": {"VIN_SYS", "VBAT_PROT"}}


def _kicad_mod_pads(path):
    from kicad_sexpr import find, find_all, parse
    root = parse(Path(path).read_text(encoding="utf-8"))[0]
    return {str(p[1]): (float(find(p, "at")[1]), float(find(p, "at")[2])) for p in find_all(root, "pad")}


def switch_positions(pads, pin_net):
    """position -> set of nets joined by the slider, using the physical pad rows of a footprint."""
    rows = {}
    for num, (x, y) in pads.items():
        rows.setdefault(round(y, 3), []).append((x, num))
    out = {}
    for k, name in enumerate(("BENCH", "OFF", "BATT")):
        joined = set()
        for row in rows.values():
            row.sort()
            a, b = row[k][1], row[k + 1][1]
            joined |= {pin_net[a], pin_net[b]}
        out[name] = joined
    return out


def _s1_pin_net():
    import netlist_spec as spec
    return {n.split(".")[1]: net for net, nodes in spec.NETS.items() for n in nodes if n.startswith("S1.")}


def test_s1_footprint_switch_positions():
    import netlist_spec as spec
    assert spec.PARTS["S1"]["footprint"] == "cw_tx:SS-23-832C"
    pads = _kicad_mod_pads(HERE / "cw_tx.pretty" / "SS-23-832C.kicad_mod")
    assert len(pads) == 8
    got = switch_positions(pads, _s1_pin_net())
    assert got == EXPECTED_POSITIONS, got
    assert not any({"VIN_BENCH_OV", "VBAT_PROT"} <= v for v in got.values())   # sources never bridged
    xs = sorted({round(x, 3) for x, _ in pads.values()})
    ys = sorted({round(y, 3) for _, y in pads.values()})
    assert [round(b - a, 3) for a, b in zip(xs, xs[1:])] == [6.5, 6.5, 6.5]      # DS-16 pitch
    assert round(ys[1] - ys[0], 3) == 8.2                                        # DS-16 row spacing


@need_libs
def test_placeholder_footprint_would_fail():
    """The old PinHeader_2x04 placeholder (S1-F1) must be caught by the position check."""
    pads = _kicad_mod_pads(SHARE / "footprints" / "Connector_PinHeader_2.54mm.pretty"
                           / "PinHeader_2x04_P2.54mm_Vertical.kicad_mod")
    # the header's physical rows run along y; transpose so a "row" is a column of the header
    got = switch_positions({k: (y, x) for k, (x, y) in pads.items()}, _s1_pin_net())
    assert got != EXPECTED_POSITIONS
    assert "VIN_BENCH_OV" in got["OFF"] or any({"VIN_BENCH_OV", "VBAT_PROT"} <= v for v in got.values())


# --- Critical-net review (WO-B note): datasheet requirements checked on the KiCad-exported netlist -----------
def test_critical_nets_all_pass():
    import critical_nets
    rows, fails = critical_nets.run()
    assert len(rows) == 21          # + bench OVP cut-off (ECR-016)
    assert fails == 0, [r for r in rows if r[3] != "PASS"]


def test_critical_nets_detect_a_wrong_value(monkeypatch):
    """Negative test: the checks must fail when a datasheet-critical value or connection is wrong."""
    import critical_nets as cn
    comps = {k: dict(v) for k, v in cn.COMPS.items()}
    rset = [r for r in cn.parts_on("RSET", "R")][0]
    comps[rset]["value"] = "4.7k"                                # wrong ICP
    pin2net = dict(cn.PIN2NET)
    pin2net["U_PLL1.33"] = "PLL_TEMP"                           # exposed pad not on GND
    monkeypatch.setattr(cn, "COMPS", comps)
    monkeypatch.setattr(cn, "PIN2NET", pin2net)
    rows, fails = cn.run()
    failed = {r[0] for r in rows if r[3] != "PASS"}
    assert "RSET" in failed and "GND (ADF4351)" in failed


def test_project_footprints_match_drawings():
    """LQH44PN land (Murata JELF243A_0190B-01 p.7) and ED350V (DINKLE drawing): pad geometry."""
    lq = _kicad_mod_pads(HERE / "cw_tx.pretty" / "L_Murata_LQH44PN_4.0x4.0mm.kicad_mod")
    assert round(lq["2"][0] - lq["1"][0], 3) == round(1.50 + 1.45, 3)      # gap 1.50 + land width 1.45
    ed = _kicad_mod_pads(HERE / "cw_tx.pretty" / "TerminalBlock_Dinkle_ED350V-02P_1x02_P3.50mm.kicad_mod")
    assert round(ed["2"][0] - ed["1"][0], 3) == 3.5
    import netlist_spec as spec
    assert spec.PARTS["L_BOOST1"]["footprint"] == "cw_tx:L_Murata_LQH44PN_4.0x4.0mm"
    assert spec.PARTS["J_BENCH1"]["footprint"] == "cw_tx:TerminalBlock_Dinkle_ED350V-02P_1x02_P3.50mm"
    assert spec.PARTS["J_BENCH1"]["MPN"] == "ED350V-02P"


def test_bom_generated_and_es_only():
    """bom/bom_from_schematic.* are current and every fitted line has an ES P/N (ADF4351: ECR-002)."""
    import importlib.util
    spec_ = importlib.util.spec_from_file_location("gen_bom", HERE.parents[1] / "tools" / "gen_bom.py")
    gb = importlib.util.module_from_spec(spec_)
    spec_.loader.exec_module(gb)
    assert gb.main(["--check"]) == 0


def test_bom_single_source_cannot_diverge():
    """ECR-023 (owner Message 28 item 1): bom/bom.csv is generated and byte-identical to bom_from_schematic.csv; the
    hand-written list is frozen as DEPRECATED and its shared MPNs carry the same ES P/N; open items are generated."""
    import importlib.util
    root = HERE.parents[1]
    spec_ = importlib.util.spec_from_file_location("gen_bom", root / "tools" / "gen_bom.py")
    gb = importlib.util.module_from_spec(spec_)
    spec_.loader.exec_module(gb)
    norm = lambda p: (root / p).read_bytes().replace(b"\r\n", b"\n")      # git autocrlf may differ per file
    assert norm("bom/bom.csv") == norm("bom/bom_from_schematic.csv")
    assert gb.legacy_check(gb.lines()) == []
    assert (root / "bom/legacy/bom_manual_M2_DEPRECATED.csv").read_text(encoding="utf-8").startswith("# DEPRECATED")
    assert "OPEN:" in (root / "bom/bom_open_items.md").read_text(encoding="utf-8")
