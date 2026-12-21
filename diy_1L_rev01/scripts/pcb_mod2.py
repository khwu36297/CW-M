"""MOD2 PCB: RF chain on one B.Cu layer.

Layout rule: RF line at y = 28 (J201/J202 aligned); everything that goes to GND (shunt caps,
coils, emitter networks, feedback) sits ABOVE the line, every DC/bias/control part sits BELOW it,
so no DC trace ever crosses the RF line.  Supplies enter at the bottom edge (J204), control at the
left edge (J203).  Crossings inside the DC area use resistor/RFC bodies as bridges (template §1.3).
"""
import sys
from pcb_lib import Board, Router, W_RF, W_PWR, W_SIG, check_angles

W, H = 192.0, 76.0
Y = 28.0
P = {  # ref: (x, y, rot)
    "J201": (0, Y, 90), "C201": (7, Y, 0), "C202": (12.3, Y, 90), "L201": (16.5, Y - 2.54, 90),
    "C203": (20.6, Y, 0), "C204": (26, Y, 90), "L202": (31.5, 21.5, 0), "C205": (32.5, Y, 0),
    "C206": (38, Y, 90), "L203": (42.1, Y - 2.54, 90), "C207": (46.2, Y, 0),
    "L204": (51.2, Y, -90), "D201": (53.8, Y, 0), "D202": (64, 35.62, 90), "C211": (66.5, 35.62, 0),
    "L205": (72, Y, -90), "C208": (48.2, 38.16, -90), "Q203": (56.28, 42, 180), "R202": (59.2, 42, -90),
    "R201": (47, 63.5, 90), "Q204": (68.4, 45, 180), "R205": (71, 45, -90), "R204": (61, 63.5, 90),
    "D203": (78, 41, -90), "C210": (74.8, 41, -90), "C209": (81.2, 44, -90), "R203": (74.5, 63.5, 90),
    "C212": (79, Y, 0), "Q201": (85, Y - 2.54, 0), "R212": (79.5, 24, 90), "TP201": (85, 17, 0),
    "R211": (87.54, 31.5, -90), "R210": (84, 68, 90), "L206": (92.5, 41.16, 90), "R213": (92.5, 58, -90),
    "C217": (94.5, 47, 0), "C218": (94.5, 51, 0),
    "C219": (95, 25.46, 0), "R214": (100.5, 25.46, 90), "R215": (104, 25.46, 0), "R216": (117.5, 25.46, 90),
    "C220": (121, Y, 90), "L207": (127, Y, 0), "C221": (132.5, Y, 0), "R217": (137.5, Y, 0),
    "Q202": (152.5, Y, 0), "R218": (149.3, 23.3, 90), "C222": (152, 13.14, 0), "L208": (149.3, 41.66, 90),
    "R219": (133, 20, 0), "C223": (128, 20, 0),
    "C225": (161.5, 24, 90), "C226": (165, 24, 90), "C227": (168.5, 24, 90), "C228": (172, 24, 90),
    "R222": (175.5, 24, 90), "TP202": (157.58, 18.5, 0),
    "L209": (155.04, 45.66, 90), "R223": (155.04, 49, -90), "C229": (159, 50, 90), "C230": (162, 55, 90),
    "C231": (165.5, 57, 0),
    "R220": (146, 63.5, 90), "RV201": (139, 49.5, 0), "R221": (132.4, 44.92, -90), "C224": (146.5, 44, -90),
    "R224": (159.5, 33, 0), "C232": (170.5, 29.5, 90), "L210": (177, 33, 0), "C233": (182, 33, 0),
    "J202": (W, Y, -90),
    "J203": (6.5, 47, 0), "R206": (9, 42, 0), "C213": (22, 42, 90), "R207": (25, 42, 0),
    "C214": (38, 42, 90), "R208": (9.5, 49.54, 0), "C215": (22.5, 49.54, -90), "R209": (25.5, 49.54, 0),
    "C216": (38.5, 49.54, -90),
    "J204": (32, 69.7, 180), "C234": (40, 70, 0), "C235": (113, 69, 0),
    "H201": (4, 4, 0), "H202": (W - 4, 4, 0), "H203": (4, H - 4, 0), "H204": (W - 4, H - 4, 0),
}


def build(route_auto=True):
    b = Board("mod2_rf_chain", W, H, title="MOD2 RF chain")
    b.outline()
    for ref, (x, y, r) in P.items():
        b.place(ref, x, y, r)
    missing = set(b.comps) - set(P)
    if missing:
        print("NOT PLACED:", sorted(missing))
    rf, pw, sg = W_RF, W_PWR, W_SIG
    # ---------------- RF path (hand drawn)
    b.r("J201.1", "C201.1", w=rf)
    b.r("C201.2", "C202.1", "L201.1", "C203.1", w=rf)
    b.r("C203.2", "C204.1", "C205.1", w=rf)
    b.r((28.96, Y), "L202.1", w=rf)
    b.r("C205.2", "C206.1", "L203.1", "C207.1", w=rf)
    b.r("C207.2", "L204.1", "D201.1", w=rf)
    b.r("D201.2", "D202.2", "L205.1", "C212.1", w=rf)
    b.r("C212.2", "Q201.2", w=rf)
    b.r("Q201.2", "R211.1", w=rf)
    b.track([b.P("Q201.1"), (83.54, 24), b.P("R212.1")], rf, b.net_of("Q201.1"))
    b.r("Q201.1", "TP201.1", w=sg)
    b.r("Q201.3", "C219.1", w=rf)
    b.track([(90.08, 25.46), (92.5, 27.88), (92.5, 31.0)], rf, b.net_of("Q201.3"))
    b.r("C219.2", "R214.1", "R215.1", w=rf)
    b.track([b.P("R215.2"), b.P("R216.1"), (120.04, 28.0), b.P("C220.1"), b.P("L207.1")], rf,
            b.net_of("R215.2"))
    b.r("L207.2", "C221.1", w=rf)
    b.r("C221.2", "R217.1", w=rf)
    b.r("R217.2", "Q202.1", w=rf)
    b.r("R218.1", (149.3, Y), w=rf)
    b.r("L208.2", (149.3, Y), w=sg)
    b.r("R218.2", "C222.1", w=sg)
    # feedback C223/R219 above the line
    b.track([b.P("C223.1"), (128, 23.3), b.P("R218.1")], sg, b.net_of("C223.1"))
    b.r("C223.2", "R219.1", w=sg)
    b.track([b.P("Q202.2"), (155.04, 20), b.P("R219.2")], sg, b.net_of("Q202.2"))
    # emitter network above the line
    b.track([b.P("Q202.3"), (157.58, 24), b.P("C225.1"), b.P("C226.1"), b.P("C227.1"), b.P("C228.1"),
             b.P("R222.1")], rf, b.net_of("Q202.3"))
    b.r("Q202.3", "TP202.1", w=sg)
    # collector: down to the output line (y 33) and the RFC
    b.track([b.P("Q202.2"), (155.04, 33.0), b.P("L209.2")], rf, b.net_of("Q202.2"))
    b.r((155.04, 33.0), "R224.1", w=rf)
    b.r("R224.2", "L210.1", w=rf)
    b.r((170.5, 33.0), "C232.1", w=rf)
    b.r("L210.2", "C233.1", w=rf)
    b.track([b.P("C233.2"), (184.5, 29.5), (186.0, 28), b.P("J202.1")], rf, b.net_of("C233.2"))
    # ---------------- power buses
    b.track([b.P("J204.2"), (27, 63.5), (155.04, 63.5)], pw, "+12V")
    b.track([b.P("J204.1"), (32, 73.6), (92.5, 73.6)], pw, "+15V")
    for r in ("R210.1", "R213.2"):
        x, y = b.P(r)
        b.track([(x, y), (x, 73.6)], pw, "+15V")
    for r in ("R223.2",):
        x, y = b.P(r)
        b.track([(x, y), (x, 63.5)], pw, "+12V")
    # ---------------- control chains
    b.r("J203.1", (6.5, 42), "R206.1", w=sg)
    b.r("R206.2", "C213.1", "R207.1", w=sg)
    b.r("R207.2", "C214.1", w=sg)
    b.track([b.P("C214.1"), (40, 42), (40, 33), (53.74, 33), b.P("Q203.2")], sg, b.net_of("C214.1"))
    b.r("J203.2", "R208.1", w=sg)
    b.r("R208.2", "C215.1", "R209.1", w=sg)
    b.r("R209.2", "C216.1", w=sg)
    b.track([b.P("C216.1"), (41.5, 49.54), (41.5, 58), (65.86, 58), b.P("Q204.2")], sg, b.net_of("C216.1"))
    # ---------------- switch bias (hand)
    b.r("L204.2", "Q203.3", w=sg)
    b.r("L204.2", "C208.1", w=sg)
    b.track([b.P("R201.2"), (47, 45.8), (51.2, 41.6)], sg, b.net_of("R201.2"))
    b.r("Q203.1", "R202.1", w=sg)
    b.track([b.P("D202.1"), (64, 38.0), (63.32, 38.68), b.P("Q204.3")], sg, b.net_of("D202.1"))
    b.r("D202.1", "C211.1", w=sg)
    b.track([b.P("R204.2"), (61, 47.32), b.P("Q204.3")], sg, b.net_of("R204.2"))
    b.r("Q204.1", "R205.1", w=sg)
    b.track([b.P("R210.2"), (84, 35.04), b.P("R211.1")], sg, b.net_of("R210.2"))
    b.track([b.P("L206.1"), b.P("R213.1")], pw, b.net_of("L206.1"))
    b.r((92.5, 47), "C217.1", w=sg)
    b.r((92.5, 51), "C218.1", w=sg)
    b.track([b.P("L209.1"), b.P("R223.1")], pw, b.net_of("L209.1"))
    # ---------------- the rest: grid router
    done_nets = {n for n, _, _ in b.tracks}
    if route_auto:
        rt = Router(b)
        todo = []
        for (ref, pin), net in sorted(b.pin_net.items()):
            pass
        nets = {}
        for (ref, pin), net in b.pin_net.items():
            nets.setdefault(net, []).append(f"{ref}.{pin}")
        fails = []
        for net, pads in sorted(nets.items()):
            if net == "GND" or len(pads) < 2:
                continue
            pads = sorted(set(pads), key=lambda s: b.P(s))
            have = [p for n, pts, w in b.tracks if n == net for p in pts]
            near = lambda q, pts: any(abs(q[0] - r[0]) < 0.4 and abs(q[1] - r[1]) < 0.4 for r in pts)
            comp = [b.P(x) for x in pads if near(b.P(x), have)] + have
            if not comp:
                comp = [b.P(pads[0])]
            rest = [x for x in pads if not near(b.P(x), comp)]
            w = pw if net.startswith("+") else sg
            while rest:
                pad, tgt = min(((x, c) for x in rest for c in comp),
                               key=lambda t: (b.P(t[0])[0] - t[1][0]) ** 2 + (b.P(t[0])[1] - t[1][1]) ** 2)
                try:
                    pts = rt.route(net, pad, tgt, w=w)
                    comp += pts
                except RuntimeError as e:
                    fails.append(str(e))
                rest.remove(pad)
        if fails:
            print("ROUTE FAIL:", *fails, sep="\n  ")
    b.full_connect("J201", "J202")
    b.gnd_zone()
    # ---------------- silkscreen
    b.text("MOD2  RF CHAIN 146.85 MHz  rev0.1  (1-layer B.Cu)", 96, 3.0, 1.4, bold=True)
    b.text("<- RF IN (CLK from MOD1)", 14, 38.2, 1.0)
    b.text("RF OUT -> 30dB ATT", 180, 40.0, 1.0)
    b.text("PWR IN: 1=+15V 2=+12V 3=GND", 32, 61.0, 1.0)
    b.text("CTL 1=ON 2=OFF 3=GND", 3.0, 49.5, 0.8, rot=90)
    b.text("E B C", 87.0, 22.0, 0.8)
    b.text("B C E (2SC1970 tab=C)", 168, 38.0, 0.9)
    b.text("E B C", 56.3, 47.8, 0.8)
    b.text("E B C", 66.5, 50.6, 0.8)
    b.text("BPF  L1/L3 1.8t  L2 2.0t", 22, 12.0, 1.0)
    refpos = {"J204": (22, 59.5), "Q203": (52, 46.2), "Q204": (62.0, 51.8), "C201": (8.2, 32.0),
              "C202": (11.0, 23.0), "C203": (21.8, 32.0), "C204": (25.0, 23.0), "C205": (33.8, 32.0),
              "C206": (37.0, 23.0), "L206": (96.5, 36.0), "R211": (85.2, 43.5), "R221": (128.6, 50.0),
              "C228": (169.8, 15.5), "C213": (19.5, 36.0), "C210": (72.0, 39.2), "J201": (7.4, 21.5),
              "C207": (47.4, 32.0)}
    for r, (x, y) in refpos.items():
        b.ref_at(r, x, y)
    return b


if __name__ == "__main__":
    b = build("--noauto" not in sys.argv)
    out = b.save()
    print("saved", out, "angle problems:", check_angles(b.tracks)[:10])
