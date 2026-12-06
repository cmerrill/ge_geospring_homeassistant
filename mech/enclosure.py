"""GeoSpring adapter enclosure, rev A, 4-layer board (CadQuery).

    mech/.venv/Scripts/python.exe mech/enclosure.py [--check]

Writes mech/out/{base,lid}.{step,stl} and mech/out/assembly.step.
--check loads build/board.step (kicad-cli pcb export step --subst-models) and
reports:
  1. overlaps between board parts and base / lid,
  2. overlaps of the screws with the board, base and lid,
  3. roof clearance over the tallest part,
  4. metal (screw) distance to the antenna,
  5. hinge sweep: lid against base while the lid swings shut,
  6. a negative control (board moved 1.5 mm up) that must report hits.

Board numbers come from docs/ee-me-interface.md (board frame: origin top-left,
+u right, +v down, front edge v = H).
Enclosure frame: X = u - W/2, Y = H/2 - v (front edge at -Y), Z up from the
outside face of the base floor.

Retention and closure (docs/enclosure.md):
  - Board: 2 x M3 x 6 thread-forming screws (H1, H2) into base bosses.
  - Lid: a hinge lip at the back (plastic, near the antenna) and
    1 x M3 x 12 thread-forming screw from the base bottom through H3 into a
    lid post.
"""
import math
import os
import sys

import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
BOARD_STEP = os.path.join(HERE, "..", "build", "board.step")
if "--board" in sys.argv:          # test a different board STEP
    BOARD_STEP = sys.argv[sys.argv.index("--board") + 1]

# --- board: docs/ee-me-interface.md ---
KICAD_ORIGIN = (100.0, 100.0)   # board top-left corner in the .kicad_pcb
BW, BH, BT = 44.0, 34.0, 1.6     # interface rev P2
TALL = 9.55                     # tallest part above the PCB top (J1)
BOARD_HOLES = [(41.6, 2.6), (2.6, 17.5)]   # H1, H2: board screws
CLOSE_HOLE = (19.5, 31.4)                  # H3: closure screw
HOLE_D = 3.3                    # NPTH
# cable openings: (centre u, centre z above PCB top, width, height, corner r)
USB = (6.2, 1.63, 13.0, 7.5, 2.5)          # J2, overmold enters the opening
RJ = (35.5, (TALL + 0.2) / 2, 14.5, TALL + 0.6, 0.6)  # plug 11.7 wide
J1_LEADS = (27.0, 44.0, 18.6, 33.6)        # u0, u1, v0, v1 of the floor pocket
J1_POCKET = 1.4                            # J1 shield tabs reach 5.0 mm below the PCB
SW = [(23.0, 3.4), (31.0, 3.4)]            # RESET, BOOT
SW_TOP = 1.5                               # switch actuator above PCB top
LEDS = [(1.8, 9.5), (1.8, 11.9)]           # D4 status, D5 bus

# --- screws: M3 thread-forming screw for plastics, pan head
# (PT / K30 class, e.g. EJOT PT K30, or generic "M3 self-tapping for plastic")
ST_D, ST_CORE = 3.0, 2.2        # thread major / core diameter
HEAD_D, HEAD_K = 6.0, 2.4       # head diameter / height (max)
PILOT = 2.5                     # pilot hole in PETG (printed size, ~0.83 d)
CLEAR = 3.4                     # clearance hole
L_BOARD, L_CLOSE = 6.0, 12.0    # screw lengths
# Option: M3 heat-set insert in the lid post for the closure screw (use when
# the lid is opened often). Then use an M3 x 10 machine screw, pan head.
CLOSE_INSERT = "--insert" in sys.argv
INSERT_HOLE, INSERT_L = 4.0, 5.7   # e.g. Ruthex RX-M3x5.7 class
if CLOSE_INSERT:
    L_CLOSE = 10.0

