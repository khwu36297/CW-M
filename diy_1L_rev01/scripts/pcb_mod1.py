"""MOD1 PCB: power (19 V -> 15/12/5/3.3 V), Raspberry Pi Pico, Si5351A (MSOP-10 on B.Cu).

Regulators along the top edge (tabs outward for heatsinks), VIN_P bus along the top edge above
their pins, J101 (VIN) and J103 (power out) terminals at the left/right edges with wire entry
outward, Pico with its USB at the left edge, Si5351A + crystal + SMA at the bottom right.
"""
import sys
from pcb_lib import Board, Router, W_RF, W_PWR, W_SIG, check_angles

W, H = 100.0, 70.0
P = {
    "J101": (5.5, 17, 90), "F101": (13.8, 17, 0), "D101": (24.5, 5, -90),
    "C101": (30.5, 15.5, -90), "C102": (20, 6, -90),
    "U103": (36, 6, 0), "C107": (41.08, 12, 0), "C108": (41.08, 17, 0),
    "U102": (56, 6, 0), "C105": (66, 19, 90), "C106": (71.5, 19, 90),
    "U101": (74, 6, 0), "C103": (82.5, 14, 90), "C104": (87.5, 14, 90),
    "J103": (94.5, 14, -90),
    "D102": (6, 38, 90), "R105": (14, 27, 0), "D104": (29.54, 27, 180),
    "A101": (1.67, 60, 90),
    "JP101": (39, 33, 0), "R104": (46, 38, 90), "D103": (51.2, 27.84, 180), "SW101": (56.43, 37.5, 180),
    "J104": (55, 49, 0),
    "U104": (68, 30, 0), "C109": (65.0, 30, 180), "C110": (76, 36, 90),
    "R101": (59.5, 34.44, -90), "R102": (63, 47.2, 90),
    "U105": (72, 52, 0), "Y101": (60, 52.62, -90), "C111": (69.5, 47, 90), "C112": (75, 47, 90),
    "C113": (79, 47, 90),
    "C114": (87.5, 56.27, 180), "J102": (W, 56.27, -90),
    "H101": (4, 4, 0), "H102": (W - 4, 4, 0), "H103": (4, H - 3, 0), "H104": (W - 4, H - 3, 0),
}


def fan(b, pads, dirx, pitch=1.27, w=0.3):
    """MSOP side fan-out with parallel 45-degree runs: traces that move further turn earlier."""
    pts = sorted(pads, key=lambda s: b.P(s)[1])
    yc = sum(b.P(s)[1] for s in pts) / len(pts)
    offs = {s: (b.P(s)[1] - yc) / 0.5 * (pitch - 0.5) for s in pts}
    omax = max(abs(o) for o in offs.values())
    x0 = b.P(pts[0])[0] + dirx * 1.15
    ends = {}
    for s in pts:
        px, py = b.P(s)
        o = offs[s]
        xt = x0 + dirx * (omax - abs(o))
        xe = x0 + dirx * (omax + 1.0)
        path = [(px, py), (xt, py)]
        if abs(o) > 1e-6:
            path.append((xt + dirx * abs(o), py + o))
        path.append((xe, py + o))
        b.track(path, w, b.net_of(s))
        ends[s] = (round(xe, 4), round(py + o, 4))
    return ends


