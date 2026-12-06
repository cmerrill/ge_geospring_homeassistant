"""Render review images of the enclosure (offscreen VTK).

    mech/.venv/Scripts/python.exe mech/render.py [--board PATH]

Builds the parts with enclosure.py, loads build/board.step and writes
docs/review/mech/*.png: closed views, exploded view with screws, base with
board, lid inside, base bottom, the antenna on the lid back wall (with the
cable route and a section), section views (H3 closure screw + hinge, H1 board screw),
lead-in close-ups, cables plugged in, and the print orientation with the
overhangs found by mech/printcheck.py.
"""
import os
import tempfile

import cadquery as cq
import numpy as np
import vtk

import enclosure as enc

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "docs", "review", "mech")
TMP = tempfile.mkdtemp(prefix="encl_render_")

SHELL = (0.80, 0.80, 0.76)
LID = (0.62, 0.74, 0.90)
GREEN = (0.15, 0.45, 0.2)
METAL = (0.20, 0.20, 0.25)
ANTC = (0.85, 0.55, 0.10)       # antenna FPC
CABLE = (0.10, 0.10, 0.10)
BASE_S = (0.55, 0.55, 0.52)
LID_S = (0.35, 0.55, 0.85)


def stl(shape, name):
    path = os.path.join(TMP, name + ".stl")
    if isinstance(shape, cq.Workplane):
        shape = shape.val() if len(shape.vals()) == 1 else cq.Compound.makeCompound(shape.vals())
    shape.exportStl(path, tolerance=0.03, angularTolerance=0.15)
    return path


def actor(path, color, opacity=1.0, move=(0, 0, 0), flip=False, printed=False):
    r = vtk.vtkSTLReader()
    r.SetFileName(path)
    t = vtk.vtkTransform()
    t.Translate(*move)
    if flip:  # show the lid upside down (print orientation)
        t.Translate(0, 0, enc.Z_TOP)
        t.RotateY(180)
    if printed:  # print orientation used by printcheck.py: 180 deg about X
        t.Translate(0, 0, enc.Z_TOP)
        t.RotateX(180)
    tf = vtk.vtkTransformPolyDataFilter()
    tf.SetTransform(t)
    tf.SetInputConnection(r.GetOutputPort())
    n = vtk.vtkPolyDataNormals()
    n.SetInputConnection(tf.GetOutputPort())
    n.SetFeatureAngle(35)
    m = vtk.vtkPolyDataMapper()
    m.SetInputConnection(n.GetOutputPort())
    a = vtk.vtkActor()
    a.SetMapper(m)
    p = a.GetProperty()
    p.SetColor(*color)
    p.SetOpacity(opacity)
    p.SetSpecular(0.2)
    return a


def label(ren, text, x, y, size=22):
    t = vtk.vtkTextActor()
    t.SetInput(text)
    t.GetTextProperty().SetFontSize(size)
    t.GetTextProperty().SetColor(0.1, 0.1, 0.1)
    t.SetDisplayPosition(x, y)
    ren.AddActor2D(t)


def shot(actors, name, pos, up=(0, 0, 1), focal=None, zoom=1.15, parallel=None,
         notes=(), size=(1400, 1050)):
    """parallel: None for a perspective view with auto framing, or the half
    height (mm) of a parallel view centred on focal."""
    ren = vtk.vtkRenderer()
    ren.SetBackground(1, 1, 1)
    for a in actors:
        ren.AddActor(a)
    for i, txt in enumerate(notes):
        label(ren, txt, 20, size[1] - 40 - 30 * i)
    win = vtk.vtkRenderWindow()
    win.SetOffScreenRendering(1)
    win.AddRenderer(ren)
    win.SetSize(*size)
    cam = ren.GetActiveCamera()
    cam.SetFocalPoint(*(focal or (0, enc.Y_IN_C, enc.Z_TOP / 2)))
    cam.SetPosition(*pos)
    cam.SetViewUp(*up)
    if parallel:
        cam.ParallelProjectionOn()
        cam.SetParallelScale(parallel)
        ren.ResetCameraClippingRange()
    else:
        ren.ResetCamera()
        cam.Zoom(zoom)
    win.Render()
    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(win)
    w2i.Update()
    wr = vtk.vtkPNGWriter()
    wr.SetFileName(os.path.join(OUT, name))
    wr.SetInputConnection(w2i.GetOutputPort())
    wr.Write()
    print("wrote", name)


