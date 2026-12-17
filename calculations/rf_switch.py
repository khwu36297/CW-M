"""RF keying switch / shaped attenuator study (the scored "one other designed block").

Status: CALCULATED (lumped ABCD / scikit-rf networks, quasi-static diode equations and a
behavioural envelope-driver model). NOT SIMULATED (no circuit simulator installed), NOT MEASURED.

Constraint: Electronic Source (ES) is the only supplier. No PIN diode (BAR64/BAP64) is listed;
1N4148 / 1N4148W (Diotec) are. A 1N4148 is a fast *switching* diode: its minority-carrier
lifetime is nanoseconds, so at 146.85 MHz it is NOT in the PIN "linear resistor" regime
(f >> 1/(2 pi tau)) at low bias. This module quantifies that and designs around it:
  * keep the RF level at the switch low (select-on-test pad in front of it),
  * bias the ON series diode at >= ~2.5x the RF peak current,
  * put the shunt diodes on the input/output nodes (pi) so the OFF series diode sees tiny RF,
  * pre-distort the firmware envelope table against the (measured) attenuation curve,
  * let the following LPF remove the harmonics the diodes create.

Options compared: (a) series-shunt 1N4148W, (b) SKY13373-460LF switch IC (not modelled -
datasheet values not read), (c) 2SC3355 stage keyed by bias (re-uses pa_study's conceptual
model), (d) T / pi / double-pi 1N4148W attenuators. PROPOSED: (d) pi or double pi - see
proposed_switch_metrics().

Diode model (per element):  Z = Rb + jwLs + ( Rj(I) || 1/(jwCj) ),  Rj = K / I_mA**x.
For a junction diode in the quasi-static limit K ~ n*VT*1000 (ohm*mA) and x = 1.
All K, x, Rb, Cj, Ls, Is, n, tau values are ASSUMED ranges - the Diotec 1N4148W datasheet
must be read (C_D, t_rr, V_F curve) and the RF resistance vs bias measured with a VNA.

Revision P0.2 (2026-12-16, ES re-tune - reports/switch_pa_es_retune.md):
  * every driver part is an ES-stocked value (bom/es_stock_check_2026-12-16.md + listings fetched
    2026-12-16): RC-RC re-scaled to R1/C1 330 ohm / 470 nF, Ra/C2 2.2 k / 330 nF (corner ~1.03 kHz,
    >= 70 dB at 62.5 kHz), level shift Rb/Rc = 2.2 k / 1.0 k, Q2 reference 1.2 k / 680,
    Re = 10 ohm, tail RT = 49.9 ohm, steering pair MMBT2222A (onsemi MMBT2222ALT1G);
  * operating point lowered so Q1 keeps V_CE >= ~1.5 V at key-ON (was 0.86 V simulated);
  * base current of the pair is modelled (finite beta, Thevenin source resistance of each base);
  * the OFF shunt diodes are REVERSE-BIASED in key-ON: their anode nodes (A, M, B) are fed from
    V_SH = V_A - 2 x 1N4148W drops (bleed 1.0 k), the series string from V_A via a new A' island,
    so the 4.7 k cathode pull-ups hold the shunt junctions at about -1.3 V (suppresses varactor H2);
  * RFCs are the ES-stocked Murata LQW2BASR56J00L 560 nH (SRF 270 MHz, 230 mA, DCR 1.9 ohm); the
    470 nH LQW18AN-class part assumed before is not stocked.

Run:  py calculations/rf_switch.py
"""
from __future__ import annotations

import json
import math

import numpy as np
import skrf as rf
from scipy import signal
from scipy.special import wrightomega

from morse_timing import dot_ms, schedule
from params import P, ensure_output_dir, revision

F0 = P("carrier", "f_carrier_Hz")
Z0 = 50.0
VT = 0.025852
W0 = 2 * np.pi * F0

# --------------------------------------------------------------------------- ASSUMED device data
DIODE_1N4148W = {   # ASSUMED corners; K in ohm*mA^x, Cj at ~0 V bias, Ls = package + via
    "best":    dict(K=30.0, x=1.0, Rb=0.6, Cj=1.0e-12, Ls=0.6e-9, Is=1.0e-9, n=1.7),
    "nominal": dict(K=45.0, x=1.0, Rb=1.0, Cj=2.0e-12, Ls=1.0e-9, Is=2.7e-9, n=1.8),
    "worst":   dict(K=55.0, x=0.9, Rb=2.0, Cj=4.0e-12, Ls=1.5e-9, Is=5.0e-9, n=2.0),
}
CJ_VJ, CJ_M = 0.75, 0.33          # junction-capacitance grading (same as the SPICE cards), ASSUMED
PIN_REFERENCE = dict(K=20.0, x=0.9, Rb=0.5, Cj=0.25e-12, Ls=1.0e-9)   # generic PIN, NOT on ES (comparison)
TAU_1N4148_ASSUMED_s = (2e-9, 4e-9, 10e-9, 20e-9)   # effective carrier lifetime range, ASSUMED
TAU_PIN_ASSUMED_s = 1e-6
# RFC = Murata LQW2BASR56J00L (ES 0160-0958-7): 560 nH +/-5 %, SRF 270 MHz, 230 mA, DCR 1.9 ohm per the
# ES listing; Q at f0 is ASSUMED 25 (datasheet Q curve not read). DC block / bypass = 1 nF C0G 0805
# (Walsin 0805N102J500CT, ES 0328-0182-8), ESL ASSUMED 0.6 nH.
PASSIVE = dict(C_blk=1e-9, C_esl=0.6e-9, L_rfc=560e-9, rfc_Q=25.0, rfc_srf=270e6, rfc_dcr=1.9)
PASSIVE_P01 = dict(C_blk=1e-9, C_esl=0.6e-9, L_rfc=470e-9, rfc_Q=30.0, rfc_srf=600e6, rfc_dcr=2.0)  # superseded
COUPLING_FLOOR_dB = 60.0          # ASSUMED layout/radiation leakage ceiling around the switch
KEY_OFF_TARGET_dBc = -50.0        # PROPOSED (keying_trade_study.md), needs TA agreement
ISO_MARGIN_dB = 6.0

# PROPOSED envelope driver, revision P0.2 (all values ES-stocked; see report for schematic)
DRIVER = dict(
    V5=5.0,            # Nano / 5 V rail; PWM swing and reference divider are ratiometric to it
    pwm_hz=62_500.0,   # Timer2 fast PWM on D3 (OC2B) per firmware/cw_tx/config.h
    tick_hz=4000.0, ramp_ticks=20, full_scale=255,
    R1=330.0, C1=470e-9,          # stage 1 (re-scaled: no 680 nF at ES; 470 nF X7R 0805 is stocked)
    Ra=2200.0, Rb=2200.0, Rc=1000.0, C2=330e-9,  # stage 2 + level shift (Rb to 5 V, Rc to GND)
    Rr1=1200.0, Rr2=680.0,        # Q2 base reference divider from 5 V -> 1.809 V (ratiometric)
    Re=10.0, RT=49.9,  # NPN steering pair degeneration and tail resistor to GND
    VBE10mA=0.690,     # MMBT2222A (Diodes Inc. GP card, Qucs-S Transistors.lib): IS 25.4 fA -> 0.690 V @ 10 mA
    beta=230.0,        # same card at ~25 mA (BF 274 with IKF 0.121 A roll-off); hFE spread ASSUMED 100-300
    R_pu=4700.0,       # cathode-island pull-ups to V_A
    n_vsh_diodes=2, R_bleed=1000.0,   # V_SH = V_A - 2 x 1N4148W, bleed 1.0 k to GND (shunt-anode feed)
)
DRIVER_P01 = dict(DRIVER, R1=330.0, C1=680e-9, Ra=1000.0, C2=330e-9, Rb=1100.0, Rc=1100.0, Rr1=680.0, Rr2=680.0, Re=22.0, RT=75.0,
                  VBE10mA=0.75, beta=1e12, n_vsh_diodes=0)   # superseded P0.1 driver, kept for comparison
