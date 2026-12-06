"""Check schematic connectivity against the netlist source and a baseline.

    python tools/check_netlist.py [baseline.net]

1. Exports the KiCad netlist of hw/kicad/geospring_adapter.kicad_sch.
2. Checks every pin of every part in tools/sch_parts.py lands on its net.
3. If a baseline netlist is given, checks the connectivity is the same.
   Pin order of 2-pin R/C/L parts is ignored (they are not polarised).
Exit code 1 on any difference.
"""
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(__file__))
from sexp import find, find1, parse  # noqa: E402
from sch_parts import BY_REF, NC  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
KCLI = "C:/Program Files/KiCad/10.0/bin/kicad-cli.exe"
SCH = os.path.join(ROOT, "hw", "kicad", "geospring_adapter.kicad_sch")


def load(path):
    tree = parse(open(path, encoding="utf-8").read())
    pins, libs = {}, {}
    for comp in find(find1(tree, "components"), "comp"):
        ls = find1(comp, "libsource")
        libs[find1(comp, "ref")[1]] = f'{find1(ls, "lib")[1]}:{find1(ls, "part")[1]}'
    for net in find(find1(tree, "nets"), "net"):
        name = find1(net, "name")[1]
        name = "~" if name.startswith("unconnected") else name.split("/")[-1]
        for node in find(net, "node"):
            pins[(find1(node, "ref")[1], find1(node, "pin")[1])] = name
    return pins, libs


def per_ref(pins, libs):
    out = {}
    for (ref, pin), net in pins.items():
        out.setdefault(ref, {})[pin] = net
    norm = {}
    for ref, m in out.items():
        lib = libs.get(ref, "")
        if len(m) == 2 and (lib.startswith("Device:R") or lib.startswith("Device:C")
                            or "Inductors" in lib):
            norm[ref] = tuple(sorted(m.values()))
        else:
            norm[ref] = tuple(sorted(m.items()))
    return norm


def main():
    tmp = os.path.join(tempfile.gettempdir(), "geospring_check.net")
    subprocess.run([KCLI, "sch", "export", "netlist", "-o", tmp, SCH], check=True,
                   capture_output=True)
    pins, libs = load(tmp)
    bad = 0
    for ref, p in BY_REF.items():
        for num, want in p.pins.items():
            have = pins.get((ref, num))
            w = "+3V3" if want == "3V3" else want
            if want == NC:
                if have not in (None, "~"):
                    print(f"NC pin connected: {ref}.{num} -> {have}")
                    bad += 1
            elif have != w:
                print(f"MISMATCH {ref}.{num}: want {w}, have {have}")
                bad += 1
    print(f"source check: {len(pins)} pins in netlist, {bad} differences")
    if len(sys.argv) > 1:
        bpins, blibs = load(sys.argv[1])
        a, b = per_ref(bpins, blibs), per_ref(pins, libs)
        diff = 0
        for ref in sorted(set(a) | set(b)):
            if a.get(ref) != b.get(ref):
                print(f"BASELINE DIFF {ref}:\n   was {a.get(ref)}\n   now {b.get(ref)}")
                diff += 1
        print(f"baseline check: {len(a)} parts, {diff} differences")
        bad += diff
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
