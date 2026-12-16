"""Shared helpers for the test scripts. Import after bpy."""
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "addons"))


def quadflow_defaults(**kw):
    """Option dict with the defaults of the QuadFlow operator."""
    from sen_topokit.modules import quadflow
    o = {}
    for name, prop in quadflow.MESH_OT_sen_quadflow.__annotations__.items():
        if "default" in getattr(prop, "keywords", {}):
            o[name] = prop.keywords["default"]
    o.update(kw)
    return o


def stats(bm):
    """tris, irregular inner verts, bad quads (corner <20 or >160 deg)."""
    tris = sum(len(f.verts) == 3 for f in bm.faces)
    irr = sum(1 for v in bm.verts if not v.is_boundary and len(v.link_edges) != 4)
    bad = 0
    for f in bm.faces:
        if len(f.verts) == 4:
            a = [l.calc_angle() for l in f.loops]
            if max(a) > math.radians(160) or min(a) < math.radians(20):
                bad += 1
    return tris, irr, bad


def symmetry(bm):
    from sen_topokit.modules import quadflow
    m = quadflow._Mirror(bm)
    faces = sum(1 for f in bm.faces if m.face(f) is not None) / max(1, len(bm.faces))
    return m.ratio, faces
