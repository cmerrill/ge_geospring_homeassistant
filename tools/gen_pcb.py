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
LOCAL = {"JLC-MCP": os.path.join(KDIR, "libraries", "footprints", "JLC-MCP.pretty"),
         "geospring": os.path.join(KDIR, "libraries", "footprints", "geospring.pretty")}
OUT = os.path.join(KDIR, "geospring_adapter.kicad_pcb")

OX, OY = 100.0, 100.0          # board origin on the KiCad page
W, H = 44.0, 34.0              # board size (docs/ee-me-interface.md)
CORNER = 1.5                   # outline corner radius

# ref: (x, y, rot). Blocks are described in docs/pcb-plan.md.
PLACE = {
    # --- connectors, front edge (y = H); cables exit the same way ---
    "J2": (6.2, H - 3.6, 0),        # USB-C, receptacle face flush with the edge
    "J1": (35.5, H - 8.64, 0),      # RJ45, mouth flush with the edge (model face at +8.64)
    # --- ESP32 module, top-left; W.FL on its top-left corner ---
    "U4": (11.2, 7.6, 0),
    # module 3V3 decoupling, LEDs: left column next to the module pins
    "C15": (1.25, 4.6, 90), "C17": (2.8, 5.2, 90),
    "R16": (2.85, 7.25, 90), "R15": (1.3, 8.1, 0),
    "D4": (1.8, 9.5, 0), "D5": (1.8, 11.9, 0),
    "R12": (13.6, 14.3, 0),
    # --- UI: RESET and BOOT right of the module, EN RC under RESET ---
    "SW1": (22.75, 3.4, 0), "SW2": (30.45, 3.4, 0),
    "R11": (21.0, 7.0, 0), "C18": (23.2, 7.0, 0),
    "C16": (36.05, 1.55, 0), "C11": (36.05, 4.2, 0),
    "TP1": (8.0, 4.0, 0), "TP2": (10.6, 4.0, 0), "TP3": (8.0, 6.6, 0), "TP4": (10.6, 6.6, 0),
    # --- 3V3 buck, TPS62933 layout (SLUSEA4D 12.1): Cin C7 across VIN/GND,
    #     BST cap at BST/SW, SW -> L1 short, FB/SS parts away from SW ---
    "U2": (9.4, 16.6, 270), "C7": (9.9, 18.45, 0), "C6": (9.3, 20.0, 0),
    "C8": (10.4, 14.5, 0), "C9": (8.3, 14.5, 0),
    "R10": (6.9, 15.9, 90), "R9": (6.9, 18.0, 90),
    "L1": (13.0, 16.6, 0), "C10": (15.75, 16.0, 90),
    # --- USB-C support, above J2 (ESD U5 between J2 and the module) ---
    "U5": (6.2, 24.75, 0), "R13": (3.3, 24.8, 90), "C19": (1.25, 25.0, 90),
    "R14": (8.85, 24.8, 90), "C20": (9.95, 24.8, 90),
    # --- power mux U1 with its resistor array below ---
    # rot 90: VBUS pin faces the USB side, VIN_APP the diodes, VSYS pins
    # face C6 and U3; PWR_SRC/ILM/MUX_SS face down onto R8/R7/C4
    "U1": (13.45, 20.6, 90),
    "R8": (12.1, 23.7, 90), "R7": (13.45, 23.7, 270), "C4": (14.8, 23.7, 270),
    "C12": (12.1, 25.95, 90), "R2": (13.45, 25.95, 90), "C3": (14.8, 25.95, 90),
    # PR1 / OV2 dividers and VIN_SENSE top resistor in a row right of the array
    "R5": (16.4, 26.2, 90), "R6": (17.6, 26.2, 90),
    "R3": (18.8, 26.2, 90), "R4": (20.0, 26.2, 90), "R1": (21.2, 26.2, 90),
    "C5": (13.5, 32.4, 0),
    # --- 5V_BUS LDO next to the bus parts ---
    "U3": (18.45, 21.1, 0), "C14": (21.0, 17.55, 0), "C13": (23.5, 18.5, 90),
    # --- appliance input: diodes toward J1, TVS and caps ---
    "D1": (23.2, 25.05, 270), "D2": (25.8, 25.05, 270), "D3": (25.6, 30.4, 270),
    "C1": (24.3, 21.3, 0), "C2": (26.55, 21.3, 90),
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
    "R23": (33.55, 12.0, 180), "R24": (35.5, 12.0, 0), "C26": (37.45, 12.0, 0),
}
# Parts on the bottom side (test pads only; no assembled parts).
BOTTOM = {"TP1", "TP2", "TP3", "TP4"}

