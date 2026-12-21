import sys, pcbnew
from pcb_lib import load_fp, FPDIR, LOCAL, mm
from common import FP
for k, v in FP.items():
    lib, name = v.split(":")
    path = LOCAL if lib == "cwdiy" else FPDIR / f"{lib}.pretty"
    fp = load_fp(str(path), name)
    pads = [(p.GetNumber(), round(mm(p.GetPosition().x), 2), round(mm(p.GetPosition().y), 2)) for p in fp.Pads()]
    bb = fp.GetCourtyard(pcbnew.F_CrtYd).BBox() if fp.GetCourtyard(pcbnew.F_CrtYd).OutlineCount() else None
    cy = (round(mm(bb.GetLeft()),1), round(mm(bb.GetTop()),1), round(mm(bb.GetRight()),1), round(mm(bb.GetBottom()),1)) if bb else None
    print(k, name, pads[:6] if len(pads) < 12 else (len(pads), pads[:3], pads[19:21], pads[20:22]), "crtyd", cy)
