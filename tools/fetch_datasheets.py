"""Download datasheets for selected LCSC parts into datasheets/.

Usage: python tools/fetch_datasheets.py [parts.txt]
parts.txt lines: <LCSC id> <search name> [direct datasheet URL]
Files are saved as datasheets/<name>_<lcsc>.pdf. Only files that start with
%PDF are kept.
"""
import json
import pathlib
import re
import subprocess
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "datasheets"
UA = {"User-Agent": "Mozilla/5.0 (datasheet-fetch)"}


def find_url(lcsc, name):
    cmd = ["npx.cmd", "-y", "@jlcpcb/cli", "search", name, "--json", "--limit", "30"]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    try:
        for r in json.loads(res.stdout).get("results", []):
            if r.get("lcsc_id") == lcsc:
                return r.get("datasheet")
    except json.JSONDecodeError:
        pass
    return None


def fetch(url, dest):
    req = urllib.request.Request(url, headers=UA)
    data = urllib.request.urlopen(req, timeout=60).read()
    if not data.startswith(b"%PDF"):
        # LCSC sometimes serves an HTML page that embeds the PDF link
        m = re.search(rb'https://datasheet\.lcsc\.com/datasheet/pdf/[^"\'\s]+', data)
        if not m:
            return False
        data = urllib.request.urlopen(
            urllib.request.Request(m.group(0).decode(), headers=UA), timeout=60).read()
        if not data.startswith(b"%PDF"):
            return False
    dest.write_bytes(data)
    return True


def main():
    listfile = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "datasheets" / "parts.txt")
    OUT.mkdir(exist_ok=True)
    for line in listfile.read_text().splitlines():
        line = line.split("#")[0].strip()
        if not line:
            continue
        parts = line.split()
        lcsc, name = parts[0], parts[1]
        url = parts[2] if len(parts) > 2 else find_url(lcsc, name)
        safe = re.sub(r"[^A-Za-z0-9._-]", "_", name)
        dest = OUT / f"{safe}_{lcsc}.pdf"
        if dest.exists():
            print(f"skip  {dest.name}")
            continue
        if not url:
            print(f"NOURL {lcsc} {name}")
            continue
        try:
            ok = fetch(url, dest)
            print(f"{'ok   ' if ok else 'NOPDF'} {dest.name}  {url if not ok else ''}")
        except Exception as e:  # noqa: BLE001
            print(f"FAIL  {lcsc} {name}: {e}")


if __name__ == "__main__":
    main()
