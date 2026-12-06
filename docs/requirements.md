# Requirements — GeoSpring HA Adapter, rev A

Status: **draft for review** (Phase 2). Items marked **TBD** need an answer.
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
| F-2 | The adapter shall also support GEA2 (19200 baud, single-wire half duplex) for other GE appliances. |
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
  present (USB has priority). **Confirm with user.**

### 4.2 USB-C

- I-4: USB-C receptacle, USB 2.0 full speed data (D+/D-) to the ESP32-C6.
- I-5: 5.1 kΩ pull-downs on CC1 and CC2 (sink, up to 5 V / 500 mA default).
- I-6: ESD protection on D+, D-, VBUS.
- I-7: Works with a plain USB-A to USB-C cable and a 5 V phone charger.

### 4.3 User interface

| ID | Item | Status |
|---|---|---|
| U-1 | Status LED (power / WiFi state) | proposed |
| U-2 | Bus activity LED | proposed |
| U-3 | BOOT button (GPIO9), reachable through a pinhole | proposed |
| U-4 | RESET button (EN), reachable through a pinhole | proposed |

**TBD:** confirm U-1 to U-4.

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
| R-1 | No external antenna. Use the module's on-board PCB antenna. |
| R-2 | Follow Espressif's antenna keep-out: module antenna at the board edge, no copper on any layer under or near it. |
| R-3 | Enclosure near the antenna is plastic only (no metal inserts, screws or labels). |
| R-4 | Target: reliable link at the location of a water heater (often a garage or basement, sometimes near a metal tank). Tested at bring-up. |

## 7. Mechanical requirements

| ID | Requirement |
|---|---|
| M-1 | Size: as small as possible. Target PCB ≤ 45 × 30 mm; enclosure ≤ 55 × 40 × 22 mm. |
| M-2 | USB-C and RJ45 openings on enclosure edges. Cables may exit on the same side or opposite sides (decide in Phase 6). |
| M-3 | Enclosure 3D-printable on an FDM printer (PETG or ASA suggested for heat), minimal supports. |
| M-4 | Board retained without glue (snap fit or screws). Screws away from the antenna. |
| M-5 | Mounting method: **TBD** (screw tabs, zip-tie slots, or adhesive pad). Depends on where the heater jack is. |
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
| P-1 | Fab and assembly at JLCPCB. **Standard PCBA** (needed for the ESP32-C6-MINI-1 PCB-antenna module). |
| P-2 | All SMT parts on the top side only (single-sided assembly). |
| P-3 | Prefer JLC Basic parts; keep Extended parts as few as practical. |
| P-4 | Every part in stock at LCSC with ≥ 100 pcs at order time; note an alternate for each IC. |
| P-5 | Board fits a JLC panel with rails/fiducials (Standard PCBA min. 70 × 70 mm, so JLC or we panelize). |
| P-6 | PCB: 2-layer, 1.6 mm, FR-4, HASL lead-free or ENIG, green or black. 4-layer only if needed. |
| P-7 | RJ45 jack: SMT preferred. If THT, JLC hand-solder (adds per-joint and $3.58 labor). |
| P-8 | Quantity: **TBD** (PCB min 5; assembly min 2). |

## 10. Tooling requirements

| ID | Requirement |
|---|---|
| T-1 | ECAD: **KiCad 10** (user is installing it). Project files saved in KiCad 10 format from the start. |
| T-2 | Parts and libraries via jlc-cli into project-local libraries. |
| T-3 | Routing assisted by KiCadRoutingTools; final checks by KiCad DRC. |
| T-4 | Enclosure in CadQuery, parametric, generated from the board STEP. |
| T-5 | All sources and outputs in git; tag each fab revision. |

## 11. Acceptance (bring-up)

- A-1: 3.3 V and 5 V rails in tolerance from USB only and from appliance only.
- A-2: Device enumerates on USB and accepts an ESPHome flash.
- A-3: ESPHome shows live GEA3 data (mode, setpoint, tank temperature) from
  the PH40S10BPY.
- A-4: Setpoint change from Home Assistant shows on the heater display.
- A-5: WiFi RSSI better than −75 dBm at the install location (with enclosure).
- A-6: Draw from the appliance measured and recorded (E-7).