IT_NOMINAL_mA = 20.0

# ES-stocked parts for the P0.2 switch + driver (evidence: bom/es_stock_check_2026-12-16.md (S) or
# ES listing pages fetched 2026-12-16 for this re-tune (F)). Stock = total real-time stock that day.
ES_PARTS_SWITCH = [
    # refdes, qty, function, value, MPN (Mfr), ES P/N, stock, evidence
    ("D_SW1-5, D_SH1-2", 7, "switch diodes (5) + V_SH dropper (2)", "1N4148W", "1N4148W (Diotec)", "1998-0041-6", 3690, "S/es_availability"),
    ("Q_SW1-2", 2, "steering pair", "NPN 40 V 0.6 A", "MMBT2222ALT1G (onsemi)", "0235-0237-0", 61228, "S"),
    ("L_SW1-6", 6, "RF chokes (A<-V_SH, A'<-V_A, M<-V_SH, M'-M'' stack, B'->Q1, B<-V_SH)", "560 nH", "LQW2BASR56J00L (Murata)", "0160-0958-7", 3601, "S"),
    ("C_SW blocks/bypass", 11, "DC blocks + RF bypass", "1 nF C0G 0805", "0805N102J500CT (Walsin)", "0328-0182-8", 34963, "S"),
    ("C_SW_LF", 2, "V_SH / V_A LF bypass", "10 nF X7R 0603", "CL10B103KB8NNNC (Samsung)", "0082-0223-8", 142262, "S"),
    ("C_D1", 1, "filter C1", "470 nF X7R 0805 50 V", "0805B474K500CT (Walsin)", "0328-0144-2", 75879, "S"),
    ("C_D2", 1, "filter C2", "330 nF X7R 0805 50 V", "0805B334K500CT (Walsin)", "0328-0205-4", 168488, "S"),
    ("R_D1", 1, "filter R1", "330 ohm 1 % 0603", "0603WAF3300T5E (Royalohm)", "0150-2825-4", 45508, "F"),
    ("R_Rr2", 1, "Q2 ref bottom", "680 ohm 1 % 0603", "0603WAF6800T5E (Royalohm)", "0150-3281-2", 32465, "F"),
    ("R_Da, R_Db", 2, "filter Ra; level shift to 5 V", "2.2 k 1 % 0603", "0603WAF2201T5E (Royalohm)", "0150-2233-2", 27025, "F"),
    ("R_Dc", 1, "level shift to GND", "1.0 k 1 % 0603", "0603WAF1001T5E (Royalohm)", "0150-2454-3", 238100, "S"),
    ("R_Rr1", 1, "Q2 ref top", "1.2 k 1 % 0603", "0603WAF1201T5E (Royalohm)", "0150-3845-2", 107082, "S"),
    ("R_E1-2", 2, "emitter degeneration", "10 ohm 1 % 0603", "0603WAF100JT5E (Royalohm)", "0150-2826-7", 28739, "F"),
    ("R_T", 1, "tail", "49.9 ohm 1 % 0603", "0603WAF499JT5E (Royalohm)", "0150-4273-8", 57048, "S"),
    ("R_BAL2,3,5", 3, "shunt ballast", "22 ohm 1 % 0603", "0603WAF220JT5E (Royalohm)", "0150-3053-6", 15412, "S"),
    ("R_PU1-5", 5, "island / cathode pull-ups", "4.7 k 1 % 0603", "0603WAF4701T5E (Royalohm)", "0150-3222-1", 36263, "S"),
    ("R_BLEED", 1, "V_SH bleed", "1.0 k 1 % 0603", "0603WAF1001T5E (Royalohm)", "0150-2454-3", 238100, "S"),
]


# --------------------------------------------------------------------------- element models
def diode_z(f, i_mA, d: dict):
    """Small-signal diode impedance; broadcasts over f and i_mA."""
    w = 2 * np.pi * np.asarray(f, float)
    i = np.asarray(i_mA, float)
    gj = np.where(i > 0, np.power(np.maximum(i, 1e-12), d["x"]) / d["K"], 0.0)
    return d["Rb"] + 1j * w * d["Ls"] + 1.0 / (gj + 1j * w * d["Cj"])


def cap_z(f, c, esl=PASSIVE["C_esl"]):
    w = 2 * np.pi * np.asarray(f, float)
    return 1 / (1j * w * c) + 1j * w * esl


def rfc_z(f, pas: dict | None = None):
    pas = PASSIVE if pas is None else pas
    w = 2 * np.pi * np.asarray(f, float)
    L = pas["L_rfc"]
    cp = 1 / ((2 * np.pi * pas["rfc_srf"]) ** 2 * L)
    rs = W0 * L / pas["rfc_Q"]
    return 1 / (1 / (rs + 1j * w * L) + 1j * w * cp)


def rfc_check(pas: dict | None = None, i_dc_mA: float = 25.0, rating_mA: float = 230.0) -> dict:
    """SRF / impedance / current margin of the RF choke at f0 and harmonics (model above)."""
    pas = PASSIVE if pas is None else pas
    z = {f"{k}f0": complex(rfc_z(k * F0, pas)) for k in (1, 2, 3)}
    return {"L_H": pas["L_rfc"], "SRF_Hz": pas["rfc_srf"], "f0_over_SRF": F0 / pas["rfc_srf"],
            "|Z|_ohm": {k: abs(v) for k, v in z.items()}, "R_ohm": {k: v.real for k, v in z.items()},
            "reactance_sign_2f0": "capacitive (above SRF)" if z["2f0"].imag < 0 else "inductive",
            "I_dc_mA": i_dc_mA, "rating_mA": rating_mA, "current_margin_x": rating_mA / i_dc_mA}


def v_sh(i_shunt_total_mA, drv: dict | None = None, d: dict | None = None):
    """Shunt-anode feed V_SH = V_A - n x V_F(1N4148W) at (shunt + bleed) current; V_A if n = 0."""
    drv = DRIVER if drv is None else drv
    d = DIODE_1N4148W["nominal"] if d is None else d
    n = drv.get("n_vsh_diodes", 0)
    if not n:
        return drv["V5"] + 0 * np.asarray(i_shunt_total_mA, float)
    i = np.asarray(i_shunt_total_mA, float) * 1e-3
    v = drv["V5"] - 1.4
    for _ in range(60):     # fixed point: bleed current depends on V_SH
        vf = d["n"] * VT * np.log((i + v / drv["R_bleed"]) / d["Is"] + 1)
        v = drv["V5"] - n * vf
    return v


def v_rev_on(drv: dict | None = None) -> float:
    """Reverse bias held on the OFF shunt junctions in key-ON (cathode pull-up at V_A, anode at V_SH)."""
    drv = DRIVER if drv is None else drv
    return float(drv["V5"] - v_sh(0.0, drv))


