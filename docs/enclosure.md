# Enclosure — rev A, 4-layer board

Status: **draft for review**. Source: `mech/enclosure.py` (CadQuery).
Print files: `mech/out/base.stl`, `mech/out/lid.stl` (STEP copies next to them).
Board numbers: `docs/ee-me-interface.md` (board rev P4).

```
mech/.venv/Scripts/python.exe mech/enclosure.py --check   # build + fit check + print check
mech/.venv/Scripts/python.exe mech/printcheck.py          # FDM printability check
mech/.venv/Scripts/python.exe mech/render.py              # review images
```

The fit check needs `build/board.step`:
`kicad-cli pcb export step --subst-models -o build/board.step hw/kicad/geospring_adapter.kicad_pcb`.
Use `--board PATH` to check another STEP. Use `--insert` for the heat-set
insert variant (section 4.3). Run `printcheck.py` after `enclosure.py`: it
reads the STL files in `mech/out/`.

## 1. Concept

| Item | Value |
|---|---|
| Outside size | **48.8 × 51.2 × 22.6 mm** (back-wall antenna, 11 mm bay). Corner radius 2 mm |
| Board | 44 × 34 × 1.6 mm, 4-layer (interface rev P4). J1 RJ45 is 12.7 mm tall |
| Walls | 2.0 mm sides and front, 4.0 mm back (hinge groove), 2.2 mm floor, 1.8 mm roof |
| Split | At the PCB top face. The base holds the board. The lid holds the antenna on its back wall |
| Board retention | 2 × M3 × 6 thread-forming screws (H1, H2) into base bosses. Independent of the lid |
| Closure | Back: plastic hinge lip on the lid, under a groove in the base. Front: 1 × M3 × 12 thread-forming screw from the base bottom, through H3, into a lid post |
| Joint | 2 mm lap ring (inner half of the wall on the base) on the sides, back and front middle |
| Mounting | Flat base face for a small Command strip. Two V-grooves mark the strip edges |
| Material | PETG or ASA. No supports. Hinge faces print without support (M-3) |

Height: floor 2.2 + standoff 3.5 + PCB 1.6 + J1 12.7 + headroom 0.75 +
roof 1.8 = 22.6 mm. J1 sets the height; the 12.7 mm body cannot be lower.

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
  - The lip top and the groove ceiling are parallel 45° slopes with a 0.2 mm
    gap. The lip tip face is 0.8 mm high, with a 0.3 × 45° lead-in.
  - No hinge face is a flat ceiling. Each face is ≤ 45° from vertical in its
    print orientation, so the hinge prints without support (section 7).
  - A pull at the back slides the lip outward on the slope. The lap ring
    stops that after 0.15 mm, so the lid stays hooked.
  - The groove and the skirt recess run the full width. The skirt ends then
    swing free. There is 0.4 mm under the skirt and the lip.
- **Front screw.** M3 × 12 from the base bottom, through the base column, the
  PCB (H3) and into the lid post. It stops the swing and holds the front.
  The head is 0.5 mm below the back face.
- **Metal near the antenna** (R-6, M-4). The hinge is all plastic. H1 is
  10.6 mm, H2 24.4 mm and H3 40.2 mm from the antenna (≥ 10 mm).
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
| Closure, H3 | M3 × 12 thread-forming screw for plastics, pan head (e.g. EJOT PT K30×12; or ST2.9 × 13 DIN 7981 C) | 1 | Pilot Ø2.5 mm in the lid post. Base: Ø3.4 clearance, Ø6.8 × 2.9 mm counterbore | 7.6 mm |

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

## 5. Holes and openings

All holes have a lead-in. Bed-side lead-ins are small (≤ 0.5 mm) or are
45° cones that print as normal walls. "Up" and "down" are in print
orientation (section 7). Positions are in board coordinates (`ee-me-interface.md`).

