"""PoleMover in Blender: Move Pole and Cancel Pole Pairs on synthetic meshes.
Run: python tools/blender_test.py --blender <blender.exe> test_polemover.py"""
import sys
import time

import bpy
import bmesh
from mathutils import Vector

from common import symmetry  # also puts addons/ on sys.path
import sen_topokit
from sen_topokit.modules import inspector

sen_topokit.register()

fail = []


def check(name, ok, info=""):
    print(("ok   " if ok else "FAIL ") + name + (f"  ({info})" if info else ""))
    if not ok:
        fail.append(name)


def new_object(name, build):
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    build(bm)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='VERT')
    return ob


def edit_bm(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    return bm


def poles(bm):
    return [v for v in bm.verts if not v.is_boundary and v.link_faces and len(v.link_edges) != 4]


def grid(bm, n=12, uvs=False):
    if uvs:
        bm.loops.layers.uv.new()
    bmesh.ops.create_grid(bm, x_segments=n, y_segments=n, size=n / 2, calc_uvs=uvs)


def edge_at(bm, p, q):
    for e in bm.edges:
        a, b = (tuple(round(c, 3) for c in v.co[:2]) for v in e.verts)
        if {a, b} == {p, q}:
            return e
    raise AssertionError(f"no edge {p} {q}")


def rotate(bm, p, q, ccw=True):
    bmesh.ops.rotate_edges(bm, edges=[edge_at(bm, p, q)], use_ccw=ccw)


def select_only(bm, verts, active=None):
    for seq in (bm.faces, bm.edges, bm.verts):
        for x in seq:
            x.select = False
    bm.select_history.clear()
    for v in verts:
        v.select = True
    if active is not None:
        active.select = True
        bm.select_history.add(active)


def run(ob, op, **kw):
    bmesh.update_edit_mesh(ob.data)
    t = time.perf_counter()
    r = op(**kw)
    return r, time.perf_counter() - t


def all_quads(bm):
    return all(len(f.verts) == 4 for f in bm.faces)


# 1. two opposite pairs in the middle of a grid cancel each other
ob = new_object("pairs", lambda bm: (grid(bm), rotate(bm, (0.0, 0.0), (1.0, 0.0))))
bm = edit_bm(ob)
before = len(poles(bm))
select_only(bm, poles(bm))
r, dt = run(ob, bpy.ops.mesh.sen_polepairs)
bm = edit_bm(ob)
check("cancel: two pairs removed", before == 4 and not poles(bm) and all_quads(bm), f"{before} -> {len(poles(bm))}")
check("cancel: time", dt < 2.0, f"{dt:.2f}s")


# 2. one pair next to the border leaves over the border
def border_pair(bm):
    grid(bm, 8)
    for e in list(bm.edges):
        if e.is_boundary:
            continue
        c = bm.copy()
        ce = next(x for x in c.edges if {v.index for v in x.verts} == {v.index for v in e.verts})
        r = bmesh.ops.rotate_edges(c, edges=[ce], use_ccw=True)
        ok = r["edges"] and sorted(len(v.link_edges) for v in c.verts
                                   if not v.is_boundary and len(v.link_edges) != 4) == [3, 5]
        c.free()
        if ok:
            bmesh.ops.rotate_edges(bm, edges=[e], use_ccw=True)
            return
    raise AssertionError("no border pair")


ob = new_object("border", border_pair)
bm = edit_bm(ob)
before = len(poles(bm))
select_only(bm, poles(bm))
r, dt = run(ob, bpy.ops.mesh.sen_polepairs)
bm = edit_bm(ob)
check("cancel: pair leaves over the border", before == 2 and not poles(bm) and all_quads(bm),
      f"{before} -> {len(poles(bm))}")


# 3. a single pole next to the border moves four rings inward
def single_pole(bm):
    grid(bm)
    for e in list(bm.edges):
        if e.is_boundary:
            continue
        c = bm.copy()
        ce = next(x for x in c.edges if {v.index for v in x.verts} == {v.index for v in e.verts})
        r = bmesh.ops.rotate_edges(c, edges=[ce], use_ccw=True)
        ok = r["edges"] and len(poles(c)) == 1
        c.free()
        if ok:
            bmesh.ops.rotate_edges(bm, edges=[e], use_ccw=True)
            return
    raise AssertionError("no single pole")


ob = new_object("single", single_pole)
bm = edit_bm(ob)
pole = poles(bm)[0]
step = Vector((0, -4, 0)) if pole.co.y > 0 else Vector((0, 4, 0))
target = min(bm.verts, key=lambda v: (v.co - (pole.co + step)).length)
pi, ti = pole.index, target.index
select_only(bm, [pole], active=target)
r, dt = run(ob, bpy.ops.mesh.sen_polemove, symmetry=False)
bm = edit_bm(ob)
p, t = bm.verts[pi], bm.verts[ti]
flipped = len(inspector.find(bm, "FLIPPED"))
check("move: target is the pole", len(t.link_edges) == 3 and len(p.link_edges) == 4,
      f"pole {len(p.link_edges)}, target {len(t.link_edges)}")
check("move: one pole, quads only, no flipped faces",
      len(poles(bm)) == 1 and all_quads(bm) and flipped == 0, f"poles {len(poles(bm))}, flipped {flipped}")
check("move: time", dt < 2.0, f"{dt:.2f}s")


# 3b. corner pole of a closed quad sphere: other poles out of reach, clean failure
def quad_sphere(bm):
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=7, use_grid_fill=True)
    for v in bm.verts:
        v.co = v.co.normalized()


