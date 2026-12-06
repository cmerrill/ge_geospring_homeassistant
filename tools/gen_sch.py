"""Generate the KiCad schematic for the GeoSpring HA adapter.

Every pin gets a short wire stub and a global label (or a GND/+3V3 power
symbol). Parts are laid out by group with a simple flow layout. The netlist
below is the source of truth. Run from the repo root:

    python tools/gen_sch.py
"""
import math
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(__file__))
from sexp import Sym, dump, find, find1, fmt_num, parse  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
KDIR = os.path.join(ROOT, "hw", "kicad")
STD = "C:/Program Files/KiCad/10.0/share/kicad/symbols"
PROJECT = "geospring_adapter"
VERSION = "20250114"
NS = uuid.UUID("6f1d2c1e-8a8e-4c55-9a3e-5b1f00c0ffee")

S = Sym
NC = "~"  # no-connect marker in pin maps


def uid(*parts):
    return str(uuid.uuid5(NS, "/".join(str(p) for p in parts)))


def n(v):
    return S(fmt_num(round(v, 4)))


# --------------------------------------------------------------------------
# Library access
# --------------------------------------------------------------------------
_libs = {}


def lib_file(lib):
    if lib.startswith("JLC-MCP"):
        return os.path.join(KDIR, "libraries", "symbols", lib + ".kicad_sym")
    return os.path.join(STD, lib + ".kicad_sym")


def get_symbol(lib_id):
    lib, name = lib_id.split(":")
    if lib not in _libs:
        _libs[lib] = parse(open(lib_file(lib), encoding="utf-8").read())
    for s in find(_libs[lib], "symbol"):
        if s[1] == name:
            if find1(s, "extends"):
                raise SystemExit(f"{lib_id} uses extends; not supported")
            return s
    raise SystemExit(f"symbol {lib_id} not found")


def sym_pins(sym):
    out = []
    for sub in find(sym, "symbol"):
        for p in find(sub, "pin"):
            at = find1(p, "at")
            out.append({
                "num": find1(p, "number")[1],
                "name": find1(p, "name")[1],
                "x": float(at[1]), "y": float(at[2]), "a": int(float(at[3])),
                "node": p,
            })
    return out


def sym_bbox(sym):
    xs, ys = [], []
    for sub in find(sym, "symbol"):
        for p in find(sub, "pin"):
            at = find1(p, "at")
            xs.append(float(at[1]))
            ys.append(float(at[2]))
        for r in find(sub, "rectangle"):
            for k in ("start", "end"):
                v = find1(r, k)
                xs.append(float(v[1]))
                ys.append(float(v[2]))
        for pl in find(sub, "polyline"):
            for xy in find(find1(pl, "pts"), "xy"):
                xs.append(float(xy[1]))
                ys.append(float(xy[2]))
    return min(xs), min(ys), max(xs), max(ys)


POWER_IN = {"GND", "VCC", "VCCA", "VCCB", "3V3", "VIN", "IN1", "IN2"}
POWER_OUT = {("HT7550-1_C347189", "VOUT")}


