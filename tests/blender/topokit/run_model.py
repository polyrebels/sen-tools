"""QuadFlow (optional FlowRelax) on an OBJ file, prints quality numbers and
saves a .blend with the result as object "after".
Usage: python tests/run_model.py in.obj out.blend ["{opts}"] """
import sys
import time

import bpy
import bmesh

from common import quadflow_defaults, stats, symmetry
from sen_topokit.modules import flowrelax as FR
from sen_topokit.modules import quadflow as Q

args = sys.argv[1:]
src, out = args[0], args[1]
kw = eval(args[2]) if len(args) > 2 else {}
do_relax = kw.pop("relax", False)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=src)
ob = bpy.context.selected_objects[0]
ob.name = "after"
bm = bmesh.new()
bm.from_mesh(ob.data)
v0 = len(bm.verts)
ref = FR.Reference(bm) if do_relax else None
t0 = time.time()
Q.tris_to_quads_bmesh(bm, bm.faces[:], quadflow_defaults(**kw))
dt = time.time() - t0
if ref:
    FR.relax(bm, list(bm.faces), FR.default_opts(), ref)
    ref.free()
tris, irr, bad = stats(bm)
mv, mf = symmetry(bm)
print(f"tris={tris} irregular={irr} bad={bad} added={len(bm.verts) - v0} "
      f"mirror_verts={mv:.4f} symmetric_faces={mf:.4f} time={dt:.1f}s")
bm.to_mesh(ob.data)
bm.free()
bpy.ops.wm.save_as_mainfile(filepath=out)