| Feature | Purpose | Part | Size | Depth | Print axis | Lead-in |
|---|---|---|---|---|---|---|
| H1, H2 pilot | M3 × 6 thread-forming | Base boss Ø7.0 | Ø2.5 | 4.9 mm, blind | Vertical, mouth up | 0.5 × 45° countersink (Ø3.5) |
| H3 counterbore | M3 × 12 head, 0.5 mm below the face | Base | Ø6.8 | 2.9 mm | Vertical, mouth on the bed | 0.3 × 45° mouth chamfer (bed side, small). Ceiling: 2 bridge-step layers (0.2 mm each) |
| H3 clearance | M3 × 12 shank | Base column Ø8.4 | Ø3.4 | 2.8 mm (to the PCB) | Vertical | Cone Ø3.4 → Ø4.0 at the column top |
| H3 pilot | M3 × 12 thread-forming | Lid post Ø7.0 | Ø2.5 | 8.4 mm, blind | Vertical, mouth up | 0.5 × 45° countersink (Ø3.5) |
| H3 insert hole (option) | M3 × 5.7 heat-set insert | Lid post | Ø4.0 | 6.2 mm | Vertical, mouth up | 0.5 × 45° countersink (Ø5.0) |
| H1, H2 head reliefs | Clear the pan heads | Base ring, lid lap | Ø6.8 | Through the lap | Vertical | None needed (no screw enters) |
| LED holes | Light from LED1, LED2 | Lid roof + guide | Ø1.8 | 2.3 mm (roof + 0.5) | Vertical, entry on the bed | Cone Ø2.4 → Ø1.8 over 0.3 mm |
| LED cells | Light guide, one cell per LED | Lid | 2.4 × 1.6 | 12.5 mm | Vertical | Open toward the PCB. 0.8 mm divider |
| USB-C opening | J2 + overmold 12.4 × 6.6 | Front wall, base and lid | 13.0 × 7.5, r 1.5 | 2.2 mm (wall + gap) | Horizontal, notch open at the split | 0.6 × 45° outside chamfer |
| RJ45 opening | J1 + plug, boot 14 × 12 | Front wall, lid | 15.0 × 13.3, r 0.6 | 2.2 mm | Horizontal, notch open at the split | 0.6 × 45° outside chamfer |
| Hinge groove | Lid lip under the ceiling | Base back wall | 2.55 deep (1.2 under the ceiling), full width. Ceiling: 45° slope | — | Horizontal slot | 45° relief on the outer edge below the skirt; 0.3 × 45° on the lip tip |
| V-grooves | Command strip edges | Base bottom | 90° V, 0.8 wide × 0.4 deep, 17.8 mm apart | Across the full width | On the bed | V shape: prints as 45° walls, no bridge |

The cable openings are open at the split, so neither part has an opening
"top" to bridge. Supports are allowed at the opening tops, but none are
needed.

## 6. Other features

- **Cable plugs.** Section 9 gives the fit check. Both connector faces are
  flush with the board edge.
  - USB-C: the overmold (12.4 × 6.6 mm) goes in until it touches the
    receptacle face. Clearance is 0.3 mm per side.
  - RJ45: the plug (11.7 × 8 mm + latch) goes 15 mm into J1. Its back end
    sticks out 4.8 mm past the outer wall. So the latch tail is outside and
    the thumb can press it. Standard and snagless boots stay outside.
  - J1 is a latch-down jack (from the STEP: the LED windows are at the top).
    So the latch is on the PCB side, 8.2 mm above the mounting face.
- **Antenna.** Molex 146153 (35 × 9 mm FPC dipole, me-bom note A). It
  sticks flat to the inside of the lid back wall, 11 mm behind the PCB back
  edge (R-5: ≥ 10 mm from the PCB ground).
  - The top edge butts against the roof. The +X end butts against one
    locating rib (1.0 wide, 1.0 deep, 0.3 mm from the FPC).
  - The −X end and the bottom edge stay open.
  - The FPC spans x −16.5…18.5 and z 11.8…20.8. The lid wall starts above
    the lap ring at z 9.5.
  - Feed (from the LCSC product photo, ± 3 mm): two solder pads on the flex
    face, ≈ 44 % along the length from one end, at a long edge. The cable
    leaves that long edge at 90°, in the flex plane. Mount the flex with the
    pads toward −X and the cable edge **down**. The feed is then at x ≈ −1.
- **Antenna cable (R-7).** Ø0.81 mm AMMC pigtail (me-bom note A). The W.FL
  plug is at board (6.6, 2.6).
  - Route: the cable drops off the flex bottom edge (4.4 mm above the PCB
    top). It bends forward in one 4 mm-radius arc, then runs straight to
    the plug, 11° up from horizontal. Length 22 mm from the flex edge.
  - The right-angle plug turns freely as it mates. Turn its cable toward
    the antenna feed (back and right).
  - The fit check sweeps a Ø1.21 mm tube along this route: no hit on the
    base, the lid or any board part. It also passes for the feed anywhere
    from 3 mm left to 4 mm right of the estimate (route 20–25 mm).
  - Keep every bend radius ≥ 4 mm (≈ 5 × cable OD).
  - Coil any extra cable once in the bay, loop Ø ≥ 12 mm. The bay is
    44.8 × 11 mm and ≥ 18 mm high.
  - Nothing in the lid crosses the bay between the board edge and the back
    wall, so the closing lid does not pinch the cable.