# --- enclosure parameters ---
WALL, WALL_B = 2.0, 4.0         # side/front wall, back wall (hinge groove)
FLOOR, ROOF = 2.2, 1.8
GAP, FRONT_GAP = 0.4, 0.2       # board to wall; connectors flush at the front
BAY = 11.0                      # antenna bay behind the board (R-5: >= 10 mm)
STANDOFF = 4.0                  # floor to board bottom (J1 leads ~3 mm)
HEADROOM = 0.75
LAP_H, LAP_T, FIT = 2.0, 1.0, 0.15
R_OUT = 2.0
BOSS_D = 7.0                    # board-screw bosses, lid post (~2.8 x pilot)
CB_D, CB_DEPTH = 6.8, 2.9       # closure-screw counterbore (head 0.5 below face)
# hinge: lid skirt with an inward lip, base back wall with a groove
SK_H, SK_T = 3.5, 1.2           # skirt height below the split, thickness
LIP, LIP_H = 0.9, 1.0           # lip engagement, lip height
GROOVE_X = 0.45                 # extra groove depth for the swing
# antenna (parametric: FPC ~35 x 9, Molex 146153 34.9 x 9)
ANT_L, ANT_W = 36.0, 10.0       # opening between the locating ribs
RIB_T, RIB_D = 1.0, 1.0
# Command strip recess, across X, open at both sides (tab reachable)
STRIP_W, STRIP_DEPTH, STRIP_YC = 17.0, 0.4, 6.0

Z_PCB_BOT = FLOOR + STANDOFF
Z_PCB_TOP = Z_PCB_BOT + BT
Z_SPLIT = Z_PCB_TOP
Z_IN_TOP = Z_PCB_TOP + TALL + HEADROOM
Z_TOP = Z_IN_TOP + ROOF

X_IN = BW / 2 + GAP
X_OUT = X_IN + WALL
Y_IN_F = -BH / 2 - FRONT_GAP
Y_IN_B = BH / 2 + BAY
Y_OUT_F = Y_IN_F - WALL
Y_OUT_B = Y_IN_B + WALL_B
Y_IN_C = (Y_IN_F + Y_IN_B) / 2
L_IN = Y_IN_B - Y_IN_F
# hinge pivot: the lip top bears on the outer edge of the groove ceiling
PIVOT = (Y_OUT_B - SK_T - FIT, Z_SPLIT - SK_H + LIP_H + FIT)
SK_CH = 0.8                     # 45 deg relief at the skirt / base joint


def bx(u):
    return u - BW / 2


def by(v):
    return BH / 2 - v


def box(x0, x1, y0, y1, z0, z1):
    return (cq.Workplane("XY")
            .box(x1 - x0, y1 - y0, z1 - z0, centered=False)
            .translate((x0, y0, z0)))


def rbox(x0, x1, y0, y1, z0, z1, r):
    return (cq.Workplane("XY").workplane(offset=z0)
            .center((x0 + x1) / 2, (y0 + y1) / 2).rect(x1 - x0, y1 - y0)
            .extrude(z1 - z0).edges("|Z").fillet(r))


def cyl(x, y, d, z0, z1):
    return (cq.Workplane("XY").workplane(offset=z0).center(x, y)
            .circle(d / 2).extrude(z1 - z0))


def shell():
    outer = rbox(-X_OUT, X_OUT, Y_OUT_F, Y_OUT_B, 0, Z_TOP, R_OUT)
    outer = outer.edges(">Z or <Z").fillet(1.0)
    cavity = rbox(-X_IN, X_IN, Y_IN_F, Y_IN_B, FLOOR, Z_IN_TOP, 0.5)
    return outer.cut(cavity)


def opening(cx, cz, w, h, r, c=0.6):
    """Cable opening through the front wall with a c x 45 deg chamfer on the
    outside edge (N-3: no sharp edges)."""
    y_out = Y_OUT_F
    depth = WALL + FRONT_GAP + 1.0
    r = min(r, h / 2 - 0.01, w / 2 - 0.01)
    s0 = cq.Sketch().rect(w, h).vertices().fillet(r)
    s1 = cq.Sketch().rect(w + 2 * c, h + 2 * c).vertices().fillet(r + c)
    wp = cq.Workplane("XZ", origin=(cx, 0, cz))
    # XZ normal is -Y: offsets go toward -Y (outside)
    hole = wp.workplane(offset=-y_out - depth).placeSketch(s0).extrude(depth + 1.0)
    cham = (cq.Workplane("XZ", origin=(cx, 0, cz))
            .placeSketch(s0.moved(cq.Location(cq.Vector(0, 0, -y_out - c))),
                         s1.moved(cq.Location(cq.Vector(0, 0, -y_out + 0.01))))
            .loft())
    return hole.union(cham)