ob = new_object("sphere", quad_sphere)
bm = edit_bm(ob)
key = sorted(tuple(sorted(v.index for v in f.verts)) for f in bm.faces)
pole = min(bm.verts, key=lambda v: (v.co - Vector((1, 1, 1)).normalized()).length)
target = min(bm.verts, key=lambda v: (v.co - Vector((1, 0.5, 0.5)).normalized()).length)
select_only(bm, [pole], active=target)
r, dt = run(ob, bpy.ops.mesh.sen_polemove)
bm = edit_bm(ob)
same = sorted(tuple(sorted(v.index for v in f.verts)) for f in bm.faces) == key
check("move: out of reach fails cleanly", r == {'CANCELLED'} and same and dt < 2.0, f"{r}, {dt:.2f}s")


# 4. symmetric grid with mirrored pairs stays symmetric
def sym_pairs(bm):
    grid(bm)
    rotate(bm, (-4.0, 0.0), (-3.0, 0.0), True)
    rotate(bm, (4.0, 0.0), (3.0, 0.0), False)


ob = new_object("sym", sym_pairs)
bm = edit_bm(ob)
_v, f0 = symmetry(bm)
select_only(bm, poles(bm))
before = len(poles(bm))
r, dt = run(ob, bpy.ops.mesh.sen_polepairs)
bm = edit_bm(ob)
_v, f1 = symmetry(bm)
check("symmetry: mirrored result", f0 == 1.0 and f1 == 1.0 and len(poles(bm)) < before,
      f"faces {f0:.3f} -> {f1:.3f}, poles {before} -> {len(poles(bm))}")


# 5. UVs stay with their vertices (grid without seams, relax off)
ob = new_object("uv", lambda bm: (grid(bm, uvs=True), rotate(bm, (0.0, 0.0), (1.0, 0.0))))
bm = edit_bm(ob)
uv = bm.loops.layers.uv.active
start = {}
for f in bm.faces:
    for loop in f.loops:
        start[loop.vert.index] = loop[uv].uv.copy()
select_only(bm, poles(bm))
r, dt = run(ob, bpy.ops.mesh.sen_polepairs, relax=False)
bm = edit_bm(ob)
uv = bm.loops.layers.uv.active
worst = max((loop[uv].uv - start[loop.vert.index]).length for f in bm.faces for loop in f.loops)
check("uvs kept", worst < 1e-4 and not poles(bm), f"max uv shift {worst:.6f}")


# 6. triangles and hidden faces next to the poles are never touched
def guarded(bm):
    grid(bm)
    rotate(bm, (0.0, 0.0), (1.0, 0.0))


ob = new_object("guard", guarded)
bm = edit_bm(ob)
tri_face = min(bm.faces, key=lambda f: (f.calc_center_median() - Vector((-1.5, 0.5, 0))).length)
bmesh.ops.triangulate(bm, faces=[tri_face])
hidden = min(bm.faces, key=lambda f: (f.calc_center_median() - Vector((2.5, -0.5, 0))).length)
hidden_verts = frozenset(v.index for v in hidden.verts)
hidden.hide_set(True)
tris_before = sorted(frozenset(v.index for v in f.verts) for f in bm.faces if len(f.verts) == 3)
select_only(bm, [v for v in poles(bm) if not v.hide])
r, dt = run(ob, bpy.ops.mesh.sen_polepairs)
bm = edit_bm(ob)
tris_after = sorted(frozenset(v.index for v in f.verts) for f in bm.faces if len(f.verts) == 3)
hidden_ok = any(f.hide and frozenset(v.index for v in f.verts) == hidden_verts for f in bm.faces)
check("guard: triangles and hidden faces unchanged",
      len(tris_before) == 2 and tris_before == tris_after and hidden_ok,
      f"tris {len(tris_before)} -> {len(tris_after)}, hidden kept {hidden_ok}")

# 7. wrong selection: cancelled, mesh unchanged
ob = new_object("sel", lambda bm: (grid(bm), rotate(bm, (0.0, 0.0), (1.0, 0.0))))
bm = edit_bm(ob)
nf = len(bm.faces)
key = sorted(tuple(sorted(v.index for v in f.verts)) for f in bm.faces)
select_only(bm, [])
r1, _ = run(ob, bpy.ops.mesh.sen_polemove)
r2, _ = run(ob, bpy.ops.mesh.sen_polepairs)
corner = next(v for v in bm.verts if v.is_boundary)
inner = next(v for v in bm.verts if not v.is_boundary and len(v.link_edges) == 4)
select_only(bm, [inner], active=corner)
r3, _ = run(ob, bpy.ops.mesh.sen_polemove)
bm = edit_bm(ob)
same = sorted(tuple(sorted(v.index for v in f.verts)) for f in bm.faces) == key
check("selection errors cancel", r1 == r2 == r3 == {'CANCELLED'} and same and len(bm.faces) == nf, f"{r1} {r2} {r3}")