- **RESET and BOOT.** Ø2.2 mm pinholes with Ø4.4 mm guide tubes (U-3, U-4).
  Each tube ends 1.2 mm above the switch. Press with a paper clip.
  - Positions: SW1 RESET (EN) at board (22.75, 3.4), SW2 BOOT (GPIO9) at
    (30.45, 3.4), from `gen_pcb.py`. The fit check [3] confirms each
    pinhole is centred on its Ø2.0 mm actuator (≤ 0.1 mm). Before
    2026-12-06 they used stale P2 values (23.0, 31.0), 0.25 / 0.55 mm off.
  - Labels: "RESET" and "BOOT" engraved 0.6 mm deep in the roof, bold sans,
    3 mm font (2.2 mm cap height). Each sits beside its hole on the outer
    side, 0.8 mm from the entry cone: "RESET ● ● BOOT". They read the right
    way up with the cable edge at the bottom. On the bed face they print as
    recesses with short bridges (accepted in the print check). The plastic
    between some letters is 0.4–0.7 mm wide; it may fill in slightly.
- **LEDs.** One light guide with two cells, and a Ø1.8 mm hole above each
  LED. Optional: press a Ø1.75 mm clear filament stub into each hole.
- **J1 leads.** They reach 1.85 mm below the PCB. The standoff is 3.5 mm,
  so they clear the floor by 1.65 mm. No floor pocket.
- **Back stops.** Two ribs in the bay, behind the board edge.
- **Front corners.** Between each cable opening and the near corner, the
  lap ring would be a short stub. So there the lid front wall is full
  thickness and the base has no ring. The ring stops 2.5 mm behind the
  front face, so the lid has room to swing on the hinge.

## 7. Printing

### 7.1 Orientation

| Part | Orientation | Why |
|---|---|---|
| Base | Floor on the bed | Bosses, column, back stops and lap ring print upward. Flat strip face on the bed |
| Lid | Roof on the bed (turned 180° about X) | Post, pinhole tubes, light guide, antenna rib, skirt and lip print upward. Cable openings are notches open at the top |

The outer bed-side edges have 0.8 × 45° chamfers, not fillets. A bed-side
fillet prints as a poor overhang.

### 7.2 Printability check

`mech/printcheck.py` slices both STL files in print orientation. Layers are
0.2 mm; pixels are 0.1 mm. It reports:

- **Overhangs and bridges.** A layer may step out 0.25 mm past the layer
  below (≈ 50° from vertical). Each region beyond that is listed with its
  reach (distance to the nearest support). For a bridge, the listed span is
  2 × reach.
- **Thin walls.** Material narrower than 0.8 mm (2 perimeters at 0.4 mm).
  Features under 0.4 mm are flagged separately. Resolution is ± 0.1 mm, so
  walls at exactly 0.8 mm are not flagged.
- **Slender posts.** Free-standing islands with height / width > 8.
- **Supports.** Each region is classified by zone:
  - "support OK (connector opening top)": allowed by the user.
  - "accepted": small overhang (reach ≤ 1 mm), bridge ≤ 10 mm, or the H3
    counterbore ceiling (bridge steps).
  - "FORBIDDEN (hinge face overhang)": **any** overhang on a hinge face, of
    any reach. The zones cover the base back wall from the groove inner wall
    out, and the lid skirt and lip. The hinge is a mechanical interface, so
    small overhangs are not accepted there (M-3).
  - "FORBIDDEN": support needed in a boss, pilot or on an outer face.
  - Any FORBIDDEN region fails the check.
  - "support needed": anywhere else.

It also writes `mech/out/overhangs.npz` for the render (not committed).

### 7.3 Result

