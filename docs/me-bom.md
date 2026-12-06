# Mechanical BOM — rev A

Items not assembled by JLC. Quantity per unit; buy for 2 units (P-8).
Status: **draft** (rev A, 4-layer board). Three M3 screws: two hold the board, one closes the lid (docs/enclosure.md).

| # | Item | Part (proposed) | Qty/unit | Source | Notes |
|---|---|---|---|---|---|
| 1 | 2.4 GHz FPC antenna, adhesive, U.FL (MHF1) plug, plus a W.FL / MHF III pigtail (option (a), see note A) | **Molex 146153-0050**: FPC 35 × 9 × 0.1 mm, cable off a long edge at 90°, balanced dipole, ground-plane independent, Ø1.13 mm cable 50 mm, 3M 9077 adhesive. 2.4–2.5 / 5.15–5.85 / 5.925–7.125 GHz; at 2.4 GHz 3.2 dBi peak, > 78 % efficiency. Pigtail: **Amphenol RF A-2PA-081-100B2**, AMMC to AMMC, Ø0.81 mm, 100 mm. Cut in half: two 50 mm pigtails (2 units) | 1 antenna + ½ jumper | Antenna: LCSC C916292 (≈ $2.64, 82 in stock 2026-12-06), Farnell / element14 3107399. Jumper: DigiKey A-2PA-081-100B2 (in stock 2026-12-06) | See note A. Datasheet: `datasheets/Molex_146153_MOLEX-146153.pdf` (git-ignored) |
| 2 | Enclosure, 2 parts | 3D printed (PETG or ASA) | 1 set | Self-printed | CadQuery source in `mech/` |
| 3 | Adhesive mount | 3M Command strip, small (≈ 16 mm wide) | 1 | Retail | Lies on the flat base face, between two V-grooves (17 mm between the inner edges). Pull tab points sideways |
| 4 | Patch cable to heater | Cat5e/Cat6 straight, 0.3–1 m | 1 | Retail | T568A or T568B, not crossover |
| 5 | USB cable + 5 V charger | USB-A to USB-C or C to C | 1 | Retail | ≥ 500 mA |
| 7 | Board screws | M3 × 6 thread-forming screw for plastics, pan head, Ø6.0 head max (EJOT PT K30×6 class; alt. ST2.9 × 6.5 DIN 7981 C) | 2 | Würth / Bossard / Amazon kit | H1, H2 into Ø2.5 mm pilots in the base bosses |
| 8 | Closure screw | M3 × 12 thread-forming screw for plastics, pan head (EJOT PT K30×12 class; alt. ST2.9 × 13 DIN 7981 C) | 1 | Same as item 7 | H3, from the base bottom into the lid post |
| 8b | Option for item 8 | M3 × 10 pan-head machine screw (ISO 7045) + M3 × 5.7 heat-set insert (Ruthex RX-M3x5.7 class) | 1 + 1 | Retail | Only with `enclosure.py --insert`. Use if the lid is opened often |
| 6 | Light pipes (optional) | Ø1.75 mm clear PETG filament, 2 × 2 mm stubs | 0–2 | Spare filament | Press into the LED holes in the lid |

**Note A (decided 2026-12-06, changed 2026-12-06).** Antenna option (a):
an adhesive FPC on the inside of the lid back wall, 11 mm behind the PCB.
- The ESP32-C6-MINI-1U has a third-generation connector (Hirose W.FL,
  I-PEX MHF III, Amphenol AMMC). It is not U.FL/MHF1.
- Part: Molex 146153-0050 (user decision: back-wall redesign). It is a
  balanced dipole and does not need a ground plane. It is easy to get.
- Connector: the Molex has a U.FL (MHF1) plug. Replace its cable with a
  pigtail that mates the module. The module datasheet lists Hirose W.FL,
  I-PEX MHF III and Amphenol AMMC as compatible. Hirose W.FL jumpers are
  obsolete at DigiKey (2026-12-06), so use Amphenol A-2PA-081-100B2
  (AMMC both ends, Ø0.81 mm, 100 mm, active). Cut it in half: one 50 mm
  pigtail per unit. The cable route is 22 mm from the flex edge, plus
  ≈ 5 mm on the flex face, so 50 mm leaves slack.
- Solder: remove the Molex cable from the feed pads. Strip the pigtail and
  solder the centre and the braid to the same pads. Keep the unshielded
  part ≤ 2 mm. Coil any extra length in the bay.
- Was: Kyocera AVX 9000352F0 (31 × 30.5 mm on-metal FPC, MHF III plug) on
  the lid roof. Dropped: the roof spot needs an on-metal antenna, and the
  user wants a common U.FL part.
- Enclosure: the top edge butts against the roof, the +X end against one
  rib (docs/enclosure.md). RESET and BOOT have pinholes again (U-3, U-4).
- Gain above 2.33 dBi (Espressif's certified antenna) is outside the module
  certification. The device is for personal use (requirements section 2), so
  this is accepted. Check A-5 (RSSI) at bring-up.
- The Molex 146153 (MHF1) is no longer used.

