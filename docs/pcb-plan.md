# PCB plan and layout — rev A (Phases 6–7, 4-layer)

Status: **routed, DRC clean, ready for review**. Board: `hw/kicad/geospring_adapter.kicad_pcb`.
Rebuild it with `bash tools/route_pcb.sh` (placement → autoroute → DRC).
The PCB–enclosure contract is `docs/ee-me-interface.md`.

## 1. Board

| Item | Value |
|---|---|
| Size | 44 × 34 mm, 1.5 mm corner radius (was 56 × 44 mm, −39 % area) |
| Stackup | 4 layers, JLC04161H-7628, 1.6 mm, 1 oz outer / 0.5 oz inner (see 1.1) |
| Parts side | Top only (Economic PCBA). RJ45 J1 is THT. Test pads TP1–TP4 are bare pads on the bottom |
| Mounting | 3 × M3, Ø3.3 NPTH: H1 (41.6, 2.6), H2 (2.6, 17.5), H3 (19.5, 31.4). Ø7.0 no signal copper, Ø7.5 no parts (hole courtyard) |
| Tooling | 2 × JLC tooling holes, Ø1.152 NPTH, mask +0.148: TH1 (1.6, 1.7), TH2 (31.0, 16.9). Ø2.15 copper keep-out on all layers |

### 1.1 Stackup and plane assignment

| Layer | Thickness | Use |
|---|---|---|
| F.Cu | 35 µm | Signals, short power stubs, GND pour |
| prepreg 7628 | 0.2104 mm | |
| In1.Cu | 15 µm | **Solid GND** (reference for all top signals and USB) |
| core | 1.065 mm | |
| In2.Cu | 15 µm | **Power planes**, split into regions (below) |
| prepreg 7628 | 0.2104 mm | |
| B.Cu | 35 µm | Signals, GND pour |

In2 regions (`IN2_REGIONS` in `tools/gen_pcb.py`):

| Region | Net | Area | Serves |
|---|---|---|---|
| Remainder of the board | +3V3 | Module, switches, left column, top band, buck output | U4, LEDs, U7/U8 A side, pull-ups, L1/C10 |
| Below module, centre | VSYS | x 8.3–21.9, y 17–34 (stepped; not under L1/C10) | Mux output, buck input (U2, C6, C7), LDO input (U3), C5, C12 |
| Above J2 | VBUS | x 0.3–11.6, y > 22.7 | J2, U5, C19, C20 |
| Between the diodes and J1 | VIN_APP | x 15.5–27, y > 20.2 (stepped) | D1–D3, C1, C2, dividers |
| Right half, under J1 | 5V_BUS | x > 18.3 (stepped), y > 7.8 | LDO output, U6, U7/U8 B side, D6/D7, GEA2 |

Each +3V3 zone is the board rectangle minus the other regions, so no
+3V3 island sits inside another region. A pad reaches its plane through a
tap via next to the pad (no via-in-pad).

## 2. Placement

```
 +--TH1-------------------------------------------------+
 | C15  [ ESP32-C6-MINI-1U ]   SW1     SW2    C16    H1 |
 | C17   W.FL top-left         RESET   BOOT   C11       |
 | LEDs                         EN RC                    |
 | D4                      U7  D6 R18   U10 U9 (GEA2 DNP)|
 | D5                      U8  D7 R19   R21-24  Q1       |
 |  H2   buck U2 L1 C10              TH2  U6   D8      |
 |       U1 mux    LDO U3     C13 C1  +-----------------+|
 | U5 ESD  R/C array  dividers D1 D2  |                 ||
 | [USB-C J2]         H3      D3      |    RJ45 J1      ||
 +------------------------------------+-----------------+-+
              cables exit the front (bottom) edge
```

- **Connectors.** J2 (USB-C) at the left and J1 (RJ45) at the right of the
  front edge. Both faces are flush with the edge.
- **Module.** U4 is at the top-left corner, at the back edge. The W.FL
  connector is at its top-left corner and the cable leaves toward the
  antenna bay behind the back edge. No part sits between W.FL and the edge.
- **Module support.** 3V3 caps C15/C17 and the LED resistors are in a
  column left of the module, next to the 3V3 and LED pins. The LEDs D4/D5
  are in the same column (2.4 mm pitch, for the two-cell light guide).
- **UI.** RESET and BOOT sit right of the module, ≥ 4.5 mm from any part
  over 1.5 mm tall. EN pull-up R11 and cap C18 are under RESET.
- **3V3 buck.** Under the module: U2, Cin C7/C6 below its VIN/GND pins, BST
  cap C8 above, L1 to the right of the SW pin, output cap C10 next to L1.
- **USB.** ESD U5 sits directly above the J2 pins, CC resistors R13/R14
  beside it, VBUS caps C19/C20 at the ends.
- **Power mux.** U1 (rotated 90°) sits below the buck. R8, R7 and C4 stand
  directly under its PWR_SRC, ILM and MUX_SS pins. C12, R2 and C3 form a
  second row. The PR1/OV2 dividers (R3–R6) and R1 form a row to the right.
  These three U1 links are locked pre-routes (`PREROUTE` in `gen_pcb.py`).
- **LDO.** U3 between the mux and the bus parts, so 5V_BUS is short.
- **Input.** D1/D2 (rectifier) stand next to J1. TVS D3, C1 and C2 are
  next to them, inside the VIN_APP plane region.
- **GEA3.** Two rows (TX: U7, D6, R17, R18; RX: U8, D7, R19, R20) run from
  the module bus pins toward J1. ESD array U6 sits just above the J1 pins.