def fix_jlc_libs():
    """Fix EasyEDA symbols in the project libraries in place.

    Pin types become passive/power_in/power_out (EasyEDA exports them as
    unspecified), and solid body rectangles get a background fill.
    """
    for f in sorted(os.listdir(os.path.join(KDIR, "libraries", "symbols"))):
        if not f.endswith(".kicad_sym"):
            continue
        lib = f[:-len(".kicad_sym")]
        tree = parse(open(lib_file(lib), encoding="utf-8").read())
        for sym in find(tree, "symbol"):
            fix_symbol(sym, sym[1])
        with open(lib_file(lib), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(dump(tree) + "\n")
        _libs[lib] = tree


def embed(lib_id):
    """Copy of the library symbol for lib_symbols."""
    import copy
    sym = copy.deepcopy(get_symbol(lib_id))
    sym[1] = lib_id
    return sym


def fix_symbol(sym, name):
    if True:
        for sub in find(sym, "symbol"):
            for p in find(sub, "pin"):
                pname = find1(p, "name")[1]
                if (name, pname) in POWER_OUT:
                    p[1] = S("power_out")
                elif pname in POWER_IN and not (name == "DTA143XCA"):
                    p[1] = S("power_in")
                else:
                    p[1] = S("passive")
            # EasyEDA body rectangles use fill "outline" (solid). Use background.
            for r in find(sub, "rectangle"):
                fill = find1(r, "fill")
                if fill and find1(fill, "type")[1] == "outline":
                    find1(fill, "type")[1] = S("background")
    return sym


# --------------------------------------------------------------------------
# Footprints / LCSC
# --------------------------------------------------------------------------
R0402 = "Resistor_SMD:R_0402_1005Metric"
C0402 = "Capacitor_SMD:C_0402_1005Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
LED0603 = "LED_SMD:LED_0603_1608Metric"
TPFP = "TestPoint:TestPoint_Pad_D1.0mm"

RES = {"10k": "C25744", "100k": "C25741", "22k": "C25768", "1k": "C11702",
       "5.1k": "C25905", "100": "C25076", "120": "C25079", "47k": "C25792",
       "15k": "C25756", "4.7k": "C25900", "33k": "C25779", "2.2k": "C25879",
       "0": "C17168"}
CAP = {"100nF": ("C1525", C0402, "100nF 16V"),
       "100nF/50V": ("C307331", C0402, "100nF 50V"),
       "10uF": ("C15850", C0805, "10uF 25V"),
       "22uF": ("C45783", C0805, "22uF 25V"),
       "1uF": ("C52923", C0402, "1uF 25V"),
       "10nF": ("C15195", C0402, "10nF 50V"),
       "100pF": ("C1546", C0402, "100pF 50V")}


class Part:
    def __init__(self, ref, lib_id, value, pins, fp=None, lcsc="", dnp=False,
                 in_bom=True, desc=""):
        self.ref, self.lib_id, self.value, self.pins = ref, lib_id, value, pins
        self.fp, self.lcsc, self.dnp, self.in_bom, self.desc = fp, lcsc, dnp, in_bom, desc


def R(ref, val, a, b, dnp=False):
    return Part(ref, "Device:R", val + ("Ω" if val[-1].isdigit() else ""),
                {"1": a, "2": b}, R0402, RES[val], dnp)


def C(ref, val, a, b, dnp=False):
    lcsc, fp, txt = CAP[val]
    return Part(ref, "Device:C", txt, {"1": a, "2": b}, fp, lcsc, dnp)


def J(lib_id):
    return "JLC-MCP-" + lib_id


# --------------------------------------------------------------------------
# Netlist (source of truth)
# --------------------------------------------------------------------------
def esp32_pins():
    m = {"3": "3V3", "8": "EN", "12": "VIN_SENSE", "13": "PWR_SRC",
         "5": "LED_STATUS", "6": "LED_BUS", "9": NC, "10": NC, "15": NC,
         "16": NC, "17": "USB_DN", "18": "USB_DP", "19": NC, "20": NC,
         "22": "IO8", "23": "BOOT", "24": NC, "25": "GEA3_TX", "26": "GEA3_RX",
         "27": "GEA2_TX", "28": "GEA2_RX", "29": NC, "30": "U0RXD",
         "31": "U0TXD"}
    for p in (4, 7, 21, 32, 33, 34, 35):
        m[str(p)] = NC
    for p in [1, 2, 11, 14] + list(range(36, 62)):
        m[str(p)] = "GND"
    return m


SHEETS = [
    ("power", "Power", [
        ("Appliance input: OR-ing, reverse and surge protection", [
            Part("D1", J("Diodes:B5819W_C8598"), "B5819W", {"2": "RJ_P1", "1": "VIN_APP"},
                 "JLC-MCP:SOD-123_L2.7-W1.6-LS3.7-RD-1", "C8598"),
            Part("D2", J("Diodes:B5819W_C8598"), "B5819W", {"2": "RJ_P3", "1": "VIN_APP"},
                 "JLC-MCP:SOD-123_L2.7-W1.6-LS3.7-RD-1", "C8598"),
            Part("D3", J("Diodes:SMF15A_C123802"), "SMF15A", {"1": "VIN_APP", "2": "GND"},
                 "JLC-MCP:SOD-123F_L2.8-W1.8-LS3.7-RD", "C123802"),
            C("C1", "10uF", "VIN_APP", "GND"),
            C("C2", "100nF/50V", "VIN_APP", "GND"),
            R("R1", "100k", "VIN_APP", "VIN_SENSE"),
            R("R2", "22k", "VIN_SENSE", "GND"),
            C("C3", "100nF", "VIN_SENSE", "GND"),
        ]),
        ("Power mux: USB (IN1) has priority over appliance (IN2)", [
            Part("U1", J("Misc:TPS2121RUXR"), "TPS2121RUXR",
                 {"7": "VBUS", "2": "VIN_APP", "1": "VSYS", "8": "VSYS",
                  "3": "GND", "5": "GND", "6": "PR1", "4": "OV2",
                  "9": "PWR_SRC", "10": "ILM", "11": "MUX_SS", "12": "GND"},
                 "JLC-MCP:VQFN-HR-12_L2.5-W2.0-P0.50-BL", "C485916"),
            R("R3", "47k", "VBUS", "PR1"),
            R("R4", "15k", "PR1", "GND"),
            R("R5", "33k", "VIN_APP", "OV2"),
            R("R6", "2.2k", "OV2", "GND"),
            R("R7", "100k", "ILM", "GND"),
            C("C4", "100nF", "MUX_SS", "GND"),
            R("R8", "10k", "3V3", "PWR_SRC"),
            C("C5", "10uF", "VSYS", "GND"),
        ]),
        ("3V3 buck: TPS62933, 1.2 MHz, 2.2 uH", [
            Part("U2", J("Power:TPS62933DRLR"), "TPS62933DRLR",
                 {"3": "VSYS", "2": NC, "1": "GND", "4": "GND", "5": "SW",
                  "6": "BST", "7": "BUCK_SS", "8": "FB"},
                 "JLC-MCP:SOT-583-8_L2.1-W1.2-P0.50-LS1.6-BR", "C3200405"),
            C("C6", "10uF", "VSYS", "GND"),
            C("C7", "100nF/50V", "VSYS", "GND"),
            C("C8", "100nF", "BST", "SW"),
            Part("L1", J("Inductors:FTC252012S2R2MBCA"), "2.2uH", {"1": "SW", "2": "3V3"},
                 "JLC-MCP:IND-SMD_L2.5-W2.0_MHCHL2520", "C5832372"),
            R("R9", "47k", "3V3", "FB"),
            R("R10", "15k", "FB", "GND"),
            C("C9", "10nF", "BUCK_SS", "GND"),
            C("C10", "22uF", "3V3", "GND"),
            C("C11", "22uF", "3V3", "GND"),
        ]),
        ("5V_BUS LDO: HT7550", [
            Part("U3", J("Power:HT7550-1_C347189"), "HT7550-1",
                 {"2": "VSYS", "3": "5V_BUS", "1": "GND"},
                 "JLC-MCP:SOT-89_L4.5-W2.5-P1.50-LS4.2-BR", "C347189"),
            C("C12", "1uF", "VSYS", "GND"),
            C("C13", "10uF", "5V_BUS", "GND"),
            C("C14", "100nF", "5V_BUS", "GND"),
        ]),
    ]),
    ("mcu", "MCU", [
        ("ESP32-C6-MINI-1U (U.FL antenna on ME BOM)", [
            Part("U4", J("MCUs:ESP32-C6-MINI-1U-H4"), "ESP32-C6-MINI-1U-H4", esp32_pins(),
                 "JLC-MCP:WIFIM-SMD_61P-L13.2-W12.5-P0.80", "C20627095"),
        ]),
        ("3V3 decoupling, EN RC, GPIO8 strap", [
            C("C15", "22uF", "3V3", "GND"),
            C("C16", "10uF", "3V3", "GND"),
            C("C17", "100nF", "3V3", "GND"),
            R("R11", "10k", "3V3", "EN"),
            C("C18", "1uF", "EN", "GND"),
            R("R12", "10k", "3V3", "IO8"),
        ]),
    ]),
    ("usb_ui", "USB and UI", [
        ("USB-C (sink, 5.1k CC) and ESD", [
            Part("J2", J("Connectors:TYPE-C-31-M-12"), "TYPE-C-31-M-12",
                 {"A4B9": "VBUS", "B4A9": "VBUS", "A5": "CC1", "B5": "CC2",
                  "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DN", "B7": "USB_DN",
                  "A8": NC, "B8": NC, "A1B12": "GND", "B1A12": "GND",
                  "1": "GND", "2": "GND", "3": "GND", "4": "GND"},
                 "JLC-MCP:USB-C_SMD-TYPE-C-31-M-12_1", "C165948"),
            R("R13", "5.1k", "CC1", "GND"),
            R("R14", "5.1k", "CC2", "GND"),
            Part("U5", J("Diodes:USBLC6-2SC6_C2687116"), "USBLC6-2SC6",
                 {"1": "USB_DN", "6": "USB_DN", "3": "USB_DP", "4": "USB_DP",
                  "5": "VBUS", "2": "GND"},
                 "JLC-MCP:SOT-23-6_L2.9-W1.6-P0.95-LS2.8-BL", "C2687116"),
            C("C19", "10uF", "VBUS", "GND"),
            C("C20", "100nF", "VBUS", "GND"),
        ]),
        ("LEDs, BOOT and RESET buttons", [
            R("R15", "1k", "LED_STATUS", "LED_R_A"),
            Part("D4", "Device:LED", "Red", {"2": "LED_R_A", "1": "GND"}, LED0603, "C2286"),
            R("R16", "1k", "LED_BUS", "LED_G_A"),
            Part("D5", "Device:LED", "Green", {"2": "LED_G_A", "1": "GND"}, LED0603, "C12624"),
            Part("SW1", J("ICs:TS-1187A-B-A-B"), "RESET",
                 {"1": "EN", "2": "EN", "3": "GND", "4": "GND"},
                 "JLC-MCP:SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5", "C318884"),
            Part("SW2", J("ICs:TS-1187A-B-A-B"), "BOOT",
                 {"1": "BOOT", "2": "BOOT", "3": "GND", "4": "GND"},
                 "JLC-MCP:SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5", "C318884"),
        ]),
        ("Test pads (not on BOM)", [
            Part("TP1", "Connector:TestPoint", "U0TXD", {"1": "U0TXD"}, TPFP, in_bom=False),
            Part("TP2", "Connector:TestPoint", "U0RXD", {"1": "U0RXD"}, TPFP, in_bom=False),
            Part("TP3", "Connector:TestPoint", "3V3", {"1": "3V3"}, TPFP, in_bom=False),
            Part("TP4", "Connector:TestPoint", "GND", {"1": "GND"}, TPFP, in_bom=False),
        ]),
    ]),
    ("bus", "Appliance bus", [
        ("RJ45 to heater and bus ESD", [
            Part("J1", J("Connectors:R-RJ45R08P-A004"), "RJ45",
                 {"1": "RJ_P1", "2": NC, "3": "RJ_P3", "4": "GEA3_RX_J",
                  "5": "GEA3_TX_J", "6": NC, "7": "GEA2_J", "8": "GND"},
                 "JLC-MCP:RJ45-TH_R-RJ45R08P-A004", "C385834"),
            Part("U6", "Power_Protection:SRV05-4", "SRV05-4",
                 {"1": "GEA3_RX_J", "3": "GEA3_TX_J", "4": "GEA2_J", "6": NC,
                  "5": "5V_BUS", "2": "GND"},
                 "Package_TO_SOT_SMD:SOT-23-6", "C85364"),
        ]),
        ("GEA3 TX: GPIO19 -> 5 V -> pin 5", [
            R("R17", "10k", "3V3", "GEA3_TX"),
            Part("U7", J("Interface:SN74LVC1T45DBVR"), "SN74LVC1T45",
                 {"1": "3V3", "3": "GEA3_TX", "5": "3V3", "6": "5V_BUS",
                  "4": "GEA3_TX_5V", "2": "GND"},
                 "JLC-MCP:SOT-23-6_L2.9-W1.6-P0.95-LS2.8-BR", "C7843"),
            C("C21", "100nF", "3V3", "GND"),
            C("C22", "100nF", "5V_BUS", "GND"),
            Part("D6", J("Diodes:BAV99_215"), "BAV99",
                 {"3": "GEA3_TX_5V", "1": "GND", "2": "5V_BUS"},
                 "JLC-MCP:SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR", "C2500"),
            R("R18", "100", "GEA3_TX_5V", "GEA3_TX_J"),
        ]),
        ("GEA3 RX: pin 4 -> 3.3 V -> GPIO20", [
            R("R19", "100", "GEA3_RX_J", "GEA3_RX_5V"),
            R("R20", "10k", "5V_BUS", "GEA3_RX_5V"),
            Part("D7", J("Diodes:BAV99_215"), "BAV99",
                 {"3": "GEA3_RX_5V", "1": "GND", "2": "5V_BUS"},
                 "JLC-MCP:SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR", "C2500"),
            Part("U8", J("Interface:SN74LVC1T45DBVR"), "SN74LVC1T45",
                 {"1": "3V3", "3": "GEA3_RX", "5": "GND", "6": "5V_BUS",
                  "4": "GEA3_RX_5V", "2": "GND"},
                 "JLC-MCP:SOT-23-6_L2.9-W1.6-P0.95-LS2.8-BR", "C7843"),
            C("C23", "100nF", "3V3", "GND"),
            C("C24", "100nF", "5V_BUS", "GND"),
        ]),
        ("GEA2 single-wire (pin 7): DNP in rev A", [
            R("R21", "10k", "3V3", "GEA2_TX", dnp=True),
            Part("U9", J("Interface:SN74LVC1G07DBVR"), "SN74LVC1G07",
                 {"2": "GEA2_TX", "4": "GEA2_DRV", "5": "3V3", "1": NC, "3": "GND"},
                 "JLC-MCP:SOT-23-5_L3.0-W1.7-P0.95-LS2.8-BR", "C7829", dnp=True),
            C("C25", "100nF", "3V3", "GND", dnp=True),
            Part("Q1", J("Transistors:DTA143XCA"), "DTA143X",
                 {"1": "GEA2_DRV", "2": "5V_BUS", "3": "GEA2_BUS"},
                 "JLC-MCP:SOT-23-3_L2.9-W1.6-P1.90-LS2.8-BR", "C2910198", dnp=True,
                 desc="PNP with bias resistors. Pin 2 is the emitter (to 5V_BUS)."),
            R("R22", "22k", "GEA2_BUS", "GND", dnp=True),
            Part("D8", J("Diodes:BAV99_215"), "BAV99",
                 {"3": "GEA2_BUS", "1": "GND", "2": "5V_BUS"},
                 "JLC-MCP:SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR", "C2500", dnp=True),
            R("R23", "120", "GEA2_BUS", "GEA2_J", dnp=True),
            C("C26", "100pF", "GEA2_J", "GND", dnp=True),
            R("R24", "47k", "GEA2_BUS", "GEA2_RX_IN", dnp=True),
            Part("U10", J("Misc:SN74LVC1G14DBVR"), "SN74LVC1G14",
                 {"2": "GEA2_RX_IN", "4": "GEA2_RX", "5": "3V3", "1": NC, "3": "GND"},
                 "JLC-MCP:SOT-23-5_L3.0-W1.7-P0.95-LS2.8-BR", "C7835", dnp=True),
            C("C27", "100nF", "3V3", "GND", dnp=True),
        ]),
    ]),
]

FLAGS = {"power": ["GND", "3V3", "VBUS", "VIN_APP", "VSYS"]}
POWER_SYMS = {"GND": "power:GND", "3V3": "power:+3V3"}


# --------------------------------------------------------------------------
# Drawing primitives
# --------------------------------------------------------------------------
def font(size=1.27):
    return [S("font"), [S("size"), n(size), n(size)]]


def prop(name, value, x, y, hide=False, rot=0, justify=None):
    eff = [S("effects"), font()]
    if justify:
        eff.append([S("justify"), *[S(j) for j in justify]])
    if hide:
        eff.append([S("hide"), S("yes")])
    return [S("property"), name, value, [S("at"), n(x), n(y), n(rot)], eff]


def wire(x1, y1, x2, y2, key):
    return [S("wire"), [S("pts"), [S("xy"), n(x1), n(y1)], [S("xy"), n(x2), n(y2)]],
            [S("stroke"), [S("width"), n(0)], [S("type"), S("default")]],
            [S("uuid"), uid("w", key)]]


def glabel(name, x, y, d, key):
    rot, just = {"left": (180, "right"), "right": (0, "left"),
                 "up": (90, "left"), "down": (270, "right")}[d]
    return [S("global_label"), name, [S("shape"), S("passive")],
            [S("at"), n(x), n(y), n(rot)], [S("fields_autoplaced"), S("yes")],
            [S("effects"), font(), [S("justify"), S(just)]],
            [S("uuid"), uid("gl", key)],
            prop("Intersheetrefs", "${INTERSHEET_REFS}", x, y, hide=True)]


def text(t, x, y, size=2.0, key=None):
    return [S("text"), t, [S("exclude_from_sim"), S("no")],
            [S("at"), n(x), n(y), n(0)],
            [S("effects"), [S("font"), [S("size"), n(size), n(size)], [S("bold"), S("yes")]],
             [S("justify"), S("left"), S("bottom")]],
            [S("uuid"), uid("txt", key or t)]]


def place_symbol(lib_id, ref, value, x, y, pins, inst_path, fp="", lcsc="",
                 dnp=False, in_bom=True, desc="", ref_xy=None, val_xy=None,
                 hide_ref=False, hide_val=False, rot=0):
    rx, ry = ref_xy or (x, y - 5)
    vx, vy = val_xy or (x, y + 5)
    node = [S("symbol"), [S("lib_id"), lib_id], [S("at"), n(x), n(y), n(rot)],
            [S("unit"), 1], [S("exclude_from_sim"), S("no")],
            [S("in_bom"), S("yes" if in_bom else "no")], [S("on_board"), S("yes")],
            [S("dnp"), S("yes" if dnp else "no")],
            [S("uuid"), uid("sym", inst_path, ref)],
            prop("Reference", ref, rx, ry, hide=hide_ref),
            prop("Value", value, vx, vy, hide=hide_val),
            prop("Footprint", fp, x, y, hide=True),
            prop("Datasheet", "~", x, y, hide=True),
            prop("Description", desc, x, y, hide=True)]
    if lcsc:
        node.append(prop("LCSC", lcsc, x, y, hide=True))
    for num in pins:
        node.append([S("pin"), num, [S("uuid"), uid("pin", inst_path, ref, num)]])
    node.append([S("instances"), [S("project"), PROJECT,
                 [S("path"), inst_path, [S("reference"), ref], [S("unit"), 1]]]])
    return node


DIRS = {0: "left", 180: "right", 90: "down", 270: "up"}
VEC = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}
STUB = 2.54


