# Parts selection — rev A (Phase 3)

Status: **approved** (2026-12-05), antenna option (a). Stock and prices from jlc-cli on 2026-12-05.

Brand policy: smaller-brand parts are allowed (e.g. second-source logic,
LDOs, ESD parts from Nexperia/UMW/TECH PUBLIC-class vendors) if the maker is
real and reputable and a full datasheet exists. Revisit in Phases 5 and 9 to
cut cost or Extended-part fees.
All PCB parts are Economic-PCBA eligible (`pcba_type = economic-and-standard`).
Datasheets are in `datasheets/` (list: `datasheets/parts.txt`, fetch with
`python tools/fetch_datasheets.py`).

Lib: B = JLC Basic (no feeder fee), E = Extended ($3.07 feeder fee each on
Economic).

## 1. Proposed power architecture (drives the part choice)

```
RJ45 pin1 ─B5819W─┐
RJ45 pin3 ─B5819W─┴─ VIN_APP ─ SMF15A TVS ─┐
                                           ├─ TPS2121 (IN2)
USB-C VBUS ─ (USBLC6 on D+/D-) ────────────┴─ TPS2121 (IN1, priority) ─ VSYS
VSYS ─ TPS62933 buck ─ 3V3 (ESP32-C6, LVC logic)
VSYS ─ HT7550 LDO ─ 5V_BUS (GEA3/GEA2 bus side, ~10 mA)
```

- Two Schottky diodes OR the appliance power pins and block reverse polarity.
- TPS2121 gives USB priority (I-3), current limit, and blocks back-feed
  between sources.
- One buck (3.8–30 V input) runs from either source. No 5 V buck is needed.
- 5V_BUS comes from an LDO. On USB the rail sits ~4.8–4.9 V (dropout).
  That is fine for 5 V TTL-threshold logic. Verify GEA3 levels at bring-up.
- Appliance-only operation needs VIN_APP ≥ ~4.3 V at the TPS2121.

## 2. PCB BOM candidates

| Function | Part | LCSC | Lib | Stock | Unit $ | Package | Notes |
|---|---|---|---|---|---|---|---|
| MCU + radio | ESP32-C6-MINI-1U-H4 | C20627095 | E | 2,334 | 4.13 | 13.2×12.5 mm module | 3rd-gen W.FL/MHF III antenna connector on module (not U.FL; see me-bom note A). 4 MB flash, 105 °C. Only -1U variant in stock (N4 = 0) |
| USB-C | HRO TYPE-C-31-M-12 | C165948 | E | 358k | 0.19 | 16-pin SMT + 4 shell legs | 20 V / 5 A rating. Shell legs reflow-soldered |
| RJ45 | Ckmtw R-RJ45R08P-A004 | C385834 | E | 97k | 0.22 | THT, 15.9×15.1×12.6 mm | Plain 8P8C, no magnetics, unshielded. Hand-soldered (Economic THT) |
| Power mux | TPS2121RUXR | C485916 | E | 19k | 0.85 | VQFN-HR-12 2×2.5 mm | 2.8–22 V, **abs max 24 V**, priority mode, current limit |
| Buck 3V3 | TPS62933DRLR | C3200405 | E | 23k | 0.47 | SOT-583 | 3.8–30 V in, 3 A, 1.2 MHz, 12 µA Iq |
| Buck inductor | FTC252012S2R2MBCA 2.2 µH | C5832372 | E | 1.19M | 0.04 | 1008 | 3.8 A sat, 55 mΩ. Value per TI table (1.2 MHz, 3.3 V out) |
| 5V_BUS LDO | HT7550-1 | C347189 | E | 279k | 0.05 | SOT-89 | 30 V in, 100 mA. Load ~10 mA |
| Input OR / reverse | B5819W SL ×2 | C8598 | **B** | 1.85M | 0.02 | SOD-123 | 40 V, 1 A |
| Input TVS | SMF15A | C123802 | E | 80k | 0.03 | SOD-123FL | VBR 16.7 V min, clamp 24.4 V @ 8.2 A. See risk below |
| GEA3 TX/RX level shift | SN74LVC1T45DBVR ×2 | C7843 | E | 204k | 0.08 | SOT-23-6 | Dual-supply 3V3↔5V, Ioff power-off isolation (I-2) |
| GEA2 TX driver | SN74LVC1G07DBVR | C7829 | E | 37k | 0.09 | SOT-23-5 | Open drain, 5.5 V tolerant output |
| GEA2 TX high-side | DTA143XCA (PNP, pre-biased) | C2910198 | E | 3,059 | 0.02 | SOT-23 | Follows FirstBuild GEA2 stage |
| GEA2 RX | SN74LVC1G14DBVR (inverting Schmitt) | C7835 | E | 55k | 0.06 | SOT-23-5 | 5 V tolerant input at 3.3 V supply. Inverting: GEA2 bus is idle-low (changed from 1G17 in Phase 4) |
| Bus clamps | BAV99 | C2500 | **B** | 1.47M | 0.01 | SOT-23 | Per bus line, to 5V_BUS/GND |
| RJ45 ESD | SRV05-4-P-T7 | C85364 | E | 77k | 0.21 | SOT-23-6 | 4 lines: pins 4, 5, 7 (+1 spare) |
| USB ESD | USBLC6-2SC6 | C2687116 | E | 158k | 0.05 | SOT-23-6 | D+/D-/VBUS |
| Buttons (BOOT, RESET) | TS-1187A-B-A-B | C318884 | **B** | 449k | 0.02 | 5.1×5.1 mm SMD | Top-actuated, under pinholes |
| LED status | KT-0603R (red) | C2286 | **B** | 9.46M | 0.01 | 0603 | |
| LED bus | KT-0603G (green) | C12624 | E | 70k | 0.01 | 0603 | Could swap for a Basic colour to save $3.07 |
| Passives | generic 0402/0603/0805 | Basic | **B** | — | — | — | Chosen in Phase 5 from JLC Basic list |

