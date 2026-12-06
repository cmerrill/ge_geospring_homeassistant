"""Add GND stitching vias after routing, then refill the zones.

    "C:/Program Files/KiCad/10.0/bin/python.exe" -I tools/stitch_gnd.py BOARD

Before 0: the router sometimes leaves two same-net vias almost on top of
   each other (< 0.25 mm apart, hole-to-hole error). The second one goes;
   its tracks are moved onto the via that stays.
0. USB flanks: GND vias along both sides of the B.Cu USB pair, USB_OFF mm
   off its centre line, about USB_PITCH apart, where they fit (B.Cu and In1
   fill, clear of F.Cu pads and tracks).
   They tie the B.Cu pour beside the pair to the In2 GND strip and In1.
0b. Pad vias: each top-side GND pad of a part (not J*) with no GND via
   within PAD_VIA_R gets one, at the nearest spot that fits as in 1. This
   gives decoupling caps and IC GND pins a short path to In1.
1. Grid: a via goes on a grid point (spacing PITCH) when the point lies
   inside the filled GND pour on F.Cu, B.Cu and In1.Cu, with room for the
   via plus clearance on all three, and outside rule areas that forbid vias.
2. Fragments: after a refill, each F.Cu/B.Cu GND fragment without a GND via
   or THT pad gets one via. Small fragments use a tighter fit (via copper
   inside the fill). The pass repeats, because a new via can split a pour.
"""
import math
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_pcb import OX, OY, USB_FLANK_CL  # noqa: E402

PITCH = 2.5        # mm, stitching grid
FINE = 0.25        # mm, search grid for fragments without a via
VIA_D, VIA_DRILL = 0.6, 0.3
CLEAR = 0.2        # mm, via edge to other copper (zone fill already holds 0.2)
PAD_GAP = 0.15     # mm, via edge to any pad edge (no via-in-pad)
PAD_VIA_R = 1.5    # mm, a GND pad wants a GND via within this distance
USB_OFF = (1.65, 1.8, 1.95, 2.1, 2.3)  # mm, USB flank vias: offsets from the
                   # pair centre line, nearest first (gen_pcb USB_FLANK_VIA 1.3
                   # + via radius). The buck U2 sits over the pair on F.Cu,
                   # so many spots are taken there.
USB_PITCH = 1.6    # mm, USB flank vias: target spacing along the pair


def mm(v):
    return pcbnew.FromMM(v)


def fills(board, layer):
    out = pcbnew.SHAPE_POLY_SET()
    for z in board.Zones():
        if not z.GetIsRuleArea() and z.GetNetname() == "GND" and z.IsOnLayer(layer):
            out.BooleanAdd(z.GetFilledPolysList(layer))
    return out


def dedupe_vias(board):
    vias = [v for v in board.GetTracks() if v.GetClass() == "PCB_VIA"]
    gone = 0
    for i, a in enumerate(vias):
        if a is None:
            continue
        for j in range(i + 1, len(vias)):
            c = vias[j]
            if c is None or c.GetNetCode() != a.GetNetCode() or c.IsLocked():
                continue
            if (c.GetPosition() - a.GetPosition()).EuclideanNorm() < mm(0.25):
                for t in board.GetTracks():
                    if t.GetClass() == "PCB_TRACK" and t.GetNetCode() == a.GetNetCode():
                        if t.GetStart() == c.GetPosition():
                            t.SetStart(a.GetPosition())
                        if t.GetEnd() == c.GetPosition():
                            t.SetEnd(a.GetPosition())
                board.Remove(c)
                vias[j] = None
                gone += 1
    if gone:
        print(f"stitch_gnd: removed {gone} duplicate router vias")