def label_len(name):
    return 1.0 * len(name) + 3.5


class Sheet:
    def __init__(self, key, title, inst_path, page):
        self.key, self.title, self.inst_path, self.page = key, title, inst_path, page
        self.items = []
        self.lib_ids = set()
        self.pwr = 0

    def power_sym(self, net, x, y, d, key):
        lib_id = POWER_SYMS[net]
        self.lib_ids.add(lib_id)
        if net == "GND":
            rot = {"down": 0, "up": 180, "left": 270, "right": 90}[d]
            vy = y + 5 if d == "down" else y - 3
        else:
            rot = {"up": 0, "down": 180, "left": 90, "right": 270}[d]
            vy = y - 4 if d == "up" else y + 4
        self.pwr += 1
        ref = f"#PWR{self.page}{self.pwr:02d}"
        vx = x + {"left": -3, "right": 3}.get(d, 0)
        self.items.append(place_symbol(lib_id, ref, "+3V3" if net == "3V3" else net,
                                       x, y, ["1"], self.inst_path, ref_xy=(x, y),
                                       val_xy=(vx, vy), hide_ref=True, rot=rot,
                                       hide_val=d in ("left", "right")))

    def pwr_flag(self, net, x, y):
        self.lib_ids.add("power:PWR_FLAG")
        self.pwr += 1
        ref = f"#FLG{self.page}{self.pwr:02d}"
        self.items.append(place_symbol("power:PWR_FLAG", ref, "PWR_FLAG", x, y, ["1"],
                                       self.inst_path, ref_xy=(x, y + 3),
                                       val_xy=(x, y - 4), hide_ref=True))
        self.items.append(wire(x, y, x, y + STUB, ("flag", net)))
        if net in POWER_SYMS:
            self.power_sym(net, x, y + STUB, "down", ("flagnet", net))
        else:
            self.items.append(glabel(net, x, y + STUB, "down", ("flaggl", net)))

    def add_part(self, p, x, y):
        sym = get_symbol(p.lib_id)
        self.lib_ids.add(p.lib_id)
        pins = sym_pins(sym)
        nums = {pp["num"] for pp in pins}
        missing = nums - set(p.pins)
        extra = set(p.pins) - nums
        if missing or extra:
            raise SystemExit(f"{p.ref}: unmapped pins {sorted(missing)} unknown {sorted(extra)}")
        seen = {}
        for pp in pins:
            ax, ay = x + pp["x"], y - pp["y"]
            net = p.pins[pp["num"]]
            k = (round(ax, 3), round(ay, 3))
            if k in seen:
                if seen[k] != net:
                    raise SystemExit(f"{p.ref}: stacked pins on different nets at {k}")
                continue
            seen[k] = net
            key = (self.key, p.ref, pp["num"])
            if net == NC:
                self.items.append([S("no_connect"), [S("at"), n(ax), n(ay)],
                                   [S("uuid"), uid("nc", *key)]])
                continue
            d = DIRS[pp["a"]]
            dx, dy = VEC[d]
            ex, ey = ax + dx * STUB, ay + dy * STUB
            self.items.append(wire(ax, ay, ex, ey, key))
            if net in POWER_SYMS:
                self.power_sym(net, ex, ey, d, key)
            else:
                self.items.append(glabel(net, ex, ey, d, key))
        bx0, by0, bx1, by1 = sym_bbox(sym)
        top = y - by1 - 1.5
        bot = y - by0 + 1.5
        # Two-pin vertical parts: put ref/value at the side.
        if len(pins) <= 2 and all(pp["a"] in (90, 270) for pp in pins):
            ref_xy, val_xy = (x + 2.0, y - 1.0), (x + 2.0, y + 1.6)
            just = True
        else:
            ref_xy, val_xy = (x, top), (x, bot + 1.5)
            just = False
        self.items.append(place_symbol(p.lib_id, p.ref, p.value, x, y, sorted(nums),
                                       self.inst_path, p.fp or "", p.lcsc, p.dnp,
                                       p.in_bom, p.desc, ref_xy, val_xy))
        if just:
            for pr in find(self.items[-1], "property")[:2]:
                find1(pr, "effects").append([S("justify"), S("left")])

    def extent(self, p):
        """Width/height of the part incl. stubs and labels, and origin offset."""
        sym = get_symbol(p.lib_id)
        x0, y0, x1, y1 = sym_bbox(sym)
        L = R_ = U = D = 0.0
        for pp in sym_pins(sym):
            net = p.pins[pp["num"]]
            ll = 0 if net == NC else STUB + (5 if net in POWER_SYMS else label_len(net))
            d = DIRS[pp["a"]]
            if d == "left":
                L = max(L, ll - (pp["x"] - x0))
            elif d == "right":
                R_ = max(R_, ll - (x1 - pp["x"]))
            elif d == "up":
                U = max(U, ll - (y1 - pp["y"]))
            else:
                D = max(D, ll - (pp["y"] - y0))
        L, R_ = max(L, 0), max(R_, 6 if len(sym_pins(sym)) <= 2 else 0)
        U, D = max(U, 4), max(D, 4)
        if len(sym_pins(sym)) > 2:
            U += 3
            D += 3
        w = (x1 - x0) + L + R_
        h = (y1 - y0) + U + D
        ox = L - x0           # symbol origin offset from the box left
        oy = U + y1           # symbol origin offset from the box top
        return w, h, ox, oy


