"""Generate the rev A board (placement, nets, outline, holes, zones, rules).

    "C:/Program Files/KiCad/10.0/bin/python.exe" -I tools/gen_pcb.py [--check]

Reads the netlist that kicad-cli exports from the schematic, so footprint
paths, values and nets match the schematic (DRC schematic parity).
Writes hw/kicad/geospring_adapter.kicad_pcb (unrouted) and the net classes
in geospring_adapter.kicad_pro. Routing is a separate step (tools/route_pcb.sh).
--check only runs the placement check on the current board file.

Board: 4 layers, JLC04161H-7628 stackup.
  F.Cu   signals + GND pour
  In1.Cu solid GND plane
  In2.Cu power planes: +3V3 (background), VSYS and 5V_BUS regions
  B.Cu   signals + GND pour

Coordinates are mm from the top-left board corner, y down (see
docs/ee-me-interface.md). Rotation is KiCad's (degrees, CCW on screen).
"""
import json
import math
import os
import re
import subprocess
import sys
import tempfile

import pcbnew

sys.path.insert(0, os.path.dirname(__file__))
from sexp import find, find1, parse  # noqa: E402
from sch_parts import BY_REF  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
KDIR = os.path.join(ROOT, "hw", "kicad")
KCLI = "C:/Program Files/KiCad/10.0/bin/kicad-cli.exe"
STD = "C:/Program Files/KiCad/10.0/share/kicad/footprints"
LOCAL = {"JLC-MCP": os.path.join(KDIR, "libraries", "footprints", "JLC-MCP.pretty")}
OUT = os.path.join(KDIR, "geospring_adapter.kicad_pcb")

OX, OY = 100.0, 100.0          # board origin on the KiCad page
W, H = 44.0, 34.0              # board size (docs/ee-me-interface.md)
CORNER = 1.5                   # outline corner radius

# ref: (x, y, rot). Blocks are described in docs/pcb-plan.md.
PLACE = {
    # --- connectors, front edge (y = H); cables exit the same way ---
    "J2": (6.2, H - 3.6, 0),        # USB-C, receptacle face flush with the edge
    "J1": (35.5, H - 9.01, 0),      # RJ45, mouth flush with the edge
    # --- ESP32 module, top-left; W.FL on its top-left corner ---
    "U4": (11.2, 7.6, 0),
    # module 3V3 decoupling, LEDs: left column next to the module pins
    "C15": (1.15, 4.6, 90), "C17": (2.8, 5.2, 90),
    "R16": (2.85, 7.25, 90), "R15": (1.3, 8.1, 0),
    "D4": (1.8, 9.5, 0), "D5": (1.8, 11.9, 0),
    "C16": (16.4, 14.75, 0), "R12": (17.5, 16.3, 0),
    # --- UI: RESET and BOOT right of the module, EN RC under RESET ---
    "SW1": (23.0, 3.4, 0), "SW2": (31.0, 3.4, 0),
    "R11": (21.0, 7.0, 0), "C18": (23.2, 7.0, 0),
    "TP1": (8.0, 4.0, 0), "TP2": (10.6, 4.0, 0), "TP3": (8.0, 6.6, 0), "TP4": (10.6, 6.6, 0),
    # --- 3V3 buck (TPS62933 ref layout: Cin at VIN/GND, short SW loop) ---
    "U2": (9.4, 16.4, 90), "C7": (9.4, 14.55, 0), "C6": (12.9, 14.75, 0),
    "L1": (8.2, 19.15, 180), "C8": (10.45, 18.8, 90),
    "R10": (11.6, 18.8, 90), "C9": (12.8, 18.8, 90), "R9": (14.0, 18.8, 90),
    "C10": (7.5, 21.6, 0), "C11": (36.0, 3.0, 90),
    # --- USB-C support, above J2 ---
    "U5": (6.2, 24.75, 0), "R13": (3.3, 24.8, 90), "C20": (2.0, 24.8, 90),
    "R14": (8.85, 24.8, 90), "C19": (10.4, 24.8, 90),
    # --- 5V_BUS LDO ---
    "U3": (17.9, 19.7, 0), "C13": (24.0, 18.9, 0), "C14": (26.5, 19.5, 90),
    "C12": (18.4, 23.4, 90),
    # --- power mux and appliance input ---
    "U1": (13.5, 24.1, 0), "C5": (13.0, 21.3, 0),
    "R3": (16.4, 23.0, 0), "R4": (16.4, 24.05, 0), "R5": (16.4, 25.1, 0), "R6": (16.4, 26.15, 0),
    "R7": (12.55, 26.9, 0), "C4": (14.5, 26.9, 0), "R8": (12.55, 27.95, 0),
    "R1": (18.4, 25.4, 90), "R2": (19.6, 23.4, 90), "C3": (19.6, 25.4, 90),
    "D1": (23.2, 25.1, 90), "D2": (25.8, 25.1, 90), "D3": (25.5, 30.3, 90),
    "C1": (24.0, 21.2, 0), "C2": (26.5, 21.5, 90),
    # --- GEA3 bus ---
    "U7": (22.0, 10.2, 180), "C21": (19.25, 9.3, 90), "R17": (19.25, 11.4, 90),
    "C22": (24.75, 9.3, 90), "D6": (27.3, 10.2, 0), "R18": (30.3, 10.2, 90),
    "U8": (22.0, 14.6, 180), "C23": (19.25, 14.0, 90), "C24": (24.75, 13.7, 90),
    "D7": (27.3, 14.5, 0), "R19": (30.3, 14.5, 90), "R20": (31.5, 14.5, 90),
    "U6": (35.3, 15.6, 270),
    # --- GEA2 bus (all DNP) ---
    "U10": (34.9, 8.4, 0), "U9": (40.6, 8.5, 0), "C27": (37.75, 8.4, 90),
    "Q1": (40.6, 12.35, 0), "D8": (40.6, 16.15, 0),
    "R21": (33.55, 10.95, 0), "R22": (35.5, 10.95, 0), "C25": (37.45, 10.95, 0),
    "R23": (33.55, 12.0, 0), "R24": (35.5, 12.0, 0), "C26": (37.45, 12.0, 0),
}
# Parts on the bottom side (test pads only; no assembled parts).
BOTTOM = {"TP1", "TP2", "TP3", "TP4"}