def shunt_state(i_each_mA, d: dict, v_rev: float | None = None, r_pu: float | None = None):
    """Bias of one shunt diode whose cathode is pulled up to V_A by R_pu while Q2 sinks i_each.
    The pull-up supplies (v_rev + V_F(i_d)) / R_pu first, so the diode carries
    i_d = i_each - (v_rev + V_F(i_d))/R_pu (>= 0); while R_pu * i_each < v_rev the junction is
    reverse-biased by v_rev - R_pu * i_each and carries no current.
    Returns (diode current mA, junction capacitance F)."""
    v_rev = v_rev_on() if v_rev is None else v_rev
    r_pu = DRIVER["R_pu"] if r_pu is None else r_pu
    i = np.asarray(i_each_mA, float) * 1e-3
    vr = np.maximum(0.0, v_rev - r_pu * i)
    lo, hi = np.zeros_like(i), np.maximum(i, 0.0)
    for _ in range(60):
        m = 0.5 * (lo + hi)
        g = m + (v_rev + d.get("n", 1.8) * VT * np.log1p(m / d.get("Is", 2.7e-9))) / r_pu - i
        hi = np.where(g > 0, m, hi)
        lo = np.where(g > 0, lo, m)
    return 0.5 * (lo + hi) * 1e3, d["Cj"] * (1 + vr / CJ_VJ) ** (-CJ_M)


def shunt_cj(i_each_mA, d: dict, v_rev: float | None = None, r_pu: float | None = None):
    return shunt_state(i_each_mA, d, v_rev, r_pu)[1]


def _abcd_series(z):
    z = np.asarray(z, complex)
    a = np.zeros(z.shape + (2, 2), complex)
    a[..., 0, 0] = 1; a[..., 1, 1] = 1; a[..., 0, 1] = z
    return a


def _abcd_shunt(y):
    y = np.asarray(y, complex)
    a = np.zeros(y.shape + (2, 2), complex)
    a[..., 0, 0] = 1; a[..., 1, 1] = 1; a[..., 1, 0] = y
    return a


# topology: list of (kind, role, rfc_count). kind 'ser'/'sh' diode elements, 'node' = RFC loading.
TOPOLOGIES = {
    "SS":  {"desc": "series-shunt (2 diodes)",
            "elems": [("ser", 1), ("node", 2), ("sh", 1)], "n_sh": 1},
    "T":   {"desc": "T: series-shunt-series (3 diodes)",
            "elems": [("ser", 1), ("node", 2), ("sh", 1), ("ser", 1)], "n_sh": 1},
    "PI":  {"desc": "pi: shunt-series-shunt (3 diodes)",
            "elems": [("node", 1), ("sh", 1), ("ser", 1), ("node", 2), ("sh", 1)], "n_sh": 2},
    "PI2": {"desc": "double pi: shunt-series-shunt-series-shunt (5 diodes)",
            # P0.2: input node A (D2 anode, fed from V_SH) and the A' island (D1 anode, fed from V_A)
            # carry 2 RFCs (the A-A' 1 nF block is treated as a short, like the inner M blocks);
            # middle node carries 3 RFCs: D1 cathode -> D4 anode stacking choke pair + D3 anode feed
            "elems": [("node", 2), ("sh", 1), ("ser", 1), ("node", 3), ("sh", 1), ("ser", 1),
                      ("node", 2), ("sh", 1)], "n_sh": 3},
}


def shunt_diode_params(i_each_mA, d: dict, v_rev: float | None = None):
    """(diode current in mA, diode dict with bias-dependent Cj) for a shunt element."""
    i_d, cj = shunt_state(i_each_mA, d, v_rev)
    return i_d, dict(d, Cj=cj)


def element_abcds(topo: str, i_ser_mA, i_sh_total_mA, d: dict, f, v_rev: float | None = None,
                  sh_is_diode_current: bool = False):
    """List of ABCD arrays (broadcast shape of f/currents) for one topology.
    Series diodes are DC-stacked (each carries i_ser); shunt diodes share i_sh_total equally
    through ballast resistors (each i_sh_total/n_sh). DC blocks at both ports. Shunt junction
    capacitance follows the key-ON reverse bias v_rev (default: DRIVER network; 0 = P0.1 bias).
    i_sh_total is the Q2 collector current (the pull-ups take their share first) unless
    sh_is_diode_current is True (e.g. SIMULATED diode currents), then it is used as is."""
    t = TOPOLOGIES[topo]
    i_each = np.asarray(i_sh_total_mA, float) / t["n_sh"]
    if sh_is_diode_current:
        vr = v_rev_on() if v_rev is None else v_rev
        i_sh = np.maximum(i_each, 0.0)
        dsh = dict(d, Cj=np.where(i_sh < 1e-3, d["Cj"] * (1 + vr / CJ_VJ) ** (-CJ_M), d["Cj"]))
    else:
        i_sh, dsh = shunt_diode_params(i_each, d, v_rev)
    out = [_abcd_series(cap_z(f, PASSIVE["C_blk"]) + 0 * np.asarray(i_ser_mA, float))]
    for kind, nr in t["elems"]:
        if kind == "ser":
            out.append(_abcd_series(diode_z(f, i_ser_mA, d)))
        elif kind == "sh":
            out.append(_abcd_shunt(1 / (diode_z(f, i_sh, dsh) + cap_z(f, PASSIVE["C_blk"]))))
        else:
            out.append(_abcd_shunt(nr / rfc_z(f) + 0 * np.asarray(i_ser_mA, float)))
    out.append(_abcd_series(cap_z(f, PASSIVE["C_blk"]) + 0 * np.asarray(i_ser_mA, float)))
    return out


def chain_s(abcds) -> dict:
    a = abcds[0]
    for b in abcds[1:]:
        a = a @ b
    A, B, C, D = a[..., 0, 0], a[..., 0, 1], a[..., 1, 0], a[..., 1, 1]
    den = A + B / Z0 + C * Z0 + D
    return {"S21": 2 / den, "S11": (A + B / Z0 - C * Z0 - D) / den, "S22": (-A + B / Z0 - C * Z0 + D) / den}


def switch_network(topo: str, i_ser_mA: float, i_sh_total_mA: float, d: dict, f) -> rf.Network:
    """scikit-rf Network built by cascading one Network per element (independent of chain_s)."""
    freq = rf.Frequency.from_f(np.asarray(f, float), unit="Hz")
    nets = [rf.Network(frequency=freq, s=rf.network.a2s(a, Z0), z0=Z0)
            for a in element_abcds(topo, i_ser_mA, i_sh_total_mA, d, f)]
    out = nets[0]
    for n in nets[1:]:
        out = out ** n
    out.name = f"switch_{topo}"
    return out


def db(x):
    return 20 * np.log10(np.maximum(np.abs(x), 1e-15))


def with_floor_db(s21_db, floor_dB=COUPLING_FLOOR_dB):
    """Add an ASSUMED uncorrelated leakage path at -floor_dB (power sum)."""
    return 10 * np.log10(10 ** (np.asarray(s21_db) / 10) + 10 ** (-floor_dB / 10))


# --------------------------------------------------------------------------- driver models
def vref_thevenin(drv: dict = DRIVER) -> tuple[float, float]:
    """Q2 base reference: (open-circuit voltage, source resistance) of the Rr1/Rr2 divider."""
    r1, r2 = drv["Rr1"], drv["Rr2"]
    return drv["V5"] * r2 / (r1 + r2), r1 * r2 / (r1 + r2)


