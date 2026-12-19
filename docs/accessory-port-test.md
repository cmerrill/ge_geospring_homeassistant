# Accessory port test (CTA-2045 module jack)

Status: **both ports proven**. Written 2026-12-07. Run 2026-12-18 and
2026-12-19.

- **CTA module accessory jack: works, with the module in place.** Rev A
  running `geospring.yaml` gets the same 141 ERDs as on the main port. No
  heater faults. This is the chosen port (2026-12-19, see Results).
- **Heater main port: works** with the CTA module unplugged.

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
- Forum claim: the heater raises fault F96 if the CTA module is
  disconnected. On 2026-12-18 it was unplugged for a test with no fault
  (see Results). Keep unplugged time short until a longer test confirms.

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

### 2026-12-18: rev A board as probe (`probe-usb.yaml`)

Setup: rev A board, R18 removed (TX path open), powered from the PC over
USB-C (COM4). Firmware: `firmware/probe-usb.yaml`, raw pin 4 bytes on USB.

Voltages, measured earlier with a DC DMM at the CTA module's accessory
jack, brown (pin 8) as ground. Colours mapped with T568B:

| Pin | Wire | Measured | Note |
|---|---|---|---|
| 1 | white/orange | 0 V | Expected 4.3–15 V. Only one power pin is live. |
| 3 | white/green | 5 V | Live. D1/D2 OR it onto VIN_APP. |
| 4 | blue | 3.3 V | Steady level: the capture there was silent. |
| 5 | white/blue | 5 V | Idle high. |
| 7 | white/brown | not measured | |

Captures on pin 4 (30 s each):

| Port | Bytes | Frames | Result |
|---|---|---|---|
| CTA module accessory jack (module in the heater) | 0 | 0 | Silence |
| Heater main port, CTA module unplugged, board in its place | 2294 | 13 | Live traffic, all CRCs good |

Files: `docs/captures/2026-12-18-pin4-main-port.bin` (raw) and `.txt`
(decoded). Replay with
`python tools/gea_sniff.py --from-file docs/captures/2026-12-18-pin4-main-port.bin`.

The CTA module was unplugged for the main-port capture. The Rules section
warns that this can raise fault F96 (a forum claim). No fault appeared
during this test. A longer run may still raise it.

What the heater main port carries:

- Every frame is `0xC0` (heater) → `0x6F` (CTA module). Pin 4 is
  heater → accessory, so replies from `0x6F` would be on pin 5. The module
  was unplugged, so nothing replied.
- Every frame uses command `0xB8`. It is not one of the ERD commands
  (`0xA0`–`0xA8`) that esphome-gea uses. No ACKs (`0xE1`) on this pin.
- With no module to ACK, the repeats below may be retries, not the normal
  rate. A capture with the module present (in-line tap) would tell.
- `0xB8` payload layout (checked against LEN and CRC on all 13 frames):
  `B8, count, then count × (ID hi, ID lo, len, data[len])`.
- The heater repeats a cycle of 4 frames about every 9 s, about one frame
  per 2.2 s:

| Frame | Entries | IDs |
|---|---|---|
| 1 | 3 | F115 (116 B), F117 (116 B), F11A (1 B) |
| 2 | 20 | F010, F011, F100–F110, F11C |
| 3 | 2 | F11D (4 B), F11B (1 B) |
| 4 | 3 | F111 (116 B), F113 (116 B), F119 (1 B) |

- The 116-byte entries are all zeros. In 30 s, only F105 changed
  (0x00F9 → 0x00F8).
- None of the IDs are in the esphome-gea ERD table. Values from frame 2,
  as candidates only. Check them against the heater display:

| ID | Raw | As decimal | Candidate (unverified) |
|---|---|---|---|
| F010 | 00 | 0 | |
| F011 | 0F | 15 | |
| F101 | 28 | 40 | |
| F102 | 04B0 | 1200 | 120.0 (setpoint in 0.1 °F?) |
| F103 | 05AA | 1450 | 145.0 (temperature in 0.1 °F?) |
| F104 | 0597 | 1431 | 143.1 (temperature in 0.1 °F?) |
| F105 | 00F9 → 00F8 | 249 → 248 | Slowly changing value |
| F107 | 00000001 0039CC37 | | 8 bytes |
| F10A | 000DEA36 | 911926 | Counter? |
| F10B | 08020127 | | Version? |
| F10C | 0597 | 1431 | Same as F104 |
| F10E | 05AA | 1450 | Same as F103 |
| F10F | 6B25BDC3FE200564 | | 8 bytes |

