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
| Mounting | 3 × M3, Ø3.3 NPTH: H1 (41.6, 2.6), H2 (2.6, 17.5), H3 (19.5, 31.4). Ø7.0 no signal copper, Ø7.5 no parts (hole courtyard). In2 is GND within Ø8.4 (see 1.1) |
| Tooling | 2 × JLC tooling holes, Ø1.152 NPTH, mask +0.148: TH1 (1.6, 1.7), TH2 (31.0, 16.9). Ø2.15 copper keep-out on all layers |

### 1.1 Stackup and plane assignment

| Layer | Thickness | Use |
|---|---|---|
| F.Cu | 35 µm | Signals, short power stubs, GND pour |
| prepreg 7628 | 0.2104 mm | |
| In1.Cu | 15 µm | **Solid GND** (reference for all F.Cu signals) |
| core | 1.065 mm | |
| In2.Cu | 15 µm | **Power planes**, split into regions (below) |
| prepreg 7628 | 0.2104 mm | |
| B.Cu | 35 µm | Signals, GND pour |

In2 regions (`IN2_REGIONS` in `tools/gen_pcb.py`):

| Region | Net | Area | Serves |
|---|---|---|---|
| Remainder of the board | +3V3 | Module, switches, left column, top band, buck output | U4, LEDs, U7/U8 A side, pull-ups, L1/C10 |
| Below module, centre | VSYS | x 8.3–21.9, y 17–34 (stepped; not under L1/C10) | Mux output, buck input (U2, C6, C7), LDO input (U3), C5, C12 |
| Above J2 | VBUS | x 0.3–11.6, y > 22.7 (to y 22.2 at U5) | J2, U5, C19, C20 |
| Between the diodes and J1 | VIN_APP | x 15.5–27, y > 20.2 (stepped) | D1–D3, C1, C2, dividers |
| Right half, under J1 | 5V_BUS | x > 18.3 (stepped), y > 7.8 | LDO output, U6, U7/U8 B side, D6/D7, GEA2 |

| USB strip | GND | ±1.6 mm around the B.Cu USB section, plus patches at both via pairs | Reference plane for the B.Cu USB pair |
| Hole discs | GND | Ø8.4 mm round H1, H2, H3 | Keeps the power regions away from the screw holes |

**GND round the M3 holes.** The power regions stay out of a Ø8.4 mm disc
round each M3 hole. In2 is GND there. A cracked hole wall or a deep
thread-forming screw then cannot short a power rail. GND there is harmless,
because the screws float, and it improves the return paths. Vias may not
sit inside Ø7.0 mm, so each disc has 2–3 GND vias on a 3.85 mm radius
(`hole_gnd_vias()` in `gen_pcb.py`). They tie the disc to In1 and the
outer pours. At H2 the disc also joins the USB GND strip.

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
| USB D+/D− | Net class `USB_90R`: 0.33 mm width, 0.20 mm gap | ~90 Ω differential, see 5.1. Custom rules in `geospring_adapter.kicad_dru`: coupled gap 0.18–0.22 mm on B.Cu, width 0.2–0.34 mm, uncoupled ≤ 13 mm |

## 5. Routing result

| Item | Result |
|---|---|
| Nets | Autorouter: 36/36 single-ended, 108/108 multi-point pads. The rest is pre-routed |
| Tracks | F.Cu 328 mm, B.Cu 299 mm. In1/In2 carry no tracks (planes only) |
| Vias | 183 (0.6/0.3 mm; one 0.5 mm VBUS via at U5), of which 91 GND. `tools/stitch_gnd.py` adds 73 GND vias: 1 on the USB flank, 42 next to GND pads, 30 on the grid and in pour fragments |
| Pre-routes | 71 locked track segments (`gen_pcb.py`): the USB pair (5.1); U1 PWR_SRC/ILM/MUX_SS to R8/R7/C4; U1 PR1/OV2 to the divider row via B.Cu; U1 pin 5 GND via; divider middles R3–R4, R5–R6; GEA2_BUS at R22–R24; R9 +3V3 sense (5.1); U6 pin 2 to its GND via |
| Locked vias | 24: USB (4 signal, 4 return, U5 VBUS and GND), U1, dividers, buck GND (10.85, 17.75), U6 GND (35.3, 18.1), 7 hole-disc GND vias |
| DRC | `kicad-cli pcb drc --schematic-parity --severity-all`: 0 violations, 0 unconnected, 0 parity issues |
| Netlist | `tools/check_netlist.py` against the Phase 5 baseline: 0 differences (79 parts) |
| Pad to edge | ≥ 0.52 mm (except J1/J2) |

