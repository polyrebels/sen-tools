"""Cycles render of one object with wireframe; remaining triangles of the
object "after" are red.
Usage: python tests/render_compare.py in.blend object front|back cx cy ortho_scale out.png"""
import math
import sys

import bpy

blend, name, view, cx, cy, scale, out = sys.argv[-7:]
bpy.ops.wm.open_mainfile(filepath=blend)
sc = bpy.context.scene
for o in list(sc.objects):
    if o.name != name:
        bpy.data.objects.remove(o)
ob = sc.objects[name]
me = ob.data
me.materials.clear()
wf = ob.modifiers.new("w", "WIREFRAME")
wf.thickness = 0.0012
wf.use_replace = False
wf.use_even_offset = False
wf.material_offset = 1
for c in ((0.75, 0.75, 0.75, 1), (0.01, 0.01, 0.01, 1), (0.8, 0.1, 0.1, 1)):
    m = bpy.data.materials.new("m")
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = c
    me.materials.append(m)
for p in me.polygons:
    p.use_smooth = True
    p.material_index = 2 if (len(p.vertices) == 3 and name == "after") else 0
sc.render.engine = "CYCLES"
sc.cycles.samples = 6
sc.render.resolution_x = sc.render.resolution_y = 1000
w = bpy.data.worlds.new("w")
w.color = (0.25, 0.25, 0.25)
sc.world = w
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = "ORTHO"
cam.data.ortho_scale = float(scale)
cx, cy = float(cx), float(cy)
if view == "front":
    cam.location, cam.rotation_euler = (cx, -3, cy), (math.pi / 2, 0, 0)
else:
    cam.location, cam.rotation_euler = (cx, 3, cy), (math.pi / 2, 0, math.pi)
sun = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN"))
sun.data.energy = 3
sun.rotation_euler = cam.rotation_euler
sc.collection.objects.link(sun)
sc.render.filepath = out
bpy.ops.render.render(write_still=True)
