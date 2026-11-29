bl_info = {
    "name": "SelectOutline - Auto Reveal & Highlight",
    "author": "d3bugProject",
    "version": (1, 0, 0),
    "blender": (4, 0, 0),
    "location": "Outliner > Header",
    "description": "Déroule et cadre automatiquement l'objet actif, ses parents et sa collection dans l'Outliner",
    "warning": "",
    "doc_url": "",
    "category": "Outliner",
}

import bpy

_last_active_name = None
_is_internal_update = False

def find_layer_collection(layer_col, col_name):
    if layer_col.name == col_name:
        return layer_col
    for child in layer_col.children:
        res = find_layer_collection(child, col_name)
        if res:
            return res
    return None

def auto_reveal_timer():
    global _last_active_name, _is_internal_update
    if _is_internal_update:
        return 0.08

    try:
        context = bpy.context
        scene = getattr(context, "scene", None)
        if not scene or not getattr(scene, "auto_outliner_reveal", True):
            return 0.1

        vl = getattr(context, "view_layer", None)
        if not vl:
            return 0.1

        obj = vl.objects.active
        obj_name = obj.name if obj else None

        if obj_name != _last_active_name:
            _last_active_name = obj_name

            if obj:
                _is_internal_update = True
                try:
                    # 1. Optionnel : surligner aussi le parent (sélection secondaire Orange)
                    if getattr(scene, "auto_outliner_highlight_parent", False):
                        if obj.parent and not obj.parent.select_get():
                            obj.parent.select_set(True)

                    # 2. Collection parente (Collection active + Color Tag vert)
                    if obj.users_collection:
                        col = obj.users_collection[0]
                        lc = find_layer_collection(vl.layer_collection, col.name)
                        if lc and vl.active_layer_collection != lc:
                            vl.active_layer_collection = lc

                        if getattr(scene, "auto_outliner_color_col", True):
                            if col.color_tag == 'NONE':
                                col.color_tag = 'COLOR_04'

                    # 3. Dérouler et cadrer dans l'Outliner
                    wm = getattr(context, "window_manager", None)
                    if wm:
                        for window in wm.windows:
                            screen = window.screen
                            for area in screen.areas:
                                if area.type == 'OUTLINER':
                                    for region in area.regions:
                                        if region.type == 'WINDOW':
                                            try:
                                                with context.temp_override(window=window, area=area, region=region):
                                                    bpy.ops.outliner.show_active()
                                            except Exception:
                                                pass
                finally:
                    _is_internal_update = False
    except Exception:
        pass

    return 0.08

class OUTLINER_PT_auto_reveal_menu(bpy.types.Panel):
    bl_label = "Options SelectOutline"
    bl_space_type = 'OUTLINER'
    bl_region_type = 'HEADER'
    bl_ui_units_x = 14

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        layout.label(text="SelectOutline:", icon='OUTLINER')
        layout.prop(scene, "auto_outliner_reveal", text="Dérouler Auto")
        layout.prop(scene, "auto_outliner_color_col", text="Colorer Collection")
        layout.prop(scene, "auto_outliner_highlight_parent", text="Surligner Parent (Orange)")

def draw_outliner_header(self, context):
    layout = self.layout
    scene = context.scene
    row = layout.row(align=True)
    is_active = getattr(scene, "auto_outliner_reveal", True)
    row.prop(
        scene,
        "auto_outliner_reveal",
        text="",
        icon='CENTER_VIEW' if is_active else 'RESTRICT_SELECT_OFF'
    )
    row.popover(panel="OUTLINER_PT_auto_reveal_menu", text="", icon='DOWNARROW_HLT')

classes = (
    OUTLINER_PT_auto_reveal_menu,
)

def register():
    bpy.types.Scene.auto_outliner_reveal = bpy.props.BoolProperty(
        name="Auto Dérouler Outliner",
        description="Déroule et cadre automatiquement l'objet actif dans l'Outliner",
        default=True
    )
    bpy.types.Scene.auto_outliner_color_col = bpy.props.BoolProperty(
        name="Colorer Collection",
        description="Applique automatiquement une étiquette de couleur vive à la collection active",
        default=True
    )
    bpy.types.Scene.auto_outliner_highlight_parent = bpy.props.BoolProperty(
        name="Surligner Parent",
        description="Sélectionne aussi l'objet parent pour lui appliquer la surbrillance secondaire (Orange)",
        default=False
    )

    for cls in classes:
        bpy.utils.register_class(cls)

    bpy.types.OUTLINER_HT_header.append(draw_outliner_header)

    if not bpy.app.timers.is_registered(auto_reveal_timer):
        bpy.app.timers.register(auto_reveal_timer, persistent=True)

def unregister():
    if bpy.app.timers.is_registered(auto_reveal_timer):
        bpy.app.timers.unregister(auto_reveal_timer)

    bpy.types.OUTLINER_HT_header.remove(draw_outliner_header)

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)

    del bpy.types.Scene.auto_outliner_reveal
    del bpy.types.Scene.auto_outliner_color_col
    del bpy.types.Scene.auto_outliner_highlight_parent

if __name__ == "__main__":
    register()
