# Enclosure — rev A, 4-layer board

Status: **draft for review**. Source: `mech/enclosure.py` (CadQuery).
Print files: `mech/out/base.stl`, `mech/out/lid.stl` (STEP copies next to them).
Board numbers: `docs/ee-me-interface.md`.

```
mech/.venv/Scripts/python.exe mech/enclosure.py --check   # build + fit check
mech/.venv/Scripts/python.exe mech/render.py              # review images
```

The fit check needs `build/board.step`:
`kicad-cli pcb export step --subst-models -o build/board.step hw/kicad/geospring_adapter.kicad_pcb`.
Use `--board PATH` to check another STEP. Use `--insert` for the heat-set
insert variant (section 4.3).

## 1. Concept

| Item | Value |
|---|---|
| Outside size | **48.8 × 51.2 × 19.9 mm** (old: 60.8 × 61.2 × 22.6 mm). Corner radius 2 mm |
| Board | 44 × 34 × 1.6 mm, 4-layer (interface rev P2) |
| Walls | 2.0 mm sides and front, 4.0 mm back (hinge groove), 2.2 mm floor, 1.8 mm roof |
| Split | At the PCB top face. The base holds the board. The lid holds the antenna |
| Board retention | 2 × M3 × 6 thread-forming screws (H1, H2) into base bosses. Independent of the lid |
| Closure | Back: plastic hinge lip on the lid, under a groove in the base. Front: 1 × M3 × 12 thread-forming screw from the base bottom, through H3, into a lid post |
| Joint | 2 mm lap ring (inner half of the wall on the base) on all four sides |
| Mounting | Flat base face. 17 mm wide × 0.4 mm recess for a Command strip, open at both sides |
| Material | PETG or ASA. No supports |

## 2. Board retention

**Choice:** two M3 × 6 thread-forming screws through H1 (41.6, 2.6) and
H2 (2.6, 17.5) into Ø7.0 mm base bosses.

**Why:**
- The screws clamp the board to the bosses. The board cannot lift, slide or
  rattle, with or without the lid.
- H1 and H2 are diagonal, so two screws fix position and rotation.
- Plug forces push the board back. Two back stops in the bay take that load.
  Unplugging pulls the board forward; the screws take that in shear.
- Snap hooks over the board edge need edge keep-outs and hold less well
  against vibration. A slot plus a screw needs a part-free back strip, and the
  module sits there. So screws are the robust choice.
- The H3 closure screw passes through the front edge. The base column is
  under the PCB, and the lid post stops 0.13 mm above it. So the front edge
  cannot lift even if H1/H2 loosen. This is extra; the board does not need it.

## 3. Closure

**Choice:** a hinge lip at the back and one screw at the front.

- **Hinge lip.** A 3.5 mm skirt hangs down from the lid back wall, outside the
  base. A 0.9 mm lip on the skirt sits under the ceiling of a groove in the
  base. The lip does not flex, so its strain is zero. Assembly is "hook, then
  swing". The lid cannot lift at the back while the front is held.
- **Front screw.** M3 × 12 from the base bottom, through the base column, the
  PCB (H3) and into the lid post. It stops the swing and holds the front.
  The head is 0.5 mm below the back face.
- **No metal near the antenna** (R-6, M-4). The hinge is all plastic. The
  nearest screw (H1) is 10.4 mm from the antenna zone. H3 is ≈ 40 mm away.
- **Back face (M-5).** The H3 head is outside the Command strip area, so the
  strip lies flat. Remove the device from the wall to open it.
- **Why not snap hooks?** A 0.9 mm snap hook needs a long arm to keep the
  PETG strain low. For a 1.2 mm arm and ≤ 2 % strain, the arm must be
  ≥ 9 mm long (ε = 1.5·t·y/L²). The lid has no room for that near the
  antenna. The hinge lip gives the same engagement with no strain.

## 4. Screws

### 4.1 Specification

| Use | Screw | Qty | Hole in PETG | Engagement |
|---|---|---|---|---|
| Board, H1/H2 | M3 × 6 thread-forming screw for plastics, pan head (PT/K30 class, e.g. EJOT PT K30×6; or ST2.9 × 6.5 DIN 7981 C) | 2 | Pilot Ø2.5 mm, boss Ø7.0 mm | 4.4 mm |
| Closure, H3 | M3 × 12 thread-forming screw for plastics, pan head (e.g. EJOT PT K30×12; or ST2.9 × 13 DIN 7981 C) | 1 | Pilot Ø2.5 mm in the lid post. Base: Ø3.4 clearance, Ø6.8 × 2.9 mm counterbore | 7.1 mm |

- Head envelope: Ø6.0 mm max, 2.4 mm high max.
- PCB holes: NPTH Ø3.3 mm. Keep-out Ø7.5 mm for parts, Ø7.0 mm for copper.
- Steel, zinc plated, or A2 stainless. Phillips or Torx.

### 4.2 Pilot holes

- CAD size is Ø2.5 mm (0.83 × d). FDM holes print ≈ 0.1–0.2 mm small.
  If the screw needs much force, drill the pilot to Ø2.5 mm.
