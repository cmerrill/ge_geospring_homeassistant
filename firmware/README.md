# Firmware — GeoSpring HA adapter, rev A

ESPHome firmware for the rev A board. It uses the
[esphome-gea](https://github.com/mguaylam/esphome-gea) external component
(pinned to a commit in `packages/board.yaml`) to talk GEA3 to the heater.

## Files

| File | Content |
|---|---|
| `geospring.yaml` | Device config for the GE PH40S10BPY: water heater entity, mode, setpoint, temperatures, relay status |
| `packages/board.yaml` | Rev A hardware: ESP32-C6, GEA3 UART and hub, LEDs, BOOT, power-source and VIN sensing, diagnostics |
| `packages/gea2.yaml` | GEA2 variant. The GEA2 parts are DNP on rev A, so this is unused for now |
| `probe-usb.yaml` | Receive-only GEA3 probe on RJ45 pin 4. Raw bytes on USB-C for `tools/gea_sniff.py COMx`. No Wi-Fi needed. Remove R18 first |
| `probe.yaml` | Same probe over Wi-Fi: raw bytes on TCP port 6638, hex frame logs |
| `packages/probe_common.yaml` | Shared part of both probe builds |
| `components/rx_tap/` | Local component: copies UART RX bytes to TCP and/or USB, never writes |
| `secrets.yaml.example` | Template for `secrets.yaml` (gitignored) |

The pin map lives in the header of `packages/board.yaml`. It follows
`tools/sch_parts.py` and `docs/block-diagram.md` section 3.

## Set up

Install ESPHome in a local venv (gitignored):

```powershell
uv venv firmware/.venv --python 3.12
uv pip install --python firmware/.venv/Scripts/python.exe esphome
```

Copy `secrets.yaml.example` to `secrets.yaml` and fill it in. One key
encrypts both the API and OTA.

## Build and flash

Run these from `firmware/` in PowerShell. ESP-IDF does not install under
Git Bash (MSYS). The first build downloads ~450 MB of tools and takes
20+ minutes. Later builds take 1–2 minutes.

```powershell
.venv/Scripts/esphome.exe compile geospring.yaml
```

```powershell
.venv/Scripts/esphome.exe run geospring.yaml --device COM5
```

- First flash: USB-C. The C6 native USB normally enters download mode by
  itself. If it does not, hold BOOT, press RESET, then release BOOT.
- After that: OTA (`esphome run geospring.yaml`, pick the network device).
- Logs: `esphome logs geospring.yaml` (USB or network).
- WiFi without secrets: flash, then use the ESPHome web installer (Improv
  over USB) or join the `geospring setup` access point.

## LEDs

| LED | Pattern | Meaning |
|---|---|---|
| Red (status) | off | WiFi up, Home Assistant connected |
| | slow blink (1 Hz) | Warning: no WiFi, or no HA client yet |
| | fast blink (4 Hz) | Error: a component failed setup |
| Green (bus) | on | GEA3 bus connected (valid packet in the last 30 s) |
| | flicker | Bytes arriving from the heater |
| | short pulse every 2 s | Powered, no bus traffic |

The **Status LEDs** switch in HA turns both LEDs off.

## Buttons

- **RESET**: hardware reset (EN).
- **BOOT**: hold it during RESET for ROM download mode. At run time, hold
  it for 10 s to factory-reset (clears WiFi set at run time and saved state).

## Home Assistant entities

Main: **Water Heater** (HA `water_heater`, °F), **Operating Mode**,
**Setpoint**, **Tank Temperature**, **Lower Tank Temperature**,
**Compressor**, **Fan**, **Upper/Lower Heating Element**, **Usable Hot
Water**, **Time Until Recharged**, **Leak Detected**.

Mode mapping on the water heater entity:

| HA mode | GeoSpring mode (ERD 0x4020) |
|---|---|
| eco | Hybrid |
| electric | Standard Electric |
| heat_pump | Heat Pump |
| high_demand | High Demand |
| off, or away on | Vacation |

Turning away off returns to the last mode before Vacation.

Setpoint is limited to 95–125 °F (requirement F-5). Change `setpoint_min`
and `setpoint_max` in `geospring.yaml` to change it.

Diagnostics: power source (USB or appliance), appliance supply voltage
(VIN_APP), bus connected, GEA RX bytes, CRC errors, TX retries, dropped
requests, WiFi signal, chip temperature, tank size, model number.

Build size (ESPHome 2026.11.2, ESP-IDF 5.5.6): flash 1.17 MB of the
1.75 MB OTA slot (64 %), RAM 33 %.

## ERD map

The ERDs come from the esphome-gea PH65S10BPY config (same family, GEA3 at
0xC0). Items marked `verify` in `geospring.yaml` are not yet confirmed on
the PH40S10BPY. At first boot, esphome-gea subscribes to all ERDs and logs
each one with its name (`erd_lookup: true`). Use that log to confirm or
extend the map. See esphome-gea `docs/erd-discovery.md`.

## Bring-up checks (requirements section 11)

1. A-2: the board enumerates as a USB serial/JTAG device and takes a flash.
2. **Power Source** reads `USB` on USB, and `Appliance` with only the RJ45
   cable. **Appliance Supply Voltage** is ~0 V on USB alone.
3. A-3: **GEA Bus Connected** turns on and the green LED is steady. Mode,
   setpoint and tank temperature show values. **Tank Size** reads 40.
4. A-4: change the setpoint in HA and check the heater display.
5. A-5: **WiFi Signal** better than −75 dBm at the install spot, lid closed.
6. **GEA CRC Errors** stays at 0 or close to it.

## GEA2 (not fitted)

esphome-gea runs one hub per device. `packages/gea2.yaml` moves that hub
to the GEA2 UART (GPIO21/22, 19200 baud). Fit the DNP parts first. Both
bus inversions on the board cancel, so the UART pins are not inverted.
