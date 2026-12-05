# SPDX-License-Identifier: GPL-2.0-or-later

bl_info = {
    "name": "QuickWorkflow",
    "author": "d3bugProject",
    "version": (1, 0, 0),
    "blender": (5, 1, 0),
    "location": "3D Viewport (Space+I/R/E, Alt+1/2/3, F1/F2/F3)",
    "description": (
        "Fast Object Mode & Viewport workflow shortcuts: Isolate (Space+I), "
        "Dimension & Location popup (Space+R), Toggle Extras (Space+E), "
        "Shading modes (Alt+1/2/3), and Modeling/UV/Photorealistic Compositing setups (F1/F2/F3)."
    ),
    "category": "3D View",
}

import bpy
from bpy.props import EnumProperty
from bpy.types import Operator

_PROP_ISO_PREV_HIDE = "_qw_iso_prev_hide"
_COMP_GROUP_NAME = "QW_Photoreal_Compositing"

_addon_keymaps = []


def _get_view3d_space(context):
    space = getattr(context, "space_data", None)
    if space is not None and space.type == 'VIEW_3D':
        return space
    area = getattr(context, "area", None)
    if area is not None and area.type == 'VIEW_3D':
        return area.spaces.active
    for area in context.screen.areas:
        if area.type == 'VIEW_3D':
            return area.spaces.active
    return None


def _switch_workspace(context, candidate_names):
    for name in candidate_names:
        ws = bpy.data.workspaces.get(name)
        if ws is not None:
            context.window.workspace = ws
            return ws
    return None


def _iter_screen_view3d_spaces(screen):
    if screen is None:
        return
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            for space in area.spaces:
                if space.type == 'VIEW_3D':
                    yield space


class OBJECT_OT_qw_isolate_toggle(Operator):
    """Isolate selected objects by hiding all others, or restore previous visibility"""
    bl_idname = "object.qw_isolate_toggle"
    bl_label = "Quick Isolate Toggle"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        if context.scene is None:
            return False
        if any(_PROP_ISO_PREV_HIDE in obj for obj in context.scene.objects):
            return True
        return len(getattr(context, "selected_objects", ())) > 0

    def execute(self, context):
        view_objs = context.view_layer.objects
        is_isolated = any(_PROP_ISO_PREV_HIDE in obj for obj in context.scene.objects)

        if is_isolated:
            restored = 0
            for obj in context.scene.objects:
                if _PROP_ISO_PREV_HIDE in obj:
                    if obj.name in view_objs:
                        obj.hide_set(bool(obj[_PROP_ISO_PREV_HIDE]))
                    del obj[_PROP_ISO_PREV_HIDE]
                    restored += 1
            self.report({'INFO'}, f"Isolation OFF ({restored} object(s) restored)")
            return {'FINISHED'}

        selected = set(context.selected_objects)
        hidden_count = 0
        for obj in view_objs:
            obj[_PROP_ISO_PREV_HIDE] = bool(obj.hide_get())
            if obj in selected:
                obj.hide_set(False)
            else:
                obj.hide_set(True)
                hidden_count += 1

        self.report({'INFO'}, f"Isolated {len(selected)} object(s) ({hidden_count} hidden)")
        return {'FINISHED'}


class OBJECT_OT_qw_transform_popup(Operator):
    """Display a floating popup to edit Location, Dimensions, and Scale of the active object"""
    bl_idname = "object.qw_transform_popup"
    bl_label = "Dimensions & Location"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return getattr(context, "active_object", None) is not None

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=320)

    def draw(self, context):
        layout = self.layout
        obj = context.active_object
        if obj is None:
            layout.label(text="No active object", icon='ERROR')
            return

        layout.label(text=f"Object: {obj.name}", icon='OBJECT_DATA')

        box_loc = layout.box()
        box_loc.label(text="Location (Emplacement)", icon='ORIENTATION_GLOBAL')
        box_loc.column(align=True).prop(obj, "location", text="")

        box_dim = layout.box()
        box_dim.label(text="Dimensions", icon='FULLSCREEN_ENTER')
        box_dim.column(align=True).prop(obj, "dimensions", text="")

        box_scale = layout.box()
        box_scale.label(text="Scale (Échelle)", icon='EMPTY_SINGLE_ARROW')
        box_scale.column(align=True).prop(obj, "scale", text="")

    def execute(self, context):
        return {'FINISHED'}


