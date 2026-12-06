"""FDM printability check for the enclosure parts.

Slices mech/out/{base,lid}.stl in print orientation into 0.2 mm layers at
0.1 mm pixels and reports:
  - overhangs steeper than ~45 deg from vertical, and bridges (span, location);
  - walls thinner than 2 perimeters (0.8 mm) and features under 0.4 mm;
  - slender posts (height / width > 8);
  - where supports would be needed, with zone rules. Any overhang on a hinge
    face (base groove, lid skirt and lip) is FORBIDDEN, whatever its reach.

Print orientation: base floor-down. Lid roof-down (turned 180 deg about X).

Usage:  python mech/printcheck.py        (run mech/enclosure.py first)
Exit code 1 if a region needs support in a forbidden zone.
"""
import os
import sys

import numpy as np
from scipy import ndimage as ndi

import enclosure as E

LAYER, PX = 0.2, 0.1
NOZZLE = 0.4
MIN_WALL = 2 * NOZZLE          # 2 perimeters
SMALL_OH = 1.0                 # cantilever reach that prints without support (mm)
MAX_BRIDGE = 10.0              # bridge span that prints without support (mm)
SLENDER = 8.0


# ---------------------------------------------------------------- mesh / slicing
def load_stl(path):
    """Read an ASCII or binary STL; return (n, 3, 3) triangles."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:5] == b"solid" and b"facet" in data[:400]:
        v = [list(map(float, ln.split()[1:4])) for ln in data.decode().splitlines()
             if ln.strip().startswith("vertex")]
        return np.array(v).reshape(-1, 3, 3)
    n = int(np.frombuffer(data, np.uint32, 1, 80)[0])
    rec = np.frombuffer(data, np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)),
                                        ("a", "<u2")]), n, 84)
    return rec["v"].astype(float)


def slice_mesh(tri, z0, nz, x0, y0, nx, ny):
    """Even-odd raster of the mesh at layer mid-heights. Returns (nz, ny, nx)."""
    vol = np.zeros((nz, ny, nx), bool)
    zmin, zmax = tri[:, :, 2].min(1), tri[:, :, 2].max(1)
    for k in range(nz):
        z = z0 + (k + 0.5) * LAYER + 1e-5
        t = tri[(zmin < z) & (zmax > z)]
        if not len(t):
            continue
        pts = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            pa, pb = t[:, a], t[:, b]
            cross = (pa[:, 2] - z) * (pb[:, 2] - z) < 0
            s = np.where(cross, (z - pa[:, 2]) / np.where(cross, pb[:, 2] - pa[:, 2], 1), np.nan)
            pts.append(pa[:, :2] + s[:, None] * (pb[:, :2] - pa[:, :2]))
        pts = np.stack(pts, 1)                       # (m, 3 edges, 2)
        ok = ~np.isnan(pts[:, :, 0])
        keep = ok.sum(1) == 2
        pts, ok = pts[keep], ok[keep]
        seg = pts[ok].reshape(-1, 2, 2)              # two crossing edges per triangle
        # pixel-row crossings, half-open rule
        (xa, ya), (xb, yb) = seg[:, 0].T, seg[:, 1].T
        ra = (ya - y0) / PX - 0.5
        rb = (yb - y0) / PX - 0.5
        lo = np.ceil(np.minimum(ra, rb)).astype(int)
        hi = np.ceil(np.maximum(ra, rb)).astype(int)  # rows lo..hi-1
        cnt = np.clip(hi - lo, 0, None)
        idx = np.repeat(np.arange(len(seg)), cnt)
        rows = lo[idx] + (np.arange(cnt.sum()) - np.repeat(np.cumsum(cnt) - cnt, cnt))
        yc = y0 + (rows + 0.5) * PX
        f = (yc - ya[idx]) / (yb[idx] - ya[idx])
        xc = xa[idx] + f * (xb[idx] - xa[idx])
        col = np.ceil((xc - x0) / PX - 0.5).astype(int)
        m = (rows >= 0) & (rows < ny)
        tog = np.zeros((ny, nx + 1), np.int32)
        np.add.at(tog, (rows[m], np.clip(col[m], 0, nx)), 1)
        vol[k] = (np.cumsum(tog, 1)[:, :nx] % 2).astype(bool)
    return vol


def disk(r):
    a = np.arange(-int(r), int(r) + 1)
    return (a[:, None] ** 2 + a[None, :] ** 2) <= r * r


# ---------------------------------------------------------------- zones
def zones(part):
    """Named boxes (print frame, mm): rules for support-needed regions."""
    z = []
    # connector openings: supports are OK at the opening tops (user decision)
    for name, (u, zc, w, h, _) in (("USB-C", E.USB), ("RJ45", E.RJ)):
        x, zz = E.bx(u), E.Z_PCB_TOP + zc
        box = (x - w / 2 - 1, x + w / 2 + 1, E.Y_OUT_F - 1, E.Y_IN_F + 1,
               zz - h / 2 - 1, zz + h / 2 + 1)
        z.append(("support OK (connector opening top)", f"{name} opening", box, "ok"))
    xh, yh = E.bx(E.CLOSE_HOLE[0]), E.by(E.CLOSE_HOLE[1])
    r = E.CB_D / 2 + 1.5
    z.append(("accepted (H3 counterbore ceiling, bridge steps)", "H3",
              (xh - r, xh + r, yh - r, yh + r, -1, E.Z_SPLIT), "ok"))
    # engraved RESET / BOOT labels on the roof (bed face): short bridges
    # over the letter recesses, LABEL_DEPTH above the bed
    bb = E.sw_labels().val().BoundingBox()
    z.append(("accepted (engraved labels, short bridges)", "labels",
              (bb.xmin - 0.5, bb.xmax + 0.5, bb.ymin - 0.5, bb.ymax + 0.5,
               E.Z_TOP - E.LABEL_DEPTH - 0.5, E.Z_TOP + 1), "ok"))
    # hinge faces are a mechanical interface: no overhang at all (M-3)
    for name, box in E.hinge_zones(part):
        z.append(("FORBIDDEN (hinge face overhang)", name, box, "forbid"))
    # forbidden: inside the board-screw bosses and pilots, pinhole tubes
    for (u, v) in E.BOARD_HOLES:
        x, y = E.bx(u), E.by(v)
        z.append(("FORBIDDEN (boss / pilot)", f"boss {u},{v}",
                  (x - 4, x + 4, y - 4, y + 4, -1, E.Z_SPLIT), "forbid"))
    for (u, v) in E.SW:
        x, y = E.bx(u), E.by(v)
        z.append(("FORBIDDEN (pinhole tube)", f"tube {u},{v}",
                  (x - 2.5, x + 2.5, y - 2.5, y + 2.5, E.Z_SPLIT, E.Z_TOP + 1), "forbid"))
    return z


def to_model(part, p):
    """Print-frame point -> model frame (lid is printed turned over)."""
    x, y, z = p
    return (x, -y, E.Z_TOP - z) if part == "lid" else (x, y, z)


def classify(part, p_model, bridge, reach):
    for label, name, (x0, x1, y0, y1, z0, z1), kind in zones(part):
        x, y, z = p_model
        if x0 <= x <= x1 and y0 <= y <= y1 and z0 <= z <= z1:
            return label, name, kind
    if reach <= SMALL_OH:
        return "accepted (small overhang)", "", "ok"
    if bridge and 2 * reach <= MAX_BRIDGE:
        return f"accepted (bridge <= {MAX_BRIDGE:.0f} mm)", "", "ok"
    on_face = (abs(abs(p_model[0]) - E.X_OUT) < 1.0 or abs(p_model[1] - E.Y_OUT_F) < 1.0
               or abs(p_model[1] - E.Y_OUT_B) < 1.0 or p_model[2] < 0.5
               or p_model[2] > E.Z_TOP - 0.5)
    if on_face:
        return "FORBIDDEN (support on outer face)", "", "forbid"
    return "support needed", "", "support"


# ---------------------------------------------------------------- analysis
def analyse(part, tri):
    if part == "lid":                     # roof down: (x, y, z) -> (x, -y, Z_TOP - z)
        tri = tri.copy()
        tri[:, :, 1] *= -1
        tri[:, :, 2] = E.Z_TOP - tri[:, :, 2]
    lo, hi = tri.reshape(-1, 3).min(0), tri.reshape(-1, 3).max(0)
    x0, y0 = lo[0] - 1, lo[1] - 1
    nx, ny = int((hi[0] - x0 + 1) / PX) + 1, int((hi[1] - y0 + 1) / PX) + 1
    nz = int(round((hi[2] - lo[2]) / LAYER))
    vol = slice_mesh(tri, lo[2], nz, x0, y0, nx, ny)

    def where(k, j, i):
        return (round(float(x0 + (i + 0.5) * PX), 1), round(float(y0 + (j + 0.5) * PX), 1),
                round(float(lo[2] + (k + 0.5) * LAYER), 1))

    # overhangs / bridges: a layer may step out 1 layer height (45 deg) plus
    # 0.05 mm raster noise past the layer below
    reach_px = LAYER / PX + 0.5
    unsup = np.zeros_like(vol)
    dist = np.zeros(vol.shape, np.float32)
    bridge_px = np.zeros_like(vol)
    for k in range(1, nz):
        below = ndi.binary_dilation(vol[k - 1], disk(reach_px))
        u = vol[k] & ~below
        u = ndi.binary_opening(u, np.ones((2, 2)))      # drop 1-px raster noise
        if not u.any():
            continue
        unsup[k] = u
        sup = vol[k] & ~u
        dist[k] = np.where(u, ndi.distance_transform_edt(~sup) * PX, 0)
        lab, n = ndi.label(u)
        ring = ndi.binary_dilation(u, np.ones((3, 3))) & sup
        for c in range(1, n + 1):
            comp = lab == c
            contact = ring & ndi.binary_dilation(comp, np.ones((3, 3)))
            _, nc = ndi.label(contact, np.ones((3, 3)))
            edge = ndi.binary_dilation(comp, np.ones((3, 3))) & ~comp
            frac = contact.sum() / max(edge.sum(), 1)
            if nc >= 2 or frac > 0.6:
                bridge_px[k][comp] = True
    lab3, n3 = ndi.label(unsup, np.ones((3, 3, 3)))
    items = []
    for c, sl in enumerate(ndi.find_objects(lab3), 1):
        m = lab3[sl] == c
        d = np.where(m, dist[sl], 0)
        if m.sum() < 4:
            continue
        reach = float(d.max())
        idx = np.unravel_index(np.argmax(d), d.shape)
        k, j, i = (idx[0] + sl[0].start, idx[1] + sl[1].start, idx[2] + sl[2].start)
        bridge = bool(bridge_px[k, j, i])
        p = where(k, j, i)
        pm = to_model(part, p)
        label, zone, kind = classify(part, pm, bridge, reach)
        area = m.sum() * PX * PX
        items.append(dict(p=p, pm=tuple(round(v, 1) for v in pm), reach=reach,
                          bridge=bridge, label=label, zone=zone, kind=kind, area=area,
                          span=2 * reach if bridge else reach))

    # thin walls (< 2 perimeters) and tiny features (< 1 nozzle)
    thin = []
    se = disk(MIN_WALL / 2 / PX)
    tl = np.zeros_like(vol)
    tw = np.zeros(vol.shape, np.float32)
    for k in range(nz):
        if not vol[k].any():
            continue
        t = vol[k] & ~ndi.binary_opening(vol[k], se)
        t = ndi.binary_opening(t, np.ones((3, 3)))     # ignore corner slivers
        tl[k] = t
        tw[k] = np.where(t, 2 * ndi.distance_transform_edt(vol[k]) * PX, 0)
    lab3, _ = ndi.label(tl, np.ones((3, 3, 3)))
    for c, sl in enumerate(ndi.find_objects(lab3), 1):
        m = lab3[sl] == c
        w = float(np.where(m, tw[sl], 0).max())
        # skip chamfer tips (< 0.6 mm2 in total) and walls at the 0.8 mm limit:
        # at 0.1 mm pixels a 0.8 mm wall measures 0.8 +- 0.1
        if m.sum() < 60 or w >= MIN_WALL - 0.05:
            continue
        idx = np.unravel_index(np.argmax(np.where(m, tw[sl], 0)), m.shape)
        k, j, i = (idx[0] + sl[0].start, idx[1] + sl[1].start, idx[2] + sl[2].start)
        z_span = (sl[0].stop - sl[0].start) * LAYER
        if z_span <= 0.4:                   # 1-2 layers where chamfers meet
            continue
        thin.append(dict(pm=tuple(round(v, 1) for v in to_model(part, where(k, j, i))),
                         w=w, h=z_span, vol=m.sum() * PX * PX * LAYER))

    # slender posts: stacks of small islands
    slender = []
    isl = np.zeros_like(vol)
    for k in range(nz):
        lab, n = ndi.label(vol[k])
        if n < 2:
            continue
        sizes = ndi.sum(np.ones_like(lab), lab, range(1, n + 1))
        small = np.isin(lab, 1 + np.nonzero(sizes * PX * PX < 50)[0])
        isl[k] = small
    lab3, _ = ndi.label(isl, np.ones((3, 3, 3)))
    for c, sl in enumerate(ndi.find_objects(lab3), 1):
        m = lab3[sl] == c
        h = (sl[0].stop - sl[0].start) * LAYER
        widths = [min(np.ptp(np.nonzero(m[k].any(1))[0]), np.ptp(np.nonzero(m[k].any(0))[0]))
                  * PX + PX for k in range(m.shape[0]) if m[k].any()]
        w = min(widths)
        if h < 1.0:
            continue
        k = sl[0].start
        j, i = (sl[1].start + sl[1].stop) // 2, (sl[2].start + sl[2].stop) // 2
        slender.append(dict(pm=tuple(round(v, 1) for v in to_model(part, where(k, j, i))),
                            h=h, w=w, ratio=h / w))
    return dict(nz=nz, items=items, thin=thin, slender=slender, unsup=unsup,
                frame=(x0, y0, lo[2]))


def report(part, r):
    print(f"\n=== {part}: " + ("floor down" if part == "base" else "roof down (turned over)")
          + f", {r['nz']} layers of {LAYER} mm")
    print("  overhangs / bridges (model coords, mm):")
    if not r["items"]:
        print("    none")
    for it in sorted(r["items"], key=lambda d: -d["reach"]):
        kind = "bridge span" if it["bridge"] else "overhang reach"
        print(f"    at {it['pm']}: {kind} {it['span']:.1f}, area {it['area']:.1f} mm2"
              f" -> {it['label']}" + (f" [{it['zone']}]" if it["zone"] else ""))
    print(f"  walls < {MIN_WALL} mm (2 perimeters):")
    if not r["thin"]:
        print("    none")
    for t in sorted(r["thin"], key=lambda d: d["w"]):
        tag = "FEATURE < 0.4 mm" if t["w"] < NOZZLE else "thin wall"
        print(f"    at {t['pm']}: {tag}, {t['w']:.2f} mm wide over {t['h']:.1f} mm height")
    print(f"  slender posts (height / width > {SLENDER:.0f}):")
    bad = [s for s in r["slender"] if s["ratio"] > SLENDER]
    if not bad:
        top = max(r["slender"], key=lambda s: s["ratio"], default=None)
        print("    none" + (f" (worst {top['ratio']:.1f}:1 at {top['pm']})" if top else ""))
    for s in bad:
        print(f"    at {s['pm']}: {s['h']:.1f} high x {s['w']:.1f} wide ({s['ratio']:.1f}:1)")
    return sum(it["kind"] == "forbid" for it in r["items"])


def main():
    bad = 0
    res = {}
    for part in ("base", "lid"):
        tri = load_stl(os.path.join(E.OUT, f"{part}.stl"))
        res[part] = r = analyse(part, tri)
        bad += report(part, r)
    sup = [(p, it) for p, r in res.items() for it in r["items"] if it["kind"] != "ok"]
    print("\nsupports:", "none needed" if not sup else
          "; ".join(f"{p} {it['pm']} {it['label']}" for p, it in sup))
    # support-region points (print frame) for mech/render.py
    pts = {}
    for p, r in res.items():
        k, j, i = np.nonzero(r["unsup"])
        x0, y0, z0 = r["frame"]
        pts[p] = np.c_[x0 + (i + 0.5) * PX, y0 + (j + 0.5) * PX, z0 + (k + 0.5) * LAYER]
    np.savez(os.path.join(E.OUT, "overhangs.npz"), **pts)
    print("PRINT CHECK", "FAIL" if bad else "PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
