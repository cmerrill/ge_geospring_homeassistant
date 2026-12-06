"""Netlist for the GeoSpring HA adapter: the source of truth.

Each Part maps every symbol pin number to a net name ("~" = no connect).
tools/gen_sch.py draws these parts; tools/check_netlist.py compares the
KiCad netlist against a baseline.
"""

NC = "~"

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


def J(name):
    return "JLC-MCP-" + name


def G(name):
    return "GeoSpring:" + name


ESP_GND = [1, 2, 11, 14] + list(range(36, 62))
ESP_NC = [4, 7, 21, 32, 33, 34, 35]


def esp32_pins():
    m = {"3": "3V3", "8": "EN", "12": "VIN_SENSE", "13": "PWR_SRC",
         "5": "LED_STATUS", "6": "LED_BUS", "9": NC, "10": NC, "15": NC,
         "16": NC, "17": "USB_DN", "18": "USB_DP", "19": NC, "20": NC,
         "22": "IO8", "23": "BOOT", "24": NC, "25": "GEA3_TX", "26": "GEA3_RX",
         "27": "GEA2_TX", "28": "GEA2_RX", "29": NC, "30": "U0RXD",
         "31": "U0TXD"}
    for p in ESP_NC:
        m[str(p)] = NC
    for p in ESP_GND:
        m[str(p)] = "GND"
    return m


SOT23_3A = "JLC-MCP:SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR"
SOT23_6 = "JLC-MCP:SOT-23-6_L2.9-W1.6-P0.95-LS2.8-BR"
SOT23_5 = "JLC-MCP:SOT-23-5_L3.0-W1.7-P0.95-LS2.8-BR"
SWFP = "JLC-MCP:SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5"

