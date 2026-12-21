"""Pure-python copy of pcb_lib.check_angles (no pcbnew needed)."""
import math


def check(tracks):
    bad = []
    for net, pts, w in tracks:
        for a, b in zip(pts, pts[1:]):
            ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 45
            if min(ang, 45 - ang) > 0.05:
                bad.append(f"{net}: off-45 {a}->{b}")
        for a, b, c in zip(pts, pts[1:], pts[2:]):
            v1 = (a[0] - b[0], a[1] - b[1]); v2 = (c[0] - b[0], c[1] - b[1])
            n1, n2 = math.hypot(*v1), math.hypot(*v2)
            if n1 and n2 and (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2) > 0.01:
                bad.append(f"{net}: acute corner {b}")
    return bad