def build():
    b = Board("mod1_power_mcu_clock", W, H, title="MOD1")
    b.outline()
    for ref, (x, y, r) in P.items():
        b.place(ref, x, y, r, back=(ref == "U105"))
    miss = set(b.comps) - set(P)
    if miss:
        print("NOT PLACED:", sorted(miss))
    pw, sg = W_PWR, W_SIG
    # VIN path and VIN_P bus along the top edge
    b.r("J101.1", "F101.1", w=pw)
    vin = b.net_of("D101.1")
    b.track([b.P("C102.1"), (20, 2.2), (74, 2.2)], pw, vin)
    for r in ("D101.1", "C101.1"):
        x, y = b.P(r)
        b.track([(x, 2.2), (x, y)], pw, vin)
    for u in ("U103", "U102", "U101"):
        x, y = b.P(f"{u}.1")
        b.track([(x, 2.2), (x, y)], pw, vin)
    # rails + local decoupling
    b.track([b.P("U101.3"), (79.08, 14), b.P("J103.1")], pw, "+15V")
    b.track([b.P("U102.3"), (61.08, 19), b.P("J103.2")], pw, "+12V")
    b.track([b.P("U103.3"), (41.08, 24), (6, 24), b.P("D102.2")], pw, "+5V")
    b.track([(41.08, 24), (73.08, 24), b.P("U104.3")], pw, "+5V")
    b.track([b.P("R105.1"), (14, 24)], pw, "+5V")
    b.r("R105.2", "D104.2", w=sg)
    b.track([b.P("D102.1"), (6, 40), (4.21, 41.79), b.P("A101.39")], pw, b.net_of("D102.1"))
    # +3V3: U104 OUT -> pull-ups -> node above the Si5351A
    v33 = "+3V3"
    b.track([b.P("U104.1"), b.P("C109.1")], pw, v33)
    b.track([b.P("U104.1"), (68, 34.44), b.P("R101.1")], sg, v33)
    b.track([(68, 34.44), (68, 37.04), b.P("R102.2")], sg, v33)
    b.track([(68, 37.04), (72, 41.04), (72, 47.0)], sg, v33)
    b.track([b.P("C111.1"), (72, 47)], sg, v33)
    # Si5351A: VDD inward under the body, VDDO / GND / CLK0 fan right, I2C + XTAL fan left
    b.track([b.P("U105.1"), (70.95, 53.0), (72.0, 53.0), (72.0, 47.0)], 0.3, v33)
    b.track([b.P("U105.7"), (75.25, 51.5), (76.5, 50.25), (76.5, 47.0), (72.0, 47.0)], 0.3, v33)
    b.track([b.P("U105.8"), (76.0, 52.0)], 0.3, "GND")
    b.track([b.P("U105.10"), (75.25, 53.0), (76.5, 54.25), (78.52, 56.27), b.P("C114.2")], 0.3,
            b.net_of("U105.10"))
    b.r("C114.1", "J102.1", w=W_RF)
    b.track([b.P("C113.1"), (76.5, 47.0)], sg, v33)
    ends = fan(b, ["U105.5", "U105.4", "U105.3", "U105.2"], -1)
    # I2C channel under the Pico: SDA y 44.0, SCL y 46.6
    sda, scl = b.net_of("U105.5"), b.net_of("U105.4")
    b.track([b.P("A101.6"), (14.37, 44.6), b.P("R101.2")], sg, sda)
    b.track([b.P("A101.21"), (49.93, 37.5)], sg, b.net_of("A101.21"))
    b.track([b.P("R101.2"), (ends["U105.5"][0], 44.6), ends["U105.5"]], sg, sda)
    b.track([b.P("R102.1"), (63, ends["U105.4"][1]), ends["U105.4"]], sg, scl)
    b.track([b.P("A101.7"), (16.91, 47.2), b.P("R102.1")], sg, scl)
    b.r("JP101.2", "A101.28", w=sg)          # JP101 GND pad sits in a pour pocket
    b.rule_area("MSOP_FAN", 63.5, 46.0, 80.5, 57.0)
    # route everything else with the grid router (targets may be fan-out ends)
    rt = Router(b)
    nets = {}
    for (ref, pin), net in b.pin_net.items():
        nets.setdefault(net, []).append(f"{ref}.{pin}")
    fails = []
    for net, pads in sorted(nets.items(), key=lambda kv: (kv[0] not in ("SDA", "SCL", "/SDA", "/SCL"), kv[0])):
        if net == "GND" or len(pads) < 2:
            continue
        have = [p for n, pts, w in b.tracks if n == net for p in pts]
        near = lambda q, pts: any(abs(q[0] - r[0]) < 0.4 and abs(q[1] - r[1]) < 0.4 for r in pts)
        tgt_of = {s: (ends[s] if s in ends else b.P(s)) for s in pads}
        comp = [tgt_of[s] for s in pads if near(tgt_of[s], have)] + have
        if not comp:
            comp = [tgt_of[pads[0]]]
        rest = [s for s in pads if not near(tgt_of[s], comp)]
        w = pw if net.startswith("+") or net.startswith("VIN") else sg
        while rest:
            s, c = min(((x, c) for x in rest for c in comp),
                       key=lambda t: (tgt_of[t[0]][0] - t[1][0]) ** 2 + (tgt_of[t[0]][1] - t[1][1]) ** 2)
            try:
                pts = rt.route(net, tgt_of[s], c, w=w)
                comp += pts
            except RuntimeError as e:
                fails.append(f"{s}: {e}")
            rest.remove(s)
    if fails:
        print("ROUTE FAIL:", *fails, sep="\n  ")
    b.full_connect("J102")
    b.gnd_zone()
    b.text("MOD1  POWER / PICO / Si5351A  rev0.1", 50, 66.5, 1.3, bold=True)
    b.text("<- USB", 3.0, 51.0, 1.0, rot=90)
    b.text("<- 19V IN (+ top)", 13, 21.2, 0.9)
    b.text("PWR OUT -> MOD2", 80, 28.5, 0.9)
    b.text("CLK OUT ->", 92, 61.5, 0.9)
    b.text("CTL->MOD2", 52.6, 51.5, 0.8, rot=90)
    b.text("Si5351A on copper side", 72, 59.0, 0.8)
    for r, (x, y, a) in {"R101": (57.2, 39.5, 90), "R102": (65.3, 42.0, 90), "A101": (25, 52, 0),
                         "C108": (47.5, 19.5, 0), "C102": (17.3, 8.5, 0), "C106": (74.3, 16.5, 0),
                         "C104": (90.6, 7.0, 0), "J101": (13.6, 11.5, 0), "J103": (88.0, 22.5, 0)}.items():
        b.ref_at(r, x, y, a)
    return b


if __name__ == "__main__":
    b = build()
    out = b.save()
    print("saved", out, "angle problems:", check_angles(b.tracks)[:10])
