"""Fetch the third-party JLC/EasyEDA parts library into hw/kicad/libraries/.

This repository does not ship these files. See docs/libraries.md and LICENSE.

Steps:
  1. Download each part with the JLC CLI (@jlcpcb/cli) into a temporary project.
  2. Copy the symbols, footprints and 3D models into hw/kicad/libraries/.
  3. Re-apply the project's footprint edits (jlc-edits/local-edits.patch).
  4. Check the result against jlc-edits/manifest.sha256.

Usage:
    python tools/fetch_libs.py [--skip-verify]

Needs Node.js (npx), git and Python 3. Downloads about 36 MB.
"""
import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
LIBS = os.path.join(ROOT, "hw", "kicad", "libraries")
EDITS = os.path.join(LIBS, "jlc-edits")
PATCH = os.path.join(EDITS, "local-edits.patch")
MANIFEST = os.path.join(EDITS, "manifest.sha256")
FP_DIR = os.path.join("footprints", "JLC-MCP.pretty")
M3D_DIR = os.path.join("3dmodels", "JLC-MCP.3dshapes")

# LCSC number and part name. Keep in step with tools/sch_parts.py.
PARTS = [
    ("C2500", "BAV99"),
    ("C7829", "SN74LVC1G07DBVR"),
    ("C7835", "SN74LVC1G14DBVR"),
    ("C7843", "SN74LVC1T45DBVR"),
    ("C8598", "B5819W"),
    ("C85364", "SRV05-4-P-T7"),
    ("C123802", "SMF15A"),
    ("C165948", "TYPE-C-31-M-12"),
    ("C318884", "TS-1187A-B-A-B"),
    ("C347189", "HT7550-1"),
    ("C385834", "R-RJ45R08P-A004"),
    ("C485916", "TPS2121RUXR"),
    ("C2687116", "USBLC6-2SC6"),
    ("C2910198", "DTA143XCA"),
    ("C3200405", "TPS62933DRLR"),
    ("C5832372", "FTC252012S2R2MBCA"),
    ("C20627095", "ESP32-C6-MINI-1U-H4"),
]

# The CLI cannot convert the symbol of these parts and exits with an error.
# It still writes the footprint and 3D model first. The project uses a KiCad
# standard symbol for them. The manifest check catches a missing footprint.
SYMBOL_OPTIONAL = {"C85364"}

# Parts you can skip with --skip, and the files the CLI writes for each.
# Use this when the JLC API fails for the part. See docs/libraries.md.
SKIPPABLE = {
    "C165948": [
        "footprints/JLC-MCP.pretty/USB-C_SMD-TYPE-C-31-M-12_1.kicad_mod",
        "3dmodels/JLC-MCP.3dshapes/TYPE-C-31-M-12.step",
    ],
}


