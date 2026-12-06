#!/usr/bin/env bash
# Rebuild and route the board. Run from the repo root in Git Bash:
#   bash tools/route_pcb.sh
# 1. gen_pcb.py places parts and writes nets from the schematic netlist.
# 2. KiCadRoutingTools autoroute.py: GND plane, module fan-out, USB pair.
# 3. route.py routes every net with power-net widths (re-run of step 4).
# 4. Zones are filled; the result replaces hw/kicad/geospring_adapter.kicad_pcb.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd -W 2>/dev/null || pwd)
KPY="C:/Program Files/KiCad/10.0/bin/python.exe"
KRT="$ROOT/tools/ext/KiCadRoutingTools"
WORK="$ROOT/build/route"
rm -rf "$WORK"; mkdir -p "$WORK"
"$KPY" -I "$ROOT/tools/gen_pcb.py"
cp "$ROOT/hw/kicad/geospring_adapter.kicad_pcb" "$ROOT/hw/kicad/geospring_adapter.kicad_pro" "$WORK/"
cd "$KRT"
.venv/Scripts/python.exe -X utf8 py_router/autoroute.py --board-rules --keep-placement \
    "$WORK/geospring_adapter.kicad_pcb" "$WORK/auto.kicad_pcb" > "$WORK/autoroute.log" 2>&1
export MSYS2_ARG_CONV_EXCL='*'
A="$WORK/auto.kicad_pcb.autoroute"
.venv/Scripts/python.exe -X utf8 py_router/route.py "$A/step03_diffpairs.kicad_pcb" "$WORK/final.kicad_pcb" \
    --nets '*' '!unconnected*' --no-bga-zones --clearance 0.15 --escalation board \
    --track-width 0.2 --via-size 0.6 --via-drill 0.3 --grid-step 0.1 \
    --power-nets 'GN[D/]' '+3V[3/]' '*VIN_APP' 'VBU[S/]' '*VSYS' '5V_BU[S/]' '*/SW' '*RJ_P1' '*RJ_P3' \
    --power-nets-widths 0.4 0.4 0.5 0.5 0.5 0.3 0.5 0.5 0.5 \
    --rip-existing-nets 'USB_D[N/]' 'USB_D[P/]' --layers F.Cu B.Cu --layer-costs 1.0 1.5 \
    > "$WORK/route.log" 2>&1
unset MSYS2_ARG_CONV_EXCL
grep -E "Single-ended|Multi-point" "$WORK/route.log"
cp "$WORK/final.kicad_pcb" "$ROOT/hw/kicad/geospring_adapter.kicad_pcb"
"$KPY" -I - "$ROOT/hw/kicad/geospring_adapter.kicad_pcb" <<'PY'
import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(sys.argv[1])
PY
"C:/Program Files/KiCad/10.0/bin/kicad-cli.exe" pcb drc --schematic-parity --severity-all \
    -o "$ROOT/hw/kicad/drc.rpt" "$ROOT/hw/kicad/geospring_adapter.kicad_pcb" | tail -4