| Part | Region (model mm) | Type | Status |
|---|---|---|---|
| Base | H3 counterbore ceiling (−2.5, −14.4, 2.9–3.3) | 2 bridge-step layers. Layer 1 bridges across the Ø6.8 counterbore beside a 3.4 mm slot. Layer 2 bridges 3.4 mm across the slot | Accepted (bridge ≤ 10 mm) |
| Base | Hinge groove ceiling | None: 45° slope | — |
| Lid | Hinge lip top | None: 45° slope | — |
| Both | Cable opening tops | None: the openings are notches open at the split | Support OK, but none needed |
| Lid | Walls < 0.8 mm | 0.57 mm tips at the middle edges of the USB-C and RJ45 openings (outer lap wall + 0.6 mm chamfer), 2.2 mm high | Accepted (chamfer tips) |
| Both | Features < 0.4 mm | None | — |
| Both | Slender posts > 8:1 | None. Worst 3.1:1 (LED light guide) | — |

**Supports: none.** `print_overhangs.png` shows the overhang regions in red.

Hinge overhangs, before and after the hinge rule (2026-12-06):

| Part | Before (flat ceilings) | After (45° slopes) |
|---|---|---|
| Base | Groove ceiling, z 5.1: reach 1.0 mm, 44.4 mm². Was "accepted"; FORBIDDEN under the new rule | None |
| Lid | Lip top, model z 4.7: reach 0.7 mm, 31.4 mm². Was "accepted"; FORBIDDEN under the new rule | None |

Fixes made for printing:
- Command strip: a 17 mm flat recess on the bed face would print as a
  17 mm bridge 0.4 mm above the bed. It is now two 90° V-grooves at the
  strip edges, and the strip lies on the flat face.
- H3 counterbore ceiling: a 1.7 mm ring overhang hung around the Ø3.4 hole.
  Two bridge-step layers replace it.
- Strip grooves: the first position put a groove under the H1 pilot, with
  0.4 mm of floor left. The strip centre moved 3 mm to the front. Each groove
  is now ≥ 0.85 mm clear of every screw hole.
- LED divider: 0.4 → 0.8 mm (cells 2.4 × 1.6 mm).
- Hinge (2026-12-06): flat ceilings on the groove and the lip top became
  parallel 45° slopes. The hinge needs no support now.
- Lap ring corners: an outer radius of 1.5 over 1.0 left 0.57 mm at the
  corners. The radii are now concentric (2.0 / 1.0).
- Front corners beside the openings: the 0.6 mm opening chamfer thinned the
  outer lid wall to 0.45 mm. The lid front wall is now full thickness there.
  A first try also filled the side wall and hit the base ring in the hinge
  sweep. The fit check found it, and the ring now stops 2.5 mm back.

### 7.4 Slicer settings

| Setting | Value |
|---|---|
| Material | PETG (or ASA). 0.4 mm nozzle |
| Layer height | 0.2 mm (first layer 0.2 mm) |
| Perimeters | 4 (bosses and posts print solid) |
| Top / bottom layers | 5 / 5 |
| Infill | 20 % gyroid |
| Supports | **Off** |
| Bridging | On; bridge fan 100 %. Detect bridging perimeters on |
| Elephant-foot compensation | 0.15 mm |
| Thin walls | "Detect thin walls" on (safety only; none are expected) |
| Seam | Rear (back wall), away from the front openings |
| Brim | None needed |
| Hole compensation | Optional +0.1 mm XY on holes if the pilots print small |

## 8. Assembly

1. Optional: press light-pipe stubs into the LED holes of the lid.
2. Stick the FPC antenna to the inside of the lid back wall. Push its top
   edge against the roof and its +X end against the rib. The solder pads
   are left of centre (toward the USB side) and the cable hangs down.
3. Put the board on the base bosses. The connectors go into the front
   openings.
4. Drive 2 × M3 × 6 into H1 and H2 until the heads seat.
5. Connect the antenna plug to the module (W.FL / MHF III).
6. Lay the cable down across the bay to the plug. Coil any extra cable
   in the bay, loop Ø ≥ 12 mm. Tilt the lid front-up by ≈ 5°. Hook the lid
   lip under the base groove at the back.
7. Swing the lid down. Do not pinch the antenna cable.
8. Drive 1 × M3 × 12 into H3 from the bottom.
9. Stick the Command strip between the two V-grooves. Let the pull tab
   point sideways.

To open: pull the strip tab and take the device
off the wall. Remove the H3 screw. Swing the lid up at the front, then unhook
it.

## 9. Fit check

`enclosure.py --check` places the board STEP in the enclosure and reports:

0. Model sanity. Parts that sink into the PCB substrate (> 2 mm³) fail.
   Part heights are compared with datasheet values (± 0.4 mm): J1 12.7 mm,
   J2 3.26 mm, U4 2.4 mm, SW1/SW2 1.5 mm. J1 leads must stay above the floor.
