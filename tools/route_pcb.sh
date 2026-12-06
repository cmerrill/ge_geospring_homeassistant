#!/usr/bin/env bash
# Rebuild and route the 4-layer board. Run from the repo root in Git Bash:
#   bash tools/route_pcb.sh            (up to 8 attempts)
#   TRIES=1 bash tools/route_pcb.sh    (one attempt)
# 1. gen_pcb.py places parts, writes nets, outline, holes, keep-outs, the
#    plane zones (In1 GND; In2 +3V3/VSYS/VBUS/VIN_APP/5V_BUS; GND on F/B)
#    and locked pre-routes: the USB D+/D- pair (usb_pair, ~90 ohm, hand
#    geometry) and a few links at the dense U1 and GEA2 pads (PREROUTE).
# 2. (No route_diff.py step: the USB pair is pre-routed and excluded.)
# 3. route.py: every other net on F.Cu/B.Cu. Plane nets get tap vias into
#    their In1/In2 zone. Vias stay 0.1 mm off same-net pads (no via-in-pad).
# 4. stitch_gnd.py adds GND stitching vias and refills the zones; the result
#    replaces hw/kicad/geospring_adapter.kicad_pcb.
# 5. silk_refs.py puts a reference label on F.SilkS next to each top part.
# 6. KiCad DRC with schematic parity.
# The router result varies from run to run on this dense board. Steps 2-6
# repeat until DRC reports 0 violations, 0 unconnected and 0 parity issues.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd -W 2>/dev/null || pwd)
KPY="C:/Program Files/KiCad/10.0/bin/python.exe"
KCLI="C:/Program Files/KiCad/10.0/bin/kicad-cli.exe"
KRT="$ROOT/tools/ext/KiCadRoutingTools"
WORK="$ROOT/build/route"
BOARD="$ROOT/hw/kicad/geospring_adapter.kicad_pcb"
rm -rf "$WORK"; mkdir -p "$WORK"
"$KPY" -I "$ROOT/tools/gen_pcb.py"
cp "$BOARD" "$ROOT/hw/kicad/geospring_adapter.kicad_pro" "$WORK/"
COMMON=(--clearance 0.15 --escalation board --via-size 0.6 --via-drill 0.3
        --grid-step 0.1 --same-net-pad-clearance 0.1 --layers F.Cu B.Cu)
for try in $(seq 1 "${TRIES:-8}"); do
    echo "== attempt $try"
    (
        cd "$KRT"
        export MSYS2_ARG_CONV_EXCL='*'
        .venv/Scripts/python.exe -X utf8 py_router/route.py "$WORK/geospring_adapter.kicad_pcb" "$WORK/final.kicad_pcb" \
            --nets '*' '!unconnected*' '!USB_D[PN]' --no-bga-zones --track-width 0.2 "${COMMON[@]}" \
            --power-nets 'GN[D/]' '+3V[3/]' '*VIN_APP' 'VBU[S/]' '*VSYS' '5V_BU[S/]' '*/SW' '*RJ_P1' '*RJ_P3' \
            --power-nets-widths 0.4 0.4 0.5 0.5 0.5 0.4 0.5 0.5 0.5 \
            --layer-costs 1.0 1.3 \
            > "$WORK/route.log" 2>&1
    )
    grep -E "Single-ended:|Multi-point:" "$WORK/route.log" | tail -2
    cp "$WORK/final.kicad_pcb" "$BOARD"
    "$KPY" -I "$ROOT/tools/stitch_gnd.py" "$BOARD"
    "$KPY" -I "$ROOT/tools/silk_refs.py" "$BOARD"
    "$KCLI" pcb drc --schematic-parity --severity-all \
        -o "$ROOT/hw/kicad/drc.rpt" "$BOARD" > "$WORK/drc.log"
    grep Found "$WORK/drc.log"
    if [ "$(grep -c 'Found 0 ' "$WORK/drc.log")" = 3 ]; then
        echo "route_pcb: DRC clean on attempt $try"
        exit 0
    fi
done
echo "route_pcb: no DRC-clean result after ${TRIES:-8} attempts" >&2
exit 1
