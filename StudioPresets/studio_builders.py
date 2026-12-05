# SPDX-License-Identifier: GPL-2.0-or-later

import json
import os
import urllib.request
import bmesh
import bpy
from mathutils import Euler

_HDRI_CACHE_DIR = os.path.join(os.path.dirname(__file__), "hdris")
_USER_AGENT = "BlenderStudioPresets/1.0"

STUDIO_PRESETS = {
    "PRODUCT_STUDIO": {
        "name": "Product Studio",
        "description": "Cyclorama doux, ratio 4:1 (5000K/6200K/6500K), ombres nettes et zéro surexposition",
        "hdri_id": "brown_photostudio_02",
        "hdri_strength": 0.30,
        "exposure": -0.30,
        "thumb": "product_studio.png",
        "collection": "Studio_Product",
        "comp_glare_threshold": 2.0,
        "comp_glare_strength": 0.08,
    },
    "EXHIBITION_HALL": {
        "name": "Stand & Exhibition Hall",
        "description": "Hangar verrière + Portals HDRI, éclairage directionnel Key/Rim sans surexposition",
        "hdri_id": "events_hall_interior",
        "hdri_strength": 0.40,
        "exposure": -0.45,
        "thumb": "exhibition_hall.png",
        "collection": "Studio_ExhibitionHall",
        "comp_glare_threshold": 2.0,
        "comp_glare_strength": 0.10,
    },
    "MALL_RETAIL": {
        "name": "Mall & Supermarket",
        "description": "Atrium verrière + Portals HDRI, contraste réaliste, gondoles et podium PLV",
        "hdri_id": "leadenhall_market",
        "hdri_strength": 0.40,
        "exposure": -0.40,
        "thumb": "mall_retail.png",
        "collection": "Studio_MallRetail",
        "comp_glare_threshold": 2.0,
        "comp_glare_strength": 0.08,
    },
}


def _get_or_create_collection(scene, name):
    # Remove any previous Studio_* collection managed by this addon
    for col in list(bpy.data.collections):
        if col.name.startswith("Studio_") and col.get("_qw_studio_managed"):
            for obj in list(col.objects):
                bpy.data.objects.remove(obj, do_unlink=True)
            bpy.data.collections.remove(col)

    col = bpy.data.collections.new(name)
    col["_qw_studio_managed"] = True
    scene.collection.children.link(col)
    return col


