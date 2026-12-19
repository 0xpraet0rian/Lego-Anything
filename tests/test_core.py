"""Runs the plugin's backend outside OrcaSlicer with a stub `orca` module."""
import sys, types, os, zipfile, glob, tempfile, math, re
import numpy as np
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "dist"))
orca = types.ModuleType("orca")
class _B:  # base class stand-ins
    def __init__(self): pass
    def post_message(self, m): pass
orca.pages = types.SimpleNamespace(PagesPluginCapabilityBase=_B)
orca.base = _B; orca.plugin = lambda c: c; orca.register_capability = lambda c: None
orca.host = types.SimpleNamespace(plugin=types.SimpleNamespace(storage=lambda: tempfile.gettempdir()))
sys.modules["orca"] = orca
import _plugin_under_test as L

def box_tris(x0,y0,z0,x1,y1,z1):
    v=np.array([[x,y,z] for z in(z0,z1) for y in(y0,y1) for x in(x0,x1)],float)
    f=[(0,2,3),(0,3,1),(4,5,7),(4,7,6),(0,1,5),(0,5,4),(2,6,7),(2,7,3),(0,4,6),(0,6,2),(1,3,7),(1,7,5)]
    return v[np.array(f)].astype(np.float32)

# STL round trip (binary)
t = box_tris(0,0,0,20,20,10)
import struct
data = b"\0"*80 + struct.pack("<I", len(t)) + b"".join(struct.pack("<12fH", 0,0,0, *tri.flatten(), 0) for tri in t)
assert np.allclose(L.parse_stl(data), t)
asc = "solid x\n" + "".join("facet normal 0 0 0\nouter loop\n" + "".join("vertex %g %g %g\n"%tuple(v) for v in tri) + "endloop\nendfacet\n" for tri in t) + "endsolid"
assert np.allclose(L.parse_stl(asc.encode()), t)
print("stl ok")

# real Orca-side 3MF from Colour Split
for f in glob.glob(os.path.expandvars(r"%APPDATA%\OrcaSlicer\orca_plugins\plugin_data\colour_split_win_x86_64\*.3mf"))[:2]:
    objs = L.parse_3mf(open(f,"rb").read())
    print(os.path.basename(f), [(o["name"], o["tris"].shape, o["tris"].reshape(-1,3).min(0).round(1), o["tris"].reshape(-1,3).max(0).round(1)) for o in objs])

# write + re-read
out = os.path.join(tempfile.gettempdir(), "lego_test.3mf")
studs=[dict(x=5,y=5,z0=9.4,z1=11.7), dict(x=13,y=5,z0=9.4,z1=11.7)]
holes=[dict(x=5,y=5,z0=-0.5,z1=2.1)]
st = L.write_3mf(out, "box", t, studs, holes, dict(pitch=8, stud_d=4.8, gap=0.05, wall=1.2, style="round"))
print(st)
z = zipfile.ZipFile(out); print(z.namelist())
import xml.dom.minidom as md
md.parseString(z.read("3D/3dmodel.model")); md.parseString(z.read("Metadata/model_settings.config"))
print(z.read("Metadata/model_settings.config").decode()[:900])
back = L.parse_3mf(open(out,"rb").read())
print("reparsed", back[0]["name"], back[0]["tris"].shape)
# cylinder volume sanity (closed + positive orientation)
v,tr = L.cylinder(0,0,0,2,2.4,32); V=np.array(v); vol=sum(np.dot(V[a],np.cross(V[b],V[c]))/6 for a,b,c in tr)
print("cyl volume", round(vol,3), "expected", round(math.pi*2.4**2*2,3))

