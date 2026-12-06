"""Place reference designators on F.SilkS next to each top-side part.

    "C:/Program Files/KiCad/10.0/bin/python.exe" -I tools/silk_refs.py BOARD

Runs after routing. The F.Fab reference stays.
Each label is a footprint text "${REFERENCE}" on F.SilkS, SIZE high,
STROKE wide (smaller SIZES as fallback). Candidate spots lie on a STEP grid
within REACH of the part body (courtyard shrunk by BODY_IN), rotation 0
or 90. The free spot nearest the body wins. A spot is free when the
label box (plus margins) misses:
  - every pad mask opening (vias are tented, so silk may cross them),
  - every other part body, NPTH hole and the board edge,
  - all silk graphics and labels already placed.
The label centre must also be nearer its own body than any other body.
LEDs, buttons and connectors go first; then the most constrained part; each new
label removes the spots it blocks for the remaining parts.
Parts with no free spot get no silk label; the script prints them.
"""
import math
import sys

import pcbnew

SIZE, STROKE = 0.7, 0.12          # mm, label height and stroke
SIZES = ((SIZE, STROKE), (0.6, 0.12), (0.5, 0.1))  # mm, tried in order
SLACK = 0.3                       # mm, cost band searched for least harm
SIZE_COST = 1.0                   # mm-equivalent penalty per size step down
REACH, STEP = 2.0, 0.05           # mm, max label-to-body gap, search grid
CRT_IN = 0.5                      # mm, courtyard -> body, joined with outline
BODY_IN = 0.2                     # mm, courtyard -> body
M_PAD, M_SILK, M_BODY = 0.15, 0.1, 0.05   # mm, margins
M_CONN = 1.0                      # mm, connector pads: model pin tails overhang
M_LABEL = 0.3                     # mm, label to label (so neighbours do not run together)
ROT_COST = 0.4                    # mm-equivalent penalty for 90 deg text
EDGE = 0.4                        # mm, label to board edge
FIRST = ("D4", "D5", "SW", "J")   # LEDs, buttons, connectors: labelled first
SKIP = ("H", "TH", "TP")          # holes, tooling holes, bottom test pads
TAG = "${REFERENCE}"


def mm(v):
    return pcbnew.FromMM(v)


class Box:
    def __init__(self, x0, y0, x1, y1):
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1

    @staticmethod
    def of(bb, grow=0):
        g = mm(grow)
        return Box(bb.GetLeft() - g, bb.GetTop() - g, bb.GetRight() + g, bb.GetBottom() + g)

    def hits(self, o):
        return not (self.x1 <= o.x0 or o.x1 <= self.x0 or self.y1 <= o.y0 or o.y1 <= self.y0)


def body(fp):
    """Part body: F.Fab outline + pads; else F.SilkS outline + pads (JLC
    footprints draw the body on silk), joined with the courtyard shrunk by
    CRT_IN; else the courtyard shrunk by BODY_IN."""
    pads = [p.GetBoundingBox() for p in fp.Pads() if p.IsOnLayer(pcbnew.F_Cu)]
    for layer in (pcbnew.F_Fab, pcbnew.F_SilkS):
        gs = [g.GetBoundingBox() for g in fp.GraphicalItems()
              if g.GetLayer() == layer and g.GetClass() != "PCB_TEXT"]
        if gs:
            bbs = gs + pads
            cy = fp.GetCourtyard(pcbnew.F_CrtYd)
            if cy.OutlineCount():           # outline may stop short (J1 front silk removed)
                c = cy.BBox()
                c.Inflate(-mm(CRT_IN))
                bbs.append(c)
            return Box(min(b.GetLeft() for b in bbs), min(b.GetTop() for b in bbs),
                       max(b.GetRight() for b in bbs), max(b.GetBottom() for b in bbs))
    cy = fp.GetCourtyard(pcbnew.F_CrtYd)
    bb = cy.BBox()
    return Box(bb.GetLeft() + mm(BODY_IN), bb.GetTop() + mm(BODY_IN),
               bb.GetRight() - mm(BODY_IN), bb.GetBottom() - mm(BODY_IN))


def gap(px, py, b):
    return math.hypot(max(b.x0 - px, px - b.x1, 0), max(b.y0 - py, py - b.y1, 0))