class VIEW3D_OT_qw_toggle_extras(Operator):
    """Toggle Viewport Overlays Extras (lights, cameras, empties gizmos)"""
    bl_idname = "view3d.qw_toggle_extras"
    bl_label = "Toggle Viewport Extras"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return _get_view3d_space(context) is not None

    def execute(self, context):
        space = _get_view3d_space(context)
        space.overlay.show_extras = not space.overlay.show_extras
        state = "ON" if space.overlay.show_extras else "OFF"
        self.report({'INFO'}, f"Viewport Extras: {state}")
        return {'FINISHED'}


class VIEW3D_OT_qw_set_shading(Operator):
    """Switch 3D Viewport shading mode"""
    bl_idname = "view3d.qw_set_shading"
    bl_label = "Set Viewport Shading"
    bl_options = {'REGISTER'}

    mode: EnumProperty(
        name="Mode",
        items=(
            ('RENDERED', "Rendered", "Switch to Rendered mode"),
            ('SOLID_TEX', "Solid + Textures", "Switch to Solid mode with Textures"),
            ('WIREFRAME', "Wireframe", "Switch to Wireframe mode"),
        ),
        default='SOLID_TEX',
    )

    @classmethod
    def poll(cls, context):
        return _get_view3d_space(context) is not None

    def execute(self, context):
        space = _get_view3d_space(context)
        shading = space.shading

        if self.mode == 'RENDERED':
            shading.type = 'RENDERED'
            label = "Rendered"
        elif self.mode == 'SOLID_TEX':
            shading.type = 'SOLID'
            shading.color_type = 'TEXTURE'
            label = "Solid + Textures"
        else:
            shading.type = 'WIREFRAME'
            label = "Wireframe"

        self.report({'INFO'}, f"Shading: {label}")
        return {'FINISHED'}


class VIEW3D_OT_qw_setup_modeling(Operator):
    """Switch to Modeling workspace and configure clean modeling viewport settings"""
    bl_idname = "view3d.qw_setup_modeling"
    bl_label = "Setup Modeling"
    bl_options = {'REGISTER'}

    def execute(self, context):
        ws = _switch_workspace(context, ("Modeling", "Layout"))
        for space in _iter_screen_view3d_spaces(context.screen):
            space.shading.type = 'SOLID'
            space.shading.show_cavity = True
            space.shading.cavity_type = 'BOTH'

        ws_name = ws.name if ws else "Current"
        self.report({'INFO'}, f"Setup Modeling ready ({ws_name})")
        return {'FINISHED'}


class VIEW3D_OT_qw_setup_uv(Operator):
    """Switch to UV Editing workspace and enable Solid + Texture display"""
    bl_idname = "view3d.qw_setup_uv"
    bl_label = "Setup UV Editing"
    bl_options = {'REGISTER'}

    def execute(self, context):
        ws = _switch_workspace(context, ("UV Editing",))
        for space in _iter_screen_view3d_spaces(context.screen):
            space.shading.type = 'SOLID'
            space.shading.color_type = 'TEXTURE'

        ws_name = ws.name if ws else "Current"
        self.report({'INFO'}, f"Setup UV ready ({ws_name})")
        return {'FINISHED'}


def _configure_color_management(scene):
    vs = scene.view_settings
    vs.view_transform = 'AgX'
    vs.exposure = 0.0
    vs.gamma = 1.0

    # Apply Medium High Contrast look if available in the active OCIO config
    look_items = {
        item.identifier
        for item in vs.bl_rna.properties['look'].enum_items
    }
    for candidate in ("AgX - Medium High Contrast", "Medium High Contrast", "AgX - Punchy"):
        if candidate in look_items:
            vs.look = candidate
            break