# Mounting holes (ME request, docs/ee-me-interface.md section 10): M3 screws.
HOLES = [(41.6, 2.6), (2.6, 17.5), (19.5, 31.4)]
HOLE_D = 3.3                   # NPTH
HOLE_CU_KO = 7.0               # no signal copper, outer layers (GND pour OK)
HOLE_PART_KO = 7.5             # no top-side parts
# JLC Economic PCBA tooling holes: 1.152 mm NPTH, mask expansion 0.148 mm.
TOOLING = [(1.6, 1.7), (14.8, 32.9)]
TOOL_D = 1.152
TOOL_MASK = 0.148
TOOL_KO = TOOL_D + 2 * 0.5     # no copper on any layer within 0.5 mm

SHOW_REF = ()                  # refs on F.Fab only; silk carries labels
LABELS = []                    # (text, x, y, size) on F.SilkS

POWER_NETS = {"VIN_APP": 0.5, "VBUS": 0.5, "VSYS": 0.5, "+3V3": 0.4,
              "5V_BUS": 0.4, "RJ_P1": 0.5, "RJ_P3": 0.5, "GND": 0.4,
              "SW": 0.5}

# In2.Cu power regions: net -> polygon (board mm). +3V3 fills the rest
# (module, switches, left column). A via of another net in a region just
# gets an antipad; the router taps each pad to its own net's region.
IN2_REGIONS = {
    # USB 5 V: J2, ESD U5, VBUS caps, mux VBUS input
    "VBUS": [(0.3, 22.7), (11.6, 22.7), (11.6, 33.7), (0.3, 33.7)],
    # mux output: buck input (U2, C6, C7), LDO input (U3, C12), C5
    "VSYS": [(8.3, 13.9), (19.3, 13.9), (19.3, 33.7), (11.6, 33.7),
             (11.6, 22.7), (8.3, 22.7)],
    # appliance input after the diodes: D1-D3, C1, C2
    "VIN_APP": [(19.3, 20.7), (27.0, 20.7), (27.0, 33.7), (19.3, 33.7)],
    # bus 5 V: LDO output, GEA3/GEA2 5 V side, ESD U6, under J1
    "5V_BUS": [(23.0, 7.8), (43.7, 7.8), (43.7, 33.7), (27.0, 33.7),
               (27.0, 20.7), (19.3, 20.7), (19.3, 16.9), (23.0, 16.9)],
}

