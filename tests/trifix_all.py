"""TriFix on every triangle of object "after" in a .blend.
Usage: python tests/trifix_all.py in.blend out.blend [variant]"""
import sys

import bpy
import bmesh

from common import stats, symmetry
from sen_topokit.modules import trifix

args = sys.argv[1:]
src, out = args[0], args[1]
variant = int(args[2]) if len(args) > 2 else 0
bpy.utils.register_class(trifix.MESH_OT_sen_trifix)
bpy.ops.wm.open_mainfile(filepath=src)
ob = bpy.data.objects["after"]
for o in list(bpy.data.objects):
    if o is not ob:
        bpy.data.objects.remove(o)
bpy.context.view_layer.objects.active = ob
ob.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
bm = bmesh.from_edit_mesh(ob.data)
for f in bm.faces:
    f.select = len(f.verts) == 3
bmesh.update_edit_mesh(ob.data)
print("tris before", sum(f.select for f in bm.faces))
r = bpy.ops.mesh.sen_trifix(variant=variant)
bm = bmesh.from_edit_mesh(ob.data)
tris, irr, bad = stats(bm)
mv, mf = symmetry(bm)
print(r, f"tris={tris} irregular={irr} bad={bad} symmetric_faces={mf:.4f}")
bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.wm.save_as_mainfile(filepath=out)
