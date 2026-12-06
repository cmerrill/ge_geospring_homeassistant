"""Render review images of the enclosure (offscreen VTK).

    mech/.venv/Scripts/python.exe mech/render.py

Needs mech/out/{base,lid}.stl (enclosure.py) and build/board.step.
Writes docs/review/mech/*.png.
"""
import os

import cadquery as cq
import vtk

import enclosure as enc

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "docs", "review", "mech")
BOARD_STL = os.path.join(HERE, "..", "build", "board.stl")


def actor(stl, color, opacity=1.0, dz=0.0, flip=False):
    r = vtk.vtkSTLReader()
    r.SetFileName(stl)
    t = vtk.vtkTransform()
    if flip:  # show the lid upside down (print orientation)
        t.Translate(0, 0, enc.Z_TOP)
        t.RotateY(180)
    t.Translate(0, 0, dz)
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


def shot(actors, name, pos, up=(0, 0, 1), size=(1400, 1050)):
    ren = vtk.vtkRenderer()
    ren.SetBackground(1, 1, 1)
    for a in actors:
        ren.AddActor(a)
    win = vtk.vtkRenderWindow()
    win.SetOffScreenRendering(1)
    win.AddRenderer(ren)
    win.SetSize(*size)
    cam = ren.GetActiveCamera()
    cam.SetFocalPoint(0, enc.Y_IN_C, enc.Z_TOP / 2)
    cam.SetPosition(*pos)
    cam.SetViewUp(*up)
    ren.ResetCamera()
    cam.Zoom(1.15)
    win.Render()
    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(win)
    w2i.Update()
    wr = vtk.vtkPNGWriter()
    wr.SetFileName(os.path.join(OUT, name))
    wr.SetInputConnection(w2i.GetOutputPort())
    wr.Write()
    print("wrote", name)


def main():
    os.makedirs(OUT, exist_ok=True)
    if not os.path.exists(BOARD_STL):
        cq.exporters.export(cq.Workplane().add(enc.board_solids()), BOARD_STL,
                            tolerance=0.05, angularTolerance=0.3)
    base_stl = os.path.join(enc.OUT, "base.stl")
    lid_stl = os.path.join(enc.OUT, "lid.stl")
    shell_c = (0.86, 0.86, 0.83)
    lid_c = (0.80, 0.84, 0.90)
    green = (0.15, 0.45, 0.2)
    front = (-90, -150, 90)      # front-left, above: cable openings
    back = (110, 190, 110)       # back-right, above
    shot([actor(base_stl, shell_c), actor(lid_stl, lid_c)], "closed_front.png", front)
    shot([actor(base_stl, shell_c), actor(lid_stl, lid_c)], "closed_back.png", back)
    shot([actor(base_stl, shell_c), actor(BOARD_STL, green),
          actor(lid_stl, lid_c, opacity=0.35, dz=30)], "exploded.png", (-120, -170, 150))
    shot([actor(base_stl, shell_c), actor(BOARD_STL, green)], "base_with_board.png",
         (0, -40, 200), up=(0, 1, 0))
    shot([actor(lid_stl, lid_c, flip=True)], "lid_inside.png", (60, -120, 160))
    shot([actor(base_stl, shell_c)], "base_bottom.png", (40, -90, -160))


if __name__ == "__main__":
    main()
