# /// script
# requires-python = ">=3.12"
# dependencies = []
#
# [tool.orcaslicer.plugin]
# name = "Lego Anything"
# description = "Turn any model into a LEGO or DUPLO compatible part: studs on top and sockets underneath, placed wherever you click."
# author = "Lego Anything"
# version = "0.5.0"
# ///
"""
Lego Anything for OrcaSlicer 2.5.x

A tab in the main window. The page (PAGE_B64) shows a top view and a bottom view of the model on a LEGO or DUPLO
grid. The user clicks the grid cells that should get a stud (top) or a socket (bottom).

  page -> plugin   plate | open_path | upload_chunk | build | diag | log
  plugin -> page   objects | mesh_chunk | built | error

Studs are written as an extra normal part of the object, sockets as a negative part (cylinders sunk into the
underside), so the original mesh is never modified and no boolean library is needed. The result is a 3MF that is
handed to the running OrcaSlicer the same way a second launch of OrcaSlicer does.
"""
import base64
import io
import json
import math
import os
import re
import struct
import sys
import time
import traceback
import xml.etree.ElementTree as ET
import zipfile
import zlib

import numpy as np
import orca

CHUNK = 384 * 1024
VERSION = "0.5.0"
PAGE_B64 = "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"
ID_MATRIX = "1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"

ICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
<title>Lego Anything</title>
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#1b3a36"/><stop offset="1" stop-color="#0b1312"/></linearGradient></defs>
<rect width="512" height="512" rx="112" fill="url(#g)"/>
<rect x="3" y="3" width="506" height="506" rx="109" fill="none" stroke="#2dd4bf" stroke-opacity=".35" stroke-width="6"/>
<polygon points="106.0,213.0 256.0,300.0 256.0,412.0 106.0,325.0" fill="#14b8a6"/>
<polygon points="256.0,300.0 406.0,213.0 406.0,325.0 256.0,412.0" fill="#0f766e"/>
<polygon points="106.0,213.0 256.0,126.0 406.0,213.0 256.0,300.0" fill="#5eead4"/>
<ellipse cx="256.0" cy="169.5" rx="34" ry="19.5" fill="#2dd4bf"/>
<rect x="222.0" y="141.5" width="68" height="28" fill="#2dd4bf"/>
<ellipse cx="256.0" cy="141.5" rx="34" ry="19.5" fill="#a7f3e8"/>
<ellipse cx="256.0" cy="142.5" rx="17.0" ry="9.8" fill="#0f766e"/>
<ellipse cx="181.0" cy="213.0" rx="34" ry="19.5" fill="#2dd4bf"/>
<rect x="147.0" y="185.0" width="68" height="28" fill="#2dd4bf"/>
<ellipse cx="181.0" cy="185.0" rx="34" ry="19.5" fill="#a7f3e8"/>
<ellipse cx="181.0" cy="186.0" rx="17.0" ry="9.8" fill="#0f766e"/>
<ellipse cx="331.0" cy="213.0" rx="34" ry="19.5" fill="#2dd4bf"/>
<rect x="297.0" y="185.0" width="68" height="28" fill="#2dd4bf"/>
<ellipse cx="331.0" cy="185.0" rx="34" ry="19.5" fill="#a7f3e8"/>
<ellipse cx="331.0" cy="186.0" rx="17.0" ry="9.8" fill="#0f766e"/>
<ellipse cx="256.0" cy="256.5" rx="34" ry="19.5" fill="#2dd4bf"/>
<rect x="222.0" y="228.5" width="68" height="28" fill="#2dd4bf"/>
<ellipse cx="256.0" cy="228.5" rx="34" ry="19.5" fill="#a7f3e8"/>
<ellipse cx="256.0" cy="229.5" rx="17.0" ry="9.8" fill="#0f766e"/>
</svg>"""

_storage = []
_state = {"meshes": {}, "uploads": {}}  # meshes: id -> {"name": str, "tris": float32 (N,3,3)}


# ---- small helpers ------------------------------------------------------------------------------------------------
def storage_dir():
    """The plugin's data folder. Only callable inside a plugin callback, so remember it when first seen."""
    if not _storage:
        try:
            _storage.append(orca.host.plugin.storage())
        except Exception:
            return None
    return _storage[0]


def log(text):
    d = storage_dir()
    if not d:
        return
    try:
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "lego_debug.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%H:%M:%S ") + str(text)[:6000] + "\n")
    except Exception:
        pass


def page_html():
    return zlib.decompress(base64.b64decode(PAGE_B64)).decode("utf-8")


