"""Measure the USB D+/D- pair on the routed board.

    "C:/Program Files/KiCad/10.0/bin/python.exe" -I tools/usb_report.py [BOARD]

For each net: track length along the copper path between two pads
(shortest path over track segments and vias), track widths and via count.
Legs: J2 A-row and B-row -> U5 input pin, and U5 output pin -> U4 pin.
Skew = |D+ - D-| per leg (U5 out -> U4 is the matched, coupled section).
"""
import heapq
import os
import sys
from collections import defaultdict

import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOARD = os.path.join(ROOT, "hw", "kicad", "geospring_adapter.kicad_pcb")
LEGS = [("J2 A-row -> U5", {"USB_DP": ("J2", "A6", "U5", "3"), "USB_DN": ("J2", "A7", "U5", "1")}),
        ("J2 B-row -> U5", {"USB_DP": ("J2", "B6", "U5", "3"), "USB_DN": ("J2", "B7", "U5", "1")}),
        ("U5 -> U4 (coupled)", {"USB_DP": ("U5", "4", "U4", "18"), "USB_DN": ("U5", "6", "U4", "17")})]


def key(p):
    return (round(p.x / 1000), round(p.y / 1000))     # 1 um grid


def path_len(board, net, a, b):
    g = defaultdict(list)
    for t in board.GetTracks():
        if t.GetNetname() != net or t.GetClass() != "PCB_TRACK":
            continue
        s, e = key(t.GetStart()), key(t.GetEnd())
        L = t.GetLength() / 1e6
        g[s].append((e, L))
        g[e].append((s, L))
    # vias join layers at one point: same key, nothing to add
    src = [n for n in g if a.HitTest(pcbnew.VECTOR2I(n[0] * 1000, n[1] * 1000))]
    dst = {n for n in g if b.HitTest(pcbnew.VECTOR2I(n[0] * 1000, n[1] * 1000))}
    dist = {n: 0.0 for n in src}
    q = [(0.0, n) for n in src]
    while q:
        d, n = heapq.heappop(q)
        if n in dst:
            return d
        if d > dist.get(n, 1e9):
            continue
        for m, L in g[n]:
            if d + L < dist.get(m, 1e9):
                dist[m] = d + L
                heapq.heappush(q, (d + L, m))
    return None


def main(path):
    board = pcbnew.LoadBoard(path)
    pad = lambda r, n: board.FindFootprintByReference(r).FindPadByNumber(n)
    for net in ("USB_DP", "USB_DN"):
        tr = [t for t in board.GetTracks() if t.GetNetname() == net]
        vias = [t for t in tr if t.GetClass() == "PCB_VIA"]
        widths = sorted({round(t.GetWidth() / 1e6, 3) for t in tr if t.GetClass() == "PCB_TRACK"})
        total = sum(t.GetLength() for t in tr if t.GetClass() == "PCB_TRACK") / 1e6
        print(f"{net}: {len(vias)} vias, widths {widths} mm, total copper {total:.2f} mm")
    for name, legs in LEGS:
        L = {net: path_len(board, net, pad(r1, p1), pad(r2, p2)) for net, (r1, p1, r2, p2) in legs.items()}
        sk = abs(L["USB_DP"] - L["USB_DN"]) if None not in L.values() else None
        print(f"{name:20} D+ {L['USB_DP']:.3f} mm  D- {L['USB_DN']:.3f} mm  skew {sk:.3f} mm")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else BOARD)