def _build_photoreal_compositing_tree(scene):
    # Enable denoising passes on active view layer for faster, cleaner Denoise node
    vl = bpy.context.view_layer
    if hasattr(vl, "use_pass_normal"):
        vl.use_pass_normal = True
    if hasattr(vl, "use_pass_diffuse_color"):
        vl.use_pass_diffuse_color = True

    ng = bpy.data.node_groups.get(_COMP_GROUP_NAME)
    if ng is not None:
        ng.nodes.clear()
    else:
        ng = bpy.data.node_groups.new(_COMP_GROUP_NAME, 'CompositorNodeTree')

    has_output_socket = any(
        item.item_type == 'SOCKET' and item.in_out == 'OUTPUT' and item.name == 'Image'
        for item in ng.interface.items_tree
    )
    if not has_output_socket:
        ng.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')

    nodes = ng.nodes
    links = ng.links

    n_rl = nodes.new('CompositorNodeRLayers')
    n_rl.location = (-600, 0)

    n_denoise = nodes.new('CompositorNodeDenoise')
    n_denoise.location = (-340, 0)
    n_denoise.inputs['HDR'].default_value = True
    n_denoise.inputs['Prefilter'].default_value = 'Accurate'
    n_denoise.inputs['Quality'].default_value = 'Follow Scene'

    n_glare = nodes.new('CompositorNodeGlare')
    n_glare.location = (-80, 0)
    n_glare.inputs['Type'].default_value = 'Fog Glow'
    n_glare.inputs['Quality'].default_value = 'High'
    n_glare.inputs['Threshold'].default_value = 1.2
    n_glare.inputs['Strength'].default_value = 0.25
    n_glare.inputs['Size'].default_value = 0.7

    n_lens = nodes.new('CompositorNodeLensdist')
    n_lens.location = (180, 0)
    n_lens.inputs['Type'].default_value = 'Radial'
    n_lens.inputs['Distortion'].default_value = -0.008
    n_lens.inputs['Dispersion'].default_value = 0.004
    n_lens.inputs['Fit'].default_value = True

    n_cb = nodes.new('CompositorNodeColorBalance')
    n_cb.location = (440, 0)
    n_cb.inputs['Factor'].default_value = 0.35
    n_cb.inputs['Type'].default_value = 'Lift/Gamma/Gain'
    # Subtle cool shadows / warm highlights for clean photographic separation
    n_cb.inputs[4].default_value = (0.985, 0.992, 1.01, 1.0)  # Lift
    n_cb.inputs[6].default_value = (1.0, 1.0, 1.0, 1.0)       # Gamma
    n_cb.inputs[8].default_value = (1.015, 1.005, 0.985, 1.0) # Gain

    n_out = nodes.new('NodeGroupOutput')
    n_out.location = (720, 0)

    n_viewer = nodes.new('CompositorNodeViewer')
    n_viewer.location = (720, -220)

    # Link main chain
    links.new(n_rl.outputs['Image'], n_denoise.inputs['Image'])
    if 'Denoising Normal' in n_rl.outputs:
        links.new(n_rl.outputs['Denoising Normal'], n_denoise.inputs['Normal'])
    if 'Denoising Albedo' in n_rl.outputs:
        links.new(n_rl.outputs['Denoising Albedo'], n_denoise.inputs['Albedo'])

    links.new(n_denoise.outputs['Image'], n_glare.inputs['Image'])
    links.new(n_glare.outputs['Image'], n_lens.inputs['Image'])
    links.new(n_lens.outputs['Image'], n_cb.inputs['Image'])
    links.new(n_cb.outputs['Image'], n_out.inputs['Image'])
    links.new(n_cb.outputs['Image'], n_viewer.inputs['Image'])

    scene.compositing_node_group = ng
    return ng


class VIEW3D_OT_qw_setup_compositing(Operator):
    """Switch to Compositing workspace and configure a fast, clean photorealistic pipeline"""
    bl_idname = "view3d.qw_setup_compositing"
    bl_label = "Setup Photoreal Compositing"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        scene = context.scene
        _configure_color_management(scene)
        _build_photoreal_compositing_tree(scene)

        ws = _switch_workspace(context, ("Compositing",))
        for space in _iter_screen_view3d_spaces(context.screen):
            space.shading.use_compositor = 'ALWAYS'

        ws_name = ws.name if ws else "Current"
        self.report({'INFO'}, f"Photorealistic Compositing ready ({ws_name})")
        return {'FINISHED'}


