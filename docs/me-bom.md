# Mechanical BOM — rev A

Items not assembled by JLC. Quantity per unit; buy for 2 units (P-8).
Status: **draft** (rev A, 4-layer board). Three M3 screws: two hold the board, one closes the lid (docs/enclosure.md).

| # | Item | Part (proposed) | Qty/unit | Source | Notes |
|---|---|---|---|---|---|
| 1 | 2.4 GHz FPC antenna, adhesive, **W.FL / MHF III plug** (option (a), no adapter) | **Preferred:** Espressif certified 3rd-gen antenna TFPD08H10060011 (≤ 2.33 dBi, native MHF III plug) | 1 | Espressif sales / Espressif store | See note A. Confirm its size fits the ribs (≤ 41 × 9 mm) before you order |
| 1a | Default for item 1 (published drawing) | Kyocera AVX **1003893FT**, 40.0 × 8.0 × 0.2 mm, 2.4–2.485 GHz, 3.3 dBi peak, 87 % efficiency, 1.13 mm cable, 3M 468 adhesive. Order the **MHF III / W.FL** connector variant, 50–100 mm cable | 1 | Kyocera AVX (antenna.info@kyocera-avx.com), via DigiKey / Mouser | Stock parts (-AA10L0050/-L0100) have a U.FL plug and do **not** mate. The MHF III variant is a catalogue option on request |
| 2 | Enclosure, 2 parts | 3D printed (PETG or ASA) | 1 set | Self-printed | CadQuery source in `mech/` |
| 3 | Adhesive mount | 3M Command strip, small (≈ 16 mm wide) | 1 | Retail | Lies on the flat base face, between two V-grooves (17 mm between the inner edges). Pull tab points sideways |
| 4 | Patch cable to heater | Cat5e/Cat6 straight, 0.3–1 m | 1 | Retail | T568A or T568B, not crossover |
| 5 | USB cable + 5 V charger | USB-A to USB-C or C to C | 1 | Retail | ≥ 500 mA |
| 7 | Board screws | M3 × 6 thread-forming screw for plastics, pan head, Ø6.0 head max (EJOT PT K30×6 class; alt. ST2.9 × 6.5 DIN 7981 C) | 2 | Würth / Bossard / Amazon kit | H1, H2 into Ø2.5 mm pilots in the base bosses |
| 8 | Closure screw | M3 × 12 thread-forming screw for plastics, pan head (EJOT PT K30×12 class; alt. ST2.9 × 13 DIN 7981 C) | 1 | Same as item 7 | H3, from the base bottom into the lid post |
| 8b | Option for item 8 | M3 × 10 pan-head machine screw (ISO 7045) + M3 × 5.7 heat-set insert (Ruthex RX-M3x5.7 class) | 1 + 1 | Retail | Only with `enclosure.py --insert`. Use if the lid is opened often |
| 6 | Light pipes (optional) | Ø1.75 mm clear PETG filament, 2 × 2 mm stubs | 0–2 | Spare filament | Press into the LED holes in the lid |

**Note A (closed 2026-12-06).** Decision: antenna option (a), an adhesive
FPC with a W.FL / MHF III plug that mates the module directly. No adapter.
- The ESP32-C6-MINI-1U has a third-generation connector (Hirose W.FL,
  I-PEX MHF III, Amphenol AMMC). It is not U.FL/MHF1.
- Espressif certified the module with TFPD08H10060011 (datasheet v1.5,
  section 10.2: max 2.33 dBi). No public drawing was found; buy it from
  Espressif if you can.
- Off-the-shelf MHF III FPCs with a drawing are rare. Kyocera AVX
  9000352F0-AE20L0100 (DigiKey, MHF III, 3.2 dBi) is 31 × 30.5 mm. It does not
  fit the back wall (18 mm high) and the roof has the switch tubes and light
  guide. So it is not used.
- The enclosure ribs take a 40 × 8 mm FPC (`ANT_L` = 41, `ANT_W` = 9 in
  `mech/enclosure.py`). For another antenna, set these two numbers.
- Gain above 2.33 dBi (e.g. 1003893FT, 3.3 dBi) is outside the module
  certification. The device is for personal use (requirements section 2), so
  this is accepted. Check A-5 (RSSI) at bring-up.
- The Molex 146153 (MHF1) is no longer used.

