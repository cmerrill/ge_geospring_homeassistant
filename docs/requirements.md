# Requirements — GeoSpring HA Adapter, rev A

Status: **accepted** (Phase 2, 2026-12-05), with review changes.
"Shall" is a firm requirement. "Should" is a goal that can be traded off.

## 1. Purpose

Connect a GE Profile GeoSpring heat pump water heater (model **PH40S10BPY**)
to Home Assistant. The adapter reads appliance data over the GE service bus
and can change mode and setpoint.

## 2. Scope

In scope (rev A):
- One PCB, assembled by JLCPCB, in a 3D-printed enclosure.
- ESPHome firmware using the esphome-gea component, over WiFi.

Out of scope (rev A):
- Zigbee/Thread firmware (later; same hardware).
- Certification (FCC/CE). The radio module is pre-certified. The finished
  device is for personal use only.
- Mains power. The device never connects to mains.

## 3. Functional requirements

| ID | Requirement |
|---|---|
| F-1 | The adapter shall talk to the heater over GEA3 (230400 baud, 8N1, full duplex, address 0xC0). |
| F-2 | The design shall include GEA2 (19200 baud, single-wire half duplex) in the schematic and PCB, placed and routed as if fitted. GEA2-only parts are **DNP** in the rev A fab BOM/CPL (the PH40S10BPY uses GEA3). Parts shared with GEA3 stay fitted. |
| F-3 | The adapter shall report to Home Assistant: operating mode (0x4020), user setpoint (0x4024), tank temperatures (0x4060, 0x405F), compressor/element/fan status (0x4068). |
| F-4 | The adapter should also report: measured current and voltage (0x4065, 0x4066), tank size (0x4041), other temperatures. |
| F-5 | The adapter shall let Home Assistant set mode and setpoint (firmware limits setpoint to 95–125 °F by default). |
| F-6 | The adapter shall be flashable and debuggable over USB-C (ESP32-C6 native USB). No separate programmer. |
| F-7 | The adapter shall support OTA firmware updates (ESPHome OTA). |
| F-8 | The hardware shall support Zigbee and Thread (ESP32-C6 802.15.4 radio) for future firmware. |

## 4. Interfaces

### 4.1 Appliance port (RJ45 jack on the adapter)

Connected to the heater with a standard straight Ethernet patch cable
(T568A or T568B). Pinout from the FirstBuild reference design:

| Pin | Signal | Adapter requirement |
|---|---|---|
| 1 | Appliance power A (4.3–15 V) | Input. Reverse-polarity protected, TVS, current limited. |
| 2 | NC | Leave unconnected. |
| 3 | Appliance power B (4.3–15 V) | Same as pin 1. OR-ed with pin 1. |
| 4 | GEA3 RX (appliance → adapter) | 5 V logic input. 100 Ω series, clamp to 5 V/GND, pull-up to 5 V. |
| 5 | GEA3 TX (adapter → appliance) | 5 V push-pull output through 100 Ω series. |
| 6 | NC | Leave unconnected. |
| 7 | GEA2 (bidirectional) | Open-drain style driver, Schmitt input, 120 Ω series, clamps. |
| 8 | GND | Common ground. |

- I-1: All RJ45 signal pins shall have ESD protection (IEC 61000-4-2, ±8 kV
  contact target).
- I-2: The adapter shall not drive any RJ45 pin when it is unpowered
  (back-powering the bus through I/O pins is not allowed).
- I-3: The adapter shall not draw power from the appliance when USB power is
  present (USB has priority).

**Which heater port (open, 2026-12-07).** Both heater RJ45 ports are in use:
the left port holds the GE CTA-2045 module and the upper-right port holds the
shut-off switch. Neither may be unplugged (CTA unplugged raises F96; the
switch gives leak protection). The candidate is the CTA module's "Accessory"
jack. It is undocumented and untested. Run `docs/accessory-port-test.md`
first. If the jack shares the heater's GEA3 line, our TX could collide with
the CTA module's TX. The port test decides which of these apply:

- I-8 (proposed): The adapter should allow TX to be disabled in hardware
  (R18 no-fit, or an output-enable buffer in place of U7 driven by a GPIO).
  It becomes a **shall** if the test shows the accessory jack shares the
  heater's GEA3 line.
- I-9 (proposed): Appliance power on pins 1/3 should be optional, so USB can
  power the board without loading the module's supply. It becomes a
  **shall** under the same condition.
- If the jack carries only the CTA module's own traffic, or nothing, the
  accessory jack is not usable and this section needs a new port plan.

### 4.2 USB-C