The router result can change from run to run on this dense board.
`tools/route_pcb.sh` repeats routing until DRC is clean (up to 8 attempts).
The weak spots (U1, GEA2 grid, USB) are pre-routed, so the result is stable.
Each F/B GND pour fragment gets a stitching via. One 0.4 mm² island near
J1 pin 8 (no pads) is too small for a via; KiCad does not flag it.
`stitch_gnd.py` keeps every via 0.15 mm off every pad (no via-in-pad).
It also removes a router via that sits < 0.25 mm from a same-net via.

### 5.1 USB D+/D− pair

Routed by hand geometry in `usb_pair()` (`tools/gen_pcb.py`), locked.
Measure with `tools/usb_report.py`.

**Impedance.** Target 90 Ω differential, edge-coupled microstrip over a GND
plane. Stackup JLC04161H-7628: F.Cu→In1 prepreg 0.2104 mm, εr 4.4, 35 µm
copper (B.Cu→In2 is the same). Width 0.33 mm, gap 0.20 mm gives 90.4 Ω
(KiCadRoutingTools impedance solver, coupled-microstrip model). The simple
IPC-2141 formula gives 84 Ω for the same geometry; it is known to read low
at s/h < 1. JLC does not test impedance on this order, so ±10–15 % is
expected. USB 2.0 Full Speed (12 Mbit/s) tolerates this easily.

**Path.**

| Section | Layer | Geometry |
|---|---|---|
| J2 rows → U5 pins 1/3 | F.Cu | 0.2 mm. No vias. D+ joins A6–B6 on the edge side of the pad row; D− joins A7–B7 on the inner side |
| U5 pin 1→6, 3→4 | F.Cu | 0.25 mm flow-through under the ESD body |
| U5 pins 6/4 → low via pair | F.Cu | 0.25 mm, mirror-symmetric fan |
| Low via pair → high via pair | B.Cu | **Coupled**: 0.33 / 0.20 mm, 45° bends, over the In2 GND strip |
| High via pair → U4 pins 17/18 | F.Cu | 0.25 mm, 1.1 mm long |

**Via pairs (layer changes).** 2 per net, 4 signal vias in all, each pair
side by side at the same point of the route:
- Low pair at (5.6, 22.0) D− and (6.8, 22.0) D+, just above U5. GND return
  vias at (4.6, 22.0) and (7.8, 22.0).
- High pair at (10.4, 13.7) D− and (11.2, 13.7) D+, under U4 pins 17/18.
  GND return vias at (9.55, 13.7) and (12.05, 13.7).

The coupled section is on B.Cu because the F.Cu path to the module is
blocked by the buck converter and the H2 keep-out. Its adjacent plane (In2)
is GND under the whole B.Cu section (strip ±1.6 mm plus patches that tie it
to the four return vias). In1 stays solid GND. No other signal runs on In2
under the pair. U5 VBUS (pin 5) and GND (pin 2) use their own vias next to
U5, so nothing crosses the pair on F.Cu.

**GND beside the pair (P6).** The B.Cu GND pour on both sides of the
coupled section is continuous: no slivers, pockets or islands.
`gen_pcb.py` places keep-outs along both sides (`USB_FLANK_CL`):
- B.Cu tracks of any net: none from 0.55 to 1.8 mm off the centre line.
- Vias of any net: none from 0.55 to 1.3 mm off the centre line.

