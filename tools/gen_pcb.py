"""Generate the rev A board (placement, nets, outline, holes, zones, rules).

    "C:/Program Files/KiCad/10.0/bin/python.exe" -I tools/gen_pcb.py

Reads the netlist that kicad-cli exports from the schematic, so footprint
paths, values and nets match the schematic (DRC schematic parity).
Writes hw/kicad/geospring_adapter.kicad_pcb (unrouted) and the net classes
in geospring_adapter.kicad_pro. Routing is a separate step (see docs/pcb.md).

Board coordinates below are mm from the top-left board corner, y down.
Rotation is KiCad's (degrees, counter-clockwise on screen).
"""
import json
import os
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
W, H = 56.0, 44.0              # board size
CORNER = 1.5                   # outline corner radius

# ref: (x, y, rot). Blocks follow docs/pcb.md.
PLACE = {
    # --- connectors, bottom edge (cables exit the same way) ---
    "J2": (11.0, 40.4, 0),      # USB-C, receptacle face flush with the edge
    "J1": (45.5, 34.99, 0),     # RJ45, mouth flush with the bottom edge
    # --- module, top centre; antenna connector on its top face ---
    "U4": (27.0, 9.5, 0),
    "C17": (18.3, 7.1, 90), "C15": (16.2, 9.2, 90), "C16": (16.2, 12.8, 90),
    "R11": (18.4, 12.3, 90), "C18": (18.4, 14.5, 90),
    "R12": (32.0, 17.2, 0),
    # --- UI: RESET, LEDs top-left; BOOT, test pads top-right ---
    "SW1": (8.8, 4.6, 0),
    "D4": (14.8, 2.4, 180), "R15": (17.9, 2.4, 0),
    "D5": (14.8, 4.8, 180), "R16": (17.9, 4.8, 0),
    "SW2": (47.0, 4.6, 0),
    "TP1": (36.6, 3.0, 0), "TP2": (39.2, 3.0, 0),
    "TP3": (36.6, 5.6, 0), "TP4": (39.2, 5.6, 0),
    # --- 3V3 buck, left column ---
    "U2": (8.2, 17.0, 0), "L1": (4.2, 13.4, 90),
    "C8": (4.8, 16.9, 90), "C9": (4.8, 19.3, 90),
    "R9": (8.0, 20.2, 0), "R10": (8.0, 21.4, 0),
    "C6": (11.9, 16.5, 90), "C7": (10.1, 16.5, 90),
    "C10": (3.0, 9.4, 0), "C11": (7.6, 9.4, 0),
    # --- 5V_BUS LDO, left column ---
    "U3": (5.2, 26.0, 0), "C12": (9.8, 23.6, 90),
    "C13": (12.2, 27.2, 90), "C14": (10.0, 27.4, 90),
    # --- USB-C support, above J2 ---
    "U5": (11.0, 32.2, 0), "R13": (7.4, 34.0, 90), "R14": (14.6, 34.0, 90),
    "C19": (3.8, 31.6, 90), "C20": (6.2, 30.6, 90),
    # --- appliance input + power mux, centre bottom ---
    "D1": (31.6, 41.4, 180), "D2": (31.6, 38.4, 180), "D3": (31.6, 35.4, 0),
    "C1": (25.8, 38.6, 0), "C2": (25.8, 41.0, 0),
    "R1": (21.4, 18.6, 0), "R2": (21.4, 19.9, 0), "C3": (21.4, 21.2, 0),
    "U1": (26.0, 28.0, 0),
    "R3": (29.6, 24.6, 0), "R4": (29.6, 25.9, 0),
    "R5": (29.6, 28.2, 0), "R6": (29.6, 29.5, 0),
    "R8": (22.4, 26.4, 0), "R7": (22.4, 27.7, 0), "C4": (22.4, 29.0, 0),
    "C5": (26.0, 32.4, 0),
    # --- GEA3 bus, right column ---
    "R17": (36.2, 11.0, 90), "U7": (39.6, 11.4, 180),
    "C21": (36.2, 13.6, 90), "C22": (42.8, 9.2, 0),
    "D6": (40.0, 15.4, 90), "R18": (43.4, 13.4, 90),
    "U8": (39.6, 20.0, 180), "C23": (36.2, 20.0, 90), "C24": (42.8, 17.8, 0),
    "D7": (40.0, 24.0, 90), "R19": (43.4, 22.0, 90), "R20": (43.4, 24.6, 90),
    "U6": (36.2, 25.8, 270),
    # --- GEA2 bus (all DNP), right column ---
    "R21": (46.4, 10.4, 90), "U9": (49.6, 10.4, 0), "C25": (53.2, 10.4, 90),
    "Q1": (49.6, 14.6, 0), "R22": (53.2, 14.6, 90),
    "D8": (49.6, 18.8, 0), "R23": (46.4, 18.8, 90), "C26": (53.2, 18.8, 90),
    "R24": (46.4, 23.2, 90), "U10": (49.6, 23.2, 0), "C27": (53.2, 23.2, 90),
}
HOLES = [(2.6, 2.6), (53.4, 2.6), (2.6, 41.4)]

