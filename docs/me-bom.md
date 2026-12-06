# Mechanical BOM — rev A

Items not assembled by JLC. Quantity per unit; buy for 2 units (P-8).
Status: **draft** (rev A, 4-layer board). Three M3 screws: two hold the board, one closes the lid (docs/enclosure.md).

| # | Item | Part (proposed) | Qty/unit | Source | Notes |
|---|---|---|---|---|---|
| 1 | 2.4 GHz FPC antenna, adhesive, **W.FL / MHF III plug** (option (a), no adapter) | **Kyocera AVX 9000352F0-AE20L0100**: FPC 31 × 30.5 × 0.16 mm (1.6 mm at the cable joint), MHF III plug, Ø0.81 mm cable 100 ± 3 mm, 3M 467 adhesive. 2.4–2.48 / 5.15–7.125 GHz; at 2.4 GHz 3.2 dBi peak, 55 % efficiency | 1 | DigiKey (≈ $4.58, in stock 2026-12-06) | See note A. Datasheet: `datasheets/KyoceraAVX_9000352F0_antenna.pdf` (git-ignored) |
| 2 | Enclosure, 2 parts | 3D printed (PETG or ASA) | 1 set | Self-printed | CadQuery source in `mech/` |
| 3 | Adhesive mount | 3M Command strip, small (≈ 16 mm wide) | 1 | Retail | Lies on the flat base face, between two V-grooves (17 mm between the inner edges). Pull tab points sideways |
| 4 | Patch cable to heater | Cat5e/Cat6 straight, 0.3–1 m | 1 | Retail | T568A or T568B, not crossover |
| 5 | USB cable + 5 V charger | USB-A to USB-C or C to C | 1 | Retail | ≥ 500 mA |
| 7 | Board screws | M3 × 6 thread-forming screw for plastics, pan head, Ø6.0 head max (EJOT PT K30×6 class; alt. ST2.9 × 6.5 DIN 7981 C) | 2 | Würth / Bossard / Amazon kit | H1, H2 into Ø2.5 mm pilots in the base bosses |
| 8 | Closure screw | M3 × 12 thread-forming screw for plastics, pan head (EJOT PT K30×12 class; alt. ST2.9 × 13 DIN 7981 C) | 1 | Same as item 7 | H3, from the base bottom into the lid post |
| 8b | Option for item 8 | M3 × 10 pan-head machine screw (ISO 7045) + M3 × 5.7 heat-set insert (Ruthex RX-M3x5.7 class) | 1 + 1 | Retail | Only with `enclosure.py --insert`. Use if the lid is opened often |
| 6 | Light pipes (optional) | Ø1.75 mm clear PETG filament, 2 × 2 mm stubs | 0–2 | Spare filament | Press into the LED holes in the lid |

**Note A (decided 2026-12-06).** Antenna option (a): an adhesive FPC with a
W.FL / MHF III plug that mates the module directly. No adapter.
- The ESP32-C6-MINI-1U has a third-generation connector (Hirose W.FL,
  I-PEX MHF III, Amphenol AMMC). It is not U.FL/MHF1.
- Part: Kyocera AVX 9000352F0-AE20L0100 (user decision, 2026-12-06). A
  distributor search found no other adhesive 2.4 GHz FPC with an MHF III plug
  and a datasheet. Kyocera 1003893FT (40 × 8 mm) is U.FL only; other
  connectors are a special inquiry. Espressif's TFPD08H10060011 has no public
  drawing.
- Placement (datasheet): the antenna is made to sit over metal, with only
  5 mm of the FPC past the metal edge. It sticks inside the lid roof over the
  board. The feed edge (5.5 mm strip without adhesive, solder joint, cable)
  is 5 mm past the PCB back edge. This replaces the ≥ 10 mm ground clearance
  in R-5.
- Enclosure: two locating ribs on the roof form a corner (front edge, +X
  edge). Push the FPC into the corner, label side down (docs/enclosure.md).
- The antenna covers RESET and BOOT, so they have no pinholes (U-3, U-4).
- Gain above 2.33 dBi (Espressif's certified antenna) is outside the module
  certification. The device is for personal use (requirements section 2), so
  this is accepted. Check A-5 (RSSI) at bring-up.
- The Molex 146153 (MHF1) is no longer used.