def vctl_source_resistance(drv: dict = DRIVER) -> float:
    """DC source resistance of the V_ctl node (PWM pin at 0 ohm): (R1 + Ra) || Rb || Rc."""
    return 1 / (1 / (drv["R1"] + drv["Ra"]) + 1 / drv["Rb"] + 1 / drv["Rc"])


def steering_emitter(v_ctl, drv: dict = DRIVER):
    """Degenerated NPN differential pair with resistor tail. Finite beta: each base is driven from
    a Thevenin source (V_ctl node / reference divider); the base-current drop R_s*I_E/(beta+1) is
    folded into the emitter degeneration. Returns emitter currents (A) and tail voltage (V)."""
    v = np.atleast_1d(np.asarray(v_ctl, float))
    vref, rref = vref_thevenin(drv)
    is_ = 10e-3 * math.exp(-drv["VBE10mA"] / VT)
    b1 = drv.get("beta", 1e12) + 1
    re1 = drv["Re"] + vctl_source_resistance(drv) / b1
    re2 = drv["Re"] + rref / b1

    def ie(vd, re):
        return (VT / re) * np.real(wrightomega(math.log(is_ * re / VT) + vd / VT))

    lo = np.zeros_like(v)
    hi = np.maximum(v, vref)
    for _ in range(60):
        ve = 0.5 * (lo + hi)
        err = ie(v - ve, re1) + ie(vref - ve, re2) - ve / drv["RT"]
        lo = np.where(err > 0, ve, lo)
        hi = np.where(err > 0, hi, ve)
    ve = 0.5 * (lo + hi)
    return ie(v - ve, re1), ie(vref - ve, re2), ve


def steering(v_ctl, drv: dict = DRIVER):
    """Collector currents (mA): Q1 (base = unloaded V_ctl) -> series diodes, Q2 (base = reference)
    -> shunt diodes. alpha = beta/(beta+1)."""
    e1, e2, _ = steering_emitter(v_ctl, drv)
    b = drv.get("beta", 1e12)
    a = b / (b + 1)
    return a * e1 * 1e3, a * e2 * 1e3


def driver_static(code: int, drv: dict = DRIVER, d: dict | None = None) -> dict:
    """DC operating point of the driver at a steady PWM code (CALCULATED, behavioural):
    transistor headroom, shunt reverse bias, 5 V supply current."""
    d = DIODE_1N4148W["nominal"] if d is None else d
    v = float(v_ctl_of_code(code, drv))
    e1, e2, vt = (float(x[0]) for x in steering_emitter(np.array([v]), drv))
    b = drv.get("beta", 1e12)
    i1, i2 = e1 * b / (b + 1), e2 * b / (b + 1)
    vbe = lambda i: drv["VBE10mA"] + VT * math.log(max(i, 1e-12) / 10e-3)
    vf = lambda i: d["n"] * VT * math.log(max(i, 0) / d["Is"] + 1)
    dcr, rpu, va = PASSIVE["rfc_dcr"], drv["R_pu"], drv["V5"]
    # series string: V_A -RFC- A' -D1- M' (pull-up in) -choke- M'' -D4- B' (pull-up in) -RFC- Q1
    i_pu = 2 * 0.3e-3                                     # ~0.3 mA per island pull-up (5 V - ~3.5 V)/4.7 k
    i_d1 = max(i1 - i_pu, 0)
    vc1 = va - dcr * i_d1 - vf(i_d1) - dcr * (i_d1 + i_pu / 2) - vf(i_d1 + i_pu / 2) - dcr * i1
    ve1 = vt + drv["Re"] * e1
    i_each = i2 / 3
    vs = float(v_sh(i2 * 1e3, drv, d))
    vc2 = vs - dcr * i_each - vf(i_each) - 22.0 * i_each
    ve2 = vt + drv["Re"] * e2
    # 5 V supply: tail (all collector + base currents return through RT), dividers, level shift, bleed
    vref, _ = vref_thevenin(drv)
    num, den, k, off = filter_coeffs(drv)
    i_ls = (va - v) / drv["Rb"]
    i_pwm = max(0.0, (va * code / 255.0 - v) / (drv["R1"] + drv["Ra"])) if code else 0.0
    i_bleed = vs / drv["R_bleed"] if drv.get("n_vsh_diodes", 0) else 0.0
    i_tot = vt / drv["RT"] + va / (drv["Rr1"] + drv["Rr2"]) + i_ls + i_pwm + i_bleed
    return {"code": code, "V_ctl_unloaded_V": v, "V_ctl_loaded_V": v - vctl_source_resistance(drv) * e1 / (b + 1),
            "I_series_mA": i1 * 1e3, "I_shunt_total_mA": i2 * 1e3, "V_tail_V": vt,
            "Vce_Q1_V": vc1 - ve1, "Vce_Q2_V": vc2 - ve2, "V_SH_V": vs,
            "shunt_reverse_bias_V": max(0.0, va - rpu * i_each - vs) if drv.get("n_vsh_diodes", 0) else 0.0,
            "I_supply_5V_mA": i_tot * 1e3,
            "P_Q1_mW": i1 * (vc1 - ve1) * 1e3, "P_RT_mW": vt ** 2 / drv["RT"] * 1e3}


def filter_coeffs(drv: dict = DRIVER):
    """Two-node RC network: PWM -> R1 -> (C1) -> Ra -> V_ctl (C2, Rb to 5 V, Rc to GND).
    Returns (num, den, k, offset): V_ctl = offset + H(s)*V_pwm, H(0) = k."""
    g1, ga = 1 / drv["R1"], 1 / drv["Ra"]
    gp = 1 / drv["Rb"] + 1 / drv["Rc"]
    C1, C2 = drv["C1"], drv["C2"]
    num = [g1 * ga]
    den = [C1 * C2, C1 * (ga + gp) + C2 * (g1 + ga), (g1 + ga) * (ga + gp) - ga * ga]
    k = num[0] / den[2]
    # offset with V_pwm = 0: node1 to GND via R1, node2 fed from 5 V via Rb
    G = np.array([[g1 + ga, -ga], [-ga, ga + gp]])
    off = np.linalg.solve(G, np.array([0.0, drv["V5"] / drv["Rb"]]))[1]
    return num, den, k, float(off)


def filter_metrics(drv: dict = DRIVER) -> dict:
    num, den, k, off = filter_coeffs(drv)
    w0 = math.sqrt(den[2] / den[0])
    q = math.sqrt(den[0] * den[2]) / den[1]

    def mag(fh):
        s = 2j * np.pi * fh
        return abs(num[0] / (den[0] * s * s + den[1] * s + den[2]))

    return {"k_dc": k, "offset_V": off, "V_ctl_range_V": (off, off + k * drv["V5"]),
            "f0_Hz": w0 / (2 * np.pi), "Q": q, "group_delay_dc_ms": den[1] / den[2] * 1e3,
            "atten_at_pwm_dB": 20 * math.log10(mag(drv["pwm_hz"]) / k),
            "atten_at_tick_dB": 20 * math.log10(mag(drv["tick_hz"]) / k),
            "H_pwm_abs": mag(drv["pwm_hz"]),
            "pwm_pin_current_max_mA": drv["V5"] / (drv["R1"] + 1 / (1 / drv["Ra"] + 1 / drv["Rc"])) * 1e3}


