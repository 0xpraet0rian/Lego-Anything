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
PAGE_B64 = ""  # @@PAGE@@ filled in by build.py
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