# JLC04161H-7628 (JLC standard 4-layer, 1.6 mm).
STACKUP = """\t\t(stackup
\t\t\t(layer "F.SilkS" (type "Top Silk Screen"))
\t\t\t(layer "F.Paste" (type "Top Solder Paste"))
\t\t\t(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))
\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 1" (type "prepreg") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.02))
\t\t\t(layer "In1.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 2" (type "core") (thickness 1.065) (material "FR4") (epsilon_r 4.6) (loss_tangent 0.02))
\t\t\t(layer "In2.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 3" (type "prepreg") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.02))
\t\t\t(layer "B.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))
\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))
\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen"))
\t\t\t(copper_finish "HAL lead-free")
\t\t\t(dielectric_constraints no)
\t\t)
"""


def mm(v):
    return pcbnew.FromMM(v)


def pt(x, y):
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


def netlist():
    tmp = os.path.join(tempfile.gettempdir(), "geospring_pcb.net")
    subprocess.run([KCLI, "sch", "export", "netlist", "-o", tmp,
                    os.path.join(KDIR, "geospring_adapter.kicad_sch")],
                   check=True, capture_output=True)
    tree = parse(open(tmp, encoding="utf-8").read())
    comps = {}
    for c in find(find1(tree, "components"), "comp"):
        ref = find1(c, "ref")[1]
        sp = find1(c, "sheetpath")
        props = {find1(p, "name")[1]: (find1(p, "value") or [None, ""])[1]
                 for p in find(c, "property")}
        comps[ref] = dict(
            value=find1(c, "value")[1], fp=find1(c, "footprint")[1],
            path=find1(sp, "tstamps")[1] + find1(c, "tstamps")[1],
            sheetname=props.get("Sheetname", ""), sheetfile=props.get("Sheetfile", ""),
            lcsc=props.get("LCSC", ""),
            desc=next((f[2] if len(f) > 2 else "" for f in find(find1(c, "fields"), "field")
                       if find1(f, "name")[1] == "Description"), ""))
    pins = {}
    for n in find(find1(tree, "nets"), "net"):
        name = find1(n, "name")[1]
        for node in find(n, "node"):
            pins[(find1(node, "ref")[1], find1(node, "pin")[1])] = name
    return comps, pins


def load_fp(fpid):
    lib, name = fpid.split(":")
    path = LOCAL.get(lib, f"{STD}/{lib}.pretty")
    fp = pcbnew.FootprintLoad(path, name)
    if fp is None:
        raise SystemExit(f"footprint not found: {fpid}")
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def outline(board):
    r = CORNER
    segs = [((r, 0), (W - r, 0)), ((W, r), (W, H - r)),
            ((W - r, H), (r, H)), ((0, H - r), (0, r))]
    for a, b in segs:
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pt(*a))
        s.SetEnd(pt(*b))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.05))
        board.Add(s)
    k = r * (1 - 0.70710678)
    for s, m, e in (((0, r), (k, k), (r, 0)), ((W - r, 0), (W - k, k), (W, r)),
                    ((W, H - r), (W - k, H - k), (W - r, H)),
                    ((r, H), (k, H - k), (0, H - r))):
        a = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_ARC)
        a.SetArcGeometry(pt(*s), pt(*m), pt(*e))
        a.SetLayer(pcbnew.Edge_Cuts)
        a.SetWidth(mm(0.05))
        board.Add(a)


def circle_pts(x, y, d, n=32):
    r = d / 2
    return [(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n))
            for i in range(n)]


