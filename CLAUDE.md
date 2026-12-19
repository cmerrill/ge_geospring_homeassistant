# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Hardware project: a small ESP32-C6 board that plugs into the RJ45 service port of a GE GeoSpring water heater (PH40S10BPY, GEA3 bus). It publishes data to Home Assistant. Firmware is ESPHome + esphome-gea in `firmware/` (compiles; `geospring.yaml` runs on rev A, read path verified). Fab is JLCPCB Economic PCBA. The enclosure is 3D printed. Rev A boards are built. On 2026-12-19 rev A worked on the CTA module's Accessory jack with the module in place. That is the chosen port (see `docs/accessory-port-test.md`). Claude never places orders.

`PLAN.md` holds decisions, phases and a change log. Its status text and layout section lag behind: the board is now 4-layer and KiCad 10 (the plan still says 2-layer in places). Trust `docs/ee-me-interface.md` and the generator scripts over `PLAN.md`. Append to the `PLAN.md` change log when a decision changes.

## Environment (Windows)

- KiCad 10 is not on PATH. Scripts call `C:/Program Files/KiCad/10.0/bin/` (`kicad-cli.exe`, `python.exe`) by full path.
- Run KiCad's Python with `-I`: `"C:/Program Files/KiCad/10.0/bin/python.exe" -I tools/<script>.py`. It provides `pcbnew`.
- CadQuery lives in `mech/.venv`. The router lives in `tools/ext/KiCadRoutingTools` with its own venv. Both are gitignored.
- Rebuild the toolchain with `tools/setup.ps1`.
- `.sh` scripts run in Git Bash from the repo root.
- Datasheet PDFs are gitignored. Re-fetch them with `tools/fetch_datasheets.py` (list in `datasheets/parts.txt`).
- The JLC/EasyEDA parts library (`JLC-MCP*` symbols, footprints, 3D models) is gitignored. Fetch it with `python tools/fetch_libs.py` before `gen_sch.py` or `gen_pcb.py`. It re-applies `hw/kicad/libraries/jlc-edits/local-edits.patch`. Never commit these files. If the USB-C part (C165948) fails, use `--skip C165948`. See `docs/libraries.md`.
- `build/` is gitignored scratch space. `build/board.step` is the exception in practice: `mech/enclosure.py --check` needs it (see below).

## Source of truth and generated files

The KiCad schematic and PCB are **generated**. Do not hand-edit them in KiCad and expect the edits to survive.

- Netlist: `tools/sch_parts.py` (parts, pin-to-net maps, LCSC numbers). Change nets here.
- Schematic: `python tools/gen_sch.py` writes `hw/kicad/*.kicad_sch`, one sheet per IC block.
- Netlist check: `python tools/check_netlist.py [baseline.net]` checks every pin against `sch_parts.py`. Pass `hw/kicad/baseline/phase5-label-style.net` to confirm connectivity is unchanged after a redraw.
- PCB: `tools/gen_pcb.py` places parts, writes nets, outline, holes, keep-outs, plane zones and locked pre-routes (USB D+/D- pair). It reads the netlist exported from the schematic. `--check` only runs the placement check.
- Routing: `bash tools/route_pcb.sh` runs gen_pcb, then the KiCadRoutingTools router, `stitch_gnd.py`, `silk_refs.py` and DRC with schematic parity. It retries up to 8 times until DRC is clean, because router output varies per run. Use `TRIES=1` for one attempt. It overwrites `hw/kicad/geospring_adapter.kicad_pcb`.
- Fab: `"C:/Program Files/KiCad/10.0/bin/python.exe" -I tools/fab.py` writes `fab/rev-A/` (Gerbers zip, JLC BOM and CPL) and `check.txt`.
- Review renders: `bash tools/render_pcb.sh` (PCB views), `mech/.venv/Scripts/python.exe mech/render.py` (enclosure). Output goes to `docs/review/`.
- Other checks: `tools/gea_sniff.py` (receive-only GEA3 decoder for a UART adapter; see `docs/accessory-port-test.md`), `tools/usb_report.py` (USB pair length and skew), `tools/audit_3d.py` (3D model heights and offsets).
- Parts search: `python tools/jlc_search.py "query" --econ`. Parts must be Economic-PCBA eligible.

Gate for any PCB change: KiCad DRC with `--schematic-parity` reports 0 violations, 0 unconnected, 0 parity issues. `route_pcb.sh` and `fab.py` check this.

DNP: the GEA2 bus parts are in the schematic and PCB but DNP at fab. They must not appear in the JLC BOM or CPL. `fab.py` enforces this.

## Board and enclosure link

`docs/ee-me-interface.md` is the contract between the PCB (`gen_pcb.py`) and the enclosure (`mech/enclosure.py`). Board coordinates are mm from the top-left corner, y down. Change a value in that doc first, then in the code. Add a line to its change log.

Enclosure workflow:

```powershell
# Export the board STEP first (needed by --check), then:
mech/.venv/Scripts/python.exe mech/enclosure.py            # writes mech/out/{base,lid}.{step,stl}
mech/.venv/Scripts/python.exe mech/enclosure.py --check    # fit, screws, roof, antenna, hinge, plugs, printability
mech/.venv/Scripts/python.exe mech/enclosure.py --printcheck
```

- `--check` loads `build/board.step`. Re-export it after each layout change with `kicad-cli pcb export step --subst-models`.
- The hinge faces must print with no support. `mech/printcheck.py` forbids overhangs there and exits 1 on a violation.
- The 2.4 GHz antenna (Molex 146153, with a soldered-on AMMC pigtail) mounts on the inside of the lid back wall, ≥ 10 mm behind the board. Keep metal away from it. `--check` also checks its cable route and bend radius.

## Firmware

- `firmware/geospring.yaml` (heater entities) includes `firmware/packages/board.yaml` (rev A pins, LEDs, GEA3 hub). `packages/gea2.yaml` is for the DNP GEA2 parts.
- The board pin map in `board.yaml` must match `tools/sch_parts.py`. Change both together.
- ESPHome lives in `firmware/.venv` (gitignored). Run from `firmware/`: `.venv/Scripts/esphome.exe compile geospring.yaml`. Run it from PowerShell, not Git Bash: ESP-IDF refuses to install under MSYS. A first build downloads ~450 MB of ESP-IDF tools to `%LOCALAPPDATA%\esphome\Cache` and takes 20+ minutes.
- `firmware/secrets.yaml` is gitignored. `secrets.yaml.example` is the template.
- esphome-gea is pinned to a commit. It allows one hub per device.

## Docs

- `docs/review/index.html` is the review page: a static page that loads images from `docs/review/{pcb,mech,sch}/`. `PLAN.md` (Review format row) says how to regenerate the images.
- Other docs: `requirements.md`, `parts.md`, `design-calcs.md`, `pcb-plan.md`, `enclosure.md`, `fab.md`, `me-bom.md`, `libraries.md`.
- Licenses: `LICENSE` maps paths to CERN-OHL-S-2.0 (hardware, docs) or MIT (firmware, tools). A new file under `firmware/` or `tools/` is MIT, unless it defines the board.
- `.claude/worktrees/` holds agent worktrees. Ignore it.
