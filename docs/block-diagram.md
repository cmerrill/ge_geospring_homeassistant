# EE block diagram — rev A (Phase 4)

Status: **draft for review**.

![Block diagram](block-diagram.svg)

## 1. Blocks

| Block | Parts | Function |
|---|---|---|
| RJ45 jack | C385834 (THT) | Patch cable to the heater. Pins 1/3 power, 4/5 GEA3, 7 GEA2, 8 GND |
| USB-C | C165948, 2 × 5.1 kΩ CC | 5 V power, USB 2.0 FS data to the ESP32-C6 |
| Input protection | B5819W ×2, SMF15A | ORs pins 1 and 3, blocks reverse polarity, clamps surges |
| Power mux | TPS2121 | USB has priority (I-3). Current limit. No back-feed between sources |
| 3V3 buck | TPS62933 + 2.2 µH | VSYS (4.5–15 V) → 3.3 V, 3 A capable |
| 5V_BUS LDO | HT7550 | VSYS → ~5 V for the bus side, ~10 mA load |
| Bus interface | SN74LVC1T45 ×2, 74LVC1G07, DTA143X, SN74LVC1G14, SRV05-4, BAV99, series R | Level shifting, GEA2 single-wire driver, ESD |
| MCU / radio | ESP32-C6-MINI-1U-H4 | ESPHome + esphome-gea. W.FL / MHF III to antenna |
| Antenna | Molex 146153-0050 (ME BOM) | 2.4 GHz FPC dipole, stuck inside the enclosure |
| UI | 2 LEDs, BOOT + RESET buttons | Status and recovery through pinholes |
| USB ESD | USBLC6-2SC6 | D+/D− protection |

## 2. Bus interface details

Taken from the FirstBuild v1.0 reference, with parts changed to Economic
parts.

**GEA3** (pins 4/5): 5 V logic, 230400 baud, 8N1, full duplex, not inverted.
- TX: GPIO19 → SN74LVC1T45 (A = 3V3, B = 5V_BUS, DIR = A→B) → 100 Ω → pin 5.
  A 10 kΩ pull-up on GPIO19 holds the line idle-high during boot.
- RX: pin 4 → 100 Ω → 10 kΩ pull-up to 5V_BUS → SN74LVC1T45 (B→A) → GPIO20.
- BAV99 clamps to 5V_BUS/GND on each line, plus SRV05-4.

**GEA2** (pin 7): single wire, 19200 baud, idle-low on the bus (22 kΩ to GND).
The bus is inverted relative to UART levels.
- TX: GPIO21 (10 kΩ pull-up) → 74LVC1G07 open drain → base of DTA143X PNP
  (emitter at 5V_BUS) → 120 Ω → pin 7. UART idle high = PNP off = bus low.
  UART 0 bit = PNP on = bus high.
- RX: pin 7 → 120 Ω → 47 kΩ → SN74LVC1G14 inverting Schmitt (3V3 supply,
  5 V tolerant input) → GPIO22. Bus high = GPIO low. UART polarity is normal
  in firmware.
- 100 pF to GND at the jack, BAV99 clamps, SRV05-4.

**Power-off behaviour (I-2):** SN74LVC1T45 and 74LVC1G07/1G14 have Ioff
(power-off isolation), so unpowered I/O does not load or back-power the bus.

## 3. GPIO map (ESP32-C6-MINI-1U)

| GPIO | Module pin | Net | Dir | Notes |
|---|---|---|---|---|
| GPIO0 | 12 | VIN_SENSE | ADC in | VIN_APP via 100 k / 22 k divider (15 V → 2.7 V). ADC1_CH0 |
| GPIO1 | 13 | PWR_SRC | in | TPS2121 ST (open drain, 10 k pull-up to 3V3). Shows which source is active |
| GPIO2 | 5 | LED_STATUS | out | Red LED, active high via 1 kΩ |
| GPIO3 | 6 | LED_BUS | out | Green LED, active high via 1 kΩ |
| GPIO9 | 23 | BOOT | in | Strapping pin. Button to GND, internal pull-up. Download mode when held at reset |
| EN | 8 | RESET | in | 10 kΩ to 3V3 + 1 µF to GND, button to GND |
| GPIO12 | 17 | USB_D− | I/O | Native USB Serial/JTAG |
| GPIO13 | 18 | USB_D+ | I/O | Native USB Serial/JTAG |
| GPIO16 | 31 | U0TXD | out | Test pad only. Boot ROM prints here, so no bus signal on it |
| GPIO17 | 30 | U0RXD | in | Test pad only |
| GPIO19 | 25 | GEA3_TX | out | UART1 TX (GPIO matrix). 10 kΩ pull-up |
| GPIO20 | 26 | GEA3_RX | in | UART1 RX |
| GPIO21 | 27 | GEA2_TX | out | UART0 TX via GPIO matrix (logs use USB). 10 kΩ pull-up |
| GPIO22 | 28 | GEA2_RX | in | UART0 RX via GPIO matrix |
| GPIO4, 5, 8, 15 | 9, 10, 22, 20 | — | — | Strapping pins, left at defaults. GPIO8 gets 10 kΩ pull-up per Espressif guidance |
| GPIO6, 7, 14, 18, 23 | 15, 16, 19, 24, 29 | spare | — | Test pads if board space allows |

Both GEA buses run at the same time on two UARTs (C6 has 2 HP UARTs + LP UART).

## 4. Power budget

Assumptions: ESP32-C6 WiFi TX peak 354–382 mA (module datasheet), average
~90 mA with WiFi connected and ESPHome running. Buck efficiency ~85 %.

| Rail | Load | Typical | Peak |
|---|---|---|---|
| 3V3 | ESP32-C6 module | 90 mA | 382 mA |
| 3V3 | LEDs (2 × ~1.5 mA), pull-ups, logic | 4 mA | 5 mA |
| **3V3 total** | | **~95 mA (0.31 W)** | **~390 mA (1.29 W)** |
| 5V_BUS | Pull-ups, LVC B-side, PNP drive, bus load | 5 mA | 10 mA |

| Source | VSYS | Typical draw | Peak draw | Notes |
|---|---|---|---|---|
| USB | 5.0 V | ~80 mA | ~315 mA | Within USB default 500 mA |
| Appliance | 12 V | ~35 mA (0.42 W) | ~140 mA | Meets E-7 (< 100 mA avg at 12 V). LDO loss 70 mW |
| Appliance | 5 V | ~80 mA | ~315 mA | Same as USB case |

- TPS2121 current limit: set to ~0.6 A (resistor value in Phase 5).
- Bulk: 22 µF + 10 µF on 3V3 near the module (E-8), 10 µF on VSYS, input
  caps per TPS62933 datasheet.
- Hold-up: none needed. USB and appliance both supply continuously.

## 5. Open points for the schematic (Phase 5)

1. TPS2121 priority setup (PR1 divider on IN1, CP2), ST pin polarity, ILIM
   resistor. Check the datasheet application section.
2. SMF15A clamp vs TPS2121 24 V abs max. Options: add 1–2 Ω series resistor
   before the TVS, or use SMF13A if the appliance supply is ≤ 12 V.
3. GEA3 RX pull-up: 10 kΩ to 5V_BUS (FirstBuild uses 10 k + BAV99 on 5V0).
4. Check LVC1T45 B-side input threshold at 5V_BUS ≈ 4.8 V (fine on paper).
5. Reduce Extended parts where it does not cost reliability.
