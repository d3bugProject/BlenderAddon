# SPDX-License-Identifier: GPL-2.0-or-later

import json
import math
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
        "description": "Foire complète : stands voisins détaillés, allées, fermes & verrière + HDRI",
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
        "description": "Galerie marchande : vitrines, mezzanine vitrée, rayons, bancs, plantes & podium",
        "hdri_id": "leadenhall_market",
        "hdri_strength": 0.40,
        "exposure": -0.40,
        "thumb": "mall_retail.png",
        "collection": "Studio_MallRetail",
        "comp_glare_threshold": 2.0,
        "comp_glare_strength": 0.08,
    },
}


# ---------------------------------------------------------------------------
# Collection & Object Helpers
# ---------------------------------------------------------------------------

def _delete_collection_recursive(col):
    removed = 0
    for child in list(col.children):
        removed += _delete_collection_recursive(child)
    for obj in list(col.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
        removed += 1
    bpy.data.collections.remove(col)
    return removed


def _get_or_create_collection(scene, name):
    for col in list(bpy.data.collections):
        if col.name.startswith("Studio_") and col.get("_qw_studio_managed"):
            _delete_collection_recursive(col)

    col = bpy.data.collections.new(name)
    col["_qw_studio_managed"] = True
    scene.collection.children.link(col)
    return col


def _make_subcollection(parent_col, name):
    sub = bpy.data.collections.new(name)
    sub["_qw_studio_managed"] = True
    parent_col.children.link(sub)
    return sub


def _link_to_collection(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def _create_box(name, size, location, col, material=None, rotation=(0.0, 0.0, 0.0)):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.scale = size
    obj.location = location
    obj.rotation_euler = rotation
    _link_to_collection(obj, col)
    if material is not None:
        obj.data.materials.append(material)
    return obj


def _create_cylinder(name, radius, depth, segments, location, col, material=None, rotation=(0.0, 0.0, 0.0)):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments, radius1=radius, radius2=radius, depth=depth)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.rotation_euler = rotation
    for p in obj.data.polygons:
        p.use_smooth = True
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


# ---------------------------------------------------------------------------
# Procedural PBR Material Library
# ---------------------------------------------------------------------------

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


def _make_tiled_floor_material(name, color_a, color_b, mortar_color, scale=1.2, roughness=0.22):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-750, 0)
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.location = (-500, 120)
    brick.offset = 0.5
    brick.inputs["Scale"].default_value = scale
    brick.inputs["Mortar Size"].default_value = 0.015
    brick.inputs["Mortar Smooth"].default_value = 0.1
    brick.inputs["Color1"].default_value = color_a
    brick.inputs["Color2"].default_value = color_b
    brick.inputs["Mortar"].default_value = mortar_color

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-500, -180)
    noise.inputs["Scale"].default_value = 4.5
    noise.inputs["Detail"].default_value = 6.0

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-260, -180)
    ramp.color_ramp.elements[0].position = 0.3
    ramp.color_ramp.elements[0].color = (max(0.05, roughness - 0.08),) * 3 + (1.0,)
    ramp.color_ramp.elements[1].position = 0.7
    ramp.color_ramp.elements[1].color = (min(0.95, roughness + 0.12),) * 3 + (1.0,)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (-220, 40)
    bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.005

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (60, 0)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (340, 0)

    nt.links.new(tc.outputs["Object"], brick.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(brick.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _make_wood_material(name, color_dark=(0.18, 0.10, 0.05, 1.0), color_light=(0.36, 0.22, 0.11, 1.0)):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-700, 0)
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.location = (-480, 0)
    wave.wave_type = 'BANDS'
    wave.inputs["Scale"].default_value = 6.0
    wave.inputs["Distortion"].default_value = 4.5
    wave.inputs["Detail"].default_value = 5.0

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-240, 80)
    ramp.color_ramp.elements[0].position = 0.2
    ramp.color_ramp.elements[0].color = color_dark
    ramp.color_ramp.elements[1].position = 0.8
    ramp.color_ramp.elements[1].color = color_light

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (-200, -140)
    bump.inputs["Strength"].default_value = 0.06
    bump.inputs["Distance"].default_value = 0.003

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (60, 0)
    bsdf.inputs["Roughness"].default_value = 0.38
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (340, 0)

    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _make_carpet_material(name, base_color=(0.12, 0.13, 0.16, 1.0)):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-600, 0)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-380, -80)
    noise.inputs["Scale"].default_value = 120.0
    noise.inputs["Detail"].default_value = 8.0

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (-160, -80)
    bump.inputs["Strength"].default_value = 0.15
    bump.inputs["Distance"].default_value = 0.003

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (80, 0)
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Roughness"].default_value = 0.88
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.4
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (340, 0)

    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _make_glass_material(name):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (0, 0)
    bsdf.inputs["Base Color"].default_value = (0.88, 0.94, 0.98, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.03
    bsdf.inputs["IOR"].default_value = 1.52
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = 0.90
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (280, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


# ---------------------------------------------------------------------------
# Lights, Camera, HDRI, Cycles & Compositor
# ---------------------------------------------------------------------------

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


def _setup_world_hdri(scene, hdri_id, strength=0.40, download_hdri=True):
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


def configure_fast_hq_cycles(scene, max_samples=50, exposure=0.0):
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

    if hasattr(c, "kcycles_performance_mode"):
        c.kcycles_performance_mode = 'STANDARD'
    if hasattr(c, "kcycles_gpu_boost"):
        c.kcycles_gpu_boost = 'AUTO'
    if hasattr(c, "kcycles_fast_viewport_navigation"):
        c.kcycles_fast_viewport_navigation = True
    if hasattr(c, "use_kcycles_denoiser"):
        c.use_kcycles_denoiser = True

    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.01
    c.samples = max_samples
    c.adaptive_min_samples = 16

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

    vs = scene.view_settings
    vs.view_transform = 'AgX'
    vs.exposure = exposure
    vs.gamma = 1.0
    look_items = {item.identifier for item in vs.bl_rna.properties['look'].enum_items}
    for candidate in ("AgX - Medium High Contrast", "Medium High Contrast", "AgX - Punchy"):
        if candidate in look_items:
            vs.look = candidate
            break


def configure_studio_compositor(scene, glare_threshold=2.0, glare_strength=0.08):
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


# ---------------------------------------------------------------------------
# Reusable Architectural Prop Builders (Low-Poly Detailed)
# ---------------------------------------------------------------------------

def _build_potted_plant(prefix, x, y, z, col, mat_pot, mat_leaf):
    _create_cylinder(f"{prefix}_Pot", 0.24, 0.42, 12, (x, y, z + 0.21), col, mat_pot)
    _create_cylinder(f"{prefix}_Stem", 0.04, 0.45, 8, (x, y, z + 0.55), col, mat_pot)
    for idx, (dx, dy, dz, r) in enumerate((
        (0.0, 0.0, 0.95, 0.26),
        (0.16, 0.10, 0.78, 0.20),
        (-0.15, 0.12, 0.80, 0.19),
        (0.05, -0.16, 0.76, 0.21),
    )):
        mesh = bpy.data.meshes.new(f"{prefix}_Leaf_{idx}_Mesh")
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(f"{prefix}_Leaf_{idx}", mesh)
        obj.location = (x + dx, y + dy, z + dz)
        obj.scale = (1.0, 1.0, 0.75)
        for p in obj.data.polygons:
            p.use_smooth = True
        _link_to_collection(obj, col)
        obj.data.materials.append(mat_leaf)


def _build_neighbor_booth(name, cx, cy, yaw_rad, bw, bd, bh, col, mats):
    """Build a detailed low-poly exhibition booth with platform, wood slats, counter, screen, stools, and lightbox."""
    booth_col = _make_subcollection(col, name)
    cos_a = math.cos(yaw_rad)
    sin_a = math.sin(yaw_rad)

    def _to_world(lx, ly, lz):
        return (cx + lx * cos_a - ly * sin_a, cy + lx * sin_a + ly * cos_a, lz)

    rot = (0.0, 0.0, yaw_rad)
    # Raised platform & carpet
    _create_box(f"{name}_Platform", (bw, bd, 0.12), _to_world(0, 0, 0.06), booth_col, mats["trim"], rot)
    _create_box(f"{name}_Carpet", (bw - 0.14, bd - 0.14, 0.02), _to_world(0, 0, 0.13), booth_col, mats["carpet"], rot)

    # Backwall + vertical wood slats + glowing lightbox fascia
    back_y = bd * 0.44
    _create_box(f"{name}_Backwall", (bw, 0.18, bh), _to_world(0, back_y, bh * 0.5 + 0.12), booth_col, mats["wall"], rot)
    num_slats = 7
    for i in range(num_slats):
        sx = -bw * 0.42 + i * (bw * 0.28 / max(1, num_slats - 1))
        _create_box(f"{name}_Slat_{i}", (0.06, 0.08, bh - 0.2), _to_world(sx, back_y - 0.11, bh * 0.5 + 0.12), booth_col, mats["wood"], rot)

    # TV Display Screen on backwall
    _create_box(f"{name}_ScreenFrame", (1.6, 0.06, 0.95), _to_world(bw * 0.18, back_y - 0.12, 1.9), booth_col, mats["metal"], rot)
    _create_box(f"{name}_ScreenGlow", (1.50, 0.02, 0.85), _to_world(bw * 0.18, back_y - 0.15, 1.9), booth_col, mats["screen"], rot)

    # Side wing column & overhanging fascia with backlit sign
    _create_box(f"{name}_WingColumn", (0.35, bd * 0.75, bh), _to_world(-bw * 0.46, 0.0, bh * 0.5 + 0.12), booth_col, mats["accent"], rot)
    _create_box(f"{name}_Fascia", (bw, 0.55, 0.55), _to_world(0, -bd * 0.35, bh - 0.15), booth_col, mats["accent"], rot)
    _create_box(f"{name}_Lightbox", (bw * 0.65, 0.04, 0.36), _to_world(0, -bd * 0.35 - 0.28, bh - 0.15), booth_col, mats["lightbox"], rot)

    # Reception counter + 2 bar stools
    _create_box(f"{name}_CounterBase", (1.5, 0.6, 0.92), _to_world(bw * 0.18, -bd * 0.22, 0.58), booth_col, mats["wall"], rot)
    _create_box(f"{name}_CounterTop", (1.6, 0.7, 0.06), _to_world(bw * 0.18, -bd * 0.22, 1.07), booth_col, mats["wood"], rot)

    for s_idx, sx in enumerate((-bw * 0.22, -bw * 0.05)):
        _create_cylinder(f"{name}_StoolLeg_{s_idx}", 0.03, 0.68, 8, _to_world(sx, -bd * 0.05, 0.46), booth_col, mats["metal"])
        _create_cylinder(f"{name}_StoolSeat_{s_idx}", 0.18, 0.06, 12, _to_world(sx, -bd * 0.05, 0.82), booth_col, mats["accent"])

    # Potted plant at corner
    px, py, _ = _to_world(-bw * 0.38, -bd * 0.36, 0.0)
    _build_potted_plant(f"{name}_Plant", px, py, 0.14, booth_col, mats["metal"], mats["leaf"])


# ---------------------------------------------------------------------------
# Studio Builders
# ---------------------------------------------------------------------------

def _build_product_studio(scene, col):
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
    for _, y, z in pts:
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
    _add_area_light("Studio_Key_Light", (2.6, -2.6, 2.8), 550.0, 1.8, 1.4, 5000.0, target, col)
    _add_area_light("Studio_Fill_Light", (-3.2, -2.0, 1.8), 140.0, 2.8, 2.0, 6200.0, target, col)
    _add_area_light("Studio_Rim_Light", (0.0, 2.4, 2.8), 450.0, 2.4, 0.6, 6500.0, target, col)
    _add_camera("Studio_Camera", (0.0, -4.2, 1.35), 85.0, target, scene, col)


def _build_exhibition_hall(scene, col):
    arch_col = _make_subcollection(col, "Hall_Architecture")
    booths_col = _make_subcollection(col, "Hall_Neighbor_Booths")
    aisle_col = _make_subcollection(col, "Hall_Aisle_Props")
    light_col = _make_subcollection(col, "Hall_Lighting_Camera")

    mat_floor = _make_tiled_floor_material(
        "Hall_ConcreteTiles_Mat",
        color_a=(0.16, 0.17, 0.19, 1.0),
        color_b=(0.19, 0.20, 0.22, 1.0),
        mortar_color=(0.09, 0.09, 0.10, 1.0),
        scale=0.6,
        roughness=0.30,
    )
    mat_wall = _make_material("Hall_Wall_Mat", base_color=(0.24, 0.25, 0.28, 1.0), roughness=0.72)
    mat_truss = _make_material("Hall_Truss_Mat", base_color=(0.38, 0.40, 0.43, 1.0), roughness=0.35, metallic=0.85)
    mat_led = _make_material("Hall_LED_Mat", base_color=(1.0, 1.0, 1.0, 1.0), roughness=0.2, emission=(0.95, 0.97, 1.0, 1.0), emission_strength=6.0)
    mat_aisle = _make_carpet_material("Hall_AisleRunner_Mat", base_color=(0.10, 0.11, 0.13, 1.0))
    mat_pad = _make_carpet_material("Stand_Zone_Carpet_Mat", base_color=(0.07, 0.08, 0.10, 1.0))

    # Floor, skylight roof sides & perimeter walls
    _create_box("Hall_Floor", (44.0, 38.0, 0.2), (0.0, 0.0, -0.1), arch_col, mat_floor)
    _create_box("Hall_Roof_SideL", (12.0, 38.0, 0.25), (-16.0, 0.0, 9.5), arch_col, mat_wall)
    _create_box("Hall_Roof_SideR", (12.0, 38.0, 0.25), (16.0, 0.0, 9.5), arch_col, mat_wall)
    _create_box("Hall_Wall_Back", (44.0, 0.4, 9.6), (0.0, 18.0, 4.7), arch_col, mat_wall)
    _create_box("Hall_Wall_Left", (0.4, 38.0, 9.6), (-22.0, 0.0, 4.7), arch_col, mat_wall)
    _create_box("Hall_Wall_Right", (0.4, 38.0, 9.6), (22.0, 0.0, 4.7), arch_col, mat_wall)

    # Structural columns & steel roof trusses
    for y in (-12.0, -4.0, 4.0, 12.0):
        _create_box(f"Hall_Col_L_{int(y)}", (0.55, 0.55, 9.4), (-16.5, y, 4.7), arch_col, mat_truss)
        _create_box(f"Hall_Col_R_{int(y)}", (0.55, 0.55, 9.4), (16.5, y, 4.7), arch_col, mat_truss)
        # Double-chord steel truss
        _create_box(f"Hall_TrussTop_{int(y)}", (34.0, 0.28, 0.22), (0.0, y, 9.1), arch_col, mat_truss)
        _create_box(f"Hall_TrussBot_{int(y)}", (34.0, 0.28, 0.22), (0.0, y, 8.4), arch_col, mat_truss)
        _create_box(f"Hall_LED_{int(y)}", (28.0, 0.16, 0.06), (0.0, y, 8.24), arch_col, mat_led)

    # Central exhibition stand pad & trade-show aisle runners
    _create_box("Central_Stand_Zone", (6.0, 6.0, 0.03), (0.0, 0.0, 0.015), aisle_col, mat_pad)
    _create_box("Aisle_Runner_Front", (4.0, 14.0, 0.015), (0.0, -10.5, 0.008), aisle_col, mat_aisle)
    _create_box("Aisle_Runner_Cross", (28.0, 3.2, 0.015), (0.0, 5.2, 0.008), aisle_col, mat_aisle)

    # Neighboring Booths right beside the central stand (varied corporate brands)
    wood_mat = _make_wood_material("Booth_Wood_Mat")
    metal_mat = _make_material("Booth_Metal_Mat", base_color=(0.65, 0.67, 0.70, 1.0), roughness=0.28, metallic=0.85)
    leaf_mat = _make_material("Booth_PlantLeaf_Mat", base_color=(0.14, 0.34, 0.14, 1.0), roughness=0.55)
    screen_mat = _make_material("Booth_Screen_Mat", base_color=(0.1, 0.2, 0.35, 1.0), roughness=0.15, emission=(0.35, 0.65, 1.0, 1.0), emission_strength=2.5)

    booth_specs = [
        ("Booth_Left_Near", -7.2, 0.2, -math.pi * 0.5, 5.2, 4.2, 3.4, (0.14, 0.26, 0.48, 1.0), (0.5, 0.8, 1.0, 1.0)),
        ("Booth_Right_Near", 7.2, 0.2, math.pi * 0.5, 5.2, 4.2, 3.4, (0.48, 0.14, 0.14, 1.0), (1.0, 0.75, 0.55, 1.0)),
        ("Booth_Back_Left", -6.8, 9.6, 0.0, 5.4, 4.0, 3.6, (0.14, 0.36, 0.24, 1.0), (0.65, 1.0, 0.75, 1.0)),
        ("Booth_Back_Center", 0.0, 9.8, 0.0, 6.0, 4.2, 3.8, (0.18, 0.20, 0.26, 1.0), (1.0, 0.92, 0.75, 1.0)),
        ("Booth_Back_Right", 6.8, 9.6, 0.0, 5.4, 4.0, 3.6, (0.38, 0.22, 0.42, 1.0), (0.95, 0.72, 1.0, 1.0)),
    ]
    for bname, bx, by, yaw, bw, bd, bh, acc_col, glow_col in booth_specs:
        mats = {
            "trim": metal_mat,
            "carpet": _make_carpet_material(f"{bname}_Carpet", base_color=(0.14, 0.15, 0.17, 1.0)),
            "wall": _make_material(f"{bname}_Wall", base_color=(0.82, 0.83, 0.85, 1.0), roughness=0.55),
            "wood": wood_mat,
            "metal": metal_mat,
            "accent": _make_material(f"{bname}_Accent", base_color=acc_col, roughness=0.40),
            "lightbox": _make_material(f"{bname}_Light", base_color=(1.0, 1.0, 1.0, 1.0), roughness=0.2, emission=glow_col, emission_strength=4.5),
            "screen": screen_mat,
            "leaf": leaf_mat,
        }
        _build_neighbor_booth(bname, bx, by, yaw, bw, bd, bh, booths_col, mats)

    # Aisle Wayfinding Totem & Planters
    _create_box("Aisle_Totem_Base", (0.9, 0.45, 2.3), (-3.8, 5.0, 1.15), aisle_col, metal_mat)
    _create_box("Aisle_Totem_Panel", (0.76, 0.48, 1.6), (-3.8, 5.0, 1.35), aisle_col, screen_mat)
    _build_potted_plant("Aisle_Plant_L", -3.8, -3.5, 0.0, aisle_col, metal_mat, leaf_mat)
    _build_potted_plant("Aisle_Plant_R", 3.8, -3.5, 0.0, aisle_col, metal_mat, leaf_mat)

    target = _create_target("Hall_Target", (0.0, 0.0, 1.4), light_col)
    portal = _add_area_light("Hall_Skylight_Portal", (0.0, 0.0, 9.2), 1.0, 18.0, 32.0, 5500.0, None, light_col, is_portal=True)
    portal.rotation_euler = Euler((0.0, 0.0, 0.0), 'XYZ')
    _add_area_light("Hall_Main_Wash", (0.0, -1.0, 8.0), 1800.0, 14.0, 14.0, 5000.0, target, light_col)
    _add_spot_light("Hall_Stand_Spot_Key", (-4.8, -5.2, 7.2), 1400.0, 48.0, 0.45, 4200.0, target, light_col)
    _add_spot_light("Hall_Stand_Spot_Rim", (4.5, 4.5, 6.8), 900.0, 50.0, 0.50, 5800.0, target, light_col)
    _add_camera("Hall_Camera", (-5.5, -9.5, 1.85), 28.0, target, scene, light_col)


def _build_mall_retail(scene, col):
    arch_col = _make_subcollection(col, "Mall_Architecture")
    props_col = _make_subcollection(col, "Mall_Retail_Props")
    light_col = _make_subcollection(col, "Mall_Lighting_Camera")

    mat_tile = _make_tiled_floor_material(
        "Mall_Terrazzo_Mat",
        color_a=(0.42, 0.40, 0.37, 1.0),
        color_b=(0.36, 0.35, 0.33, 1.0),
        mortar_color=(0.22, 0.21, 0.20, 1.0),
        scale=0.9,
        roughness=0.20,
    )
    mat_wall = _make_material("Mall_Wall_Mat", base_color=(0.76, 0.74, 0.70, 1.0), roughness=0.58)
    mat_wood = _make_wood_material("Mall_OakWood_Mat")
    mat_metal = _make_material("Mall_BrushedAlum_Mat", base_color=(0.70, 0.72, 0.75, 1.0), roughness=0.26, metallic=0.88)
    mat_glass = _make_glass_material("Mall_Glass_Mat")
    mat_podium = _make_material("Mall_Podium_Mat", base_color=(0.86, 0.86, 0.88, 1.0), roughness=0.24)
    mat_led = _make_material("Mall_Ceiling_LED_Mat", base_color=(1.0, 1.0, 1.0, 1.0), roughness=0.2, emission=(1.0, 0.96, 0.90, 1.0), emission_strength=4.5)
    mat_leaf = _make_material("Mall_PlantLeaf_Mat", base_color=(0.15, 0.36, 0.15, 1.0), roughness=0.52)

    # Mall floor, mezzanine balconies & atrium skylight
    _create_box("Mall_Floor", (30.0, 30.0, 0.2), (0.0, 0.0, -0.1), arch_col, mat_tile)
    _create_box("Mall_Roof_SideL", (8.5, 30.0, 0.25), (-10.75, 0.0, 7.2), arch_col, mat_wall)
    _create_box("Mall_Roof_SideR", (8.5, 30.0, 0.25), (10.75, 0.0, 7.2), arch_col, mat_wall)
    _create_box("Mall_Wall_Back", (30.0, 0.4, 7.4), (0.0, 14.5, 3.6), arch_col, mat_wall)
    _create_box("Mall_Wall_Left", (0.4, 30.0, 7.4), (-14.8, 0.0, 3.6), arch_col, mat_wall)
    _create_box("Mall_Wall_Right", (0.4, 30.0, 7.4), (14.8, 0.0, 3.6), arch_col, mat_wall)

    # Upper Mezzanine Balcony + Glass Balustrade & Metal Handrail (z = 3.8m)
    for side, sx, rail_x in (("L", -11.8, -8.9), ("R", 11.8, 8.9)):
        _create_box(f"Mall_Mezzanine_{side}", (6.0, 28.0, 0.28), (sx, 0.0, 3.8), arch_col, mat_wall)
        glass = _create_box(f"Mall_Balustrade_{side}", (0.04, 28.0, 1.05), (rail_x, 0.0, 4.45), arch_col, mat_glass)
        glass.visible_shadow = False
        _create_box(f"Mall_Handrail_{side}", (0.08, 28.0, 0.06), (rail_x, 0.0, 5.0), arch_col, mat_metal)

    # Back Mezzanine Balcony
    _create_box("Mall_Mezzanine_Back", (29.0, 4.5, 0.28), (0.0, 12.2, 3.8), arch_col, mat_wall)
    b_glass = _create_box("Mall_Balustrade_Back", (18.0, 0.04, 1.05), (0.0, 10.0, 4.45), arch_col, mat_glass)
    b_glass.visible_shadow = False
    _create_box("Mall_Handrail_Back", (18.0, 0.08, 0.06), (0.0, 10.0, 5.0), arch_col, mat_metal)

    # Structural Atrium Columns (wood + brushed aluminum trim)
    for y in (-6.0, 2.0, 10.0):
        for side, cx in (("L", -8.8), ("R", 8.8)):
            _create_cylinder(f"Mall_Col_{side}_{int(y)}", 0.32, 7.2, 16, (cx, y, 3.6), arch_col, mat_wood)
            _create_cylinder(f"Mall_ColBase_{side}_{int(y)}", 0.36, 0.25, 16, (cx, y, 0.125), arch_col, mat_metal)

    # Storefront Glass Windows & Brand Lightbox Facades along the mall gallery
    store_colors = [
        ("Fashion", (0.95, 0.88, 0.78, 1.0)),
        ("Tech", (0.55, 0.82, 1.0, 1.0)),
        ("Beauty", (1.0, 0.72, 0.85, 1.0)),
    ]
    for idx, (sname, scol) in enumerate(store_colors):
        sy = -3.0 + idx * 6.0
        s_light = _make_material(f"Store_Sign_{sname}", base_color=(1.0, 1.0, 1.0, 1.0), roughness=0.2, emission=scol, emission_strength=4.0)
        for side, wx, sign_x in (("L", -11.2, -9.8), ("R", 11.2, 9.8)):
            win = _create_box(f"Store_{sname}_{side}_Glass", (0.06, 5.2, 3.2), (wx, sy, 1.6), arch_col, mat_glass)
            win.visible_shadow = False
            _create_box(f"Store_{sname}_{side}_Sign", (0.18, 4.6, 0.65), (sign_x, sy, 3.35), arch_col, s_light)

    # Overhead Atrium Skylight Beams & Ceiling LED Panels
    for y in (-4.0, 0.0, 4.0, 8.0):
        _create_box(f"Mall_SkylightBeam_{int(y)}", (14.0, 0.22, 0.35), (0.0, y, 7.1), arch_col, mat_metal)
        _create_box(f"Mall_LightPanel_{int(y)}", (11.0, 0.32, 0.06), (0.0, y, 6.88), arch_col, mat_led)

    # Central Theatralization Podium with brushed metal trim
    _create_box("Theatralisation_Podium", (2.6, 2.6, 0.08), (0.0, 0.0, 0.04), props_col, mat_podium)
    _create_box("Theatralisation_Trim", (2.68, 2.68, 0.04), (0.0, 0.0, 0.02), props_col, mat_metal)

    # Supermarket / Retail Gondolas with multi-tier shelves & varied products
    prod_mats = [
        _make_material("Retail_Prod_Red", base_color=(0.72, 0.16, 0.14, 1.0), roughness=0.38),
        _make_material("Retail_Prod_Blue", base_color=(0.14, 0.42, 0.72, 1.0), roughness=0.35),
        _make_material("Retail_Prod_Gold", base_color=(0.82, 0.64, 0.18, 1.0), roughness=0.35),
    ]
    for side, sx in (("Left", -5.8), ("Right", 5.8)):
        _create_box(f"Gondola_{side}_Base", (1.1, 7.6, 0.18), (sx, 2.0, 0.09), props_col, mat_metal)
        _create_box(f"Gondola_{side}_Spine", (0.12, 7.6, 1.95), (sx, 2.0, 1.05), props_col, mat_metal)
        for tier_idx, tz in enumerate((0.52, 1.02, 1.52)):
            _create_box(f"Gondola_{side}_Shelf_{tier_idx}", (0.95, 7.5, 0.04), (sx, 2.0, tz), props_col, mat_metal)
            for seg in range(5):
                py = -1.0 + seg * 1.5
                p_mat = prod_mats[(tier_idx + seg) % len(prod_mats)]
                _create_box(f"Gondola_{side}_Goods_{tier_idx}_{seg}", (0.78, 1.25, 0.30), (sx, py, tz + 0.17), props_col, p_mat)

    # Mall Benches & Planters
    for side, bx in (("L", -3.8), ("R", 3.8)):
        _create_box(f"Mall_BenchTop_{side}", (0.6, 2.0, 0.08), (bx, 5.5, 0.44), props_col, mat_wood)
        _create_box(f"Mall_BenchLegA_{side}", (0.5, 0.12, 0.40), (bx, 4.7, 0.20), props_col, mat_metal)
        _create_box(f"Mall_BenchLegB_{side}", (0.5, 0.12, 0.40), (bx, 6.3, 0.20), props_col, mat_metal)
        _build_potted_plant(f"Mall_Plant_{side}", bx, -3.2, 0.0, props_col, mat_metal, mat_leaf)

    target = _create_target("Mall_Target", (0.0, 0.0, 1.0), light_col)
    portal = _add_area_light("Mall_Atrium_Portal", (0.0, 0.0, 7.0), 1.0, 13.0, 26.0, 5200.0, None, light_col, is_portal=True)
    portal.rotation_euler = Euler((0.0, 0.0, 0.0), 'XYZ')
    _add_area_light("Mall_Ceiling_Wash", (0.0, 0.0, 6.4), 1100.0, 10.0, 10.0, 4800.0, target, light_col)
    _add_spot_light("Mall_Accent_Spot_Key", (-3.2, -3.6, 5.2), 1100.0, 42.0, 0.4, 4000.0, target, light_col)
    _add_spot_light("Mall_Accent_Spot_Rim", (3.0, 3.2, 5.0), 700.0, 45.0, 0.45, 5600.0, target, light_col)
    _add_camera("Mall_Camera", (2.8, -5.8, 1.65), 35.0, target, scene, light_col)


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

    configure_fast_hq_cycles(scene, max_samples=50, exposure=preset.get("exposure", 0.0))
    configure_studio_compositor(
        scene,
        glare_threshold=preset["comp_glare_threshold"],
        glare_strength=preset["comp_glare_strength"],
    )

    if context.screen is not None:
        for area in context.screen.areas:
            if area.type == 'VIEW_3D':
                for space in area.spaces:
                    if space.type == 'VIEW_3D':
                        space.shading.use_compositor = 'DISABLED'
                        if space.region_3d is not None:
                            space.region_3d.view_perspective = 'CAMERA'

    return hdri_loaded