Before P6, PWR_SRC (B.Cu) ran 1.1 mm beside D+, and the +3V3 sense line of
R9 dropped through a via 0.3 mm beside D−. Two VSYS tap vias sat 0.3 mm
from D+ between those tracks. That left a pocket and a sliver of pour.
Now PWR_SRC runs ≥ 1.8 mm off the centre line, the VSYS taps sit at
(9.35, 19.15), (8.4, 21.2) and (9.3, 21.0), ≥ 1.75 mm off the centre line.
R9 senses +3V3 through an F.Cu pre-route north to a tap via at (6.2, 14.5),
clear of the pair (the router places that via; see `gen_pcb.py`).

GND stitching: return vias at both via pairs, the H2 disc vias at
(4.53, 20.83), the buck GND via at (10.85, 17.75) and a flank via at
(8.46, 13.69). `stitch_gnd.py` looks for more flank spots 1.65–2.3 mm off
the centre line, but the buck (U2, R9/R10, C6/C7) sits on F.Cu right
above the pair, so most spots are taken.

GND fill within ±2.5 mm of the centre line (`USB_CL`), before → after:
B.Cu 29.1 → 32.7 mm², In2 17.6 → 35.4 mm². Other-net B.Cu track copper in
that band: 2.1 → 0.9 mm² (only the far ends: PWR_SRC at the module, VBUS at U5).

**Result.**

| Leg | D+ | D− | Skew |
|---|---|---|---|
| U5 pin 4/6 → U4 pin 18/17 (coupled section) | 12.716 mm | 12.716 mm | 0.000 mm |
| J2 B-row → U5 pin 3/1 | 1.985 mm | 2.102 mm | 0.117 mm |
| J2 A-row → U5 pin 3/1 | 5.085 mm | 3.102 mm | 1.98 mm |

Vias: 2 per net. Coupled gap 0.20 mm everywhere on B.Cu (DRC rule).
The A-row skew comes from the USB-C row join (D+ loops round the A7 pad).
1.98 mm is about 13 ps. Full Speed allows far more (bit time 83 ns).
The plug uses only one row, so the other row's join is a ≤ 3 mm stub.

### 5.2 Layout review (P6)

Fixed:
- **Via-in-pad.** Grid stitching vias sat on GND pads C15.2, D5.1 and
  U4 pad 55 / TP4. `stitch_gnd.py` now keeps vias 0.15 mm off all pads.
- **GND vias at decoupling caps and ICs.** Many GND pads reached In1 only
  through the pour, 3–7 mm to the next via. `stitch_gnd.py` now puts a
  GND via within 1.5 mm of each top GND pad where one fits (42 vias).
- **Buck input loop.** GND via between U2 pin 4 and C7 (locked). C7 sits
  across VIN/GND; SW → L1 stays short on F.Cu; FB runs west, away from SW.
- **Bus ESD U6.** Pin 2 goes straight to its own GND via (was 2 mm).
- **USB pair.** GND pour beside it (5.1).
- **Router artefacts.** Duplicate stacked vias are removed.

Left as minor:
- U7 pin 2, U8 pin 2 and C21 GND reach a via in 3.5–4.6 mm. They sit
  in solid F.Cu pour; no via fits closer.
- The router narrows some power links at fine-pitch pins: VBUS to 0.15 mm
  at U1 pin 7, +3V3 / VSYS / 5V_BUS / VIN_APP stubs to 0.2 mm, SW to 0.25 mm
  (4.8 mm long). The planes carry the current; each stub is short.
- A few T-joints from the router meet at 30–45° (+3V3 at (21.7, 13.9),
  VSYS at (18.6, 22.5)). Modern etch makes these acid traps harmless.