def safe_name(name, default="model"):
    return re.sub(r"[^\w.\- ]+", "_", os.path.basename(str(name or default))) or default


# ---- reading meshes -----------------------------------------------------------------------------------------------
def parse_stl(data):
    """Binary or ASCII STL -> float32 array (N, 3, 3)."""
    if len(data) >= 84:
        n = struct.unpack_from("<I", data, 80)[0]
        ascii_like = data[:5].lower() == b"solid" and b"facet" in data[:2000]
        if 0 < n and 84 + 50 * n <= len(data) and (84 + 50 * n == len(data) or not ascii_like):
            rec = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
            return np.frombuffer(data, dtype=rec, count=n, offset=84)["v"].astype(np.float32)
    text = data.decode("utf-8", "ignore")
    nums = re.findall(r"vertex\s+(\S+)\s+(\S+)\s+(\S+)", text)
    if not nums:
        raise ValueError("not a readable STL file")
    arr = np.array(nums, dtype=np.float64)
    return arr.reshape(-1, 3, 3).astype(np.float32)


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _matrix(text):
    """3MF transform (12 numbers, row vectors) -> 4x4 column-vector matrix."""
    if not text:
        return np.eye(4)
    v = [float(x) for x in text.split()]
    m = np.eye(4)
    m[:3, :3] = np.array(v[:9]).reshape(3, 3).T
    m[:3, 3] = v[9:12]
    return m


def parse_3mf(data):
    """Orca / Bambu / standard 3MF -> list of {"name", "tris"} with every transform applied (plate coordinates)."""
    z = zipfile.ZipFile(io.BytesIO(data))
    models = {}  # path -> {objectid: (name, tris | None, components)}

    def read(path):
        if z.getinfo(path).file_size > MAX_ZIP_PART:
            raise ValueError("%s is too large" % path)
        return z.read(path)

    def load(path):
        path = path.lstrip("/")
        if path in models:
            return models[path]
        root = ET.fromstring(read(path))
        objs = {}
        for o in root.iter():
            if _local(o.tag) != "object":
                continue
            mesh = comps = None
            for ch in o:
                if _local(ch.tag) == "mesh":
                    mesh = ch
                elif _local(ch.tag) == "components":
                    comps = ch
            tris = None
            if mesh is not None:
                vs, ts = [], []
                for part in mesh:
                    if _local(part.tag) == "vertices":
                        vs = [(float(v.get("x")), float(v.get("y")), float(v.get("z"))) for v in part]
                    elif _local(part.tag) == "triangles":
                        ts = [(int(t.get("v1")), int(t.get("v2")), int(t.get("v3"))) for t in part]
                if vs and ts:
                    ta = np.array(ts)
                    if ta.min() < 0 or ta.max() >= len(vs):
                        raise ValueError("the 3MF has triangles that point at missing vertices")
                    tris = np.array(vs, dtype=np.float64)[ta]
            clist = []
            if comps is not None:
                for c in comps:
                    ppath = None
                    for k, val in c.attrib.items():
                        if k.endswith("}path") or k == "path":
                            ppath = val
                    clist.append((c.get("objectid"), ppath or path, _matrix(c.get("transform"))))
            objs[o.get("id")] = (o.get("name") or "", tris, clist)
        models[path] = objs
        return objs

    budget = [MAX_TRIS]

    def resolve(path, oid, mat, depth=0):
        objs = load(path)
        name, tris, comps = objs[oid]
        out = []
        if tris is not None:
            budget[0] -= len(tris)
            if budget[0] < 0:
                raise ValueError("the 3MF expands to too many triangles")
            flat = tris.reshape(-1, 3)
            flat = flat @ mat[:3, :3].T + mat[:3, 3]
            out.append(flat.reshape(-1, 3, 3))
        if depth < 8:
            for coid, cpath, cm in comps:
                if depth == 0 and subtypes.get((oid, coid), "normal_part") != "normal_part":
                    continue  # negative parts, modifiers and support blockers are not part of the surface
                out += resolve(cpath, coid, mat @ cm, depth + 1)
        return out

    main = "3D/3dmodel.model"
    root = ET.fromstring(read(main))
    names = {}
    subtypes = {}
    for o in load(main).items():
        names[o[0]] = o[1][0]
    try:  # Orca keeps the object names and the part types in the settings file
        cfg = ET.fromstring(read("Metadata/model_settings.config"))
        for ob in cfg.iter("object"):
            for md in ob.findall("metadata"):
                if md.get("key") == "name" and md.get("value"):
                    names[ob.get("id")] = md.get("value")
                    break
            for part in ob.findall("part"):
                subtypes[(ob.get("id"), part.get("id"))] = part.get("subtype") or "normal_part"
    except Exception:
        pass
    result = []
    for build in root.iter():
        if _local(build.tag) != "build":
            continue
        for item in build:
            if _local(item.tag) != "item":
                continue
            oid = item.get("objectid")
            parts = resolve(main, oid, _matrix(item.get("transform")))
            if parts:
                nm = names.get(oid) or "object %s" % oid
                result.append({"name": nm, "tris": np.concatenate(parts).astype(np.float32)})
    if not result:
        raise ValueError("no meshes found in the 3MF")
    return result