class VIEW3D_OT_qw_space_leader(Operator):
    """Leader key (Space) for QuickWorkflow Object Mode shortcuts"""
    bl_idname = "view3d.qw_space_leader"
    bl_label = "QuickWorkflow Leader (Space)"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return (
            _get_view3d_space(context) is not None
            and getattr(context, "mode", 'OBJECT') == 'OBJECT'
        )

    def invoke(self, context, event):
        context.window_manager.modal_handler_add(self)
        if context.area:
            context.area.header_text_set(
                "QuickWorkflow [Space]:  [I] Isolate   [R] Dimension/Location   [E] Toggle Extras   [Esc] Cancel"
            )
        return {'RUNNING_MODAL'}

    def _cleanup(self, context):
        if context.area:
            context.area.header_text_set(None)

    def modal(self, context, event):
        if event.type == 'SPACE' and event.value == 'RELEASE':
            return {'RUNNING_MODAL'}

        if event.value == 'PRESS':
            if event.type == 'I':
                self._cleanup(context)
                bpy.ops.object.qw_isolate_toggle('INVOKE_DEFAULT')
                return {'FINISHED'}
            if event.type == 'R':
                self._cleanup(context)
                bpy.ops.object.qw_transform_popup('INVOKE_DEFAULT')
                return {'FINISHED'}
            if event.type == 'E':
                self._cleanup(context)
                bpy.ops.view3d.qw_toggle_extras('INVOKE_DEFAULT')
                return {'FINISHED'}
            if event.type in {'ESC', 'RIGHTMOUSE', 'SPACE'}:
                self._cleanup(context)
                return {'CANCELLED'}

        return {'RUNNING_MODAL'}


def _register_keymaps():
    wm = bpy.context.window_manager
    kc = wm.keyconfigs.addon
    if kc is None:
        return

    # Space leader key in Object Mode
    km_obj = kc.keymaps.new(name="Object Mode", space_type='EMPTY')
    kmi_leader = km_obj.keymap_items.new(
        VIEW3D_OT_qw_space_leader.bl_idname,
        type='SPACE',
        value='PRESS',
    )
    _addon_keymaps.append((km_obj, kmi_leader))

    # 3D View shortcuts (Alt+1/2/3 and F1/F2/F3)
    km_3d = kc.keymaps.new(name="3D View", space_type='VIEW_3D')

    shading_bindings = (
        ('ONE', 'RENDERED'),
        ('TWO', 'SOLID_TEX'),
        ('THREE', 'WIREFRAME'),
    )
    for key_type, mode_val in shading_bindings:
        kmi = km_3d.keymap_items.new(
            VIEW3D_OT_qw_set_shading.bl_idname,
            type=key_type,
            value='PRESS',
            alt=True,
        )
        kmi.properties.mode = mode_val
        _addon_keymaps.append((km_3d, kmi))

    workspace_bindings = (
        ('F1', VIEW3D_OT_qw_setup_modeling.bl_idname),
        ('F2', VIEW3D_OT_qw_setup_uv.bl_idname),
        ('F3', VIEW3D_OT_qw_setup_compositing.bl_idname),
    )
    for key_type, op_id in workspace_bindings:
        kmi = km_3d.keymap_items.new(
            op_id,
            type=key_type,
            value='PRESS',
        )
        _addon_keymaps.append((km_3d, kmi))

    # Also allow F1/F2/F3 from Window keymap so switching back from Compositing/UV works anywhere
    km_win = kc.keymaps.new(name="Window", space_type='EMPTY')
    for key_type, op_id in workspace_bindings:
        kmi = km_win.keymap_items.new(
            op_id,
            type=key_type,
            value='PRESS',
        )
        _addon_keymaps.append((km_win, kmi))


def _unregister_keymaps():
    for km, kmi in _addon_keymaps:
        km.keymap_items.remove(kmi)
    _addon_keymaps.clear()


_CLASSES = (
    OBJECT_OT_qw_isolate_toggle,
    OBJECT_OT_qw_transform_popup,
    VIEW3D_OT_qw_toggle_extras,
    VIEW3D_OT_qw_set_shading,
    VIEW3D_OT_qw_setup_modeling,
    VIEW3D_OT_qw_setup_uv,
    VIEW3D_OT_qw_setup_compositing,
    VIEW3D_OT_qw_space_leader,
)


def register():
    for cls in _CLASSES:
        bpy.utils.register_class(cls)
    _register_keymaps()


def unregister():
    _unregister_keymaps()
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