def v_ctl_of_code(code, drv: dict = DRIVER):
    _, _, k, off = filter_coeffs(drv)
    return off + k * drv["V5"] * np.asarray(code, float) / 255.0


# --------------------------------------------------------------------------- attenuation curves
def transfer_vs_vctl(topo: str, d: dict, v=None, drv: dict = DRIVER) -> dict:
    v = np.linspace(0.0, drv["V5"], 1001) if v is None else np.asarray(v, float)
    i1, i2 = steering(v, drv)
    s = chain_s(element_abcds(topo, i1, i2, d, F0))
    return {"v": v, "i_ser_mA": i1, "i_sh_mA": i2, "S21": s["S21"], "S11": s["S11"], "S22": s["S22"]}


def topology_table(it_mA: float = IT_NOMINAL_mA) -> dict:
    """IL / isolation / return loss at f0 for each topology and diode corner (s = steering fraction)."""
    res = {}
    sfrac = np.linspace(0, 1, 201)
    for topo in TOPOLOGIES:
        res[topo] = {"description": TOPOLOGIES[topo]["desc"]}
        for corner, d in DIODE_1N4148W.items():
            s = chain_s(element_abcds(topo, sfrac * it_mA, (1 - sfrac) * it_mA, d, F0))
            s21 = db(s["S21"])
            res[topo][corner] = {
                "IL_on_dB": float(-s21[-1]), "isolation_dB": float(-s21[0]),
                "isolation_with_60dB_floor_dB": float(-with_floor_db(s21[0])),
                "RL_on_dB": float(-db(s["S11"][-1])), "RL_off_in_dB": float(-db(s["S11"][0])),
                "RL_worst_during_ramp_dB": float(-np.max(db(s["S11"]))),
                # P0.2: near full ON the shunt Cj falls as the reverse bias appears -> <= ~0.02 dB dip;
                # "monotonic" tolerates 0.05 dB (the pre-distortion tolerates 0.1 dB)
                "monotonic": bool(np.all(np.diff(s21) >= -0.05)),
                "max_dip_dB": float(max(0.0, -np.min(np.diff(s21)))),
            }
        d = PIN_REFERENCE
        s = chain_s(element_abcds(topo, np.array([0.0, it_mA]), np.array([it_mA, 0.0]), d, F0))
        res[topo]["PIN_reference_not_on_ES"] = {"IL_on_dB": float(-db(s["S21"][1])),
                                                "isolation_dB": float(-db(s["S21"][0]))}
    return res


def choose_topology(table: dict) -> str:
    need = -KEY_OFF_TARGET_dBc + ISO_MARGIN_dB
    for topo in ("SS", "T", "PI", "PI2"):
        if table[topo]["worst"]["isolation_with_60dB_floor_dB"] >= need - 1e-9 or \
                table[topo]["worst"]["isolation_dB"] >= need + 6:
            return topo
    return "PI2"


# --------------------------------------------------------------------------- nonlinearity of a switching diode
def charge_control_table(p_dBm: float) -> dict:
    """PIN-like (linear resistor) operation needs f >> 1/(2 pi tau) AND stored charge
    I_dc*tau >> RF charge swept per half cycle Q_rf = 2*Ipk/w. Criterion used: ratio >= 10."""
    ipk = math.sqrt(2 * 1e-3 * 10 ** (p_dBm / 10) / Z0)
    q_rf = 2 * ipk / W0
    rows = []
    for tau in TAU_1N4148_ASSUMED_s + (TAU_PIN_ASSUMED_s,):
        f_tau = 1 / (2 * math.pi * tau)
        rows.append({"tau_s": tau, "device": "PIN (ref, not on ES)" if tau == TAU_PIN_ASSUMED_s else "1N4148 (ASSUMED)",
                     "f_tau_Hz": f_tau, "f0_over_f_tau": F0 / f_tau,
                     "I_dc_for_Qratio10_mA": 10 * q_rf / tau * 1e3,
                     "Q_ratio_at_20mA": 20e-3 * tau / q_rf, "Q_ratio_at_1mA": 1e-3 * tau / q_rf})
    return {"P_at_element_dBm": p_dBm, "I_rf_peak_mA": ipk * 1e3, "Q_rf_pC": q_rf * 1e12, "rows": rows}


def _diode_current(u, d):
    return d["Is"] * np.expm1(np.clip(u / (d["n"] * VT), -700, 700))


def qs_series(i_dc_mA: float, p_avail_dBm: float, d: dict, n=512) -> dict:
    """Quasi-static (tau -> 0, worst case) series diode in a 50/50 ohm path with forced DC bias.
    Solves E sin(th) + Vc = 100 (x - Idc) + u + Rb x with mean(x) = Idc (choke-fed bias)."""
    th = 2 * np.pi * np.arange(n) / n
    E = math.sqrt(8 * Z0 * 1e-3 * 10 ** (p_avail_dBm / 10))
    idc = i_dc_mA * 1e-3

    def solve_u(vc):
        lo, hi = np.full(n, -20.0), np.full(n, 2.0)
        rhs = E * np.sin(th) + vc
        for _ in range(70):
            u = 0.5 * (lo + hi)
            x = _diode_current(u, d)
            g = 2 * Z0 * (x - idc) + u + d["Rb"] * x - rhs
            hi = np.where(g > 0, u, hi)
            lo = np.where(g > 0, lo, u)
        return 0.5 * (lo + hi)

    vlo, vhi = -5.0, 5.0
    for _ in range(60):
        vc = 0.5 * (vlo + vhi)
        m = np.mean(_diode_current(solve_u(vc), d))
        if m > idc:
            vhi = vc
        else:
            vlo = vc
    x = _diode_current(solve_u(vc), d)
    c = np.fft.rfft(Z0 * (x - idc)) / n * 2
    il = 20 * math.log10((E / 2) / abs(c[1]))
    return {"I_dc_mA": i_dc_mA, "P_dBm": p_avail_dBm, "IL_fund_dB": il,
            "H2_dBc": float(db(c[2] / c[1])), "H3_dBc": float(db(c[3] / c[1]))}


def qs_shunt_off(p_avail_dBm: float, d: dict, n=512) -> dict:
    """Quasi-static OFF shunt diode held at 0 V DC on a matched through node (25 ohm Thevenin)."""
    th = 2 * np.pi * np.arange(n) / n
    E = math.sqrt(8 * Z0 * 1e-3 * 10 ** (p_avail_dBm / 10))
    lo, hi = np.full(n, -20.0), np.full(n, 2.0)
    for _ in range(70):
        u = 0.5 * (lo + hi)
        x = _diode_current(u, d)
        g = 25.0 * x + u + d["Rb"] * x - 0.5 * E * np.sin(th)
        hi = np.where(g > 0, u, hi)
        lo = np.where(g > 0, lo, u)
    v = 0.5 * E * np.sin(th) - 25.0 * _diode_current(0.5 * (lo + hi), d)
    c = np.fft.rfft(v) / n * 2
    return {"P_dBm": p_avail_dBm, "H2_dBc": float(db(c[2] / c[1])), "H3_dBc": float(db(c[3] / c[1])),
            "loss_dB": float(20 * math.log10(0.5 * E / abs(c[1])))}


# --------------------------------------------------------------------------- envelope
def rc_step(u):
    u = np.clip(u, 0.0, 1.0)
    return 0.5 * (1 - np.cos(np.pi * u))