MAX_TRIS = 20_000_000
MAX_ZIP_PART = 1_500_000_000


def parse_any(name, data):
    low = name.lower()
    if low.endswith(".3mf"):
        objs = parse_3mf(data)
    else:
        objs = [{"name": os.path.splitext(os.path.basename(name))[0] or "model", "tris": parse_stl(data)}]
    for o in objs:
        if len(o["tris"]) == 0 or not np.isfinite(o["tris"]).all():
            raise ValueError("the mesh is empty or has invalid coordinates")
    return objs


def axis_matrix(axis, deg):
    t = math.radians(float(deg))
    c, s_ = math.cos(t), math.sin(t)
    return {"x": [1, 0, 0, 0, c, -s_, 0, s_, c],
            "y": [c, 0, s_, 0, 1, 0, -s_, 0, c],
            "z": [c, -s_, 0, s_, c, 0, 0, 0, 1]}[axis]


def apply_matrix(tris, m):
    """Rotate with the 3x3 row-major matrix m about the bounding-box centre, then put the model on the bed (min z = 0).
    The page does exactly the same, so the preview and the exported mesh agree."""
    flat = tris.reshape(-1, 3).astype(np.float64)
    ctr = (flat.min(0) + flat.max(0)) / 2.0
    out = (flat - ctr) @ np.array(m, dtype=np.float64).reshape(3, 3).T + ctr
    out[:, 2] -= out[:, 2].min()
    return out.reshape(-1, 3, 3).astype(np.float32)


def rotate_tris(tris, axis, deg):
    return apply_matrix(tris, axis_matrix(axis, deg))


# ---- building the output ------------------------------------------------------------------------------------------
def cylinder(x, y, z0, z1, r, seg=32):
    """Closed cylinder along Z. Returns (vertices list, triangles list), counter-clockwise outward."""
    r = r / math.cos(math.pi / seg)  # circumscribe the polygon so the printed diameter matches
    v = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        v.append((x + r * math.cos(a), y + r * math.sin(a), z0))
    for i in range(seg):
        a = 2 * math.pi * i / seg
        v.append((x + r * math.cos(a), y + r * math.sin(a), z1))
    v.append((x, y, z0))
    v.append((x, y, z1))
    bc, tc = 2 * seg, 2 * seg + 1
    t = []
    for i in range(seg):
        j = (i + 1) % seg
        t.append((i, j, seg + j))
        t.append((i, seg + j, seg + i))
        t.append((bc, j, i))
        t.append((tc, seg + i, seg + j))
    return v, t


def merge_cylinders(items, r, seg=32):
    verts, tris = [], []
    for it in items:
        v, t = cylinder(float(it["x"]), float(it["y"]), float(it["z0"]), float(it["z1"]), r, seg)
        base = len(verts)
        verts += v
        tris += [(a + base, b + base, c + base) for a, b, c in t]
    return verts, tris


def box_mesh(x0, y0, z0, x1, y1, z1):
    v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    t = [(0, 2, 3), (0, 3, 1), (4, 5, 7), (4, 7, 6), (0, 1, 5), (0, 5, 4),
         (2, 6, 7), (2, 7, 3), (0, 4, 6), (0, 6, 2), (1, 3, 7), (1, 7, 5)]
    return v, t


def prism(poly, z0, z1, center):
    """Extrude a polygon that is star-shaped about `center` (counter-clockwise, seen from +z)."""
    n = len(poly)
    cx, cy = center
    v = [(x, y, z0) for x, y in poly] + [(x, y, z1) for x, y in poly] + [(cx, cy, z0), (cx, cy, z1)]
    bc, tc = 2 * n, 2 * n + 1
    t = []
    for i in range(n):
        j = (i + 1) % n
        t += [(i, j, n + j), (i, n + j, n + i), (bc, j, i), (tc, n + i, n + j)]
    return v, t