def main(path):
    board = pcbnew.LoadBoard(path)
    dedupe_vias(board)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    gnd = board.FindNet("GND")
    r = mm(VIA_D / 2 + CLEAR)
    layers = (pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In1_Cu)

    def allowed(rad, on=layers, ko_rad=None):
        """Area where a via centre fits inside the GND fill on the given layers."""
        res = None
        for layer in on:
            f = fills(board, layer)
            f.Deflate(rad, pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, mm(0.02))
            if res is None:
                res = f
            else:
                res.BooleanIntersection(f)
        for z in board.Zones():
            if z.GetIsRuleArea() and z.GetDoNotAllowVias():
                ko = z.Outline().CloneDropTriangulation()
                ko.Inflate(rad if ko_rad is None else ko_rad, pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, mm(0.02))
                res.BooleanSubtract(ko)
        return res

    # existing holes: keep hole-to-hole spacing
    holes = [(v.GetPosition(), v.GetDrillValue(), v.GetNetname()) for v in board.GetTracks()
             if v.GetClass() == "PCB_VIA"]
    holes += [(p.GetPosition(), max(p.GetDrillSize().x, p.GetDrillSize().y), p.GetNetname())
              for p in board.GetPads() if p.GetDrillSize().x > 0]

    # no via-in-pad: via copper keeps PAD_GAP from every pad, any net (the
    # GND fill covers solidly joined GND pads, so the fill test alone allows it)
    pad_ko = []
    for p in board.GetPads():
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            if p.IsOnLayer(layer):
                sp = pcbnew.SHAPE_POLY_SET()
                p.TransformShapeToPolygon(sp, layer, mm(VIA_D / 2 + PAD_GAP), mm(0.01),
                                          pcbnew.ERROR_OUTSIDE)
                pad_ko.append(sp)

    def free(pt, area=None, gap=0.5):
        if any(sp.Contains(pt) for sp in pad_ko):
            return False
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
        # USB flanks: inside the B.Cu and In1 fill; F.Cu is checked item by item
        # (a keep-out needs no clearance, only the via copper outside it)
        areas["usb"] = allowed(r, (pcbnew.B_Cu, pcbnew.In1_Cu), mm(VIA_D / 2 + 0.05))

    def clear_on_f(pt):
        """No F.Cu pad or track within CLEAR of the via copper (no via-in-pad)."""
        for p in board.GetPads():
            if p.IsOnLayer(pcbnew.F_Cu):
                sp = pcbnew.SHAPE_POLY_SET()
                p.TransformShapeToPolygon(sp, pcbnew.F_Cu, mm(VIA_D / 2 + CLEAR), mm(0.01),
                                          pcbnew.ERROR_OUTSIDE)
                if sp.Contains(pt):
                    return False
        for t in board.GetTracks():
            if t.GetClass() == "PCB_TRACK" and t.GetLayer() == pcbnew.F_Cu                     and t.GetNetname() != "GND" and t.HitTest(pt, mm(VIA_D / 2 + CLEAR)):
                return False
        return True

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
    refresh()
    # 0. USB flanks: walk the centre line, both sides; the first via that
    #    fits after each USB_PITCH of travel (fill-based fit as for the grid)
    for side in (1, -1):
        last = -1e9
        s0 = 0.0
        for (x0, y0), (x1, y1) in zip(USB_FLANK_CL, USB_FLANK_CL[1:]):
            L = math.hypot(x1 - x0, y1 - y0)
            ux, uy = (x1 - x0) / L, (y1 - y0) / L
            t = 0.0
            while t <= L:
                if s0 + t - last >= USB_PITCH:
                    for off in USB_OFF:
                        x = x0 + ux * t + uy * off * side
                        y = y0 + uy * t - ux * off * side
                        p = pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))
                        if free(p, areas["usb"], gap=0.5) and clear_on_f(p):
                            add(p)
                            n += 1
                            last = s0 + t
                            break
                t += 0.05
            s0 += L
    if n:
        refresh()
    print(f"stitch_gnd: {n} USB flank vias")
    # 0b. GND pads without a nearby GND via
    k0 = n
    for p in board.GetPads():
        fp = p.GetParentFootprint()
        if p.GetNetname() != "GND" or not p.IsOnLayer(pcbnew.F_Cu)                 or fp.GetReference().startswith(("J", "H", "TH")):
            continue
        c = p.GetPosition()
        if any(net == "GND" and (h - c).EuclideanNorm() < mm(PAD_VIA_R) for h, _, net in holes):
            continue
        done = False
        rr = 0.6
        while rr <= PAD_VIA_R and not done:
            for a in range(0, 360, 15):
                q = pcbnew.VECTOR2I(int(c.x + mm(rr) * math.cos(math.radians(a))),
                                    int(c.y + mm(rr) * math.sin(math.radians(a))))
                if free(q):
                    add(q)
                    n += 1
                    done = True
                    break
            rr += 0.1
        if done:
            refresh()
    print(f"stitch_gnd: {n - k0} pad GND vias")
    # 1. regular stitching grid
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
