# SPDX-FileCopyrightText: 2026 PolyRebels
# SPDX-License-Identifier: GPL-3.0-or-later
"""FlowRelax: even out quads by sliding vertices along the surface."""

import math

import bpy
import bmesh
from bpy.props import BoolProperty, FloatProperty, IntProperty
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
from mathutils.interpolate import poly_3d_calc

_UV_EPS = 1e-6


class Reference:
    """Snapshot of the surface: shape, UVs and weights are read from it."""

    def __init__(self, bm):
        self.bm = bm.copy()
        self.bm.faces.ensure_lookup_table()
        self.bvh = BVHTree.FromBMesh(self.bm)

    def feature_points(self, opts):
        """KD tree of vertices on sharp, seam and material edges of the reference."""
        self.bm.normal_update()
        pts = [v.co.copy() for v in _feature_verts(self.bm, opts)]
        kd = KDTree(len(pts))
        for i, co in enumerate(pts):
            kd.insert(co, i)
        kd.balance()
        return kd, len(pts)

    def free(self):
        self.bm.free()
        self.bm = None
        self.bvh = None


def _uv_split(v, uv_layers):
    for layer in uv_layers:
        first = None
        for loop in v.link_loops:
            uv = loop[layer].uv
            if first is None:
                first = uv.copy()
            elif (uv - first).length_squared > _UV_EPS * _UV_EPS:
                return True
    return False


def _feature_verts(bm, opts):
    crease = opts["keep_angle"]
    fixed = set()
    for e in bm.edges:
        lf = e.link_faces
        if len(lf) != 2:
            fixed.update(e.verts)
            continue
        f1, f2 = lf[0], lf[1]
        if f1.material_index != f2.material_index:
            fixed.update(e.verts)
        elif opts["keep_seams"] and e.seam:
            fixed.update(e.verts)
        elif not e.smooth:
            fixed.update(e.verts)
        elif crease < math.pi and f1.normal.length_squared > 0 and f2.normal.length_squared > 0 \
                and f1.normal.angle(f2.normal, 0.0) > crease:
            fixed.update(e.verts)
    return fixed


def _movable(bm, faces, opts, ref):
    """Vertices that may move: fully inside the region and away from features."""
    region = set(faces)
    uv_layers = list(bm.loops.layers.uv) if opts["keep_attributes"] else []
    kd, count = ref.feature_points(opts)
    out = []
    seen = set()
    for f in region:
        for v in f.verts:
            if v in seen:
                continue
            seen.add(v)
            if v.hide or v.is_boundary or not v.is_manifold:
                continue
            if count and kd.find(v.co)[2] < 1e-7:
                continue
            if not v.link_faces or not all(g in region for g in v.link_faces):
                continue
            if uv_layers and _uv_split(v, uv_layers):
                continue
            out.append(v)
    return out


def _transfer(ref, verts, bm):
    """Read UVs and weights at the new positions from the reference surface."""
    uv_pairs = []
    for layer in bm.loops.layers.uv:
        src = ref.bm.loops.layers.uv.get(layer.name)
        if src is not None:
            uv_pairs.append((layer, src))
    dst_deform = bm.verts.layers.deform.active
    src_deform = ref.bm.verts.layers.deform.active
    for v in verts:
        loc, _n, idx, _d = ref.bvh.find_nearest(v.co)
        if idx is None:
            continue
        face = ref.bm.faces[idx]
        weights = poly_3d_calc([u.co for u in face.verts], loc)
        for dst, src in uv_pairs:
            uv = face.loops[0][src].uv * 0.0
            for w, loop in zip(weights, face.loops):
                uv += loop[src].uv * w
            for loop in v.link_loops:
                loop[dst].uv = uv
        if dst_deform is not None and src_deform is not None:
            mix = {}
            for w, u in zip(weights, face.verts):
                if w <= 0.0:
                    continue
                for group, value in u[src_deform].items():
                    mix[group] = mix.get(group, 0.0) + w * value
            dv = v[dst_deform]
            dv.clear()
            for group, value in mix.items():
                if value > 1e-6:
                    dv[group] = value


def relax(bm, faces, opts, ref=None):
    """Relax the vertices of the faces. Returns the number of moved vertices."""
    bm.normal_update()
    own_ref = ref is None
    if own_ref:
        ref = Reference(bm)
    try:
        verts = _movable(bm, faces, opts, ref)
        if not verts:
            return 0
        mirror_pairs = center = ()
        if opts.get("symmetry", True):
            from .quadflow import _Mirror
            mirror = _Mirror(bm)
            if mirror.ok:
                movable = set(verts)
                verts = [v for v in verts if mirror.vert(v) is None or mirror.vert(v) in movable]
                mirror_pairs = []
                center = []
                for v in verts:
                    m = mirror.vert(v)
                    if m is None:
                        continue
                    if m is v:
                        center.append(v)
                    elif v.co.x > 0.0:
                        mirror_pairs.append((v, m))
        step = opts["strength"]
        for _it in range(opts["iterations"]):
            targets = []
            for v in verts:
                c = v.co * 0.0
                wsum = 0.0
                for f in v.link_faces:
                    a = f.calc_area()
                    c += f.calc_center_median() * a
                    wsum += a
                if wsum <= 0.0:
                    targets.append(None)
                    continue
                d = c / wsum - v.co
                n = v.normal
                d -= n * d.dot(n)
                targets.append(v.co + d * step)
            for v, p in zip(verts, targets):
                if p is None:
                    continue
                loc, _n, _i, _d = ref.bvh.find_nearest(p)
                v.co = p if loc is None else loc
            for v in center:
                v.co.x = 0.0
            for v, m in mirror_pairs:
                m.co = v.co
                m.co.x = -v.co.x
            bm.normal_update()
        if opts["keep_attributes"]:
            _transfer(ref, verts, bm)
    finally:
        if own_ref:
            ref.free()
    return len(verts)


def default_opts(**kw):
    opts = {
        "iterations": 10,
        "strength": 0.5,
        "keep_angle": math.radians(40.0),
        "keep_seams": True,
        "keep_attributes": True,
        "symmetry": True,
    }
    opts.update(kw)
    return opts


class MESH_OT_sen_flowrelax(bpy.types.Operator):
    """Even out the faces by sliding vertices along the surface. The shape stays the same"""
    bl_idname = "mesh.sen_flowrelax"
    bl_label = "FlowRelax: Relax Faces"
    bl_options = {'REGISTER', 'UNDO'}

    iterations: IntProperty(
        name="Iterations",
        description="How often the vertices are moved",
        default=10, min=1, max=200)
    strength: FloatProperty(
        name="Strength",
        description="How far a vertex moves per iteration",
        default=0.5, min=0.05, max=1.0)
    keep_angle: FloatProperty(
        name="Keep Edges Above", subtype='ANGLE',
        description="Vertices on edges sharper than this angle stay in place",
        default=math.radians(40.0), min=math.radians(1.0), max=math.pi)
    keep_seams: BoolProperty(
        name="Keep Seams",
        description="Vertices on edges marked as seam stay in place",
        default=True)
    symmetry: BoolProperty(
        name="Symmetry X",
        description="Keep the result mirror-symmetric across the local X axis, when the mesh is symmetric",
        default=True)
    keep_attributes: BoolProperty(
        name="Keep UVs and Weights",
        description="Move UVs and vertex weights with the vertices so textures and rigs stay in place",
        default=True)

    @classmethod
    def poll(cls, context):
        if context.mode == 'EDIT_MESH':
            return True
        return any(o.type == 'MESH' for o in context.selected_objects)

    def execute(self, context):
        opts = default_opts(
            iterations=self.iterations, strength=self.strength, keep_angle=self.keep_angle,
            keep_seams=self.keep_seams, keep_attributes=self.keep_attributes, symmetry=self.symmetry)
        total = 0
        if context.mode == 'EDIT_MESH':
            for ob in context.objects_in_mode_unique_data:
                if ob.type != 'MESH':
                    continue
                bm = bmesh.from_edit_mesh(ob.data)
                total += relax(bm, [f for f in bm.faces if f.select], opts)
                bmesh.update_edit_mesh(ob.data, loop_triangles=True, destructive=False)
        else:
            done = set()
            for ob in context.selected_objects:
                if ob.type != 'MESH' or ob.data in done:
                    continue
                done.add(ob.data)
                bm = bmesh.new()
                bm.from_mesh(ob.data)
                total += relax(bm, list(bm.faces), opts)
                bm.to_mesh(ob.data)
                bm.free()
                ob.data.update()
        self.report({'INFO'}, f"FlowRelax: {total} vertices relaxed")
        return {'FINISHED'}


classes = (MESH_OT_sen_flowrelax,)