- **GEA2 (DNP).** Right of the GEA3 rows, under H1. The GEA2_BUS node of
  R22–R24 is a locked pre-route (dense 0402 grid).

## 3. Reference layouts followed

| Block | Reference | What was applied |
|---|---|---|
| 3V3 buck U2 | TI TPS62933 datasheet SLUSEA4D §12.1 *Layout Guidelines* | IC, L, Cin, Cout on the top layer. 100 nF C7 directly across VIN/GND pins, 10 µF C6 next to it: small input loop. SW pin → L1 short. BST cap C8 next to the BST/SW pins. FB divider R9/R10 and SS cap C9 at the FB/SS end, away from SW and L1. Vias into the VSYS and GND planes at the caps |
| Power mux U1 | TI TPS2121 datasheet SLVSEA3F §12 | Short, wide input/output; tap vias to the VSYS plane at the output pins and cap |
| ESP32 module U4 | Espressif ESP32-C6-MINI-1U datasheet §11 (land pattern), ESP32-C6 HW design guidelines (module placement, USB) | JLC footprint (matches §11). Module at a board edge, W.FL toward the edge. Solid GND on In1 under the module and USB; GND pours and stitching around. USB D+/D− as a pair, few vias, over the unbroken In1 GND |
| USB ESD U5 | ST USBLC6-2SC6 datasheet (no layout section) + Espressif HWDG §USB; general ESD practice | U5 between J2 and the module, flow-through, ≈ 3 mm from the J2 pins. GND pin via straight to In1 |
| Bus ESD U6 | ProTek SRV05-4 datasheet (land pattern only, no layout section); general ESD practice | U6 directly above the J1 pins; GND via to In1 |
| Level shifters U7/U8 | TI SN74LVC1T45 datasheet in `datasheets/` has no layout section; general bypass practice | 100 nF on each VCC pin, next to the pin |
| LDO U3 | Holtek HT7550 datasheet (no layout section); general LDO practice | C12 on VSYS, C13/C14 on 5V_BUS next to the output pin |

## 4. Rules and net classes

| Rule | Value | Note |
|---|---|---|
| Clearance | 0.15 mm (power classes 0.2 mm) | JLC 4-layer: 0.09 mm min |
| Signal track | 0.2 mm | |
| Power tracks | VIN_APP, VBUS, VSYS, SW, RJ_P1/P3 0.5 mm; +3V3, 5V_BUS, GND 0.4 mm | Short stubs; the planes carry the current |
| Via | 0.6 / 0.3 mm | JLC min 0.45 / 0.2 mm |
| Via in pad | None | Router keeps vias 0.1 mm off same-net pads |
| Edge clearance | 0.3 mm | Pads ≥ 0.5 mm from the edge, except J1/J2 (`gen_pcb.py` check) |
| Part spacing | Courtyards do not overlap | Gives ≥ 0.4 mm body gaps: meets JLC's minimum-spacing table |
| USB D+/D− | Pair, 0.2 / 0.25 mm | Full speed, no impedance control needed |

## 5. Routing result

| Item | Result |
|---|---|
| Nets | 40/40 single-ended routed, 219/219 multi-point pads connected, USB pair routed as a pair |
| Tracks | F.Cu 344 mm, B.Cu 274 mm. In1/In2 carry no tracks (planes only) |
| Vias | 151 (0.6/0.3 mm), of which 53 GND. 45 are GND stitching vias from `tools/stitch_gnd.py` |
| Pre-routes | 5 locked tracks: U1 PWR_SRC/ILM/MUX_SS to R8/R7/C4; GEA2_BUS at R22–R24 |
| DRC | `kicad-cli pcb drc --schematic-parity --severity-all`: 0 violations, 0 unconnected, 0 parity issues |
| Netlist | `tools/check_netlist.py` against the Phase 5 baseline: 0 differences (79 parts) |
| Pad to edge | ≥ 0.52 mm (except J1/J2) |

The router result can change from run to run on this dense board.
`tools/route_pcb.sh` repeats routing until DRC is clean (up to 8 attempts).
Each F/B GND pour fragment gets a stitching via. One 0.4 mm² island near
J1 pin 8 (no pads) is too small for a via; KiCad does not flag it.

## 6. Changes made during layout

- **2 → 4 layers** (user request). Requirement P-6 updated.
- **Board 56 × 44 → 44 × 34 mm.** Blocks are dense clusters.
- **Holes.** 3 × M2 → 3 × M3 Ø3.3 NPTH, at ME's positions. Tooling holes added (JLC Economic PCBA).
- **Footprints.** New project library `geospring.pretty`: M3 hole (Ø7.5 courtyard = part keep-out) and JLC tooling hole. J1 silk at the front edge removed from the project copy (it ran past the board corner).
- **ESP32 NC pins, USB-C silk, antenna connector:** as in the 2-layer draft (no change).
- **Schematic connectivity:** unchanged (`tools/check_netlist.py` against the Phase 5 baseline).

## 7. Open points for review

- The routing is automatic. It is clean but not hand-polished. Plane tap
  stubs are 0.2 mm; the planes carry the current.
- TH2 sits between the bus parts and J1, not in a board corner (both front corners hold connectors).
- The inner layers are 0.5 oz. The planes carry < 0.5 A, so this is ample.
- The W.FL position in the interface doc is from the module 3D model (±0.3 mm).
- USBLC6, SRV05-4, HT7550 and SN74LVC1T45 have no vendor layout section.
  General practice was used (section 3).
