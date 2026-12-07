# Fab outputs — rev A (Phase 9)

Status: **ordered by the user (reported 2026-12-07)**. Rev A as fabbed has no TX disable (see `docs/accessory-port-test.md`). The user places the order.
Rebuild with `"C:/Program Files/KiCad/10.0/bin/python.exe" -I tools/fab.py`.

## 1. Files (`fab/rev-A/`)

| File | Use at JLCPCB |
|---|---|
| `geospring_adapter_gerbers.zip` | PCB order: **4 layers**, 44 × 34 mm, 1.6 mm, stackup **JLC04161H-7628**, HASL lead-free or ENIG, any mask colour. **Via covering: Tented** (no via-in-pad) |
| `bom_jlc.csv` | PCBA BOM (32 lines, 64 parts, J1 included) |
| `cpl_jlc.csv` | PCBA placement (64 parts, top side) |
| `hand_assembly.csv` | Empty: JLC fits every part |
| `check.txt` | Output of the checks in section 2 |

PCBA settings: **Economic**, top side, quantity 2 (P-8 minimum is 2).
JLC Economic PCBA accepts 2/4/6-layer boards with the standard stackup,
0.8–1.6 mm, single-sided placement (jlcpcb.com PCBA capabilities, checked
2026-12-06). Fiducials and edge rails are not needed for Economic.

**Vias tented.** All 183 vias are tented on both sides (F.Mask and B.Mask
cover them). The masks have no via openings, and there is no via-in-pad.
In the JLC PCB order options, set **Via Covering: Tented**. Do not choose
"Untented", plugged or filled vias. Silk labels may cross vias.

**Tooling holes.** Economic PCBA needs tooling holes. The board has two:
TH1 (1.6, 1.7) and TH2 (31.0, 16.9), Ø1.152 mm NPTH, mask +0.148 mm, with a
0.5 mm copper keep-out on all layers. If JLC asks, answer that the tooling
holes are already on the board. Do not let JLC add its own.

**J1 (RJ45, THT).** JLC fits J1 in the same order. Economic PCBA is
"single-sided placement (SMT/Thru-hole)", and JLC solders THT parts by
wave, selective or hand soldering. Expect a small THT solder-joint fee.

## 2. Checks done by `tools/fab.py`

| Check | Result |
|---|---|
| DRC with schematic parity | 0 violations, 0 unconnected, 0 parity issues |
| Gerber set | 10 layers (F.Cu, In1.Cu, In2.Cu, B.Cu, paste, silk, mask, edge) + PTH/NPTH drill + drill maps + job file |
| Drill | PTH: 0.3 mm vias, USB-C shell, 0.914 mm RJ45 pins. NPTH: 3 × 3.3 mm (M3), 2 × 1.152 mm (tooling), 2 × 3.4 mm (RJ45 pegs), 2 × 0.6 mm (USB-C pegs) |
| Tooling holes | 2 × TH, Ø1.152 NPTH (count and diameter checked) |
| Vias tented | Board setup tents front and back. Each of the 183 vias reports tented on F.Mask and B.Mask. F.Mask and B.Mask Gerbers have no flash at any via centre |
| BOM refs = CPL refs | Match (64) |
| LCSC id on every BOM line | Yes |
| Excluded | DNP: C25–C27, D8, Q1, R21–R24, U9, U10 (GEA2). Not on BOM: TP1–TP4 (bottom pads), H1–H3, TH1–TH2. Hand: none |

## 3. Rotation and polarity review

- **JLC-MCP footprints** (all ICs, diodes, L1, switches, USB-C) are JLC's own
  EasyEDA footprints. Their CPL rotation needs no offset.
- **U6 SRV05-4** used KiCad's SOT-23-6, which is 180° from JLC's reference.
  It now uses JLC's SOT-23-6 (same as U7), so it needs no offset either.
- **LEDs (KiCad LED_0603).** JLC's reference footprints for C2286 (red) and
  C12624 (green) both have the cathode on the left. KiCad's LED_0603 also
  has the cathode (pad 1) on the left, so the offset is 0. Note: the two
  JLC parts number their pins differently (red K = pin 2, green K = pin 1).
  This does not matter here because placement follows the pad position.
- **R and C (0402/0805)** are not polarised.
- **HT7550 (U3, SOT-89).** Tab and pin 2 are VIN, as in the datasheet. The
  footprint is JLC's own.

**Before paying:** open JLC's 3D/2D placement preview. Check D4/D5 (cathode
mark), U1–U8, D1–D3, D6/D7, J1 and J2. Rotate any part that JLC shows wrong.
This is the CPL risk in PLAN section 6.

## 4. Mechanical parts

See `docs/me-bom.md` and `docs/enclosure.md`. Print `mech/out/base.stl` and
`mech/out/lid.stl`. Get the Molex 146153 antenna and an Amphenol A-2PA-081-100B2 jumper. Cut the jumper in half and solder one half on (me-bom note A).