def zone(board, layer, net, pts, prio=0, name=None):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net)
    z.SetLocalClearance(mm(0.2))
    z.SetMinThickness(mm(0.2))
    z.SetThermalReliefGap(mm(0.25))
    z.SetThermalReliefSpokeWidth(mm(0.3))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)  # SMD pads solid
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetZoneName(name or f"{net.GetNetname()}_{board.GetLayerName(layer)}")
    ol = z.Outline()
    ol.NewOutline()
    for x, y in pts:
        ol.Append(mm(OX + x), mm(OY + y))
    z.SetAssignedPriority(prio)
    board.Add(z)
    return z


def keepout(board, layers, pts, name, tracks=True, vias=True, pours=False, parts=False):
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    ls = pcbnew.LSET()
    for layer in layers:
        ls.AddLayer(layer)
    z.SetLayerSet(ls)
    z.SetDoNotAllowTracks(tracks)
    z.SetDoNotAllowVias(vias)
    z.SetDoNotAllowZoneFills(pours)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(parts)
    z.SetZoneName(name)
    ol = z.Outline()
    ol.NewOutline()
    for x, y in pts:
        ol.Append(mm(OX + x), mm(OY + y))
    board.Add(z)


def text(board, s, x, y, size, layer=pcbnew.F_SilkS):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetPosition(pt(x, y))
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(0.15 if size >= 0.8 else 0.12))
    board.Add(t)


def tooling_hole(board, i, x, y):
    """JLC tooling hole: NPTH footprint, board-only (not in schematic/BOM/CPL)."""
    fp = pcbnew.FOOTPRINT(board)
    fp.SetReference(f"TH{i}")
    fp.SetValue("JLC_tooling_1.152")
    fp.SetFPID(pcbnew.LIB_ID("geospring", "JLC_ToolingHole_1.152mm"))
    pad = pcbnew.PAD(fp)
    pad.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
    pad.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
    pad.SetSize(pcbnew.VECTOR2I(mm(TOOL_D), mm(TOOL_D)))
    pad.SetDrillSize(pcbnew.VECTOR2I(mm(TOOL_D), mm(TOOL_D)))
    pad.SetLayerSet(pad.UnplatedHoleMask())
    pad.SetLocalSolderMaskMargin(mm(TOOL_MASK))
    fp.Add(pad)
    board.Add(fp)
    fp.SetPosition(pt(x, y))
    fp.SetBoardOnly(True)
    fp.SetExcludedFromBOM(True)
    fp.SetExcludedFromPosFiles(True)
    fp.Reference().SetVisible(False)
    fp.Reference().SetLayer(pcbnew.F_Fab)
    fp.Value().SetVisible(False)
    fp.Value().SetLayer(pcbnew.F_Fab)
    keepout(board, [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu],
            circle_pts(x, y, TOOL_KO, 16), f"KO_TH{i}", pours=True)


def write_project():
    """Net classes and DRC floor in the .kicad_pro (JLC 4-layer capability)."""
    pro = os.path.join(KDIR, "geospring_adapter.kicad_pro")
    d = json.load(open(pro, encoding="utf-8"))
    cls = [dict(name="Default", clearance=0.15, track_width=0.2, via_diameter=0.6,
                via_drill=0.3, microvia_diameter=0.3, microvia_drill=0.1,
                diff_pair_width=0.2, diff_pair_gap=0.25, wire_width=6, bus_width=12,
                line_style=0, pcb_color="rgba(0, 0, 0, 0.000)",
                schematic_color="rgba(0, 0, 0, 0.000)", priority=2147483647)]
    widths = sorted(set(POWER_NETS.values()))
    pats = []
    for w in widths:
        name = f"Power_{int(w * 100):03d}"
        cls.append(dict(cls[0], name=name, track_width=w, clearance=0.2,
                        via_diameter=0.6, via_drill=0.3, priority=len(cls)))
        pats += [dict(netclass=name, pattern=f"*{n}" if n != "GND" else "GND")
                 for n, ww in POWER_NETS.items() if ww == w]
    d["net_settings"] = dict(classes=cls, meta=dict(version=4),
                             netclass_assignments=None, netclass_patterns=pats)
    d.setdefault("board", {})["design_settings"] = dict(
        rules=dict(min_clearance=0.15, min_track_width=0.15, min_via_diameter=0.5,
                   min_through_hole_diameter=0.3, min_via_annular_width=0.1,
                   min_hole_clearance=0.25, min_hole_to_hole=0.25,
                   min_copper_edge_clearance=0.3, min_silk_clearance=0.0,
                   min_text_height=0.6, min_text_thickness=0.1,
                   solder_mask_to_copper_clearance=0.0, allow_blind_buried_vias=False,
                   allow_microvias=False),
        defaults=dict(board_outline_line_width=0.05, copper_line_width=0.2,
                      copper_text_size_h=1.0, copper_text_size_v=1.0,
                      copper_text_thickness=0.15, silk_line_width=0.12,
                      silk_text_size_h=0.8, silk_text_size_v=0.8,
                      silk_text_thickness=0.15))
    d["meta"] = dict(filename="geospring_adapter.kicad_pro", version=3)
    json.dump(d, open(pro, "w", encoding="utf-8"), indent=2)


