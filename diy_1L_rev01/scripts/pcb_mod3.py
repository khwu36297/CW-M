"""MOD3 PCB: 9-pole LPF, zig-zag rows so neighbouring air coils are orthogonal (90 deg)."""
import json
from pcb_lib import Board, W_RF, check_angles

W, H = 83.0, 40.0
YA, YB = 16.0, 23.62


def build():
    b = Board("mod3_lpf", W, H, title="MOD3 LPF")
    b.outline()
    b.place("J301", 0, YA, 90)
    b.place("J302", W, YA, -90)
    b.place("L301", 11.54, YA, 0)
    b.place("C301", 19.5, YA - 1.25, 90)
    b.place("L302", 25.5, (YA + YB) / 2, -90)
    b.place("C302", 31.5, YB + 1.25, -90)
    b.place("L303", 41.31, YB, 0)
    b.place("C303", 51.0, YB + 1.25, -90)
    b.place("L304", 57.0, (YA + YB) / 2, 90)
    b.place("C304", 63.0, YA - 1.25, 90)
    b.place("L305", 71.54, YA, 0)
    for i, (x, y) in enumerate(((4, 4), (W - 4, 4), (4, H - 4), (W - 4, H - 4))):
        b.place(f"H30{i+1}", x, y)
    w = W_RF
    b.r("J301.1", "L301.1", w=w)
    b.r("L301.2", "C301.1", "L302.1", w=w)
    b.r("L302.2", "C302.1", "L303.1", w=w)
    b.r("L303.2", "C303.1", "L304.1", w=w)
    b.r("L304.2", "C304.1", "L305.1", w=w)
    b.r("L305.2", "J302.1", w=w)
    b.full_connect("J301", "J302")
    b.gnd_zone()
    # silkscreen
    b.text("MOD3  9-pole LPF fc 170 MHz  rev0.1", W / 2, 3.2, 1.3, bold=True)
    b.text("<- IN (from 30dB ATT)", 13, 30.5, 1.0)
    b.text("ANT ->", W - 9, 30.5, 1.0)
    b.text("coils: L1/L5 1.4t  L2/L4 3.6t  L3 4.3t  (0.5mm Cu, ID5mm)", W / 2, H - 5.0, 0.9)
    b.text("C: C0G/NP0 shortest leads", W / 2, H - 3.2, 0.9)
    for r, (x, y) in {"L301": (11.54, YA - 4.2), "L302": (21.2, 19.8), "L303": (41.31, YB + 4.4),
                      "L304": (61.3, 19.8), "L305": (71.54, YA - 4.2), "C301": (19.5, 11.0),
                      "C302": (31.5, 28.4), "C303": (51.0, 28.4), "C304": (63.0, 11.0),
                      "J301": (6.5, 9.0), "J302": (W - 6.5, 9.0)}.items():
        b.ref_at(r, x, y, 90 if r in ("L302", "L304") else 0)
    return b


if __name__ == "__main__":
    b = build()
    out = b.save()
    probs = check_angles(b.tracks)
    print("saved", out, "angle problems:", probs)