# Mounting holes (ME request, docs/ee-me-interface.md section 10): M3 screws.
HOLES = [(41.6, 2.6), (2.6, 17.5), (19.5, 31.4)]
HOLE_D = 3.3                   # NPTH
HOLE_CU_KO = 7.0               # no signal copper, outer layers (GND pour OK)
HOLE_PART_KO = 7.5             # no top-side parts (= hole footprint courtyard)
# In2 around each M3 hole: GND only. The power regions stay out of the
# HOLE_IN2_GND circle, so a cracked hole wall or a deep thread-forming screw
# cannot short a power rail (the screws float; GND there is harmless).
HOLE_IN2_GND = 8.4             # In2 GND disc diameter (Ø7.0 via keep-out + ring)
HOLE_VIA_R = 3.85              # stitching vias on this radius tie the disc to GND
# JLC Economic PCBA tooling holes: 1.152 mm NPTH, mask expansion 0.148 mm.
TOOLING = [(1.6, 1.7), (31.0, 16.9)]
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
    # USB 5 V: J2, ESD U5, VBUS caps
    "VBUS": [(0.3, 22.7), (5.2, 22.7), (5.2, 22.2), (7.2, 22.2), (7.2, 22.7), (11.6, 22.7), (11.6, 33.7), (0.3, 33.7)],
    # mux output: buck input (U2, C6, C7), LDO input (U3, C12), C5.
    # Kept off the buck output (L1, C10) so those reach +3V3.
    "VSYS": [(8.3, 17.0), (11.3, 17.0), (11.3, 18.6), (18.3, 18.6), (18.3, 20.2),
             (21.9, 20.2), (21.9, 23.9), (15.5, 23.9), (15.5, 33.7), (11.6, 33.7),
             (11.6, 22.7), (8.3, 22.7)],
    # appliance input after the diodes: D1-D3, C1, C2, dividers
    "VIN_APP": [(21.9, 20.2), (27.0, 20.2), (27.0, 33.7), (15.5, 33.7),
                (15.5, 23.9), (21.9, 23.9)],
    # bus 5 V: LDO output, GEA3 5 V side, ESD U6, under J1
    "5V_BUS": [(23.0, 7.8), (32.2, 7.8), (32.2, 14.3), (43.7, 14.3), (43.7, 33.7),
               (27.0, 33.7), (27.0, 20.2), (18.3, 20.2), (18.3, 16.9), (23.0, 16.9)],
}
# +3V3 gets the rest of In2 (module, switches, left column, GEA2 corner).
# It is drawn as the explicit remainder, not as a background under the
# other regions, so the router's plane model matches the real fill.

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