def die(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def install_part(npx, code, tmp):
    """Install one part into the temporary project. Return the CLI result."""
    cmd = [npx, "-y", "@jlcpcb/cli", "install", code, "-p", tmp, "--with-3d", "-y"]
    return subprocess.run(cmd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=300)


def copy_libs(tmp, partial):
    """Copy the fresh JLC-MCP files into hw/kicad/libraries/.

    A full fetch replaces the old files. A partial fetch (--skip) keeps them,
    so files you added by hand for the skipped part survive.
    """
    src = os.path.join(tmp, "libraries")
    sym_src = os.path.join(src, "symbols")
    sym_dst = os.path.join(LIBS, "symbols")
    os.makedirs(sym_dst, exist_ok=True)
    if not partial:
        for name in os.listdir(sym_dst):
            if name.startswith("JLC-MCP") and name.endswith(".kicad_sym"):
                os.remove(os.path.join(sym_dst, name))
    for name in sorted(os.listdir(sym_src)):
        if name.startswith("JLC-MCP") and name.endswith(".kicad_sym"):
            shutil.copy2(os.path.join(sym_src, name), os.path.join(sym_dst, name))
    for rel in (FP_DIR, M3D_DIR):
        dst = os.path.join(LIBS, rel)
        if os.path.isdir(dst) and not partial:
            shutil.rmtree(dst)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copytree(os.path.join(src, rel), dst, dirs_exist_ok=True)


def apply_edits(skip_files):
    """Apply the project's footprint edits. Line endings stay as downloaded."""
    cmd = ["git", "-c", "core.autocrlf=false", "apply", "--ignore-whitespace"]
    for rel in skip_files:
        if rel.endswith(".kicad_mod"):
            cmd.append("--exclude=hw/kicad/libraries/" + rel)
    cmd.append(PATCH)
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        die(f"could not apply {PATCH}:\n{r.stderr.strip()}")


def file_hash(path):
    data = open(path, "rb").read()
    if path.endswith(".kicad_mod"):
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def verify(skip_files):
    """Return the list of manifest entries that are missing or different."""
    bad = []
    for line in open(MANIFEST, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        digest, rel = line.split(None, 1)
        if rel in skip_files:
            continue
        path = os.path.join(LIBS, *rel.split("/"))
        if not os.path.isfile(path):
            bad.append(f"missing    {rel}")
        elif file_hash(path) != digest:
            bad.append(f"different  {rel}")
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--skip-verify", action="store_true",
                    help="do not check the result against the manifest")
    ap.add_argument("--skip", nargs="+", default=[], metavar="CODE",
                    help="do not download these LCSC parts (allowed: "
                         + ", ".join(SKIPPABLE) + "). Add their files by hand.")
    args = ap.parse_args()
    for code in args.skip:
        if code not in SKIPPABLE:
            die(f"cannot skip {code}. You can skip: {', '.join(SKIPPABLE)}")
    skip_files = {f for code in args.skip for f in SKIPPABLE[code]}

    npx = shutil.which("npx")
    if not npx:
        die("npx not found. Install Node.js first.")
    if not shutil.which("git"):
        die("git not found.")

    tmp = tempfile.mkdtemp(prefix="jlc_libs_")
    try:
        for i, (code, name) in enumerate(PARTS, 1):
            if code in args.skip:
                print(f"[{i:2}/{len(PARTS)}] {code:<10} {name}  (skipped)")
                continue
            r = install_part(npx, code, tmp)
            note = ""
            # The JLC API sometimes returns an HTML page. Wait and retry twice.
            for _ in range(2):
                if r.returncode == 0 or code in SYMBOL_OPTIONAL:
                    break
                time.sleep(15)
                r = install_part(npx, code, tmp)
            if r.returncode != 0:
                if code not in SYMBOL_OPTIONAL:
                    print(r.stdout[-600:], r.stderr[-600:], sep="\n", file=sys.stderr)
                    die(f"install of {code} ({name}) failed. Nothing was copied. "
                        "Run the script again later. If one part keeps failing, "
                        "see 'Known issue' in docs/libraries.md and use --skip.")
                note = "  (symbol not converted; the project uses a KiCad symbol)"
            print(f"[{i:2}/{len(PARTS)}] {code:<10} {name}{note}")
        copy_libs(tmp, partial=bool(args.skip))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    apply_edits(skip_files)
    print("Applied jlc-edits/local-edits.patch")
    if skip_files:
        print("Skipped parts: " + ", ".join(args.skip) + ". Add their symbol, "
              "footprint and 3D model by hand. See docs/libraries.md.")

    if args.skip_verify:
        return
    bad = verify(skip_files)
    if bad:
        print("\nThe fetched files differ from the manifest:", file=sys.stderr)
        print("\n".join("  " + b for b in bad), file=sys.stderr)
        print("JLC may have updated these parts. Check the design before you "
              "rebuild.", file=sys.stderr)
        sys.exit(2)
    print("All library files match jlc-edits/manifest.sha256.")


if __name__ == "__main__":
    main()