def openings():
    o = None
    for (u, zc, w, h, r) in (USB, RJ):
        s = opening(bx(u), Z_PCB_TOP + zc, w, h, r)
        o = s if o is None else o.union(s)
    return o


def base_features(b):
    # board-screw bosses with pilot holes (H1, H2)
    for (u, v) in BOARD_HOLES:
        b = b.union(cyl(bx(u), by(v), BOSS_D, FLOOR - 0.1, Z_PCB_BOT))
    for (u, v) in BOARD_HOLES:
        z_tip = max(Z_PCB_TOP - L_BOARD - 0.5, 0.6)
        b = b.cut(cyl(bx(u), by(v), PILOT, z_tip, Z_PCB_BOT + 0.1))
    # closure-screw column (H3): clearance hole and counterbore from below
    cx, cy = bx(CLOSE_HOLE[0]), by(CLOSE_HOLE[1])
    b = b.union(cyl(cx, cy, CB_D + 1.6, FLOOR - 0.1, Z_PCB_BOT))
    b = b.cut(cyl(cx, cy, CLEAR, -1, Z_PCB_BOT + 0.1))
    b = b.cut(cyl(cx, cy, CB_D, -1, CB_DEPTH))
    # floor pocket for the J1 leads and pegs
    u0, u1, v0, v1 = J1_LEADS
    b = b.cut(box(bx(u0), bx(u1), by(v1), by(v0), FLOOR - J1_POCKET, FLOOR + 0.1))
    # back stops in the bay: the board cannot slide back under plug force
    for x in (-8.0, 8.0):
        b = b.union(box(x - 1.5, x + 1.5, BH / 2 + GAP, BH / 2 + GAP + 2.0,
                        FLOOR - 0.1, Z_PCB_BOT + 1.0))
    # lap ring: inner half of the wall rises above the split
    ring = (rbox(-X_IN - LAP_T, X_IN + LAP_T, Y_IN_F - LAP_T, Y_IN_B + LAP_T,
                 Z_SPLIT, Z_SPLIT + LAP_H, 1.5)
            .cut(rbox(-X_IN, X_IN, Y_IN_F, Y_IN_B, Z_SPLIT - 1, Z_SPLIT + LAP_H + 1, 1.0)))
    ring = ring.faces(">Z").edges().chamfer(0.3)
    b = b.union(ring)
    # hinge: recess for the lid skirt (full width) and a groove for its lip
    b = b.cut(box(-50, 50, Y_OUT_B - SK_T - FIT, Y_OUT_B + 1,
                  Z_SPLIT - SK_H - FIT, Z_SPLIT + 0.01))
    xs = X_OUT - R_OUT
    b = b.cut(box(-xs, xs, Y_OUT_B - SK_T - LIP - GROOVE_X, Y_OUT_B,
                  Z_SPLIT - SK_H - FIT, Z_SPLIT - SK_H + LIP_H + FIT))
    # 45 deg relief on the outer edge below the skirt (swing clearance)
    zr = Z_SPLIT - SK_H - FIT
    relief = (cq.Workplane("YZ").polyline([(Y_OUT_B - SK_CH, zr), (Y_OUT_B + 1, zr),
                                            (Y_OUT_B + 1, zr - SK_CH - 1)]).close()
              .extrude(50, both=True))
    b = b.cut(relief)
    # reliefs in the lap ring around the board-screw heads
    for (u, v) in BOARD_HOLES:
        b = b.cut(cyl(bx(u), by(v), HEAD_D + 0.8, Z_PCB_TOP + 0.01, Z_SPLIT + LAP_H + 1))
    # Command strip recess, open at both sides
    b = b.cut(box(-X_OUT - 1, X_OUT + 1, STRIP_YC - STRIP_W / 2, STRIP_YC + STRIP_W / 2,
                  -1, STRIP_DEPTH))
    return b