1. Board vs base and lid: overlap volume per board solid.
2. Screws vs board, base and lid. The thread core is used against the part
   the screw taps into.
3. Roof clearance over the tallest part, and the minimum lid-to-part gap.
4. Antenna: distance from each screw to the FPC (≥ 10 mm), PCB to FPC
   (≥ 10 mm, R-5), FPC, joint and cable vs board, base and lid, and the
   cable route tube vs base, lid and all board parts, its length and its
   bend radius (≥ 4 mm).
5. Hinge sweep: lid vs base at 1–15° of swing. It needs ≥ 6° free swing.
6. Negative control: the board moved 1.5 mm up. The check must find hits.
7. Cable plugs, fully mated: overlap with base and lid, and clearance.

### 9.1 Results

Result for board rev P4 (PCB commit 49ef899), enclosure of 2026-12-06 (back-wall
antenna Molex 146153, 45° hinge):

| Check | Result |
|---|---|
| [0] Parts in the PCB substrate | 0 |
| [0] Heights vs datasheet | J1 12.70 (12.7), J2 3.25 (3.26), U4 2.40 (2.4), SW1/SW2 1.50 (1.5): all OK. J1 leads 1.85 mm below the PCB |
| [1] Board vs base / lid | 0 / 0 overlapping solids |
| [2] Screws vs board, base, lid | 0 overlaps for H1, H2, H3 |
| [2] Thread engagement | 4.4 mm (H1, H2), 7.6 mm (H3). H3 head 0.5 mm below the back face |
| [3] Roof over J1 (tallest, 12.7 mm) | 0.75 mm. Minimum lid-to-part gap 0.20 mm |
| [3] H3 post to PCB | 0.13 mm |
| [4] Screw to antenna | H1 10.6 mm, H2 25.5 mm, H3 38.8 mm (≥ 10) |
| [4] PCB to antenna (incl. joint and cable) | 10.4 mm (R-5: ≥ 10 mm) |
| [4] Antenna position | x −16.5…18.5 (inner wall ±22.4), z 11.8…20.8 (lid wall from z 9.5). Feed x −1.0 |
| [4] Antenna vs parts | FPC, joint, cable: 0 hits on board, base and lid |
| [4] Cable route (Ø1.21 tube) | 0 hits on base, lid and board parts. Length 22 mm, bend radius 4.0 mm, 11° into the plug |
| [5] Hinge free swing | 8° (needs 6°) |
| [6] Negative control (board +1.5 mm) | 5 hits found: the check works |
| [7] RJ45 plug + latch | 0 overlap, 0.90 mm clearance. Seats fully. Sticks out 4.8 mm: latch tail outside, thumb access OK |
| [7] RJ45 boot (standard / snagless) | 0 overlap, 4.90 / 2.04 mm clearance |
| [7] USB-C overmold | 0 overlap, 0.29 mm clearance (0.30 / 0.45 mm per side). Seats fully |
| Print check | PASS. No supports. No hinge overhangs. Two 0.57 mm chamfer tips (accepted). Label recesses: short bridges (accepted), 0.4–0.7 mm plastic between some letters. No posts > 8:1. See 7.3 |

Renders in `docs/review/mech/`:
- `closed_front.png`, `closed_back.png`;
- `exploded.png` (with screws);
- `base_with_board.png`, `lid_inside.png`, `lid_labels.png`, `base_bottom.png`;
- `section_h3_hinge.png`, `section_hinge_detail.png`, `section_h1_board_screw.png`;
- `cables_plugged.png`, `section_rj45_plug.png` (plugs fully mated);
- `lid_antenna.png`, `antenna_in_lid.png`, `section_antenna.png` (antenna on the back wall);
- `section_leadin_pinhole.png`, `section_leadin_h3.png`, `section_leadin_h1.png`;
- `print_overhangs.png` (print orientation, overhangs in red).

## 10. Open points

- Test-print the hinge. Tune `HFIT`, `LIP` and `GROOVE_X` if the lid is
  stiff or loose.
- Check the pilot hole size with the actual screws and filament.
- The Molex 146153 feed position is from a product photo (± 3 mm). The
  sales drawing was not found. Check the real part. The route passes for
  a feed 3 mm left to 4 mm right of the estimate.
- If a W.FL pigtail replaces the antenna's own cable (me-bom note A), check
  RSSI at bring-up (A-5).
- The RJ45 latch side is from the STEP shape (latch down). Check it on the
  real jack.
- No labels are moulded in.
