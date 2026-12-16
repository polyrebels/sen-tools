# SPDX-FileCopyrightText: 2026 PolyRebels
# SPDX-License-Identifier: GPL-3.0-or-later
"""PoleMover: move single poles and cancel pole pairs with edge rotations."""

import bpy
import bmesh
from bpy.props import BoolProperty, IntProperty

from . import flowrelax, inspector, polemover_core as core, quadflow as qf

ICONS = {"move": 'VERTEXSEL', "pairs": 'AUTOMERGE_ON'}


# ---------------------------------------------------------------------------
# BMesh <-> core
# ---------------------------------------------------------------------------

def _usable(f):
    return len(f.verts) == 4 and not f.hide


def build_state(bm, centre_verts, rings):
    """Quads within `rings` face rings around the centre vertices as a core state."""
    bm.verts.index_update()
    region = set()
    front = {f for v in centre_verts for f in v.link_faces if _usable(f)}
    for _ in range(rings + 1):
        region |= front
        nxt = set()
        for f in front:
            for v in f.verts:
                for g in v.link_faces:
                    if g not in region and _usable(g):
                        nxt.add(g)
        front = nxt
        if not front:
            break
    faces = {}
    region_edges = set()
    locked = set()
    for i, f in enumerate(region):
        faces[i] = tuple(v.index for v in f.verts)
        for e in f.edges:
            region_edges.add(e)
    uv_layers = list(bm.loops.layers.uv.values())
    for e in region_edges:
        fs = e.link_faces
        if (e.seam or not e.smooth or len(fs) != 2
                or fs[0].material_index != fs[1].material_index
                or _uv_split(e, fs, uv_layers)):
            locked.add(frozenset(v.index for v in e.verts))
    verts = {v.index: v for f in region for v in f.verts}
    outer = frozenset(frozenset((e.verts[0].index, e.verts[1].index))
                      for v in verts.values() for e in v.link_edges
                      if e not in region_edges and e.other_vert(v).index in verts)
    fixed = {}
    for i, v in verts.items():
        outside = sum(1 for e in v.link_edges if e not in region_edges)
        if outside:
            fixed[i] = outside
    border = frozenset(i for i, v in verts.items() if v.is_boundary)
    state = core.QuadState.from_faces(faces, fixed, border, frozenset(locked), outer)
    pos = {i: tuple(v.co) for i, v in verts.items()}
    return state, pos, verts


def _uv_split(e, faces, uv_layers):
    """True when the two faces of e have different UVs along e (UV island border without seam)."""
    for uv in uv_layers:
        for v in e.verts:
            a = next(lp for lp in faces[0].loops if lp.vert is v)[uv].uv
            b = next(lp for lp in faces[1].loops if lp.vert is v)[uv].uv
            if (a - b).length > 1e-5:
                return True
    return False


def mirror_map(bm, verts):
    m = qf._Mirror(bm)
    if not m.ok:
        return None
    out = {}
    for i, v in verts.items():
        w = m.vert(v)
        if w is not None:
            out[i] = w.index
    return out


def apply_plan(bm, state, plan, verts):
    """Replay the plan's rotations on the BMesh. Returns the new faces."""
    st = state
    new_faces = []
    for a, b, ccw in plan.steps:
        r = st.rotate(a, b, ccw)
        if r is None:
            break
        nst, _removed, added = r
        e = bm.edges.get((verts[a], verts[b]))
        if e is None or len(e.link_faces) != 2:
            break
        f = bmesh.utils.face_join(list(e.link_faces))
        if f is None:
            break
        for fid in added:
            nf = bm.faces.new([verts[i] for i in nst.faces[fid]], f)
            nf.copy_from_face_interp(f)
            new_faces.append(nf)
        bm.faces.remove(f)
        st = nst
    return [f for f in new_faces if f.is_valid]


def _interior_poles(bm):
    """Poles as Inspect counts them."""
    return len(inspector.find(bm, "POLES3")) + len(inspector.find(bm, "POLES5"))


def _is_pole(v):
    return inspector._interior(v) and len(v.link_edges) != 4


# ---------------------------------------------------------------------------
# Operators
# ---------------------------------------------------------------------------

