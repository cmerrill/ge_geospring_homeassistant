# Mechanical BOM — rev A

Items not assembled by JLC. Quantity per unit; buy for 2 units (P-8).
Status: **draft** (Phase 8). No screws: the enclosure snaps shut and clamps the board.

| # | Item | Part (proposed) | Qty/unit | Source | Notes |
|---|---|---|---|---|---|
| 1 | 2.4 GHz FPC antenna, adhesive, **W.FL / MHF III / AMMC plug** | Espressif-qualified 3rd-gen FPC antenna (TFPD08H10060011 class, ≤ 2.33 dBi), 60–100 mm cable | 1 | Espressif store / DigiKey / Mouser | See note A. Confirm the plug before ordering |
| 1b | Fallback for item 1 | Molex 146153-0050 (U.FL/MHF1) **plus** an MHF III-to-MHF1 (W.FL-to-U.FL) adapter jumper, ≤ 50 mm | 1 + 1 | DigiKey / Mouser | Keeps the Phase 3 antenna. Adds a mated pair (≈ 0.3 dB loss) |
| 2 | Enclosure, 2 parts | 3D printed (PETG or ASA) | 1 set | Self-printed | CadQuery source in `mech/` |
| 3 | Adhesive mount | 3M Command strip, medium (≤ 48 × 20 mm) | 1 | Retail | Fits the 48 × 20 mm recess on the base |
| 4 | Patch cable to heater | Cat5e/Cat6 straight, 0.3–1 m | 1 | Retail | T568A or T568B, not crossover |
| 5 | USB cable + 5 V charger | USB-A to USB-C or C to C | 1 | Retail | ≥ 500 mA |
| 6 | Light pipes (optional) | Ø1.75 mm clear PETG filament, 2 × 2 mm stubs | 0–2 | Spare filament | Press into the LED holes in the lid |

**Note A (Phase 6 finding).** The ESP32-C6-MINI-1U has a third-generation
antenna connector: Hirose W.FL, I-PEX MHF III or Amphenol AMMC. It is **not**
U.FL/MHF1. The Molex 146153 has an MHF1 plug, so it does not mate directly.
The datasheet names TFPD08H10060011 as the certified antenna. Item 1 now
needs a 3rd-gen plug; item 1b keeps the Molex antenna with an adapter.

Antenna option (c) only: add a U.FL-to-U.FL jumper (~50 mm, 1.13 mm cable).