def lid_features(lid):
    # lap: remove the inner half of the lid wall where the base ring enters
    lid = lid.cut(rbox(-X_IN - LAP_T - FIT, X_IN + LAP_T + FIT,
                       Y_IN_F - LAP_T - FIT, Y_IN_B + LAP_T + FIT,
                       Z_SPLIT - 1, Z_SPLIT + LAP_H + FIT, 1.5))
    # hinge skirt with an inward lip (catches under the base groove)
    xs = X_OUT - R_OUT
    outer = rbox(-X_OUT, X_OUT, Y_OUT_F, Y_OUT_B, Z_SPLIT - SK_H - 1, Z_SPLIT + 1, R_OUT)
    skirt = outer.intersect(box(-50, 50, Y_OUT_B - SK_T, Y_OUT_B + 1,
                                Z_SPLIT - SK_H, Z_SPLIT + 0.5))
    skirt = skirt.edges("<Z").edges(">Y").chamfer(SK_CH - 0.1)
    lip = box(-xs, xs, Y_OUT_B - SK_T - LIP, Y_OUT_B - SK_T + 0.01,
              Z_SPLIT - SK_H, Z_SPLIT - SK_H + LIP_H)
    lip = lip.edges("|X and <Z and <Y").chamfer(0.5)
    lid = lid.union(skirt).union(lip)
    # reliefs in the lid wall around the board-screw heads
    for (u, v) in BOARD_HOLES:
        lid = lid.cut(cyl(bx(u), by(v), HEAD_D + 0.8, Z_PCB_TOP - 1, Z_PCB_TOP + HEAD_K + 0.5))
    # closure post over H3, pilot hole from below
    cx, cy = bx(CLOSE_HOLE[0]), by(CLOSE_HOLE[1])
    post = cyl(cx, cy, BOSS_D, Z_PCB_TOP + 0.05, Z_IN_TOP + 0.1)
    post = post.cut(rbox(-X_IN - LAP_T - FIT, X_IN + LAP_T + FIT,
                         Y_IN_F - LAP_T - FIT, Y_IN_B + LAP_T + FIT,
                         Z_SPLIT - 1, Z_SPLIT + LAP_H + FIT, 1.5)
                    .cut(rbox(-X_IN + FIT, X_IN - FIT, Y_IN_F + FIT, Y_IN_B - FIT,
                              Z_SPLIT - 2, Z_SPLIT + LAP_H + 2, 1.0)))
    lid = lid.union(post)
    eng = L_CLOSE - (Z_PCB_TOP - CB_DEPTH)
    if CLOSE_INSERT:
        lid = lid.cut(cyl(cx, cy, INSERT_HOLE, Z_PCB_TOP - 1, Z_PCB_TOP + INSERT_L + 0.5))
        lid = lid.cut(cyl(cx, cy, CLEAR, Z_PCB_TOP, Z_PCB_TOP + eng + 0.8))
    else:
        lid = lid.cut(cyl(cx, cy, PILOT, Z_PCB_TOP - 1, Z_PCB_TOP + eng + 0.8))
    # RESET / BOOT pinholes with guide tubes (end 1.2 mm above the actuator)
    for (u, v) in SW:
        lid = lid.union(cyl(bx(u), by(v), 4.4, Z_PCB_TOP + SW_TOP + 1.2, Z_IN_TOP + 0.1))
        lid = lid.cut(cyl(bx(u), by(v), 2.2, Z_PCB_TOP + SW_TOP + 0.5, Z_TOP + 1))
    # LED light guide: one tube, two cells, a hole above each LED
    (lu, lv0), (_, lv1) = LEDS
    cx, cy = bx(lu), (by(lv0) + by(lv1)) / 2
    half = abs(by(lv0) - by(lv1)) / 2 + 1.8
    lid = lid.union(box(cx - 2.0, cx + 2.0, cy - half, cy + half,
                        Z_PCB_TOP + 1.3, Z_IN_TOP + 0.1))
    for v in (lv0, lv1):
        lid = lid.cut(box(cx - 1.2, cx + 1.2, by(v) - 1.0, by(v) + 1.0,
                          Z_PCB_TOP + 1.0, Z_IN_TOP))
        lid = lid.cut(cyl(cx, by(v), 1.8, Z_IN_TOP - 0.5, Z_TOP + 1))
    # antenna locating ribs on the inside of the back wall (lid part only)
    z0 = max(Z_IN_TOP - ANT_W - 0.5, Z_SPLIT + LAP_H + FIT)
    for sx in (-1, 1):
        x = sx * (ANT_L / 2 + RIB_T / 2)
        lid = lid.union(box(x - RIB_T / 2, x + RIB_T / 2, Y_IN_B - RIB_D, Y_IN_B + 0.1,
                            z0, Z_IN_TOP + 0.1))
    return lid


