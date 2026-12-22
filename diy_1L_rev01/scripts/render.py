"""Render previews and 1:1 artwork from geom.json (system python + matplotlib)."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.path import Path as MPath
from matplotlib.patches import PathPatch

from common import ROOT

CU = "#c87533"
SILK = "#f5f5f0"
BOARD = "#1f4d2b"


def ppath(polys, dx=0.0, dy=0.0, mirror_x=None):
    verts, codes = [], []

    def ring(r):
        if not r:
            return
        for i, (x, y) in enumerate(r):
            x, y = x + dx, y + dy
            if mirror_x is not None:
                x = 2 * mirror_x - x
            verts.append((x, y))
            codes.append(MPath.MOVETO if i == 0 else MPath.LINETO)
        verts.append(verts[-len(r)])
        codes.append(MPath.CLOSEPOLY)
    for p in polys:
        ring(p["o"])
        for h in p["h"]:
            ring(h)
    if not verts:
        return None
    return MPath(verts, codes)


def draw(ax, polys, color, alpha=1.0, z=1, **kw):
    pp = ppath(polys, **kw)
    if pp is not None:
        ax.add_patch(PathPatch(pp, facecolor=color, edgecolor="none", alpha=alpha, zorder=z))


def preview(project, scale_px_per_mm=12, out=None):
    g = json.loads((ROOT / project / "geom.json").read_text())
    x0, y0, x1, y1 = g["edge"]
    w, h = x1 - x0, y1 - y0
    fig = plt.figure(figsize=(w * scale_px_per_mm / 100, h * scale_px_per_mm / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.add_patch(plt.Rectangle((x0, y0), w, h, color=BOARD, zorder=0))
    draw(ax, g["B.Cu"], CU, 1.0, 1)
    for (x, y, d) in g["drills"]:
        ax.add_patch(plt.Circle((x, y), d / 2, color="#111111", zorder=2))
    draw(ax, g["F.SilkS"], SILK, 1.0, 3)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y1, y0)
    ax.set_aspect("equal")
    ax.axis("off")
    out = out or ROOT / project / f"{project}_preview.png"
    fig.savefig(out, dpi=100)
    plt.close(fig)
    return out


if __name__ == "__main__":
    import sys
    for p in sys.argv[1:]:
        print(preview(p))
