"""Single source of design values for the DIY 1-layer CW transmitter rev 0.1.

Every value carries a status: CALCULATED (formula), PROPOSED (engineering choice),
SIMULATED (checked in ngspice with THT parasitics), OPEN (bench measurement needed).
"""
from __future__ import annotations

import math

F0 = 146.850e6
W0 = 2 * math.pi * F0
Z0 = 50.0

E12 = [1.0, 1.2, 1.5, 1.8, 2.2, 2.7, 3.3, 3.9, 4.7, 5.6, 6.8, 8.2]


def e12_values(lo=0.5, hi=1e6):
    out = []
    for dec in range(-1, 7):
        for m in E12:
            v = round(m * 10 ** dec, 6)
            if lo <= v <= hi:
                out.append(v)
    return sorted(set(out))


def nearest_e12(v):
    return min(e12_values(), key=lambda x: abs(math.log(x / v)))


# ---------------------------------------------------------------- THT parasitics
PAR = {
    "L_lead_shunt_C": 3.0e-9,    # disc C0G, 2.5 mm pitch, lead + pad to pour (template 2.5-3.5 nH)
    "L_lead_series_C": 2.5e-9,
    "ESR_C0G": 0.15,
    "Q_aircoil": 150.0,           # 0.5 mm enamelled, 5 mm ID, at 147 MHz (conservative)
    "C_aircoil": 0.3e-12,         # inter-winding
    "L_lead_R": 4.0e-9,           # 1/4 W axial, 10.16 mm pitch, lying flat
    "L_lead_TO39": 3.0e-9,
    "L_lead_DIP_pin": 6.0e-9,     # adapter pin + socket, per pin
    "RFC_L": 0.47e-6, "RFC_SRF": 450e6, "RFC_Q": 30.0,
}

# ---------------------------------------------------------------- BPF (RevA §4, modified D3)
# 3-pole 0.1 dB Chebyshev, FBW 5 %, top-C coupled shunt resonators.
BPF_G = (1.0316, 1.1474, 1.0316)
BPF_FBW = 0.05
BPF_QE = BPF_G[0] / BPF_FBW                       # 20.63
BPF_K = BPF_FBW / math.sqrt(BPF_G[0] * BPF_G[1])  # 0.0460
BPF_CNODE = 47e-12                                # total node C at resonance (design choice)
BPF_CK_IDEAL = BPF_K * BPF_CNODE
_Rp = BPF_QE / (W0 * BPF_CNODE)
_Qs = math.sqrt(_Rp / Z0 - 1)
BPF_CA_IDEAL = 1 / (W0 * _Qs * Z0)

# ---------------------------------------------------------------- LPF (RevA §8)
LPF_FC = 170e6
LPF_G = [2 * math.sin((2 * k - 1) * math.pi / 18) for k in range(1, 10)]
LPF_IDEAL = []
for k, g in enumerate(LPF_G, start=1):
    wc = 2 * math.pi * LPF_FC
    if k % 2:   # series L
        LPF_IDEAL.append(("L", g * Z0 / wc))
    else:
        LPF_IDEAL.append(("C", g / (Z0 * wc)))


def wheeler_turns(L_h, d_wire=0.5e-3, id_=5.0e-3, pitch=0.8e-3):
    """Turns for a single-layer air coil (Wheeler), d and l in inches."""
    d_in = (id_ + d_wire) / 25.4e-3
    best = None
    for n10 in range(5, 300):
        n = n10 / 10
        l_in = max(n * pitch, d_wire) / 25.4e-3
        L = d_in ** 2 * n ** 2 / (18 * d_in + 40 * l_in) * 1e-6
        if best is None or abs(L - L_h) < abs(best[1] - L_h):
            best = (n, L)
    return best


def coil_length_mm(n, pitch=0.8):
    return n * pitch