# every socket style, new layout
def grid(coords, z1=2.1): return [dict(i=i, j=j, x=4+8*i, y=4+8*j, z0=-0.5, z1=z1) for i, j in coords]
base = box_tris(0,0,0,48,32,9.6)
studs = [dict(x=4,y=4,z0=9,z1=11.3)]
PBASE = dict(pitch=8, stud_d=4.8, gap=0.05, wall=1.2)
for label, style, cs in (("brick 2x2", "brick", [(0,0),(1,0),(0,1),(1,1)]), ("brick 1x3", "brick", [(0,0),(1,0),(2,0)]),
                         ("pocket", "pocket", [(0,0),(1,0)]), ("round", "round", [(0,0)]), ("flat", "none", [])):
    o = os.path.join(tempfile.gettempdir(), "lego_%s.3mf" % label.replace(" ", "_"))
    r = L.write_3mf(o, "box", base, studs, grid(cs) if style != "none" else [], dict(PBASE, style=style))
    zz = zipfile.ZipFile(o); md.parseString(zz.read("3D/Objects/object_1.model")); md.parseString(zz.read("3D/3dmodel.model"))
    cfg = zz.read("Metadata/model_settings.config").decode()
    back = L.parse_3mf(open(o,"rb").read())
    print(label, r, "parts:", re.findall(r'subtype="(\w+)"', cfg), "reparsed tris:", back[0]["tris"].shape[0])
    # the negative part (sockets) must NOT come back as solid geometry when the file is read again
    assert back[0]["tris"].shape[0] == r["triangles"] - (0 if style == "none" else len(L.build_sockets(grid(cs), dict(PBASE, style=style))[1])), label
# cavity areas against closed form (rt = 8/sqrt2 - 2.4 - 0.05)
def area(cs, style="brick"):
    v, t = L.build_sockets(grid(cs, 2.0), dict(PBASE, style=style)); V = np.array(v)
    return sum(np.dot(V[a],np.cross(V[b],V[c]))/6 for a,b,c in t) / 2.5
a_ = 2.45; rt = 8/math.sqrt(2) - 2.45
assert abs(area([(0,0)]) - (2*a_)**2) < 0.05
assert abs(area([(0,0),(1,0),(0,1),(1,1)]) - ((8+2*a_)**2 - math.pi*rt**2)) < 0.3
print("cavity areas ok")
# rotation: stays on the bed, keeps size, preserves volume, 4 x 90 degrees returns to the start
wedge = box_tris(0,0,0,40,20,10)
r = L.rotate_tris(wedge, "y", 90)
print("rotate y90 bbox", r.reshape(-1,3).min(0).round(3), r.reshape(-1,3).max(0).round(3))
assert abs(r.reshape(-1,3)[:,2].min()) < 1e-4
rr = wedge
for _ in range(4): rr = L.rotate_tris(rr, "z", 90)
assert np.allclose(rr, wedge, atol=1e-3), "4x90 should return to the start"
r15 = L.rotate_tris(wedge, "x", 15); assert abs(r15.reshape(-1,3)[:,2].min()) < 1e-4
print("rotation ok")


# DUPLO "hollow" style: thin walls, tube, 1 mm grip pads (areas in closed form)
import math
hp, w, sr, g = 8, 1.5, 4.75, 0.08
prm = dict(pitch=16, stud_d=9.5, gap=0.08, wall=1.5, style="hollow")
def _area(poly):
    xs = [q[0] for q in poly]; ys = [q[1] for q in poly]
    return 0.5 * abs(sum(xs[i] * ys[(i + 1) % len(xs)] - ys[i] * xs[(i + 1) % len(xs)] for i in range(len(xs))))
cs = [(0, 0), (1, 0), (0, 1), (1, 1)]
tot = sum(_area(L.socket_polygon({(a - c[0], b - c[1]) for a, b in cs if (a, b) != c}, prm)) for c in cs)
exp = (32 - 2 * w) ** 2 - math.pi * (hp * math.sqrt(2) - sr - g) ** 2 - 8 * 1.0 * ((hp - w) - (sr + g))
assert abs(tot - exp) < 0.5, (tot, exp)
a1 = _area(L.socket_polygon(set(), prm))
assert abs(a1 - ((2 * (hp - w)) ** 2 - 4 * ((hp - w) - (sr + g)))) < 0.5, a1
print("hollow areas ok", round(tot, 2), round(exp, 2))

# scaling is a matrix too: about the bbox centre, model stays on the bed
_t = L.apply_matrix(np.array([[[0, 0, 0], [10, 0, 0], [0, 20, 30]]], np.float32), [1.5, 0, 0, 0, 1.5, 0, 0, 0, 1.5])
_v = _t.reshape(-1, 3)
assert abs((_v.max(0) - _v.min(0))[0] - 15) < 1e-4 and abs((_v.max(0) - _v.min(0))[2] - 45) < 1e-4 and abs(_v[:, 2].min()) < 1e-6
print("scale ok")