- I-4: USB-C receptacle, USB 2.0 full speed data (D+/D-) to the ESP32-C6.
- I-5: 5.1 kΩ pull-downs on CC1 and CC2 (sink, up to 5 V / 500 mA default).
- I-6: ESD protection on D+, D-, VBUS.
- I-7: Works with a plain USB-A to USB-C cable and a 5 V phone charger.

### 4.3 User interface

| ID | Item | Status |
|---|---|---|
| U-1 | Status LED (power / WiFi state) | accepted |
| U-2 | Bus activity LED | accepted |
| U-3 | BOOT button (GPIO9), reachable through a pinhole. (2026-12-06: briefly no pinhole with the roof antenna; restored with the back-wall antenna) | accepted |
| U-4 | RESET button (EN), reachable through a pinhole (as U-3). Both pinholes are labelled on the lid ("RESET", "BOOT", engraved 0.6 mm) | accepted |

## 5. Electrical requirements

| ID | Requirement |
|---|---|
| E-1 | Run from USB-C 5 V (4.5–5.5 V) alone. |
| E-2 | Run from appliance power alone (4.3–15 V on pin 1 and/or pin 3). |
| E-3 | Survive 20 V continuous on pins 1/3 and reverse polarity to −15 V without damage. |
| E-4 | Rails: 5 V (bus interface) and 3.3 V (ESP32-C6, logic). |
| E-5 | 3.3 V rail shall supply ≥ 500 mA peak (ESP32-C6 WiFi TX peak ~354 mA plus margin). |
| E-6 | Appliance input path shall use a switching regulator (no LDO from 15 V). Efficiency ≥ 80 % at 100 mA. |
| E-7 | Average draw from the appliance should stay below 100 mA at 12 V (budget is unknown; measure at bring-up). |
| E-8 | Bulk capacitance on 3.3 V ≥ 22 µF near the module to ride through WiFi TX bursts. |
| E-9 | Bus logic levels: GEA3/GEA2 at 5 V; MCU side at 3.3 V; level translation required. |
| E-10 | Bus signals shall not use ESP32-C6 strapping pins (GPIO4, GPIO5, GPIO8, GPIO9, GPIO15) or USB pins (GPIO12, GPIO13). Verify against the datasheet in Phase 3. |

## 6. RF requirements

| ID | Requirement |
|---|---|
| R-1 | No antenna outside the enclosure. The antenna sits inside the enclosure. |
| R-2 | Use an ESP32-C6 module with an external-antenna connector (on the -MINI-1U this is 3rd-gen W.FL / MHF III / AMMC, not U.FL — Phase 6 finding), e.g. ESP32-C6-MINI-1U (Economic PCBA eligible). The on-module PCB-antenna variant is Standard-PCBA only, so it is not used. |
| R-3 | The antenna is a separate part on the ME BOM. **Decision (2026-12-06): option (a)**, an adhesive 2.4 GHz FPC antenna with an integrated cable to the module's W.FL / MHF III receptacle. Part (2026-12-06, changed): Molex 146153-0050, 35 × 9 mm, with a W.FL / MHF III pigtail soldered on in place of its U.FL cable (see `docs/me-bom.md` item 1, note A). It sticks to the inside of the lid back wall. Was: Kyocera AVX 9000352F0 on the lid roof. Options (b) separate antenna board and (c) on-board antenna are not used. |
| R-4 | Antenna: 2.4 GHz (2400–2500 MHz), 50 Ω, linear, gain ≥ 2 dBi typical, cable ≤ 100 mm, plug mates with the module's W.FL / MHF III / AMMC receptacle (directly or by a short adapter jumper). |
| R-5 | Antenna placement: follow the antenna vendor's guide. For Molex 146153 (2026-12-06): on the lid back wall, ≥ 10 mm from the PCB ground plane. Keep it away from the RJ45 cable and USB cable. (Briefly: 9000352F0 over the PCB ground, on the roof.) |
| R-6 | The enclosure holds the antenna in a fixed position (pocket or flat wall area). Plastic only near the antenna (no metal inserts, screws or labels). |
| R-7 | The U.FL cable route keeps a bend radius per the cable datasheet and does not pinch the cable when the enclosure closes. |
| R-8 | Target: reliable link at the location of a water heater (often a garage or basement, sometimes near a metal tank). Tested at bring-up. |

## 7. Mechanical requirements