Conclusion so far:

- **CTA module accessory jack: not a GEA pass-through, as far as pin 4
  shows.** No bytes in 30 s, pin 1 dead, pin 4 a steady 3.3 V. The module's
  own circuit probably drives this jack. Pin 5 was not captured there.
- **Heater main port: live GEA3 at 230400 baud.** The board's RX path
  (R20 pull-up, U8 at 5 V) reads it with no errors. The main port is
  compatible with rev A's GEA3 interface.
- The heater pushes `0xB8` data to `0x6F` unasked. It is not the `0x4xxx`
  ERDs that `geospring.yaml` uses. Reading those needs a subscribe on
  pin 5 (TX).
- Two ways forward:
  - **Replace the CTA module.** Rev A goes in the main port, alone on the
    bus, so TX has no contention. No F96 so far. Open question: does the
    heater answer ERD requests with the module gone? Next step: refit R18
    and test TX on the main port.
  - **In-line proxy** (rev B idea in `PLAN.md`): keep the module and sit
    between it and the heater.
- Not yet done: capture on pin 5, measure pin 7, idle vs hot
  water draw captures, map the `0xF1xx` IDs to heater values, a TX test
  (refit R18, flash `geospring.yaml`) on the main port.

### 2026-12-19: main port, R18 refitted, probe still flashed

Setup: rev A board in the heater main port, CTA module unplugged. R18
refitted, so U7 now drives pin 5 at its idle level. The board still ran
`probe-usb.yaml`, which never writes to the UART. This is a receive-only
capture, not a TX test.

Capture on pin 4 (47 s):

| Bytes | Frames | ACKs | Bad CRC / LEN | Senders |
|---|---|---|---|---|
| 7751 | 43 | 0 | 0 / 0 | `0xC0` only, all `0xC0` → `0x6F`, command `0xB8` |

Files: `docs/captures/2026-12-19-pin4-main-port-r18.bin` (raw) and `.txt`
(decoded).

Findings:

- U7 driving pin 5 idle did not disturb the bus. No errors.
- Frames 1, 3 and 4 (see the 12-18 table) still repeat about every 10 s.
- Frame 2 (20 entries, F010…F11C) came 19 times in 47 s, at uneven
  gaps of 0.2–4 s. On 12-18 it came about every 9 s. Its bursts line up
  with value changes, so the heater probably sends it on change.
- Values that changed during the capture:
  - F105: 0x00F6 to 0x00F8, back and forth.
  - F106: 0x0015 / 0x0016, toggling.
  - F10C: 0x0508 → 0x050A (128.8 → 129.0 if 0.1 °F).
- Values that differ from 12-18: F100 0x0012 (was 0x0000), F104 0x053F
  (was 0x0597), F10C about 0x0509 (was 0x0597), F10D 0x01 (was 0x00).
  F103 and F10E stayed at 0x05AA. F104 and F10C fell about 9–14 units
  while F103 held. That fits a tank that cooled after a draw, with F103 a
  fixed value. Unverified.

Next: flash `geospring.yaml` and check if the heater answers ERD requests.

### 2026-12-19: TX test on the main port (`geospring.yaml`) — PASS

This is the main result. Rev A works as a GEA3 client on the heater main
port.

Setup: rev A board in the heater main port, CTA module unplugged, R18
refitted. `geospring.yaml` flashed over USB-C. WiFi had placeholder
secrets, so only the USB log was checked, not Home Assistant.

What happened:

1. The board sent subscribe-all (`0xA4`) to `0xC0` as `0xBB`.
2. The heater replied with `0xA5` three times.
3. The heater then sent 336 publications (`0xA6`) to `0xBB` in 45 s. The
   hub ACKs each one (`0xA7`).
4. The hub found **141 ERDs**. All 26 ERDs in `geospring.yaml` were among
   them.
5. No GEA warnings or errors. The heater kept sending its `0xB8` frames to
   `0x6F` too. The hub ignores them.

Files: `docs/captures/2026-12-19-main-port-erds.txt` (all 141 ERDs with
values and esphome-gea names).

Entity values at boot (scaling from `geospring.yaml`):

