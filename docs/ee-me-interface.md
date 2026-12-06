# EE–ME interface: PCB ↔ enclosure (rev A, 4-layer)

The contract between the PCB (`tools/gen_pcb.py`) and the enclosure
(`mech/enclosure.py`). EE owns sections 0–9. ME owns section 10.
Change a value here first, then in the code. Add a line to the log for each change.

## 0. Change log

| Rev | Date | By | Change |
|---|---|---|---|
| P1 | 2026-12-06 | EE | PRELIMINARY. 42 × 34 mm outline, connectors, module, hole proposal. |
| P2 | 2026-12-06 | EE | Width 42 → 44 mm (J1 and H1 move +2 mm in x). H2 moves 1 mm down to (2.6, 17.5) to clear the module. M3 holes per ME 10.1. Switches, LEDs, W.FL, tooling holes added. Placement done; routing not yet. |
| P3 | 2026-12-06 | EE | Board routed, DRC clean. No change to outline, holes, connectors, switches, LEDs or heights. Small moves inside the board only (mux block 0.4–0.6 mm down; C15/C19 0.1 mm in from the left edge). `build/board.step` re-exported. |
| P4 | 2026-12-06 | EE | 3D model audit. J1 model was 3.2 mm too low: J1 top 9.55 → **12.7 mm**, J1 below the PCB bottom 5.0 → **1.85 mm**. J1 moves 0.37 mm toward the front edge (y 24.99 → 25.36) so the mouth stays flush (model y-offset fixed). Pegs now at y 28.79. J2 top 4.1 → 3.25 mm. Other model z offsets fixed (D1–D3, L1, U2); heights in section 7 are from the corrected models. USB pair re-routed (no outline/hole change). `build/board.step` re-exported. |

## 1. Coordinate frame

- Units: mm. Origin: top-left board corner, seen from the top (parts side).
- +x to the right. +y DOWN (KiCad screen convention).
- KiCad page offset: board origin is at (100, 100) in the .kicad_pcb file.
- "Front" edge = bottom edge (y = 34). Both cables exit there.
- "Back" edge = top edge (y = 0). The antenna bay goes behind it.
- z = 0 at the PCB bottom face. PCB top face at z = 1.6.

## 2. Board

| Item | Value |
|---|---|
| Outline | 44.0 × 34.0 mm rectangle (W × H) |
| Corner radius | 1.5 mm (all four corners) |
| Thickness | 1.6 mm (JLC 4-layer JLC04161H-7628) |
| Parts side | Top only (SMT). J1 THT leads stick out of the bottom face |
| Copper to edge | ≥ 0.3 mm |

## 3. Connectors (front edge, y = 34)

| Ref | Part | Centre x | Edge relation | Notes |
|---|---|---|---|---|
| J2 | USB-C 16P (TYPE-C-31-M-12) | 6.2 | Receptacle face at y = 33.97 (flush) | Footprint origin (6.2, 30.4). Body x 1.73–10.67, y 26.07–33.97, 3.25 mm tall. Shell legs go 0.85 mm into the board (not through) |
| J1 | RJ45 (RJ45R08P-A004), THT | 35.5 | Mouth flush with y = 34.0 | Footprint origin (35.5, 25.36). Body x 27.6–43.5, y 18.9–34.0, 12.7 mm tall. Pegs Ø3.4 NPTH at (29.15, 28.79) and (41.85, 28.79) |

Both connectors sit at the front corners. There is no room for corner notches.

## 4. ESP32 module and antenna connector

| Item | Value |
|---|---|
| U4 ESP32-C6-MINI-1U | Origin (11.2, 7.6), rot 0. Body x 4.6–17.8, y 0.75–13.25, 2.4 mm tall |
| Antenna connector (W.FL / MHF III) | Centre ≈ (6.6, 2.6) ±0.3 (from the module 3D model). Check against `build/board.step` |
| Strip W.FL → back edge | No parts at all between x 4.6–8.6 and y 0–2.6 (module body only) |

## 5. Holes

### 5.1 Mounting holes (per ME 10.1)

| Hole | Position | Drill |
|---|---|---|
| H1 | (41.6, 2.6) | Ø3.3 NPTH |
| H2 | (2.6, 17.5) | Ø3.3 NPTH |
| H3 | (19.5, 31.4) | Ø3.3 NPTH |

EE implements: no signal copper inside Ø7.0 on all layers (GND pour only),
no In2 power plane inside Ø7.0, no top parts inside Ø7.5.

### 5.2 JLC tooling holes (assembly fixture; keep bosses and ribs clear)

| Hole | Position | Drill | Keep clear |
|---|---|---|---|
| TH1 | (1.6, 1.7) | Ø1.152 NPTH | Ø2.2; JLC pins it from below |
| TH2 | (31.0, 16.9) | Ø1.152 NPTH | Ø2.2 (between the bus parts and J1) |

The enclosure needs no feature here. Do not put a boss or rib over them.

## 6. Switches and LEDs (top side)