def patch_stackup(path):
    s = open(path, encoding="utf-8").read()
    s = re.sub(r"\t\t\(stackup\n.*?\n\t\t\)\n", "", s, flags=re.S)
    s = s.replace("\t(setup\n", "\t(setup\n" + STACKUP, 1)
    open(path, "w", encoding="utf-8").write(s)


# ---------------------------------------------------------------- check
EDGE_PARTS = {"J1", "J2"}          # flush with the front edge by design


def poly(fp):
    side = pcbnew.B_CrtYd if fp.GetLayer() == pcbnew.B_Cu else pcbnew.F_CrtYd
    c = fp.GetCourtyard(side)
    if c.OutlineCount() == 0:
        c = pcbnew.SHAPE_POLY_SET()
        c.NewOutline()
        bb = fp.GetBoundingBox(False)
        for x, y in ((bb.GetLeft(), bb.GetTop()), (bb.GetRight(), bb.GetTop()),
                     (bb.GetRight(), bb.GetBottom()), (bb.GetLeft(), bb.GetBottom())):
            c.Append(x, y)
    return c


def circle_poly(x, y, d):
    c = pcbnew.SHAPE_POLY_SET()
    c.NewOutline()
    for px, py in circle_pts(x, y, d, 48):
        c.Append(mm(OX + px), mm(OY + py))
    return c


def overlap(a, b):
    i = a.CloneDropTriangulation()
    i.BooleanIntersection(b)
    return i.Area() > mm(0.01) * mm(0.01)


def check(board):
    """Courtyard overlaps, hole keep-outs, board edge. Silk is not checked."""
    fps = [f for f in board.GetFootprints() if not f.GetReference().startswith(("H", "TH"))]
    bad = []
    for i, a in enumerate(fps):
        pa = poly(a)
        for b in fps[i + 1:]:
            if a.GetLayer() != b.GetLayer():
                continue
            if overlap(pa, poly(b)):
                bad.append(f"overlap {a.GetReference()} / {b.GetReference()}")
        if a.GetLayer() == pcbnew.F_Cu:
            for k, (x, y) in enumerate(HOLES, 1):
                if overlap(pa, circle_poly(x, y, HOLE_PART_KO)):
                    bad.append(f"{a.GetReference()} in hole keep-out H{k}")
            for k, (x, y) in enumerate(TOOLING, 1):
                if overlap(pa, circle_poly(x, y, TOOL_KO)):
                    bad.append(f"{a.GetReference()} in tooling keep-out TH{k}")
        if a.GetReference() not in EDGE_PARTS:
            bb = pa.BBox()
            if (bb.GetLeft() < mm(OX) or bb.GetTop() < mm(OY)
                    or bb.GetRight() > mm(OX + W) or bb.GetBottom() > mm(OY + H)):
                bad.append(f"{a.GetReference()} off board")
    print("placement check: " + ("OK" if not bad else f"{len(bad)} problems"))
    for b in bad:
        print("  " + b)
    return bad