def firmware_table(drv: dict = DRIVER) -> np.ndarray:
    """LEGACY (pre-ECR-018) firmware table: 20-tick code-linear raised cosine. Since ECR-018 the firmware uses a
    34-tick table pre-distorted from the SIMULATED switch curve (simulation/keying, reports/c8_c9_keying.md);
    this function is kept for the historical study below."""
    n = drv["ramp_ticks"]
    return np.round(drv["full_scale"] * rc_step((np.arange(n) + 0.5) / n)).astype(int)


def predistortion_table(curve: dict, drv: dict = DRIVER) -> np.ndarray:
    """PWM codes whose steady-state RF amplitude equals the raised-cosine targets."""
    codes = np.arange(256)
    a = np.abs(np.interp(v_ctl_of_code(codes, drv), curve["v"], np.abs(curve["S21"])))
    a = a / a[-1]
    # tolerate numerical wobble deep in the off state (< 0.1 dB), reject real non-monotonicity
    if np.any(a[1:] < a[:-1] * 10 ** (-0.1 / 20)):
        raise ValueError("attenuation curve is not monotonic - cannot pre-distort")
    a = np.maximum.accumulate(a)
    tgt = rc_step((np.arange(drv["ramp_ticks"]) + 0.5) / drv["ramp_ticks"])
    out = np.searchsorted(a, tgt, side="left").clip(0, 255)
    out[tgt <= a[0]] = 0
    return out.astype(int)


def key_edges(message: str | None, wpm: float, repeats=1, gap_units=7, single_dot=False):
    d = dot_ms(wpm) / 1000.0
    if single_dot:
        return [(0.010, 0.010 + d)], 0.010 + d + 0.010
    seq = schedule(message) + [(0, gap_units)]
    t, on = 0.0, []
    for s, u in seq * repeats:
        if s:
            on.append((t, t + u * d))
        t += u * d
    return on, t


def envelope_chain(on, t_total, table: np.ndarray | None, curve: dict | None, fs: float,
                   drv: dict = DRIVER):
    """Returns (t, a): RF amplitude normalised to full-on. table None -> ideal raised cosine.
    Firmware model: ramp of ramp_ticks ticks centred on each nominal edge, table value held
    for one tick (ZOH, 8-bit duty), PWM averaged (ripple treated analytically), RC-RC filter,
    steering pair, attenuator curve."""
    n = int(round(t_total * fs))
    t = np.arange(n) / fs
    T = drv["ramp_ticks"] / drv["tick_hz"]
    ideal = np.zeros(n)
    for t1, t2 in on:
        ideal += rc_step((t - t1 + T / 2) / T) - rc_step((t - t2 + T / 2) / T)
    if table is None:
        return t, ideal
    tick = 1 / drv["tick_hz"]
    code = np.zeros(n)
    for t1, t2 in on:
        for j in range(drv["ramp_ticks"]):
            m = (t >= t1 - T / 2 + j * tick) & (t < t1 - T / 2 + (j + 1) * tick)
            code[m] = table[j]
            m = (t >= t2 - T / 2 + j * tick) & (t < t2 - T / 2 + (j + 1) * tick)
            code[m] = table[drv["ramp_ticks"] - 1 - j]
        code[(t >= t1 + T / 2) & (t < t2 - T / 2)] = drv["full_scale"]
    num, den, k, off = filter_coeffs(drv)
    bz, az, _ = signal.cont2discrete((num, den), 1 / fs, method="zoh")
    vp = drv["V5"] * code / 255.0
    v = off + signal.lfilter(np.ravel(bz), az, vp)
    a = np.abs(np.interp(v, curve["v"], np.abs(curve["S21"])))
    a_on = np.abs(np.interp(off + k * drv["V5"], curve["v"], np.abs(curve["S21"])))
    return t, a / a_on


def edge_metrics(t, a, on, fs) -> dict:
    (t1, t2), = on
    up = (t > t1 - 0.01) & (t < (t1 + t2) / 2)
    dn = (t > (t1 + t2) / 2) & (t < t2 + 0.01)

    def cross(mask, level, rising):
        tt, aa = t[mask], a[mask]
        idx = np.where(aa >= level)[0] if rising else np.where(aa <= level)[0]
        i = idx[0]
        return tt[i - 1] + (level - aa[i - 1]) / (aa[i] - aa[i - 1]) * (tt[i] - tt[i - 1])

    r10, r50, r90 = (cross(up, x, True) for x in (0.1, 0.5, 0.9))
    f90, f50, f10 = (cross(dn, x, False) for x in (0.9, 0.5, 0.1))
    return {"rise_10_90_ms": (r90 - r10) * 1e3, "fall_90_10_ms": (f10 - f90) * 1e3,
            "rise_50_delay_ms": (r50 - t1) * 1e3, "fall_50_delay_ms": (f50 - t2) * 1e3,
            "element_length_error_ms": ((f50 - r50) - (t2 - t1)) * 1e3,
            "key_off_floor_dBc": float(db(np.min(a)))}


def spectrum_metrics(a, fs) -> dict:
    import keying_spectrum as ks
    bw, f, psd = ks.obw99(a - 0.0, fs)
    p = psd.sum()
    return {"obw99_Hz": bw,
            "outside_2k5_dB": float(10 * np.log10(max(psd[np.abs(f) > 2500].sum() / p, 1e-30))),
            "outside_12k5_dB": float(10 * np.log10(max(psd[np.abs(f) > 12500].sum() / p, 1e-30)))}


def pwm_ripple_sidebands(curve: dict, drv: dict = DRIVER) -> dict:
    """AM sidebands at +/-f_PWM from residual PWM ripple on V_ctl (first-order, per code)."""
    fm = filter_metrics(drv)
    codes = np.arange(1, 255)
    duty = codes / 256.0
    v_r = (2 * drv["V5"] / np.pi) * np.abs(np.sin(np.pi * duty)) * fm["H_pwm_abs"]
    vv = v_ctl_of_code(codes, drv)
    mag = np.abs(curve["S21"])
    slope = np.abs(np.gradient(mag, curve["v"]))
    sl = np.interp(vv, curve["v"], slope)
    a_on = np.interp(v_ctl_of_code(255, drv), curve["v"], mag)
    sb = 0.5 * sl * v_r / a_on
    i = int(np.argmax(sb))
    return {"worst_sideband_dBc": float(db(sb[i])), "at_code": int(codes[i]),
            "ripple_Vpk_worst": float(v_r.max()), "offset_Hz": drv["pwm_hz"],
            "note": "transient (ramps only); code 255 = DC, code 0 = 1/256 AVR fast-PWM spike (negligible)"}


# --------------------------------------------------------------------------- option (c)
def bias_keyed_option() -> dict:
    import pa_study
    rows = {}
    for topo in ("feedback", "bare"):
        for ic in (32e-3, 10e-3, 1e-3, 1e-4, 1e-6):
            s = pa_study.amp_sparams(np.array([F0]), ic, topology=topo)[0]
            rows[f"{topo} Ic={ic*1e3:g} mA"] = {"S21_dB": float(db(s[1, 0])),
                                                 "S21_phase_deg": float(np.angle(s[1, 0], deg=True)),
                                                 "S11_dB": float(db(s[0, 0]))}
    return rows