### Antenna option (c) parts (only if option c is chosen)

| Function | Part | LCSC | Lib | Stock | Unit $ | Notes |
|---|---|---|---|---|---|---|
| Chip antenna | Rainsun AN2051-245 | C99727 | E | 40k | 0.46 | 5.1×2 mm, 0.5 dBi peak, needs ground clearance and pi-match |
| U.FL receptacle | HanElectricity IPEX-1 | C47986640 | E | 144k | 0.04 | Feed point for the jumper |
| Pi-match | 0402 C/L | Basic | B | — | — | Values tuned on a VNA; start with 0 Ω / DNP |

## 3. Antenna comparison (ME BOM vs on-board)

| | (a) FPC adhesive antenna | (b) Separate antenna board | (c) Chip antenna on main board |
|---|---|---|---|
| Example | Molex 146153-0050 | Custom small PCB | AN2051-245 + IPEX-1 |
| Size | 34.9 × 9 × 0.1 mm + 50 mm cable | ~15 × 25 mm extra PCB | ~10 × 8 mm board-edge clearance zone |
| Gain / efficiency | 3.2 dBi peak, > 78 % (datasheet) | Design dependent | 0.5 dBi peak; depends on ground plane and tuning |
| Tuning | None (pre-tuned, on plastic) | Needs VNA | Needs VNA for pi-match; untuned likely works but weaker |
| Cost per unit | ~$1.20–3 (distributor) | Extra fab order | ~$0.50 on PCBA + U.FL jumper (~$1) |
| Assembly | Peel, stick, snap U.FL | Extra part to mount | Snap U.FL jumper |
| Effect on PCB | None | None | Adds board area, keep-out, 3 extra parts |

**Phase 6 update:** the module connector is W.FL/MHF III, not U.FL. Option (a)
now uses a 3rd-gen-plug FPC antenna, or the Molex with an adapter jumper
(`docs/me-bom.md` note A).

**Recommendation (Phase 3): (a) Molex 146153-0050** (or -0100 with 100 mm cable).
It has the best RF, needs no tuning tools, and keeps the PCB small. The
enclosure gets a flat inner wall for it, as far from the PCB ground and
cables as the shape allows. Option (c) stays as a fallback if the PCB has
spare edge area after placement (Phase 6).

Molex product spec PS-1461530100 (covers the whole 146153 series) is in
`datasheets/Molex_146153_MOLEX-146153.pdf`, from a Farnell mirror (the
molex.com link failed). Confirmed for 146153-0050: 2.4–2.5 GHz, 3.2 dBi
peak, > 78 % efficiency, return loss < −10 dB, Ø1.13 mm cable, 3M 9077
adhesive. It is a balanced dipole, so it depends less on the PCB ground.

## 4. Cost estimate (2 assembled boards, Economic PCBA)

| Item | Estimate |
|---|---|
| Setup + stencil | $8.18 + $1.53 |
| Extended feeder fees (~15 unique E parts × $3.07) | ~$46 |
| Parts (2 boards) | ~$16 |
| THT hand-solder (RJ45, 10 joints × 2) + labor | ~$4 |
| Joints (~150 × 2) | ~$0.50 |
| **PCBA total (excl. bare PCB and shipping)** | **~$76** |

The Extended feeder fee is the largest cost. Phase 5 can cut it by:
- Using one LED colour from the Basic list.
- Replacing the GEA2 logic with Basic transistors (MMBT3904/3906) where safe.
- Checking which E parts JLC marks "preferred" (no fee).

## 5. Key datasheet checks done

| Check | Result |
|---|---|
| ESP32-C6 strapping pins | GPIO4, GPIO5, GPIO8, GPIO9, GPIO15 (chip datasheet §3). Avoid for bus signals |
| ESP32-C6 USB pins | GPIO12 (D-), GPIO13 (D+) |
| TPS2121 abs max | 24 V on IN1/IN2/OUT. Recommended ≤ 22 V |
| TPS62933 input | 3.8–30 V; 2.2 µH at 1.2 MHz in TI example |
| HT7550 input | up to 30 V |
| RJ45 C385834 | THT, 8 pins on 1.02 mm pitch, 2 × Ø3.25 mm plastic posts |
| USB-C C165948 | 4 slotted PTH shell legs, 20 V / 5 A |

## 6. Risks and open points

| Risk | Plan |
|---|---|
| SMF15A clamp (24.4 V @ 8.2 A) above TPS2121 abs max (24 V) at full surge | Accept for appliance-side surges (low energy), or add a small series resistor / use SMF13A if appliance supply is ≤ 12 V. Decide in Phase 5 |
| Real appliance supply voltage unknown (FirstBuild design allows 4.3–15 V) | Measure at bring-up before connecting; USB is the main supply |
| ESP32-C6-MINI-1U-H4 stock 2,334 (single source) | Check at order time; alternate: ESP32-C6-WROOM-1U (larger) |
| 5V_BUS ~4.85 V on USB | Above 74LVC1T45 B-side minimum and TTL thresholds; confirm GEA3 levels on the real bus |
