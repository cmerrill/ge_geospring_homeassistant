"""Render review images of the enclosure (offscreen VTK).

    mech/.venv/Scripts/python.exe mech/render.py [--board PATH]

Builds the parts with enclosure.py, loads build/board.step and writes
docs/review/mech/*.png: closed views, exploded view with screws, base with
board, lid inside, base bottom, and two section views (H3 closure screw +
hinge, H1 board screw).
"""
import os
import tempfile

import cadquery as cq
import vtk

import enclosure as enc

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "docs", "review", "mech")
TMP = tempfile.mkdtemp(prefix="encl_render_")

SHELL = (0.80, 0.80, 0.76)
LID = (0.62, 0.74, 0.90)
GREEN = (0.15, 0.45, 0.2)
METAL = (0.20, 0.20, 0.25)
BASE_S = (0.55, 0.55, 0.52)
LID_S = (0.35, 0.55, 0.85)


def stl(shape, name):
    path = os.path.join(TMP, name + ".stl")
    if isinstance(shape, cq.Workplane):
        shape = shape.val() if len(shape.vals()) == 1 else cq.Compound.makeCompound(shape.vals())
    shape.exportStl(path, tolerance=0.03, angularTolerance=0.15)
    return path


def actor(path, color, opacity=1.0, move=(0, 0, 0), flip=False):
    r = vtk.vtkSTLReader()
    r.SetFileName(path)
    t = vtk.vtkTransform()
    t.Translate(*move)
    if flip:  # show the lid upside down (print orientation)
        t.Translate(0, 0, enc.Z_TOP)
        t.RotateY(180)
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
    acts = [actor(stl(section(base, x), name + "_b"), BASE_S),
            actor(stl(section(lid, x), name + "_l"), LID_S),
            actor(stl(section(board, x), name + "_pcb"), GREEN),
            actor(stl(section(scr, x), name + "_s"), METAL)]
    fy, fz = focal_yz
    shot(acts, name, (x + 300, fy, fz), focal=(x, fy, fz), parallel=half, notes=notes)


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
         notes=["Lid inside (print orientation): H3 post, guides, antenna ribs, skirt"])
    shot([actor(f_base, SHELL), actor(f_scr, METAL)], "base_bottom.png", (40, -90, -160),
         notes=["Base bottom: Command strip recess, H3 head recessed"])

    # sections, seen from +X: front at left, antenna bay at right
    x3 = enc.bx(enc.CLOSE_HOLE[0])
    section_view(base, lid, board, scr, x3, "section_h3_hinge.png",
                 ["Section through H3. Grey base, blue lid, green PCB/parts, dark screw",
                  "Front (left): M3x12 from below: base column -> PCB -> lid post",
                  "Back (right): lid skirt lip hooks under the base groove (hinge)"],
                 (enc.Y_IN_C, enc.Z_TOP / 2), 20)
    section_view(base, lid, board, scr, x3, "section_hinge_detail.png",
                 ["Hinge detail: lid lip (0.9 mm) under the base groove ceiling",
                  "The lid swings about the lip; the front screw stops the swing"],
                 (enc.Y_OUT_B - 2.5, enc.Z_SPLIT - 1), 5)
    x1 = enc.bx(enc.BOARD_HOLES[0][0])
    section_view(base, lid, board, scr, x1, "section_h1_board_screw.png",
                 ["Section through H1: M3x6 clamps the PCB onto the base boss",
                  "Board retention does not depend on the lid"],
                 (enc.Y_IN_C, enc.Z_TOP / 2), 20)


if __name__ == "__main__":
    main()