def _link_to_collection(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def _make_material(name, base_color=(0.5, 0.5, 0.5, 1.0), roughness=0.5, metallic=0.0, emission=None, emission_strength=0.0):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (300, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (0, 0)
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = emission
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _create_box(name, size, location, col, material=None):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.scale = size
    obj.location = location
    _link_to_collection(obj, col)
    if material is not None:
        obj.data.materials.append(material)
    return obj


def _create_target(name, location, col):
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = 'PLAIN_AXES'
    empty.empty_display_size = 0.4
    empty.location = location
    _link_to_collection(empty, col)
    return empty


def _track_to(obj, target):
    c = obj.constraints.new(type='TRACK_TO')
    c.target = target
    c.track_axis = 'TRACK_NEGATIVE_Z'
    c.up_axis = 'UP_Y'


def _add_area_light(name, location, energy, size_x, size_y, temperature, target, col, shape='RECTANGLE', is_portal=False):
    ldata = bpy.data.lights.new(name=name, type='AREA')
    ldata.energy = energy
    ldata.shape = shape
    ldata.size = size_x
    if shape == 'RECTANGLE':
        ldata.size_y = size_y
    if hasattr(ldata, "use_temperature"):
        ldata.use_temperature = True
        ldata.temperature = temperature
    if is_portal and hasattr(ldata, "cycles") and hasattr(ldata.cycles, "is_portal"):
        ldata.cycles.is_portal = True
    lobj = bpy.data.objects.new(name, ldata)
    lobj.location = location
    _link_to_collection(lobj, col)
    if target is not None:
        _track_to(lobj, target)
    return lobj


def _add_spot_light(name, location, energy, spot_size_deg, spot_blend, temperature, target, col):
    import math
    ldata = bpy.data.lights.new(name=name, type='SPOT')
    ldata.energy = energy
    ldata.spot_size = math.radians(spot_size_deg)
    ldata.spot_blend = spot_blend
    ldata.shadow_soft_size = 0.25
    if hasattr(ldata, "use_temperature"):
        ldata.use_temperature = True
        ldata.temperature = temperature
    lobj = bpy.data.objects.new(name, ldata)
    lobj.location = location
    _link_to_collection(lobj, col)
    if target is not None:
        _track_to(lobj, target)
    return lobj


def _add_camera(name, location, lens, target, scene, col):
    cdata = bpy.data.cameras.new(name)
    cdata.lens = lens
    cdata.clip_end = 500.0
    cobj = bpy.data.objects.new(name, cdata)
    cobj.location = location
    _link_to_collection(cobj, col)
    if target is not None:
        _track_to(cobj, target)
    scene.camera = cobj
    return cobj


def _download_polyhaven_hdri(hdri_id, resolution="2k"):
    os.makedirs(_HDRI_CACHE_DIR, exist_ok=True)
    local_path = os.path.join(_HDRI_CACHE_DIR, f"{hdri_id}_{resolution}.hdr")
    if os.path.isfile(local_path) and os.path.getsize(local_path) > 10000:
        return local_path

    # Query Poly Haven files endpoint for exact HDR URL, fallback to direct CDN pattern
    url = f"https://dl.polyhaven.com/file/ph-assets/HDRIs/hdr/{resolution}/{hdri_id}_{resolution}.hdr"
    try:
        meta_req = urllib.request.Request(
            f"https://api.polyhaven.com/files/{hdri_id}",
            headers={"User-Agent": _USER_AGENT},
        )
        meta = json.loads(urllib.request.urlopen(meta_req, timeout=10).read().decode())
        hdr_info = meta.get("hdri", {}).get(resolution, {}).get("hdr", {})
        if "url" in hdr_info:
            url = hdr_info["url"]
    except Exception:
        pass

    try:
        req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
        data = urllib.request.urlopen(req, timeout=25).read()
        if len(data) > 10000:
            with open(local_path, "wb") as f:
                f.write(data)
            return local_path
    except Exception:
        return None
    return None


def _setup_world_hdri(scene, hdri_id, strength=0.85, download_hdri=True):
    world = scene.world
    if world is None:
        world = bpy.data.worlds.new("Studio_World")
        scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    out.location = (400, 0)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.location = (180, 0)
    bg.inputs["Strength"].default_value = strength
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    hdri_path = _download_polyhaven_hdri(hdri_id) if download_hdri else None
    if hdri_path is not None:
        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        tex_coord.location = (-540, 0)
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.location = (-340, 0)
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.location = (-100, 0)
        env.image = bpy.data.images.load(hdri_path, check_existing=True)
        nt.links.new(tex_coord.outputs["Generated"], mapping.inputs["Vector"])
        nt.links.new(mapping.outputs["Vector"], env.inputs["Vector"])
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
        return True

    # Offline procedural bright studio gradient fallback
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-540, 0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-360, 0)
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-140, 0)
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.12, 0.13, 0.15, 1.0)
    ramp.color_ramp.elements[1].position = 0.65
    ramp.color_ramp.elements[1].color = (0.65, 0.68, 0.72, 1.0)
    nt.links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    return False