def main(path):
    board = pcbnew.LoadBoard(path)
    # remove labels from an earlier run
    for fp in board.Footprints():
        for g in list(fp.GraphicalItems()):
            if g.GetClass() == "PCB_TEXT" and g.GetLayer() == pcbnew.F_SilkS and g.GetText() == TAG:
                fp.Delete(g)
    edge = board.GetBoardEdgesBoundingBox()
    inner = Box(edge.GetLeft() + mm(EDGE), edge.GetTop() + mm(EDGE),
                edge.GetRight() - mm(EDGE), edge.GetBottom() - mm(EDGE))
    corners = []                    # rounded corners: keep labels out of 2 mm squares
    for x in (edge.GetLeft(), edge.GetRight() - mm(2)):
        for y in (edge.GetTop(), edge.GetBottom() - mm(2)):
            corners.append(Box(x, y, x + mm(2), y + mm(2)))
    hard = list(corners)
    for p in board.GetPads():
        if p.IsOnLayer(pcbnew.F_Mask) or p.IsOnLayer(pcbnew.F_Cu) or p.GetDrillSize().x:
            conn = p.GetParentFootprint().GetReference().startswith("J")
            hard.append(Box.of(p.GetBoundingBox(), M_CONN if conn else M_PAD))
    bodies = {}
    for fp in board.Footprints():
        if fp.GetLayer() != pcbnew.F_Cu or fp.GetReference().startswith(("H", "TH")):
            continue
        bodies[fp.GetReference()] = body(fp)
        for g in fp.GraphicalItems():
            if g.GetLayer() == pcbnew.F_SilkS and g.GetClass() != "PCB_TEXT":
                hard.append(Box.of(g.GetBoundingBox(), M_SILK))
    for g in board.GetDrawings():
        if g.GetLayer() == pcbnew.F_SilkS:
            hard.append(Box.of(g.GetBoundingBox(), M_SILK))
    for fp in board.Footprints():          # mounting / tooling hole keep clear
        if fp.GetReference().startswith(("H", "TH")):
            hard.append(Box.of(fp.GetBoundingBox(), 0.1))
    fps = [f for f in board.Footprints()
           if f.GetLayer() == pcbnew.F_Cu and not f.GetReference().startswith(SKIP)]
    # 1. every free spot for every part (static obstacles only)
    cands, texts = {}, {}
    for fp in fps:
        ref = fp.GetReference()
        bd = bodies[ref]
        t = pcbnew.PCB_TEXT(fp)
        t.SetText(TAG)
        t.SetLayer(pcbnew.F_SilkS)
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
        t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        t.SetKeepUpright(False)
        fp.Add(t)
        texts[ref] = t
        own = bd
        win = Box(bd.x0 - mm(REACH + 2), bd.y0 - mm(REACH + 2), bd.x1 + mm(REACH + 2), bd.y1 + mm(REACH + 2))
        near = [h for h in hard if win.hits(h)]
        rivals = [o for r, o in bodies.items() if r != ref and win.hits(o)]
        near += [Box(o.x0 - mm(M_BODY), o.y0 - mm(M_BODY), o.x1 + mm(M_BODY), o.y1 + mm(M_BODY))
                 for o in rivals]
        out = []
        for k, (size, stroke) in enumerate(SIZES):
            t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
            t.SetTextThickness(mm(stroke))
            for rot in (0, 90):
                t.SetTextAngleDegrees(rot)
                t.SetPosition(pcbnew.VECTOR2I(0, 0))
                ink = pcbnew.SHAPE_POLY_SET()       # real stroke outline, not the text box
                t.TransformTextToPolySet(ink, 0, mm(0.005), pcbnew.ERROR_OUTSIDE)
                ib = ink.BBox()
                ix0, iy0, ix1, iy1 = ib.GetLeft(), ib.GetTop(), ib.GetRight(), ib.GetBottom()
                step = mm(STEP)
                y = bd.y0 - mm(REACH) - iy1
                while y <= bd.y1 + mm(REACH) - iy0:
                    x = bd.x0 - mm(REACH) - ix1
                    while x <= bd.x1 + mm(REACH) - ix0:
                        lb = Box(x + ix0, y + iy0, x + ix1, y + iy1)
                        px, py = x, y
                        x += step
                        if (lb.x0 < inner.x0 or lb.y0 < inner.y0 or lb.x1 > inner.x1
                                or lb.y1 > inner.y1 or lb.hits(own)
                                or any(lb.hits(h) for h in near)):
                            continue
                        cx, cy = (lb.x0 + lb.x1) // 2, (lb.y0 + lb.y1) // 2
                        mine = gap(cx, cy, own)
                        if any(gap(cx, cy, o) <= mine for o in rivals):
                            continue
                        dx = max(own.x0 - lb.x1, lb.x0 - own.x1, 0)
                        dy = max(own.y0 - lb.y1, lb.y0 - own.y1, 0)
                        cost = pcbnew.ToMM(max(dx, dy)) + (ROT_COST if rot else 0) + SIZE_COST * k
                        out.append((cost, k, rot, px, py, lb))
                    y += step
        out.sort(key=lambda c: c[0])
        cands[ref] = out
    # 2. most constrained part first; prune spots that clash with each new label
    placed, omitted, small = 0, [], []
    todo = set(cands)
    while todo:
        ref = min(todo, key=lambda r: (not r.startswith(FIRST), len(cands[r]) or 10 ** 9, r))
        todo.discard(ref)
        t = texts[ref]
        if not cands[ref]:
            t.GetParentFootprint().Delete(t)
            omitted.append(ref)
            continue
        # among near-best spots, take the one that blocks fewest spots of others
        top = [c for c in cands[ref] if c[0] <= cands[ref][0][0] + SLACK][:60]

        def harm(c):
            kb = Box(c[5].x0 - mm(M_LABEL), c[5].y0 - mm(M_LABEL), c[5].x1 + mm(M_LABEL), c[5].y1 + mm(M_LABEL))
            n = 0
            for r in todo:
                left = sum(1 for d in cands[r] if not d[5].hits(kb))
                n += 1000 if (cands[r] and not left) else len(cands[r]) - left
            return (n, c[0])
        _, k, rot, x, y, lb = min(top, key=harm)
        size, stroke = SIZES[k]
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(stroke))
        t.SetTextAngleDegrees(rot)
        t.SetPosition(pcbnew.VECTOR2I(x, y))
        keep = Box(lb.x0 - mm(M_LABEL), lb.y0 - mm(M_LABEL), lb.x1 + mm(M_LABEL), lb.y1 + mm(M_LABEL))
        for r in todo:
            cands[r] = [c for c in cands[r] if not c[5].hits(keep)]
        placed += 1
        if k:
            small.append(f"{ref}:{size}")
    board.Save(path)
    print(f"silk_refs: {placed} placed ({len(small)} smaller than {SIZE} mm: {' '.join(sorted(small))}); "
          f"{len(omitted)} omitted: {' '.join(sorted(omitted))}")


if __name__ == "__main__":
    main(sys.argv[1])