def build():
    s = shell()
    base = s.intersect(box(-100, 100, -100, 100, -1, Z_SPLIT))
    lid = s.intersect(box(-100, 100, -100, 100, Z_SPLIT, Z_TOP + 1))
    base = base_features(base).cut(openings())
    lid = lid_features(lid).cut(openings())
    return base, lid


def screws():
    """Screw solids: (name, collision solid, core solid). The collision solid
    has the thread major diameter; the core solid has the core diameter and is
    used against the part the screw taps into."""
    out = []
    for i, (u, v) in enumerate(BOARD_HOLES):
        x, y = bx(u), by(v)
        head = cyl(x, y, HEAD_D, Z_PCB_TOP + 0.01, Z_PCB_TOP + HEAD_K)
        major = head.union(cyl(x, y, ST_D, Z_PCB_TOP - L_BOARD, Z_PCB_TOP + 0.02))
        core = head.union(cyl(x, y, ST_CORE, Z_PCB_TOP - L_BOARD, Z_PCB_TOP + 0.02))
        out.append((f"H{i + 1} M3x{L_BOARD:g}", major, core))
    x, y = bx(CLOSE_HOLE[0]), by(CLOSE_HOLE[1])
    head = cyl(x, y, HEAD_D, CB_DEPTH - HEAD_K, CB_DEPTH - 0.01)
    major = head.union(cyl(x, y, ST_D, CB_DEPTH - 0.02, CB_DEPTH + L_CLOSE))
    core = head.union(cyl(x, y, ST_CORE, CB_DEPTH - 0.02, CB_DEPTH + L_CLOSE))
    out.append((f"H3 M3x{L_CLOSE:g}", major, core))
    return out


def antenna_zone():
    """Volume the FPC antenna occupies on the back wall."""
    z0 = max(Z_IN_TOP - ANT_W - 0.5, Z_SPLIT + LAP_H + FIT)
    return box(-ANT_L / 2, ANT_L / 2, Y_IN_B - 0.3, Y_IN_B, z0, Z_IN_TOP)


def board_solids(dz=0.0):
    """Board STEP placed in the enclosure frame."""
    s = cq.importers.importStep(BOARD_STEP)
    sols = [v for v in s.solids().vals() if -500 < v.BoundingBox().center.x < 500]
    comp = cq.Compound.makeCompound(sols)
    # STEP: x = kicad x, y = -kicad y, z = 0 at the board bottom
    x0, y0 = KICAD_ORIGIN
    return comp.translate(cq.Vector(-x0 - BW / 2, y0 + BH / 2, Z_PCB_BOT + dz))


def overlaps(solids, part, tol=0.01):
    hits = []
    for sol in solids:
        common = sol.intersect(part)
        v = common.Volume() if common else 0.0
        if v > tol:
            c = sol.BoundingBox().center
            hits.append((round(v, 3), round(c.x, 1), round(c.y, 1), round(c.z, 1)))
    return sorted(hits, reverse=True)


def rotated_lid(lid, deg):
    """Lid swung open by deg about the hinge pivot (front up)."""
    py, pz = PIVOT
    return lid.val().rotate(cq.Vector(0, py, pz), cq.Vector(1, py, pz), deg)