def configure_fast_hq_cycles(scene, max_samples=256, exposure=0.0):
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences
    cycles_prefs = prefs.addons.get("cycles")
    use_gpu = False
    if cycles_prefs is not None:
        cp = cycles_prefs.preferences
        for dev_type in ('OPTIX', 'HIP', 'CUDA', 'ONEAPI', 'METAL'):
            try:
                cp.compute_device_type = dev_type
                cp.get_devices()
                has_gpu = any(d.type != 'CPU' for d in cp.devices)
                if has_gpu:
                    for d in cp.devices:
                        d.use = (d.type != 'CPU')
                    use_gpu = True
                    break
            except Exception:
                continue

    scene.cycles.device = 'GPU' if use_gpu else 'CPU'
    c = scene.cycles
    # Viewport: ultra-fluid K-Cycles / Cycles settings (no stutter)
    c.preview_samples = 16
    c.use_preview_adaptive_sampling = True
    c.preview_adaptive_threshold = 0.05
    c.use_preview_denoising = True
    if hasattr(c, "preview_denoising_use_gpu"):
        c.preview_denoising_use_gpu = True
    if hasattr(c, "preview_denoising_prefilter"):
        c.preview_denoising_prefilter = 'FAST'
    if hasattr(c, "preview_denoising_quality"):
        c.preview_denoising_quality = 'FAST'
    if hasattr(c, "preview_denoising_start_sample"):
        c.preview_denoising_start_sample = 1

    # K-Cycles 2026 specific optimizations
    if hasattr(c, "kcycles_performance_mode"):
        c.kcycles_performance_mode = 'STANDARD'
    if hasattr(c, "kcycles_gpu_boost"):
        c.kcycles_gpu_boost = 'AUTO'
    if hasattr(c, "kcycles_fast_viewport_navigation"):
        c.kcycles_fast_viewport_navigation = True
    if hasattr(c, "use_kcycles_denoiser"):
        c.use_kcycles_denoiser = True

    # Final Render: fast + high quality
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.01
    c.samples = max_samples
    c.adaptive_min_samples = 32

    c.use_denoising = True
    if hasattr(c, "denoiser"):
        c.denoiser = 'OPENIMAGEDENOISE'
    if hasattr(c, "denoising_prefilter"):
        c.denoising_prefilter = 'ACCURATE'

    c.max_bounces = 6
    c.diffuse_bounces = 2
    c.glossy_bounces = 4
    c.transmission_bounces = 8
    c.volume_bounces = 0
    c.sample_clamp_indirect = 10.0

    # Color management: AgX
    vs = scene.view_settings
    vs.view_transform = 'AgX'
    vs.exposure = exposure
    vs.gamma = 1.0
    look_items = {item.identifier for item in vs.bl_rna.properties['look'].enum_items}
    for candidate in ("AgX - Medium High Contrast", "Medium High Contrast", "AgX - Punchy"):
        if candidate in look_items:
            vs.look = candidate
            break


def configure_studio_compositor(scene, glare_threshold=1.6, glare_strength=0.12):
    vl = bpy.context.view_layer
    if hasattr(vl, "use_pass_normal"):
        vl.use_pass_normal = True
    if hasattr(vl, "use_pass_diffuse_color"):
        vl.use_pass_diffuse_color = True

    ng_name = "QW_Studio_Compositing"
    ng = bpy.data.node_groups.get(ng_name)
    if ng is not None:
        ng.nodes.clear()
    else:
        ng = bpy.data.node_groups.new(ng_name, 'CompositorNodeTree')

    has_out = any(
        item.item_type == 'SOCKET' and item.in_out == 'OUTPUT' and item.name == 'Image'
        for item in ng.interface.items_tree
    )
    if not has_out:
        ng.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')

    nodes = ng.nodes
    links = ng.links

    n_rl = nodes.new('CompositorNodeRLayers')
    n_rl.location = (-400, 0)

    n_glare = nodes.new('CompositorNodeGlare')
    n_glare.location = (-120, 0)
    n_glare.inputs['Type'].default_value = 'Fog Glow'
    n_glare.inputs['Quality'].default_value = 'High'
    n_glare.inputs['Threshold'].default_value = glare_threshold
    n_glare.inputs['Smoothness'].default_value = 0.2
    n_glare.inputs['Strength'].default_value = glare_strength
    n_glare.inputs['Size'].default_value = 0.65

    n_lens = nodes.new('CompositorNodeLensdist')
    n_lens.location = (160, 0)
    n_lens.inputs['Type'].default_value = 'Radial'
    n_lens.inputs['Distortion'].default_value = -0.004
    n_lens.inputs['Dispersion'].default_value = 0.002
    n_lens.inputs['Fit'].default_value = True

    n_cb = nodes.new('CompositorNodeColorBalance')
    n_cb.location = (440, 0)
    n_cb.inputs['Factor'].default_value = 0.25
    n_cb.inputs['Type'].default_value = 'Lift/Gamma/Gain'
    n_cb.inputs[4].default_value = (0.990, 0.995, 1.008, 1.0)
    n_cb.inputs[6].default_value = (1.0, 1.0, 1.0, 1.0)
    n_cb.inputs[8].default_value = (1.012, 1.004, 0.990, 1.0)

    n_out = nodes.new('NodeGroupOutput')
    n_out.location = (720, 0)

    links.new(n_rl.outputs['Image'], n_glare.inputs['Image'])
    links.new(n_glare.outputs['Image'], n_lens.inputs['Image'])
    links.new(n_lens.outputs['Image'], n_cb.inputs['Image'])
    links.new(n_cb.outputs['Image'], n_out.inputs['Image'])

    scene.compositing_node_group = ng