| Entity | ERD | Raw | Value |
|---|---|---|---|
| Operating mode | 0x4020 | 00 | Hybrid |
| Setpoint | 0x4024 | 04B0 | 120.0 °F |
| Active setpoint | 0x4026 | 05AA | 145.0 °F |
| Mixing valve tank capacity | 0x402A | 01 | High |
| Tank temperature | 0x4060 | 053E | 134.2 °F |
| Lower tank temperature | 0x405F | 0514 | 130.0 °F |
| Evaporator in / out | 0x4061 / 0x4062 | 01CE / 0222 | 46.2 / 54.6 °F |
| Compressor discharge | 0x4063 | 0542 | 134.6 °F |
| Ambient | 0x4064 | 0239 | 56.9 °F |
| Current / voltage | 0x4065 / 0x4066 | 0016 / 00F9 | 22 (raw) / 249 V |
| Relay status | 0x4068 | 0012 | Compressor and fan on |
| Tank size | 0x4041 | 28 | 40 gal |
| Min / max setpoint | 0x4047 | 03B6 05DC | 95.0 / 150.0 °F |
| Anode remaining | 0x40C2 | 5B | 91 % |
| Usable hot water | 0x40D0 | 2E | 46 gal |
| Time until recharged | 0x40CE | 007A | 122 min |
| Controller board temperature | 0x40BB | 036A | 87.4 °F |
| Heater reset count | 0x40C0 | 0010 | 16 |
| Model, serial number | 0x0001, 0x0002 | all zeros | Blank |

Notes:

- The values are plausible: a 40 gal tank, a 120 °F setpoint and the heat
  pump running. Check setpoint and mode against the heater display.
- Active setpoint 145 °F with setpoint 120 °F fits the mixing valve at
  "High". Unverified.
- Current is 22 raw. 2.2 A (0.1 A units) fits a heat pump. `geospring.yaml`
  shows it unscaled. Check against a clamp meter, then add a multiplier.
- Model and serial ERDs are blank on this heater. Hide or drop those
  entities.
- Writes (mode, setpoint) were not tested.

The `0xB8` IDs from 12-18 match ERDs by value:

| `0xB8` ID | ERD | Name |
|---|---|---|
| F100 | 0x4068 | Relay status |
| F101 | 0x4041 | Tank size |
| F102 | 0x4024 | User setpoint |
| F103 | 0x4026 | Actual setpoint |
| F104 | 0x4060 | T2 (tank) temperature |
| F105 | 0x4066 | Voltage |
| F106 | 0x4065 | Current |
| F10B | 0x003A | Version |
| F10D | 0x402A | Mixing valve capacity |

So the heater pushes a fixed status set to the CTA module with `0xB8`. A
receive-only tap could decode these without TX.

Conclusion:

- **The heater main port works for rev A, with no board change.** RX, TX,
  subscribe and publications all work.
- The cost: the CTA module must be unplugged. No F96 fault so far (two
  sessions). A longer run is still needed.
- Open: test writes, WiFi and Home Assistant. Run for a day and watch for
  F96. Then look at the CTA accessory jack again, now that we know what
  real traffic looks like.

### 2026-12-19: TX test on the CTA accessory jack — PASS

Setup: CTA module back in the heater main port. Rev A (R18 fitted,
`geospring.yaml`, USB-C power) in the module's Accessory jack. Logged
4 min over USB, with a board reset at 2 min.

Result:

- Before the RJ45 went in: 0 bytes, subscribe retries ran out. Expected.
- After plug-in, the first packet was `0xA5` from `0xC0`. Then
  publications and discovery of **141 ERDs**.
- The ERD set is the same as on the main port: none missing, none new.
  Only live values differ (temperatures, counters, clock).
- The second boot (after the reset) found all 141 again, with no retries
  and no errors.
- No `0xB8` frames to `0x6F` on this jack. The board sees only its own
  exchange, not the heater–module link.
- No faults on the heater display. The CTA module stayed in place the
  whole time.

Files: `docs/captures/2026-12-19-accessory-jack-erds.txt`.

Why 12-18 saw silence: the probe never transmits, and the module only
answers requests. It does not push data on this jack. The 3.3 V idle on
pin 4 did not stop U8 from reading the replies.

Unknown: whether the module forwards our requests to the heater or
answers from its own copy. Replies carry source `0xC0` either way.

Conclusion:

- **Use the CTA accessory jack.** Keep the CTA module. No board change.
- Open: writes (mode, setpoint), Home Assistant over WiFi, a long run.
  Check that the CTA module still does its job (demand response) with
  the adapter attached.