- Print the bosses solid: 4 perimeters or more.
- Drive the screws by hand. Stop when the head seats (≈ 0.3 N·m).
- To refit, turn the screw backward until it drops into the old thread.

### 4.3 Option: heat-set insert at H3

Use this if the lid is opened often. Build with `enclosure.py --insert`.
- The lid post gets a Ø4.0 × 6.2 mm hole for an M3 × 5.7 heat-set insert
  (Ruthex RX-M3x5.7 class).
- Use an M3 × 10 pan-head machine screw (ISO 7045 / ISO 14583) instead of
  the M3 × 12 thread-forming screw.

## 5. Other features

- **Cable openings.** In the front wall. Each has a 0.6 mm × 45° chamfer on
  the outside edge (N-3). Both connector faces are flush with the board edge.
  - USB-C: 13 × 7.5 mm. A plug overmold (≤ 12.35 × 6.5 mm) goes in and
    reaches the receptacle face.
  - RJ45: 14.5 × 10.2 mm. The plug is 11.7 mm wide; the latch stays
    reachable.
- **Antenna bay.** 11 mm deep behind the board (R-5: ≥ 10 mm from the PCB
  ground). The FPC antenna sticks to the inside of the lid back wall, between
  two locating ribs. The rib gap (`ANT_L` = 36 mm) and height (`ANT_W` =
  10 mm) are parameters. Set them for the antenna you buy (me-bom note A).
- **RESET and BOOT.** Ø2.2 mm pinholes with Ø4.4 mm guide tubes. Each tube
  ends 1.2 mm above the switch. Press with a paper clip.
- **LEDs.** One light guide with two cells, and a Ø1.8 mm hole above each
  LED. Optional: press a Ø1.75 mm clear filament stub into each hole.
- **J1 leads.** A 1.4 mm floor pocket under J1 clears the THT leads, pegs and
  shield tabs. The tabs reach 5.0 mm below the PCB. 0.8 mm of floor remains.
- **Back stops.** Two ribs in the bay, behind the board edge.

## 6. Printing

| Part | Orientation | Notes |
|---|---|---|
| Base | Floor on the bed | Bosses, column and lap ring print upward. The groove ceiling is a 1.35 mm overhang. The counterbore ceiling bridges 1.7 mm |
| Lid | Roof on the bed | Posts, tubes, ribs and the skirt print upward. The lip is a 0.9 mm overhang. The cable openings are open at the lid edge, so no bridges are needed |

0.2 mm layers, 4 perimeters, 20 % infill. No supports.

## 7. Assembly

1. Optional: press light-pipe stubs into the LED holes of the lid.
2. Stick the FPC antenna to the lid back wall, between the ribs. Point the
   cable toward the board.
3. Put the board on the base bosses. The connectors go into the front
   openings.
4. Drive 2 × M3 × 6 into H1 and H2 until the heads seat.
5. Connect the antenna plug to the module (W.FL / MHF III).
6. Tilt the lid front-up by ≈ 5°. Hook the lid lip under the base groove at
   the back.
7. Swing the lid down. Do not pinch the antenna cable.
8. Drive 1 × M3 × 12 into H3 from the bottom.
9. Stick the Command strip in the recess. Let the pull tab point sideways.

To open: pull the strip tab and take the device off the wall. Remove the H3
screw. Swing the lid up at the front, then unhook it.

## 8. Fit check

`enclosure.py --check` places the board STEP in the enclosure and reports:

1. Board vs base and lid: overlap volume per board solid.
2. Screws vs board, base and lid. The thread core is used against the part
   the screw taps into.
3. Roof clearance over the tallest part, and the minimum lid-to-part gap.
4. Distance from each screw to the antenna zone (≥ 10 mm).
5. Hinge sweep: lid vs base at 1–15° of swing. It needs ≥ 6° free swing.
6. Negative control: the board moved 1.5 mm up. The check must find hits.

Result: see section 9.

## 9. Results

Result for the final routed board (interface rev P3, PCB commit a384872):

| Check | Result |
|---|---|
| Board vs base / lid | 0 / 0 overlapping solids |
| Screws vs board, base, lid | 0 overlaps for H1, H2, H3 |
| Thread engagement | 4.4 mm (H1, H2), 7.1 mm (H3) |
| Roof over J1 (tallest, 9.55 mm) | 0.75 mm. Minimum lid-to-part gap 0.24 mm (front wall at J1) |
| H3 post to PCB | 0.13 mm |
| Screw to antenna zone | H1 10.4 mm, H2 25.2 mm, H3 39.7 mm |
| Board edge to antenna plane | 11.0 mm |
| Hinge free swing | 8° (needs 6°) |
| Negative control (board +1.5 mm) | 5 hits found: the check works |

Renders in `docs/review/mech/`:
- closed (front, back);
- exploded with screws;
- base with board;
- lid inside;
- base bottom;
- section through H3 and the hinge;
- hinge detail;
- section through H1.

## 10. Open points

- Test-print the hinge. Tune `FIT`, `LIP` and `GROOVE_X` if the lid is
  stiff or loose.
- Check the pilot hole size with the actual screws and filament.
- The antenna ribs assume a 35 mm FPC. Change `ANT_L` / `ANT_W` for the
  antenna you buy.
- No labels are moulded in.
