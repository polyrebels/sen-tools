# SPDX-FileCopyrightText: 2026 PolyRebels
# SPDX-License-Identifier: GPL-3.0-or-later
"""MeshInspector: find triangles, n-gons, poles and mesh errors."""

import bpy
import bmesh
from bpy.props import EnumProperty

_AREA_EPS = 1e-10

# kind, label, group, select mode, icon
KINDS = (
    ("TRIS", "Triangles", "Faces", 'FACE', 'MESH_DATA'),
    ("NGONS", "N-gons", "Faces", 'FACE', 'MESH_DATA'),
    ("POLES3", "Poles (3 edges)", "Edges", 'VERT', 'VERTEXSEL'),
    ("POLES5", "Poles (5+ edges)", "Edges", 'VERT', 'VERTEXSEL'),
    ("OPEN", "Open Borders", "Edges", 'EDGE', 'EDGESEL'),
    ("NONMANIFOLD", "Non-manifold Edges", "Problems", 'EDGE', 'EDGESEL'),
    ("LOOSE", "Loose Geometry", "Problems", 'VERT', 'VERTEXSEL'),
    ("ZERO", "Zero-area Faces", "Problems", 'FACE', 'FACESEL'),
    ("FLIPPED", "Flipped Normals", "Problems", 'EDGE', 'EDGESEL'),
)
GROUPS = ("Faces", "Edges", "Problems")

_cache = {}


def _interior(v):
    return (not v.is_boundary) and v.is_manifold and len(v.link_faces) > 0


def find(bm, kind):
    """Elements of the given kind (verts, edges or faces), hidden ones skipped."""
    if kind == "TRIS":
        return [f for f in bm.faces if not f.hide and len(f.verts) == 3]
    if kind == "NGONS":
        return [f for f in bm.faces if not f.hide and len(f.verts) > 4]
    if kind == "POLES3":
        return [v for v in bm.verts if not v.hide and _interior(v) and len(v.link_edges) == 3]
    if kind == "POLES5":
        return [v for v in bm.verts if not v.hide and _interior(v) and len(v.link_edges) >= 5]
    if kind == "NONMANIFOLD":
        return [e for e in bm.edges if not e.hide and len(e.link_faces) > 2]
    if kind == "OPEN":
        return [e for e in bm.edges if not e.hide and len(e.link_faces) == 1]
    if kind == "LOOSE":
        return [v for v in bm.verts if not v.hide and not v.link_faces]
    if kind == "ZERO":
        return [f for f in bm.faces if not f.hide and f.calc_area() < _AREA_EPS]
    if kind == "FLIPPED":
        out = []
        for e in bm.edges:
            if e.hide or len(e.link_loops) != 2:
                continue
            l1, l2 = e.link_loops
            if l1.vert == l2.vert:
                out.append(e)
        return out
    return []


def _signature(bm):
    return (len(bm.verts), len(bm.edges), len(bm.faces))


def _mesh_signature(ob):
    if ob.mode == 'EDIT':
        bm = bmesh.from_edit_mesh(ob.data)
        return _signature(bm)
    me = ob.data
    return (len(me.vertices), len(me.edges), len(me.polygons))


def _get_bmesh(ob):
    if ob.mode == 'EDIT':
        return bmesh.from_edit_mesh(ob.data), False
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    return bm, True


def result_for(ob):
    """Cached counts of the object and whether the mesh changed since."""
    if ob is None:
        return None, False
    entry = _cache.get(ob.name_full)
    if entry is None:
        return None, False
    try:
        stale = _mesh_signature(ob) != entry["sig"]
    except (ReferenceError, AttributeError):
        stale = True
    return entry["counts"], stale


def _active_mesh(context):
    ob = context.active_object
    if ob is None or ob.type != 'MESH':
        return None
    return ob


