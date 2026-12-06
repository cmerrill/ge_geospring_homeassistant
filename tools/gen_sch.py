"""Generate the KiCad schematic for the GeoSpring HA adapter.

tools/sch_parts.py holds the netlist (source of truth). This file draws it:
one sheet per major IC block, local passives wired to their IC, and net
labels only where a net leaves the block. Any pin the layout does not wire
gets a short stub plus a label or power symbol automatically.

Run from the repo root, then check connectivity:

    python tools/gen_sch.py
    python tools/check_netlist.py
"""
import copy
import math
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(__file__))
from sexp import Sym, dump, find, find1, fmt_num, parse  # noqa: E402
from sch_parts import BY_REF, CUSTOM, NC, PARTS  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
KDIR = os.path.join(ROOT, "hw", "kicad")
SYMDIR = os.path.join(KDIR, "libraries", "symbols")
STD = "C:/Program Files/KiCad/10.0/share/kicad/symbols"
PROJECT = "geospring_adapter"
VERSION = "20250114"
NS = uuid.UUID("6f1d2c1e-8a8e-4c55-9a3e-5b1f00c0ffee")
S = Sym
STUB = 2.54


def uid(*parts):
    return str(uuid.uuid5(NS, "/".join(str(p) for p in parts)))


def n(v):
    return S(fmt_num(round(v, 4)))


def font(size=1.27):
    return [S("font"), [S("size"), n(size), n(size)]]


# --------------------------------------------------------------------------
# Libraries
# --------------------------------------------------------------------------
_libs = {}


def lib_file(lib):
    if lib.startswith("JLC-MCP") or lib == "GeoSpring":
        return os.path.join(SYMDIR, lib + ".kicad_sym")
    return os.path.join(STD, lib + ".kicad_sym")


def get_symbol(lib_id):
    lib, name = lib_id.split(":")
    if lib not in _libs:
        _libs[lib] = parse(open(lib_file(lib), encoding="utf-8").read())
    for s in find(_libs[lib], "symbol"):
        if s[1] == name:
            return s
    raise SystemExit(f"symbol {lib_id} not found")


def sym_pins(sym):
    out = []
    for sub in find(sym, "symbol"):
        for p in find(sub, "pin"):
            at = find1(p, "at")
            out.append({"num": find1(p, "number")[1], "name": find1(p, "name")[1],
                        "x": float(at[1]), "y": float(at[2]), "a": int(float(at[3])),
                        "hidden": bool(find1(p, "hide"))})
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


def fix_symbol(sym, name):
    for sub in find(sym, "symbol"):
        for p in find(sub, "pin"):
            pname = find1(p, "name")[1]
            if (name, pname) in POWER_OUT:
                p[1] = S("power_out")
            elif pname in POWER_IN and name != "DTA143XCA":
                p[1] = S("power_in")
            else:
                p[1] = S("passive")
        for r in find(sub, "rectangle"):
            fill = find1(r, "fill")
            if fill and find1(fill, "type")[1] == "outline":
                find1(fill, "type")[1] = S("background")


