# SPDX-FileCopyrightText: 2026 PolyRebels
# SPDX-License-Identifier: GPL-3.0-or-later
"""
SEN Tools hub: one shared "SEN Tools" sidebar tab for all SEN add-ons.

Every SEN add-on ships an identical copy of this file. The first add-on that
registers creates the tab (with a row of add-on tabs at the top) and the
"SEN Tools" submenu in the right-click menu; the last one to unregister removes
them. State is shared through a module in sys.modules, so it does not matter
which add-on's copy created the classes.

Usage in an add-on:
    from . import sen_hub
    sen_hub.register_tool("topokit", "TopoKit", icon='MESH_GRID', menu=draw_fn)
    ...
    class MY_PT_panel(bpy.types.Panel):
        bl_space_type = 'VIEW_3D'
        bl_region_type = 'UI'
        bl_category = sen_hub.CATEGORY
        @classmethod
        def poll(cls, context):
            return sen_hub.is_active(context, "topokit")
    ...
    sen_hub.unregister_tool("topokit")
"""

import sys
import types

import bpy
from bpy.props import StringProperty

HUB_VERSION = 1
CATEGORY = "SEN Tools"
_STATE_MODULE = "_sen_tools_hub_state"


def _state():
    st = sys.modules.get(_STATE_MODULE)
    if st is None:
        st = types.ModuleType(_STATE_MODULE)
        st.version = HUB_VERSION
        st.tools = {}          # id -> {"label", "icon", "order", "menu"}
        st.ui = None           # registered shared classes + menu hook
        sys.modules[_STATE_MODULE] = st
    return st


def _sorted_tools():
    tools = _state().tools
    return sorted(tools.items(), key=lambda kv: (kv[1]["order"], kv[1]["label"]))


def active_tool(context):
    tools = _state().tools
    if not tools:
        return ""
    wm = context.window_manager
    current = getattr(wm, "sen_tools_active", "")
    if current in tools:
        return current
    return _sorted_tools()[0][0]


def is_active(context, tool_id):
    return active_tool(context) == tool_id


# ---------------------------------------------------------------------------
# Shared UI
# ---------------------------------------------------------------------------

class SEN_OT_tools_switch(bpy.types.Operator):
    """Show this add-on in the SEN Tools tab"""
    bl_idname = "sen_tools.switch"
    bl_label = "Switch SEN Tool"
    bl_options = {'INTERNAL'}

    tool: StringProperty()

    def execute(self, context):
        context.window_manager.sen_tools_active = self.tool
        for area in context.screen.areas:
            if area.type == 'VIEW_3D':
                area.tag_redraw()
        return {'FINISHED'}


class SEN_PT_tools_hub(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = CATEGORY
    bl_label = "SEN Tools"
    bl_options = {'HIDE_HEADER'}
    bl_order = 0

    def draw(self, context):
        tools = _sorted_tools()
        if not tools:
            return
        active = active_tool(context)
        row = self.layout.row(align=True)
        row.scale_y = 1.3
        for tool_id, info in tools:
            op = row.operator(SEN_OT_tools_switch.bl_idname, text=info["label"],
                              icon=info["icon"], depress=(tool_id == active))
            op.tool = tool_id


class SEN_MT_tools_context(bpy.types.Menu):
    bl_idname = "SEN_MT_tools_context"
    bl_label = "SEN Tools"

    def draw(self, context):
        first = True
        for _tool_id, info in _sorted_tools():
            if info["menu"] is None:
                continue
            if not first:
                self.layout.separator()
            first = False
            info["menu"](self.layout, context)


def _context_menu_entry(self, context):
    self.layout.separator()
    self.layout.menu("SEN_MT_tools_context", icon='TOOL_SETTINGS')


_CLASSES = (SEN_OT_tools_switch, SEN_PT_tools_hub, SEN_MT_tools_context)
_CONTEXT_MENUS = ("VIEW3D_MT_edit_mesh_context_menu", "VIEW3D_MT_object_context_menu")


def _ensure_ui():
    st = _state()
    if st.ui is not None:
        return
    bpy.types.WindowManager.sen_tools_active = StringProperty(name="Active SEN Tool")
    for cls in _CLASSES:
        bpy.utils.register_class(cls)
    for name in _CONTEXT_MENUS:
        getattr(bpy.types, name).append(_context_menu_entry)
    st.ui = {"classes": _CLASSES, "menu_hook": _context_menu_entry}


def _teardown_ui():
    st = _state()
    if st.ui is None:
        return
    for name in _CONTEXT_MENUS:
        getattr(bpy.types, name).remove(st.ui["menu_hook"])
    for cls in reversed(st.ui["classes"]):
        bpy.utils.unregister_class(cls)
    del bpy.types.WindowManager.sen_tools_active
    st.ui = None


# ---------------------------------------------------------------------------
# API for SEN add-ons
# ---------------------------------------------------------------------------

def register_tool(tool_id, label, icon='TOOL_SETTINGS', order=100, menu=None):
    """menu: optional function(layout, context) drawn in the right-click
    "SEN Tools" submenu."""
    _ensure_ui()
    _state().tools[tool_id] = {"label": label, "icon": icon, "order": order, "menu": menu}


def unregister_tool(tool_id):
    st = _state()
    st.tools.pop(tool_id, None)
    if not st.tools:
        _teardown_ui()