PAD_W = 1.0


def socket_polygon(nb, p, step_deg=3.0):
    """Underside of a real brick around ONE stud position, as seen from below.
    nb: set of (dx, dy) offsets of the neighbouring selected cells.
    Cavity: the cell square, pulled in to the stud (plus clearance) on every side that has no neighbour, minus
      - a tube (circle) on each cell corner shared by four selected cells,
      - a pin (circle) on the shared edge of a 1-wide strip.
    This is the clamping geometry of US 3005282: each stud touches a tube/pin and a wall."""
    hp = p["pitch"] / 2.0
    sr = p["stud_d"] / 2.0
    g = p["gap"]
    style = p.get("style", "brick")
    a = (hp - p["wall"]) if style in ("pocket", "hollow") else (sr + g)
    xe = hp if (1, 0) in nb else a
    xw = hp if (-1, 0) in nb else a
    yn = hp if (0, 1) in nb else a
    ys = hp if (0, -1) in nb else a
    circles = []
    pads = []  # grip pads of a DUPLO underside: thin ribs on the free sides, reaching the stud (measured 1.0 wide, 1.75 deep)
    if style == "hollow":
        for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if d not in nb:
                pads.append((d, sr + g, PAD_W / 2.0))
    if style in ("brick", "hollow"):
        rt = hp * math.sqrt(2.0) - sr - g
        rp = hp - sr - g
        for sx in (1, -1):
            for sy in (1, -1):
                if (sx, 0) in nb and (0, sy) in nb and (sx, sy) in nb and rt > 0:
                    circles.append((sx * hp, sy * hp, rt))
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if style == "brick" and (dx, dy) in nb and rp > 0:
                px, py = -dy, dx  # the two cells beside the shared edge, on both sides
                if not any(((dx + k * px, dy + k * py) in nb) or ((k * px, k * py) in nb) for k in (1, -1)):
                    circles.append((dx * hp, dy * hp, rp))
    angles = {round(math.radians(k * step_deg), 9) for k in range(int(360 / step_deg))}
    for x, y in ((xe, yn), (-xw, yn), (-xw, -ys), (xe, -ys)):
        angles.add(round(math.atan2(y, x) % (2 * math.pi), 9))
    for (dx, dy), dist, hw in pads:
        for sgn in (1, -1):
            angles.add(round(math.atan2(dy * dist + sgn * hw * abs(dx), dx * dist + sgn * hw * abs(dy)) % (2 * math.pi), 9))
    for cx, cy, r in circles:
        d = math.hypot(cx, cy)
        phi = math.atan2(cy, cx)
        half = math.asin(min(1.0, r / d))
        for q in (phi - half, phi + half, phi):
            angles.add(round(q % (2 * math.pi), 9))
        for kind, edge in (("x", xe), ("x", -xw), ("y", yn), ("y", -ys)):  # where the arc meets a cavity edge
            off = (edge - cx) if kind == "x" else (edge - cy)
            if abs(off) < r:
                w = math.sqrt(r * r - off * off)
                for sgn in (1, -1):
                    px, py = (edge, cy + sgn * w) if kind == "x" else (cx + sgn * w, edge)
                    angles.add(round(math.atan2(py, px) % (2 * math.pi), 9))
    pts = []
    for th in sorted(angles):
        ux, uy = math.cos(th), math.sin(th)
        t = 1e9
        if ux > 1e-12:
            t = min(t, xe / ux)
        elif ux < -1e-12:
            t = min(t, -xw / ux)
        if uy > 1e-12:
            t = min(t, yn / uy)
        elif uy < -1e-12:
            t = min(t, -ys / uy)
        for cx, cy, r in circles:
            b = ux * cx + uy * cy
            disc = b * b - (cx * cx + cy * cy - r * r)
            if b > 0 and disc >= 0:
                t = min(t, b - math.sqrt(disc))
        for (dx, dy), dist, hw in pads:
            along = ux * dx + uy * dy
            if along > 1e-12:
                tp = dist / along
                if abs(-ux * dy + uy * dx) * tp <= hw + 1e-12:
                    t = min(t, tp)
        pts.append((ux * t, uy * t))
    return pts


