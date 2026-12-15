"""Parameterised 500 m link budget (R-09).

Appendix C ground-station data are [TBS]. Those inputs stay None in
design_parameters.json and the final budget status is OPEN until INSTED/TA supplies
them. The sensitivity table below uses HYPOTHETICAL values that are NOT INSTED
specifications; it only shows how margin depends on the unknowns.

FSPL(dB) = 32.44 + 20 log10(f_MHz) + 20 log10(d_km)    (course/brief formula)
Independent check: FSPL = 20 log10(4 pi d / lambda).

Run:  py calculations/link_budget.py
"""
from __future__ import annotations

import csv
import json
import math

from params import P, ensure_output_dir, meta, revision

C0 = 299_792_458.0


def fspl_formula_dB(f_MHz: float, d_km: float) -> float:
    if f_MHz <= 0 or d_km <= 0:
        raise ValueError("frequency and distance must be positive")
    return 32.44 + 20 * math.log10(f_MHz) + 20 * math.log10(d_km)


def fspl_physics_dB(f_Hz: float, d_m: float) -> float:
    if f_Hz <= 0 or d_m <= 0:
        raise ValueError("frequency and distance must be positive")
    lam = C0 / f_Hz
    return 20 * math.log10(4 * math.pi * d_m / lam)


def far_field_distance_m(f_Hz: float, antenna_span_m: float) -> float:
    """Fraunhofer distance 2D^2/lambda (and >= ~lambda) - checks 500 m is far field."""
    lam = C0 / f_Hz
    return max(2 * antenna_span_m ** 2 / lam, lam)


def budget(p_tx_dBm, tx_feeder_dB, g_tx_dBi, pol_dB, f_Hz, d_m,
           g_rx_dBi=None, rx_feed_dB=None, sens_dBm=None, impl_margin_dB=0.0) -> dict:
    if p_tx_dBm > P("carrier", "max_antenna_port_power_dBm"):
        raise ValueError("TX power above +10 dBm antenna-port limit (R-06)")
    for name, v in (("tx_feeder_dB", tx_feeder_dB), ("pol_dB", pol_dB), ("impl_margin_dB", impl_margin_dB)):
        if v < 0:
            raise ValueError(f"{name} is a loss and must be >= 0 dB")
    fspl = fspl_formula_dB(f_Hz / 1e6, d_m / 1e3)
    eirp = p_tx_dBm - tx_feeder_dB + g_tx_dBi
    res = {"eirp_dBm": eirp, "fspl_dB": fspl, "pol_loss_dB": pol_dB}
    gs_known = None not in (g_rx_dBi, rx_feed_dB, sens_dBm)
    if gs_known:
        prx = eirp - fspl - pol_dB + g_rx_dBi - rx_feed_dB
        res.update(prx_dBm=prx, sensitivity_dBm=sens_dBm,
                   margin_dB=prx - sens_dBm - impl_margin_dB,
                   status="CALCULATED")
    else:
        res.update(prx_at_gs_antenna_terminal_excl_gs_gain_dBm=eirp - fspl - pol_dB,
                   status="OPEN - Appendix C [TBS] inputs missing")
    return res


def sensitivity_table(eirp_dBm: float, fspl_dB: float, pol_dB: float) -> list[dict]:
    """HYPOTHETICAL grid - not INSTED data."""
    rows = []
    for g_rx in (0.0, 2.15, 6.0, 12.0):
        for feed in (1.0, 3.0, 6.0):
            for sens in (-90.0, -110.0, -130.0):
                prx = eirp_dBm - fspl_dB - pol_dB + g_rx - feed
                rows.append({"HYPOTHETICAL_gs_gain_dBi": g_rx, "HYPOTHETICAL_feed_loss_dB": feed,
                             "HYPOTHETICAL_sensitivity_dBm": sens, "prx_dBm": round(prx, 2),
                             "margin_dB": round(prx - sens, 2)})
    return rows


def main() -> dict:
    f = P("carrier", "f_carrier_Hz")
    d = P("link_budget_tx", "distance_m")
    p_tx = P("rf_chain_assumptions", "antenna_port_target_dBm")
    tx = "link_budget_tx"
    gs = "link_budget_gs_TBS"
    b = budget(p_tx, P(tx, "tx_feeder_loss_dB"), P(tx, "tx_antenna_gain_dBi"), P(tx, "polarization_loss_dB"),
               f, d, P(gs, "gs_antenna_gain_dBi"), P(gs, "gs_feedline_loss_dB"), P(gs, "gs_rx_sensitivity_dBm"))
    fspl_a = fspl_formula_dB(f / 1e6, d / 1e3)
    fspl_b = fspl_physics_dB(f, d)
    worst_tx = budget(P("carrier", "max_antenna_port_power_dBm") - 6.0, P(tx, "tx_feeder_loss_dB"),
                      P(tx, "tx_antenna_gain_dBi"), P(tx, "polarization_loss_dB"), f, d)
    rows = sensitivity_table(b["eirp_dBm"], b["fspl_dB"], b["pol_loss_dB"])
    result = {
        "status": b["status"],
        "parameter_revision": revision(),
        "inputs": {
            "p_tx_dBm (PROPOSED setpoint)": p_tx,
            "f_Hz": f, "d_m": d,
            "tx": {k: meta(tx, k) for k in ("tx_feeder_loss_dB", "tx_antenna_gain_dBi", "polarization_loss_dB")},
            "gs_appendix_C": {k: meta(gs, k) for k in ("gs_antenna_gain_dBi", "gs_feedline_loss_dB", "gs_rx_sensitivity_dBm")},
        },
        "fspl_formula_dB": fspl_a, "fspl_physics_dB": fspl_b, "fspl_check_diff_dB": fspl_a - fspl_b,
        "far_field_distance_m_for_1m_dipole": far_field_distance_m(f, 1.0),
        "budget": b,
        "budget_low_power_case_(target-6dB)": worst_tx,
        "sensitivity_rows_HYPOTHETICAL": len(rows),
        "stage1b_note": {
            "rtl_sdr_input_at_target_with_60dB_dBm": p_tx - 60.0,
            "comment": "RTL-SDR overload/maximum-input level not verified; confirm with INSTED before Stage 1b.",
        },
    }
    outdir = ensure_output_dir()
    (outdir / "link_budget.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    with (outdir / "link_budget_sensitivity_HYPOTHETICAL.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"FSPL formula {fspl_a:.3f} dB | physics {fspl_b:.3f} dB | diff {fspl_a - fspl_b:+.4f} dB")
    print(f"EIRP {b['eirp_dBm']:.2f} dBm; level at GS antenna (before GS gain/feed) "
          f"{b.get('prx_at_gs_antenna_terminal_excl_gs_gain_dBm', float('nan')):.2f} dBm -> {b['status']}")
    print(f"Wrote {outdir/'link_budget.json'} and sensitivity CSV (HYPOTHETICAL)")
    return result


if __name__ == "__main__":
    main()
