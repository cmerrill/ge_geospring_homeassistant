# Design calculations — rev A (Phase 5)

Status: **draft for review**. Values match `tools/gen_sch.py` (the netlist
source) and the schematic in `hw/kicad/`.

## 1. Appliance input (sheet Power)

| Item | Value | Basis |
|---|---|---|
| OR-ing / reverse block | D1, D2 B5819W (40 V, 1 A) | Anode at RJ45 pin 1 / pin 3, cathodes join at VIN_APP. Reverse polarity is blocked. |
| Surge clamp | D3 SMF15A on VIN_APP | Standoff 15 V, clamp 24.4 V at 8.2 A. |
| Bulk | C1 10 µF 25 V + C2 100 nF 50 V | Input caps for the mux and long patch cable. |
| VIN_SENSE | R1 100 k / R2 22 k, C3 100 nF | 15 V → 2.70 V at GPIO0 (ADC1_CH0). 17 V → 3.07 V. Source impedance 18 k, C3 holds the sample. |

**Risk:** the SMF15A full-surge clamp (24.4 V) is above the TPS2121 abs max
(24 V). The TPS2121 OV2 cut-off (below) protects the rest of the board from
slow overvoltage. A fast surge at full TVS current is not covered. The
appliance supply is a low-energy internal rail, so this risk is accepted
for rev A. Alternative: SMF13A (clamp 21.5 V) if bring-up shows VIN ≤ 12 V.

## 2. Power mux — TPS2121 (U1)

| Pin | Connection | Result |
|---|---|---|
| IN1 | VBUS (USB) | Priority input. |
| IN2 | VIN_APP (appliance) | Used when USB is absent. |
| PR1 | R3 47 k / R4 15 k from VBUS | V_PR1 = VBUS × 15/62. IN1 is used while VBUS > 1.06 × 62/15 = **4.38 V**. |
| CP2 | GND | Comparator off. PR1 alone sets priority (datasheet 9.4). |
| OV1 | GND | No OV cut-off on USB. |
| OV2 | R5 33 k / R6 2.2 k from VIN_APP | Cut-off at 1.06 × 35.2/2.2 = **17.0 V**. |
| ILM | R7 100 k | I_LIM = 65.2 / 100^0.861 = **1.24 A** (100 k is the datasheet maximum, so the lowest limit). |
| SS | C4 100 nF | Slow output ramp; limits inrush into VSYS caps. |
| ST | R8 10 k to 3V3 → GPIO1 (PWR_SRC) | High = USB active, low = appliance active. |
| OUT | VSYS, C5 10 µF | |

The block diagram asked for 0.6 A. The TPS2121 cannot go below ~1.2 A
(R_ILM ≤ 100 k). 1.24 A is still below the USB-C connector and the B5819W
ratings, so this is acceptable.

## 3. 3V3 buck — TPS62933 (U2)

| Item | Value | Basis |
|---|---|---|
| f_SW | RT to GND → **1.2 MHz** | Datasheet pin table. |
| EN | Floating (internal pull-up) | Datasheet allows floating EN. EN abs max is 6 V, so it must not tie to VSYS. |
| FB divider | R9 47 k (top) / R10 15 k | V_OUT = 0.8 × (1 + 47/15) = **3.307 V**. |
| L1 | 2.2 µH FTC252012S2R2MBCA | ΔI = 3.3 × (1 − 3.3/15) / (2.2 µH × 1.2 MHz) ≈ **0.97 A pk-pk** at 15 V in (0.91 A at 12 V). This is 30 % of the 3 A rating, inside TI's 20–40 % guidance. Peak ≈ 0.9 A at 0.4 A load. |
| C_IN | C6 10 µF 25 V + C7 100 nF 50 V | |
| C_OUT | C10, C11 22 µF 25 V (0805) | Plus C15 22 µF, C16 10 µF at the module. Total ≈ 76 µF nominal on 3V3 (E-8 ≥ 22 µF). |
| BST | C8 100 nF BST–SW | Datasheet value. |
| SS | C9 10 nF | t_SS ≈ 1.4 ms (datasheet minimum 6.8 nF). |

## 4. 5V_BUS LDO — HT7550-1 (U3)

VIN = VSYS (4.4–17 V), C12 1 µF 25 V. VOUT = 5V_BUS, C13 10 µF + C14 100 nF.
Load ≈ 5–10 mA. Dissipation at 17 V × 10 mA ≈ 0.12 W (SOT-89: fine).
On USB power, VSYS ≈ 4.9 V, so 5V_BUS ≤ 4.8 V (in dropout). The datasheet
gives VDIF only at 1 mA (100 mV max) and none at 10 mA. Real dropout at
10 mA is unspecified and may drop 5V_BUS to about 4 V. Measure it on the
board. The LVC1T45 B side accepts 1.65–5.5 V, so this is fine across that
range.

## 5. USB-C (sheet USB and UI)

- CC1/CC2: R13, R14 5.1 k to GND (sink, default USB power).
- D+/D−: USBLC6-2SC6 (U5). VBUS pin of U5 on VBUS.
- VBUS bulk: C19 10 µF + C20 100 nF (USB limit ≤ 10 µF).
- SBU1/SBU2 not connected. Shell (EH) to GND.

## 6. ESP32-C6-MINI-1U (sheet MCU)

- 3V3: C15 22 µF + C16 10 µF + C17 100 nF at the module.
- EN: R11 10 k to 3V3 + C18 1 µF → τ = 10 ms (Espressif guide). RESET button SW1 to GND.
- GPIO8: R12 10 k pull-up (strapping, must be high for SPI boot).
- GPIO9: BOOT button SW2 to GND (internal pull-up).
- GPIO4, 5, 15: left floating (strapping defaults).
- LEDs: GPIO2 → R15 1 k → red, GPIO3 → R16 1 k → green. ≈ 1.3 mA each.
- Test pads TP1–TP4: U0TXD, U0RXD, 3V3, GND. Not on the BOM.

## 7. Appliance bus (sheet Appliance bus)

**GEA3 TX:** GPIO19 (R17 10 k pull-up) → U7 SN74LVC1T45 A (DIR = 3V3, A→B)
→ B → R18 100 Ω → RJ45 pin 5. D6 BAV99 clamps the B side to 5V_BUS/GND.

**GEA3 RX:** RJ45 pin 4 → R19 100 Ω → node with R20 10 k to 5V_BUS and D7
BAV99 → U8 B (DIR = GND, B→A) → A → GPIO20.

**ESD:** U6 SRV05-4 on RJ45 pins 4, 5, 7. VP = 5V_BUS, VN = GND. IO4 unused.

**GEA2 (all DNP in rev A):** GPIO21 (R21 10 k) → U9 74LVC1G07 → Q1 DTA143X
base (emitter at 5V_BUS) → GEA2_BUS. R22 22 k pull-down, D8 BAV99 clamp.
GEA2_BUS → R23 120 Ω → RJ45 pin 7, C26 100 pF at the jack. Receive: GEA2_BUS
→ R24 47 k → U10 74LVC1G14 (inverting Schmitt) → GPIO22.

**I-2 (no back-power):** LVC parts have Ioff. The SRV05-4 and BAV99 diodes
could steer a driven bus line into 5V_BUS. This cannot happen in use: when
the RJ45 cable is plugged in, the heater also powers the adapter through
pins 1/3. Accepted.