def _build_product_studio(scene, col):
    # Smooth curved Cyclorama backdrop
    mesh = bpy.data.meshes.new("Studio_Cyclorama_Mesh")
    bm = bmesh.new()
    width = 10.0
    pts = [
        (-5.0, -4.0, 0.0),
        (-5.0, 1.5, 0.0),
        (-5.0, 2.3, 0.18),
        (-5.0, 2.9, 0.65),
        (-5.0, 3.25, 1.4),
        (-5.0, 3.35, 5.0),
    ]
    rows = []
    for y_idx, (_, y, z) in enumerate(pts):
        v_left = bm.verts.new((-width * 0.5, y, z))
        v_right = bm.verts.new((width * 0.5, y, z))
        rows.append((v_left, v_right))
    for i in range(len(rows) - 1):
        bm.faces.new((rows[i][0], rows[i][1], rows[i + 1][1], rows[i + 1][0]))
    bm.to_mesh(mesh)
    bm.free()

    cyc = bpy.data.objects.new("Studio_Cyclorama", mesh)
    _link_to_collection(cyc, col)
    mat_cyc = _make_material("Studio_Cyclorama_Mat", base_color=(0.72, 0.72, 0.74, 1.0), roughness=0.65)
    cyc.data.materials.append(mat_cyc)

    subsurf = cyc.modifiers.new("SmoothCurve", 'SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 3
    for poly in cyc.data.polygons:
        poly.use_smooth = True

    target = _create_target("Studio_Target", (0.0, 0.0, 0.45), col)
    # 4:1 Commercial Softbox Ratio with Kelvin color separation (no clipped whites)
    _add_area_light("Studio_Key_Light", (2.6, -2.6, 2.8), 550.0, 1.8, 1.4, 5000.0, target, col)
    _add_area_light("Studio_Fill_Light", (-3.2, -2.0, 1.8), 140.0, 2.8, 2.0, 6200.0, target, col)
    _add_area_light("Studio_Rim_Light", (0.0, 2.4, 2.8), 450.0, 2.4, 0.6, 6500.0, target, col)
    _add_camera("Studio_Camera", (0.0, -4.2, 1.35), 85.0, target, scene, col)


def _build_exhibition_hall(scene, col):
    mat_floor = _make_material("Hall_Floor_Mat", base_color=(0.14, 0.15, 0.16, 1.0), roughness=0.32, metallic=0.05)
    mat_wall = _make_material("Hall_Wall_Mat", base_color=(0.24, 0.25, 0.27, 1.0), roughness=0.75)
    mat_truss = _make_material("Hall_Truss_Mat", base_color=(0.35, 0.36, 0.38, 1.0), roughness=0.45, metallic=0.8)
    mat_led = _make_material("Hall_LED_Mat", base_color=(1.0, 1.0, 1.0, 1.0), roughness=0.2, emission=(0.95, 0.97, 1.0, 1.0), emission_strength=8.0)
    mat_pad = _make_material("Stand_Zone_Carpet_Mat", base_color=(0.08, 0.09, 0.11, 1.0), roughness=0.85)
    mat_neighbor = _make_material("Neighbor_Booth_Mat", base_color=(0.55, 0.57, 0.60, 1.0), roughness=0.55)
    mat_neighbor_accent = _make_material("Neighbor_Booth_Accent_Mat", base_color=(0.18, 0.24, 0.34, 1.0), roughness=0.45)

    # Hall floor & outer perimeter walls (open skylight ceiling so HDRI floods inside cleanly)
    _create_box("Hall_Floor", (38.0, 32.0, 0.2), (0.0, 0.0, -0.1), col, mat_floor)
    _create_box("Hall_Roof_SideL", (10.0, 32.0, 0.25), (-14.0, 0.0, 9.2), col, mat_wall)
    _create_box("Hall_Roof_SideR", (10.0, 32.0, 0.25), (14.0, 0.0, 9.2), col, mat_wall)
    _create_box("Hall_Wall_Back", (38.0, 0.3, 9.2), (0.0, 16.0, 4.5), col, mat_wall)
    _create_box("Hall_Wall_Left", (0.3, 32.0, 9.2), (-19.0, 0.0, 4.5), col, mat_wall)
    _create_box("Hall_Wall_Right", (0.3, 32.0, 9.2), (19.0, 0.0, 4.5), col, mat_wall)

    # Central exhibition stand pad (6m x 6m)
    _create_box("Central_Stand_Zone", (6.0, 6.0, 0.03), (0.0, 0.0, 0.015), col, mat_pad)

    # Ceiling trusses & LED strips
    for y in (-10.0, -4.0, 2.0, 8.0):
        _create_box(f"Hall_Truss_{int(y)}", (36.0, 0.35, 0.45), (0.0, y, 8.6), col, mat_truss)
        _create_box(f"Hall_LED_{int(y)}", (28.0, 0.18, 0.06), (0.0, y, 8.32), col, mat_led)

    # Neighboring booths around the central aisle
    neighbor_positions = [
        ("Neighbor_Booth_BackL", (-8.5, 9.5), (5.0, 4.0, 3.2)),
        ("Neighbor_Booth_BackC", (0.0, 10.5), (6.0, 4.0, 3.5)),
        ("Neighbor_Booth_BackR", (8.5, 9.5), (5.0, 4.0, 3.2)),
        ("Neighbor_Booth_Left", (-10.5, 0.0), (4.5, 6.0, 3.2)),
        ("Neighbor_Booth_Right", (10.5, 0.0), (4.5, 6.0, 3.2)),
    ]
    for bname, (bx, by), (bw, bd, bh) in neighbor_positions:
        _create_box(f"{bname}_Floor", (bw, bd, 0.12), (bx, by, 0.06), col, mat_neighbor_accent)
        _create_box(f"{bname}_Wall", (bw, 0.25, bh), (bx, by + bd * 0.45 if abs(by) > abs(bx) else by, bh * 0.5), col, mat_neighbor)
        _create_box(f"{bname}_Fascia", (bw * 0.85, 0.35, 0.55), (bx, by, bh - 0.3), col, mat_neighbor_accent)

    target = _create_target("Hall_Target", (0.0, 0.0, 1.4), col)
    # Cycles Skylight Portal + directional Key/Rim contrast (avoids flat overexposure)
    portal = _add_area_light("Hall_Skylight_Portal", (0.0, 0.0, 9.0), 1.0, 18.0, 28.0, 5500.0, None, col, is_portal=True)
    portal.rotation_euler = Euler((0.0, 0.0, 0.0), 'XYZ')
    _add_area_light("Hall_Main_Wash", (0.0, -1.0, 8.0), 1800.0, 14.0, 14.0, 5000.0, target, col)
    _add_spot_light("Hall_Stand_Spot_Key", (-4.8, -5.2, 7.2), 1400.0, 48.0, 0.45, 4200.0, target, col)
    _add_spot_light("Hall_Stand_Spot_Rim", (4.5, 4.5, 6.8), 900.0, 50.0, 0.50, 5800.0, target, col)
    _add_camera("Hall_Camera", (-5.5, -9.5, 1.85), 28.0, target, scene, col)


def _build_mall_retail(scene, col):
    mat_tile = _make_material("Mall_Floor_Mat", base_color=(0.38, 0.37, 0.35, 1.0), roughness=0.22, metallic=0.02)
    mat_wall = _make_material("Mall_Wall_Mat", base_color=(0.82, 0.80, 0.77, 1.0), roughness=0.6)
    mat_shelf = _make_material("Retail_Gondola_Mat", base_color=(0.22, 0.23, 0.25, 1.0), roughness=0.45, metallic=0.3)
    mat_box_a = _make_material("Retail_Product_A", base_color=(0.75, 0.25, 0.22, 1.0), roughness=0.4)
    mat_box_b = _make_material("Retail_Product_B", base_color=(0.20, 0.48, 0.72, 1.0), roughness=0.4)
    mat_podium = _make_material("Retail_Podium_Mat", base_color=(0.92, 0.92, 0.92, 1.0), roughness=0.25)
    mat_led = _make_material("Mall_Ceiling_LED_Mat", base_color=(1.0, 1.0, 1.0, 1.0), roughness=0.2, emission=(1.0, 0.97, 0.92, 1.0), emission_strength=6.5)

    # Mall floor & perimeter walls (open central atrium skylight for natural HDRI + Portal GI)
    _create_box("Mall_Floor", (28.0, 28.0, 0.2), (0.0, 0.0, -0.1), col, mat_tile)
    _create_box("Mall_Roof_SideL", (8.0, 28.0, 0.2), (-10.0, 0.0, 6.2), col, mat_wall)
    _create_box("Mall_Roof_SideR", (8.0, 28.0, 0.2), (10.0, 0.0, 6.2), col, mat_wall)
    _create_box("Mall_Wall_Back", (28.0, 0.3, 6.2), (0.0, 13.0, 3.0), col, mat_wall)
    _create_box("Mall_Wall_Left", (0.3, 28.0, 6.2), (-13.0, 0.0, 3.0), col, mat_wall)
    _create_box("Mall_Wall_Right", (0.3, 28.0, 6.2), (13.0, 0.0, 3.0), col, mat_wall)

    # Central promotional podium / theatralization island
    _create_box("Theatralisation_Podium", (2.4, 2.4, 0.08), (0.0, 0.0, 0.04), col, mat_podium)

    # Left & Right supermarket/retail gondolas with placeholder products
    for side_name, sx in (("Left", -5.5), ("Right", 5.5)):
        _create_box(f"Gondola_{side_name}_Spine", (0.9, 8.0, 2.0), (sx, 1.5, 1.0), col, mat_shelf)
        for idx, pz in enumerate((0.55, 1.15, 1.70)):
            mat_p = mat_box_a if idx % 2 == 0 else mat_box_b
            _create_box(f"Gondola_{side_name}_Goods_{idx}", (0.7, 7.2, 0.28), (sx, 1.5, pz), col, mat_p)

    # Overhead linear mall lighting panels
    for y in (-4.0, 0.0, 4.0, 8.0):
        _create_box(f"Mall_LightPanel_{int(y)}", (14.0, 0.5, 0.08), (0.0, y, 5.95), col, mat_led)

    target = _create_target("Mall_Target", (0.0, 0.0, 1.0), col)
    portal = _add_area_light("Mall_Atrium_Portal", (0.0, 0.0, 6.0), 1.0, 12.0, 24.0, 5200.0, None, col, is_portal=True)
    portal.rotation_euler = Euler((0.0, 0.0, 0.0), 'XYZ')
    _add_area_light("Mall_Ceiling_Wash", (0.0, 0.0, 5.6), 1100.0, 10.0, 10.0, 4800.0, target, col)
    _add_spot_light("Mall_Accent_Spot_Key", (-3.2, -3.6, 5.2), 1100.0, 42.0, 0.4, 4000.0, target, col)
    _add_spot_light("Mall_Accent_Spot_Rim", (3.0, 3.2, 5.0), 700.0, 45.0, 0.45, 5600.0, target, col)
    _add_camera("Mall_Camera", (2.8, -5.8, 1.65), 35.0, target, scene, col)


def apply_studio_preset(context, preset_key, download_hdri=True):
    preset = STUDIO_PRESETS[preset_key]
    scene = context.scene
    col = _get_or_create_collection(scene, preset["collection"])

    hdri_loaded = _setup_world_hdri(
        scene,
        preset["hdri_id"],
        strength=preset["hdri_strength"],
        download_hdri=download_hdri,
    )

    if preset_key == "PRODUCT_STUDIO":
        _build_product_studio(scene, col)
    elif preset_key == "EXHIBITION_HALL":
        _build_exhibition_hall(scene, col)
    elif preset_key == "MALL_RETAIL":
        _build_mall_retail(scene, col)

    configure_fast_hq_cycles(scene, exposure=preset.get("exposure", 0.0))
    configure_studio_compositor(
        scene,
        glare_threshold=preset["comp_glare_threshold"],
        glare_strength=preset["comp_glare_strength"],
    )

    # Switch 3D viewports to Camera View and keep Viewport Compositor disabled for fluid navigation
    if context.screen is not None:
        for area in context.screen.areas:
            if area.type == 'VIEW_3D':
                for space in area.spaces:
                    if space.type == 'VIEW_3D':
                        space.shading.use_compositor = 'DISABLED'
                        if space.region_3d is not None:
                            space.region_3d.view_perspective = 'CAMERA'

    return hdri_loaded