class MESH_OT_sen_inspect(bpy.types.Operator):
    """Count triangles, n-gons, poles and mesh errors of the active object"""
    bl_idname = "mesh.sen_inspect"
    bl_label = "Analyze Mesh"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return _active_mesh(context) is not None

    def execute(self, context):
        ob = _active_mesh(context)
        bm, owned = _get_bmesh(ob)
        try:
            counts = {k[0]: len(find(bm, k[0])) for k in KINDS}
            _cache[ob.name_full] = {"counts": counts, "sig": _signature(bm)}
        finally:
            if owned:
                bm.free()
        problems = sum(counts[k[0]] for k in KINDS if k[2] == "Problems")
        self.report({'INFO'}, "Analyze Mesh: %d triangles, %d n-gons, %d problems"
                    % (counts["TRIS"], counts["NGONS"], problems))
        for area in context.screen.areas if context.screen else ():
            if area.type == 'VIEW_3D':
                area.tag_redraw()
        return {'FINISHED'}


class MESH_OT_sen_inspect_select(bpy.types.Operator):
    """Select these elements in Edit Mode"""
    bl_idname = "mesh.sen_inspect_select"
    bl_label = "Select Mesh Issues"
    bl_options = {'REGISTER', 'UNDO'}

    kind: EnumProperty(
        name="Kind",
        items=[(k[0], k[1], "") for k in KINDS],
        default="TRIS")

    @classmethod
    def poll(cls, context):
        return _active_mesh(context) is not None

    def execute(self, context):
        ob = _active_mesh(context)
        if ob.mode != 'EDIT':
            for other in context.selected_objects:
                if other is not ob:
                    other.select_set(False)
            ob.select_set(True)
            bpy.ops.object.mode_set(mode='EDIT')
        mode = next(k[3] for k in KINDS if k[0] == self.kind)
        context.tool_settings.mesh_select_mode = (mode == 'VERT', mode == 'EDGE', mode == 'FACE')
        bm = bmesh.from_edit_mesh(ob.data)
        bm.select_mode = {mode}
        for seq in (bm.faces, bm.edges, bm.verts):
            for elem in seq:
                elem.select = False
        found = find(bm, self.kind)
        for elem in found:
            elem.select_set(True)
        bm.select_flush_mode()
        bmesh.update_edit_mesh(ob.data, loop_triangles=False, destructive=False)
        entry = _cache.get(ob.name_full)
        if entry is not None and entry["sig"] == _signature(bm):
            entry["counts"][self.kind] = len(found)
        label = next(k[1] for k in KINDS if k[0] == self.kind)
        self.report({'INFO'}, "Analyze Mesh: %d %s selected" % (len(found), label))
        return {'FINISHED'}


def draw(layout, context):
    """Inspector rows for the sidebar."""
    ob = _active_mesh(context)
    col = layout.column(align=True)
    col.scale_y = 1.4
    col.operator(MESH_OT_sen_inspect.bl_idname, text="Analyze", icon='VIEWZOOM')
    if ob is None:
        layout.label(text="No active mesh", icon='INFO')
        return
    counts, stale = result_for(ob)
    if counts is None:
        return
    if stale:
        layout.label(text="Mesh changed, analyze again", icon='ERROR')
    for group in GROUPS:
        box = layout.box()
        box.label(text=group)
        bcol = box.column(align=True)
        for kind, label, grp, _mode, _icon in KINDS:
            if grp != group:
                continue
            n = counts[kind]
            row = bcol.row(align=True)
            if grp == "Problems":
                icon = 'CHECKMARK' if n == 0 else 'ERROR'
            else:
                icon = 'DOT'
            row.label(text=label, icon=icon)
            row.label(text=str(n))
            sub = row.row(align=True)
            sub.enabled = n > 0
            op = sub.operator(MESH_OT_sen_inspect_select.bl_idname, text="", icon='RESTRICT_SELECT_OFF')
            op.kind = kind
            if kind == "TRIS":
                fix = row.row(align=True)
                fix.enabled = n > 0 and context.mode == 'EDIT_MESH'
                fix.operator("mesh.sen_trifix", text="", icon='MOD_TRIANGULATE')
            elif kind in {"POLES3", "POLES5"}:
                fix = row.row(align=True)
                fix.enabled = n > 0 and context.mode == 'EDIT_MESH'
                fix.operator("mesh.sen_polepairs", text="", icon='AUTOMERGE_ON')


def clear_cache():
    _cache.clear()


classes = (MESH_OT_sen_inspect, MESH_OT_sen_inspect_select)