def build_sockets(items, p):
    """Negative-part mesh for the sockets. style: brick (tubes + walls), pocket (open cavity), round (one hole per cell)."""
    style = p.get("style", "brick")
    if style == "round":
        return merge_cylinders(items, (p["stud_d"] + 2 * p["gap"]) / 2.0)
    cells = {(int(it["i"]), int(it["j"])) for it in items}
    verts, tris = [], []
    for it in items:
        i, j = int(it["i"]), int(it["j"])
        nb = {(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (dx, dy) != (0, 0) and (i + dx, j + dy) in cells}
        poly = socket_polygon(nb, p)
        x, y = float(it["x"]), float(it["y"])
        v, t = prism([(x + qx, y + qy) for qx, qy in poly], float(it["z0"]), float(it["z1"]), (x, y))
        base = len(verts)
        verts += v
        tris += [(a_ + base, b_ + base, c_ + base) for a_, b_, c_ in t]
    return verts, tris


def object_xml(oid, verts, tris):
    vs = "".join('     <vertex x="%.5f" y="%.5f" z="%.5f"/>\n' % v for v in verts)
    ts = "".join('     <triangle v1="%d" v2="%d" v3="%d"/>\n' % t for t in tris)
    return '  <object id="%d" type="model">\n   <mesh>\n    <vertices>\n%s    </vertices>\n    <triangles>\n%s    </triangles>\n   </mesh>\n  </object>\n' % (oid, vs, ts)


def tris_to_indexed(tris):
    flat = np.round(tris.reshape(-1, 3).astype(np.float64), 5)
    uniq, inv = np.unique(flat, axis=0, return_inverse=True)
    return [tuple(map(float, p)) for p in uniq], [tuple(map(int, t)) for t in inv.reshape(-1, 3)]


NS = ('xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
      'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
      'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p"')


def base_block(cells, p, height):
    """A brick-shaped block under the model, one box per grid cell: outline 0.2 mm smaller than the pitch on free sides
    (like a real brick), overlapping 0.1 mm into a neighbouring cell so the boxes fuse into one solid."""
    hp = p["pitch"] / 2.0
    cs = {(int(c["i"]), int(c["j"])) for c in cells}
    verts, tris = [], []
    for c in cells:
        i, j, x, y = int(c["i"]), int(c["j"]), float(c["x"]), float(c["y"])
        xe = hp + 0.1 if (i + 1, j) in cs else hp - 0.1
        xw = hp + 0.1 if (i - 1, j) in cs else hp - 0.1
        yn = hp + 0.1 if (i, j + 1) in cs else hp - 0.1
        ys = hp + 0.1 if (i, j - 1) in cs else hp - 0.1
        v, t = box_mesh(x - xw, y - ys, 0.0, x + xe, y + yn, float(height))
        b = len(verts)
        verts += v
        tris += [(a_ + b, b_ + b, c_ + b) for a_, b_, c_ in t]
    return verts, tris


def write_3mf(path, name, base_tris, studs, holes, p, pockets=None, base=None):
    """3MF laid out like the projects OrcaSlicer writes itself: one object, a sub-object per part in
    3D/Objects/object_1.model, and Metadata/model_settings.config naming each part (normal_part / negative_part)."""
    bv, bt = tris_to_indexed(base_tris)
    parts = [(1, "Model", "normal_part", bv, bt)]
    if studs:
        sv, st = merge_cylinders(studs, p["stud_d"] / 2.0)
        parts.append((2, "Studs", "normal_part", sv, st))
    shd, shh = float(p.get("stud_hole_d", 0) or 0), float(p.get("stud_hole_depth", 0) or 0)
    stud_holes = []
    if studs and shd > 0 and shh > 0:  # hollow studs: a negative cylinder in the top of every stud
        stud_holes = [{"x": s_["x"], "y": s_["y"], "z0": max(float(s_["z1"]) - shh, float(s_["z0"]) + 0.9), "z1": float(s_["z1"]) + 0.3} for s_ in studs]
    if holes or pockets or stud_holes:
        hv, ht = build_sockets(holes, p) if holes else ([], [])
        if stud_holes:
            xv, xt = merge_cylinders(stud_holes, shd / 2.0)
            hv, ht = hv + xv, ht + [(a_ + len(hv), b_ + len(hv), c_ + len(hv)) for a_, b_, c_ in xt]
        if pockets:  # clearance for the baseplate studs that lie under other parts of the model (round, stud-sized)
            pv, pt = merge_cylinders(pockets, (p["stud_d"] + 2 * p["gap"]) / 2.0)
            hv, ht = hv + pv, ht + [(a_ + len(hv), b_ + len(hv), c_ + len(hv)) for a_, b_, c_ in pt]
        parts.append((3, "Sockets", "negative_part", hv, ht))
    if base:
        bv2, bt2 = base_block(base["cells"], p, base["height"])
        parts.append((5, "Base", "normal_part", bv2, bt2))
    obj_id = 4
    nm = re.sub(r'[<>&"\x00-\x1f]', "_", name)
    sub = ['<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" %s>\n'
           ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n <resources>\n' % NS]
    for pid, _n, _s, v, t in parts:
        sub.append(object_xml(pid, v, t))
    sub.append(" </resources>\n <build/>\n</model>\n")
    comps = "".join('    <component p:path="/3D/Objects/object_1.model" objectid="%d" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>\n' % pt[0]
                    for pt in parts)
    model = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" %s>\n'
             ' <metadata name="Application">OrcaSlicer-2.5.4</metadata>\n <metadata name="OrcaSlicer">2.5.4</metadata>\n <metadata name="BambuStudio:3mfVersion">1</metadata>\n'
             ' <resources>\n  <object id="%d" type="model">\n   <components>\n%s   </components>\n  </object>\n </resources>\n'
             ' <build>\n  <item objectid="%d" transform="1 0 0 0 1 0 0 0 1 0 0 0" printable="1"/>\n </build>\n</model>\n'
             % (NS, obj_id, comps, obj_id))
    cfg = ['<?xml version="1.0" encoding="UTF-8"?>\n<config>\n  <object id="%d">\n'
           '    <metadata key="name" value="%s"/>\n    <metadata key="extruder" value="1"/>\n' % (obj_id, nm)]
    for pid, pname, subtype, v, t in parts:
        cfg.append('    <part id="%d" subtype="%s">\n      <metadata key="name" value="%s"/>\n'
                   '      <metadata key="matrix" value="%s"/>\n      <metadata key="extruder" value="1"/>\n'
                   '      <mesh_stat face_count="%d" edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/>\n'
                   '    </part>\n' % (pid, subtype, pname, ID_MATRIX, len(t)))
    cfg.append('  </object>\n</config>\n')
    ct = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
          ' <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
          ' <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n</Types>')
    rel = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
           ' <Relationship Target="%s" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n</Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rel % "/3D/3dmodel.model")
        z.writestr("3D/3dmodel.model", model)
        z.writestr("3D/_rels/3dmodel.model.rels", rel % "/3D/Objects/object_1.model")
        z.writestr("3D/Objects/object_1.model", "".join(sub))
        z.writestr("Metadata/model_settings.config", "".join(cfg))
    return {"studs": len(studs), "sockets": len(holes), "pockets": len(pockets or []), "base_cells": len(base["cells"]) if base else 0, "triangles": sum(len(pt[4]) for pt in parts)}


