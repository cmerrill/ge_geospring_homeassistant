# Fab outputs — rev A (Phase 9)

Status: **ready for review, not ordered**. The user places the order.
Rebuild with `"C:/Program Files/KiCad/10.0/bin/python.exe" -I tools/fab.py`.

## 1. Files (`fab/rev-A/`)

| File | Use at JLCPCB |
|---|---|
| `geospring_adapter_gerbers.zip` | PCB order: 2 layers, 56 × 44 mm, 1.6 mm, HASL lead-free or ENIG, any mask colour |
| `bom_jlc.csv` | PCBA BOM (31 lines, 63 parts) |
| `cpl_jlc.csv` | PCBA placement (63 parts, top side) |
| `hand_assembly.csv` | J1 RJ45 (C385834): solder by hand after PCBA |
| `check.txt` | Output of the checks in section 2 |

PCBA settings: **Economic**, top side, quantity 2 (P-8 minimum is 2).
Buy one J1 (LCSC C385834) with the order, or add it to the LCSC cart.

## 2. Checks done by `tools/fab.py`

| Check | Result |
|---|---|
| DRC with schematic parity | 0 violations, 0 unconnected, 0 parity issues |
| Gerber set | 8 layers + PTH/NPTH drill + drill maps + job file |
| Drill | PTH: 0.3 mm vias, 0.8 mm USB-C shell, 0.914 mm RJ45 pins. NPTH: 3 × 2.2 mm (M2), 2 × 3.4 mm (RJ45 pegs), 2 × 0.6 mm (USB-C pegs) |
| BOM refs = CPL refs | Match (63) |
| LCSC id on every BOM line | Yes |
| Excluded | DNP: C25–C27, D8, Q1, R21–R24, U9, U10 (GEA2). Not on BOM: TP1–TP4, H1–H3. Hand: J1 |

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
mark), U1–U8, D1–D3, D6/D7 and J2. Rotate any part that JLC shows wrong.
This is the CPL risk in PLAN section 6.

## 4. Mechanical parts

See `docs/me-bom.md` and `docs/enclosure.md`. Print `mech/out/base.stl` and
`mech/out/lid.stl`. Get the antenna with a W.FL / MHF III plug (note A).
