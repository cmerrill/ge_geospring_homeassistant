# PCB plan and layout — rev A (Phases 6–7)

Status: **draft for review**. Board: `hw/kicad/geospring_adapter.kicad_pcb`.
Rebuild it with `bash tools/route_pcb.sh` (placement → autoroute → DRC).

## 1. Board

| Item | Value |
|---|---|
| Size | 56 × 44 mm, 1.5 mm corner radius |
| Stackup | 2 layers, 1.6 mm FR-4, 1 oz copper (JLC standard) |
| Parts side | Top only (Economic PCBA). RJ45 is THT, hand-soldered |
| Holes | 3 × M2 (2.2 mm, non-plated): top corners and bottom-left |
| Planes | GND pour on both layers. SMD pads connect solid, THT pads with thermals |

## 2. Placement

```
 +------------------------------------------------------+
 | H1  RESET  LEDs   [ ESP32-C6-MINI-1U ]  TP x4  BOOT  H2|
 |  3V3 buck          (antenna connector                |
 |  (U2, L1)           top-left of module)  GEA3   GEA2 |
 |                                          U7/U8  (DNP)|
 |  5V LDO (U3)       VIN_SENSE   mux U1   U6 ESD       |
 |  USB ESD U5        input D1–D3, C1/C2   +-----------+|
 | H3 [USB-C J2]                           | RJ45 J1   ||
 +------------------------------------------------------+
              cables exit the bottom edge
```

- **Connectors.** USB-C (J2) and RJ45 (J1) sit on the bottom edge, so both
  cables leave the same side. The RJ45 mouth and the USB-C
  receptacle face are flush with the edge.
- **Module.** U4 is at the top centre. Its bus pins (IO19–IO22) face right,
  USB pins face down and 3V3 faces left. The blocks follow that pin-out.
- **Antenna connector.** It is on the top face of the module, at its
  top-left corner. The cable leaves upward, so no part blocks it.
- **Power.** The buck (U2, L1, C6–C11) and LDO (U3) are in the left column.
  The buck input caps C7 (100 nF) and C6 (10 µF) are next to the VIN/GND pins.
- **Input and mux.** D1, D2, D3, C1 and C2 sit between the connectors. U1 and
  its resistors sit above them.
- **Bus.** GEA3 (U7, U8, D6, D7, R17–R20) and ESD (U6) are right of the
  module, above the jack. GEA2 parts (DNP) are in the far-right column.
- **UI.** RESET (SW1) top-left, BOOT (SW2) top-right. LEDs D4 (status, red)
  and D5 (bus, green) are next to RESET. Test pads TX, RX, 3V3, GND are
  next to BOOT.

## 3. Rules and net classes

| Rule | Value | Note |
|---|---|---|
| Clearance | 0.15 mm (power classes 0.2 mm) | JLC 2-layer: 0.1 mm min |
| Signal track | 0.2 mm | |
| Power tracks | VIN_APP, VBUS, VSYS, SW, RJ_P1/P3 0.5 mm; +3V3 0.4 mm; 5V_BUS 0.3 mm | Narrower only at pad entries |
| Via | 0.6 / 0.3 mm | JLC min 0.45 / 0.2 mm |
| Edge clearance | 0.3 mm | |
| USB D+/D− | Routed as a pair, 0.2 / 0.25 mm | Full speed, no impedance control needed |

## 4. Routing result

- Routed with KiCadRoutingTools: `autoroute.py` (GND plane, module fan-out,
  USB pair), then `route.py` for every net with the power widths above.
- 98 vias, 489 mm of track on top, 444 mm on bottom.
- `kicad-cli pcb drc --schematic-parity`: **0 violations, 0 unconnected,
  0 parity issues**.
- Renders: `docs/review/pcb/` (top, bottom, 3D top, 3D bottom, 3D iso).
- STEP for the enclosure check: `build/board.step` (not in git; `kicad-cli pcb export step --subst-models -o build/board.step hw/kicad/geospring_adapter.kicad_pcb`).

## 5. Changes made during layout

- **ESP32 NC pins.** The module symbol stacked its seven NC pins. KiCad
  joined them into one net, and the router connected them. The stacked NC
  pins are now `no_connect` type, so each is its own unconnected net.
  Connectivity check: 0 differences against the Phase 5 baseline.
- **USB-C footprint silk.** Three silk lines ran past the board edge. They
  are removed from the project copy of the footprint.
- **Antenna connector.** The module has a W.FL / MHF III receptacle, not
  U.FL. See `docs/me-bom.md` note A.

## 6. Open points for review

- The routing is automatic. It is clean but not hand-polished. Several
  signals cross the bottom GND plane. All signals are slow (GEA3 230.4 kbaud,
  USB full speed), so this is acceptable for rev A.
- The board has spare area in the centre. A later revision can shrink it
  to about 50 × 40 mm.
- There is no hole near the RJ45. The jack's THT pins and pegs take the
  cable load; the enclosure also braces the jack.