# ---- hand a file to the running OrcaSlicer (same route a second launch uses) --------------------------------------
def main_window():
    import ctypes
    from ctypes import wintypes
    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
    me = kernel32.GetCurrentProcessId()
    found = []
    enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.GetPropW.restype = wintypes.HANDLE
    user32.GetPropW.argtypes = [wintypes.HWND, wintypes.LPCWSTR]

    def visit(hwnd, _):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value != me:
            return True
        cls = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(hwnd, cls, 64)
        if cls.value == "wxWindowNR" and user32.GetPropW(hwnd, "Instance_Hash_Minor"):
            found.append(hwnd)
            return False
        return True

    user32.EnumWindows(enum_proc(visit), 0)
    return found[0] if found else None


def send_to_orca(paths):
    if sys.platform == "darwin":
        import subprocess
        exe = os.path.abspath(sys.executable or "")
        app = exe[:exe.index(".app/") + 4] if ".app/" in exe else "OrcaSlicer"
        r = subprocess.run(["/usr/bin/open", "-a", app, *[os.path.abspath(p) for p in paths]], capture_output=True, text=True, timeout=30)
        if r.returncode != 0:
            raise RuntimeError("open failed: " + (r.stderr or "").strip())
        return
    if sys.platform != "win32":
        import subprocess
        prog = os.environ.get("APPIMAGE") or os.path.realpath("/proc/self/exe")
        subprocess.Popen([prog, *[os.path.abspath(p) for p in paths]], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
        return
    import ctypes
    from ctypes import wintypes
    hwnd = main_window()
    if not hwnd:
        raise RuntimeError("OrcaSlicer's main window was not found")

    def esc(s):
        return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'

    text = ";".join(esc(a) for a in ["orca-slicer", *[os.path.abspath(p) for p in paths]])

    class COPYDATASTRUCT(ctypes.Structure):
        _fields_ = [("dwData", ctypes.c_size_t), ("cbData", wintypes.DWORD), ("lpData", ctypes.c_void_p)]

    buf = ctypes.create_unicode_buffer(text)
    data = COPYDATASTRUCT(1, ctypes.sizeof(buf), ctypes.cast(buf, ctypes.c_void_p))
    user32 = ctypes.windll.user32
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, ctypes.c_void_p]
    user32.SendMessageW(hwnd, 0x004A, 0, ctypes.byref(data))  # WM_COPYDATA, dwData 1 = "load these files"


# ---- the page bridge ----------------------------------------------------------------------------------------------
class Bridge:
    def __init__(self, post):
        self.post = post

    def handle(self, msg):
        storage_dir()
        req = None
        try:
            if isinstance(msg, str):
                msg = json.loads(msg)
            req = msg.get("req")
            cmd = msg.get("cmd")
            if cmd == "log":
                log("page: " + str(msg.get("text", "")))
            elif cmd == "plate":
                self.plate(req)
            elif cmd == "open_path":
                path = str(msg.get("path", "")).strip().strip('"')
                with open(path, "rb") as f:
                    self.publish(req, parse_any(path, f.read()))
            elif cmd == "upload_chunk":
                self.upload_chunk(msg)
            elif cmd == "hello":
                self.post({"cmd": "hello", "req": req, "version": VERSION})
            elif cmd == "build":
                self.build(msg)
            elif cmd not in ("diag",):
                raise RuntimeError("the installed plugin does not know the command '%s'. Reinstall the Lego Anything plugin file" % cmd)
            elif cmd == "diag":
                log("api: " + json.dumps(self.api_surface(), default=str))
                self.post({"cmd": "diag", "req": req, "text": "Wrote the API surface to lego_debug.log in the plugin data folder."})
        except Exception as e:
            log("handler error: " + traceback.format_exc())
            self.post({"cmd": "error", "req": req, "text": str(e)})

    def api_surface(self):
        out = {}
        for key, fn in (("host", lambda: orca.host), ("plater", lambda: orca.host.plater()), ("model", lambda: orca.host.model())):
            try:
                out[key] = sorted(n for n in dir(fn()) if not n.startswith("_"))
            except Exception as e:
                out[key] = "error %s" % e
        try:
            objs = list(orca.host.model().objects())
            out["object"] = sorted(n for n in dir(objs[0]) if not n.startswith("_")) if objs else []
        except Exception as e:
            out["object"] = "error %s" % e
        return out

    def plate(self, req):
        plater = orca.host.plater()
        if not storage_dir():
            raise RuntimeError("the plugin data folder is not available")
        tmp = os.path.join(storage_dir(), ".lego-plate.3mf")
        try:
            plater.export_3mf_copy(tmp)
            with open(tmp, "rb") as f:
                data = f.read()
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
        self.publish(req, parse_3mf(data))

    def upload_chunk(self, msg):
        req = msg["req"]
        n, i = int(msg["n"]), int(msg["i"])
        if not (0 <= i < n <= 4000) or len(msg["b64"]) > CHUNK * 2:
            raise ValueError("bad upload chunk")
        for old in [k for k in _state["uploads"] if k != req]:
            del _state["uploads"][old]  # a new upload replaces any unfinished one
        buf = _state["uploads"].setdefault(req, {"n": n, "parts": {}})
        buf["parts"][i] = msg["b64"]
        if len(buf["parts"]) < buf["n"]:
            return
        del _state["uploads"][req]
        data = base64.b64decode("".join(buf["parts"][i] for i in range(buf["n"])))
        self.publish(req, parse_any(msg.get("name") or "model.stl", data))

    def send_mesh(self, req, i, tris):
        self.post({"cmd": "mesh_begin", "req": req, "id": i})
        b64 = base64.b64encode(np.ascontiguousarray(tris, dtype="<f4").tobytes()).decode("ascii")
        n = max(1, -(-len(b64) // CHUNK))
        for k in range(n):
            self.post({"cmd": "mesh_chunk", "req": req, "id": i, "i": k, "n": n, "b64": b64[k * CHUNK:(k + 1) * CHUNK]})

    def publish(self, req, objects):
        _state["meshes"] = {i: o for i, o in enumerate(objects)}
        self.post({"cmd": "objects", "req": req, "objects": [{"id": i, "name": o["name"], "triangles": int(len(o["tris"]))}
                                                              for i, o in _state["meshes"].items()]})
        for i, o in _state["meshes"].items():
            self.send_mesh(req, i, o["tris"])
        log("published %d object(s)" % len(objects))

    def build(self, msg):
        req = msg.get("req")
        mesh = _state["meshes"].get(int(msg["object"]))
        if mesh is None:
            raise RuntimeError("load a model first")
        pr = msg["params"]
        pitch, stud_d, gap, wall = (float(pr[k]) for k in ("pitch", "stud_d", "gap", "wall"))
        if not (2 <= pitch <= 50 and 0.5 <= stud_d < pitch and 0 <= gap < 1 and 0.1 <= wall < pitch / 2):
            raise ValueError("parameters out of range (pitch 2-50, stud smaller than pitch, wall under half the pitch)")
        shd, shh = float(pr.get("stud_hole_d", 0) or 0), float(pr.get("stud_hole_depth", 0) or 0)
        if not (0 <= shd < stud_d - 0.5 and 0 <= shh <= 20 and (shd > 0 or shh == 0)):
            raise ValueError("stud hole must be narrower than the stud")
        if pr.get("style") not in ("brick", "round", "pocket", "hollow", "none"):
            raise ValueError("unknown socket style")
        d = storage_dir()
        if not d:
            raise RuntimeError("the plugin data folder is not available")
        os.makedirs(d, exist_ok=True)
        base = safe_name(mesh["name"]) + "-lego-" + time.strftime("%H%M%S")
        path = os.path.join(d, base + ".3mf")
        tris = mesh["tris"]
        for r in msg.get("rots", []):  # the page rotated the model for the preview: repeat the same turns on the real mesh
            if "m" in r:
                m9 = [float(v) for v in r["m"]]
                det = abs(np.linalg.det(np.array(m9).reshape(3, 3))) if len(m9) == 9 else 0.0
                if len(m9) != 9 or not all(math.isfinite(v) for v in m9) or not (1e-3 <= det <= 1e3):
                    raise ValueError("bad rotation or scale matrix")
            tris = apply_matrix(tris, r["m"]) if "m" in r else rotate_tris(tris, str(r["axis"]).lower(), float(r["deg"]))
        pockets = msg.get("pockets", [])
        if len(pockets) > 20000:
            raise ValueError("too many clearance pockets")
        studs = msg.get("studs", [])
        base = msg.get("base")
        lift = float(msg.get("lift", 0) or 0)
        if base:
            if not (0 < len(base.get("cells", [])) <= 5000 and 1 <= float(base.get("height", 0)) <= 60 and 0 <= lift <= 60):
                raise ValueError("bad base block")
            base = {"cells": base["cells"], "height": float(base["height"])}
        if lift:  # the model stands on the base block: raise it (and the studs placed on it) together
            tris = tris.copy()
            tris[:, :, 2] += np.float32(lift)
            studs = [dict(st, z0=float(st["z0"]) + lift, z1=float(st["z1"]) + lift) for st in studs]
        stats = write_3mf(path, mesh["name"], tris, studs, msg.get("holes", []), msg["params"], pockets, base)
        log("built %s %s" % (path, stats))
        for old in os.listdir(d):  # keep the folder tidy
            p = os.path.join(d, old)
            if old.lower().endswith(".3mf") and p != path and time.time() - os.path.getmtime(p) > 3600:
                try:
                    os.remove(p)
                except Exception:
                    pass
        note = "Built %d studs and %d sockets." % (stats["studs"], stats["sockets"])
        try:
            send_to_orca([path])
            note += " Sent to OrcaSlicer. When it asks, \"Open as project\" replaces the current plate; \"Import geometry only\" may drop the socket part, so prefer a project."
            ok = True
        except Exception as e:
            note += " Could not reach OrcaSlicer (%s). Open the file with File > Import: %s" % (e, path)
            ok = False
        self.post({"cmd": "built", "req": req, "ok": ok, "note": note, "path": path})


class LegoPage(orca.pages.PagesPluginCapabilityBase):
    def __init__(self):
        super().__init__()
        self.bridge = Bridge(self.post_message)

    def get_name(self):
        return "Lego Anything"

    def get_ui(self):
        return page_html()

    def get_icon(self):
        try:
            path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lego_anything_icon.svg")
            old = None
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    old = f.read()
            if old != ICON_SVG:  # also replaces an icon left by an earlier version
                with open(path, "w", encoding="utf-8") as f:
                    f.write(ICON_SVG)
            return path
        except Exception:
            return "menu_split_parts"

    def on_message(self, data):
        self.bridge.handle(data)


@orca.plugin
class LegoAnythingPlugin(orca.base):
    def register_capabilities(self):
        storage_dir()
        log("registered")
        orca.register_capability(LegoPage)
