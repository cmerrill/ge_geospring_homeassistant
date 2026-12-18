# Accessory port test (CTA-2045 module jack)

Status: **not yet run**. Written 2026-12-07.

## Why

The heater has no free RJ45 port. The control panel has two ports:

- Left port: the GE CTA-2045 module (cable to the module's "Control" jack).
- Upper-right port: the automatic water shut-off switch.

The CTA-2045 module has a second RJ45 jack, labelled "Accessory". It is
probably a GEA port, because the module adapts GEA to CTA-2045. Nothing we
found documents it. It may be a parallel pass-through of the heater port.
It may instead be driven by the module's own microcontroller.

This test tells us whether the adapter can use that jack. It needs no
adapter board, and it cannot disturb the CTA link.

## What is known and unknown

- GE does not document the accessory jack. The FCC exhibits for
  ZKJ-WCATA008 (the module) were not readable (HTTP 403).
- esphome-gea says GEA3 is full-duplex and point-to-point. No source says
  two clients can share one GEA3 link.
- Forum claims, unverified: 0x6F is the CTA-2045 module, 0xC0 is the
  heater main control. Water heaters needed `dest_address: 0xC0`.
- The heater raises fault F96 if the CTA module is disconnected. Never
  unplug it.

## Rules

- Connect GND and one signal wire at a time.
- Never connect the UART adapter's TX.
- Tape the ends of unused wires. Do not touch pins 1 and 3 to anything.
- Set the adapter to 3.3 V. The bus is 5 V logic. If the adapter's RX pin
  is not 5 V tolerant, add a divider: 10 kΩ in series, 20 kΩ to GND.
- Use the jack on the side of the module. Do not open the heater housing.

## Pinout used by this project

From the FirstBuild reference design (`docs/requirements.md` section 4.1).

| Pin | Signal | T568B colour (verify) |
|---|---|---|
| 1, 3 | Appliance power, 4.3–15 V | white/orange, white/green |
| 4 | GEA3 appliance → adapter | blue |
| 5 | GEA3 adapter → appliance | white/blue |
| 7 | GEA2 | white/brown |
| 8 | GND | brown |

Bare-wire cable colours vary. Confirm each wire with continuity against
the RJ45 plug pins first.

## Step 1: Voltages (DMM)

1. Plug the bare-wire cable into the module's accessory jack. Leave the
   heater powered.
2. Set the DMM to DC volts. Put the black lead on pin 8.
3. Measure pins 1, 3, 4, 5 and 7, one at a time.
4. Record every reading.

| Reading | Meaning |
|---|---|
| Pins 1/3 at 4–15 V, pins 4/5 near 5 V | Jack is live. Fits a pass-through. |
| Pins 4/5 near 5 V, pins 1/3 at 0 V | Signal but no power. The module's circuit may drive it. |
| All 0 V | Jack is probably unpowered or not a GEA port. |
| Pin 4 and pin 5 differ from expectation | Note which. Pin roles may be swapped on the module side. |

## Step 2: Capture the data (UART adapter)

1. Wire adapter GND to pin 8.
2. Wire adapter RX to pin 4. Leave TX unconnected.
3. Run the decoder. It is receive-only and writes a log and a raw capture
   to `build/`:

   ```powershell
   python tools/gea_sniff.py COM5 --label pin4
   ```

   Press Ctrl-C to stop. It prints a summary: addresses, flows, ERD values
   and a verdict hint. Use `--changes-only` to hide repeated values. Use
   `--from-file build/<name>.bin` to decode a capture again. Run
   `python tools/gea_sniff.py --selftest` to check the decoder with no
   hardware. It needs `pip install pyserial`.
4. Capture a few minutes. Move RX to pin 5 and run again with
   `--label pin5`.
5. If possible, capture once with the heater idle and once during a hot
   water draw (`--label idle`, `--label draw`).
6. Without the script, any terminal works at 230400 8N1 with hex display
   (for example `python -m serial.tools.miniterm --raw`).

### Reading the capture

- The script decodes all of this for you. The notes below explain it.
- Frames start with `E2` and end with `E3`. A lone `E1` is an ACK. `E0`
  is an escape byte inside frames.
- Layout: `E2, dest, length, src, command…, CRC, E3`.
- Frames with src `C0`: the heater main control is visible. The jack is a
  pass-through or a mirror.
- Frames with src or dest `6F`: the CTA module's traffic is visible.
- Silence on both pins: the module does not forward GEA traffic here.
- Garbage bytes: check the baud rate and the divider. If the bytes look
  bit-inverted, record that. Our firmware assumes non-inverted logic.

## Alternative: use the rev A board as the probe

The rev A board can replace the USB-UART adapter in step 2. It is a
receive-only tap on pin 4. There are two builds:

| Build | Output | Needs |
|---|---|---|
| `firmware/probe-usb.yaml` | Raw bytes on the USB-C port | Nothing extra. Use this before the antenna arrives. |
| `firmware/probe.yaml` | Raw bytes on TCP port 6638, plus hex frame logs | Antenna and Wi-Fi |

Both share `firmware/packages/probe_common.yaml` and the `rx_tap` component.

### Prepare the board

1. Remove `R18` (100 Ω). With no `tx_pin` set, `R17` still holds GPIO19
   high, and `U7` drives pin 5 high. That would fight the CTA module.
2. Check with the DMM: there is no continuity from `U7` pin 4 to RJ45
   pin 5.
3. Power the board from USB-C. The TPS2121 prefers USB, and D1/D2 stop
   back-feed into the heater. A laptop on battery is the safest host.

### Flash and capture over USB

Run the flash command from `firmware/`:

```powershell
.venv/Scripts/esphome.exe upload probe-usb.yaml --device COM5
```

```powershell
python tools/gea_sniff.py COM5 --label pin4
```

- Use `upload`, not `run`. `run` opens a log monitor on the binary stream.
- The COM port carries only bus bytes. The baud rate on the PC side does
  not matter. After a reset, the boot ROM prints some text first. The
  decoder skips it.
- There are no logs. Watch the green LED: flicker = bytes arriving, short
  pulse every 2 s = no bytes.
- To reflash, use the same `upload` command. The USB port's download
  mode does not depend on the firmware.

### Flash and capture over Wi-Fi

```powershell
.venv/Scripts/esphome.exe run probe.yaml --device COM5
```

```powershell
python tools/gea_sniff.py socket://<probe-ip>:6638 --label pin4
```

- Get the IP from the USB log. One TCP client at a time.
- The log (`esphome logs probe.yaml`) prints each frame in hex. Every 10 s
  it prints the byte count, dropped bytes, VIN_APP and the power source.

### Limits

- Only pin 4 reaches the MCU. To capture pin 5, swap the pin 4 and pin 5
  wires between the jack and the board (needs a breakout cable).
- The RX path adds a 10 kΩ pull-up to 5 V (`R20`) on pin 4. This is the
  same load the finished adapter adds.
- `U8` runs at 5 V on the bus side. A high needs about 3.5 V. If the heater
  drives pin 4 with 3.3 V push-pull logic, reads may fail. Then use the
  USB-UART adapter with no divider.
- No bytes and no CRC errors does not prove silence if the level is the
  problem. Check the pin 4 DC level first (step 1).

## Outcomes

| Result | Decision |
|---|---|
| Frames from `C0` on one pin | Adapter can listen here. Add the TX-disable change before transmitting. |
| Frames only from `6F` | Jack shows the module's traffic, not the heater's. Adapter cannot subscribe to the heater through it. |
| Silence | Accessory port is not usable. Find another way (see PLAN.md risks). |

## Board and firmware implications if it works

- esphome-gea always transmits: subscribe-all every 1 s until acked,
  keep-alive every 30 s, and an ACK byte (0xE1) after every valid packet
  (`gea.cpp`, `send_ack_()`). It has no listen-only mode.
- With TX off, the heater never gets a subscription and publishes nothing
  to us. A listen-only board can only sniff.
- On a shared line, our TX would sit in parallel with the CTA module's TX.
  Two push-pull drivers can corrupt the CTA link and raise F96.
- `U7` (SN74LVC1T45) has DIR tied to 3V3, so TX always drives the bus.
  To allow listen-only use: make `R18` (100 Ω) no-fit, or replace `U7`
  with a buffer that has an output-enable pin driven by a spare GPIO.
- Appliance power (pins 1/3) should be optional. Run from USB first, so we
  add no load to the module's supply.
- Check I-2 (no back-powering): the BAV99 clamp on RX goes to `5V_BUS`. It
  could conduct when the board is off and the bus sits at 5 V.

## Results

Fill this in after the test.

- Script log and raw capture files (from `build/`):
- Date:
- Voltages (pins 1, 3, 4, 5, 7 vs pin 8):
- Capture on pin 4:
- Capture on pin 5:
- Conclusion:
