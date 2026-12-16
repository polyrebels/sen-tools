"""QuadFlow on synthetic meshes, compared with Blender's Tris to Quads.
Usage: python tests/bench_quadflow.py ["[('name', {opts}), ...]"]"""
import math
import random
import sys

import bpy  # noqa: F401
import bmesh
from mathutils import Vector

from common import quadflow_defaults, stats
from sen_topokit.modules import quadflow as Q


def make(kind):
    bm = bmesh.new()
    if kind == "shear_grid":
        bmesh.ops.create_grid(bm, x_segments=60, y_segments=30, size=1)
        for v in bm.verts:
            x, y = v.co.x, v.co.y
            s = 1.6 * math.exp(-(x * x + y * y) * 3)
            v.co.x = x + s * y + 0.4 * y
            v.co.z = 0.25 * math.sin(x * 3) * math.cos(y * 2)
    elif kind == "blade":
        bmesh.ops.create_cube(bm, size=1)
        for _ in range(3):
            bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True, smooth=0.6)
        for v in bm.verts:
            x, y, z = v.co
            v.co = Vector((x * 4, y * 0.6 + 0.5 * x * x, z * 0.25 + 0.3 * y * x))
    elif kind == "suzanne_sub":
        bmesh.ops.create_monkey(bm)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True, smooth=1.0)
        for v in bm.verts:
            v.co.x += 0.6 * v.co.z
    elif kind == "knee":
        random.seed(1)
        zs, z = [], -3.0
        while z < 3.01:
            zs.append(z)
            z += 0.17 if abs(z) < 1.0 else 0.34
        rings = []
        for z in zs:
            n = 24 if abs(z) < 1.0 else 16
            r = 0.6 + 0.12 * math.exp(-z * z * 2)
            rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / n + 0.01),
                                        r * math.sin(2 * math.pi * i / n + 0.01), z)) for i in range(n)])
        for A, B in zip(rings, rings[1:]):
            if len(A) == len(B):
                n = len(A)
                for i in range(n):
                    a, b, c, d = A[i], A[(i + 1) % n], B[(i + 1) % n], B[i]
                    if random.random() < 0.5:
                        bm.faces.new((a, b, c)); bm.faces.new((a, c, d))
                    else:
                        bm.faces.new((a, b, d)); bm.faces.new((b, c, d))
            else:
                na, nb = len(A), len(B)
                i = j = 0
                while i < na or j < nb:
                    if j >= nb or (i < na and (i + 1) / na < (j + 1) / nb):
                        bm.faces.new((A[i % na], A[(i + 1) % na], B[j % nb])); i += 1
                    else:
                        bm.faces.new((A[i % na], B[(j + 1) % nb], B[j % nb])); j += 1
        bm.normal_update()
        return bm
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    return bm


def main():
    arg = sys.argv[-1]
    variants = eval(arg) if arg.startswith("[") else [("default", {})]
    for kind in ("shear_grid", "blade", "suzanne_sub", "knee"):
        for name, kw in variants:
            bm = make(kind)
            v0 = len(bm.verts)
            Q.tris_to_quads_bmesh(bm, bm.faces[:], quadflow_defaults(**kw))
            t, irr, bad = stats(bm)
            print(f"{kind:12} {name:12} tris={t:4} irregular={irr:5} bad={bad:4} added_verts={len(bm.verts) - v0}")
            bm.free()
        bm = make(kind)
        bmesh.ops.join_triangles(bm, faces=bm.faces[:], angle_face_threshold=math.radians(40),
                                 angle_shape_threshold=math.radians(40))
        t, irr, bad = stats(bm)
        print(f"{kind:12} {'blender':12} tris={t:4} irregular={irr:5} bad={bad:4}")
        bm.free()


main()