| ID | Requirement |
|---|---|
| M-1 | Size: small, but not at the cost of RF, assembly or routing quality. Starting estimate: PCB ~45 × 30 mm, enclosure ~55 × 40 × 22 mm. This is a goal, not a limit. Re-evaluate in Phase 6 (PCB planning) and Phase 8 (housing). |
| M-2 | USB-C and RJ45 openings on enclosure edges. Cables may exit on the same side or opposite sides (decide in Phase 6). |
| M-3 | Enclosure 3D-printable on an FDM printer (PETG or ASA suggested for heat), minimal supports. Hinge faces (lid skirt and lip, base groove) need no supports and have no flat overhangs: every hinge face is ≤ 45° from vertical in its print orientation. |
| M-4 | Board retained without glue (snap fit or screws). Screws away from the antenna. |
| M-5 | Mounting: 3M Command strip or similar adhesive pad. The enclosure back shall be one flat face, large enough for the chosen strip (size it in Phase 8), with no features that stop the strip lying flat. The strip's pull tab must stay reachable. |
| M-7 | Total device mass (excluding cables) should be ≤ 50 g. The design should limit cable pull on the adhesive (strain relief, cables exit parallel to the mounting face). |
| M-6 | LED light pipes or thin-wall windows for U-1/U-2. |

## 8. Environment

| ID | Requirement |
|---|---|
| N-1 | Ambient 0–50 °C, indoor (garage/basement/utility room). |
| N-2 | Non-condensing humidity. Device mounts above any drip or drain path. |
| N-3 | No sharp edges on cable entries (cable strain relief via enclosure). |

## 9. Manufacturing requirements

| ID | Requirement |
|---|---|
| P-1 | Fab and assembly at JLCPCB. **Economic PCBA**. Every part on the PCB BOM shall be Economic-eligible (jlc-cli `pcba_type` = economic-and-standard). |
| P-1a | Economic limits apply: single-sided placement, 2/4/6 layers, 0.8–1.6 mm, packages ≥ 0402, IC pitch ≥ 0.4 mm, standard stackup. |
| P-1b | Mechanical BOM (`docs/me-bom.md`): antenna, adhesive pad, patch cable, USB cable, any screws or light pipes. Bought separately, not assembled by JLC. |
| P-2 | All SMT parts on the top side only (single-sided assembly). |
| P-3 | Prefer JLC Basic parts; keep Extended parts as few as practical. |
| P-4 | Every part in stock at LCSC with ≥ 100 pcs at order time; note an alternate for each IC. |
| P-5 | Board ≥ 10 × 10 mm (Economic minimum). No panel or rails needed. |
| P-6 | PCB: **4-layer** (user decision, 2026-12-06), JLC standard stackup JLC04161H-7628, 1.6 mm, FR-4, HASL lead-free or ENIG, green or black. In1 solid GND; In2 power planes (+3V3, VSYS, VBUS, VIN_APP, 5V_BUS). JLC Economic PCBA accepts 2/4/6 layers with standard stackup (jlcpcb.com PCBA capabilities, checked 2026-12-06). Was: 2-layer, 4-layer only if needed. |
| P-7 | RJ45 jack: SMT preferred. If THT, JLC hand-solder (adds per-joint and $3.58 labor). |
| P-8 | Quantity: JLC minimums (5 PCBs, 2 assembled). Buy ME BOM items for 2 units. |

## 10. Tooling requirements

| ID | Requirement |
|---|---|
| T-1 | ECAD: KiCad 10 (installed at `C:\Program Files\KiCad\10.0`). Project files in KiCad 10 format. |
| T-2 | Parts and libraries via jlc-cli into project-local libraries. |
| T-3 | Routing assisted by KiCadRoutingTools. Claude may tweak routing by hand (pcbnew scripts) where needed to meet requirements. Final checks by KiCad DRC. |
| T-4 | Enclosure in CadQuery, parametric, generated from the board STEP. |
| T-5 | All sources and outputs in git; tag each fab revision. |

## 11. Acceptance (bring-up)

- A-1: 3.3 V and 5 V rails in tolerance from USB only and from appliance only.
- A-2: Device enumerates on USB and accepts an ESPHome flash.
- A-3: On the heater port chosen in PLAN.md open question 9, ESPHome shows
  live GEA3 data (mode, setpoint, tank temperature) from
  the PH40S10BPY.
- A-4: Setpoint change from Home Assistant shows on the heater display,
  with the CTA module still connected and no F96 fault.
- A-5: WiFi RSSI better than −75 dBm at the install location (with enclosure).
- A-6: Draw from the appliance measured and recorded (E-7).
- A-7: Accessory port test (`docs/accessory-port-test.md`) run and result
  recorded before the adapter is connected to any heater port.