def main():
    if "--check" in sys.argv:
        check(pcbnew.LoadBoard(OUT))
        return
    comps, pins = netlist()
    missing = set(comps) - set(PLACE)
    if missing:
        raise SystemExit(f"no placement for {sorted(missing)}")
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(4)
    ds = board.GetDesignSettings()
    ds.SetBoardThickness(mm(1.6))
    nets = {}
    for name in sorted(set(pins.values())):
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        nets[name.split("/")[-1]] = ni
    outline(board)
    for ref, c in sorted(comps.items()):
        part = BY_REF[ref]
        fp = load_fp(c["fp"])
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        fp.SetPath(pcbnew.KIID_PATH(c["path"]))
        fp.SetSheetname(c["sheetname"])
        fp.SetSheetfile(c["sheetfile"])
        if c["lcsc"]:
            fp.SetField("LCSC", c["lcsc"])
            fp.GetField("LCSC").SetVisible(False)
            fp.GetField("LCSC").SetLayer(pcbnew.F_Fab)
        x, y, rot = PLACE[ref]
        board.Add(fp)
        fp.SetPosition(pt(x, y))
        if ref in BOTTOM:
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(rot)
        fp.SetField("Description", c["desc"])
        fp.GetField("Description").SetVisible(False)
        if part.dnp:
            fp.SetDNP(True)
            fp.SetExcludedFromPosFiles(True)
        if not part.in_bom:
            fp.SetExcludedFromBOM(True)
            fp.SetExcludedFromPosFiles(True)
        rf = fp.Reference()
        rf.SetTextSize(pcbnew.VECTOR2I(mm(0.6), mm(0.6)))
        rf.SetTextThickness(mm(0.1))
        if not ref.startswith(SHOW_REF):
            rf.SetLayer(pcbnew.B_Fab if ref in BOTTOM else pcbnew.F_Fab)
        fp.Value().SetVisible(False)
        for pad in fp.Pads():
            n = pad.GetNumber()
            if n and (ref, n) in pins:
                pad.SetNet(nets[pins[(ref, n)].split("/")[-1]])
    all_cu = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
    for i, (x, y) in enumerate(HOLES, 1):
        h = load_fp("MountingHole:MountingHole_3.2mm_M3")
        h.SetReference(f"H{i}")
        h.SetValue("M3")
        for p in h.Pads():
            p.SetDrillSize(pcbnew.VECTOR2I(mm(HOLE_D), mm(HOLE_D)))
            p.SetSize(pcbnew.VECTOR2I(mm(HOLE_D), mm(HOLE_D)))
        board.Add(h)
        h.SetPosition(pt(x, y))
        h.SetExcludedFromBOM(True)
        h.SetExcludedFromPosFiles(True)
        h.SetBoardOnly(True)
        h.Reference().SetVisible(False)
        h.Value().SetVisible(False)
        # no signal copper inside the screw-head / boss area; GND pour allowed
        keepout(board, all_cu, circle_pts(x, y, HOLE_CU_KO), f"KO_H{i}_cu")
        keepout(board, [pcbnew.In2_Cu], circle_pts(x, y, HOLE_CU_KO), f"KO_H{i}_in2",
                pours=True)
        keepout(board, [pcbnew.F_Cu], circle_pts(x, y, HOLE_PART_KO), f"KO_H{i}_parts",
                tracks=False, vias=False, parts=True)
    for i, (x, y) in enumerate(TOOLING, 1):
        tooling_hole(board, i, x, y)
    for s, x, y, sz in LABELS:
        text(board, s, x, y, sz)
    m = 0.3
    rect = [(m, m), (W - m, m), (W - m, H - m), (m, H - m)]
    gnd = nets["GND"]
    zone(board, pcbnew.F_Cu, gnd, rect)
    zone(board, pcbnew.In1_Cu, gnd, rect)
    zone(board, pcbnew.B_Cu, gnd, rect)
    zone(board, pcbnew.In2_Cu, nets["+3V3"], rect, prio=0)
    for k, (net, pts) in enumerate(IN2_REGIONS.items(), 1):
        zone(board, pcbnew.In2_Cu, nets[net], pts, prio=k)
    board.Save(OUT)
    patch_stackup(OUT)
    write_project()
    print(f"wrote {OUT}: {len(comps)} parts, {len(nets)} nets")
    check(pcbnew.LoadBoard(OUT))


if __name__ == "__main__":
    main()
