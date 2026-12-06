#!/usr/bin/env bash
# Regenerate the PCB review views in docs/review/pcb/.
#   bash tools/render_pcb.sh
# Every view is seen from the TOP. Nothing is mirrored:
#   - SVG layer views: no --mirror. Bottom layers show as an X-ray from the
#     top, so bottom silk text reads backwards. That is correct.
#   - 3d_bottom.png: KiCad renders the bottom from below, which mirrors it
#     left-right. The script flips that image back, so each part sits at
#     the same x,y as in 3d_top.png (an X-ray view of the bottom side).
set -euo pipefail
cd "$(dirname "$0")/.."
K="C:/Program Files/KiCad/10.0/bin/kicad-cli.exe"
PY="C:/Program Files/KiCad/10.0/bin/python.exe"
B=hw/kicad/geospring_adapter.kicad_pcb
D=docs/review/pcb
mkdir -p "$D"

# 3D views (silkscreen is on by default)
"$K" pcb render --side top --width 1600 --height 1250 --quality high -o "$D/3d_top.png" "$B"
"$K" pcb render --side bottom --width 1600 --height 1250 --quality high -o "$D/3d_bottom.png" "$B"
"$PY" -I -c "import sys; from PIL import Image, ImageOps; p = sys.argv[1]; ImageOps.mirror(Image.open(p)).save(p)" "$D/3d_bottom.png"
"$K" pcb render --side top --width 1600 --height 1250 --quality high --rotate "-45,0,30" --zoom 0.9 -o "$D/3d_iso.png" "$B"
"$K" pcb render --side front --width 1600 --height 800 --quality high -o "$D/3d_front.png" "$B"

# Layer views, all from the top, no --mirror
SVG=(pcb export svg --mode-single --page-size-mode 2 --exclude-drawing-sheet)
"$K" "${SVG[@]}" --layers F.Cu,F.SilkS,F.Fab,Edge.Cuts -o "$D/top.svg" "$B"
"$K" "${SVG[@]}" --layers B.Cu,B.SilkS,B.Fab,Edge.Cuts -o "$D/bottom.svg" "$B"
"$K" "${SVG[@]}" --layers In1.Cu,Edge.Cuts -o "$D/in1_gnd.svg" "$B"
"$K" "${SVG[@]}" --layers In2.Cu,Edge.Cuts -o "$D/in2_power.svg" "$B"
echo "render_pcb: views written to $D"
