"""GeoSpring adapter enclosure, rev A (CadQuery).

    mech/.venv/Scripts/python.exe mech/enclosure.py [--check]

Writes mech/out/{base,lid}.{step,stl} and mech/out/assembly.step.
--check also loads build/board.step (kicad-cli pcb export step --subst-models)
and reports any overlap between the board parts and the enclosure.

Frame: X = board x - 28, Y = 22 - board y (cable edge at -Y), Z up from the
outside of the base floor. Board numbers come from tools/gen_pcb.py.
"""
import os
import sys

import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")

# --- board (tools/gen_pcb.py) ---
BW, BH, BT = 56.0, 44.0, 1.6
HOLES = [(2.6, 2.6), (53.4, 2.6), (2.6, 41.4)]
USB_X = 11.0                    # J2 centre (board x)
RJ_X = 45.5                     # J1 centre (board x)
SW = [(8.8, 4.6), (47.0, 4.6)]  # RESET, BOOT
LEDS = [(14.8, 2.4), (14.8, 4.8)]  # D4 status, D5 bus

# --- enclosure parameters ---
WALL, FLOOR, ROOF = 2.0, 2.5, 2.0
GAP = 0.4                       # board to wall, sides and back
FRONT_GAP = 0.2                 # connectors are flush with the board edge
BAY = 13.0                      # antenna bay behind the board (>= 10 mm, R-5)
STANDOFF = 4.0                  # floor to board bottom
RJ_TOP = 9.55                   # RJ45 height above the board
HEADROOM = 0.75
LAP_H, LAP_T, FIT = 2.0, 1.0, 0.15
R_OUT = 3.0                     # outer corner radius
ANT_L, ANT_W = 36.0, 10.0       # antenna locating ribs (Molex 146153: 34.9 x 9)

Z_PCB_BOT = FLOOR + STANDOFF
Z_PCB_TOP = Z_PCB_BOT + BT
Z_SPLIT = Z_PCB_TOP
Z_IN_TOP = Z_PCB_TOP + RJ_TOP + HEADROOM
Z_TOP = Z_IN_TOP + ROOF

X_IN = BW / 2 + GAP
Y_IN_F = -BH / 2 - FRONT_GAP
Y_IN_B = BH / 2 + BAY
Y_IN_C = (Y_IN_F + Y_IN_B) / 2
L_IN = Y_IN_B - Y_IN_F


def bx(x):
    return x - BW / 2


def by(y):
    return BH / 2 - y


def box(x0, x1, y0, y1, z0, z1):
    return (cq.Workplane("XY")
            .box(x1 - x0, y1 - y0, z1 - z0, centered=False)
            .translate((x0, y0, z0)))


def rbox(cx, cy, w, l, z0, z1, r):
    return (cq.Workplane("XY").workplane(offset=z0)
            .center(cx, cy).rect(w, l).extrude(z1 - z0)
            .edges("|Z").fillet(r))


def cyl(x, y, d, z0, z1):
    return cq.Workplane("XY").workplane(offset=z0).center(x, y).circle(d / 2).extrude(z1 - z0)


def shell():
    outer = rbox(0, Y_IN_C, 2 * (X_IN + WALL), L_IN + 2 * WALL, 0, Z_TOP, R_OUT)
    outer = outer.edges(">Z or <Z").fillet(1.0)
    cavity = rbox(0, Y_IN_C, 2 * X_IN, L_IN, FLOOR, Z_IN_TOP, max(R_OUT - WALL, 0.5))
    return outer.cut(cavity)


def openings():
    """Cable openings in the front wall, cut through base and lid."""
    y0, y1 = Y_IN_F - WALL - 1, Y_IN_F + 0.5
    usb_zc = Z_PCB_TOP + 1.63              # shell centre, 3.26 mm tall
    usb = (cq.Workplane("XZ").center(bx(USB_X), usb_zc).rect(13.0, 7.5)
           .extrude((y1 - y0) / 2, both=True).edges("|Y").fillet(2.5)
           .translate((0, (y0 + y1) / 2, 0)))
    rj = box(bx(RJ_X) - 8.25, bx(RJ_X) + 8.25, y0, y1, Z_PCB_TOP - 0.2, Z_PCB_TOP + RJ_TOP + 0.4)
    return usb.union(rj)


def base_features(b):
    for (x, y) in HOLES:
        b = b.union(cyl(bx(x), by(y), 4.4, FLOOR - 0.1, Z_PCB_BOT))
        b = b.union(cyl(bx(x), by(y), 1.9, Z_PCB_BOT, Z_PCB_TOP + 0.8))
    # back stops: the board cannot slide into the antenna bay under plug force
    for x in (-15.0, 15.0):
        b = b.union(box(x - 1.5, x + 1.5, BH / 2 + GAP, BH / 2 + GAP + 2.0,
                        FLOOR - 0.1, Z_PCB_TOP))
    # clearance pocket for the RJ45 leads and pegs under the board
    b = b.cut(box(bx(37.5), bx(53.5), by(40.5), by(31.0), FLOOR - 1.5, FLOOR + 0.1))
    # lap ring (inner half of the wall) rises above the split
    ring = (rbox(0, Y_IN_C, 2 * (X_IN + LAP_T), L_IN + 2 * LAP_T, Z_SPLIT, Z_SPLIT + LAP_H, 1.5)
            .cut(rbox(0, Y_IN_C, 2 * X_IN, L_IN, Z_SPLIT - 1, Z_SPLIT + LAP_H + 1, 1.0)))
    b = b.union(ring)
    # snap bumps on the ring, two per long side
    for sx in (-1, 1):
        for y in (Y_IN_C - 15, Y_IN_C + 15):
            bump = (cq.Workplane("XZ").center(sx * (X_IN + LAP_T), Z_SPLIT + LAP_H / 2)
                    .circle(0.4).extrude(3, both=True).translate((0, y, 0)))
            b = b.union(bump)
    # Command strip recess on the back face (0.4 mm deep)
    b = b.cut(rbox(0, Y_IN_C, 48, 20, -0.1, 0.4, 1.0))
    return b