# Refs go on F.Fab only; silk carries the functional labels below.
SHOW_REF = ()

# Block labels on silk: (text, x, y, size)
LABELS = [
    ("RESET", 8.8, 7.9, 0.8), ("BOOT", 47.0, 7.9, 0.8),
    ("STS/BUS", 14.8, 6.7, 0.6),
    ("GEA2 DNP", 49.6, 27.0, 0.8), ("GEA3", 40.0, 27.6, 0.8),
    ("GeoSpring GEA3 adapter rev A", 20.5, 23.5, 0.8),
    ("TX", 36.6, 1.2, 0.6), ("RX", 39.2, 1.2, 0.6),
    ("3V3", 36.6, 7.4, 0.6), ("GND", 39.2, 7.4, 0.6),
    ("USB 5V", 11.0, 29.3, 0.8),
]

POWER_NETS = {"VIN_APP": 0.5, "VBUS": 0.5, "VSYS": 0.5, "+3V3": 0.4,
              "5V_BUS": 0.4, "RJ_P1": 0.5, "RJ_P3": 0.5, "GND": 0.4,
              "SW": 0.5}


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


def short(net):
    return net.split("/")[-1]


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


def zone(board, layer, net):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net)
    z.SetLocalClearance(mm(0.25))
    z.SetMinThickness(mm(0.2))
    z.SetThermalReliefGap(mm(0.25))
    z.SetThermalReliefSpokeWidth(mm(0.3))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)  # SMD pads solid
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetZoneName(f"GND_{board.GetLayerName(layer)}")
    ol = z.Outline()
    ol.NewOutline()
    m = 0.3
    for x, y in ((m, m), (W - m, m), (W - m, H - m), (m, H - m)):
        ol.Append(mm(OX + x), mm(OY + y))
    z.SetAssignedPriority(0)
    board.Add(z)


def text(board, s, x, y, size, layer=pcbnew.F_SilkS):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetPosition(pt(x, y))
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(0.15 if size >= 0.8 else 0.12))
    board.Add(t)


def write_project():
    """Net classes and DRC floor in the .kicad_pro (JLC 2-layer capability)."""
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
                        via_diameter=0.7, via_drill=0.35, priority=len(cls)))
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


def main():
    comps, pins = netlist()
    missing = set(comps) - set(PLACE)
    if missing:
        raise SystemExit(f"no placement for {sorted(missing)}")
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(2)
    ds = board.GetDesignSettings()
    ds.SetBoardThickness(mm(1.6))
    nets = {}
    for name in sorted(set(pins.values())):
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        nets[name] = ni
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
        rf.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
        rf.SetTextThickness(mm(0.15))
        if not ref.startswith(SHOW_REF):
            rf.SetLayer(pcbnew.F_Fab)
        fp.Value().SetVisible(False)
        for pad in fp.Pads():
            n = pad.GetNumber()
            if n and (ref, n) in pins:
                pad.SetNet(nets[pins[(ref, n)]])
    for i, (x, y) in enumerate(HOLES, 1):
        h = load_fp("MountingHole:MountingHole_2.2mm_M2")
        h.SetReference(f"H{i}")
        h.SetValue("M2")
        h.SetPosition(pt(x, y))
        h.SetExcludedFromBOM(True)
        h.SetExcludedFromPosFiles(True)
        h.SetBoardOnly(True)
        h.Reference().SetVisible(False)
        h.Value().SetVisible(False)
        board.Add(h)
    for s, x, y, sz in LABELS:
        text(board, s, x, y, sz)
    gnd = nets["GND"]
    zone(board, pcbnew.B_Cu, gnd)
    zone(board, pcbnew.F_Cu, gnd)
    board.Save(OUT)
    write_project()
    print(f"wrote {OUT}: {len(comps)} parts, {len(nets)} nets")


if __name__ == "__main__":
    main()
