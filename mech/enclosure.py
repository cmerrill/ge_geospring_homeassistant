"""GeoSpring adapter enclosure, rev A, 4-layer board (CadQuery).

    mech/.venv/Scripts/python.exe mech/enclosure.py [--check] [--printcheck]

Writes mech/out/{base,lid}.{step,stl} and mech/out/assembly.step.
--check loads build/board.step (kicad-cli pcb export step --subst-models) and
reports:
  0. 3D-model sanity: parts sunk into the PCB, heights vs datasheet,
  1. overlaps between board parts and base / lid,
  2. overlaps of the screws with the board, base and lid,
  3. roof clearance over the tallest part,
  4. antenna on the back wall: screw and PCB distance, parts, cable route,
  5. hinge sweep: lid against base while the lid swings shut,
  6. a negative control (board moved 1.5 mm up) that must report hits,
  7. fully mated cable plugs (RJ45 + boots, USB-C overmold) vs the walls,
  8. FDM printability (mech/printcheck.py; also alone with --printcheck).

Board numbers come from docs/ee-me-interface.md (board frame: origin top-left,
+u right, +v down, front edge v = H).
Enclosure frame: X = u - W/2, Y = H/2 - v (front edge at -Y), Z up from the
outside face of the base floor.

Retention and closure (docs/enclosure.md):
  - Board: 2 x M3 x 6 thread-forming screws (H1, H2) into base bosses.
  - Lid: a hinge lip at the back (plastic, all faces print without
    support) and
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
TALL = 12.7                     # tallest part above the PCB top (J1 body, datasheet)
BOARD_HOLES = [(41.6, 2.6), (2.6, 17.5)]   # H1, H2: board screws
CLOSE_HOLE = (19.5, 31.4)                  # H3: closure screw
HOLE_D = 3.3                    # NPTH
# cable openings: (centre u, centre z above PCB top, width, height, corner r)
USB = (6.2, 1.65, 13.0, 7.5, 1.5)          # J2: 12.4 x 6.6 overmold + 0.3 / 0.45
RJ = (35.5, (TALL + 0.6) / 2, 15.0, TALL + 0.6, 0.6)  # plug 11.7, boots <= 14 wide
J1_LEADS = (27.0, 44.0, 18.6, 33.6)        # u0, u1, v0, v1 of the floor pocket
J1_POCKET = 0.0                            # J1 pins 1.4 mm below the PCB: no pocket needed
SW = [(22.75, 3.4), (30.45, 3.4)]          # SW1 RESET (EN), SW2 BOOT (GPIO9); gen_pcb.py
SW_TOP = 1.5                               # switch actuator above PCB top
PIN_D, LED_D = 2.2, 1.8                    # pinhole, LED hole
# engraved labels on the roof beside each pinhole, on its outer side:
# "RESET o  o BOOT". Bold sans, read from outside with the cable edge down.
SW_LABELS = [("RESET", -1), ("BOOT", 1)]   # same order as SW; side: -1 = -X
LABEL_SIZE, LABEL_DEPTH = 3.0, 0.6         # font size, depth into the roof
LABEL_GAP = 0.8                            # roof entry cone edge to the text
LEDS = [(1.8, 9.5), (1.8, 11.9)]           # D4 status, D5 bus
# datasheet heights, to catch bad 3D-model offsets in the board STEP:
# name: (u, v inside the body, top above PCB top, depth below PCB bottom)
# J1: pins 1.4 mm below per datasheet; the shield tabs reach ~1.85 mm.
DATASHEET = {
    "J1 RJ45R08P-A004": (35.5, 26.0, 12.7, 1.6),
    "J2 USB-C": (6.2, 31.0, 3.26, None),
    "U4 ESP32-C6-MINI-1U": (11.2, 10.0, 2.4, None),
    "SW1 TS-1187A": (22.75, 3.4, 1.5, None),
    "SW2 TS-1187A": (30.45, 3.4, 1.5, None),
}
HEIGHT_TOL = 0.4                # 1.2 mm would be lost in a bad offset (J1 was 3.2 mm off)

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
# BAY: set below from the antenna overhang (R-5)
STANDOFF = 3.5                  # floor to board bottom (J1 pins 1.4 mm; boss depth for M3 x 6)
HEADROOM = 0.75
LAP_H, LAP_T, FIT = 2.0, 1.0, 0.15
R_OUT = 2.0
EDGE_CH = 0.8                   # chamfer on the base bottom and lid top edges
LEAD = 0.5                      # 45 deg lead-in on screw pilots
BOSS_D = 7.0                    # board-screw bosses, lid post (~2.8 x pilot)
CB_D, CB_DEPTH = 6.8, 2.9       # closure-screw counterbore (head 0.5 below face)
BRIDGE_L = 0.2                  # one layer: bridge steps over the counterbore ceiling
# hinge: lid skirt with an inward lip, base back wall with a groove.
# Every hinge face prints without support (M-3): the lip top and the groove
# ceiling are parallel 45 deg slopes, not flat ceilings.
SK_H, SK_T = 3.5, 1.2           # skirt height below the split, thickness
LIP, LIP_T = 0.9, 0.8           # lip engagement, height of the lip tip face
LIP_CH = 0.3                    # 45 deg chamfer on the lip tip (lead-in)
HFIT = 0.2                      # gap between the lip slope and the groove ceiling
SK_GAP = 0.4                    # gap under the skirt and lip (swing drops them)
GROOVE_X = 0.45                 # extra groove depth for the swing
# antenna: Molex 146153 (me-bom item 1, note A), a balanced dipole that does
# not need a ground plane. It sticks flat to the inside of the lid back wall,
# BAY mm behind the PCB back edge (R-5: >= 10 mm from the PCB ground). The
# top edge butts against the roof; the +X edge against one locating rib. The
# -X end (solder area, cable) stays open. The cable is the antenna's own
# 1.13 mm coax or a W.FL / MHF III pigtail soldered on in its place (note A).
ANT_L, ANT_W = 35.0, 9.0        # flex size (datasheet)
ANT_T = 0.2                     # flex 0.1 + 3M 9077 adhesive
ANT_X1 = 18.5                   # +X edge (against the rib)
ANT_X0 = ANT_X1 - ANT_L         # -X edge
# Feed (from the LCSC product photo, about +-3 mm): two solder pads on the
# flex face, about 44 % along the length from one end, at the long edge. The
# cable lies on the face and leaves that long edge at 90 deg, in the flex
# plane. Mount the flex with the pads near -X and the cable edge DOWN: the
# cable then drops off the bottom edge into the bay.
ANT_FEED = 15.5                 # feed centre from the -X edge
ANT_JOINT = (3.0, 5.0, 1.6)     # solder joint: width (x), height (z) up from the bottom edge, depth
ANT_CABLE = 0.81                # cable: the soldered-on AMMC pigtail (me-bom note A)
CABLE_R_MIN = 4.0               # min bend radius, about 5 x the cable OD
BAY = 11.0                      # antenna bay behind the board (R-5: >= 10 mm)
METAL_MIN = {"H1": 10.0, "H2": 10.0, "H3": 10.0}   # R-6
RIB_T, RIB_D, RIB_GAP = 1.0, 1.0, 0.3   # +X locating rib: width, depth, gap to the FPC
# Command strip area, across X, open at both sides (tab reachable). A flat
# recess on the bed face would print as a 17 mm bridge, so two 90 deg V-groove
# locators mark the strip edges instead; the strip lies on the flat face (M-5).
STRIP_W, STRIP_YC = 17.0, 3.0      # grooves clear the H1 pilot and the H3 head
VGROOVE = 0.4                   # V-groove depth (width 0.8 at the face)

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
# hinge section (YZ): lip tip, lip slope, groove ceiling (HFIT above the slope)
Z_LIP0 = Z_SPLIT - SK_H                     # skirt / lip bottom
Y_LIP_TIP = Y_OUT_B - SK_T - LIP
Y_RECESS = Y_OUT_B - SK_T - FIT             # base recess wall (skirt inner face - FIT)
Y_GROOVE0 = Y_LIP_TIP - GROOVE_X            # groove inner wall
Z_GROOVE0 = Z_LIP0 - SK_GAP                 # groove and recess floor
Z_CEIL = Z_LIP0 + LIP_T + (Y_RECESS - Y_LIP_TIP) + HFIT * math.sqrt(2)  # at Y_RECESS


def lip_slope_z(y):
    """Model z of the lip top (45 deg slope) at y."""
    return Z_LIP0 + LIP_T + (y - Y_LIP_TIP)


# hinge pivot: the top of the groove ceiling, on the recess wall. The lid
# rocks there on the outer edge of the base wall top.
PIVOT = (Y_RECESS, Z_CEIL)
# antenna in the enclosure frame: on the back wall, top edge at the roof
ANT_Z1 = Z_IN_TOP
ANT_Z0 = ANT_Z1 - ANT_W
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


def cone(x, y, d0, d1, z0, z1, flip=False):
    """Cone frustum with d0 at z0 and d1 at z1 (flip swaps d0 and d1)."""
    if flip:
        d0, d1 = d1, d0
    return cq.Workplane().add(cq.Solid.makeCone(d0 / 2, d1 / 2, z1 - z0, cq.Vector(x, y, z0)))


def cyl(x, y, d, z0, z1):
    return (cq.Workplane("XY").workplane(offset=z0).center(x, y)
            .circle(d / 2).extrude(z1 - z0))


def shell():
    outer = rbox(-X_OUT, X_OUT, Y_OUT_F, Y_OUT_B, 0, Z_TOP, R_OUT)
    # 45 deg chamfers, not fillets: both edges are on the bed (base floor,
    # lid roof) and a bed-side fillet prints as a poor overhang
    outer = outer.edges(">Z or <Z").chamfer(EDGE_CH)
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


def front_corners(dy):
    """Front-wall strips between each cable opening and the near corner. The
    lap ring there is a short stub, and the opening chamfer thins the outer
    lid wall to 0.45 mm (printcheck). So the base has no ring there, and the
    lid front wall is full thickness. dy: how far the zone reaches back past
    the inner front face. The base ring stops 2.5 mm back, so the lid wall
    (dy = 0) has room to swing on the hinge (check [5])."""
    xl = bx(USB[0]) - USB[2] / 2 + 1.0
    xr = bx(RJ[0]) + RJ[2] / 2 - 1.0
    z0, z1 = Z_SPLIT, Z_SPLIT + LAP_H + FIT + 0.05
    return (box(-X_OUT - 1, xl, Y_OUT_F - 1, Y_IN_F + dy, z0, z1)
            .union(box(xr, X_OUT + 1, Y_OUT_F - 1, Y_IN_F + dy, z0, z1)))


def base_features(b):
    # board-screw bosses with pilot holes (H1, H2)
    for (u, v) in BOARD_HOLES:
        b = b.union(cyl(bx(u), by(v), BOSS_D, FLOOR - 0.1, Z_PCB_BOT))
    for (u, v) in BOARD_HOLES:
        z_tip = max(Z_PCB_TOP - L_BOARD - 0.5, 0.6)
        b = b.cut(cyl(bx(u), by(v), PILOT, z_tip, Z_PCB_BOT + 0.1))
        b = b.cut(cone(bx(u), by(v), PILOT, PILOT + 2 * LEAD, Z_PCB_BOT - LEAD, Z_PCB_BOT + 0.01))
    # closure-screw column (H3): clearance hole and counterbore from below
    cx, cy = bx(CLOSE_HOLE[0]), by(CLOSE_HOLE[1])
    b = b.union(cyl(cx, cy, CB_D + 1.6, FLOOR - 0.1, Z_PCB_BOT))
    b = b.cut(cyl(cx, cy, CLEAR, -1, Z_PCB_BOT + 0.1))
    b = b.cut(cyl(cx, cy, CB_D, -1, CB_DEPTH))
    # bridge steps over the counterbore ceiling (printed face down): layer 1
    # leaves a CLEAR-wide slot, so it bridges straight across the counterbore;
    # layer 2 leaves a CLEAR square, so it bridges across the slot. No ring
    # overhang around the hole, and the head seats on flat bridges.
    b = b.cut(box(cx - CLEAR / 2, cx + CLEAR / 2, cy - CB_D / 2, cy + CB_D / 2,
                  CB_DEPTH - 0.01, CB_DEPTH + BRIDGE_L)
              .intersect(cyl(cx, cy, CB_D, CB_DEPTH - 0.1, CB_DEPTH + 1)))
    b = b.cut(box(cx - CLEAR / 2, cx + CLEAR / 2, cy - CLEAR / 2, cy + CLEAR / 2,
                  CB_DEPTH - 0.01, CB_DEPTH + 2 * BRIDGE_L))
    # small bed-side chamfer on the counterbore mouth (elephant foot)
    b = b.cut(cone(cx, cy, CB_D + 0.6, CB_D, -0.01, 0.3))
    # lead-in where the screw leaves the column under the PCB
    b = b.cut(cone(cx, cy, CLEAR, CLEAR + 0.6, Z_PCB_BOT - 0.3, Z_PCB_BOT + 0.01))
    # floor pocket for the J1 leads and pegs
    u0, u1, v0, v1 = J1_LEADS
    if J1_POCKET > 0:
        b = b.cut(box(bx(u0), bx(u1), by(v1), by(v0), FLOOR - J1_POCKET, FLOOR + 0.1))
    # back stops in the bay: the board cannot slide back under plug force
    for x in (-8.0, 8.0):
        b = b.union(box(x - 1.5, x + 1.5, BH / 2 + GAP, BH / 2 + GAP + 2.0,
                        FLOOR - 0.1, Z_PCB_BOT + 1.0))
    # lap ring: inner half of the wall rises above the split
    ring = (rbox(-X_IN - LAP_T, X_IN + LAP_T, Y_IN_F - LAP_T, Y_IN_B + LAP_T,
                 Z_SPLIT, Z_SPLIT + LAP_H, 1.0 + LAP_T)     # concentric corners:
            .cut(rbox(-X_IN, X_IN, Y_IN_F, Y_IN_B, Z_SPLIT - 1, Z_SPLIT + LAP_H + 1, 1.0)))
    # (an outer radius of 1.5 left a 0.57 mm sliver at the corners; printcheck)
    ring = ring.faces(">Z").edges().chamfer(0.3)
    b = b.union(ring.cut(front_corners(2.5)))
    # hinge: recess for the lid skirt and a groove for its lip, both full width
    # (the skirt ends then swing free). The groove ceiling is a 45 deg slope:
    # no flat ceiling, no support.
    b = b.cut(box(-50, 50, Y_RECESS, Y_OUT_B + 1, Z_GROOVE0, Z_SPLIT + 0.01))
    dz = Y_RECESS - Y_GROOVE0
    groove = (cq.Workplane("YZ").polyline([
        (Y_GROOVE0, Z_GROOVE0), (Y_RECESS + 0.01, Z_GROOVE0),
        (Y_RECESS + 0.01, Z_CEIL + 0.01), (Y_RECESS, Z_CEIL),
        (Y_GROOVE0, Z_CEIL - dz)]).close().extrude(50, both=True))
    b = b.cut(groove)
    # 45 deg relief on the outer edge below the skirt (swing clearance)
    zr = Z_GROOVE0
    relief = (cq.Workplane("YZ").polyline([(Y_OUT_B - SK_CH, zr), (Y_OUT_B + 1, zr),
                                            (Y_OUT_B + 1, zr - SK_CH - 1)]).close()
              .extrude(50, both=True))
    b = b.cut(relief)
    # reliefs in the lap ring around the board-screw heads
    for (u, v) in BOARD_HOLES:
        b = b.cut(cyl(bx(u), by(v), HEAD_D + 0.8, Z_PCB_TOP + 0.01, Z_SPLIT + LAP_H + 1))
    # Command strip locators: two V-grooves at the strip edges (no bridges)
    for y in (STRIP_YC - STRIP_W / 2 - VGROOVE, STRIP_YC + STRIP_W / 2 + VGROOVE):
        v = (cq.Workplane("YZ").polyline([(y - VGROOVE, -0.01), (y + VGROOVE, -0.01),
                                          (y, VGROOVE)]).close().extrude(60, both=True))
        b = b.cut(v)
    return b


def sw_labels():
    """RESET / BOOT text, LABEL_DEPTH deep into the roof top. Each label
    sits beside its pinhole on the outer side, LABEL_GAP from the entry
    cone, centred on the hole in Y."""
    out = None
    for (u, v), (txt, side) in zip(SW, SW_LABELS):
        x, y = bx(u), by(v)
        t = (cq.Workplane("XY").workplane(offset=Z_TOP + 0.01)
             .text(txt, LABEL_SIZE, -(LABEL_DEPTH + 0.01), kind="bold",
                   halign="center", valign="center"))
        bb = t.val().BoundingBox()
        edge = x + side * ((PIN_D + 1.0) / 2 + LABEL_GAP)
        dx = edge - (bb.xmax if side < 0 else bb.xmin)
        t = t.translate((dx, y - (bb.ymin + bb.ymax) / 2, 0))
        out = t if out is None else out.union(t)
    return out


def h3_post():
    """Closure post over H3 (solid; the pilot is cut in lid_features)."""
    cx, cy = bx(CLOSE_HOLE[0]), by(CLOSE_HOLE[1])
    post = cyl(cx, cy, BOSS_D, Z_PCB_TOP + 0.05, Z_IN_TOP + 0.1)
    return post.cut(rbox(-X_IN - LAP_T - FIT, X_IN + LAP_T + FIT,
                         Y_IN_F - LAP_T - FIT, Y_IN_B + LAP_T + FIT,
                         Z_SPLIT - 1, Z_SPLIT + LAP_H + FIT, 1.0 + LAP_T + FIT)
                    .cut(rbox(-X_IN + FIT, X_IN - FIT, Y_IN_F + FIT, Y_IN_B - FIT,
                              Z_SPLIT - 2, Z_SPLIT + LAP_H + 2, 1.0)))


def led_guide():
    """LED light guide block (solid; the cells are cut in lid_features)."""
    (lu, lv0), (_, lv1) = LEDS
    cx, cy = bx(lu), (by(lv0) + by(lv1)) / 2
    half = abs(by(lv0) - by(lv1)) / 2 + 0.8 + 0.8    # cell half 0.8 + 0.8 wall
    return box(cx - 2.0, cx + 2.0, cy - half, cy + half, Z_PCB_TOP + 1.3, Z_IN_TOP + 0.1)


def lid_features(lid):
    # lap: remove the inner half of the lid wall where the base ring enters
    lid = lid.cut(rbox(-X_IN - LAP_T - FIT, X_IN + LAP_T + FIT,
                       Y_IN_F - LAP_T - FIT, Y_IN_B + LAP_T + FIT,
                       Z_SPLIT - 1, Z_SPLIT + LAP_H + FIT, 1.0 + LAP_T + FIT))
    # hinge skirt with an inward lip (catches under the base groove)
    xs = X_OUT - R_OUT
    outer = rbox(-X_OUT, X_OUT, Y_OUT_F, Y_OUT_B, Z_SPLIT - SK_H - 1, Z_SPLIT + 1, R_OUT)
    skirt = outer.intersect(box(-50, 50, Y_OUT_B - SK_T, Y_OUT_B + 1,
                                Z_SPLIT - SK_H, Z_SPLIT + 0.5))
    skirt = skirt.edges("<Z").edges(">Y").chamfer(SK_CH - 0.1)
    # lip: tip face LIP_T high, then a 45 deg top slope up to the skirt. Prints
    # roof down as a 45 deg wall. Ends FIT short of the groove ends.
    y_root = Y_OUT_B - SK_T
    lip = (cq.Workplane("YZ").polyline([
        (Y_LIP_TIP, Z_LIP0 + LIP_CH), (Y_LIP_TIP + LIP_CH, Z_LIP0),
        (y_root + 0.01, Z_LIP0), (y_root + 0.01, lip_slope_z(y_root + 0.01)),
        (Y_LIP_TIP, lip_slope_z(Y_LIP_TIP))]).close().extrude(xs - FIT, both=True))
    lid = lid.union(skirt).union(lip)
    # full wall at the front corners (no lap there, see front_corners)
    wall = (rbox(-X_OUT, X_OUT, Y_OUT_F, Y_OUT_B, Z_SPLIT, Z_SPLIT + LAP_H + FIT + 0.05, R_OUT)
            .cut(rbox(-X_IN, X_IN, Y_IN_F, Y_IN_B, Z_SPLIT - 1, Z_SPLIT + LAP_H + 1, 0.5)))
    lid = lid.union(wall.intersect(front_corners(0.0)))
    # reliefs in the lid wall around the board-screw heads
    for (u, v) in BOARD_HOLES:
        lid = lid.cut(cyl(bx(u), by(v), HEAD_D + 0.8, Z_PCB_TOP - 1, Z_PCB_TOP + HEAD_K + 0.5))
    # closure post over H3, pilot hole from below
    cx, cy = bx(CLOSE_HOLE[0]), by(CLOSE_HOLE[1])
    lid = lid.union(h3_post())
    eng = L_CLOSE - (Z_PCB_TOP - CB_DEPTH)
    if CLOSE_INSERT:
        lid = lid.cut(cyl(cx, cy, INSERT_HOLE, Z_PCB_TOP - 1, Z_PCB_TOP + INSERT_L + 0.5))
        lid = lid.cut(cyl(cx, cy, CLEAR, Z_PCB_TOP, Z_PCB_TOP + eng + 0.8))
    else:
        lid = lid.cut(cyl(cx, cy, PILOT, Z_PCB_TOP - 1, Z_PCB_TOP + eng + 0.8))
    z_end = Z_PCB_TOP + 0.05
    hole_d = INSERT_HOLE if CLOSE_INSERT else PILOT
    lid = lid.cut(cone(cx, cy, hole_d + 2 * LEAD, hole_d, z_end - 0.01, z_end + LEAD))
    # RESET / BOOT pinholes with guide tubes (end 1.2 mm above the actuator)
    for (u, v) in SW:
        x, y = bx(u), by(v)
        z_end = Z_PCB_TOP + SW_TOP + 1.2
        # tube with a tapered end (Ø4.2 -> Ø4.4 over 0.5 mm; tip wall 0.8 mm)
        tube = (cyl(x, y, 4.4, z_end + 0.5, Z_IN_TOP + 0.1)
                .union(cone(x, y, 4.2, 4.4, z_end, z_end + 0.5)))
        lid = lid.union(tube)
        lid = lid.cut(cyl(x, y, PIN_D, z_end - 1, Z_TOP + 1))
        # conical entry on the roof (paper clip finds the hole)
        lid = lid.cut(cone(x, y, PIN_D + 1.0, PIN_D, Z_TOP - 0.5, Z_TOP + 0.01, flip=True))
        # flared exit at the tube end, over the switch
        lid = lid.cut(cone(x, y, PIN_D + 0.4, PIN_D, z_end - 0.01, z_end + 0.2))
    lid = lid.cut(sw_labels())
    # LED light guide: one tube, two cells, a hole above each LED
    (lu, lv0), (_, lv1) = LEDS
    cx = bx(lu)
    lid = lid.union(led_guide())
    for v in (lv0, lv1):
        lid = lid.cut(box(cx - 1.2, cx + 1.2, by(v) - 0.8, by(v) + 0.8,
                          Z_PCB_TOP + 1.0, Z_IN_TOP))
        lid = lid.cut(cyl(cx, by(v), LED_D, Z_IN_TOP - 0.5, Z_TOP + 1))
        lid = lid.cut(cone(cx, by(v), LED_D + 0.6, LED_D, Z_TOP - 0.3, Z_TOP + 0.01, flip=True))
    # antenna locating rib on the back wall, at the +X edge. With the roof it
    # makes a corner: push the FPC up and into it. The -X end (solder area,
    # cable) and the bottom edge stay open. Prints as a vertical fin.
    x = ANT_X1 + RIB_GAP
    lid = lid.union(box(x, x + RIB_T, Y_IN_B - RIB_D, Y_IN_B + 0.1,
                        ANT_Z0 - 0.5, Z_IN_TOP + 0.1))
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


# --- mating cable plugs (fully seated), for check [7] and the render ---
# RJ45 8P8C plug: body 11.7 W x 8.0 H plus the latch (+3.0 free), 15 mm in the
# jack, 7 mm out; boot 14 W x 12 H. J1 mouth (STEP): z 0.7..11.9 above PCB.
RJ_PLUG = dict(w=11.7, h=11.0, z0=0.9, inside=15.0, outside=7.0,
               boot_w=14.0, boot_h=12.0, boot_l=15.0, snagless_gap=4.0)
# USB-C: max overmold 12.35 x 6.5 (spec); design value 12.4 x 6.6. Shell
# 8.34 x 2.56 enters 6.65. Receptacle centre 1.65 above the PCB top (STEP).
USB_PLUG = dict(w=12.4, h=6.6, r=1.0, zc=1.65, shell_w=8.34, shell_h=2.56, shell_l=6.65,
                mold_l=25.0)


def plugs():
    """Plug envelopes in the mated position: (name, solid)."""
    yf = -BH / 2                        # connector faces at the board edge
    out = []
    x = bx(RJ[0])
    p = RJ_PLUG
    z0 = Z_PCB_TOP + p["z0"]
    zc = z0 + p["h"] / 2
    out.append(("RJ45 plug + latch",
                box(x - p["w"] / 2, x + p["w"] / 2, yf - p["outside"], yf + p["inside"],
                    z0, z0 + p["h"])))
    for name, ys in (("RJ45 boot", yf - p["outside"]),
                     ("RJ45 snagless boot", yf - p["snagless_gap"])):
        out.append((name, box(x - p["boot_w"] / 2, x + p["boot_w"] / 2,
                              ys - p["boot_l"], ys,
                              zc - p["boot_h"] / 2, zc + p["boot_h"] / 2)))
    x = bx(USB[0])
    q = USB_PLUG
    zc = Z_PCB_TOP + q["zc"]
    out.append(("USB-C overmold", box(x - q["w"] / 2, x + q["w"] / 2, yf - q["mold_l"], yf,
                                      zc - q["h"] / 2, zc + q["h"] / 2)
                .edges("|Y").fillet(q["r"])))
    out.append(("USB-C shell", box(x - q["shell_w"] / 2, x + q["shell_w"] / 2,
                                   yf, yf + q["shell_l"],
                                   zc - q["shell_h"] / 2, zc + q["shell_h"] / 2)))
    return out


def hinge_zones(part):
    """Boxes (model frame) around the hinge faces, for mech/printcheck.py.
    Base: back wall from the groove inner wall to the outer face, groove
    floor to the split. Lid: skirt and lip."""
    y0 = Y_GROOVE0 - 0.5
    z0 = Z_GROOVE0 - 0.5
    if part == "base":
        return [("hinge groove", (-X_OUT, X_OUT, y0, Y_OUT_B + 1, z0, Z_SPLIT + 0.5))]
    return [("hinge skirt + lip", (-X_OUT, X_OUT, y0, Y_OUT_B + 1, z0, Z_SPLIT + 0.5))]


_FX = ANT_X0 + ANT_FEED                     # feed x
_CY = Y_IN_B - ANT_T - ANT_CABLE / 2         # cable axis on the flex face


def antenna():
    """FPC antenna on the back wall: (flat FPC, solder joint, cable on the
    face from the joint down to the bottom edge)."""
    fpc = box(ANT_X0, ANT_X1, Y_IN_B - ANT_T, Y_IN_B, ANT_Z0, ANT_Z1)
    jw, jz, jd = ANT_JOINT
    joint = box(_FX - jw / 2, _FX + jw / 2, Y_IN_B - jd, Y_IN_B - 0.01,
                ANT_Z0, ANT_Z0 + jz)
    cable = (cq.Workplane("XY").workplane(offset=ANT_Z0 - 0.01).center(_FX, _CY)
             .circle(ANT_CABLE / 2).extrude(jz))
    return fpc, joint, cable


def antenna_zone():
    """Volume the FPC antenna occupies (for the metal-distance check)."""
    fpc, joint, cable = antenna()
    return fpc.union(joint).union(cable)


# W.FL / MHF III receptacle on the module (ee-me-interface section 4) and a
# cable route: off the flex bottom edge, one arc of radius CABLE_R_MIN in a
# vertical plane (from straight down to the plug direction), then a straight
# run to the plug. A right-angle W.FL plug turns freely about its mating
# axis, so its cable can leave toward the antenna feed.
WFL = (6.6, 2.6)
Z_PLUG = Z_PCB_TOP + 3.5                    # cable axis at the plug
_P0 = cq.Vector(_FX, _CY, ANT_Z0)          # cable leaves the flex edge here
_PT = cq.Vector(bx(WFL[0]), by(WFL[1]), Z_PLUG)


def _route_geometry(r=CABLE_R_MIN):
    """Arc + line in the vertical plane through _P0 and _PT. Returns the
    plane, (start, arc mid, tangent point, end) in plane coordinates
    (s along the horizontal, z relative to _P0)."""
    dh = cq.Vector(_PT.x - _P0.x, _PT.y - _P0.y, 0)
    h = dh.normalized()
    plane = cq.Plane(origin=_P0, xDir=h, normal=h.cross(cq.Vector(0, 0, 1)))
    tx, tz = dh.Length, _PT.z - _P0.z
    cx, cz = r, 0.0                         # arc centre: starts at (0, 0) heading down
    vx, vz = tx - cx, tz - cz
    d = math.hypot(vx, vz)
    base, off = math.atan2(vz, vx), math.acos(r / d)
    best = None
    for th in (base + off, base - off):
        th %= 2 * math.pi
        px, pz = cx + r * math.cos(th), cz + r * math.sin(th)
        ux, uz = -math.sin(th), math.cos(th)     # counter-clockwise travel
        if (tx - px) * ux + (tz - pz) * uz > 0 and math.pi < th <= 2 * math.pi:
            best = th
    th = best
    tm = (math.pi + th) / 2
    return plane, (0.0, 0.0), (cx + r * math.cos(tm), cz + r * math.sin(tm)), \
        (cx + r * math.cos(th), cz + r * math.sin(th)), (tx, tz)


def _cable_path():
    """[arc, line] edges of the cable route, in the enclosure frame."""
    plane, p0, pm, pt, pe = _route_geometry()
    w = [plane.toWorldCoords(q) for q in (p0, pm, pt, pe)]
    return [cq.Edge.makeThreePointArc(w[0], w[1], w[2]), cq.Edge.makeLine(w[2], w[3])]


def cable_length():
    """Length of the cable route (antenna edge to the W.FL plug), mm."""
    return sum(e.Length() for e in _cable_path())


def cable_min_radius():
    """Bend radius of the route: the arc radius (the rest is straight), mm."""
    return _cable_path()[0].radius()


def cable_exit_angle():
    """Slope of the straight run into the plug, degrees from horizontal."""
    _, _, _, pt, pe = _route_geometry()
    return math.degrees(math.atan2(pe[1] - pt[1], pe[0] - pt[0]))


def cable_route(d=ANT_CABLE + 0.4):
    """Swept tube along the cable route (cable diameter + 0.4 mm)."""
    path = cq.Wire.assembleEdges(_cable_path())
    prof = cq.Workplane(cq.Plane(origin=_P0, xDir=cq.Vector(1, 0, 0),
                                 normal=cq.Vector(0, 0, -1))).circle(d / 2)
    return prof.sweep(cq.Workplane().add(path))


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


def check_models(sols):
    """Catch bad 3D-model offsets: no part may sink into the PCB, and key
    part heights must match the datasheet."""
    ok = True
    pcb = max(sols, key=lambda s: s.BoundingBox().xlen * s.BoundingBox().ylen)
    print("\n[0] 3D models vs PCB and datasheet")
    sunk = []
    for s in sols:
        if s is pcb:
            continue
        c = s.intersect(pcb)
        v = c.Volume() if c else 0.0
        if v > 2.0:     # small legs in unmodelled slots are OK
            bb = s.BoundingBox()
            sunk.append((round(v, 1), round(bb.center.x, 1), round(bb.center.y, 1)))
    print(f"  parts inside the PCB substrate: {len(sunk)} {sunk[:6]}")
    ok &= not sunk
    for name, (u, v, top, below) in DATASHEET.items():
        x, y = bx(u), by(v)
        hit = [s for s in sols if s is not pcb
               and s.BoundingBox().xmin <= x <= s.BoundingBox().xmax
               and s.BoundingBox().ymin <= y <= s.BoundingBox().ymax]
        if not hit:
            print(f"  {name}: no model found at ({u}, {v})  FAIL")
            ok = False
            continue
        t = max(s.BoundingBox().zmax for s in hit) - Z_PCB_TOP
        d = Z_PCB_BOT - min(s.BoundingBox().zmin for s in hit)
        good = abs(t - top) <= HEIGHT_TOL
        msg = f"  {name}: top {t:.2f} mm (datasheet {top})"
        if below is not None:
            good &= abs(d - below) <= HEIGHT_TOL
            msg += f", below PCB {d:.2f} mm (datasheet {below})"
        print(msg, "OK" if good else "FAIL")
        ok &= good
    return ok


def check(base, lid):
    ok = True
    board = board_solids()
    bb = board.BoundingBox()
    print(f"board in frame: x {bb.xmin:.2f}..{bb.xmax:.2f} y {bb.ymin:.2f}..{bb.ymax:.2f} "
          f"z {bb.zmin:.2f}..{bb.zmax:.2f}")
    sols = board.Solids()
    b, l = base.val(), lid.val()
    ok &= check_models(sols)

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
    # each pinhole must sit over its switch actuator (the small top solid)
    for (u, v), (txt, _) in zip(SW, SW_LABELS):
        x, y = bx(u), by(v)
        act = [s.BoundingBox() for s in parts
               if s.BoundingBox().xmin <= x <= s.BoundingBox().xmax
               and s.BoundingBox().ymin <= y <= s.BoundingBox().ymax
               and abs(s.BoundingBox().zmax - Z_PCB_TOP - SW_TOP) < 0.1
               and s.BoundingBox().xlen < 3.0]
        if not act:
            print(f"  {txt} pinhole: no switch actuator under it  FAIL")
            ok = False
            continue
        c = act[0].center
        off = math.hypot(c.x - x, c.y - y)
        good = off <= 0.1
        ok &= good
        print(f"  {txt} pinhole over actuator (dia {act[0].xlen:.1f}): offset {off:.2f} mm",
              "OK" if good else "FAIL")
    ok &= pcb_free > 0.3 and dmin > 0.15   # 0.2 mm front gap is by design

    print("\n[4] antenna on the lid back wall (R-5, R-6, R-7)")
    az = antenna_zone().val()
    for name, major, _ in sc:
        d = major.val().distance(az)
        lim = METAL_MIN[name[:2]]
        ok &= d >= lim
        print(f"  {name} to antenna: {d:.1f} mm (>= {lim:g} mm)", "OK" if d >= lim else "FAIL")
    pcb_gap = pcb.distance(az)
    ok &= pcb_gap >= 10.0
    print(f"  PCB (ground) to antenna: {pcb_gap:.1f} mm (R-5: >= 10 mm)",
          "OK" if pcb_gap >= 10.0 else "FAIL")
    print(f"  FPC x {ANT_X0:.1f}..{ANT_X1:.1f} (inner wall x {-X_IN:.1f}..{X_IN:.1f}), "
          f"z {ANT_Z0:.1f}..{ANT_Z1:.1f} (lid wall from z {Z_SPLIT + LAP_H + FIT:.1f})")
    ant = [p.val() for p in antenna()]
    ha = [overlaps(sols, a) for a in ant]
    hl = sum((a.intersect(l).Volume() for a in ant), 0.0)
    hb0 = sum((a.intersect(b).Volume() for a in ant), 0.0)
    ok &= not any(ha) and hl < 0.01 and hb0 < 0.01 and ANT_Z0 > Z_SPLIT + LAP_H + FIT
    print(f"  FPC / joint / cable: board {[len(x) for x in ha]} hits, lid {hl:.3f} mm3, "
          f"base {hb0:.3f} mm3")
    cr = cable_route().val()
    hc = overlaps([cr], b) + overlaps([cr], l)
    hb = overlaps(parts, cr)
    rmin = cable_min_radius()
    ok &= not hc and not hb and rmin >= CABLE_R_MIN
    print(f"  cable route antenna edge -> W.FL (tube {ANT_CABLE + 0.4:.2f} mm): base/lid "
          f"{len(hc)} hits, board parts {len(hb)} hits {hb[:3]}; length {cable_length():.0f} mm")
    print(f"  cable min bend radius {rmin:.1f} mm (>= {CABLE_R_MIN:g} mm)",
          "OK" if rmin >= CABLE_R_MIN else "FAIL")
    print(f"  straight run into the plug: {cable_exit_angle():.0f} deg up from horizontal")
    print(f"  feed x {_FX:.1f} (from the photo, +-3 mm); cable drops off the bottom "
          f"edge at z {ANT_Z0:.1f}, {ANT_Z0 - Z_PCB_TOP:.1f} mm above the PCB top")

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

    print("\n[7] cable plugs, fully mated (must not touch the enclosure)")
    for name, sol in plugs():
        if "shell" in name:
            continue                    # inside the receptacle, away from the walls
        v = sum(sol.val().intersect(p).Volume() for p in (b, l))
        d = min(sol.val().distance(p) for p in (b, l))
        ok &= v < 0.01
        print(f"  {name}: overlap {v:.3f} mm3, clearance {d:.2f} mm",
              "OK" if v < 0.01 else "FAIL")
    p, q = RJ_PLUG, USB_PLUG
    out = Y_OUT_F - (-BH / 2 - p["outside"])
    print(f"  RJ45: plug face reaches the jack face (seats fully). The plug sticks out "
          f"{out:.1f} mm past the outer wall: the latch tail is outside, thumb-reachable.")
    print(f"  RJ45: latch side faces the PCB; latch is {Z_PCB_TOP + p['z0']:.1f} mm "
          f"above the mounting face")
    print(f"  USB-C: overmold face reaches the receptacle face (seats fully). Opening "
          f"{USB[2]} x {USB[3]} vs overmold {q['w']} x {q['h']}: "
          f"{(USB[2] - q['w']) / 2:.2f} / {(USB[3] - q['h']) / 2:.2f} mm per side")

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
    if "--check" in sys.argv or "--printcheck" in sys.argv:
        import printcheck               # FDM check on the STL files just written
        print()
        print("[8] FDM printability (mech/printcheck.py)")
        if printcheck.main():
            sys.exit(1)


if __name__ == "__main__":
    main()