def snap(v, g=2.54):
    return round(v / g) * g


def build_sheet(key, title, groups, inst_path, page, flags):
    sh = Sheet(key, title, inst_path, page)
    W, H = 420.0, 297.0
    margin, gap = 15.0, 5.0
    x, y = margin, margin + 8
    sh.items.append(text(title, margin, margin + 2, 3.0, ("title", key)))
    row_h = 0.0
    for gi, (gtitle, parts) in enumerate(groups):
        if x > margin:
            x, y = margin, y + row_h + 8
            row_h = 0.0
        sh.items.append(text(gtitle, x, y, 1.8, (key, "g", gi)))
        y += 4
        for p in parts:
            w, h, ox, oy = sh.extent(p)
            if x + w > W - margin and x > margin:
                x, y = margin, y + row_h + gap
                row_h = 0.0
            sh.add_part(p, snap(x + ox), snap(y + oy))
            x += w + gap
            row_h = max(row_h, h)
    if flags:
        x, y = margin, y + row_h + 10
        sh.items.append(text("Power flags", x, y, 1.8, (key, "flags")))
        for i, net in enumerate(flags):
            sh.pwr_flag(net, snap(x + 8 + i * 18), snap(y + 6))
        y += 20
    paper = "A3" if y < H - margin else "A2"
    return sh, paper