def lid_features(lid):
    # lap: remove the inner half of the lid wall where the base ring enters
    gap = (rbox(0, Y_IN_C, 2 * (X_IN + LAP_T + FIT), L_IN + 2 * (LAP_T + FIT),
                Z_SPLIT - 1, Z_SPLIT + LAP_H + FIT, 1.5))
    lid = lid.cut(gap)
    for sx in (-1, 1):
        for y in (Y_IN_C - 15, Y_IN_C + 15):
            groove = (cq.Workplane("XZ").center(sx * (X_IN + LAP_T + FIT), Z_SPLIT + LAP_H / 2)
                      .circle(0.5).extrude(3.5, both=True).translate((0, y, 0)))
            lid = lid.cut(groove)
    # clamp posts on the mounting holes; recess clears the base pin tips
    for (x, y) in HOLES:
        lid = lid.union(cyl(bx(x), by(y), 4.4, Z_PCB_TOP + 0.05, Z_IN_TOP + 0.1))
        lid = lid.cut(cyl(bx(x), by(y), 2.4, Z_PCB_TOP, Z_PCB_TOP + 1.2))
    # RESET / BOOT pinholes with guide tubes
    for (x, y) in SW:
        lid = lid.union(cyl(bx(x), by(y), 4.4, Z_PCB_TOP + 2.8, Z_IN_TOP + 0.1))
        lid = lid.cut(cyl(bx(x), by(y), 2.2, Z_PCB_TOP + 2.0, Z_TOP + 1))
    # LED light guides: one tube, two cells, a hole above each LED
    (lx, ly0), (_, ly1) = LEDS
    cx, cy = bx(lx), (by(ly0) + by(ly1)) / 2
    lid = lid.union(box(cx - 2.0, cx + 2.0, cy - 3.0, cy + 3.0, Z_PCB_TOP + 1.3, Z_IN_TOP + 0.1))
    for y in (ly0, ly1):
        lid = lid.cut(box(cx - 1.2, cx + 1.2, by(y) - 1.0, by(y) + 1.0, Z_PCB_TOP + 1.0, Z_IN_TOP))
        lid = lid.cut(cyl(cx, by(y), 1.8, Z_IN_TOP - 0.5, Z_TOP + 1))
    # antenna locating ribs on the inside of the back wall
    for sx in (-1, 1):
        x = sx * (ANT_L / 2 + 0.5)
        lid = lid.union(box(x - 0.5, x + 0.5, Y_IN_B - 1.0, Y_IN_B + 0.1,
                            Z_IN_TOP - ANT_W - 0.5, Z_IN_TOP + 0.1))
    return lid


def build():
    s = shell().cut(openings())
    base = s.intersect(box(-100, 100, -100, 100, -1, Z_SPLIT))
    lid = s.intersect(box(-100, 100, -100, 100, Z_SPLIT, Z_TOP + 1))
    base = base_features(base).cut(openings())
    lid = lid_features(lid).cut(openings())
    return base, lid


def board_solids():
    """Board STEP placed in the enclosure frame (KiCad origin 100,100)."""
    step = os.path.join(HERE, "..", "build", "board.step")
    s = cq.importers.importStep(step)
    sols = [v for v in s.solids().vals() if -500 < v.BoundingBox().center.x < 500]
    comp = cq.Compound.makeCompound(sols)
    # STEP: x = kicad x, y = -kicad y, z = 0 at the board bottom
    return comp.translate(cq.Vector(-100 - BW / 2, 100 + BH / 2, Z_PCB_BOT))


def main():
    os.makedirs(OUT, exist_ok=True)
    base, lid = build()
    for name, part in (("base", base), ("lid", lid)):
        cq.exporters.export(part, os.path.join(OUT, f"{name}.step"))
        cq.exporters.export(part, os.path.join(OUT, f"{name}.stl"), tolerance=0.05,
                            angularTolerance=0.2)
        bb = part.val().BoundingBox()
        print(f"{name}: {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm, "
              f"volume {part.val().Volume() / 1000:.1f} cm3")
    if "--check" in sys.argv:
        board = board_solids()
        bb = board.BoundingBox()
        print(f"board in frame: x {bb.xmin:.2f}..{bb.xmax:.2f} y {bb.ymin:.2f}..{bb.ymax:.2f} "
              f"z {bb.zmin:.2f}..{bb.zmax:.2f}")
        for name, part in (("base", base), ("lid", lid)):
            hits = []
            for sol in board.Solids():
                common = sol.intersect(part.val())
                v = common.Volume() if common else 0.0
                if v > 0.01:
                    c = sol.BoundingBox().center
                    hits.append((round(v, 2), round(c.x, 1), round(c.y, 1), round(c.z, 1)))
            print(f"{name}: {len(hits)} board solid(s) overlap", sorted(hits, reverse=True)[:8])
        asm = cq.Assembly()
        asm.add(base, name="base", color=cq.Color(0.85, 0.85, 0.82))
        asm.add(lid, name="lid", color=cq.Color(0.95, 0.95, 0.92, 0.5))
        asm.add(cq.Workplane().add(board), name="board", color=cq.Color(0.1, 0.4, 0.15))
        asm.save(os.path.join(OUT, "assembly.step"))


if __name__ == "__main__":
    main()