# --------------------------------------------------------------------------- summary used by pa_study
def proposed_switch_metrics(topo: str | None = None) -> dict:
    tab = topology_table()
    topo = topo or choose_topology(tab)
    return {"topology": topo, "IL_on_dB_nominal": tab[topo]["nominal"]["IL_on_dB"],
            "IL_on_dB_worst": tab[topo]["worst"]["IL_on_dB"],
            "isolation_dB_worst_with_floor": tab[topo]["worst"]["isolation_with_60dB_floor_dB"]}


# --------------------------------------------------------------------------- main
def main(make_plot: bool = True) -> dict:
    out_dir = ensure_output_dir()
    tab = topology_table()
    topo = choose_topology(tab)
    fm = filter_metrics()

    # RF level at the switch (from pa_study level scheme with ADF4351 +5 dBm and a ~3 dB trim pad)
    p_sw_nom = 5.0 - P("rf_chain_assumptions", "bpf_il_dB") - P("rf_chain_assumptions", "interconnect_il_dB") - 3.0
    p_sw_max = p_sw_nom + P("rf_chain_assumptions", "adf4351_output_tolerance_dB") + 1.0
    cc = {"nominal": charge_control_table(p_sw_nom), "worst": charge_control_table(p_sw_max)}
    dn = DIODE_1N4148W["nominal"]
    qs = {"series_on": [qs_series(i, p, d) for d in (dn, DIODE_1N4148W["worst"])
                        for p in (p_sw_nom, p_sw_max) for i in (20.0, 10.0, 3.0, 1.0)],
          "shunt_off_0V": [qs_shunt_off(p, d) for d in (dn, DIODE_1N4148W["worst"])
                           for p in (p_sw_nom, p_sw_max)]}
    # also show why +5 dBm straight into the switch (no pad) is worse
    qs["series_on_no_pad_+2dBm"] = [qs_series(i, p_sw_nom + 3.0, dn) for i in (20.0, 3.0)]

    curves = {c: transfer_vs_vctl(topo, d) for c, d in DIODE_1N4148W.items()}
    lut = predistortion_table(curves["nominal"])
    fw = firmware_table()

    # single dot at 60 WPM (worst case for edge timing)
    fs_dot = 200_000.0
    on, tt = key_edges(None, 60, single_dot=True)
    dots = {}
    for name, (tab_, cur) in {
            "ideal raised cosine (5 ms total)": (None, None),
            "legacy pre-ECR-018 code-ramp table (no pre-distortion), nominal diodes": (fw, curves["nominal"]),
            "PROPOSED pre-distorted table, nominal diodes": (lut, curves["nominal"]),
            "pre-distorted (nominal LUT), worst diodes": (lut, curves["worst"]),
            "pre-distorted (nominal LUT), best diodes": (lut, curves["best"])}.items():
        t, a = envelope_chain(on, tt, tab_, cur, fs_dot)
        dots[name] = edge_metrics(t, a, on, fs_dot)
        if name.startswith("PROPOSED"):
            t_plot, a_plot = t, a
        if name.startswith("ideal"):
            a_ideal = a

    # message spectrum at 20 WPM
    fs_sp = 40_000.0
    msg = P("cw", "message")
    on_m, tm = key_edges(msg, P("cw", "wpm_default"))
    spec = {}
    for name, (tab_, cur) in {
            "ideal raised cosine (5 ms total)": (None, None),
            "firmware table as-is, nominal diodes": (fw, curves["nominal"]),
            "PROPOSED pre-distorted, nominal diodes": (lut, curves["nominal"]),
            "pre-distorted (nominal LUT), worst diodes": (lut, curves["worst"])}.items():
        _, a = envelope_chain(on_m, tm, tab_, cur, fs_sp)
        spec[name] = spectrum_metrics(a, fs_sp)
    ripple = {c: pwm_ripple_sidebands(curves[c]) for c in ("nominal", "worst")}
    key_off = {c: {"V_ctl_at_code0_V": float(v_ctl_of_code(0)),
                   "S21_off_rel_on_dB": float(db(np.interp(v_ctl_of_code(0), curves[c]["v"], np.abs(curves[c]["S21"])))
                                              - db(np.interp(v_ctl_of_code(255), curves[c]["v"], np.abs(curves[c]["S21"]))))}
               for c in curves}
    for c in key_off:
        key_off[c]["with_60dB_floor_dBc"] = float(with_floor_db(key_off[c]["S21_off_rel_on_dB"]))
        key_off[c]["margin_to_-50dBc_dB"] = KEY_OFF_TARGET_dBc - key_off[c]["with_60dB_floor_dBc"]
    i1, i2 = steering(np.array([v_ctl_of_code(0), v_ctl_of_code(255)]))
    il_code = {c: {"IL_on_dB": float(-db(chain_s(element_abcds(topo, i1[1], i2[1], d, F0))["S21"])),
                   "isolation_dB": float(-db(chain_s(element_abcds(topo, i1[0], i2[0], d, F0))["S21"]))}
               for c, d in DIODE_1N4148W.items()}
    il_code_0V = {c: float(-db(chain_s(element_abcds(topo, i1[1], i2[1], d, F0, v_rev=0.0))["S21"]))
                  for c, d in DIODE_1N4148W.items()}
    drv_static = {"code0": driver_static(0), "code255": driver_static(255)}
    drv_static["supply_step_mA"] = drv_static["code255"]["I_supply_5V_mA"] - drv_static["code0"]["I_supply_5V_mA"]
    drv_static_p01 = {"code0": driver_static(0, DRIVER_P01), "code255": driver_static(255, DRIVER_P01)}
    drv_static_p01["supply_step_mA"] = (drv_static_p01["code255"]["I_supply_5V_mA"]
                                        - drv_static_p01["code0"]["I_supply_5V_mA"])
    rev = {"V_SH_key_on_V": float(v_sh(i2[1], DRIVER)), "V_SH_key_off_V": float(v_sh(i2[0], DRIVER)),
           "reverse_bias_key_on_V": drv_static["code255"]["shunt_reverse_bias_V"],
           "Cj_shunt_nominal_key_on_F": float(shunt_cj(i2[1] / 3, dn)),
           "Cj_shunt_nominal_0V_F": dn["Cj"],
           "IL_on_dB_with_reverse_bias": {c: v["IL_on_dB"] for c, v in il_code.items()},
           "IL_on_dB_shunts_at_0V": il_code_0V}

    # touchstone (wideband, nominal diodes) for the proposed topology, on and off states
    fw_f = np.linspace(10e6, 1.5e9, 300)
    for state, (a_, b_) in {"on": (i1[1], i2[1]), "off": (i1[0], i2[0])}.items():
        n = switch_network(topo, a_, b_, dn, fw_f)
        n.name = f"rf_switch_{topo}_{state}"
        n.write_touchstone(n.name, dir=str(out_dir))

    result = {
        "status": "CALCULATED (lumped/analytical, ASSUMED diode data); NOT SIMULATED, NOT MEASURED",
        "parameter_revision": revision(),
        "assumptions": {"diode_1N4148W_corners_ASSUMED": DIODE_1N4148W, "PIN_reference_ASSUMED": PIN_REFERENCE,
                        "tau_1N4148_ASSUMED_s": TAU_1N4148_ASSUMED_s, "passives_ASSUMED": PASSIVE,
                        "coupling_floor_dB_ASSUMED": COUPLING_FLOOR_dB,
                        "key_off_target_dBc_PROPOSED": KEY_OFF_TARGET_dBc, "IT_nominal_mA": IT_NOMINAL_mA},
        "rf_level_at_switch_dBm": {"nominal": p_sw_nom, "worst_max": p_sw_max},
        "topology_comparison_at_f0": tab,
        "option_b_SKY13373": {
            "modelled": False,
            "facts_from_search_snippets_NOT_datasheet_read": "0.1-6 (rev L) / 0.1-8 GHz (rev O); ~0.45 dB IL @ 2.5 GHz; "
                                                             "isolation ~30 dB headline up to 2.5 GHz",
            "assessment": ("Digital on/off (no analogue attenuation) -> cannot make the 5 ms envelope by itself; "
                           "146.85 MHz is near the 100 MHz lower spec edge; ~30 dB isolation < 56 dB need. "
                           "Usable only as a hard gate in series with a shaped stage. Commercial IC weakens the "
                           "'designed block' rubric item -> TA question.")},
        "option_c_bias_keyed_2SC3355_CONCEPTUAL": bias_keyed_option(),
        "proposed_topology": topo,
        "charge_control_check": cc,
        "quasi_static_harmonics_worst_bound": qs,
        "driver_PROPOSED": DRIVER, "driver_filter": fm,
        "driver_P01_superseded": DRIVER_P01, "driver_filter_P01": filter_metrics(DRIVER_P01),
        "steering_currents_mA": {"code0": {"series": float(i1[0]), "shunt_total": float(i2[0])},
                                 "code255": {"series": float(i1[1]), "shunt_total": float(i2[1])}},
        "IL_isolation_at_code_currents_dB": il_code,
        "driver_static": drv_static, "driver_static_P01": drv_static_p01,
        "shunt_reverse_bias": rev,
        "rfc_check": rfc_check(), "rfc_check_P01_assumed_part": rfc_check(PASSIVE_P01),
        "es_parts": ES_PARTS_SWITCH,
        "firmware_table_current": fw.tolist(),
        "predistorted_table_PROPOSED_nominal_model": lut.tolist(),
        "single_dot_60wpm": dots,
        "message_spectrum_20wpm": spec,
        "pwm_ripple_sidebands": ripple,
        "key_off_leakage": key_off,
    }
    (out_dir / "rf_switch.json").write_text(json.dumps(result, indent=2, default=lambda o: o.tolist() if hasattr(o, "tolist") else float(o)),
                                            encoding="utf-8")

    if make_plot:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
        for c, cur in curves.items():
            m = (cur["v"] > 1.4) & (cur["v"] < 3.6)
            ax[0].plot(cur["v"][m], db(cur["S21"][m]), label=f"S21 {c}")
            ax[0].plot(cur["v"][m], db(cur["S11"][m]), ":", lw=0.8, label=f"S11 {c}")
        for c in (0, 255):
            ax[0].axvline(v_ctl_of_code(c), color="k", lw=0.6, ls="--")
        ax[0].axhline(-56, color="r", lw=0.7)
        ax[0].set_xlabel("V_ctl (V)  [dashed: PWM code 0 / 255]"); ax[0].set_ylabel("dB")
        ax[0].set_title(f"CALCULATED {TOPOLOGIES[topo]['desc']}, 1N4148W ASSUMED", fontsize=9)
        ax[0].grid(alpha=0.3); ax[0].legend(fontsize=7)
        ax[1].plot(t_plot * 1e3, a_ideal, "k--", lw=0.8, label="ideal raised cosine")
        ax[1].plot(t_plot * 1e3, a_plot, label="pre-distorted chain (nominal)")
        ax[1].set_xlabel("ms"); ax[1].set_ylabel("RF amplitude (rel.)")
        ax[1].set_title("CALCULATED single dot @ 60 WPM", fontsize=9); ax[1].grid(alpha=0.3); ax[1].legend(fontsize=7)
        fig.tight_layout(); fig.savefig(out_dir / "rf_switch.png", dpi=130); plt.close(fig)

    print(f"Proposed topology: {topo} ({TOPOLOGIES[topo]['desc']})")
    for tp, r in tab.items():
        print(f"  {tp:4s} IL nom/worst {r['nominal']['IL_on_dB']:.2f}/{r['worst']['IL_on_dB']:.2f} dB, "
              f"iso nom/worst {r['nominal']['isolation_dB']:.1f}/{r['worst']['isolation_dB']:.1f} dB "
              f"(floor {r['worst']['isolation_with_60dB_floor_dB']:.1f}), RL ramp worst {r['worst']['RL_worst_during_ramp_dB']:.1f} dB")
    print(f"Filter: f0 {fm['f0_Hz']:.0f} Hz Q {fm['Q']:.2f}, PWM atten {fm['atten_at_pwm_dB']:.1f} dB, "
          f"V_ctl {fm['V_ctl_range_V'][0]:.2f}-{fm['V_ctl_range_V'][1]:.2f} V")
    print(f"Steering: code0 ser {i1[0]:.3f} sh {i2[0]:.2f} mA; code255 ser {i1[1]:.2f} sh {i2[1]:.3f} mA")
    for c in ("code0", "code255"):
        s_ = drv_static[c]
        print(f"  {c}: Vce Q1 {s_['Vce_Q1_V']:.2f} V, Vce Q2 {s_['Vce_Q2_V']:.2f} V, V_SH {s_['V_SH_V']:.2f} V, "
              f"rev bias {s_['shunt_reverse_bias_V']:.2f} V, I5V {s_['I_supply_5V_mA']:.1f} mA")
    print(f"  supply step {drv_static['supply_step_mA']:.1f} mA (P0.1 {drv_static_p01['supply_step_mA']:.1f} mA); "
          f"IL@code255 {il_code['nominal']['IL_on_dB']:.2f}/{il_code['worst']['IL_on_dB']:.2f} dB "
          f"(shunts 0 V: {il_code_0V['nominal']:.2f}/{il_code_0V['worst']:.2f}); iso {il_code['nominal']['isolation_dB']:.1f}/"
          f"{il_code['worst']['isolation_dB']:.1f} dB")
    print("Key-off:", {c: round(v["with_60dB_floor_dBc"], 1) for c, v in key_off.items()})
    print("LUT:", lut.tolist())
    for k_, v in dots.items():
        print(f"  dot {k_[:55]:55s} 10-90 {v['rise_10_90_ms']:.2f} ms, d50 {v['rise_50_delay_ms']:.2f}/{v['fall_50_delay_ms']:.2f}, "
              f"len err {v['element_length_error_ms']:+.3f} ms")
    for k_, v in spec.items():
        print(f"  spec {k_[:50]:50s} OBW99 {v['obw99_Hz']:.0f} Hz, >2.5k {v['outside_2k5_dB']:.1f} dB, >12.5k {v['outside_12k5_dB']:.1f} dB")
    print("Ripple:", {c: round(v["worst_sideband_dBc"], 1) for c, v in ripple.items()})
    print("QS series:", [(q["I_dc_mA"], round(q["P_dBm"], 1), round(q["H2_dBc"], 1), round(q["H3_dBc"], 1), round(q["IL_fund_dB"], 2)) for q in qs["series_on"]])
    print("QS shunt off:", [(round(q["P_dBm"], 1), round(q["H2_dBc"], 1), round(q["H3_dBc"], 1)) for q in qs["shunt_off_0V"]])
    return result


if __name__ == "__main__":
    main()
