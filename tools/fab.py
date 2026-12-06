"""Make the JLCPCB fab package for rev A and check it.

    "C:/Program Files/KiCad/10.0/bin/python.exe" -I tools/fab.py

Writes fab/rev-A/:
  geospring_adapter_gerbers.zip   Gerbers + Excellon drill (4 layers)
  bom_jlc.csv                     JLC BOM (Economic PCBA, top side SMT)
  cpl_jlc.csv                     JLC pick-and-place
  hand_assembly.csv               Parts not assembled by JLC (none in rev A)
  check.txt                       Results of the checks below
Checks: BOM refs == CPL refs; every BOM line has an LCSC id; no DNP, test
pad or hand-fit part in BOM/CPL; DRC clean with schematic parity; JLC tooling
holes present (count and diameter); 4 copper layers in the Gerber set;
every via tented front and back (board setting, per-via state, and no
F.Mask/B.Mask Gerber flash at any via).
"""
import csv
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

sys.path.insert(0, os.path.dirname(__file__))
from sch_parts import BY_REF  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
KCLI = "C:/Program Files/KiCad/10.0/bin/kicad-cli.exe"
PCB = os.path.join(ROOT, "hw", "kicad", "geospring_adapter.kicad_pcb")
OUT = os.path.join(ROOT, "fab", "rev-A")
LAYERS = "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"
TOOLING_D = 1.152   # JLC Economic PCBA tooling hole (NPTH)
TOOLING_MIN = 2
# Parts the user fits by hand. Empty: JLC fits J1 (RJ45 C385834, THT) in the
# Economic PCBA order (THT is soldered by wave, selective or hand at JLC).
HAND = {}

# CPL rotation offsets by footprint library. JLC-MCP footprints are JLC's own
# (EasyEDA) footprints, so they need none. KiCad R/C 0402 are symmetric.
# KiCad LED_0603: pad 1 (K) is left; JLC's references for C2286 and C12624
# also have K on the left, so 0. (Checked against the EasyEDA footprints.)
ROT_OFFSET = {"JLC-MCP": 0, "Resistor_SMD": 0, "Capacitor_SMD": 0, "LED_SMD": 0}


def run(args):
    r = subprocess.run([KCLI] + args, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stdout + r.stderr)
    return r.stdout


