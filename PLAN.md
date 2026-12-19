# GE GeoSpring → Home Assistant Adapter — Plan

A small board that connects to the RJ45 service port on a GE GeoSpring heat
pump water heater. It reads the appliance bus and publishes data to Home
Assistant. Fab and assembly at JLCPCB. Enclosure is 3D printed.

Status legend: `[ ]` todo, `[~]` in progress, `[x]` done, `[R]` needs user review.

---

## 1. Decisions so far

| Topic | Decision | Notes |
|---|---|---|
| MCU / radio | ESP32-C6-MINI-1U (W.FL/MHF III connector) | WiFi now, Zigbee/Thread later on same hardware. Economic PCBA eligible |
| Firmware (v1) | ESPHome + [esphome-gea](https://github.com/mguaylam/esphome-gea) over WiFi | Zigbee firmware is a later phase |
| Appliance link | RJ45 jack on PCB + short straight patch cable | No strain on the heater's jack |
| Power | USB-C **and** appliance power (RJ45 pins 1/3, 4.3–15 V) | USB-C also gives programming and logs (C6 native USB) |
| Bus support | GEA3 (full duplex, 230400 baud) fitted. GEA2 (single wire, 19200 baud) in schematic + PCB but **DNP** at fab | Mark GEA2-only parts with KiCad "DNP" attribute; exclude from JLC BOM/CPL in phase 9 |
| Review format | Each `[R]` review is a section of one HTML artifact page (diagrams, tables, renders) | Source `docs/review/index.html`. It is a static page: open it in a browser. Regenerate its images with `bash tools/render_pcb.sh` (`pcb/`), `mech/.venv/Scripts/python.exe mech/render.py` (`mech/`) and `kicad-cli sch export svg` (`sch/`). To share it, publish the folder as a web page or artifact |
| Antenna | Separate 2.4 GHz antenna inside the enclosure, on the ME BOM, via U.FL | Adhesive FPC antenna or pigtail to small antenna board; decide in phase 3/8 |
| Fab | JLCPCB **Economic PCBA**, top-side only, prefer Basic parts | Every PCB part must be Economic-eligible |
| ECAD | KiCad 10.0 at `C:\Program Files\KiCad\10.0` | Not on PATH; scripts call it by full path |
| Mounting | 3M Command strip (adhesive pad) | Flat enclosure back |
| Quantity | JLC minimums: 5 PCBs, 2 assembled | ME BOM for 2 units |
| Routing | KiCadRoutingTools + manual tweaks allowed | Final check is KiCad DRC |
| Size | Goal, not a limit | Re-evaluate in phases 6 and 8 |
| Part brands | Smaller brands OK if real/reputable with a full datasheet | Revisit in phases 5 and 9 for cost |
| Antenna | Option (a): FPC antenna with W.FL/MHF III plug (Molex 146153 + adapter as fallback) | Phase 6 change: module is not U.FL |
| VCS | git, commit at the end of each phase | |

## 2. Open questions (answer before or during the phase listed)

1. ~~Water heater model number~~ **Answered: PH40S10BPY** (GE Profile
   GeoSpring, 40 gal). Same family as the PH65S10BPY in esphome-gea, so the
   heater uses GEA3 at address 0xC0. Confirm tank size ERD 0x4041 reads 40.
   GEA2 stays on the board for other GE appliances.
2. ~~Jack location / mounting~~ **Answered:** adhesive pad (Command strip).
3. ~~USB-C use~~ **Default accepted:** power and data (flashing, logs).
4. ~~User interface~~ **Default accepted:** status LED, bus LED, BOOT and
   RESET pinholes.
5. ~~Quantity~~ **Answered:** JLC minimums.
6. ~~Power priority~~ **Default accepted:** USB wins.
7. **Board layers** (phase 6). Proposed: 2-layer, 1.6 mm. 4-layer if routing
   needs it.
8. **Antenna type** (phase 3/8). (a) Adhesive FPC antenna with U.FL cable;
   (b) U.FL jumper to a small separate antenna board; or (c) U.FL jumper to
   a chip/trace antenna on the main board (own U.FL + matching network).
   Decide on size, cost and RF.
9. **Which heater port the adapter uses** (rev A is already ordered; settle before bring-up). Both heater
   RJ45 ports are taken: left = GE CTA-2045 module, upper right = automatic
   shut-off switch. Candidate: the CTA module's "Accessory" jack. It is
   unverified. Run `docs/accessory-port-test.md`. Do not unplug the CTA
   module (fault F96) or the shut-off switch (leak protection).
   **2026-12-19: the heater main port works** with the CTA module unplugged
   (RX, TX, subscribe, 141 ERDs). No F96 in two short sessions.
   **2026-12-19: decided — use the CTA module's accessory jack.** With the
   module in place, rev A gets the same 141 ERDs there. No faults.

## 3. Reference design findings (FirstBuild Home Assistant Adapter v1.0)

Source: `geappliances/home-assistant-adapter` repo, `doc/schematic-v1.0.pdf`
(BSD-3-Clause). The product is sold out. A copy of the schematic goes in
`docs/reference/` during phase 3.

RJ45 (J102, TE 5555164-1) pinout as drawn:

| Pin | Net | Direction (adapter view) |
|---|---|---|
| 1 | J_PIN1 — appliance power (4.3–15 V) | in |
| 2 | NC | — |
| 3 | J_PIN3 — appliance power (4.3–15 V), alternate | in |
| 4 | J_GEA3_RX | in |
| 5 | J_GEA3_TX | out |
| 6 | NC | — |
| 7 | GEA2 (single wire, bidirectional) | in/out |
| 8 | GND | — |

Circuit notes:
- **Power input:** each of pins 1 and 3 has a PMOS (DMP3030SN) for reverse
  protection, an SMF16A TVS, and a TPS22810 load switch with UVLO. Schottky
  diodes (MBR0540) OR them into V_INPUT. An AP2204K-5.0 LDO makes 5 V. The
  XIAO module makes its own 3.3 V.
- **GEA3:** 5 V logic, not inverted. TX: MCU 3.3 V → 74VHC1GT125 (5 V
  supply, TTL inputs) → 100 Ω → jack. RX: jack → 100 Ω → 10 k pull-up to
  5 V, BAV99 clamps → 74VHC1GT125 (3.3 V supply) → MCU.
- **GEA2:** single wire, open-collector style. TX via 74VHC1G07 → DTA143XU,
  RX via 74VHC1G135 Schmitt buffer, 120 Ω series, BAV99 clamps.
- **Power concern:** an LDO from up to 15 V at WiFi peak current is hot. We
  will use a small buck converter instead (phase 3/4).

Water heater data points (from esphome-gea `devices/water-heater/PH65S10BPY.yaml`,
community reverse-engineered): mode 0x4020, user setpoint 0x4024 (°F × 10),
tank temp 0x4060, lower tank temp 0x405F, relay status 0x4068
(compressor/elements/fan), current 0x4065, voltage 0x4066. GEA3 destination
address 0xC0.

## 4. Repository layout

```
PLAN.md
docs/            requirements, block diagram, review notes, reference/
datasheets/      downloaded PDFs (one per selected part)
hw/kicad/        KiCad 9 project (schematic, PCB, project libraries)
hw/lib/          symbols/footprints/3D models from jlc-cli
mech/            CadQuery scripts + STEP/STL outputs
fab/             Gerbers, drill, BOM, CPL, renders (per revision)
firmware/        ESPHome YAML (later: Zigbee firmware)
tools/           helper scripts (checks, exports)
```

## 5. Phases

Each phase ends with a git commit. Phases marked `[R]` stop for user review.
Going back to an earlier phase is expected. Record each loop-back in the
change log (section 7).

### Phase 1 — Tools check `[x]`

Reinstall everything with `tools/setup.ps1`.

| Tool | Version | Smoke test (2026-12-05) |
|---|---|---|
| KiCad + `kicad-cli` + `pcbnew` Python | 9.0.7 (removed) | Pass: ERC on demo, DRC, Gerber, drill, CPL, STEP export |
| KiCad 10 (`C:\Program Files\KiCad\10.0\bin`) | 10.0.8 | Pass: pcbnew Python board build, router round-trip keeps v20260206 format, DRC 0/0, Gerber, drill, STEP. ERC not yet run (no demo schematics shipped); first ERC in phase 5 |
| Python, uv, Node, git | 3.12 / — / 26.7 / 2.43 | Pass |
| jlc-cli (`npx @jlcpcb/cli`) | 0.5.0 | Pass: `search --json` gives LCSC id, stock, Basic/Extended, PCBA type |
| KiCadRoutingTools (`tools/ext/`, own `.venv`) | Rust router v0.24.3 (prebuilt) | Pass: routed a KiCad 9 test board; KiCad DRC 0 violations, 0 unconnected |
| CadQuery (`mech/.venv`) | 2.8.0 | Pass: solid with fillets, STEP export |
| PyMuPDF | via `uv run --with pymupdf` | Pass: rendered reference schematic PDF |
| openEMS | not installed | Only if antenna placement needs simulation |

Phase 1 notes:
- The router's sample boards are KiCad 10 format and KiCad 9 cannot open
  them. The router keeps the format of our own KiCad 9 files, so this does
  not affect us.
- jlc-cli `search` and `install` need `--json` / `-y` when run by script.
  Without them, the TUI starts and the command exits with code 255.
- **Finding for phase 3:** ESP32-C6-MINI-1 variants with the PCB antenna
  show `pcba_type: standard-only` at JLC. Only the -1U (U.FL connector, no
  PCB antenna) shows Economic. **Resolved:** use the -1U with a separate
  antenna inside the enclosure, and stay on Economic PCBA.
- KiCad 10 replaced KiCad 9. Re-test results are in the KiCad 10 row below.

### Phase 2 — Requirements `[x]` — accepted in `docs/requirements.md`

- Write `docs/requirements.md` from section 1 and the answers to section 2.
- Include: functional, electrical (rails, current budget, ESD), mechanical
  (max size target, mounting), RF (antenna keep-out), manufacturing (JLC
  rules) and out-of-scope items.
- Size target: smaller than ~45 × 30 mm PCB (to confirm after parts are picked).

### Phase 3 — Research, part selection, datasheets `[x]` — approved in `docs/parts.md`, `docs/me-bom.md`; 25 datasheets in `datasheets/` (PDFs gitignored, re-fetch with `tools/fetch_datasheets.py`)

- Confirm the GeoSpring bus (model number) and GEA3 electrical levels.
- Select parts with jlc-cli. Prefer JLC Basic parts. Check stock (> 500) and
  footprint availability. Candidates:
  - ESP32-C6-MINI-1U (-N4 or -H4), U.FL connector. Must be Economic-eligible.
  - Antenna (ME BOM): 2.4 GHz FPC adhesive antenna with ≤ 100 mm U.FL cable
    (e.g. Molex 146153 / 2042811 class), or a pigtail to a small antenna
    board. Compare size, gain, price, availability. Download datasheets.
  - USB-C receptacle (16-pin, SMT, power + USB2), 5.1 k CC resistors.
  - RJ45 jack: SMT or THT? Economic PCBA is SMT-focused. Check JLC options for
    THT/hand-solder; otherwise use a low-profile SMT jack.
  - Buck regulator (≥ 17 V input, 5 V out, ~500 mA) for appliance power.
  - 3.3 V LDO (≥ 500 mA, low dropout from 5 V).
  - Power OR-ing: ideal diode or Schottky between USB 5 V and buck 5 V.
  - Input protection: TVS (SMF16A class), reverse-polarity PMOS.
  - Level shifters: 74xx1G125/1GT125, 1G07, 1G135 (or a 2-channel equivalent
    to cut part count), BAV99 clamps.
  - LEDs, buttons, passives in 0402/0603 Basic.
- Download each datasheet to `datasheets/` and note key specs in
  `docs/parts.md` (JLC number, Basic/Extended, stock, price, footprint).

### Phase 4 — EE block diagram `[x]` — approved in `docs/block-diagram.md` + `.svg`

- `docs/block-diagram.md` with a Mermaid or SVG diagram: power sources,
  OR-ing, rails, ESP32-C6, GEA3 and GEA2 interfaces, USB, LEDs/buttons, RJ45.
- Power budget table (peak WiFi TX ~350 mA at 3.3 V).
- GPIO map for the ESP32-C6 (avoid strapping pins for bus signals).

### Phase 5 — Schematic + ERC `[R]` — drafted, awaiting review. Generated by `tools/gen_sch.py` (netlist source of truth) into `hw/kicad/geospring_adapter.kicad_sch`; values in `docs/design-calcs.md`; PDF in `docs/schematic.pdf`. ERC 0/0; netlist checked 280/280 pins.

- KiCad 10 schematic in `hw/kicad/`, hierarchical sheets: power, MCU, bus,
  USB/UI.
- Symbols/footprints from jlc-cli into project libraries (not global).
- Every part gets the `LCSC` field for BOM export.
- Run `kicad-cli sch erc`, fix or waive every item with a reason.
- Export a PDF and PNG of each sheet for review.

### Phase 6 — PCB planning `[R]` (drafted, see docs/pcb-plan.md)

- Board outline and size, from the enclosure concept.
- Connector placement: USB-C and RJ45 on board edges, cable exits on one or
  two sides.
- ESP32-C6-MINI-1U placed so the U.FL connector is reachable for mating and
  the cable can run to the antenna position without sharp bends.
- Critical placement: decoupling next to module and regulators, buck loop
  small, protection parts next to the RJ45.
- Stackup: 2-layer 1.6 mm (or 4-layer if needed), solid GND on bottom.
- Net classes: power 0.4–0.5 mm, signal 0.2 mm, JLC clearances.
- Write the plan to `docs/pcb-plan.md`.

### Phase 7 — PCB layout, routing, DRC `[R]` (routed, DRC clean)

- Place parts by script (pcbnew Python) from the plan, then tune.
- Route with KiCadRoutingTools (`route_planes.py` for GND, `route.py` for
  the rest), then hand-fix with pcbnew scripts where needed.
- JLC design rules in the board setup. Run `kicad-cli pcb drc` with zero
  errors and zero unconnected items.
- Export a 3D STEP of the board for the enclosure.
- Render top/bottom PNGs for review.

### Phase 8 — Housing design `[R]` (drafted, see docs/enclosure.md)

- CadQuery script in `mech/`, parameters from the board STEP.
- Two-part snap or screw shell, 3D-printable without supports where possible.
- Openings: USB-C, RJ45, LED light pipes or windows, BOOT/RESET pinholes.
- Antenna pocket or flat wall area, ≥ 10 mm from the PCB ground where
  possible, away from cables. U.FL cable route with no pinch points.
- No metal near the antenna.
- Mounting: flat back face sized for a Command strip, pull tab reachable.
  Cables exit parallel to the mounting face.
- Write `docs/me-bom.md` (antenna, adhesive strip, cables, light pipes).
- Check fit against the board STEP (interference check in CadQuery).
- Loop back to phase 6/7 if the board shape should change.

### Phase 9 — Fab outputs and verification `[R]` (drafted, see docs/fab.md; **ordered**, reported 2026-12-07)

- Export with `kicad-cli`: Gerbers, drill, JLC BOM (Comment, Designator,
  Footprint, LCSC), CPL (position file, JLC column names).
- Verify:
  - Re-render Gerbers to PNG; compare with the PCB renders.
  - Every BOM line has a valid LCSC number in stock.
  - CPL rotation for each part against the JLC preview (known offsets for
    SOT-23, USB-C, modules).
  - Footprint pads match the datasheet land patterns (spot-check every
    unique footprint).
  - Board size, layer count, thickness, and finish match the order.
- Zip to `fab/rev-A/`. Tag the commit `rev-A`.

### Phase 10 — Order and bring-up (after this plan)

- **Gate (rev A is already ordered, so this now gates bring-up):** do not
  connect rev A to any heater port until `docs/accessory-port-test.md`
  (acceptance A-7) has been run and its result recorded. Both heater ports are taken, so
  the only candidate is the CTA module's accessory jack. Decision:

  | Test result | Action |
  |---|---|
  | Frames from 0xC0 on the jack | Add TX disable and optional appliance power (I-8, I-9) to rev A, regenerate, order. Bring up RX-only first. |
  | Frames only from 0x6F | Jack shows the module's traffic. Rev A cannot reach the heater there. Find another port plan before ordering. |
  | Silence | Accessory jack unusable. Same as above. |
  | Rev A (already ordered) | Remove R18 by hand for RX-only tests. No respin needed to test. If a TX-capable design is needed, plan a rev B with I-8 and I-9. |

- User places the JLC order (Claude does not place orders).
- Bring-up checklist: rails, USB enumerate, flash ESPHome, GEA3 traffic.
- Firmware: `firmware/geospring.yaml` from the PH65S10BPY config. **Drafted 2026-12-06**, compiles; see `firmware/README.md` for the bring-up checks.
- Later: Zigbee firmware on the ESP32-C6.
- **Exploratory (not decided): in-line proxy between heater and CTA module.**
  The user is in a utility program that uses the CTA-2045 module, so the
  module must stay connected and responsive. Idea: a rev B board sits between
  the heater port and the module's control jack, subscribes to the heater
  once, forwards traffic to the module, and publishes to Home Assistant.
  Needs:
  - Two GEA3 ports. Rev A has one (its second UART is the DNP GEA2 circuit).
  - A fail-safe bypass (relay or analog switch, closed when unpowered or when
    the ESP hangs), so a crash or OTA reboot never drops the module (F96).
  - Custom forwarding firmware. esphome-gea is a single-hub client and cannot
    forward. GE's `tiny-gea-api` has a `forward()` call that keeps the source
    address. ACK behaviour, timing and addressing need sniff data first.
  - A check of the utility program terms. A dropped or delayed message could
    cost the program discount.
  Benefit: control from Home Assistant without TX contention, and one
  subscriber toward the heater. Cheaper first step: a read-only tap with TX
  removed (R18 off on rev A), which needs no new hardware. Revisit only if
  the sniff capture (`docs/accessory-port-test.md`) shows the tap is not
  enough and control is required.

## 6. Risks

| Risk | Mitigation |
|---|---|
| No free heater RJ45 port: the left port holds the CTA-2045 module and the upper-right port holds the shut-off switch. The only candidate is the CTA module's accessory jack, which is undocumented and untested | Run `docs/accessory-port-test.md` (DMM + UART sniff, no board needed) before connecting rev A. Keep TX off (remove R18 on rev A) until it is a proven pass-through |
| Our TX could collide with the CTA module's TX on a shared line and raise F96 | Add a hardware TX-disable (R18 no-fit or an output-enable buffer in place of U7) if the test shows a shared line |
| Wrong bus for this heater model | Support GEA2 + GEA3; confirm model in phase 3 |
| Appliance power too weak for WiFi peaks | USB-C as primary; bulk capacitance; measure at bring-up |
| Part out of stock at order time | Check stock in phase 9; keep alternates in `docs/parts.md` |
| Antenna detuned by enclosure, ground or cables | Follow antenna vendor clearances; plastic only near antenna; check RSSI at bring-up |
| U.FL connector unmated in shipping or by pull | Retain cable in the enclosure; U.FL rated for few mating cycles, mate once |
| CPL rotation errors at JLC | Check every part in the JLC 3D preview |
| Reverse-engineered ERDs incomplete | Firmware can log raw ERDs for discovery |

## 7. Change log

- 2026-12-05 — Plan created. Decisions: ESP32-C6 WiFi-first, RJ45 jack +
  patch cable, USB-C + appliance power, GEA2 + GEA3. Heater model is
  PH40S10BPY (GEA3).
- 2026-12-05 — Phase 1 done. Chose JLC Standard PCBA for the PCB-antenna
  module. Switching ECAD to KiCad 10. Phase 2 requirements drafted.
- 2026-12-05 — Phase 2 review: back to **Economic PCBA**, ESP32-C6-MINI-1U
  with a separate antenna in the enclosure (ME BOM). Adhesive-strip mount.
  JLC minimum quantities. Size is a goal, not a limit. Manual routing
  tweaks allowed. Phase 2 accepted.
- 2026-12-05 — Antenna option (c) added: chip/trace antenna on the main
  board via U.FL jumper. Phase 3 parts drafted; recommend Molex 146153 FPC
  antenna (option a). Power path: Schottky OR → TPS2121 (USB priority) →
  TPS62933 3V3 buck + HT7550 5V LDO.
- 2026-12-05 — Phase 4 drafted. GEA2 RX changed to SN74LVC1G14 (inverting;
  GEA2 bus is idle-low). Bus TX kept off U0TXD (boot ROM output). Added
  VIN_SENSE ADC and TPS2121 status to GPIOs.
- 2026-12-05 — GEA2 parts stay in schematic/PCB but are DNP at fab. Reviews
  move to HTML artifact pages.
- 2026-12-05 — Phase 4 approved. Phase 5 drafted: TPS2121 PR1 47k/15k
  (USB priority above 4.38 V), CP2/OV1 to GND, OV2 33k/2.2k (17 V), ILM 100k
  (1.24 A; 0.6 A not reachable). Buck 1.2 MHz, 47k/15k FB (3.307 V).
  SRV05-4 and LEDs use KiCad standard symbols. EasyEDA symbol pin types
  fixed in the project libraries.
- 2026-12-05 — Schematic cleanup accepted for review (one sheet per IC
  block). Phase 6 finding: ESP32-C6-MINI-1U antenna connector is W.FL /
  MHF III, not U.FL; ME BOM antenna changed (Molex + adapter is fallback).
- 2026-12-05 — Phases 6–7 drafted: 56 × 44 mm 2-layer board, connectors on
  the bottom edge, autorouted with KiCadRoutingTools, DRC 0/0/0. ESP32 NC
  pins changed to no_connect type (no connectivity change otherwise).
- 2026-12-05 — Phase 8 drafted: 61 × 61 × 23 mm two-part snap enclosure,
  antenna bay 13 mm behind the board, pinholes and LED guides, Command-strip
  recess. Fit check: 0 overlaps with the board STEP. USB-C moved flush with
  the board edge (rerouted, DRC still clean).
- 2026-12-05 — Phase 9 drafted: Gerbers, JLC BOM/CPL in fab/rev-A, checks
  pass (DRC 0/0/0, BOM = CPL). U6 moved to JLC's SOT-23-6 footprint so no
  CPL rotation offsets are needed. J1 is hand-soldered. Not ordered.
- 2026-12-06 — Antenna back to the lid back wall (user request): Molex
  146153 (U.FL, ground-plane independent) with a W.FL / MHF III pigtail
  soldered on. Bay 11 mm, enclosure 48.8 × 51.2 × 22.6 mm, RESET/BOOT
  pinholes restored. Fit and print checks pass. Kyocera 9000352F0 dropped.
- 2026-12-06 — Firmware drafted in `firmware/`: ESPHome 2026.11 +
  esphome-gea (pinned commit), ESP-IDF, ESP32-C6. GEA3 on GPIO19/20 at
  0xC0, HA `water_heater` entity in °F (Hybrid = eco, Vacation = off/away),
  setpoint 95–125 °F, LEDs (red = status, green = bus), TPS2121 ST power
  source, VIN_APP sense, BOOT 10 s hold = factory reset. esphome-gea allows
  one hub, so GEA2 is a separate package that replaces the GEA3 hub.
- 2026-12-07 — Port finding: both heater RJ45 ports are in use (left = CTA-2045
  module, upper right = shut-off switch). The adapter would have to use the
  CTA module's accessory jack, which GE does not document. Added
  `docs/accessory-port-test.md` (DMM + UART sniff, no board needed) and open
  question 9. esphome-gea always transmits (subscribe, keep-alive, ACKs), so
  a shared line risks TX contention with the CTA module. Possible board
  change if the test passes: TX-disable (R18 no-fit or output-enable buffer
  for U7) and optional appliance power. No design change made yet.
- 2026-12-07 — User reports rev A is already ordered. The accessory port test now gates
  bring-up, not the order. Rev A has no TX disable: remove R18 for RX-only use
  until the port is proven. A TX-capable fix (I-8, I-9) would be a rev B.
- 2026-12-07 — Added an exploratory idea (not a decision): a rev B in-line proxy between
  the heater and the CTA module. Notes the two-port, bypass, firmware and utility-program
  risks. See Phase 10 notes.
- 2026-12-19 — Port test: rev A works on the heater main port with the CTA
  module unplugged. `geospring.yaml` subscribed and got 141 ERDs, including
  all 26 it uses. No board change needed for this port. The heater's `0xB8`
  frames to the CTA module carry the same values (F100 = 0x4068 and so on).
  No F96 fault seen yet. Still open: writes, Home Assistant, a long run for
  F96, and the CTA accessory jack. Details in `docs/accessory-port-test.md`.
- 2026-12-19 — Port decision: the adapter uses the CTA module's Accessory
  jack. Rev A (TX on) got all 141 ERDs there with the module in place and
  no heater faults. The 12-18 silence was because the module only answers
  requests. Keep the CTA module. No board change. Enclosure work resumes.
- 2026-12-19 — Review page: removed the private artifact link before going
  public. `docs/review/index.html` is a static page. The Review format row
  lists the commands that regenerate its images.
- 2026-12-19 — License: CERN-OHL-S-2.0 for the board, enclosure and docs.
  MIT for `firmware/` and most of `tools/`. The files that define the board
  stay CERN-OHL-S. The `JLC-MCP` library files are third-party and not
  covered. `LICENSE` has the path map.
- 2026-12-19 — Removed the third-party `JLC-MCP` symbols, footprints and 3D
  models from the repo. EasyEDA's terms bar republishing its content and do
  not grant library redistribution. `tools/fetch_libs.py` re-downloads the 17
  parts with `@jlcpcb/cli`, re-applies our footprint edits and checks hashes.
  See `docs/libraries.md`.