def fix_jlc_libs():
    """EasyEDA symbols: real pin types, background (not solid) body fill."""
    for f in sorted(os.listdir(SYMDIR)):
        if not f.startswith("JLC-MCP") or not f.endswith(".kicad_sym"):
            continue
        lib = f[:-len(".kicad_sym")]
        tree = parse(open(lib_file(lib), encoding="utf-8").read())
        for sym in find(tree, "symbol"):
            fix_symbol(sym, sym[1])
        with open(lib_file(lib), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(dump(tree) + "\n")
        _libs[lib] = tree


def prop(name, value, x, y, hide=False, rot=0, justify=None, size=1.27):
    eff = [S("effects"), font(size)]
    if justify:
        eff.append([S("justify"), *[S(j) for j in justify]])
    if hide:
        eff.append([S("hide"), S("yes")])
    return [S("property"), name, value, [S("at"), n(x), n(y), n(rot)], eff]


def make_custom(name, spec):
    """Build a rectangular IC symbol: inputs left, outputs right, GND bottom."""
    w = spec["w"]
    left, right = spec.get("left", []), spec.get("right", [])
    top, bottom = spec.get("top", []), spec.get("bottom", [])
    rows = max(len(left), len(right), 1)
    ytop = math.ceil((rows - 1) / 2) * 2.54
    ybot = ytop - (rows - 1) * 2.54
    btop, bbot = ytop + 2.54, ybot - 2.54
    if spec.get("minh"):
        btop, bbot = max(btop, spec["minh"]), min(bbot, -spec["minh"])
    pins = []

    def add(entry, x, y, a):
        nums, pname, ptype = entry
        for i, num in enumerate(nums.split(",")):
            node = [S("pin"), S(ptype if i == 0 or ptype == "no_connect" else "passive"), S("line"),
                    [S("at"), n(x), n(y), n(a)], [S("length"), n(2.54)]]
            if i:
                node.append([S("hide"), S("yes")])
            node += [[S("name"), pname, [S("effects"), font()]],
                     [S("number"), num, [S("effects"), font()]]]
            pins.append(node)

    for i, e in enumerate(left):
        if e:
            add(e, -(w + 2.54), ytop - i * 2.54, 0)
    for i, e in enumerate(right):
        if e:
            add(e, w + 2.54, ytop - i * 2.54, 180)
    for j, e in enumerate(top):
        add(e, (j - (len(top) - 1) / 2) * 5.08, btop + 2.54, 270)
    for j, e in enumerate(bottom):
        add(e, (j - (len(bottom) - 1) / 2) * 5.08, bbot - 2.54, 90)
    body = [S("rectangle"), [S("start"), n(-w), n(btop)], [S("end"), n(w), n(bbot)],
            [S("stroke"), [S("width"), n(0.254)], [S("type"), S("default")]],
            [S("fill"), [S("type"), S("background")]]]
    return [S("symbol"), name,
            [S("pin_names"), [S("offset"), n(0.762)]],
            [S("exclude_from_sim"), S("no")], [S("in_bom"), S("yes")],
            [S("on_board"), S("yes")],
            prop("Reference", "U", 0, btop + 1.5),
            prop("Value", name, 0, bbot - 1.5),
            prop("Footprint", spec["fp"], 0, 0, hide=True),
            prop("Datasheet", "", 0, 0, hide=True),
            prop("Description", "", 0, 0, hide=True),
            [S("symbol"), f"{name}_0_1", body],
            [S("symbol"), f"{name}_1_1", *pins]]


def write_custom_lib():
    tree = [S("kicad_symbol_lib"), [S("version"), S("20241209")],
            [S("generator"), "gen_sch.py"], [S("generator_version"), "1"]]
    for name, spec in CUSTOM.items():
        tree.append(make_custom(name, spec))
    with open(lib_file("GeoSpring"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(dump(tree) + "\n")
    _libs["GeoSpring"] = tree
    table = os.path.join(KDIR, "sym-lib-table")
    t = open(table, encoding="utf-8").read()
    if '"GeoSpring"' not in t:
        t = t.rstrip().rstrip(")") + (
            '  (lib (name "GeoSpring")(type "KiCad")'
            '(uri "${KIPRJMOD}/libraries/symbols/GeoSpring.kicad_sym")'
            '(options "")(descr "Project symbols drawn by tools/gen_sch.py"))\n)\n')
        open(table, "w", encoding="utf-8", newline="\n").write(t)


def embed(lib_id):
    sym = copy.deepcopy(get_symbol(lib_id))
    sym[1] = lib_id
    return sym


# --------------------------------------------------------------------------
# Geometry
# --------------------------------------------------------------------------
DIRS = {0: "left", 180: "right", 90: "down", 270: "up"}
VEC = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}


def xf(px, py, rot, mirror):
    if mirror == "x":
        py = -py
    elif mirror == "y":
        px = -px
    c, s = round(math.cos(math.radians(rot))), round(math.sin(math.radians(rot)))
    return px * c - py * s, px * s + py * c


def xa(a, rot, mirror):
    if mirror == "x":
        a = (360 - a) % 360
    elif mirror == "y":
        a = (180 - a) % 360
    return (a + rot) % 360


def key(pt):
    return (round(pt[0], 2), round(pt[1], 2))


# --------------------------------------------------------------------------
# Sheet drawing
# --------------------------------------------------------------------------
class Sheet:
    def __init__(self, key_, title, paper="A4"):
        self.key, self.title, self.paper = key_, title, paper
        self.place_ = {}      # ref -> (x, y, rot, mirror)
        self.pins = {}        # ref -> {num: (pt, dir)}
        self.wires = []       # (p1, p2)
        self.labels = []      # (net, pt, dir)
        self.pwrs = []        # (net, pt, dir)
        self.ncs = []
        self.texts = []
        self.frames = []
        self.flags = []       # (net, pt)

    # ---- placement
    def place(self, ref, x, y, rot=0, mirror=None):
        assert ref not in self.place_, ref
        p = BY_REF[ref]
        sym = get_symbol(p.lib_id)
        self.place_[ref] = (x, y, rot, mirror)
        pins = {}
        for pp in sym_pins(sym):
            dx, dy = xf(pp["x"], pp["y"], rot, mirror)
            pins.setdefault(pp["num"], ((x + dx, y - dy), DIRS[xa(pp["a"], rot, mirror)],
                                        pp["hidden"]))
        self.pins[ref] = pins
        return self

    def P(self, ref, num):
        return self.pins[ref][num][0]

    def vtop(self, ref, pt):
        """Vertical 2-pin part, pin 1 at pt (body below)."""
        self.place(ref, pt[0], pt[1] + 3.81)
        return self.P(ref, "2")

    def vbot(self, ref, pt):
        """Vertical 2-pin part, pin 2 at pt (body above)."""
        self.place(ref, pt[0], pt[1] - 3.81)
        return self.P(ref, "1")

    def hleft(self, ref, pt, flip=False):
        """Horizontal 2-pin part, pin 1 at pt (left); flip puts pin 2 left."""
        self.place(ref, pt[0] + 3.81, pt[1], 270 if flip else 90)
        return self.P(ref, "1" if flip else "2")

    # ---- drawing
    def W(self, *pts):
        for a, b in zip(pts, pts[1:]):
            assert abs(a[0] - b[0]) < 1e-6 or abs(a[1] - b[1]) < 1e-6, (a, b)
            self.wires.append((a, b))

    def rail(self, y, xs):
        """Horizontal wire through x positions (split at every tap)."""
        xs = sorted(xs)
        for a, b in zip(xs, xs[1:]):
            self.wires.append(((a, y), (b, y)))

    def lab(self, net, pt, d):
        self.labels.append((net, pt, d))

    def pwr(self, net, pt, d):
        self.pwrs.append((net, pt, d))

    def text(self, t, x, y, size=1.27, bold=False):
        self.texts.append((t, x, y, size, bold))

    def frame(self, x0, y0, x1, y1, title):
        self.frames.append((x0, y0, x1, y1))
        self.texts.append((title, x0 + 1.5, y0 + 4, 1.8, True))

    def flag(self, net, pt):
        self.flags.append((net, pt))


# --------------------------------------------------------------------------
# Layouts, one function per sheet. Units mm, origin top-left of the sheet.
# --------------------------------------------------------------------------
def sheet_input():
    s = Sheet("input", "Appliance input and power mux")
    s.text("Appliance input and power mux", 15, 22, 3, True)
    s.frame(15, 30, 112, 108, "Appliance supply (RJ45 pins 1 and 3)")
    s.frame(116, 30, 205, 128, "U1 TPS2121 power mux: USB has priority")
    y = 68.58
    # D1/D2 OR-ing diodes, anode on the left
    s.place("D1", 40.64, y, 180)
    s.place("D2", 40.64, 78.74, 180)
    s.lab("RJ_P1", (27.94, y), "left")
    s.W((27.94, y), s.P("D1", "2"))
    s.lab("RJ_P3", (27.94, 78.74), "left")
    s.W((27.94, 78.74), s.P("D2", "2"))
    s.W(s.P("D2", "1"), (50.8, 78.74), (50.8, y))
    # TVS (cathode up), bulk caps, VIN_SENSE divider
    s.place("D3", 58.42, 73.66, 270)
    s.vtop("C1", (68.58, y))
    s.vtop("C2", (78.74, y))
    r1b = s.vtop("R1", (91.44, y))
    s.place("R2", 91.44, 85.09)
    s.W(r1b, (91.44, 78.74), s.P("R2", "1"))
    s.vtop("C3", (99.06, 78.74))
    s.W((91.44, 78.74), (99.06, 78.74), (106.68, 78.74))
    s.lab("VIN_SENSE", (106.68, 78.74), "right")
    s.text("15 V -> 2.70 V to GPIO0 (ADC)", 84, 100, 1.1)
    # U1
    s.place("U1", 152.4, 76.2)
    in2 = s.P("U1", "2")
    r5 = (124.46, y)
    s.rail(y, [s.P("D1", "1")[0], 50.8, 58.42, 68.58, 78.74, 91.44, r5[0], in2[0]])
    # OV2 divider
    s.vtop("R5", r5)
    s.place("R6", 124.46, 85.09)
    s.W(s.P("R5", "2"), s.P("R6", "1"))
    s.W((124.46, 76.2), (132.08, 76.2), (132.08, 71.12), s.P("U1", "4"))
    s.text("OV2: appliance off above 1.06 V x 35.2k/2.2k = 17 V", 147, 108, 1.1)
    s.lab("VIN_APP", (101.6, y), "right")
    s.lab("OV2", (125.73, 76.2), "right")
    # PR1 divider (USB priority) below U1, joined by label
    s.place("R3", 139.7, 101.6)
    s.place("R4", 139.7, 113.03)
    s.W(s.P("R3", "2"), (139.7, 107.95), s.P("R4", "1"))
    pr1 = s.P("U1", "6")
    s.W(pr1, (134.62, pr1[1]), (134.62, 107.95), (139.7, 107.95))
    s.lab("PR1", (135.89, 107.95), "right")
    s.text("PR1: USB wins while VBUS > 1.06 V x 62k/15k = 4.38 V", 147, 104, 1.1)
    # Output side
    out = s.P("U1", "1")
    s.W(out, (167.64, out[1]), (167.64, 55.88))
    s.rail(55.88, [167.64, 175.26, 185.42])
    s.vtop("C5", (175.26, 55.88))
    s.lab("VSYS", (185.42, 55.88), "right")
    st = s.P("U1", "9")
    s.W(st, (190.5, st[1]), (198.12, st[1]))
    s.vbot("R8", (190.5, st[1]))
    s.lab("PWR_SRC", (198.12, st[1]), "right")
    ilm = s.P("U1", "10")
    s.W(ilm, (182.88, ilm[1]))
    s.vtop("R7", (182.88, ilm[1]))
    s.lab("ILM", (166.37, ilm[1]), "right")
    ss = s.P("U1", "11")
    s.W(ss, (172.72, ss[1]))
    s.vtop("C4", (172.72, ss[1]))
    s.lab("MUX_SS", (163.83, ss[1]), "right")
    s.text("ILM 100k: 1.24 A limit.  ST high = USB active.", 147, 112, 1.1)
    # Power flags
    s.frame(15, 125, 112, 160, "Power flags")
    for i, net in enumerate(["VIN_APP", "VBUS", "VSYS", "GND"]):
        s.flag(net, (25.4 + i * 20.32, 137.16))
    return s


def sheet_regulators():
    s = Sheet("regulators", "Regulators")
    s.text("Regulators", 15, 22, 3, True)
    s.frame(15, 40, 165, 104, "U2 TPS62933 buck: VSYS -> 3V3, 1.2 MHz")
    s.place("U2", 88.9, 76.2)
    vin = s.P("U2", "3")
    s.lab("VSYS", (35.56, vin[1]), "left")
    s.rail(vin[1], [35.56, 50.8, 60.96, vin[0]])
    s.vtop("C6", (50.8, vin[1]))
    s.vtop("C7", (60.96, vin[1]))
    bst, sw = s.P("U2", "6"), s.P("U2", "5")
    s.place("C8", 106.68, 69.85)
    s.W(bst, (101.6, bst[1]), (101.6, 66.04), s.P("C8", "1"))
    s.place("L1", 119.38, sw[1], 270)
    s.W(sw, s.P("C8", "2"), s.P("L1", "1"))
    s.lab("SW", (109.22, sw[1]), "right")
    s.lab("BST", (102.87, 66.04), "right")
    y3 = sw[1]
    s.rail(y3, [s.P("L1", "2")[0], 129.54, 139.7, 149.86, 154.94])
    s.pwr("3V3", (154.94, y3), "up")
    r9b = s.vtop("R9", (129.54, y3))
    s.place("R10", 129.54, 88.9)
    s.W(r9b, (129.54, 83.82), s.P("R10", "1"))
    fb = s.P("U2", "8")
    s.W((129.54, 83.82), (104.14, 83.82), (104.14, fb[1]), fb)
    s.lab("FB", (110.49, 83.82), "right")
    s.vtop("C10", (139.7, y3))
    s.vtop("C11", (149.86, y3))
    sspin = s.P("U2", "7")
    s.W(sspin, (68.58, sspin[1]))
    s.vtop("C9", (68.58, sspin[1]))
    s.lab("BUCK_SS", (69.85, sspin[1]), "right")
    s.text("VOUT = 0.8 V x (1 + 47k/15k) = 3.31 V.  RT = GND: 1.2 MHz.  EN floats (on).",
           20, 99, 1.1)
    s.frame(15, 110, 160, 160, "U3 HT7550 LDO: VSYS -> 5V_BUS (bus interface)")
    s.place("U3", 88.9, 132.08)
    vin3, vout3 = s.P("U3", "2"), s.P("U3", "3")
    s.lab("VSYS", (50.8, vin3[1]), "left")
    s.rail(vin3[1], [50.8, 66.04, vin3[0]])
    s.vtop("C12", (66.04, vin3[1]))
    s.rail(vout3[1], [vout3[0], 106.68, 116.84, 127])
    s.vtop("C13", (106.68, vout3[1]))
    s.vtop("C14", (116.84, vout3[1]))
    s.lab("5V_BUS", (127, vout3[1]), "right")
    s.flag("3V3", (170.18, 80.01))
    return s


def sheet_mcu():
    s = Sheet("mcu", "MCU")
    s.text("MCU: ESP32-C6-MINI-1U (U.FL antenna on the ME BOM)", 15, 22, 3, True)
    s.frame(80, 40, 200, 120, "U4 ESP32-C6-MINI-1U and 3V3 decoupling")
    s.place("U4", 139.7, 88.9)
    p3 = s.P("U4", "3")
    s.W(p3, (119.38, p3[1]), (119.38, 58.42), (119.38, 55.88))
    s.pwr("3V3", (119.38, 55.88), "up")
    s.rail(58.42, [91.44, 101.6, 111.76, 119.38])
    s.vtop("C17", (111.76, 58.42))
    s.vtop("C16", (101.6, 58.42))
    s.vtop("C15", (91.44, 58.42))
    s.text("Place C15-C17 at the module 3V3 pin", 84, 76, 1.1)
    # Reset: R11/C18 RC on EN, SW1 to GND
    s.frame(15, 72, 75, 115, "Reset (EN): RC 10 ms + button")
    s.place("SW1", 27.94, 101.6)
    s.W(s.P("SW1", "1"), s.P("SW1", "2"))
    s.W(s.P("SW1", "3"), s.P("SW1", "4"), (35.56, 106.68), (35.56, 109.22))
    s.pwr("GND", (35.56, 109.22), "down")
    s.place("R11", 45.72, 92.71)
    s.place("C18", 45.72, 102.87)
    s.W(s.P("R11", "2"), s.P("C18", "1"))
    s.W(s.P("SW1", "2"), (45.72, 99.06), (55.88, 99.06))
    s.lab("EN", (55.88, 99.06), "right")
    # GPIO8 strap
    s.place("R12", 66.04, 92.71)
    s.W(s.P("R12", "2"), (66.04, 99.06))
    s.lab("IO8", (66.04, 99.06), "down")
    # Boot
    s.frame(15, 118, 75, 140, "Boot (GPIO9)")
    s.place("SW2", 27.94, 127)
    s.W(s.P("SW2", "1"), s.P("SW2", "2"), (40.64, s.P("SW2", "2")[1]))
    s.W(s.P("SW2", "3"), s.P("SW2", "4"), (35.56, 132.08), (35.56, 134.62))
    s.pwr("GND", (35.56, 134.62), "down")
    s.lab("BOOT", (40.64, s.P("SW2", "2")[1]), "right")
    # LEDs
    s.frame(80, 125, 140, 160, "Status LEDs (active high)")
    for i, (r, d, net) in enumerate([("R15", "D4", "LED_STATUS"), ("R16", "D5", "LED_BUS")]):
        y = 137.16 + i * 12.7
        s.lab(net, (104.14, y), "left")
        a = s.hleft(r, (107.95, y))
        s.place(d, a[0] + 10.16 + 3.81, y, 180)
        s.W((104.14, y), s.P(r, "1"))
        s.W(a, s.P(d, "2"))
        s.lab(BY_REF[d].pins["2"], (a[0] + 1.27, y), "right")
        k = s.P(d, "1")
        s.W(k, (k[0] + 2.54, y), (k[0] + 2.54, y + 2.54))
        s.pwr("GND", (k[0] + 2.54, y + 2.54), "down")
    # Test pads
    s.frame(15, 145, 75, 175, "Test pads (not on BOM)")
    for i, tp in enumerate(["TP1", "TP2", "TP3", "TP4"]):
        s.place(tp, 25.4 + i * 12.7, 154.94)
    return s


def sheet_usb():
    s = Sheet("usb", "USB-C")
    s.text("USB-C: power (sink, 5.1k CC) and USB 2.0 FS data", 15, 22, 3, True)
    s.frame(25, 50, 160, 125, "J2 USB-C and U5 ESD")
    s.place("J2", 50.8, 88.9, mirror="y")
    vb = s.P("J2", "A4B9")
    s.W(vb, (69.85, vb[1]), (69.85, 64.77))
    s.rail(64.77, [69.85, 91.44, 104.14, 114.3, 124.46])
    s.vtop("C19", (104.14, 64.77))
    s.vtop("C20", (114.3, 64.77))
    s.lab("VBUS", (124.46, 64.77), "right")
    s.place("U5", 91.44, 87.63)
    s.W(s.P("U5", "5"), (91.44, 64.77))
    dn2, dn1 = s.P("J2", "B7"), s.P("J2", "A7")
    dp1, dp2 = s.P("J2", "A6"), s.P("J2", "B6")
    s.W(dn2, (62.23, dn2[1]), (62.23, dn1[1]), dn1)
    s.W((62.23, dn2[1]), s.P("U5", "1"))
    s.W(dp1, (67.31, dp1[1]), (67.31, dp2[1]), dp2)
    io2 = s.P("U5", "3")
    s.W((67.31, dp2[1]), (78.74, dp2[1]), (78.74, io2[1]), io2)
    s.lab("USB_DN", (69.85, dn2[1]), "right")
    s.lab("USB_DP", (68.58, dp2[1]), "right")
    s.text("D- pair: A7/B7.  D+ pair: A6/B6.  Route as 90 ohm differential.", 30, 120, 1.1)
    # CC pull-downs
    s.frame(165, 50, 210, 90, "CC pull-downs (sink)")
    s.place("R13", 177.8, 69.85)
    s.place("R14", 193.04, 69.85)
    return s


def sheet_gea3():
    s = Sheet("gea3", "Appliance port and GEA3")
    s.text("Appliance port (RJ45) and GEA3 bus: 230400 baud, 5 V, full duplex", 15, 22, 3, True)
    s.place("J1", 38.1, 45.72)
    tx_j, rx_j = s.P("J1", "5"), s.P("J1", "4")
    ytx, yrx = 78.74, 142.24
    # TX chain: U7 (A->B) -> R18 -> pin 5
    s.frame(55, 50, 170, 108, "GEA3 TX: GPIO19 (3.3 V) -> U7 -> 5 V -> RJ45 pin 5")
    s.W(tx_j, (tx_j[0], ytx), (55.88, ytx))
    s.lab("GEA3_TX_J", (55.88, ytx), "up")
    s.place("R18", 71.12, ytx, 270)
    s.W((55.88, ytx), s.P("R18", "2"))
    s.place("U7", 106.68, 81.28)
    s.place("D6", 83.82, 88.9)
    s.rail(ytx, [74.93, 83.82, s.P("U7", "4")[0]])
    a7 = s.P("U7", "3")
    s.rail(ytx, [a7[0], 121.92, 132.08])
    s.vbot("R17", (121.92, ytx))
    s.lab("GEA3_TX", (132.08, ytx), "right")
    s.lab("GEA3_TX_5V", (85.09, ytx), "right")
    s.place("C21", 147.32, 76.2)
    s.place("C22", 160.02, 76.2)
    s.text("C21: U7 VCCA.  C22: U7 VCCB.  DIR = 3V3: A -> B.", 120, 100, 1.1)
    # RX chain: pin 4 -> R19 -> node (R20 pull-up, D7 clamp) -> U8 (B->A)
    s.frame(55, 113, 170, 182, "GEA3 RX: RJ45 pin 4 -> 5 V -> U8 -> GPIO20 (3.3 V)")
    s.W(rx_j, (rx_j[0], yrx), (50.8, yrx))
    s.lab("GEA3_RX_J", (50.8, yrx), "up")
    s.place("R19", 71.12, yrx, 90)
    s.W((50.8, yrx), s.P("R19", "1"))
    s.place("U8", 116.84, yrx + 2.54)
    s.rail(yrx, [74.93, 81.28, 91.44, s.P("U8", "4")[0]])
    s.vbot("R20", (81.28, yrx))
    s.place("D7", 91.44, yrx + 10.16)
    s.W(s.P("U8", "3"), (134.62, yrx))
    s.lab("GEA3_RX", (134.62, yrx), "right")
    s.lab("GEA3_RX_5V", (92.71, yrx), "right")
    s.place("C23", 147.32, yrx - 2.54)
    s.place("C24", 160.02, yrx - 2.54)
    s.text("C23: U8 VCCA.  C24: U8 VCCB.  DIR = GND: B -> A.", 120, 160, 1.1)
    # ESD
    s.frame(15, 150, 52, 195, "Bus ESD")
    s.place("U6", 33.02, 172.72)
    s.text("J1 pins 1/3: appliance power (Input sheet).  Pin 7: GEA2 (DNP sheet).", 60, 40, 1.1)
    return s


def sheet_gea2():
    s = Sheet("gea2", "GEA2 (DNP)")
    s.text("GEA2 single-wire bus, RJ45 pin 7: all parts DNP in rev A", 15, 22, 3, True)
    s.frame(25, 50, 175, 140, "GEA2 driver (U9, Q1) and receiver (U10)")
    s.place("U9", 60.96, 76.2)
    a9 = s.P("U9", "2")
    s.lab("GEA2_TX", (35.56, a9[1]), "left")
    s.rail(a9[1], [35.56, 45.72, a9[0]])
    s.vbot("R21", (45.72, a9[1]))
    s.place("Q1", 88.9, 71.12, mirror="x")
    s.lab("GEA2_DRV", (72.39, 73.66), "right")
    s.W(s.P("U9", "4"), s.P("Q1", "1"))
    out = s.P("Q1", "3")
    yb = 91.44
    s.W(out, (out[0], yb))
    s.place("R22", out[0], yb + 3.81)
    s.place("D8", 114.3, 101.6)
    s.rail(yb, [out[0], 114.3, 129.54, 139.7])
    s.lab("GEA2_BUS", (116.84, yb), "right")
    s.place("R24", 129.54, yb + 3.81)
    s.place("R23", 143.51, yb, 90)
    s.rail(yb, [147.32, 154.94, 162.56])
    s.vtop("C26", (154.94, yb))
    s.lab("GEA2_J", (162.56, yb), "right")
    s.place("U10", 142.24, 121.92)
    s.lab("GEA2_RX_IN", (129.54, 101.6), "down")
    r24b = s.P("R24", "2")
    a10 = s.P("U10", "2")
    s.W(r24b, (r24b[0], a10[1]), a10)
    s.W(s.P("U10", "4"), (160.02, a10[1]))
    s.lab("GEA2_RX", (160.02, a10[1]), "right")
    s.place("C25", 35.56, 116.84)
    s.place("C27", 50.8, 116.84)
    s.text("Bus idles low (R22). TX: UART 0 bit -> Q1 on -> bus high.", 30, 135, 1.1)
    s.text("RX: U10 inverts, so the MCU sees normal UART polarity.", 30, 138, 1.1)
    return s


LAYOUTS = [sheet_input, sheet_regulators, sheet_mcu, sheet_usb, sheet_gea3, sheet_gea2]


# --------------------------------------------------------------------------
# Rendering to KiCad
# --------------------------------------------------------------------------
POWER_SYMS = {"GND": "power:GND", "3V3": "power:+3V3"}


def label_node(net, pt, d, glob, k):
    x, y = pt
    if glob:
        rot, just = {"left": (180, "right"), "right": (0, "left"),
                     "up": (90, "left"), "down": (270, "right")}[d]
        return [S("global_label"), net, [S("shape"), S("passive")],
                [S("at"), n(x), n(y), n(rot)], [S("fields_autoplaced"), S("yes")],
                [S("effects"), font(), [S("justify"), S(just)]],
                [S("uuid"), uid("gl", *k)],
                prop("Intersheetrefs", "${INTERSHEET_REFS}", x, y, hide=True)]
    rot, just = {"left": (180, ["right", "bottom"]), "right": (0, ["left", "bottom"]),
                 "up": (90, ["left", "bottom"]), "down": (270, ["right", "bottom"])}[d]
    return [S("label"), net, [S("at"), n(x), n(y), n(rot)],
            [S("fields_autoplaced"), S("yes")],
            [S("effects"), font(), [S("justify"), *[S(j) for j in just]]],
            [S("uuid"), uid("ll", *k)]]


class Emitter:
    def __init__(self, sheet, inst_path, page, global_nets):
        self.s, self.inst, self.page, self.glob = sheet, inst_path, page, global_nets
        self.items, self.lib_ids, self.npwr = [], set(), 0

    def symbol(self, lib_id, ref, value, x, y, rot=0, mirror=None, pins=("1",),
               fp="", lcsc="", dnp=False, in_bom=True, desc="", ref_xy=None,
               val_xy=None, hide_ref=False, hide_val=False, just=None, frot=0,
               fsize=1.27):
        self.lib_ids.add(lib_id)
        rx, ry = ref_xy or (x, y - 5)
        vx, vy = val_xy or (x, y + 5)
        node = [S("symbol"), [S("lib_id"), lib_id], [S("at"), n(x), n(y), n(rot)]]
        if mirror:
            node.append([S("mirror"), S(mirror)])
        node += [[S("unit"), 1], [S("exclude_from_sim"), S("no")],
                 [S("in_bom"), S("yes" if in_bom else "no")], [S("on_board"), S("yes")],
                 [S("dnp"), S("yes" if dnp else "no")],
                 [S("uuid"), uid("sym", self.inst, ref)],
                 prop("Reference", ref, rx, ry, hide=hide_ref, justify=just, rot=frot,
                      size=fsize),
                 prop("Value", value, vx, vy, hide=hide_val, justify=just, rot=frot,
                      size=fsize),
                 prop("Footprint", fp, x, y, hide=True),
                 prop("Datasheet", "~", x, y, hide=True),
                 prop("Description", desc, x, y, hide=True)]
        if lcsc:
            node.append(prop("LCSC", lcsc, x, y, hide=True))
        for num in pins:
            node.append([S("pin"), num, [S("uuid"), uid("pin", self.inst, ref, num)]])
        node.append([S("instances"), [S("project"), PROJECT,
                     [S("path"), self.inst, [S("reference"), ref], [S("unit"), 1]]]])
        self.items.append(node)

    def power(self, net, pt, d, k):
        x, y = pt
        lib_id = POWER_SYMS[net]
        if net == "GND":
            rot = {"down": 0, "up": 180, "left": 270, "right": 90}[d]
            vy = y + 4.5 if d == "down" else y - 3
        else:
            rot = {"up": 0, "down": 180, "left": 90, "right": 270}[d]
            vy = y - 3.8 if d == "up" else y + 4
        self.npwr += 1
        ref = f"#PWR{self.page}{self.npwr:03d}"
        self.symbol(lib_id, ref, "+3V3" if net == "3V3" else net, x, y, rot,
                    ref_xy=(x, y), val_xy=(x, vy), hide_ref=True,
                    hide_val=d in ("left", "right"))

    def wire(self, a, b, k):
        self.items.append([S("wire"), [S("pts"), [S("xy"), n(a[0]), n(a[1])],
                                       [S("xy"), n(b[0]), n(b[1])]],
                           [S("stroke"), [S("width"), n(0)], [S("type"), S("default")]],
                           [S("uuid"), uid("w", self.inst, *k)]])

    def label(self, net, pt, d, k):
        glob = net in self.glob
        self.items.append(label_node(net, pt, d, glob, (self.inst,) + tuple(k)))

    def run(self):
        s = self.s
        wires = list(s.wires)
        touched = {key(a) for w in wires for a in w}
        touched |= {key(p) for _, p, _ in s.labels} | {key(p) for _, p, _ in s.pwrs}
        auto = []
        for ref, pins in s.pins.items():
            p = BY_REF[ref]
            for num, (pt, d, hidden) in pins.items():
                if hidden:
                    continue
                net = p.pins[num]
                if key(pt) in touched:
                    continue
                if net == NC:
                    self.items.append([S("no_connect"), [S("at"), n(pt[0]), n(pt[1])],
                                       [S("uuid"), uid("nc", self.inst, ref, num)]])
                    continue
                dx, dy = VEC[d]
                e = (pt[0] + dx * STUB, pt[1] + dy * STUB)
                wires.append((pt, e))
                auto.append((net, e, d, ("auto", ref, num)))
        # flags
        for net, pt in s.flags:
            self.symbol("power:PWR_FLAG", f"#FLG{self.page}{len(self.items):03d}",
                        "PWR_FLAG", pt[0], pt[1], ref_xy=(pt[0], pt[1] + 3),
                        val_xy=(pt[0], pt[1] - 4), hide_ref=True)
            e = (pt[0], pt[1] + STUB)
            wires.append((pt, e))
            auto.append((net, e, "down", ("flag", net)))
        for i, (a, b) in enumerate(wires):
            self.wire(a, b, ("w", i, key(a), key(b)))
        for net, pt, d in s.labels:
            self.label(net, pt, d, ("lab", net, key(pt)))
        for net, pt, d in s.pwrs:
            self.power(net, pt, d, ("pwr", key(pt)))
        for net, pt, d, k in auto:
            if net in POWER_SYMS:
                self.power(net, pt, d, k)
            else:
                self.label(net, pt, d, k)
        # parts
        for ref, (x, y, rot, mirror) in s.place_.items():
            self.part(ref, x, y, rot, mirror)
        # junctions: >= 3 connections at a point
        pts = {}
        for a, b in wires:
            for q in (a, b):
                pts[key(q)] = pts.get(key(q), 0) + 1
        for ref, pins in s.pins.items():
            for num, (pt, d, hidden) in pins.items():
                if key(pt) in pts and not hidden:
                    pts[key(pt)] += 1
        for a, b in wires:   # endpoints landing mid-wire
            for q in pts:
                if key(a) != q and key(b) != q and on_seg(q, a, b):
                    pts[q] += 2
        for q, c in pts.items():
            if c >= 3:
                self.items.append([S("junction"), [S("at"), n(q[0]), n(q[1])],
                                   [S("diameter"), n(0)], [S("color"), 0, 0, 0, 0],
                                   [S("uuid"), uid("j", self.inst, *q)]])
        for i, (x0, y0, x1, y1) in enumerate(s.frames):
            self.items.append([S("rectangle"), [S("start"), n(x0), n(y0)],
                               [S("end"), n(x1), n(y1)],
                               [S("stroke"), [S("width"), n(0.15)], [S("type"), S("dash")]],
                               [S("fill"), [S("type"), S("none")]],
                               [S("uuid"), uid("fr", self.inst, i)]])
        for i, (t, x, y, size, bold) in enumerate(s.texts):
            f = [S("font"), [S("size"), n(size), n(size)]]
            if bold:
                f.append([S("bold"), S("yes")])
            self.items.append([S("text"), t, [S("exclude_from_sim"), S("no")],
                               [S("at"), n(x), n(y), n(0)],
                               [S("effects"), f, [S("justify"), S("left"), S("bottom")]],
                               [S("uuid"), uid("txt", self.inst, i, t)]])

    def part(self, ref, x, y, rot, mirror):
        p = BY_REF[ref]
        sym = get_symbol(p.lib_id)
        pins = sorted({pp["num"] for pp in sym_pins(sym)})
        x0, y0, x1, y1 = sym_bbox(sym)
        corners = [xf(cx, cy, rot, mirror) for cx in (x0, x1) for cy in (y0, y1)]
        bx0 = min(c[0] for c in corners)
        bx1 = max(c[0] for c in corners)
        top = y - max(c[1] for c in corners)
        bot = y - min(c[1] for c in corners)
        two = len(pins) <= 2 and not p.lib_id.startswith("Connector")
        if two and (bx1 - bx0) < (bot - top):          # vertical 2-pin
            ref_xy, val_xy, just = (x + 2.0, y - 0.8), (x + 2.0, y + 1.6), ["left"]
        elif two:                                       # horizontal 2-pin
            ref_xy, val_xy, just = (x, top - 1.6), (x, bot + 2.2), None
        elif p.lib_id.startswith("Connector:TestPoint"):
            ref_xy, val_xy, just = (x + 1.5, y - 3.5), (x + 1.5, y - 1.8), ["left"]
        else:
            ref_xy, val_xy, just = (x, top - 1.5), (x, bot + 2.5), None
        if p.lib_id.startswith("GeoSpring") or p.lib_id.startswith("JLC-MCP-MCUs"):
            val_xy = (x, bot + 2.5)
        self.symbol(p.lib_id, ref, p.value, x, y, rot, mirror, pins, p.fp or "",
                    p.lcsc, p.dnp, p.in_bom, p.desc, ref_xy, val_xy, just=just,
                    frot=rot % 180, fsize=1.0 if two else 1.27)


def on_seg(q, a, b):
    (qx, qy), (ax, ay), (bx, by) = q, a, b
    if abs(ax - bx) < 1e-6 and abs(qx - ax) < 0.01:
        return min(ay, by) + 0.01 < qy < max(ay, by) - 0.01
    if abs(ay - by) < 1e-6 and abs(qy - ay) < 0.01:
        return min(ax, bx) + 0.01 < qx < max(ax, bx) - 0.01
    return False


def sch_file(file_uuid, paper, lib_ids, items, title, page_title, extra=None):
    libs = [S("lib_symbols")] + [embed(l) for l in sorted(lib_ids)]
    tb = [S("title_block"), [S("title"), title], [S("date"), "2026-12-06"],
          [S("rev"), "A"], [S("company"), "GeoSpring HA Adapter"],
          [S("comment"), 1, page_title]]
    node = [S("kicad_sch"), [S("version"), S(VERSION)], [S("generator"), "eeschema"],
            [S("generator_version"), "9.0"], [S("uuid"), file_uuid],
            [S("paper"), paper], tb, libs] + items + (extra or [])
    node.append([S("embedded_fonts"), S("no")])
    return node


def main():
    fix_jlc_libs()
    write_custom_lib()
    sheets = [f() for f in LAYOUTS]
    placed = [r for s in sheets for r in s.place_]
    missing = set(BY_REF) - set(placed)
    dup = {r for r in placed if placed.count(r) > 1}
    if missing or dup:
        raise SystemExit(f"unplaced {sorted(missing)} duplicated {sorted(dup)}")
    # nets on more than one sheet use global labels
    where = {}
    for s in sheets:
        for ref in s.place_:
            for net in BY_REF[ref].pins.values():
                where.setdefault(net, set()).add(s.key)
    for s in sheets:
        for net, _ in s.flags:
            where.setdefault(net, set()).add(s.key)
    global_nets = {net for net, ks in where.items() if len(ks) > 1}

    for old in ("power", "usb_ui", "bus"):
        fp = os.path.join(KDIR, f"{old}.kicad_sch")
        if os.path.exists(fp):
            os.remove(fp)
    root_uuid = uid("root")
    sheet_nodes = []
    for i, s in enumerate(sheets):
        sheet_uuid = uid("sheet", s.key)
        page = i + 2
        em = Emitter(s, f"/{root_uuid}/{sheet_uuid}", page, global_nets)
        em.run()
        node = sch_file(uid("file", s.key), s.paper, em.lib_ids, em.items,
                        "GeoSpring HA Adapter", s.title)
        path = os.path.join(KDIR, f"{s.key}.kicad_sch")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(dump(node) + "\n")
        sx, sy = 30 + (i % 3) * 80, 70 + (i // 3) * 50
        sheet_nodes.append(
            [S("sheet"), [S("at"), n(sx), n(sy)], [S("size"), n(60), n(25)],
             [S("exclude_from_sim"), S("no")], [S("in_bom"), S("yes")],
             [S("on_board"), S("yes")], [S("dnp"), S("no")],
             [S("fields_autoplaced"), S("yes")],
             [S("stroke"), [S("width"), n(0.1524)], [S("type"), S("solid")]],
             [S("fill"), [S("color"), 0, 0, 0, n(0.0)]],
             [S("uuid"), sheet_uuid],
             prop("Sheetname", s.title, sx, sy - 0.7, justify=["left", "bottom"]),
             prop("Sheetfile", f"{s.key}.kicad_sch", sx, sy + 25.6, justify=["left", "top"]),
             [S("instances"), [S("project"), PROJECT,
                               [S("path"), f"/{root_uuid}", [S("page"), str(page)]]]]])
        print(f"wrote {path}")
    notes = []
    for i, (t, size) in enumerate([
            ("GeoSpring HA Adapter, rev A", 4.0),
            ("GE GEA3 (RJ45) to ESP32-C6 for Home Assistant. GEA2 parts are DNP in rev A.", 2.0),
            ("Power: USB-C or appliance (RJ45 pins 1/3) -> TPS2121 mux -> VSYS -> 3V3 buck, 5V_BUS LDO.", 1.6),
            ("Netlist source: tools/sch_parts.py. Values: docs/design-calcs.md.", 1.6)]):
        notes.append([S("text"), t, [S("exclude_from_sim"), S("no")],
                      [S("at"), n(30), n(30 + i * 7), n(0)],
                      [S("effects"), [S("font"), [S("size"), n(size), n(size)]],
                       [S("justify"), S("left"), S("bottom")]],
                      [S("uuid"), uid("root-txt", i)]])
    root = sch_file(root_uuid, "A4", set(), notes + sheet_nodes, "GeoSpring HA Adapter",
                    "Top level",
                    extra=[[S("sheet_instances"), [S("path"), "/", [S("page"), "1"]]]])
    path = os.path.join(KDIR, f"{PROJECT}.kicad_sch")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(dump(root) + "\n")
    print("wrote", path)


if __name__ == "__main__":
    main()
