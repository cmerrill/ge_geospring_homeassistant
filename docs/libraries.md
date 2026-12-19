# Third-party parts libraries

The symbols, footprints and 3D models for 17 parts come from the JLC/EasyEDA
parts library. This repository does not include them. Fetch them once before
you run `tools/gen_sch.py` or `tools/gen_pcb.py`.

## Fetch

Install Node.js, git and Python 3. Then run from the repo root:

```powershell
python tools/fetch_libs.py
```

The script takes these steps:

1. It downloads each part with the JLC CLI (`@jlcpcb/cli`) into a temporary
   project. The download is about 36 MB.
2. It copies the files into `hw/kicad/libraries/`:
   - `symbols/JLC-MCP-*.kicad_sym`
   - `footprints/JLC-MCP.pretty/`
   - `3dmodels/JLC-MCP.3dshapes/`
3. It applies this project's footprint edits from
   `hw/kicad/libraries/jlc-edits/local-edits.patch`.
4. It checks every footprint and 3D model against
   `hw/kicad/libraries/jlc-edits/manifest.sha256`.

The CLI reports an error for C85364 (SRV05-4-P-T7): it cannot convert the
symbol. It still writes the footprint and 3D model. The project uses a KiCad
standard symbol for this part, so the script accepts that error.

If JLC changes a part, the check reports the file. The schematic and PCB files
keep their own embedded copies, so the design itself does not change.

`tools/setup.ps1` runs the script when the libraries are missing. The fetched
files are gitignored. If the USB-C part fails, see "Known issue" below.

## Known issue: the USB-C part (C165948)

In testing on 2026-12-19, the JLC CLI failed for the USB-C connector
TYPE-C-31-M-12 (LCSC C165948). The JLC API returned a web page instead of
data. Three tries in a row failed, while the other 16 parts downloaded. The
cause is unknown. The failure may be temporary.

If the script stops at this part:

1. Run the script again later.
2. Or fetch the other 16 parts and add this one by hand:

   ```powershell
   python tools/fetch_libs.py --skip C165948
   ```

3. Get the part's data from its LCSC page:
   [TYPE-C-31-M-12 on LCSC](https://lcsc.com/product-detail/USB-Type-C_Korean-Hroparts-Elec-TYPE-C-31-M-12_C165948.html).
   The page lists an EasyEDA library entry with pinout and footprint images. I
   found no KiCad download link on it. Convert the EasyEDA data to KiCad with a
   tool you trust.
4. Save the result under these names. The design depends on them:
   - Symbol `TYPE-C-31-M-12`, added to
     `hw/kicad/libraries/symbols/JLC-MCP-Connectors.kicad_sym`.
   - Footprint
     `hw/kicad/libraries/footprints/JLC-MCP.pretty/USB-C_SMD-TYPE-C-31-M-12_1.kicad_mod`.
     The pad names must be `1`, `2`, `3`, `4`, `A1B12`, `A4B9`, `A5`, `A6`,
     `A7`, `A8`, `B1A12`, `B4A9`, `B5`, `B6`, `B7` and `B8`.
   - 3D model
     `hw/kicad/libraries/3dmodels/JLC-MCP.3dshapes/TYPE-C-31-M-12.step`. The
     footprint must point to it with
     `${KIPRJMOD}/libraries/3dmodels/JLC-MCP.3dshapes/TYPE-C-31-M-12.step`.
5. Make the project's two footprint edits by hand. The patch only fits the
   CLI's own output.
   - Set the 3D model offset to `(xyz 0 -0.975 0)`.
   - Delete the three `F.SilkS` lines that close the outline at y = 4.969.
6. Regenerate the board. DRC with schematic parity must report 0 violations
   (see `CLAUDE.md`).

The `--skip` run leaves out the manifest check for the two USB-C files. The
existing schematic and PCB files embed this footprint, so the board does not
change until you regenerate it.

## Fetch one part by hand

```powershell
npx -y @jlcpcb/cli install C2500 -p <empty-folder> --with-3d -y
```

Use an empty temporary folder. The CLI rewrites `sym-lib-table` and
`fp-lib-table` in the folder you give it. Do not point it at `hw/kicad`.
Copy the new files from `<empty-folder>/libraries/` by hand.

## Parts

| LCSC | Part |
|------|------|
| C2500 | BAV99 |
| C7829 | SN74LVC1G07DBVR |
| C7835 | SN74LVC1G14DBVR |
| C7843 | SN74LVC1T45DBVR |
| C8598 | B5819W |
| C85364 | SRV05-4-P-T7 |
| C123802 | SMF15A |
| C165948 | TYPE-C-31-M-12 |
| C318884 | TS-1187A-B-A-B |
| C347189 | HT7550-1 |
| C385834 | R-RJ45R08P-A004 |
| C485916 | TPS2121RUXR |
| C2687116 | USBLC6-2SC6 |
| C2910198 | DTA143XCA |
| C3200405 | TPS62933DRLR |
| C5832372 | FTC252012S2R2MBCA |
| C20627095 | ESP32-C6-MINI-1U-H4 |

## Local edits

The patch changes eight footprints:

- All eight get a corrected 3D model offset. Most get a z height. Two get an
  offset reset to zero.
- The USB-C footprint loses three silkscreen lines.
- The RJ45 footprint loses one silkscreen line. Its front silkscreen is
  shortened so it stays inside the board outline.

`gen_sch.py` also rewrites the fetched symbol files. It sets real pin types and
a background body fill. Run it after every fetch.

## Why the files are not in the repository

EasyEDA's terms (read 2026-12-19) say its content belongs to EasyEDA or its
licensors. They bar copying, publishing and making derivative works without
permission. They do not say whether library parts may be redistributed. The
LCSC and JLCPCB pages that I read do not mention CAD data. This is not legal
advice. Each person who fetches the parts does so under their own terms with
JLC.

KiCad schematic and PCB files embed the symbols and footprints they use.
Those embedded copies stay in `hw/kicad/*.kicad_sch` and
`hw/kicad/geospring_adapter.kicad_pcb`.
