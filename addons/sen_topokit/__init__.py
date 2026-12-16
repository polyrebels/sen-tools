# SPDX-FileCopyrightText: 2026 PolyRebels
# SPDX-License-Identifier: GPL-3.0-or-later
"""SEN QuadFlow: topology tools for Blender by PolyRebels."""

bl_info = {
    "name": "SEN QuadFlow",
    "author": "PolyRebels",
    "version": (0, 6, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar > SEN Tools > QuadFlow",
    "description": "Topology tools: tris and n-gons to quads, fix triangles, move poles, relax faces, mesh checks",
    "category": "Mesh",
    "doc_url": "https://github.com/polyrebels/sen-tools/tree/main/addons/sen_topokit",
    "tracker_url": "https://github.com/polyrebels/sen-tools/issues",
}

import bpy

from . import sen_hub
from .modules import flowrelax, inspector, ngonfix, polemover, quadflow, trifix

TOOL_ID = "topokit"

_MODULES = (flowrelax, quadflow, ngonfix, trifix, polemover, inspector)


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

class _TopoKitPanel:
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = sen_hub.CATEGORY

    @classmethod
    def poll(cls, context):
        return (sen_hub.is_active(context, TOOL_ID)
                and context.mode in {'EDIT_MESH', 'OBJECT'})


class SEN_TOPOKIT_PT_convert(_TopoKitPanel, bpy.types.Panel):
    bl_label = "Convert"
    bl_order = 10

    def draw(self, context):
        col = self.layout.column(align=True)
        col.scale_y = 1.4
        col.operator(quadflow.MESH_OT_sen_quadflow.bl_idname, text="Tris to Quads", icon='MOD_REMESH')
        col.operator(ngonfix.MESH_OT_sen_ngonfix.bl_idname, text="N-gons to Quads", icon='MESH_GRID')
        if context.mode == 'EDIT_MESH':
            col.operator(trifix.MESH_OT_sen_trifix.bl_idname, text="Fix Triangles", icon='MOD_TRIANGULATE')
            col.operator(polemover.MESH_OT_sen_polemove.bl_idname, text="Move Pole",
                         icon=polemover.ICONS["move"])
            col.operator(polemover.MESH_OT_sen_polepairs.bl_idname, text="Cancel Pole Pairs",
                         icon=polemover.ICONS["pairs"])
        col.separator()
        col.operator(flowrelax.MESH_OT_sen_flowrelax.bl_idname, text="Relax Faces", icon='MOD_SMOOTH')
        if context.mode == 'OBJECT':
            self.layout.label(text="Converts all selected meshes", icon='INFO')


class SEN_TOPOKIT_PT_inspect(_TopoKitPanel, bpy.types.Panel):
    bl_label = "Inspect"
    bl_order = 20

    def draw(self, context):
        inspector.draw(self.layout, context)


# ---------------------------------------------------------------------------
# Menus and shortcuts
# ---------------------------------------------------------------------------

def _context_menu(layout, context):
    layout.label(text="QuadFlow")
    layout.operator(quadflow.MESH_OT_sen_quadflow.bl_idname, text="Tris to Quads", icon='MOD_REMESH')
    layout.operator(ngonfix.MESH_OT_sen_ngonfix.bl_idname, text="N-gons to Quads", icon='MESH_GRID')
    if context.mode == 'EDIT_MESH':
        layout.operator(trifix.MESH_OT_sen_trifix.bl_idname, text="Fix Triangles", icon='MOD_TRIANGULATE')
        layout.operator(polemover.MESH_OT_sen_polemove.bl_idname, text="Move Pole", icon=polemover.ICONS["move"])
        layout.operator(polemover.MESH_OT_sen_polepairs.bl_idname, text="Cancel Pole Pairs",
                        icon=polemover.ICONS["pairs"])
    layout.operator(flowrelax.MESH_OT_sen_flowrelax.bl_idname, text="Relax Faces", icon='MOD_SMOOTH')
    layout.operator(inspector.MESH_OT_sen_inspect.bl_idname, text="Analyze Mesh", icon='VIEWZOOM')


def _face_menu(self, context):
    self.layout.operator(quadflow.MESH_OT_sen_quadflow.bl_idname, icon='MOD_REMESH')
    self.layout.operator(ngonfix.MESH_OT_sen_ngonfix.bl_idname, icon='MESH_GRID')
    if context.mode == 'EDIT_MESH':
        self.layout.operator(trifix.MESH_OT_sen_trifix.bl_idname, icon='MOD_TRIANGULATE')
        self.layout.operator(polemover.MESH_OT_sen_polemove.bl_idname, icon=polemover.ICONS["move"])
        self.layout.operator(polemover.MESH_OT_sen_polepairs.bl_idname, icon=polemover.ICONS["pairs"])
    self.layout.operator(flowrelax.MESH_OT_sen_flowrelax.bl_idname, icon='MOD_SMOOTH')


_classes = (SEN_TOPOKIT_PT_convert, SEN_TOPOKIT_PT_inspect)
_keymaps = []


def register():
    for module in _MODULES:
        for cls in module.classes:
            bpy.utils.register_class(cls)
    for cls in _classes:
        bpy.utils.register_class(cls)
    sen_hub.register_tool(TOOL_ID, "QuadFlow", icon='MESH_GRID', order=10, menu=_context_menu)
    bpy.types.VIEW3D_MT_edit_mesh_faces.append(_face_menu)
    bpy.types.VIEW3D_MT_object.append(_face_menu)
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:
        km = kc.keymaps.new(name="Mesh", space_type='EMPTY')
        kmi = km.keymap_items.new(quadflow.MESH_OT_sen_quadflow.bl_idname, 'J', 'PRESS', alt=True, shift=True)
        _keymaps.append((km, kmi))


def unregister():
    for km, kmi in _keymaps:
        km.keymap_items.remove(kmi)
    _keymaps.clear()
    bpy.types.VIEW3D_MT_object.remove(_face_menu)
    bpy.types.VIEW3D_MT_edit_mesh_faces.remove(_face_menu)
    sen_hub.unregister_tool(TOOL_ID)
    inspector.clear_cache()
    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)
    for module in reversed(_MODULES):
        for cls in reversed(module.classes):
            bpy.utils.unregister_class(cls)