class _PoleOp:
    bl_options = {'REGISTER', 'UNDO'}

    variant: IntProperty(
        name="Variant",
        description="Which solution to use. 0 = best",
        default=0, min=0, max=200)
    max_steps: IntProperty(
        name="Max Steps",
        description="How many edge rotations a solution may use",
        default=12, min=1, max=60)
    use_border: BoolProperty(
        name="Use Mesh Border",
        description="Pole pairs may leave the mesh over its border",
        default=True)
    symmetry: BoolProperty(
        name="Symmetry X",
        description="Do the same on the mirrored side, when the mesh is symmetric",
        default=True)
    relax: BoolProperty(
        name="Relax",
        description="Even out the changed quads and their neighbours with Relax Faces",
        default=True)

    _variants = 0

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_MESH'

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        col = layout.column()
        col.prop(self, "variant")
        if type(self)._variants:
            col.label(text=f"{type(self)._variants} variants found")
        col.separator()
        col.prop(self, "max_steps")
        col.prop(self, "use_border")
        col.prop(self, "symmetry")
        col.prop(self, "relax")

    def _opts(self):
        return {"max_steps": self.max_steps, "use_border": self.use_border,
                "beam": 40, "max_solutions": 20}

    def _finish(self, bm, me, new_faces, mirrored):
        for seq in (bm.faces, bm.edges, bm.verts):
            for elem in seq:
                elem.select = False
        for f in new_faces:
            f.select_set(True)
        if self.relax and new_faces:
            region = set(new_faces)
            for f in new_faces:
                for v in f.verts:
                    region.update(g for g in v.link_faces if not g.hide)
            flowrelax.relax(bm, list(region), flowrelax.default_opts(iterations=5, symmetry=bool(mirrored)))
        bmesh.update_edit_mesh(me, loop_triangles=True, destructive=True)

    def _run(self, bm, centre, plan_fn):
        """Returns (new faces or None, steps, symmetry used: True/False, None if the mesh is not symmetric)."""
        centre = list(centre)
        mesh_sym = False
        if self.symmetry:
            # the mirrored side must be in the region too
            m = qf._Mirror(bm)
            mesh_sym = m.ok
            if m.ok:
                centre += [w for w in (m.vert(v) for v in centre) if w is not None]
        state, pos, verts = build_state(bm, centre, self.max_steps + 2)
        mirror = core._mirror_ok(state, mirror_map(bm, verts)) if mesh_sym else None
        used = (mirror is not None) if mesh_sym else None
        plans = plan_fn(state, pos, mirror)
        type(self)._variants = len(plans)
        if not plans:
            return None, 0, used
        plan = plans[min(self.variant, len(plans) - 1)]
        return apply_plan(bm, state, plan, verts), len(plan.steps), used

    def _sym_note(self, mirrored):
        """Note when the mesh is symmetric but its poles are not, so Symmetry X could not be used."""
        return " (Symmetry X off: poles are not mirrored)" if mirrored is False else ""


class MESH_OT_sen_polemove(_PoleOp, bpy.types.Operator):
    """Move the selected pole to the active vertex. One edge loop between them changes"""
    bl_idname = "mesh.sen_polemove"
    bl_label = "Move Pole"

    def execute(self, context):
        ob = context.edit_object
        if ob is None or ob.type != 'MESH':
            return {'CANCELLED'}
        me = ob.data
        bm = bmesh.from_edit_mesh(me)
        bm.verts.index_update()
        sel = [v for v in bm.verts if v.select and not v.hide]
        target = bm.select_history.active
        if (len(sel) != 2 or not isinstance(target, bmesh.types.BMVert) or target not in sel):
            self.report({'WARNING'}, "Move Pole: select a pole, then the target vertex")
            return {'CANCELLED'}
        pole = sel[0] if sel[1] is target else sel[1]
        if not _is_pole(pole) or target.is_boundary:
            self.report({'WARNING'}, "Move Pole: select a pole, then the target vertex")
            return {'CANCELLED'}
        pi, ti = pole.index, target.index
        new_faces, steps, mirrored = self._run(
            bm, [pole, target],
            lambda st, pos, mir: core.move_pole(st, pos, pi, ti, self._opts(), mir))
        if new_faces is None:
            self.report({'WARNING'}, "Move Pole: no solution found, try more steps")
            return {'CANCELLED'}
        self._finish(bm, me, new_faces, mirrored)
        shown = min(self.variant, max(type(self)._variants - 1, 0))
        self.report({'INFO'}, f"Move Pole: variant {shown} of {type(self)._variants}, {steps} edges rotated"
                                  + self._sym_note(mirrored))
        return {'FINISHED'}


class MESH_OT_sen_polepairs(_PoleOp, bpy.types.Operator):
    """Remove the selected poles: pairs of 3- and 5-edge poles cancel each other or leave over the border"""
    bl_idname = "mesh.sen_polepairs"
    bl_label = "Cancel Pole Pairs"

    def execute(self, context):
        ob = context.edit_object
        if ob is None or ob.type != 'MESH':
            return {'CANCELLED'}
        me = ob.data
        bm = bmesh.from_edit_mesh(me)
        bm.verts.index_update()
        sel = [v for v in bm.verts if v.select and not v.hide and _is_pole(v)]
        if not sel:
            self.report({'WARNING'}, "Cancel Pole Pairs: select one or more poles")
            return {'CANCELLED'}
        before = _interior_poles(bm)
        ids = [v.index for v in sel]
        new_faces, _steps, mirrored = self._run(
            bm, sel, lambda st, pos, mir: core.cancel_pairs(st, pos, ids, self._opts(), mir))
        if new_faces is None:
            self.report({'WARNING'}, "Cancel Pole Pairs: no solution found, try more steps")
            return {'CANCELLED'}
        self._finish(bm, me, new_faces, mirrored)
        after = _interior_poles(bm)
        self.report({'INFO'}, f"Cancel Pole Pairs: {before - after} poles removed, {after} left in the mesh"
                                  + self._sym_note(mirrored))
        return {'FINISHED'}


classes = (MESH_OT_sen_polemove, MESH_OT_sen_polepairs)