def sch_file(file_uuid, paper, lib_ids, items, title, page_title, extra=None):
    libs = [S("lib_symbols")] + [embed(l) for l in sorted(lib_ids)]
    tb = [S("title_block"), [S("title"), title], [S("date"), "2026-12-05"],
          [S("rev"), "A"], [S("company"), "GeoSpring HA Adapter"],
          [S("comment"), 1, page_title]]
    node = [S("kicad_sch"), [S("version"), S(VERSION)], [S("generator"), "eeschema"],
            [S("generator_version"), "9.0"], [S("uuid"), file_uuid],
            [S("paper"), paper], tb, libs] + items
    if extra:
        node += extra
    node.append([S("embedded_fonts"), S("no")])
    return node


def main():
    fix_jlc_libs()
    root_uuid = uid("root")
    sheet_nodes = []
    for i, (key, title, groups) in enumerate(SHEETS):
        sheet_uuid = uid("sheet", key)
        page = i + 2
        inst_path = f"/{root_uuid}/{sheet_uuid}"
        sh, paper = build_sheet(key, title, groups, inst_path, page, FLAGS.get(key))
        node = sch_file(uid("file", key), paper, sh.lib_ids, sh.items,
                        "GeoSpring HA Adapter", title)
        path = os.path.join(KDIR, f"{key}.kicad_sch")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(dump(node) + "\n")
        sx, sy = 30 + i * 60, 60
        sheet_nodes.append(
            [S("sheet"), [S("at"), n(sx), n(sy)], [S("size"), n(45), n(25)],
             [S("exclude_from_sim"), S("no")], [S("in_bom"), S("yes")],
             [S("on_board"), S("yes")], [S("dnp"), S("no")],
             [S("fields_autoplaced"), S("yes")],
             [S("stroke"), [S("width"), n(0.1524)], [S("type"), S("solid")]],
             [S("fill"), [S("color"), 0, 0, 0, n(0.0)]],
             [S("uuid"), sheet_uuid],
             prop("Sheetname", title, sx, sy - 0.7, justify=["left", "bottom"]),
             prop("Sheetfile", f"{key}.kicad_sch", sx, sy + 25.6, justify=["left", "top"]),
             [S("instances"), [S("project"), PROJECT,
                               [S("path"), f"/{root_uuid}", [S("page"), str(page)]]]]])
        print(f"wrote {path} ({paper})")
    notes = [
        text("GeoSpring HA Adapter, rev A", 30, 30, 4.0, "root-title"),
        text("GE GEA3 (RJ45) to ESP32-C6 for Home Assistant. GEA2 parts are DNP in rev A.",
             30, 40, 2.0, "root-sub"),
        text("Nets cross sheets by global labels. See docs/design-calcs.md for values.",
             30, 46, 1.6, "root-sub2"),
    ]
    root = sch_file(root_uuid, "A4", set(), notes + sheet_nodes, "GeoSpring HA Adapter",
                    "Top level",
                    extra=[[S("sheet_instances"), [S("path"), "/", [S("page"), "1"]]]])
    path = os.path.join(KDIR, f"{PROJECT}.kicad_sch")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(dump(root) + "\n")
    print("wrote", path)


if __name__ == "__main__":
    main()