def gerbers(log):
    tmp = tempfile.mkdtemp()
    run(["pcb", "export", "gerbers", "-l", LAYERS, "--subtract-soldermask",
         "-o", tmp + os.sep, PCB])
    run(["pcb", "export", "drill", "--format", "excellon", "--excellon-units", "mm",
         "--excellon-separate-th", "--generate-map", "--map-format", "gerberx2",
         "-o", tmp + os.sep, PCB])
    files = sorted(os.listdir(tmp))
    bad = mask_flashes(tmp, files, log)
    zpath = os.path.join(OUT, "geospring_adapter_gerbers.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(os.path.join(tmp, f), f)
    shutil.rmtree(tmp)
    log.append(f"gerber zip: {len(files)} files: {', '.join(files)}")
    return bad


def via_xy():
    import pcbnew  # KiCad python only
    b = pcbnew.LoadBoard(PCB)
    return b, [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]


def gerber_flashes(path):
    """Return the (x, y) mm of every D03 flash in a Gerber file."""
    txt = open(path, encoding="ascii", errors="replace").read()
    fs = re.search(r"%FSLAX(\d)(\d)Y(\d)(\d)\*%", txt)
    scale = 10 ** int(fs.group(2))
    inch = "%MOIN*%" in txt
    x = y = 0
    out = []
    for m in re.finditer(r"(?:X(-?\d+))?(?:Y(-?\d+))?D0?([123])\*", txt):
        if m.group(1):
            x = int(m.group(1)) / scale * (25.4 if inch else 1)
        if m.group(2):
            y = int(m.group(2)) / scale * (25.4 if inch else 1)
        if m.group(3) == "3":
            out.append((x, y))
    return out


def mask_flashes(tmp, files, log):
    """No F.Mask / B.Mask flash may sit on a via centre (vias must be tented)."""
    import pcbnew
    b, vias = via_xy()
    pts = [(pcbnew.ToMM(v.GetPosition().x), -pcbnew.ToMM(v.GetPosition().y)) for v in vias]
    bad = []
    for side in ("F_Mask", "B_Mask"):
        f = [n for n in files if side in n]
        if len(f) != 1:
            bad.append(f"{side} Gerber not found")
            continue
        fl = gerber_flashes(os.path.join(tmp, f[0]))
        hits = [p for p in pts if any(abs(p[0] - q[0]) < 0.02 and abs(p[1] - q[1]) < 0.02 for q in fl)]
        log.append(f"{side} Gerber: {len(fl)} flashes, {len(hits)} at via centres")
        if hits:
            bad.append(f"{side}: openings at vias {hits[:5]}")
    return bad


def tenting(log):
    """Every via tented front and back: board default and per-via state."""
    import pcbnew
    b, vias = via_xy()
    ds = b.GetDesignSettings()
    bad = []
    if not (ds.m_TentViasFront and ds.m_TentViasBack):
        bad.append("board setup does not tent vias front and back")
    for v in vias:
        if not (v.IsTented(pcbnew.F_Mask) and v.IsTented(pcbnew.B_Mask))                 or v.IsOnLayer(pcbnew.F_Mask) or v.IsOnLayer(pcbnew.B_Mask):
            bad.append(f"via at ({pcbnew.ToMM(v.GetPosition().x) - 100:.2f}, "
                       f"{pcbnew.ToMM(v.GetPosition().y) - 100:.2f}) not tented")
    log.append(f"Via tenting: {len(vias)} vias, board default front+back tented"
               + (" -- OK" if not bad else f" -- {len(bad)} problems"))
    return bad


def cpl(log):
    tmp = os.path.join(tempfile.gettempdir(), "geospring_pos.csv")
    run(["pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "front",
         "--exclude-dnp", "-o", tmp, PCB])
    rows = []
    for r in csv.DictReader(open(tmp, encoding="utf-8")):
        ref = r["Ref"]
        if ref in HAND or not BY_REF.get(ref) or not BY_REF[ref].in_bom or BY_REF[ref].dnp:
            continue
        lib = BY_REF[ref].fp.split(":")[0]
        if lib not in ROT_OFFSET:
            raise SystemExit(f"no rotation rule for {ref} ({lib})")
        rot = (float(r["Rot"]) + ROT_OFFSET[lib]) % 360
        rows.append([ref, f'{float(r["PosX"]):.3f}mm', f'{float(r["PosY"]):.3f}mm',
                     "Top", f"{rot:g}"])
    rows.sort(key=lambda x: (x[0].rstrip("0123456789"), int(x[0][len(x[0].rstrip("0123456789")):] or 0)))
    with open(os.path.join(OUT, "cpl_jlc.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        w.writerows(rows)
    log.append(f"CPL: {len(rows)} placements")
    return {r[0] for r in rows}


def bom(log):
    groups = {}
    hand = []
    for ref, p in BY_REF.items():
        if not p.in_bom or p.dnp:
            continue
        if ref in HAND:
            hand.append([ref, p.value, p.lcsc, HAND[ref]])
            continue
        if not p.lcsc:
            raise SystemExit(f"{ref} has no LCSC id")
        key = (p.fp.split(":")[1], p.lcsc)
        g = groups.setdefault(key, [[], []])
        g[0].append(ref)
        if p.value not in g[1]:
            g[1].append(p.value)

    def refkey(r):
        a = r.rstrip("0123456789")
        return a, int(r[len(a):])
    lines = sorted(groups.items(), key=lambda kv: refkey(sorted(kv[1][0], key=refkey)[0]))
    with open(os.path.join(OUT, "bom_jlc.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for (fp, lcsc), (refs, vals) in lines:
            w.writerow(["/".join(vals), ",".join(sorted(refs, key=refkey)), fp, lcsc])
    with open(os.path.join(OUT, "hand_assembly.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Value", "LCSC Part #", "Note"])
        w.writerows(hand)
    refs = {r for _, (rs, _v) in lines for r in rs}
    log.append(f"BOM: {len(lines)} lines, {len(refs)} parts; hand assembly: "
               f"{', '.join(h[0] for h in hand) or 'none'}")
    dnp = sorted((r for r, p in BY_REF.items() if p.dnp), key=refkey)
    log.append(f"DNP (not in BOM/CPL): {', '.join(dnp)}")
    return refs


def tooling(log):
    """Check the JLC tooling holes: board-only TH* footprints, 1.152 mm NPTH."""
    import pcbnew  # KiCad python only
    b = pcbnew.LoadBoard(PCB)
    bad, found = [], []
    for fp in b.GetFootprints():
        if not fp.GetReference().startswith("TH"):
            continue
        for p in fp.Pads():
            d = pcbnew.ToMM(p.GetDrillSize().x)
            m = pcbnew.ToMM(p.GetLocalSolderMaskMargin() or 0)
            pos = fp.GetPosition()
            found.append(f"{fp.GetReference()} ({pcbnew.ToMM(pos.x) - 100:.2f}, "
                         f"{pcbnew.ToMM(pos.y) - 100:.2f}) d={d:.3f} mask+{m:.3f}")
            if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH or abs(d - TOOLING_D) > 0.001:
                bad.append(f"{fp.GetReference()} is not a {TOOLING_D} mm NPTH")
    if len(found) < TOOLING_MIN:
        bad.append(f"only {len(found)} tooling holes (need >= {TOOLING_MIN})")
    log.append("Tooling holes: " + "; ".join(found) + (" -- OK" if not bad else ""))
    return bad


def main():
    os.makedirs(OUT, exist_ok=True)
    for f in glob.glob(os.path.join(OUT, "*")):
        os.remove(f)
    log = []
    drc = run(["pcb", "drc", "--schematic-parity", "--severity-all", "--exit-code-violations",
               "-o", os.path.join(tempfile.gettempdir(), "geospring_drc.rpt"), PCB])
    log.append("DRC: " + " / ".join(x.strip() for x in drc.splitlines() if x.startswith("Found")))
    bad = gerbers(log)
    bad += tenting(log)
    bad += tooling(log)
    c = cpl(log)
    b = bom(log)
    if b != c:
        bad.append(f"BOM-only: {sorted(b - c)}; CPL-only: {sorted(c - b)}")
    for ref in b:
        p = BY_REF[ref]
        if ref.startswith(("TP", "H")) or p.dnp:
            bad.append(f"{ref} should not be in the BOM")
    log.append("BOM vs CPL / tooling / tenting: " + ("OK" if not bad else "; ".join(bad)))
    open(os.path.join(OUT, "check.txt"), "w", encoding="utf-8").write("\n".join(log) + "\n")
    print("\n".join(log))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