PARTS = [
    # ---- Appliance input and power mux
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
    Part("U1", G("TPS2121"), "TPS2121RUXR",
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
    # ---- Regulators
    Part("U2", G("TPS62933"), "TPS62933DRLR",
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
    Part("U3", G("HT7550"), "HT7550-1",
         {"2": "VSYS", "3": "5V_BUS", "1": "GND"},
         "JLC-MCP:SOT-89_L4.5-W2.5-P1.50-LS4.2-BR", "C347189"),
    C("C12", "1uF", "VSYS", "GND"),
    C("C13", "10uF", "5V_BUS", "GND"),
    C("C14", "100nF", "5V_BUS", "GND"),
    # ---- MCU, UI
    Part("U4", G("ESP32-C6-MINI-1U"), "ESP32-C6-MINI-1U-H4", esp32_pins(),
         "JLC-MCP:WIFIM-SMD_61P-L13.2-W12.5-P0.80", "C20627095"),
    C("C15", "22uF", "3V3", "GND"),
    C("C16", "10uF", "3V3", "GND"),
    C("C17", "100nF", "3V3", "GND"),
    R("R11", "10k", "3V3", "EN"),
    C("C18", "1uF", "EN", "GND"),
    R("R12", "10k", "3V3", "IO8"),
    R("R15", "1k", "LED_STATUS", "LED_R_A"),
    Part("D4", "Device:LED", "Red", {"2": "LED_R_A", "1": "GND"}, LED0603, "C2286"),
    R("R16", "1k", "LED_BUS", "LED_G_A"),
    Part("D5", "Device:LED", "Green", {"2": "LED_G_A", "1": "GND"}, LED0603, "C12624"),
    Part("SW1", J("ICs:TS-1187A-B-A-B"), "RESET",
         {"1": "EN", "2": "EN", "3": "GND", "4": "GND"}, SWFP, "C318884"),
    Part("SW2", J("ICs:TS-1187A-B-A-B"), "BOOT",
         {"1": "BOOT", "2": "BOOT", "3": "GND", "4": "GND"}, SWFP, "C318884"),
    Part("TP1", "Connector:TestPoint", "U0TXD", {"1": "U0TXD"}, TPFP, in_bom=False),
    Part("TP2", "Connector:TestPoint", "U0RXD", {"1": "U0RXD"}, TPFP, in_bom=False),
    Part("TP3", "Connector:TestPoint", "3V3", {"1": "3V3"}, TPFP, in_bom=False),
    Part("TP4", "Connector:TestPoint", "GND", {"1": "GND"}, TPFP, in_bom=False),
    # ---- USB
    Part("J2", J("Connectors:TYPE-C-31-M-12"), "TYPE-C-31-M-12",
         {"A4B9": "VBUS", "B4A9": "VBUS", "A5": "CC1", "B5": "CC2",
          "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DN", "B7": "USB_DN",
          "A8": NC, "B8": NC, "A1B12": "GND", "B1A12": "GND",
          "1": "GND", "2": "GND", "3": "GND", "4": "GND"},
         "JLC-MCP:USB-C_SMD-TYPE-C-31-M-12_1", "C165948"),
    R("R13", "5.1k", "CC1", "GND"),
    R("R14", "5.1k", "CC2", "GND"),
    Part("U5", G("USBLC6-2SC6"), "USBLC6-2SC6",
         {"1": "USB_DN", "6": "USB_DN", "3": "USB_DP", "4": "USB_DP",
          "5": "VBUS", "2": "GND"},
         "JLC-MCP:SOT-23-6_L2.9-W1.6-P0.95-LS2.8-BL", "C2687116"),
    C("C19", "10uF", "VBUS", "GND"),
    C("C20", "100nF", "VBUS", "GND"),
    # ---- Appliance port, GEA3
    Part("J1", J("Connectors:R-RJ45R08P-A004"), "RJ45",
         {"1": "RJ_P1", "2": NC, "3": "RJ_P3", "4": "GEA3_RX_J",
          "5": "GEA3_TX_J", "6": NC, "7": "GEA2_J", "8": "GND"},
         "JLC-MCP:RJ45-TH_R-RJ45R08P-A004", "C385834"),
    Part("U6", "Power_Protection:SRV05-4", "SRV05-4",
         {"1": "GEA3_RX_J", "3": "GEA3_TX_J", "4": "GEA2_J", "6": NC,
          "5": "5V_BUS", "2": "GND"},
         SOT23_6, "C85364"),  # JLC-native footprint: CPL rotation needs no offset
    R("R17", "10k", "3V3", "GEA3_TX"),
    Part("U7", G("SN74LVC1T45"), "SN74LVC1T45",
         {"1": "3V3", "3": "GEA3_TX", "5": "3V3", "6": "5V_BUS",
          "4": "GEA3_TX_5V", "2": "GND"}, SOT23_6, "C7843"),
    C("C21", "100nF", "3V3", "GND"),
    C("C22", "100nF", "5V_BUS", "GND"),
    Part("D6", J("Diodes:BAV99_215"), "BAV99",
         {"3": "GEA3_TX_5V", "1": "GND", "2": "5V_BUS"}, SOT23_3A, "C2500"),
    R("R18", "100", "GEA3_TX_5V", "GEA3_TX_J"),
    R("R19", "100", "GEA3_RX_J", "GEA3_RX_5V"),
    R("R20", "10k", "5V_BUS", "GEA3_RX_5V"),
    Part("D7", J("Diodes:BAV99_215"), "BAV99",
         {"3": "GEA3_RX_5V", "1": "GND", "2": "5V_BUS"}, SOT23_3A, "C2500"),
    Part("U8", G("SN74LVC1T45"), "SN74LVC1T45",
         {"1": "3V3", "3": "GEA3_RX", "5": "GND", "6": "5V_BUS",
          "4": "GEA3_RX_5V", "2": "GND"}, SOT23_6, "C7843"),
    C("C23", "100nF", "3V3", "GND"),
    C("C24", "100nF", "5V_BUS", "GND"),
    # ---- GEA2 (DNP in rev A)
    R("R21", "10k", "3V3", "GEA2_TX", dnp=True),
    Part("U9", G("SN74LVC1G07"), "SN74LVC1G07",
         {"2": "GEA2_TX", "4": "GEA2_DRV", "5": "3V3", "1": NC, "3": "GND"},
         SOT23_5, "C7829", dnp=True),
    C("C25", "100nF", "3V3", "GND", dnp=True),
    Part("Q1", J("Transistors:DTA143XCA"), "DTA143X",
         {"1": "GEA2_DRV", "2": "5V_BUS", "3": "GEA2_BUS"},
         "JLC-MCP:SOT-23-3_L2.9-W1.6-P1.90-LS2.8-BR", "C2910198", dnp=True,
         desc="PNP with bias resistors. Pin 2 is the emitter (to 5V_BUS)."),
    R("R22", "22k", "GEA2_BUS", "GND", dnp=True),
    Part("D8", J("Diodes:BAV99_215"), "BAV99",
         {"3": "GEA2_BUS", "1": "GND", "2": "5V_BUS"}, SOT23_3A, "C2500", dnp=True),
    R("R23", "120", "GEA2_BUS", "GEA2_J", dnp=True),
    C("C26", "100pF", "GEA2_J", "GND", dnp=True),
    R("R24", "47k", "GEA2_BUS", "GEA2_RX_IN", dnp=True),
    Part("U10", G("SN74LVC1G14"), "SN74LVC1G14",
         {"2": "GEA2_RX_IN", "4": "GEA2_RX", "5": "3V3", "1": NC, "3": "GND"},
         SOT23_5, "C7835", dnp=True),
    C("C27", "100nF", "3V3", "GND", dnp=True),
]

BY_REF = {p.ref: p for p in PARTS}
assert len(BY_REF) == len(PARTS), "duplicate refs"


# --------------------------------------------------------------------------
# Custom symbols (GeoSpring library). Pin entries: (numbers, name, type).
# "1,8" stacks pins at one point; extra numbers are hidden passive pins.
# --------------------------------------------------------------------------
def _stack(nums):
    return ",".join(str(x) for x in nums)


CUSTOM = {
    "TPS2121": dict(
        w=7.62, fp="JLC-MCP:VQFN-HR-12_L2.5-W2.0-P0.50-BL",
        left=[("2", "IN2", "power_in"), ("4", "OV2", "passive"), ("3", "CP2", "passive"),
              None, ("7", "IN1", "power_in"), ("6", "PR1", "passive"),
              ("5", "OV1", "passive")],
        right=[("1,8", "OUT", "passive"), None, ("9", "ST", "passive"),
               ("10", "ILM", "passive"), ("11", "SS", "passive")],
        bottom=[("12", "GND", "power_in")]),
    "TPS62933": dict(
        w=7.62, fp="JLC-MCP:SOT-583-8_L2.1-W1.2-P0.50-LS1.6-BR",
        left=[("3", "VIN", "power_in"), ("2", "EN", "passive"), ("1", "RT", "passive"),
              None, ("7", "SS", "passive")],
        right=[("6", "BST", "passive"), ("5", "SW", "passive"), None,
               ("8", "FB", "passive")],
        bottom=[("4", "GND", "power_in")]),
    "HT7550": dict(
        w=7.62, minh=5.08, fp="JLC-MCP:SOT-89_L4.5-W2.5-P1.50-LS4.2-BR",
        left=[("2", "VIN", "power_in")], right=[("3", "VOUT", "power_out")],
        bottom=[("1", "GND", "power_in")]),
    "SN74LVC1T45": dict(
        w=7.62, minh=7.62, fp=SOT23_6,
        left=[("4", "B", "passive")],
        right=[("3", "A", "passive"), None, ("5", "DIR", "passive")],
        top=[("6", "VCCB", "power_in"), ("1", "VCCA", "power_in")],
        bottom=[("2", "GND", "power_in")]),
    "SN74LVC1G07": dict(
        w=7.62, minh=5.08, fp=SOT23_5,
        left=[("2", "A", "passive"), ("1", "NC", "passive")],
        right=[("4", "Y", "passive")],
        top=[("5", "VCC", "power_in")], bottom=[("3", "GND", "power_in")]),
    "SN74LVC1G14": dict(
        w=7.62, minh=5.08, fp=SOT23_5,
        left=[("2", "A", "passive"), ("1", "NC", "passive")],
        right=[("4", "Y", "passive")],
        top=[("5", "VCC", "power_in")], bottom=[("3", "GND", "power_in")]),
    "USBLC6-2SC6": dict(
        w=7.62, fp="JLC-MCP:SOT-23-6_L2.9-W1.6-P0.95-LS2.8-BL",
        left=[("1", "I/O1", "passive"), None, ("3", "I/O2", "passive")],
        right=[("6", "I/O1", "passive"), None, ("4", "I/O2", "passive")],
        top=[("5", "VBUS", "passive")], bottom=[("2", "GND", "power_in")]),
    "ESP32-C6-MINI-1U": dict(
        w=12.7, fp="JLC-MCP:WIFIM-SMD_61P-L13.2-W12.5-P0.80",
        left=[("3", "3V3", "power_in"), ("8", "EN", "passive"), None,
              ("12", "IO0", "passive"), ("13", "IO1", "passive"),
              ("5", "IO2", "passive"), ("6", "IO3", "passive"),
              ("9", "IO4", "passive"), ("10", "IO5", "passive"),
              ("15", "IO6", "passive"), ("16", "IO7", "passive"),
              ("22", "IO8", "passive"), ("23", "IO9", "passive")],
        right=[("17", "IO12/USB_D-", "passive"), ("18", "IO13/USB_D+", "passive"),
               ("19", "IO14", "passive"), ("20", "IO15", "passive"), None,
               ("24", "IO18", "passive"), ("25", "IO19", "passive"),
               ("26", "IO20", "passive"), ("27", "IO21", "passive"),
               ("28", "IO22", "passive"), ("29", "IO23", "passive"), None,
               ("30", "RXD0/IO17", "passive"), ("31", "TXD0/IO16", "passive")],
        bottom=[(_stack(ESP_GND), "GND", "power_in"), (_stack(ESP_NC), "NC", "no_connect")]),
}