def check(base, lid):
    ok = True
    board = board_solids()
    bb = board.BoundingBox()
    print(f"board in frame: x {bb.xmin:.2f}..{bb.xmax:.2f} y {bb.ymin:.2f}..{bb.ymax:.2f} "
          f"z {bb.zmin:.2f}..{bb.zmax:.2f}")
    sols = board.Solids()
    b, l = base.val(), lid.val()

    print("\n[1] board vs enclosure")
    for name, part in (("base", b), ("lid", l)):
        h = overlaps(sols, part)
        ok &= not h
        print(f"  {name}: {len(h)} board solid(s) overlap {h[:8]}")

    print("\n[2] screws")
    sc = screws()
    for name, major, core in sc:
        hb = overlaps(sols, major.val())
        is_board = name.startswith(("H1", "H2"))
        # a board screw taps into the base; the closure screw into the lid
        hbase = overlaps([(core if is_board else major).val()], b)
        hlid = overlaps([(major if is_board else core).val()], l)
        ok &= not (hb or hbase or hlid)
        print(f"  {name}: board {len(hb)} {hb[:4]}, base {len(hbase)} {hbase}, "
              f"lid {len(hlid)} {hlid}")
    eng = L_CLOSE - (Z_PCB_TOP - CB_DEPTH)
    print(f"  thread engagement: board screws {L_BOARD - BT:.1f} mm in the base boss, "
          f"closure screw {eng:.1f} mm in the lid post")
    print(f"  closure head {CB_DEPTH - HEAD_K:.1f} mm below the back face")

    print("\n[3] lid over the board")
    pcb_free = Z_IN_TOP - bb.zmax
    pcb = max(sols, key=lambda s: s.BoundingBox().xlen * s.BoundingBox().ylen)
    parts = [s for s in sols if s is not pcb]
    dmin = min(l.distance(s) for s in parts)
    print(f"  roof to tallest part: {pcb_free:.2f} mm")
    print(f"  min lid-to-component distance: {dmin:.2f} mm")
    print(f"  H3 post to PCB top: {l.distance(pcb):.2f} mm (post clamps the PCB)")
    ok &= pcb_free > 0.3 and dmin > 0.15   # 0.2 mm front gap is by design

    print("\n[4] metal to antenna (R-6: >= 10 mm)")
    az = antenna_zone().val()
    for name, major, _ in sc:
        d = major.val().distance(az)
        ok &= d >= 10.0
        print(f"  {name}: {d:.1f} mm")
    dg = sol_min_y_gap = Y_IN_B - bb.ymax
    print(f"  board back edge to antenna plane: {dg:.1f} mm (R-5: >= 10 mm)")

    print("\n[5] hinge sweep (lid swung open about the lip, front up)")
    free = 0
    for deg in (1, 2, 3, 4, 6, 8, 10, 12, 15):
        rl = rotated_lid(lid, -deg)
        common = rl.intersect(b)
        v = common.Volume() if common else 0.0
        print(f"  {deg:2d} deg: lid/base overlap {v:.3f} mm3")
        if v >= 0.01:
            break
        free = deg
    print(f"  free swing: {free} deg (need >= 6 deg: the front then rises "
          f"{(Y_OUT_B - Y_OUT_F) * math.sin(math.radians(6)):.1f} mm > lap {LAP_H} mm)")
    ok &= free >= 6

    print("\n[6] negative control: board 1.5 mm higher (must hit the lid)")
    neg = overlaps(board_solids(dz=1.5).Solids(), l)
    print(f"  lid: {len(neg)} board solid(s) overlap {neg[:4]}")
    print("  negative control", "PASS (hits detected)" if neg else "FAIL (no hits)")
    ok &= bool(neg)
    print("\nFIT CHECK", "PASS" if ok else "FAIL")
    return board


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
    print(f"closed: {2 * X_OUT:.1f} x {Y_OUT_B - Y_OUT_F:.1f} x {Z_TOP:.1f} mm")
    if "--check" in sys.argv:
        board = check(base, lid)
        asm = cq.Assembly()
        asm.add(base, name="base", color=cq.Color(0.85, 0.85, 0.82))
        asm.add(lid, name="lid", color=cq.Color(0.95, 0.95, 0.92, 0.5))
        asm.add(cq.Workplane().add(board), name="board", color=cq.Color(0.1, 0.4, 0.15))
        for i, (name, major, _) in enumerate(screws()):
            asm.add(major, name=f"screw{i}", color=cq.Color(0.6, 0.6, 0.65))
        asm.save(os.path.join(OUT, "assembly.step"))


if __name__ == "__main__":
    main()
