# Enclosure — rev A (Phase 8)

Status: **draft for review**. Source: `mech/enclosure.py` (CadQuery).
Print files: `mech/out/base.stl`, `mech/out/lid.stl` (STEP copies next to them).

```
mech/.venv/Scripts/python.exe mech/enclosure.py --check   # build + fit check
mech/.venv/Scripts/python.exe mech/render.py              # review images
```

The fit check needs `build/board.step`:
`kicad-cli pcb export step --subst-models -o build/board.step hw/kicad/geospring_adapter.kicad_pcb`.

## 1. Concept

| Item | Value |
|---|---|
| Outside size | 60.8 × 61.2 × 22.6 mm (base 10.1 mm + lid 12.5 mm) |
| Walls | 2.0 mm walls, 2.5 mm floor, 2.0 mm roof |
| Split | At the PCB top face. The base holds the board; the lid holds the antenna |
| Joint | 2 mm lap joint (inner half of the wall on the base) with 4 snap bumps |
| Board retention | Base: 4 mm standoffs with Ø1.9 mm pins through the M2 holes. Lid: posts clamp the board at the same holes. No screws, no metal |
| Back stops | Two ribs behind the board edge stop it sliding back when a plug goes in |
| Mounting | Flat base face, 48 × 20 × 0.4 mm recess for a Command strip. Cables exit parallel to the wall |
| Material | PETG or ASA. No supports needed (see section 3) |

## 2. Features

- **Cable openings.** The RJ45 and USB-C openings are in the front wall.
  Both connectors are flush with the board edge. The USB-C opening is
  13 × 7.5 mm, so most plug overmolds go into it.
- **Antenna bay.** The lid extends 13 mm behind the board (R-5: ≥ 10 mm from
  the PCB ground). The FPC antenna sticks to the inside of the back wall,
  between two locating ribs 36 mm apart (sized for a 35 × 9 mm FPC).
  The module's antenna connector is at its top-left corner. The cable runs
  back over the module to the bay; 60–100 mm of cable is enough.
- **RESET and BOOT.** Ø2.2 mm pinholes with guide tubes that end 1.2 mm
  above each switch. Press with a paper clip.
- **LEDs.** One light guide with two cells (status, bus) over D4/D5 and a
  Ø1.8 mm hole above each cell. Optional: press a Ø1.75 mm clear filament
  stub into each hole as a light pipe.
- **RJ45 leads.** A 1.5 mm pocket in the floor clears the RJ45 leads and
  pegs, so the leads do not need trimming.

## 3. Printing

- **Base:** floor on the bed. Standoffs, pins and the lap ring print upward.
- **Lid:** roof on the bed. Posts, tubes and ribs print upward. The cable
  openings are open at the lid edge, so they need no bridges.
- 0.2 mm layers, 3 perimeters, 20 % infill.

## 4. Fit check

`enclosure.py --check` places the board STEP in the enclosure and
intersects every board solid with each half. Result: **0 overlaps** for the
base and the lid. Tallest part: RJ45 at 9.55 mm above the PCB; the roof is
0.75 mm above it.

Renders in `docs/review/mech/`: closed (front, back), exploded, base with
board, lid inside, base bottom.

## 5. Open points

- Snap bumps are 0.4 mm. Tune `FIT` and the bump radius after a test print.
- The antenna ribs assume a 35 mm FPC. Change `ANT_L` / `ANT_W` for the
  antenna actually bought (see `docs/me-bom.md` note A).
- No labels are moulded in. Add text in a later revision if wanted.
