"""Install the built extension from ./repo into a fresh Blender and run
every operator once. Run through tests/run.py (isolated user dir)."""
import sys

import bpy

from common import ROOT

prefs = bpy.context.preferences
prefs.system.use_online_access = True
prefs.extensions.repos.new(name="SEN Tools", module="sen_tools",
                           remote_url=(ROOT / "repo" / "index.json").as_uri())
i = len(prefs.extensions.repos) - 1
bpy.ops.extensions.repo_sync(repo_index=i)
bpy.ops.extensions.package_install(repo_index=i, pkg_id="sen_topokit")

T = bpy.types
ctx = bpy.context
fail = []


def check(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        fail.append(name)


for op in ("sen_quadflow", "sen_ngonfix", "sen_trifix", "sen_flowrelax", "sen_inspect",
           "sen_polemove", "sen_polepairs"):
    check("operator " + op, hasattr(T, "MESH_OT_" + op))

bpy.ops.mesh.primitive_monkey_add()
ob = ctx.active_object
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
check("quadflow", bpy.ops.mesh.sen_quadflow() == {"FINISHED"})
bpy.ops.mesh.sen_inspect()
insp = sys.modules["bl_ext.sen_tools.sen_topokit.modules.inspector"]
before = insp.result_for(ob)[0]["TRIS"]
bpy.ops.mesh.sen_inspect_select(kind="TRIS")
bpy.ops.mesh.sen_trifix()
bpy.ops.mesh.sen_inspect()
res = insp.result_for(ob)[0]
print("tris", before, "->", res["TRIS"], "flipped", res["FLIPPED"], "nonmanifold", res["NONMANIFOLD"])
check("trifix removes triangles", res["TRIS"] < before or before == 0)
check("no flipped faces", res["FLIPPED"] == 0)
bpy.ops.mesh.select_all(action="SELECT")
poles_before = res["POLES3"] + res["POLES5"]
r = bpy.ops.mesh.sen_polepairs()
bpy.ops.mesh.sen_inspect()
res = insp.result_for(ob)[0]
print("poles", poles_before, "->", res["POLES3"] + res["POLES5"], "flipped", res["FLIPPED"])
check("cancel pole pairs", r in ({"FINISHED"}, {"CANCELLED"}) and res["FLIPPED"] == 0
      and res["POLES3"] + res["POLES5"] <= poles_before)
bpy.ops.mesh.select_all(action="SELECT")
check("flowrelax", bpy.ops.mesh.sen_flowrelax() == {"FINISHED"})

bpy.ops.mesh.primitive_circle_add(vertices=24, fill_type="NGON")
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
check("ngonfix", bpy.ops.mesh.sen_ngonfix() == {"FINISHED"})


class Layout:
    def __getattr__(self, n):
        return lambda *a, **k: Layout()

    def __setattr__(self, n, v):
        pass


insp.draw(Layout(), ctx)
sys.modules["bl_ext.sen_tools.sen_topokit"]._context_menu(Layout(), ctx)
check("draw", True)
bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.preferences.addon_disable(module="bl_ext.sen_tools.sen_topokit")
check("unregister", not hasattr(T, "MESH_OT_sen_trifix"))
print("RESULT", "FAIL" if fail else "OK")
sys.exit(1 if fail else 0)
