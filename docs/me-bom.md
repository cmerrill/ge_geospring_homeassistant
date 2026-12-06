# Mechanical BOM — rev A

Items not assembled by JLC. Quantity per unit; buy for 2 units (P-8).
Status: **draft** (rev A, 4-layer board). Three M3 screws: two hold the board, one closes the lid (docs/enclosure.md).

| # | Item | Part (proposed) | Qty/unit | Source | Notes |
|---|---|---|---|---|---|
| 1 | 2.4 GHz FPC antenna, adhesive, **W.FL / MHF III / AMMC plug** | Espressif-qualified 3rd-gen FPC antenna (TFPD08H10060011 class, ≤ 2.33 dBi), 60–100 mm cable | 1 | Espressif store / DigiKey / Mouser | See note A. Confirm the plug before ordering |
| 1b | Fallback for item 1 | Molex 146153-0050 (U.FL/MHF1) **plus** an MHF III-to-MHF1 (W.FL-to-U.FL) adapter jumper, ≤ 50 mm | 1 + 1 | DigiKey / Mouser | Keeps the Phase 3 antenna. Adds a mated pair (≈ 0.3 dB loss) |
| 2 | Enclosure, 2 parts | 3D printed (PETG or ASA) | 1 set | Self-printed | CadQuery source in `mech/` |
| 3 | Adhesive mount | 3M Command strip, small (≈ 16 mm wide) | 1 | Retail | Fits the 17 mm recess across the base. Pull tab points sideways |
| 4 | Patch cable to heater | Cat5e/Cat6 straight, 0.3–1 m | 1 | Retail | T568A or T568B, not crossover |
| 5 | USB cable + 5 V charger | USB-A to USB-C or C to C | 1 | Retail | ≥ 500 mA |
| 7 | Board screws | M3 × 6 thread-forming screw for plastics, pan head, Ø6.0 head max (EJOT PT K30×6 class; alt. ST2.9 × 6.5 DIN 7981 C) | 2 | Würth / Bossard / Amazon kit | H1, H2 into Ø2.5 mm pilots in the base bosses |
| 8 | Closure screw | M3 × 12 thread-forming screw for plastics, pan head (EJOT PT K30×12 class; alt. ST2.9 × 13 DIN 7981 C) | 1 | Same as item 7 | H3, from the base bottom into the lid post |
| 8b | Option for item 8 | M3 × 10 pan-head machine screw (ISO 7045) + M3 × 5.7 heat-set insert (Ruthex RX-M3x5.7 class) | 1 + 1 | Retail | Only with `enclosure.py --insert`. Use if the lid is opened often |
| 6 | Light pipes (optional) | Ø1.75 mm clear PETG filament, 2 × 2 mm stubs | 0–2 | Spare filament | Press into the LED holes in the lid |

**Note A (Phase 6 finding).** The ESP32-C6-MINI-1U has a third-generation
antenna connector: Hirose W.FL, I-PEX MHF III or Amphenol AMMC. It is **not**
U.FL/MHF1. The Molex 146153 has an MHF1 plug, so it does not mate directly.
The datasheet names TFPD08H10060011 as the certified antenna. Item 1 now
needs a 3rd-gen plug; item 1b keeps the Molex antenna with an adapter.

Antenna option (c) only: add a U.FL-to-U.FL jumper (~50 mm, 1.13 mm cable).