def section(shape, x, t=0.2):
    """Thin slab of a shape at X = x: a 2D section for a side view."""
    slab = enc.box(x - t, x, -200, 200, -200, 200)
    if isinstance(shape, cq.Workplane):
        shape = shape.val()
    return shape.intersect(slab.val())


def section_view(base, lid, board, scr, x, name, notes, focal_yz, half):
    acts = []
    for shape, tag, col in ((base, "_b", BASE_S), (lid, "_l", LID_S),
                            (board, "_pcb", GREEN), (scr, "_s", METAL)):
        sec = section(shape, x)
        if sec.Volume() > 1e-6:         # skip empty sections (no screw here)
            acts.append(actor(stl(sec, name + tag), col))
    fy, fz = focal_yz
    shot(acts, name, (x + 300, fy, fz), focal=(x, fy, fz), parallel=half, notes=notes)


def points_actor(pts, color, move=(0, 0, 0), size=3):
    vp = vtk.vtkPoints()
    for p in pts:
        vp.InsertNextPoint(p[0] + move[0], p[1] + move[1], p[2] + move[2])
    pd = vtk.vtkPolyData()
    pd.SetPoints(vp)
    g = vtk.vtkVertexGlyphFilter()
    g.SetInputData(pd)
    m = vtk.vtkPolyDataMapper()
    m.SetInputConnection(g.GetOutputPort())
    a = vtk.vtkActor()
    a.SetMapper(m)
    a.GetProperty().SetColor(*color)
    a.GetProperty().SetPointSize(size)
    return a