def zone(board, layer, net, pts, prio=0, name=None, solid=False):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net)
    z.SetLocalClearance(mm(0.2))
    z.SetMinThickness(mm(0.2))
    z.SetThermalReliefGap(mm(0.25))
    z.SetThermalReliefSpokeWidth(mm(0.3))
    # SMD pads solid; THT pads thermal on the outer layers (hand soldering),
    # solid on the inner planes (J1 pins are too dense for thermal spokes)
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid
                       else pcbnew.ZONE_CONNECTION_THT_THERMAL)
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
    fp = load_fp("geospring:JLC_ToolingHole_1.152mm")
    fp.SetReference(f"TH{i}")
    board.Add(fp)
    fp.SetPosition(pt(x, y))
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
    # USB D+/D-: ~90 ohm edge-coupled microstrip on F.Cu over In1 GND
    cls.append(dict(cls[0], name="USB_90R", track_width=USB_W, diff_pair_width=USB_W,
                    diff_pair_gap=USB_GAP, priority=len(cls)))
    pats += [dict(netclass="USB_90R", pattern="USB_D[PN]")]
    d["net_settings"] = dict(classes=cls, meta=dict(version=4),
                             netclass_assignments=None, netclass_patterns=pats)
    d.setdefault("board", {})["design_settings"] = dict(
        rules=dict(min_clearance=0.15, min_track_width=0.15, min_via_diameter=0.5,
                   min_through_hole_diameter=0.3, min_via_annular_width=0.1,
                   min_hole_clearance=0.25, min_hole_to_hole=0.25,
                   min_copper_edge_clearance=0.3, min_silk_clearance=0.0,
                   min_text_height=0.5, min_text_thickness=0.1,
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


# Fixed, locked tracks routed before the autorouter. U1 (TPS2121) has 0.5 mm
# pitch with GND pins between signal pins; the router does not escape it
# reliably. Each entry: (ref, pad, bends [(x, y)], ref, pad), F.Cu, 0.2 mm.
PREROUTE = [
    ("U1", "9", [(12.7, 22.25), (12.1, 22.85)], "R8", "2"),     # PWR_SRC
    ("U1", "10", [(13.2, 22.35), (13.45, 22.6)], "R7", "1"),    # ILM
    ("U1", "11", [(13.7, 22.25), (14.55, 23.1)], "C4", "1"),    # MUX_SS
    # GEA2 (DNP) bus node: the resistor grid is too dense for the router
    ("R22", "1", [], "R24", "1"),                               # GEA2_BUS
    ("R23", "1", [], "R24", "1"),                               # GEA2_BUS
    # PR1 / OV2 divider middles (diagonal between the opposite pads)
    ("R3", "2", [], "R4", "1"),                                 # PR1
    ("R5", "2", [], "R6", "1"),                                 # OV2
]
# Free-form locked copper: (net of REF.PAD, layer, [points]) and vias
# (net of REF.PAD, x, y). U1 PR1 / OV2 leave the top pin row on F.Cu, drop
# to B.Cu right above U1 and run to the divider row; U1 pin 5 (GND, between
# them) gets its own via.
PREROUTE_XY = [
    (("U1", "6"), "F", [("pad",), (12.7, 18.95), (12.3, 18.55)]),            # PR1
    (("U1", "6"), "B", [(12.3, 18.55), (12.3, 17.2), (15.9, 17.2), (15.9, 24.2),
                        (18.8, 24.2), (18.8, 24.9)]),
    (("R3", "2"), "F", [(18.8, 24.9), ("pad",)]),
    (("U1", "4"), "F", [("pad",), (13.7, 19.0), (13.9, 18.8), (13.9, 18.55)]),  # OV2
    (("U1", "4"), "B", [(13.9, 18.55), (15.4, 18.55), (15.4, 24.9), (16.4, 24.9)]),
    (("R5", "2"), "F", [(16.4, 24.9), ("pad",)]),
    (("U1", "5"), "F", [("pad",), (13.2, 18.3), (13.15, 17.95)]),            # GND
]
# R9 (FB divider top) senses +3V3 on the main In2 +3V3 plane. Its pad sits
# right over the B.Cu USB pair, so the pre-route runs north on F.Cu, west of
# R9/R10, to (6.25, 14.45) above the In2 +3V3 plane, clear of the pair. The
# router adds the tap via there. (A pre-placed +3V3 via makes the router
# route all of +3V3 as traces instead of plane taps, so there is none.)
PREROUTE_XY.append((("R9", "1"), "F", [("pad",), (6.45, 18.51), (6.25, 18.31), (6.25, 14.45)]))
PREVIAS = [(("U1", "6"), 12.3, 18.55), (("R3", "2"), 18.8, 24.9),
           (("U1", "4"), 13.9, 18.55), (("R5", "2"), 16.4, 24.9),
           (("U1", "5"), 13.15, 17.95),
           # buck: GND via between U2 GND pin 4 and C7 GND (input loop to In1)
           (("U2", "4"), 10.85, 17.75),
           # bus ESD U6: GND pin 2 straight down to its own GND via
           (("U6", "2"), 35.3, 18.1)]
PREROUTE_XY.append((("U6", "2"), "F", [("pad",), (35.3, 18.1)]))


def preroute(board):
    for r1, p1, bends, r2, p2 in PREROUTE:
        a = board.FindFootprintByReference(r1).FindPadByNumber(p1)
        b = board.FindFootprintByReference(r2).FindPadByNumber(p2)
        assert a.GetNetCode() == b.GetNetCode(), (r1, p1, r2, p2)
        path = [a.GetPosition()] + [pt(x, y) for x, y in bends] + [b.GetPosition()]
        for s, e in zip(path, path[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(s)
            t.SetEnd(e)
            t.SetWidth(mm(0.2))
            t.SetLayer(pcbnew.F_Cu)
            t.SetNet(a.GetNet())
            t.SetLocked(True)
            board.Add(t)
    for (ref, num), layer, pts in PREROUTE_XY:
        p = board.FindFootprintByReference(ref).FindPadByNumber(num)
        path = [p.GetPosition() if q == ("pad",) else pt(*q) for q in pts]
        for s, e in zip(path, path[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(s)
            t.SetEnd(e)
            t.SetWidth(mm(0.2))
            t.SetLayer(pcbnew.F_Cu if layer == "F" else pcbnew.B_Cu)
            t.SetNet(p.GetNet())
            t.SetLocked(True)
            board.Add(t)
    for (ref, num), x, y in PREVIAS:
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pt(x, y))
        v.SetWidth(mm(0.6))
        v.SetDrill(mm(0.3))
        v.SetNet(board.FindFootprintByReference(ref).FindPadByNumber(num).GetNet())
        v.SetLocked(True)
        board.Add(v)


# ---------------------------------------------------------------- USB pair
# USB D+/D- as a ~90 ohm edge-coupled microstrip pair (docs/pcb-plan.md 5.1).
# J2 -> U5 (USBLC6, flow-through, pins 1/3 in, 6/4 out) -> U4 pins 17/18.
#  - J2 rows joined on F.Cu without vias: D+ A6-B6 runs on the edge side of
#    the pad row, D- A7-B7 on the inner side.
#  - U5 -> module: F.Cu fan to one via pair, coupled pair on B.Cu (free of
#    the buck and H2 keep-out), via pair back to F.Cu under pins 17/18.
#    Each via pair has two GND return vias beside it. In2 under the B.Cu
#    section is a GND strip (USB_STRIP_HALF each side of the centre line),
#    so the pair has GND on the adjacent plane on both layers.
USB_W, USB_GAP = 0.33, 0.20       # mm, 90.4 ohm diff on F.Cu/B.Cu (h 0.2104, er 4.4)
USB_NECK = 0.25                   # mm, near pads
USB_STRIP_HALF = 1.6              # mm, In2 GND strip half-width (pair edge + 1.17)
# B.Cu flanks of the coupled section: no tracks of any net from 0.55 to
# USB_FLANK mm off the centre line, and no vias from 0.55 to USB_FLANK_VIA,
# so the GND pour beside the pair stays whole (no slivers or pockets).
# GND stitching vias go just outside the via band (stitch_gnd.py).
USB_FLANK, USB_FLANK_VIA = 1.8, 1.3
USB_FLANK_CL = [(6.2, 21.3), (6.2, 20.6), (6.9, 19.9), (6.9, 18.5), (10.3, 15.1)]
# B.Cu centre line, south (U5) to north (module)
USB_CL = [(6.2, 21.7), (6.2, 20.6), (6.9, 19.9), (6.9, 18.5), (10.8, 14.6), (10.8, 14.3)]
USB_VIA_LO = {"USB_DN": (5.6, 22.0), "USB_DP": (6.8, 22.0)}
USB_VIA_HI = {"USB_DN": (10.4, 13.7), "USB_DP": (11.2, 13.7)}
USB_GND_VIAS = [(4.6, 22.0), (7.8, 22.0), (9.55, 13.7), (12.05, 13.7)]


def offset_line(cl, d):
    """Parallel offset of a polyline; d > 0 = left of the travel direction."""
    import math as _m
    out = []
    for i, (x, y) in enumerate(cl):
        segs = []
        if i > 0:
            segs.append((cl[i - 1], cl[i]))
        if i + 1 < len(cl):
            segs.append((cl[i], cl[i + 1]))
        nx = ny = 0.0
        for (x0, y0), (x1, y1) in segs:
            L = _m.hypot(x1 - x0, y1 - y0)
            # board y is down: left of travel = (dy, -dx) / L
            nx += (y1 - y0) / L
            ny += -(x1 - x0) / L
        n = _m.hypot(nx, ny)
        nx, ny = nx / n, ny / n
        k = 1.0
        if len(segs) == 2:
            (a0, a1), (b0, b1) = segs
            ux, uy = a1[0] - a0[0], a1[1] - a0[1]
            vx, vy = b1[0] - b0[0], b1[1] - b0[1]
            cos = (ux * vx + uy * vy) / (_m.hypot(ux, uy) * _m.hypot(vx, vy))
            k = 1.0 / _m.cos(_m.acos(max(-1, min(1, cos))) / 2)
        out.append((x + nx * d * k, y + ny * d * k))
    return out


def usb_pair(board):
    """Lay the USB pair as locked copper. Returns the B.Cu centre line."""
    def pad(ref, num):
        return board.FindFootprintByReference(ref).FindPadByNumber(num)

    def xy(p):
        q = p.GetPosition()
        return (pcbnew.ToMM(q.x) - OX, pcbnew.ToMM(q.y) - OY)

    def track(net, layer, w, path):
        for a, b in zip(path, path[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pt(*a))
            t.SetEnd(pt(*b))
            t.SetWidth(mm(w))
            t.SetLayer(layer)
            t.SetNet(net)
            t.SetLocked(True)
            board.Add(t)

    def via(net, x, y, d=0.6):
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pt(x, y))
        v.SetWidth(mm(d))
        v.SetDrill(mm(0.3))
        v.SetNet(net)
        v.SetLocked(True)
        board.Add(v)

    dp, dn = pad("U5", "3").GetNet(), pad("U5", "1").GetNet()
    assert dp.GetNetname().endswith("USB_DP") and dn.GetNetname().endswith("USB_DN")
    F, B = pcbnew.F_Cu, pcbnew.B_Cu
    # J2 -> U5 pins 1 (D-) / 3 (D+)
    a6, b6, a7, b7 = (xy(pad("J2", n)) for n in ("A6", "B6", "A7", "B7"))
    u1, u3 = xy(pad("U5", "1")), xy(pad("U5", "3"))
    yin, yout = a7[1] - 0.95, a6[1] + 1.05           # inner / edge-side join rows
    track(dn, F, 0.2, [a7, (a7[0], yin), (b7[0], yin)])
    track(dn, F, 0.2, [b7, (b7[0], yin), (u1[0], yin + 0.2 - (b7[0] - u1[0])), u1])
    track(dp, F, 0.2, [a6, (a6[0], yout), (b6[0], yout), b6])
    track(dp, F, 0.2, [b6, (b6[0], b6[1] - 0.8), (u3[0], b6[1] - 0.8 - (u3[0] - b6[0])), u3])
    # U5 pins 6 (D-) / 4 (D+) -> low via pair (mirror-symmetric fans)
    u6, u4 = xy(pad("U5", "6")), xy(pad("U5", "4"))
    for net, p, key in ((dn, u6, "USB_DN"), (dp, u4, "USB_DP")):
        vx, vy = USB_VIA_LO[key]
        track(net, F, USB_NECK, [p, (p[0], p[1] - 0.5), (vx, p[1] - 0.5 - abs(vx - p[0])), (vx, vy)])
        via(net, vx, vy)
    # B.Cu coupled section: D- left of travel (west when going north)
    half = (USB_W + USB_GAP) / 2
    ln, lp = offset_line(USB_CL, half), offset_line(USB_CL, -half)
    for net, line, key in ((dn, ln, "USB_DN"), (dp, lp, "USB_DP")):
        track(net, B, USB_W, [USB_VIA_LO[key]] + line + [USB_VIA_HI[key]])
    # high via pair -> module pins 17 (D-) / 18 (D+)
    for net, num, key in ((dn, "17", "USB_DN"), (dp, "18", "USB_DP")):
        vx, vy = USB_VIA_HI[key]
        via(net, vx, vy)
        track(net, F, USB_NECK, [(vx, vy), xy(pad("U4", num))])
    gnd = pad("U5", "2").GetNet()
    for x, y in USB_GND_VIAS:
        via(gnd, x, y)
    # flow-through under U5: pin 1 -> 6 (D-), pin 3 -> 4 (D+)
    track(dn, F, USB_NECK, [u1, u6])
    track(dp, F, USB_NECK, [u3, u4])
    # U5 GND (pin 2): via under the body. VBUS (pin 5): via just above the
    # pin, between the low via pair (In2 VBUS region reaches up to it).
    vbus = pad("U5", "5").GetNet()
    track(gnd, F, 0.25, [xy(pad("U5", "2")), (6.2, 24.75)])
    via(gnd, 6.2, 24.75)
    u5 = xy(pad("U5", "5"))
    track(vbus, F, 0.3, [u5, (u5[0], 22.65)])
    via(vbus, u5[0], 22.65, d=0.5)
    return USB_CL


def buffer_poly(cl, d):
    """SHAPE_POLY_SET of a polyline buffered by d (flat ends, round joins)."""
    out = pcbnew.SHAPE_POLY_SET()
    for (x0, y0), (x1, y1) in zip(cl, cl[1:]):
        L = math.hypot(x1 - x0, y1 - y0)
        nx, ny = (y1 - y0) / L * d, -(x1 - x0) / L * d
        r = pcbnew.SHAPE_POLY_SET()
        r.NewOutline()
        for x, y in ((x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)):
            r.Append(mm(OX + x), mm(OY + y))
        out.BooleanAdd(r)
    for x, y in cl[1:-1]:
        out.BooleanAdd(circle_poly(x, y, 2 * d))
    out.Simplify()
    return out


def usb_flanks(board):
    """Keep-outs on both sides of the coupled USB section: B.Cu tracks out
    to USB_FLANK, vias (all layers) out to USB_FLANK_VIA."""
    for name, w, ls, tr, vi in (("flank", USB_FLANK, [pcbnew.B_Cu], True, False),
                                ("flank_via", USB_FLANK_VIA, [pcbnew.F_Cu, pcbnew.B_Cu], False, True)):
        flank_band(board, name, w, ls, tr, vi)


def flank_band(board, name, width, layers, tracks, vias):
    band = buffer_poly(USB_FLANK_CL, width)
    band.BooleanSubtract(buffer_poly(USB_FLANK_CL, 0.55))
    # cut everything past the two end caps (the round joins reach past them),
    # so the band splits into two sides and stays off the via pairs
    for i, j in ((0, 1), (-1, -2)):
        (x0, y0), (x1, y1) = USB_FLANK_CL[i], USB_FLANK_CL[j]
        L = math.hypot(x0 - x1, y0 - y1)
        ux, uy = (x0 - x1) / L, (y0 - y1) / L
        band.BooleanSubtract(buffer_poly([(x0, y0), (x0 + 5 * ux, y0 + 5 * uy)], 5))
    band.Simplify()
    for i in range(band.OutlineCount()):
        assert band.HoleCount(i) == 0
        o = band.Outline(i)
        pts = [(pcbnew.ToMM(o.CPoint(k).x) - OX, pcbnew.ToMM(o.CPoint(k).y) - OY)
               for k in range(o.PointCount())]
        keepout(board, layers, pts, f"KO_USB_{name}{i}", tracks=tracks, vias=vias)


def hole_gnd_vias(board, hx, hy, gnd, n=3):
    """Up to n GND vias on radius HOLE_VIA_R round a hole, clear of pads,
    other copper, tooling keep-outs and the board edge. Locked."""
    pads = []
    for p in board.GetPads():
        sp = pcbnew.SHAPE_POLY_SET()
        p.TransformShapeToPolygon(sp, pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu,
                                  mm(0.3 + 0.25), mm(0.01), pcbnew.ERROR_OUTSIDE)
        pads.append(sp)
    items = [(t.GetPosition(), t.GetWidth(pcbnew.F_Cu) / 2) for t in board.GetTracks()
             if t.GetClass() == "PCB_VIA"]
    segs = [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"]
    no_via = []
    for z in board.Zones():
        if z.GetIsRuleArea() and z.GetDoNotAllowVias():
            ko = z.Outline().CloneDropTriangulation()
            ko.Inflate(mm(0.35), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, mm(0.02))
            no_via.append(ko)
    got = []
    for k in range(48):
        a = 2 * math.pi * k / 48
        x, y = hx + HOLE_VIA_R * math.cos(a), hy + HOLE_VIA_R * math.sin(a)
        if not (0.9 <= x <= W - 0.9 and 0.9 <= y <= H - 0.9):
            continue
        if any(math.hypot(x - tx, y - ty) < TOOL_KO / 2 + 0.35 for tx, ty in TOOLING):
            continue
        q = pt(x, y)
        if any(ko.Contains(q) for ko in no_via):
            continue
        if any(sp.Contains(q) for sp in pads):
            continue
        if any((c - q).EuclideanNorm() < r + mm(0.3 + 0.4) for c, r in items):
            continue
        if any(s.HitTest(q, mm(0.3 + 0.25)) for s in segs):
            continue
        if any(abs(((a - b + math.pi) % (2 * math.pi)) - math.pi) < math.radians(70) for b in got):
            continue
        got.append(a)
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(q)
        v.SetWidth(mm(0.6))
        v.SetDrill(mm(0.3))
        v.SetNet(gnd)
        v.SetLocked(True)
        board.Add(v)
        items.append((q, mm(0.3)))
        if len(got) == n:
            break
    return len(got)


def strip_poly(cl, half):
    """Polygon (list of points) of a polyline buffered by +/-half (mitred)."""
    a, b = offset_line(cl, half), offset_line(cl, -half)
    return a + b[::-1]


# ---------------------------------------------------------------- check
EDGE_PARTS = {"J1", "J2"}          # flush with the front edge by design
PAD_EDGE = 0.5                     # mm, JLC PCBA pad-to-edge minimum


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
            # JLC PCBA: pads >= 0.5 mm from the board edge (J1/J2 excepted)
            for p in a.Pads():
                pb = p.GetBoundingBox()
                d = min(pb.GetLeft() - mm(OX), pb.GetTop() - mm(OY),
                        mm(OX + W) - pb.GetRight(), mm(OY + H) - pb.GetBottom())
                if d < mm(PAD_EDGE):
                    bad.append(f"{a.GetReference()}.{p.GetNumber()} pad {d / 1e6:.2f} mm from edge")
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
    preroute(board)
    usb_cl = usb_pair(board)
    all_cu = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
    for i, (x, y) in enumerate(HOLES, 1):
        h = load_fp("geospring:MountingHole_3.3mm_M3_NPTH")
        h.SetReference(f"H{i}")
        board.Add(h)
        h.SetPosition(pt(x, y))
        # no signal copper inside the screw-head / boss area; GND pour allowed
        keepout(board, all_cu, circle_pts(x, y, HOLE_CU_KO), f"KO_H{i}_cu")
    for i, (x, y) in enumerate(TOOLING, 1):
        tooling_hole(board, i, x, y)
    usb_flanks(board)
    for i, (x, y) in enumerate(HOLES, 1):
        k = hole_gnd_vias(board, x, y, nets["GND"])
        print(f"H{i}: {k} GND vias on the In2 GND disc")
    for s, x, y, sz in LABELS:
        text(board, s, x, y, sz)
    m = 0.3
    rect = [(m, m), (W - m, m), (W - m, H - m), (m, H - m)]
    gnd = nets["GND"]
    zone(board, pcbnew.F_Cu, gnd, rect)
    zone(board, pcbnew.In1_Cu, gnd, rect, solid=True)
    zone(board, pcbnew.B_Cu, gnd, rect)
    rest = pcbnew.SHAPE_POLY_SET()
    rest.NewOutline()
    for x, y in rect:
        rest.Append(mm(OX + x), mm(OY + y))
    for pts in IN2_REGIONS.values():
        r = pcbnew.SHAPE_POLY_SET()
        r.NewOutline()
        for x, y in pts:
            r.Append(mm(OX + x), mm(OY + y))
        rest.BooleanSubtract(r)
    for i in range(rest.OutlineCount()):
        o = rest.Outline(i)
        zone(board, pcbnew.In2_Cu, nets["+3V3"],
             [(pcbnew.ToMM(o.CPoint(k).x) - OX, pcbnew.ToMM(o.CPoint(k).y) - OY)
              for k in range(o.PointCount())], prio=0, name=f"+3V3_In2_{i}", solid=True)
    for k, (net, pts) in enumerate(IN2_REGIONS.items(), 1):
        zone(board, pcbnew.In2_Cu, nets[net], pts, prio=k, solid=True)
    # In2 GND discs round the M3 holes: above every power region
    for i, (x, y) in enumerate(HOLES, 1):
        zone(board, pcbnew.In2_Cu, gnd, circle_pts(x, y, HOLE_IN2_GND, 48),
             prio=len(IN2_REGIONS) + 3, name=f"GND_In2_H{i}", solid=True)
    # GND strip on In2 under the B.Cu USB section (highest priority)
    ext = [(usb_cl[0][0], usb_cl[0][1] + 0.3)] + usb_cl + [(usb_cl[-1][0], usb_cl[-1][1] - 0.9)]
    zone(board, pcbnew.In2_Cu, gnd, strip_poly(ext, USB_STRIP_HALF), prio=len(IN2_REGIONS) + 1,
         name="GND_In2_USB", solid=True)
    # patches that join the strip to the GND return vias at each via pair
    for i, (x0, y0, x1, y1) in enumerate(((4.1, 21.5, 8.3, 22.15), (9.0, 13.2, 12.6, 14.2))):
        zone(board, pcbnew.In2_Cu, gnd, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)],
             prio=len(IN2_REGIONS) + 2, name=f"GND_In2_USB_end{i}", solid=True)
    board.Save(OUT)
    patch_stackup(OUT)
    write_project()
    print(f"wrote {OUT}: {len(comps)} parts, {len(nets)} nets")
    check(pcbnew.LoadBoard(OUT))


if __name__ == "__main__":
    main()
