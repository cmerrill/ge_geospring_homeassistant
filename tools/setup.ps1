# Install the project toolchain. Run from the repo root.
# Prerequisites: KiCad 9, Python 3.12, uv, Node, git.
$ErrorActionPreference = "Stop"

# jlc-cli (runs through npx; this caches it)
npx -y @jlcpcb/cli --version

# KiCadRoutingTools in its own venv
$krt = "tools\ext\KiCadRoutingTools"
if (-not (Test-Path $krt)) {
    git clone --depth 1 https://github.com/drandyhaas/KiCadRoutingTools.git $krt
}
uv venv -q --allow-existing --python 3.12 "$krt\.venv"
uv pip install -q --python "$krt\.venv\Scripts\python.exe" -r "$krt\requirements.txt"
Push-Location $krt
& .venv\Scripts\python.exe build_router.py
Pop-Location

# CadQuery for the enclosure
uv venv -q --allow-existing --python 3.12 mech\.venv
uv pip install -q --python mech\.venv\Scripts\python.exe cadquery
& mech\.venv\Scripts\python.exe -c "import cadquery as cq; print('cadquery', cq.__version__)"

# JLC/EasyEDA parts library (not in the repo; see docs/libraries.md)
if (-not (Test-Path hw\kicad\libraries\footprints\JLC-MCP.pretty)) {
    python tools\fetch_libs.py
}
