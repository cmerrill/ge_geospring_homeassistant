"""Add GND stitching vias after routing, then refill the zones.

    "C:/Program Files/KiCad/10.0/bin/python.exe" -I tools/stitch_gnd.py BOARD

1. Grid: a via goes on a grid point (spacing PITCH) when the point lies
   inside the filled GND pour on F.Cu, B.Cu and In1.Cu, with room for the
   via plus clearance on all three, and outside rule areas that forbid vias.
2. Fragments: after a refill, each F.Cu/B.Cu GND fragment without a GND via
   or THT pad gets one via. Small fragments use a tighter fit (via copper
   inside the fill). The pass repeats, because a new via can split a pour.
"""
import sys

import pcbnew

PITCH = 2.5        # mm, stitching grid
FINE = 0.25        # mm, search grid for fragments without a via
VIA_D, VIA_DRILL = 0.6, 0.3
CLEAR = 0.2        # mm, via edge to other copper (zone fill already holds 0.2)


def mm(v):
    return pcbnew.FromMM(v)


def fills(board, layer):
    out = pcbnew.SHAPE_POLY_SET()
    for z in board.Zones():
        if not z.GetIsRuleArea() and z.GetNetname() == "GND" and z.IsOnLayer(layer):
            out.BooleanAdd(z.GetFilledPolysList(layer))
    return out


def main(path):
    board = pcbnew.LoadBoard(path)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    gnd = board.FindNet("GND")
    r = mm(VIA_D / 2 + CLEAR)
    layers = (pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In1_Cu)

    def allowed(rad):
        """Area where a via centre fits inside the GND fill on all three layers."""
        res = None
        for layer in layers:
            f = fills(board, layer)
            f.Deflate(rad, pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, mm(0.02))
            if res is None:
                res = f
            else:
                res.BooleanIntersection(f)
        for z in board.Zones():
            if z.GetIsRuleArea() and z.GetDoNotAllowVias():
                ko = z.Outline().CloneDropTriangulation()
                ko.Inflate(rad, pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, mm(0.02))
                res.BooleanSubtract(ko)
        return res

    # existing holes: keep hole-to-hole spacing
    holes = [(v.GetPosition(), v.GetDrillValue(), v.GetNetname()) for v in board.GetTracks()
             if v.GetClass() == "PCB_VIA"]
    holes += [(p.GetPosition(), max(p.GetDrillSize().x, p.GetDrillSize().y), p.GetNetname())
              for p in board.GetPads() if p.GetDrillSize().x > 0]

    def free(pt, area=None, gap=0.5):
        for c, d, _ in holes:
            if (c - pt).EuclideanNorm() < (d + mm(VIA_DRILL)) / 2 + mm(gap):
                return False
        return (area or areas["ok"]).Contains(pt)

    def add(pt):
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pt)
        v.SetWidth(mm(VIA_D))
        v.SetDrill(mm(VIA_DRILL))
        v.SetNet(gnd)
        board.Add(v)
        holes.append((pt, mm(VIA_DRILL), "GND"))

    bb = board.GetBoardEdgesBoundingBox()
    areas = {}

    def refresh():
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        areas["ok"] = allowed(r)
        # Fallback for small fragments: the fill edge already keeps the zone
        # clearance to other copper, so the via copper only has to stay inside it.
        areas["tight"] = allowed(mm(VIA_D / 2 + 0.02))

    def fragments(final):
        """One via in every F/B fragment that has no GND via or THT pad yet."""
        added = 0
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            f = fills(board, layer)
            for i in range(f.OutlineCount()):
                o = f.Outline(i)
                if any(o.PointInside(c) for c, _, net in holes if net == "GND"):
                    continue
                obb = o.BBox()
                done = False
                for area, gap, step in ((areas["ok"], 0.5, FINE), (areas["tight"], 0.25, 0.05)):
                    y = obb.GetTop()
                    while y <= obb.GetBottom() and not done:
                        x = obb.GetLeft()
                        while x <= obb.GetRight():
                            pt = pcbnew.VECTOR2I(x, y)
                            if o.PointInside(pt) and free(pt, area, gap):
                                add(pt)
                                added += 1
                                done = True
                                break
                            x += mm(step)
                        y += mm(step)
                    if done:
                        break
                if not done and final:
                    c = obb.Centre()
                    print(f"stitch_gnd: note: no via fits in {board.GetLayerName(layer)} fragment"
                          f" at ({c.x / 1e6 - 100:.2f}, {c.y / 1e6 - 100:.2f}) (DRC shows if it floats)")
        return added

    n = 0
    # 1. regular stitching grid
    refresh()
    y = bb.GetTop() + mm(PITCH / 2)
    while y < bb.GetBottom():
        x = bb.GetLeft() + mm(PITCH / 2)
        while x < bb.GetRight():
            pt = pcbnew.VECTOR2I(x, y)
            if free(pt):
                add(pt)
                n += 1
            x += mm(PITCH)
        y += mm(PITCH)
    # 2. fragments left without a via (grid vias can split a pour); repeat
    #    because a new via can split a fragment again
    for k in range(4):
        refresh()
        got = fragments(final=(k == 3))
        n += got
        if not got:
            fragments(final=True)
            break
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(path)
    print(f"stitch_gnd: added {n} GND vias")


if __name__ == "__main__":
    main(sys.argv[1])
