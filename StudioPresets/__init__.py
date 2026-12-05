# SPDX-License-Identifier: GPL-2.0-or-later

bl_info = {
    "name": "StudioPresets - Ready-to-Render Studios",
    "author": "d3bugProject",
    "version": (1, 0, 0),
    "blender": (5, 1, 0),
    "location": "3D Viewport > N-Panel > Studio",
    "description": (
        "One-click photorealistic studios with visual previews, CC0 HDRIs, "
        "3D environments (Product Studio, Exhibition Hall with neighboring booths, Mall/Supermarket), "
        "fast high-quality Cycles settings, AgX, and Compositor."
    ),
    "category": "Lighting",
}

import os
import bpy
import bpy.utils.previews
from bpy.props import BoolProperty, EnumProperty
from bpy.types import Operator, Panel

from . import studio_builders

_preview_collections = {}


def _get_preset_items(self, context):
    pcoll = _preview_collections.get("studio_thumbs")
    items = []
    for idx, (key, data) in enumerate(studio_builders.STUDIO_PRESETS.items()):
        icon_id = 0
        if pcoll is not None and key in pcoll:
            icon_id = pcoll[key].icon_id
        items.append((key, data["name"], data["description"], icon_id, idx))
    return items


class STUDIO_OT_load_preset(Operator):
    """Load the selected 3D Studio, HDRI, lighting, fast Cycles settings, and Compositor"""
    bl_idname = "studio_presets.load_studio"
    bl_label = "Load Selected Studio"
    bl_options = {'REGISTER', 'UNDO'}

    preset: EnumProperty(
        name="Studio",
        items=_get_preset_items,
    )

    def execute(self, context):
        scene = context.scene
        preset_key = self.preset or scene.studio_preset_enum
        download = getattr(scene, "studio_preset_download_hdri", True)

        hdri_loaded = studio_builders.apply_studio_preset(
            context,
            preset_key,
            download_hdri=download,
        )
        name = studio_builders.STUDIO_PRESETS[preset_key]["name"]
        hdri_note = "HDRI 2K loaded" if hdri_loaded else "Procedural world (offline/disabled)"
        self.report({'INFO'}, f"Studio '{name}' ready ({hdri_note}, Cycles + AgX + Compositor)")
        return {'FINISHED'}


class STUDIO_OT_clear_studio(Operator):
    """Remove all objects created by StudioPresets without touching your models"""
    bl_idname = "studio_presets.clear_studio"
    bl_label = "Clear Studio"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        removed = 0
        for col in list(bpy.data.collections):
            try:
                is_managed = col.name.startswith("Studio_") and col.get("_qw_studio_managed")
            except ReferenceError:
                continue
            if is_managed:
                removed += studio_builders._delete_collection_recursive(col)
        self.report({'INFO'}, f"Removed {removed} studio object(s)")
        return {'FINISHED'}


class VIEW3D_PT_studio_presets(Panel):
    bl_label = "Studio Presets"
    bl_idname = "VIEW3D_PT_studio_presets"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Studio"

    def draw(self, context):
        layout = self.layout
        scene = context.scene

        box = layout.box()
        box.label(text="Choose Studio Environment:", icon='WORLD_DATA')
        box.template_icon_view(scene, "studio_preset_enum", show_labels=True, scale=5.5)

        preset_key = scene.studio_preset_enum
        preset = studio_builders.STUDIO_PRESETS.get(preset_key)
        if preset:
            info = box.column(align=True)
            info.scale_y = 0.85
            info.label(text=preset["name"], icon='SCENE_DATA')
            info.label(text=preset["description"])
            info.label(text=f"HDRI: {preset['hdri_id']} (CC0 Poly Haven)", icon='IMAGE_DATA')

        layout.prop(scene, "studio_preset_download_hdri", text="Download 2K HDRI (Poly Haven CC0)")

        row = layout.row(align=True)
        row.scale_y = 1.4
        op = row.operator(STUDIO_OT_load_preset.bl_idname, text="Load Studio", icon='CHECKMARK')
        op.preset = preset_key

        layout.operator(STUDIO_OT_clear_studio.bl_idname, text="Clear Studio", icon='TRASH')

        opt_box = layout.box()
        opt_box.scale_y = 0.85
        opt_box.label(text="Included in every preset:", icon='SETTINGS')
        opt_box.label(text="• Cycles GPU + Adaptive (50 samples max)")
        opt_box.label(text="• OpenImageDenoise (Accurate)")
        opt_box.label(text="• AgX + Photoreal Compositor")


_CLASSES = (
    STUDIO_OT_load_preset,
    STUDIO_OT_clear_studio,
    VIEW3D_PT_studio_presets,
)


def register():
    pcoll = bpy.utils.previews.new()
    thumbs_dir = os.path.join(os.path.dirname(__file__), "thumbs")
    for key, data in studio_builders.STUDIO_PRESETS.items():
        thumb_path = os.path.join(thumbs_dir, data["thumb"])
        if os.path.isfile(thumb_path):
            pcoll.load(key, thumb_path, 'IMAGE')
    _preview_collections["studio_thumbs"] = pcoll

    for cls in _CLASSES:
        bpy.utils.register_class(cls)

    bpy.types.Scene.studio_preset_enum = EnumProperty(
        name="Studio Preset",
        items=_get_preset_items,
    )
    bpy.types.Scene.studio_preset_download_hdri = BoolProperty(
        name="Download 2K HDRI",
        description="Automatically download & cache the CC0 2K HDRI from Poly Haven",
        default=True,
    )


def unregister():
    del bpy.types.Scene.studio_preset_download_hdri
    del bpy.types.Scene.studio_preset_enum

    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)

    for pcoll in _preview_collections.values():
        bpy.utils.previews.remove(pcoll)
    _preview_collections.clear()


if __name__ == "__main__":
    register()
