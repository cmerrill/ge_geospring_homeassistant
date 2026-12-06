"""Audit the 3D model placement of every footprint on the board.

    mech/.venv/Scripts/python.exe tools/audit_3d.py [BOARD]

Reads the model path, offset and scale of each footprint from the
.kicad_pcb text. Loads each STEP once (cadquery). Prints, in footprint
coordinates (mm, z = 0 at the PCB top face, + up):
  - z range of the whole model,
  - z range of the largest solid (the body),
  - x/y of the model centre minus the pad-field centre (footprint frame).
    Connectors and modules can differ on purpose; small parts should be ~0.
A top-side body should start at z = 0. A body bottom below z = -0.05 means
the body cuts into the board; above +0.05 means it floats.
"""
import math
import os
import re
import sys

import cadquery as cq

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KIPRJMOD = os.path.join(ROOT, "hw", "kicad")
KIMODELS = "C:/Program Files/KiCad/10.0/share/kicad/3dmodels"


def blocks(text):
    """Yield the text of each top-level (footprint ...) block."""
    i = 0
    while True:
        i = text.find("\n\t(footprint ", i)
        if i < 0:
            return
        depth, j = 0, i + 1
        while True:
            c = text[j]
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    break
            elif c == '"':
                j = text.index('"', j + 1)
            j += 1
        yield text[i + 1:j + 1]
        i = j


def num3(block, key):
    m = re.search(r"\(" + key + r"\s*\(xyz ([-\d.e]+) ([-\d.e]+) ([-\d.e]+)\)", block)
    return tuple(float(v) for v in m.groups()) if m else (0.0, 0.0, 0.0)


CACHE = {}


def load(path):
    if path not in CACHE:
        shape = cq.importers.importStep(path).val()
        solids = shape.Solids() or [shape]
        body = max(solids, key=lambda s: s.Volume())
        CACHE[path] = (shape.BoundingBox(), body.BoundingBox())
    return CACHE[path]


def main(board):
    text = open(board, encoding="utf-8").read()
    rows = []
    for b in blocks(text):
        ref = re.search(r'\(property "Reference" "([^"]+)"', b).group(1)
        layer = re.search(r'\(layer "([^"]+)"\)', b).group(1)
        m = re.search(r'\(model "([^"]+)"(.*?)\n\t\t\)', b, re.S)
        if not m:
            continue
        path = m.group(1).replace("${KIPRJMOD}", KIPRJMOD).replace("${KICAD10_3DMODEL_DIR}", KIMODELS)
        mb = m.group(2)
        off, sc, rot = num3(mb, "offset"), num3(mb, "scale"), num3(mb, "rotate")
        if not os.path.exists(path):
            rows.append((ref, os.path.basename(path), "MISSING"))
            continue
        bb, body = load(path)
        z = lambda v: v * sc[2] + off[2]
        # model centre in footprint coordinates (KiCad: scale, rotate -rz, offset; 3D y up)
        cx, cy = (bb.xmin + bb.xmax) / 2 * sc[0], (bb.ymin + bb.ymax) / 2 * sc[1]
        a = math.radians(-rot[2])
        mx = cx * math.cos(a) - cy * math.sin(a) + off[0]
        my = -(cx * math.sin(a) + cy * math.cos(a) + off[1])
        pads = [(float(x), float(y)) for x, y in
                re.findall(r'\(pad "[^"]*" (?:smd|thru_hole) \w+\s*\(at ([-\d.]+) ([-\d.]+)', b)]
        if pads:
            px = (min(p[0] for p in pads) + max(p[0] for p in pads)) / 2
            py = (min(p[1] for p in pads) + max(p[1] for p in pads)) / 2
        else:
            px = py = 0.0
        rows.append((ref, layer, os.path.basename(path), off, rot,
                     (z(bb.zmin), z(bb.zmax)), (z(body.zmin), z(body.zmax)),
                     (mx - px, my - py)))
    print(f"{'ref':5} {'model':34} {'offset':>22} {'model z':>15} {'body z':>15} {'model-pads dxy':>14}  flag")
    for r in sorted(rows, key=lambda r: r[0]):
        if r[-1] == "MISSING":
            print(f"{r[0]:5} {r[1]:34} MISSING")
            continue
        ref, layer, name, off, rot, mz, bz, ctr = r
        flag = ""
        if bz[0] < -0.05:
            flag = "BODY BELOW BOARD TOP"
        elif bz[0] > 0.05:
            flag = "body floats"
        if abs(ctr[0]) > 0.3 or abs(ctr[1]) > 0.3:
            flag += " XY OFF PADS"
        print(f"{ref:5} {name[:34]:34} {'%.3f %.3f %.3f' % off:>22} {mz[0]:6.2f}..{mz[1]:6.2f} "
              f"{bz[0]:6.2f}..{bz[1]:6.2f} {ctr[0]:6.2f},{ctr[1]:6.2f}  {flag}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(KIPRJMOD, "geospring_adapter.kicad_pcb"))