- RJ_P1 passes 0.26 mm from the J1 Ø3.4 peg hole (rule 0.25 mm).
- Pours stop 0.3 mm from the board edge on all four layers.
- One 0.4 mm² F/B GND island near J1 pin 8 (5).
- D3 (TVS) is 4–5 mm from the J1 pins; its GND via is 1.0 mm away.
- U4 is the -1U (W.FL) module, so there is no PCB antenna keep-out. No
  part sits between the W.FL and the edge.
- 16 silk labels are 0.5–0.6 mm high (section 7).

## 6. 3D model audit

`tools/audit_3d.py` (cadquery, `mech/.venv`) loads each STEP and reports
the body z range and the model-to-pad offset in the footprint frame. The
body bottom of the suspect models was found by slicing the STEP in z.

| Ref | Model | Before | Fix (offset x y z) | After: body z | Datasheet height | Result |
|---|---|---|---|---|---|---|
| J1 | R-RJ45R08P-A004 | body −3.15…9.55, model 0.33 mm off the pads in y | 0.05 −0.75 6.35; part moved 0.37 mm to the edge | 0 … 12.70, pins to −3.45 (1.85 below PCB) | 12.7 | Fixed |
| J2 | TYPE-C-31-M-12 | 0.85 … 4.10 (floated) | 0 −0.975 0 | 0 … 3.25, shell legs 0.85 into PCB | 3.26 | Fixed |
| D1, D2 | B5819W (SOD-123) | −0.60 … 0.85 | 0 0 0.6 | 0 … 1.45 | 1.35 max | Fixed (model 0.1 tall) |
| D3 | SMF15A (SOD-123F) | −0.21 … 1.10 | 0 0.007 0.21 | 0 … 1.31 | ≈1.1 | Fixed (model 0.2 tall) |
| D6, D7, D8 | SOT-23 (DTA143XCA model) | xy offset −861 / 843 mm (off the board) | 0 0 0 | 0.1 … 1.10 | 1.1 | Fixed |
| L1 | FTC252012S | −1.16 … 0.05 (inside PCB) | 0 0 1.16 | 0 … 1.21 | 1.2 | Fixed |
| U2 | TPS62933 (SOT-583) | −0.14 … 0.45 | 0 0 0.14 | 0 … 0.59 | 0.6 | Fixed |
| U5 | USBLC6-2SC6 | xy 0.84 / 0.97 mm off the pads | 0 0 0 | 0.1 … 1.60 | 1.45 | Fixed |
| U4 | ESP32-C6-MINI-1U | 0 … 2.40 | — | 0 … 2.40 | 2.4 | OK (body 0.65 mm off the pad centre by design) |
| SW1, SW2 | TS-1187A | 0 … 1.50 | — | 0 … 1.50 | 1.5 | OK |
| U1 | TPS2121 (QFN) | 0 … 1.00 | — | 0 … 1.00 | 1.0 | OK |
| U3 | HT7550 (SOT-89) | 0 … 1.51 | — | 0 … 1.51 | 1.5 | OK (tab makes the pad centre 0.3 mm off) |
| U6–U10, Q1 | SOT-23-x | 0.1 … 1.1–1.6 | — | same | ≤ 1.45 | OK (0.1 mm standoff) |
| D4, D5, R, C | KiCad library | 0 … ≤ 1.25 | — | same | — | OK |

All offsets are in the project footprint copies in
`hw/kicad/libraries/footprints/JLC-MCP.pretty/`.

## 7. Silkscreen and review views

**Reference labels.** `tools/silk_refs.py` runs after routing (step 5 of
`tools/route_pcb.sh`). It puts each top part's reference on F.SilkS. The
F.Fab reference stays. Rules:

- Text is 0.7 mm high with a 0.12 mm stroke. Where that does not fit, it
  falls back to 0.6 / 0.12 mm, then 0.5 / 0.1 mm. JLC guarantees legibility
  only from 0.8 mm / 0.15 mm. Treat 0.5–0.6 mm labels as small but readable.
- Each label sits within 2 mm of its own part body. Its centre is nearer
  its own body than any other body.