| Part | Centre | Note |
|---|---|---|
| SW1 RESET | (22.75, 3.4) | TS-1187A, 5.1 × 5.1 mm body, actuator top 1.5 mm above PCB |
| SW2 BOOT | (30.45, 3.4) | same |
| D4 status (red) | (1.8, 9.5) | 0603 LED, 0.8 mm tall |
| D5 bus (green) | (1.8, 11.9) | 0603 LED; 2.4 mm below D4 (one column) |

Nearest part over 1.5 mm tall to a switch centre: the module (2.4 mm),
4.95 mm from SW1. Nothing over 1.0 mm tall within 2.5 mm of an LED centre.

## 7. Heights (above PCB top face)

| Part | Height |
|---|---|
| J1 RJ45 | **12.7 mm** (tallest; datasheet 12.7) |
| J2 USB-C | 3.25 mm (datasheet 3.26) |
| U4 module | 2.4 mm (+ W.FL plug ≈ 1.2 mm when mated) |
| SW1/SW2 | 1.5 mm |
| U3 SOT-89 | 1.5 mm |
| U5–U10 SOT-23-5/6 | 1.6 mm (model) |
| D1/D2 SOD-123 | 1.45 mm |
| D3 SOD-123F | 1.3 mm |
| 0805 caps | 1.25 mm |
| L1 | 1.2 mm |
| All other parts | ≤ 1.1 mm |

Values are the corrected 3D models in `build/board.step` (audit: `tools/audit_3d.py`).

## 8. Bottom side

No assembled parts on the bottom. J1 leads, pegs and shield tabs protrude ≤ 1.85 mm
below the PCB bottom (STEP model; datasheet pins 3.0 mm below the body = 1.4 mm).
Shield tabs at about x 29.5–32 and 42–44.5, y 27.4–31.4.
Test pads TP1–TP4 are bare copper pads on the bottom, under the module
(x 7–12, y 3–8). Nothing else protrudes. Flat inside Ø7.5 at H1–H3.

## 9. Files

- Board STEP: `build/board.step` (EE re-exports after each layout change and tells ME).

## 10. ME requests (ME owns this section)

Status: agreed with EE on P2; checked against P4 (2026-12-06). `mech/enclosure.py` uses the P4 board STEP.

### 10.1 Holes (rev 2: M3, per user preference)

| Hole | Position | Use | Screw |
|---|---|---|---|
| H1 | (41.6, 2.6) | Board retention, into a base boss | M3 × 6 thread-forming for plastics, pan head |
| H2 | (2.6, 17.5) | Board retention, into a base boss | M3 × 6 thread-forming for plastics, pan head |
| H3 | (19.5, 31.4) | Closure. Screw from the base bottom, through the PCB, into a lid post | M3 × 12 thread-forming for plastics, pan head |

For all holes:
- NPTH Ø3.3 mm.
- Copper keep-out Ø7.0 mm on the outer layers. A GND ring is OK; no signal traces.
- No top-side parts inside Ø7.5 mm (pan head Ø6.0, lid post Ø7.0).
- Bottom flat inside Ø7.5 mm (base bosses Ø7.0).
- The keep-out circles may run past the board edge.

### 10.2 Edges and heights

- No notches and no edge keep-out strips needed.
- Connector faces flush with the front edge (y = 34).
- Tallest part ≤ 12.7 mm above the PCB top (J1). The roof is 0.75 mm above it.
- Bottom: only J1 leads, pegs and tabs, ≤ 1.85 mm below the PCB. The base standoff is 3.5 mm.
  No floor pocket. Tell ME if anything goes lower than 3.0 mm.

### 10.3 Switches, LEDs, antenna (for P2)

- SW1/SW2: give centres and actuator height. Keep ≥ 4.5 mm from each SW centre to any other part over 1.5 mm tall (guide tube Ø4.4 mm).
- LEDs: two LEDs ~2.4 mm apart, in one row or column. Nothing over 1.0 mm tall within 2.5 mm of each LED centre.
- W.FL connector: give the exact position. The cable runs up, then back into the bay. Keep parts over 3 mm tall out of the strip between W.FL and the back edge.

### 10.4 Antenna bay (ME)

- Antenna: Kyocera AVX 9000352F0 (31 × 30.5 mm FPC). It sticks flat inside the lid roof, over the board (In1 is solid GND).
- The feed edge is 5 mm past the board back edge (R-5, vendor guide). The FPC spans board u 5.2–36.2, v −5.0…25.5.
- The bay is 6.3 mm deep behind the back edge: 5 mm overhang plus 1.3 mm to the back wall.
- The FPC covers SW1 and SW2. They have no pinholes now (U-3, U-4): open the lid to press them.
- The FPC is 0.54 mm above the J1 shield (J1 12.7 mm, roof headroom 0.75 mm). Do not raise J1 or any part under the roof.
- Cable: from the feed (near the back edge, exit toward −u) down the back-left corner to the W.FL plug at (6.6, 2.6). Keep the strip u 0–8, v 0–4 free of parts over 4 mm tall.
- Metal: `enclosure.py --check` reports each screw's distance to the antenna. H1 11.1 mm, H2 10.8 mm (≥ 10 mm). H3 7.2 mm: allowed (≥ 7 mm, user decision 2026-12-06), check RSSI at bring-up (A-5).
