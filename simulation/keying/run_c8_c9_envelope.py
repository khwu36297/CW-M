"""WO-C8 key-off isolation + WO-C9 envelope / OBW99 with the ACTUAL firmware envelope table (Phase C item 2).

Chain (SIMULATED, ngspice-47 + Python):
  firmware ENV_RAMP_UP (parsed from firmware/cw_tx/envelope_table.h, or --lut for a design candidate)
  -> AVR fast PWM 62.5 kHz exactly as the firmware drives it (code 0 = OC2B disconnected, pin low;
     255 = continuously high; else high for (code+1)/256 of the period; OCR2B takes effect at BOTTOM)
  -> KEY_GATE (D4) pin as the scheduler drives it (high while key down or ramping), clamp diode D_KG1
  -> RC-RC filter, level shift, MMBT2222A steering pair, 1N4148 strings (simulation/rf_switch driver netlist)
  -> diode currents -> RF amplitude through three switch models:
       PY    Python small-signal attenuator, nominal ASSUMED 1N4148W (complex S21 -> AM and AM-PM)
       TT4n  SPICE .ac curve, ASSUMED card from DS-05 (TT 4 ns)          (magnitude only)
       TI    SPICE .ac curve, TI generic 1N4148 card (TT 25.9 ns, DO-35) (magnitude only)
  -> PA (2SC3355, 7.5 dB below P1dB at nominal drive: treated LINEAR, see report) and LPF-C7E
     (ECR-012; passband ~200 MHz, group delay +1.3 ns: a constant gain/delay for a ms-scale envelope).
Edges are simulated as one 20 WPM dot (rise + fall). The full repeating message is built by placing the
simulated rise/fall waveforms at every golden edge (valid because each edge settles within the window,
checked and reported). Spectrum: (a) exact periodic DFT of one message period, (b) analyser-style max-hold
(RBW 100 Hz Hann, 1 ms hop, span 20 kHz), owner_assumptions item 6. OBW99 = 0.5 % tails.

Criteria (DR-014, reports/owner_assumptions.md items 5, 6, 8):
  rise/fall 10-90 % of AMPLITUDE 4.5-5.5 ms; OBW99 <= 5 kHz; Morse timing +/-1 % (RF 50 % points);
  key-off <= -50 dBc at J_ANT.
Time-step convergence (owner Messages 24/25): the driver transient is run at tmax and tmax/2; max |dV_CTL|
must be < 5 mV and the RF amplitude change < 0.5 % of full scale before any PASS is reported.

Run:  py simulation/keying/run_c8_c9_envelope.py [--lut file.json] [--tag name]
Writes simulation/keying/results/c8_c9_envelope[_tag].json (+ .png). Exit 0 = ran (status in JSON).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in (ROOT / "calculations", ROOT / "simulation" / "rf_switch", ROOT / "firmware" / "tools"):
    sys.path.insert(0, str(p))
import keying_spectrum as ks  # noqa: E402
import rf_switch as rs  # noqa: E402
import run_rf_switch as rsw  # noqa: E402
import scheduler_model as sm  # noqa: E402

RES = HERE / "results"
NET = HERE / "netlists"
RAW = RES / "raw"
TICK_HZ = 4000
TICK = 1.0 / TICK_HZ
WPM = 20
UNIT = 1.2 / WPM                    # 60 ms
TP = 1.0 / rsw.DRV["pwm_hz"]        # 16 us
TR = 10e-9
V5 = rsw.DRV["V5"]
FS = 256_000.0                      # 0.25 ms tick = 64 samples, 60 ms unit = 15360 samples
TMAX = 0.25e-6                      # driver transient max step; convergence run at TMAX/2
T1 = 0.030                          # rise boundary (golden edge) in the dot simulation
T2 = T1 + UNIT                      # fall boundary
T_STOP = T2 + 0.030
W = 0.026                           # template half-window around an edge (< UNIT/2 = 30 ms)
# ECR-022 second key-off mechanism (firmware CW_KEYOFF_RF_MUTE): ADF4351 R4 DB5 = 0 in the steady key-off window.
_CFG = sm.parse_defines(sm.SKETCH / "config.h")
MUTE_ON = sm.c_int(_CFG["CW_KEYOFF_RF_MUTE"]) == 1
MUTE_DELAY, UNMUTE_LEAD = sm.c_int(_CFG["CW_MUTE_DELAY_TICKS"]), sm.c_int(_CFG["CW_UNMUTE_LEAD_TICKS"])
ADF_MUTE_dB = 45.0     # ADF4351 Rev. B Table 1 p. 4: "Level of Signal with RF Mute Enabled" -40 dBm typ vs +5 dBm
SIDEBAND_OFFSETS_HZ = (2500.0, 5000.0, 10000.0)
CRIT = {"rise_fall_10_90_ms": [4.5, 5.5], "obw99_Hz_max": 5000.0, "timing_rel_max": 0.01,
        "key_off_dBc_max": -50.0, "conv_dvctl_mV_max": 5.0, "conv_damp_max": 0.005}


# ----------------------------------------------------------------------------- stimulus
def dot_codes(lut: list[int]):
    """Per-tick (env code, gate) for one dot, exactly as the scheduler emits (ramps centred on the edges)."""
    n = len(lut)
    k_r0 = round(T1 / TICK) - n // 2
    k_f0 = round(T2 / TICK) - n // 2
    nt = int(math.ceil(T_STOP / TICK))
    code, gate = np.zeros(nt, int), np.zeros(nt, int)
    for k in range(nt):
        if k_r0 <= k < k_r0 + n:
            code[k], gate[k] = lut[k - k_r0], 1
        elif k_r0 + n <= k < k_f0:
            code[k], gate[k] = 255, 1
        elif k_f0 <= k < k_f0 + n:
            code[k], gate[k] = lut[n - 1 - (k - k_f0)], 1
    return code, gate


def _pwl(name: str, a: str, pts) -> str:
    out, last = [], -1.0
    for t, v in pts:
        if t > last:
            out.append(f"{t:.10g} {v:g}")
            last = t
    lines = [" ".join(out[i:i + 8]) for i in range(0, len(out), 8)]
    return f"{name} {a} 0 PWL(" + "\n+ ".join(lines) + ")\n"


def pwm_source(code: np.ndarray) -> str:
    pts, level = [(0.0, 0.0)], 0.0
    nper = int(round(T_STOP / TP))
    for k in range(nper):
        t = k * TP
        c = int(code[min(int(t / TICK + 1e-9), len(code) - 1)])
        if c == 0:                       # OC2B disconnected, port low (firmware env_apply)
            hi = 0.0
        elif c >= 255:
            hi = TP
        else:
            hi = (c + 1) / 256 * TP
        if hi > 0 and level == 0.0:
            pts += [(t, 0.0), (t + TR, V5)]
            level = V5
        if hi == 0 and level > 0:
            pts += [(t, V5), (t + TR, 0.0)]
            level = 0.0
        if 0 < hi < TP:
            pts += [(t + hi, V5), (t + hi + TR, 0.0)]
            level = 0.0
    pts.append((T_STOP, level))
    return _pwl("VPWM", "pwm", pts)


def gate_source(gate: np.ndarray) -> str:
    pts, prev = [(0.0, 0.0)], 0
    for k, g in enumerate(gate):
        if g != prev:
            pts += [(k * TICK, prev * V5), (k * TICK + TR, g * V5)]
            prev = g
    pts.append((T_STOP, prev * V5))
    return _pwl("VKG", "kg", pts)


def driver_netlist(tag: str, lut, tmax: float) -> str:
    code, gate = dot_codes(lut)
    base = rsw.driver_netlist(tag, [], T_STOP, tmax=tmax)
    i0 = base.index("VPWM pwm 0 PWL(")
    i1 = base.index("V5 v5 0 DC")
    net = base[:i0] + pwm_source(code) + gate_source(gate) + base[i1:]
    # D_KG1 1N4148W clamp: anode V_CTL, cathode KEY_GATE (netlist_spec D_KG1), same DIO subckt as the strings
    net = net.replace(".model QNPN", "XDKG vctl kg DIO\n.model QNPN", 1)
    return net


def run_driver(tag: str, lut, tmax: float) -> dict:
    NET.mkdir(parents=True, exist_ok=True)
    RAW.mkdir(parents=True, exist_ok=True)
    net = NET / f"driver_{tag}.cir"
    net.write_text(driver_netlist(tag, lut, tmax), encoding="utf-8")
    t0 = time.time()
    rsw.ngspice(net, cwd=RAW)
    w = rsw.read_wrdata(RAW / f"drv_{tag}.txt")
    wd = rsw.read_wrdata(RAW / f"drvd_{tag}.txt")
    nm = list(wd.keys())
    for f in (RAW / f"drv_{tag}.txt", RAW / f"drvd_{tag}.txt"):   # ~0.2 GB each: read once, then removed
        f.unlink(missing_ok=True)
    return {"t": w["time"], "vctl": w["v(vctl)"], "i_d1": wd[nm[1]] * 1e3, "i_d4": wd[nm[4]] * 1e3,
            "i_sh": (wd[nm[2]] + wd[nm[3]] + wd[nm[5]]) * 1e3, "run_s": time.time() - t0,
            "tmax": tmax, "netlist": str(net.relative_to(ROOT))}


# ----------------------------------------------------------------------------- switch models
def _ac_rows():
    d = json.loads((ROOT / "simulation/rf_switch/results/rf_switch_sim.json").read_text(encoding="utf-8"))
    return d["b_ngspice_large_signal"]["b5_spice_smallsignal_attenuation_curve"]


AC = _ac_rows()


def amplitudes(dr: dict) -> dict:
    i_ser = np.clip(0.5 * (dr["i_d1"] + dr["i_d4"]), 0, None)
    i_sh = np.clip(dr["i_sh"], 0, None)
    out = {"PY": rs.chain_s(rs.element_abcds("PI2", i_ser, i_sh, rsw.DN, rsw.F0, sh_is_diode_current=True))["S21"]}
    for key, card in (("TT4n", "TT4n_ASSUMED"), ("TI", "TI_1N4148_TLC555LIB")):
        rows = AC[card]
        xs = np.log10(np.maximum([r["I_D1_mA"] for r in rows], 1e-7))
        ys = 10 ** (np.array([r["S21_dB"] for r in rows]) / 20)
        o = np.argsort(xs)
        out[key] = np.interp(np.log10(np.maximum(dr["i_d1"], 1e-7)), xs[o], ys[o]).astype(complex)
    return out


def normalise(t, a):
    on = (t > T1 + 0.020) & (t < T2 - 0.020)
    off = (t > T2 + 0.022) & (t < T_STOP - 0.001)
    a_on = np.mean(a[on])
    an = a / a_on
    return an, complex(np.mean(an[off]))


def uniform(t, z, tu):
    return np.interp(tu, t, z.real) + 1j * np.interp(tu, t, z.imag)


# ----------------------------------------------------------------------------- metrics
def edge_metrics(tu, an) -> dict:
    m = rs.edge_metrics(tu, np.abs(an), [(T1, T2)], FS)
    mp = rs.edge_metrics(tu, np.abs(an) ** 2, [(T1, T2)], FS)
    m["rise_10_90_power_ms"], m["fall_90_10_power_ms"] = mp["rise_10_90_ms"], mp["fall_90_10_ms"]
    m["timing_error_rel_dot"] = m["element_length_error_ms"] / (UNIT * 1e3)
    m.pop("key_off_floor_dBc", None)
    return m


def time_to_dbc(tu, an, level_dBc=-50.0) -> float:
    """ms from the nominal fall boundary until |a| stays below level (key-off settles)."""
    lv = 10 ** (level_dBc / 20)
    idx = np.where((tu > T2 - 0.010) & (np.abs(an) > lv))[0]
    return float((tu[idx[-1]] - T2) * 1e3) if len(idx) else float("nan")


def mute_mask(lut, total: int) -> np.ndarray:
    """Per-sample True where the firmware has the ADF4351 output disabled (scheduler port, one message period)."""
    env = sm.load_envelope()
    sc = sm.Scheduler(sm.load_morse()["seq"], list(lut), env["full"], WPM, TICK_HZ)
    sc.start(7, True)
    rf = []
    while sc.cycles < 1:
        sc.step()
        rf.append(sc.rf)
    spt = int(round(TICK * FS))
    m = np.repeat(np.array(rf) == 0, spt)
    m = np.roll(m, spt)                                   # ISR applies/writes one tick after computing
    if len(m) != total:
        raise ValueError(f"mute mask length {len(m)} != message {total}")
    return m


def message_envelope(tu, an, a_off, lut=None) -> tuple[np.ndarray, dict]:
    """One period of the repeating message (7-unit gap + MORSE_SEQ) at FS, edges = simulated templates;
    with the ECR-022 mute (lut given and CW_KEYOFF_RF_MUTE = 1) the muted samples are scaled by -ADF_MUTE_dB."""
    morse = sm.load_morse()
    units = [(0, 7)] + list(morse["seq"])
    n_unit = int(round(UNIT * FS))
    total = sum(u for _, u in units) * n_unit
    x = np.empty(total, complex)
    pos, edges = 0, []
    prev = 0
    for s, u in units:
        x[pos:pos + u * n_unit] = 1.0 if s else a_off
        if s != prev:
            edges.append((pos, s))
        prev = s
        pos += u * n_unit
    if prev:
        edges.append((pos % total, 0))
    i1, i2, w = int(round(T1 * FS)), int(round(T2 * FS)), int(round(W * FS))
    rise, fall = an[i1 - w:i1 + w], an[i2 - w:i2 + w]
    for p, s in edges:
        tpl = rise if s else fall
        idx = (np.arange(-w, w) + p) % total
        x[idx] = tpl
    if lut is not None and MUTE_ON:
        x[mute_mask(lut, total)] *= 10 ** (-ADF_MUTE_dB / 20)
    settle = {"rise_end_dev": float(abs(rise[-1] - 1.0)), "rise_start_dev": float(abs(rise[0] - a_off)),
              "fall_end_dev": float(abs(fall[-1] - a_off)), "fall_start_dev": float(abs(fall[0] - 1.0)),
              "edges_per_period": len(edges), "period_s": total / FS}
    return x, settle


def obw_from_psd(f, psd, span=None) -> float:
    if span:
        m = np.abs(f) <= span / 2
        f, psd = f[m], psd[m]
    c = np.cumsum(psd) / psd.sum()
    return float(f[np.searchsorted(c, 0.995)] - f[np.searchsorted(c, 0.005)])


def spectra(x) -> dict:
    bw_full, f, psd = ks.obw99(x, FS)
    out = {"obw99_periodic_full_band_Hz": bw_full, "obw99_periodic_span20k_Hz": obw_from_psd(f, psd, 20_000.0)}
    p = psd.sum()
    out["power_outside_2k5_dB"] = float(10 * np.log10(max(psd[np.abs(f) > 2500].sum() / p, 1e-30)))
    out["power_outside_5k_dB"] = float(10 * np.log10(max(psd[np.abs(f) > 5000].sum() / p, 1e-30)))
    # analyser max-hold: Hann, RBW ~100 Hz (ENBW 1.5 bins), 1 ms hop, over the whole period (circular)
    nwin = int(round(1.5 / 100.0 * FS))
    hop = int(round(1e-3 * FS))
    win = np.hanning(nwin)
    xx = np.concatenate([x, x[:nwin]])
    starts = np.arange(0, len(x), hop)
    mh = np.zeros(nwin)
    for k in range(0, len(starts), 400):
        blk = np.stack([xx[s:s + nwin] * win for s in starts[k:k + 400]])
        mh = np.maximum(mh, np.max(np.abs(np.fft.fft(blk, axis=1)) ** 2, axis=0))
    fm = np.fft.fftfreq(nwin, 1 / FS)
    o = np.argsort(fm)
    out["obw99_maxhold_span20k_Hz"] = obw_from_psd(fm[o], mh[o], 20_000.0)
    out["maxhold_rbw_Hz"] = 1.5 * FS / nwin
    # C9 addendum (Message 29 item 3): keying sidebands in the max-hold, dBc relative to the max-hold carrier peak
    # (same RBW, so the ratio is a PSD ratio): level at +/-offset (nearest bin) and the worst level at |f| >= offset.
    fo, mo = fm[o], mh[o]
    pk = float(mo.max())
    sb = {}
    for off in SIDEBAND_OFFSETS_HZ:
        lv = {}
        for sgn in (+1, -1):
            i = int(np.argmin(np.abs(fo - sgn * off)))
            lv["plus" if sgn > 0 else "minus"] = float(10 * np.log10(mo[i] / pk + 1e-300))
        lv["worst_beyond"] = float(10 * np.log10(mo[np.abs(fo) >= off].max() / pk + 1e-300))
        lv["pass_-40dBc"] = bool(max(lv["plus"], lv["minus"], lv["worst_beyond"]) <= -40.0)
        sb[f"{off / 1e3:g}kHz"] = lv
    out["keying_sidebands_dBc"] = sb
    out["obw99_worst_Hz"] = max(out["obw99_periodic_full_band_Hz"], out["obw99_periodic_span20k_Hz"],
                                out["obw99_maxhold_span20k_Hz"])
    out["_mh"] = (fm[o], mh[o])
    out["_per"] = (f, psd)
    return out


# ----------------------------------------------------------------------------- C8 static key-off
def key_off_static(dr) -> dict:
    """SPICE .ac of the full double-pi at the SIMULATED key-off bias (code 0, KEY_GATE low)."""
    t = dr["t"]
    off = (t > T2 + 0.022) & (t < T_STOP - 0.001)
    on = (t > T1 + 0.020) & (t < T2 - 0.020)
    i_ser_off = float(np.mean(0.5 * (dr["i_d1"] + dr["i_d4"])[off]))
    i_ser_off = i_ser_off if abs(i_ser_off) > 1e-6 else 0.0    # < 1 nA is solver noise (~5e-13 mA): write exact 0 (ECR-024 determinism)
    i_sh_off = float(np.mean(dr["i_sh"][off]))
    i_ser_on = float(np.mean(0.5 * (dr["i_d1"] + dr["i_d4"])[on]))
    i_sh_on = float(np.mean(dr["i_sh"][on]))
    orig = rsw.ngspice
    rsw.ngspice = lambda net, cwd=None: orig(net, cwd=RAW)
    save = (rsw.NET_DIR, rsw.RAW_DIR)
    rsw.NET_DIR, rsw.RAW_DIR = NET, RAW
    try:
        res = {}
        for card in ("TT4n_ASSUMED", "TI_1N4148_TLC555LIB"):
            on_ = rsw.ac_point(f"c8_{card}_on", rsw.DIODE_CARDS[card], i_ser_on, i_sh_on)
            off_ = rsw.ac_point(f"c8_{card}_off", rsw.DIODE_CARDS[card], max(i_ser_off, 0.0), i_sh_off)
            res[card] = {"S21_on_dB": on_["S21_dB"], "S21_off_dB": off_["S21_dB"],
                         "key_off_dBc": off_["S21_dB"] - on_["S21_dB"]}
    finally:
        rsw.ngspice = orig
        rsw.NET_DIR, rsw.RAW_DIR = save
    py_on = rs.chain_s(rs.element_abcds("PI2", np.array([max(i_ser_on, 0)]), np.array([i_sh_on]), rsw.DN, rsw.F0,
                                        sh_is_diode_current=True))["S21"][0]
    py_off = rs.chain_s(rs.element_abcds("PI2", np.array([max(i_ser_off, 0)]), np.array([i_sh_off]), rsw.DN, rsw.F0,
                                         sh_is_diode_current=True))["S21"][0]
    res["PY_nominal"] = {"S21_on_dB": float(rsw.db(py_on)), "S21_off_dB": float(rsw.db(py_off)),
                         "key_off_dBc": float(rsw.db(py_off) - rsw.db(py_on))}
    sw = json.loads((ROOT / "simulation/rf_switch/results/rf_switch_sim.json").read_text(encoding="utf-8"))["summary"]
    res["qucsator_worst_corner"] = {"isolation_dB": sw["isolation_dB_qucsator_worst"], "IL_on_dB": sw["IL_on_dB_qucsator_worst"],
                                    "key_off_dBc": -(sw["isolation_dB_qucsator_worst"] - sw["IL_on_dB_qucsator_worst"]),
                                    "note": "small-signal ASSUMED worst diode corner (Cj max), bias from rf_switch.py"}
    # layout bypass: series C between the switch input and output ports, both 50 ohm (no credit for the
    # shunt diodes) -> maximum stray C for key-off <= -56 dBc (6 dB margin to -50 dBc)
    lim = 10 ** (-56.0 / 20)
    c_max = 1.0 / (2 * math.pi * rsw.F0 * (2 * 50.0 / lim - 2 * 50.0))
    res["layout_bypass_C_max_pF_for_-56dBc"] = c_max * 1e12
    res["bias"] = {"I_series_off_mA": i_ser_off, "I_shunt_total_off_mA": i_sh_off, "I_series_on_mA": i_ser_on,
                   "I_shunt_total_on_mA": i_sh_on, "V_CTL_off_V": float(np.mean(dr["vctl"][off]))}
    res["worst_key_off_dBc"] = max(v["key_off_dBc"] for k, v in res.items() if isinstance(v, dict) and "key_off_dBc" in v)
    return res


# ----------------------------------------------------------------------------- main
def evaluate(lut, tag: str, plot: bool = True) -> dict:
    out = {"status": "SIMULATED (ngspice-47 driver transient + Python/SPICE-.ac switch models); NOT MEASURED",
           "criteria": CRIT, "lut": list(map(int, lut)), "ramp_ticks": len(lut),
           "lut_source": "firmware/cw_tx/envelope_table.h" if tag == "firmware" else f"--lut ({tag})",
           "wpm": WPM, "fs_Hz": FS, "template_half_window_ms": W * 1e3}
    runs = {}
    for k, tm in (("tmax", TMAX), ("tmax_half", TMAX / 2)):
        runs[k] = run_driver(f"{tag}_{k}", lut, tm)
        print(f"driver {k}: {runs[k]['run_s']:.1f} s, {len(runs[k]['t'])} points")
    tu = np.arange(0, T_STOP, 1 / FS)
    res = {}
    for k, dr in runs.items():
        amps = amplitudes(dr)
        res[k] = {}
        for m, a in amps.items():
            an, a_off = normalise(dr["t"], a)
            anu = uniform(dr["t"], an, tu)
            res[k][m] = {"an": anu, "a_off": a_off}
    # convergence
    v_a = np.interp(tu, runs["tmax"]["t"], runs["tmax"]["vctl"])
    v_b = np.interp(tu, runs["tmax_half"]["t"], runs["tmax_half"]["vctl"])
    conv = {"tmax_s": TMAX, "tmax_half_s": TMAX / 2, "max_dV_CTL_mV": float(np.max(np.abs(v_a - v_b)) * 1e3)}
    models = {}
    for m in res["tmax"]:
        a1, a2 = res["tmax"][m]["an"], res["tmax_half"][m]["an"]
        e1, e2 = edge_metrics(tu, a1), edge_metrics(tu, a2)
        conv[m] = {"max_d_amplitude": float(np.max(np.abs(np.abs(a1) - np.abs(a2)))),
                   "d_rise_10_90_ms": e2["rise_10_90_ms"] - e1["rise_10_90_ms"],
                   "d_fall_90_10_ms": e2["fall_90_10_ms"] - e1["fall_90_10_ms"]}
        x, settle = message_envelope(tu, a2, res["tmax_half"][m]["a_off"], lut)
        sp = spectra(x)
        x1, _ = message_envelope(tu, a1, res["tmax"][m]["a_off"], lut)
        sp1 = spectra(x1)
        conv[m]["d_obw99_worst_Hz"] = sp["obw99_worst_Hz"] - sp1["obw99_worst_Hz"]
        mh, per = sp.pop("_mh"), sp.pop("_per")
        models[m] = {"edges": e2, "spectrum": sp, "settle": settle,
                     "key_off_floor_dBc_dynamic": float(20 * np.log10(abs(res["tmax_half"][m]["a_off"]) + 1e-30)),
                     "ms_after_fall_edge_to_below_-50dBc": time_to_dbc(tu, a2),
                     "_mh": mh, "_per": per, "_an": a2}
        e = e2
        models[m]["pass"] = {
            "rise_fall": bool(CRIT["rise_fall_10_90_ms"][0] <= e["rise_10_90_ms"] <= CRIT["rise_fall_10_90_ms"][1]
                              and CRIT["rise_fall_10_90_ms"][0] <= e["fall_90_10_ms"] <= CRIT["rise_fall_10_90_ms"][1]),
            "obw99": bool(sp["obw99_worst_Hz"] <= CRIT["obw99_Hz_max"]),
            "timing": bool(abs(e["timing_error_rel_dot"]) <= CRIT["timing_rel_max"]),
            "settled": bool(max(settle["rise_end_dev"], settle["fall_end_dev"]) < 1e-3)}
    conv["converged"] = bool(conv["max_dV_CTL_mV"] < CRIT["conv_dvctl_mV_max"] and
                             all(conv[m]["max_d_amplitude"] < CRIT["conv_damp_max"] for m in models))
    out["convergence"] = conv
    out["c8_key_off"] = key_off_static(runs["tmax_half"])
    out["c8_key_off"]["pass"] = bool(out["c8_key_off"]["worst_key_off_dBc"] <= CRIT["key_off_dBc_max"])
    # ECR-022 sequence: switch state at the R4 write instants (must be fully off: never toggle DB5 while conducting)
    half = len(lut) // 2
    t_mute = T2 + (half + MUTE_DELAY + 1) * TICK           # +1 tick: ISR writes one tick after computing
    t_unmute = T1 - (half + UNMUTE_LEAD - 1) * TICK
    seq = {"enabled": MUTE_ON, "mute_delay_ticks": MUTE_DELAY, "unmute_lead_ticks": UNMUTE_LEAD,
           "mute_after_fall_boundary_ms": (t_mute - T2) * 1e3, "unmute_before_rise_ramp_start_ms":
           (T1 - half * TICK - t_unmute) * 1e3, "adf_mute_dB_ASSUMED_typ": ADF_MUTE_dB}
    for m in models:
        a = np.abs(models[m]["_an"])
        seq[m] = {"switch_dBc_at_mute": float(20 * np.log10(np.interp(t_mute, tu, a) + 1e-30)),
                  "switch_dBc_at_unmute": float(20 * np.log10(np.interp(t_unmute, tu, a) + 1e-30))}
    seq["never_toggles_while_conducting"] = bool(all(max(seq[m]["switch_dBc_at_mute"], seq[m]["switch_dBc_at_unmute"])
                                                     <= CRIT["key_off_dBc_max"] for m in models))
    out["mute_sequence"] = seq
    out["c8_key_off_with_mute_dBc"] = out["c8_key_off"]["worst_key_off_dBc"] - (ADF_MUTE_dB if MUTE_ON else 0.0)
    out["models"] = {m: {k: v for k, v in d.items() if not k.startswith("_")} for m, d in models.items()}
    # ECR-020 minimax figure of merit: worst normalised deviation over the models (<= 1 = all meet DR-014)
    out["minimax_J_ngspice"] = max(max(abs(d["edges"]["rise_10_90_ms"] - 5.0) / 0.5,
                                       abs(d["edges"]["fall_90_10_ms"] - 5.0) / 0.5,
                                       abs(d["edges"]["timing_error_rel_dot"]) / CRIT["timing_rel_max"])
                                   for d in models.values())
    out["driver_runs"] = {k: {"netlist": r["netlist"], "tmax_s": r["tmax"], "points": len(r["t"]), "run_s": r["run_s"]}
                          for k, r in runs.items()}
    out["notes"] = [
        "PA treated linear: nominal PA output 4.5 dBm vs P1dB 12.0 dBm (pa_sim.json); at the worst-drive corner "
        "(8.7 dBm vs P1dB 11.1 dBm) mild AM-AM compression would shorten the top of the ramp slightly (not modelled).",
        "LPF-C7E (ECR-012) and BPF: passband ~200 MHz vs ms-scale envelope -> constant gain/delay; IL cancels in dBc.",
        "SPICE .ac switch curves are mapped by the series-diode current (magnitude only); PY includes AM-PM.",
        "One-tick ISR output latency is common to all edges and does not change element lengths.",
        "Envelope LUT is UNCALIBRATED for the built switch (RK-23): TP-1A / switch_attenuation.csv calibration "
        "remains mandatory whatever these SIMULATED results show."]
    if plot:
        make_plot(out, models, tu, tag)
    return out


def make_plot(out, models, tu, tag):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.2))
    for m, d in models.items():
        sel = (tu > T1 - 0.012) & (tu < T1 + 0.012)
        ax[0].plot((tu[sel] - T1) * 1e3, np.abs(d["_an"][sel]), label=f"{m}: 10-90 {d['edges']['rise_10_90_ms']:.2f} ms")
        f, mh = d["_mh"]
        ax[1].plot(f / 1e3, 10 * np.log10(mh / mh.max() + 1e-30), lw=0.8, label=f"{m}: OBW99 {d['spectrum']['obw99_maxhold_span20k_Hz']:.0f} Hz")
        fp, pp = d["_per"]
        s = np.abs(fp) < 10_000
        ax[2].plot(fp[s] / 1e3, 10 * np.log10(pp[s] / pp.max() + 1e-30), lw=0.5, label=m)
    for x in (4.5, 5.5):
        pass
    ax[0].set_xlabel("ms from golden rise edge"); ax[0].set_ylabel("|RF amplitude| (rel. ON)"); ax[0].grid(alpha=.3); ax[0].legend(fontsize=7)
    ax[1].set_xlim(-10, 10); ax[1].set_ylim(-100, 3); ax[1].set_xlabel("kHz"); ax[1].set_ylabel("max-hold dB (RBW 100 Hz)")
    ax[1].axvline(-2.5, ls=":"); ax[1].axvline(2.5, ls=":"); ax[1].grid(alpha=.3); ax[1].legend(fontsize=7)
    ax[2].set_ylim(-120, 3); ax[2].set_xlabel("kHz"); ax[2].set_ylabel("periodic DFT dB"); ax[2].grid(alpha=.3); ax[2].legend(fontsize=7)
    fig.suptitle(f"C9 envelope/OBW99, LUT {out['lut_source']} ({out['ramp_ticks']} ticks), 20 WPM - SIMULATED")
    fig.tight_layout()
    fig.savefig(RES / f"c8_c9_envelope{'' if tag == 'firmware' else '_' + tag}.png", dpi=110)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lut", help="JSON list of ramp codes (design candidate) instead of the firmware header")
    ap.add_argument("--tag", default=None)
    a = ap.parse_args()
    if a.lut:
        lut = json.loads(Path(a.lut).read_text())
        tag = a.tag or Path(a.lut).stem
    else:
        lut = sm.load_envelope()["ramp"]
        tag = "firmware"
    RES.mkdir(parents=True, exist_ok=True)
    out = evaluate(lut, tag)
    fn = RES / f"c8_c9_envelope{'' if tag == 'firmware' else '_' + tag}.json"
    fn.write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
    c = out["convergence"]
    print(f"convergence: dV_CTL {c['max_dV_CTL_mV']:.3f} mV, converged={c['converged']}")
    for m, d in out["models"].items():
        e, s = d["edges"], d["spectrum"]
        print(f"{m:5s} rise {e['rise_10_90_ms']:.2f} fall {e['fall_90_10_ms']:.2f} ms (power {e['rise_10_90_power_ms']:.2f}/"
              f"{e['fall_90_10_power_ms']:.2f}), timing {e['timing_error_rel_dot']*100:+.3f} %, OBW99 worst "
              f"{s['obw99_worst_Hz']:.0f} Hz (per {s['obw99_periodic_full_band_Hz']:.0f}, mh {s['obw99_maxhold_span20k_Hz']:.0f}), "
              f"off->-50dBc {d['ms_after_fall_edge_to_below_-50dBc']:.2f} ms, pass {d['pass']}")
    k = out["c8_key_off"]
    print(f"C8 key-off worst {k['worst_key_off_dBc']:.1f} dBc, pass {k['pass']}; bypass C max {k['layout_bypass_C_max_pF_for_-56dBc']:.4f} pF")
    print(f"wrote {fn.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