- Labels keep 0.15 mm from pads (1.0 mm from connector pads, where the 3D
  pin tails overhang), 0.1 mm from other silk, 0.3 mm from other labels,
  and 0.4 mm from the board edge. They never sit on a part body.
- Labels may cross vias. All vias are tented on both sides (docs/fab.md).
- LEDs, buttons and connectors are labelled first. Then the most
  constrained part goes first. Horizontal text is preferred.
- No part moved, no copper changed and no footprint silk changed for labels.
- DNP GEA2 parts keep their labels.

Result: 68 of 75 top parts have a silk label. 52 are 0.7 mm.
7 are 0.6 mm: C16 C25 C27 D5 R12 R17 U7.
9 are 0.5 mm: C3 C15 C17 C18 C22 D2 R6 R11 R16.

Omitted (no free spot next to the part; their F.Fab labels remain):

| Ref | Why |
|---|---|
| D4 (red LED) | Boxed in by D5, R15, U4 and the board edge. The gap to U4's silk is 0.45 mm. |
| R15, R7, R10 | 0402 parts packed between other parts; every free spot is nearer a neighbour. |
| C8, C20 | Same. |
| R22 | GEA2 (DNP), between R23/R24 and C26. |

D4 could get a label if the frame line below it were trimmed. That makes the
footprint differ from the library and DRC warns. So the frame stays.

**Review views.** `bash tools/render_pcb.sh` regenerates every file in
`docs/review/pcb/`. All views are seen from the top. None is mirrored:

- `top.svg`, `bottom.svg`, `in1_gnd.svg`, `in2_power.svg`: layer views
  from the top. Bottom silk text reads backwards (X-ray view). That is
  correct.
- `3d_bottom.png`: KiCad renders the underside, then the script flips it
  left-right. Each part is at the same x, y as in `3d_top.png`.

## 8. Changes made during layout

- **2 → 4 layers** (user request). Requirement P-6 updated.
- **Board 56 × 44 → 44 × 34 mm.** Blocks are dense clusters.
- **Holes.** 3 × M2 → 3 × M3 Ø3.3 NPTH, at ME's positions. Tooling holes added (JLC Economic PCBA).
- **Footprints.** New project library `geospring.pretty`: M3 hole (Ø7.5 courtyard = part keep-out) and JLC tooling hole. J1 silk at the front edge removed from the project copy (it ran past the board corner).
- **ESP32 NC pins, USB-C silk, antenna connector:** as in the 2-layer draft (no change).
- **3D models (P4).** Model offsets fixed (section 6). J1 moved 0.37 mm toward the front edge so its mouth stays flush.
- **USB (P4).** USB pair re-done as a ~90 Ω coupled pair with two symmetric via pairs (section 5.1).
- **Silk labels and tenting (P5).** Reference labels on F.SilkS (section 7). Every via is tented front and back; `tools/fab.py` checks it.
- **USB GND and review (P6).** Continuous GND beside the USB pair (5.1). In2 GND discs round the M3 holes (1.1). Layout review fixes (5.2). Full re-route with `tools/route_pcb.sh`.
- **Schematic connectivity:** unchanged (`tools/check_netlist.py` against the Phase 5 baseline).

## 9. Open points for review

- J1 pin/peg alignment of the model was checked by slicing, not against the
  datasheet drawing (no PDF tool here). Pins and pegs agree with the pads after the fix.
- USB impedance is not controlled by JLC on this order (see 5.1).
- The routing is automatic. It is clean but not hand-polished. Plane tap
  stubs are 0.2 mm; the planes carry the current.
- TH2 sits between the bus parts and J1, not in a board corner (both front corners hold connectors).
- The inner layers are 0.5 oz. The planes carry < 0.5 A, so this is ample.
- The W.FL position in the interface doc is from the module 3D model (±0.3 mm).
- USBLC6, SRV05-4, HT7550 and SN74LVC1T45 have no vendor layout section.
  General practice was used (section 3).