# 9. vertex indices out of date (after other edits) still find the right pole
ob = new_object("dirty", single_pole)
bm = edit_bm(ob)
pole = poles(bm)[0]
step = Vector((0, -4, 0)) if pole.co.y > 0 else Vector((0, 4, 0))
target = min(bm.verts, key=lambda v: (v.co - (pole.co + step)).length)
pco, tco = pole.co.copy(), target.co.copy()
select_only(bm, [pole], active=target)
for v in bm.verts:
    v.index = 0
r, dt = run(ob, bpy.ops.mesh.sen_polemove, symmetry=False)
bm = edit_bm(ob)
p = min(bm.verts, key=lambda v: (v.co - pco).length)
t = min(bm.verts, key=lambda v: (v.co - tco).length)
check("dirty indices", r == {'FINISHED'} and len(t.link_edges) == 3 and len(p.link_edges) == 4,
      f"{r}, pole {len(p.link_edges)}, target {len(t.link_edges)}")


# 10. Move Pole with Symmetry X on a mesh wider than the search region
def wide_sym(bm):
    bmesh.ops.create_grid(bm, x_segments=40, y_segments=40, size=20)
    for e in list(bm.edges):
        if e.is_boundary:
            continue
        mid = (e.verts[0].co + e.verts[1].co) / 2
        if mid.x > -16 or mid.y < 16:
            continue
        c = bm.copy()
        ce = next(x for x in c.edges if {v.index for v in x.verts} == {v.index for v in e.verts})
        r = bmesh.ops.rotate_edges(c, edges=[ce], use_ccw=True)
        ok = r["edges"] and len(poles(c)) == 1
        c.free()
        if not ok:
            continue
        a, b = (v.co.copy() for v in e.verts)
        bmesh.ops.rotate_edges(bm, edges=[e], use_ccw=True)
        ma, mb = Vector((-a.x, a.y, 0)), Vector((-b.x, b.y, 0))
        me = next(x for x in bm.edges if {tuple(round(c, 3) for c in v.co) for v in x.verts}
                  == {tuple(round(c, 3) for c in ma), tuple(round(c, 3) for c in mb)})
        for ccw in (False, True):
            c = bm.copy()
            ce = next(x for x in c.edges if {v.index for v in x.verts} == {v.index for v in me.verts})
            bmesh.ops.rotate_edges(c, edges=[ce], use_ccw=ccw)
            ok = symmetry(c)[1] == 1.0 and len(poles(c)) == 2
            c.free()
            if ok:
                bmesh.ops.rotate_edges(bm, edges=[me], use_ccw=ccw)
                return
    raise AssertionError("no mirrored single poles")


ob = new_object("widesym", wide_sym)
bm = edit_bm(ob)
pole = min(poles(bm), key=lambda v: v.co.x)
target = min(bm.verts, key=lambda v: (v.co - (pole.co + Vector((4, 0, 0)))).length)
select_only(bm, [pole], active=target)
_v, f0 = symmetry(bm)
r, dt = run(ob, bpy.ops.mesh.sen_polemove)
bm = edit_bm(ob)
_v, f1 = symmetry(bm)
check("move with symmetry far apart", r == {'FINISHED'} and f0 == 1.0 and f1 == 1.0 and len(poles(bm)) == 2,
      f"{r}, faces {f0:.3f} -> {f1:.3f}, poles {len(poles(bm))}, {dt:.2f}s")

# 11. UV island borders without a seam are never rotated
ob = new_object("uvsplit", lambda bm: grid(bm, uvs=True))
bm = edit_bm(ob)
uv = bm.loops.layers.uv.active
for f in bm.faces:
    if f.calc_center_median().x > 0:
        for loop in f.loops:
            loop[uv].uv.x += 2.0
from sen_topokit.modules import polemover as pm_mod  # noqa: E402
state, _pos, verts = pm_mod.build_state(bm, list(bm.verts), 3)
split = [frozenset(v.index for v in e.verts) for e in bm.edges
         if abs(e.verts[0].co.x) < 1e-6 and abs(e.verts[1].co.x) < 1e-6 and not e.is_boundary]
check("uv split edges locked", split and all(e in state.locked for e in split), f"{len(split)} split edges")

# 8. icons in the UI exist
icons = bpy.types.UILayout.bl_rna.functions["operator"].parameters["icon"].enum_items.keys()
from sen_topokit.modules import polemover  # noqa: E402
check("icons valid", all(i in icons for i in polemover.ICONS.values()), str(polemover.ICONS))

bpy.ops.object.mode_set(mode='OBJECT')
sen_topokit.unregister()
print("RESULT", "FAIL" if fail else "OK")
sys.exit(1 if fail else 0)
