"""Search JLC/LCSC parts with jlc-cli and print a compact table.

Usage:
    python tools/jlc_search.py "query one" "query two" [--limit N] [--econ] [--all]

By default only in-stock parts are shown. --econ keeps Economic-PCBA parts only.
"""
import argparse
import json
import subprocess
import sys


def search(query, limit, in_stock=True):
    cmd = ["npx.cmd", "-y", "@jlcpcb/cli", "search", *query.split(), "--json",
           "--limit", str(limit)]
    if in_stock:
        cmd.append("--in-stock")
    out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    try:
        return json.loads(out.stdout).get("results", [])
    except json.JSONDecodeError:
        print(f"!! {query}: {out.stdout[:200]} {out.stderr[:200]}", file=sys.stderr)
        return []


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("queries", nargs="+")
    ap.add_argument("--limit", type=int, default=8)
    ap.add_argument("--econ", action="store_true", help="Economic PCBA parts only")
    ap.add_argument("--all", action="store_true", help="include out-of-stock")
    a = ap.parse_args()
    for q in a.queries:
        print(f"\n## {q}")
        for r in search(q, a.limit, not a.all):
            econ = r.get("pcba_type") == "economic-and-standard"
            if a.econ and not econ:
                continue
            lib = {"basic": "B", "preferred": "P", "extended": "E"}.get(
                r.get("library_type"), r.get("library_type"))
            print(f"{r['lcsc_id']:<12} {lib:<2} {'ECON' if econ else 'STD ':<4} "
                  f"{r.get('stock', 0):>8} ${r.get('price') or 0:<7.4f} "
                  f"{r.get('name', '')[:28]:<28} {r.get('package', '')[:16]:<16} "
                  f"{(r.get('description') or '')[:70]}")


if __name__ == "__main__":
    main()