def main():
    os.makedirs(OUT, exist_ok=True)
    base, lid = enc.build()
    board = enc.board_solids()
    scr = cq.Compound.makeCompound([m.val() for _, m, _ in enc.screws()])
    f_base, f_lid = stl(base, "base"), stl(lid, "lid")
    f_board, f_scr = stl(board, "board"), stl(scr, "screws")

    front = (-90, -150, 90)
    back = (110, 190, 110)
    shot([actor(f_base, SHELL), actor(f_lid, LID)], "closed_front.png", front,
         notes=["Closed, front: USB-C and RJ45 openings (chamfered)"])
    shot([actor(f_base, SHELL), actor(f_lid, LID)], "closed_back.png", back,
         notes=["Closed, back: lid skirt over the base (hinge lip inside)"])

    # exploded: lid up, board up, screws on their axes
    up_l, up_b = 32.0, 12.0
    bs = cq.Compound.makeCompound([m.val() for n, m, _ in enc.screws() if n[:2] != "H3"])
    cs = cq.Compound.makeCompound([m.val() for n, m, _ in enc.screws() if n[:2] == "H3"])
    shot([actor(f_base, SHELL), actor(f_board, GREEN, move=(0, 0, up_b)),
          actor(stl(bs, "bscr"), METAL, move=(0, 0, up_b + 8)),
          actor(stl(cs, "cscr"), METAL, move=(0, 0, -14)),
          actor(f_lid, LID, opacity=0.45, move=(0, 0, up_l))],
         "exploded.png", (-130, -170, 120), focal=(0, enc.Y_IN_C, 12), zoom=1.05,
         notes=["Exploded: 2 x M3x6 hold the board (H1, H2)",
                "1 x M3x12 from below through H3 closes the lid"])

    shot([actor(f_base, SHELL), actor(f_board, GREEN), actor(f_scr, METAL)],
         "base_with_board.png", (0, -40, 200), up=(0, 1, 0),
         notes=["Base + board: screws H1, H2 into base bosses; bay at the top"])
    shot([actor(f_lid, LID, flip=True)], "lid_inside.png", (60, -120, 160),
         notes=["Lid inside (print orientation): H3 post, pinhole tubes, LED guide, antenna rib, skirt"])
    ys = enc.by(enc.SW[0][1])
    shot([actor(f_lid, LID)], "lid_labels.png", (4.3, ys - 25, enc.Z_TOP + 100), up=(0, 1, 0),
         focal=(4.3, ys, enc.Z_TOP), parallel=14,
         notes=["Roof: RESET and BOOT engraved 0.6 mm deep beside the pinholes",
                f"Bold sans, {enc.LABEL_SIZE:g} mm font; cable edge (front) at the bottom"])

    # antenna on the lid back wall (Molex 146153), cable route to the W.FL plug
    ant = cq.Compound.makeCompound([a.val() for a in enc.antenna()])
    f_ant = stl(ant, "antenna")
    f_cab = stl(enc.cable_route(enc.ANT_CABLE), "cable")
    zm = enc.Z_TOP - (enc.ANT_Z0 + enc.ANT_Z1) / 2      # antenna middle, lid flipped
    shot([actor(f_lid, LID, flip=True), actor(f_ant, ANTC, flip=True)],
         "lid_antenna.png", (0, -90, 110), focal=(0, enc.Y_IN_B - 6, zm), zoom=1.3,
         notes=["Lid inside (turned over) with the antenna (orange) on the back wall",
                "Molex 146153: 35 x 9 mm flex, top edge on the roof, +X edge on the rib",
                "Solder pads left of centre, cable drops off the bottom edge (lid turned over)"])
    shot([actor(f_base, SHELL), actor(f_board, GREEN), actor(f_scr, METAL),
          actor(f_lid, LID, opacity=0.25), actor(f_ant, ANTC), actor(f_cab, CABLE)],
         "antenna_in_lid.png", (-110, -90, 140), focal=(-6, 18, 12), zoom=1.3,
         notes=["Closed, lid transparent: antenna on the back wall, 11 mm behind the PCB",
                f"Cable: off the bottom edge, 4 mm bend, straight to the W.FL plug: "
                f"{enc.cable_length():.0f} mm (dia {enc.ANT_CABLE} mm)"])
    xa = (enc.ANT_X0 + enc.ANT_X1) / 2
    section_view(base, lid, board, ant, xa, "section_antenna.png",
                 ["Section through the antenna (dark line on the back wall)",
                  "PCB back edge to the antenna: 11 mm (R-5: >= 10 mm)"],
                 (enc.Y_IN_C + 6, enc.Z_TOP / 2), 18)
    shot([actor(f_base, SHELL), actor(f_scr, METAL)], "base_bottom.png", (40, -90, -160),
         notes=["Base bottom: V-grooves mark the Command strip edges; H3 head recessed"])

    # cables plugged in: RJ45 plug + standard boot, USB-C overmold, fully mated
    plg = cq.Compound.makeCompound([s.val() for n, s in enc.plugs() if "snagless" not in n])
    f_plg = stl(plg, "plugs")
    shot([actor(f_base, SHELL), actor(f_lid, LID), actor(f_plg, (0.25, 0.25, 0.3))],
         "cables_plugged.png", (-110, -170, 80), focal=(0, enc.Y_OUT_F - 10, 12),
         zoom=1.0, notes=["Cables plugged in fully: RJ45 plug + boot, USB-C overmold",
                          "0 overlap; RJ45 latch tail outside the wall (thumb access)"])
    shot([actor(stl(section(base, enc.bx(enc.RJ[0])), "rj_b"), BASE_S),
          actor(stl(section(lid, enc.bx(enc.RJ[0])), "rj_l"), LID_S),
          actor(stl(section(board, enc.bx(enc.RJ[0])), "rj_pcb"), GREEN),
          actor(stl(section(plg, enc.bx(enc.RJ[0])), "rj_p"), METAL)],
         "section_rj45_plug.png", (enc.bx(enc.RJ[0]) + 300, enc.Y_OUT_F, 12),
         focal=(enc.bx(enc.RJ[0]), enc.Y_OUT_F - 2, 12), parallel=14,
         notes=["Section through J1 with the RJ45 plug (dark) fully seated",
                "Opening chamfered 0.6 x 45 deg outside; plug and boot clear the wall"])

    # lead-in close-ups
    xs = enc.bx(enc.SW[0][0])
    ys = enc.by(enc.SW[0][1])
    section_view(base, lid, board, scr, xs, "section_leadin_pinhole.png",
                 ["Lead-in: RESET pinhole. Roof entry cone 3.2 -> 2.2 mm,",
                  "tube end tapered 4.4 -> 4.2 mm, flare 2.6 mm at the tube tip"],
                 (ys, (enc.Z_TOP + enc.Z_PCB_TOP) / 2 + 1), 9)
    xh, yh = enc.bx(enc.CLOSE_HOLE[0]), enc.by(enc.CLOSE_HOLE[1])
    section_view(base, lid, board, scr, xh, "section_leadin_h3.png",
                 ["Lead-ins at H3: 0.3 mm chamfer at the counterbore mouth (bed side),",
                  "cone where the screw leaves the column, 0.5 x 45 deg on the lid pilot"],
                 (yh, enc.Z_SPLIT + 1), 9)
    x1, y1 = enc.bx(enc.BOARD_HOLES[0][0]), enc.by(enc.BOARD_HOLES[0][1])
    section_view(base, lid, board, scr, x1, "section_leadin_h1.png",
                 ["Lead-in at H1: 0.5 x 45 deg countersink on the boss pilot"],
                 (y1, enc.Z_PCB_BOT), 6)

    # print orientation and the overhang regions from printcheck.py
    npz = os.path.join(enc.OUT, "overhangs.npz")
    if os.path.exists(npz):
        oh = np.load(npz)
        dx = 2 * enc.X_OUT + 10
        shot([actor(f_base, SHELL, opacity=0.35), actor(f_lid, LID, opacity=0.35,
                                                        printed=True, move=(dx, 0, 0)),
              points_actor(oh["base"], (0.85, 0.1, 0.1)),
              points_actor(oh["lid"], (0.85, 0.1, 0.1), move=(dx, 0, 0))],
             "print_overhangs.png", (dx / 2 - 60, -170, 150), focal=(dx / 2, 0, 5),
             zoom=1.1, notes=["Print orientation: base floor down (left), lid roof down (right)",
                              "Red: layers that overhang the layer below (printcheck.py)",
                              "Only the H3 bridge steps (accepted). Hinge: none (forbidden); no supports"])

    # sections, seen from +X: front at left, antenna bay at right
    x3 = enc.bx(enc.CLOSE_HOLE[0])
    section_view(base, lid, board, scr, x3, "section_h3_hinge.png",
                 ["Section through H3. Grey base, blue lid, green PCB/parts, dark screw",
                  "Front (left): M3x12 from below: base column -> PCB -> lid post",
                  "Back (right): lid skirt lip hooks under the base groove (hinge)",
                  "Antenna (not shown) on the inside of the lid back wall"],
                 (enc.Y_IN_C, enc.Z_TOP / 2), 20)
    section_view(base, lid, board, scr, x3, "section_hinge_detail.png",
                 ["Hinge detail: lid lip (0.9 mm) under the base groove ceiling",
                  "Lip top and groove ceiling: parallel 45 deg slopes, 0.2 mm gap.",
                  "No flat ceiling: both print without support. Front screw stops the swing"],
                 (enc.Y_OUT_B - 2.5, enc.Z_SPLIT - 1), 5)
    x1 = enc.bx(enc.BOARD_HOLES[0][0])
    section_view(base, lid, board, scr, x1, "section_h1_board_screw.png",
                 ["Section through H1: M3x6 clamps the PCB onto the base boss",
                  "Board retention does not depend on the lid"],
                 (enc.Y_IN_C, enc.Z_TOP / 2), 20)


if __name__ == "__main__":
    main()
