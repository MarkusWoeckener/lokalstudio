"""Local procedural material library and camera-relative lighting for Blender."""

import argparse
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scene_names import matches
from material_library import ASSETS, canonical, catalog


RECIPES = ("limestone", "oak", "bronze", "glass", "ceramic", "painted_iron")
RIGS = ("weich", "streiflicht", "gegenlicht")


def texture_material(args):
    import bpy

    material = bpy.data.materials.new("Studio · " + args.albedo.stem)
    material.use_nodes = True
    tree = material.node_tree
    shader = tree.nodes.get("Principled BSDF")
    uv = tree.nodes.new("ShaderNodeTexCoord")
    mapping = tree.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (args.tiling, args.tiling, 1)
    tree.links.new(uv.outputs["UV"], mapping.inputs["Vector"])
    uv.location, mapping.location, shader.location = (-870, 0), (-650, 0), (280, 0)
    tree.nodes.get("Material Output").location = (600, 0)
    entries = [
        (args.albedo, "Base Color"),
        (args.roughness_map, "Roughness"),
        (args.metal_map, "Metallic"),
        (args.orm_map, "ORM"),
        (args.normal_map, "Normal"),
    ]
    for i, (path, slot) in enumerate(entries):
        if path is None:
            continue
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.location = (-385, 260 - 270 * i)
        tex.image = bpy.data.images.load(
            str(path.resolve(strict=True)), check_existing=False
        )
        tex.image.colorspace_settings.name = (
            "sRGB" if slot == "Base Color" else "Non-Color"
        )
        tex.image.pack()
        tree.links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
        output = tex.outputs["Color"]
        if slot == "ORM":
            channels = tree.nodes.new("ShaderNodeSeparateColor")
            channels.location = (-105, tex.location.y)
            tree.links.new(output, channels.inputs["Color"])
            tree.links.new(channels.outputs["Green"], shader.inputs["Roughness"])
            tree.links.new(channels.outputs["Blue"], shader.inputs["Metallic"])
            continue
        if slot == "Normal":
            if args.normal_convention == "directx":
                flip = tree.nodes.new("ShaderNodeVectorMath")
                flip.operation = "MULTIPLY_ADD"
                flip.label = "DirectX to OpenGL"
                flip.location = (-105, tex.location.y)
                flip.inputs[1].default_value = (1, -1, 1)
                flip.inputs[2].default_value = (0, 1, 0)
                tree.links.new(output, flip.inputs[0])
                output = flip.outputs["Vector"]
            normal = tree.nodes.new("ShaderNodeNormalMap")
            normal.location = (85, tex.location.y)
            tree.links.new(output, normal.inputs["Color"])
            output = normal.outputs["Normal"]
        tree.links.new(output, shader.inputs[slot])
    return material


def native_materials():
    return {key: info for key, info in catalog().items() if info.get("blender_asset")}


def make_material(name, wear=0.32):
    import bpy

    if name in native_materials():
        return load_material_asset(name)
    mat = bpy.data.materials.new("Studio · " + name)
    mat.use_nodes = True
    graph = mat.node_tree
    bsdf = graph.nodes.get("Principled BSDF")

    def node(kind, label, x, y):
        obj = graph.nodes.new(kind)
        obj.label, obj.location = label, (x, y)
        return obj

    def connect(output, target):
        graph.links.new(output, target)

    def ramp(label, output, positions, colors, x, y):
        obj = node("ShaderNodeValToRGB", label, x, y)
        stops = obj.color_ramp.elements
        for i, (pos, color) in enumerate(zip(positions, colors)):
            stop = stops[i] if i < 2 else stops.new(pos)
            stop.position, stop.color = pos, (*color, 1)
        connect(output, obj.inputs["Fac"])
        return obj.outputs["Color"]

    palettes = {
        "limestone": ((0.29, 0.22, 0.15), (0.75, 0.62, 0.43), 0.62, 0.86),
        "oak": ((0.055, 0.016, 0.005), (0.48, 0.21, 0.058), 0.28, 0.52),
        "bronze": ((0.35, 0.15, 0.041), (0.042, 0.17, 0.123), 0.22, 0.69),
        "glass": ((0.84, 0.96, 0.98), (0.84, 0.96, 0.98), 0.03, 0.03),
        "ceramic": ((0.009, 0.11, 0.18), (0.025, 0.34, 0.44), 0.13, 0.23),
        "painted_iron": ((0.33, 0.034, 0.018), (0.18, 0.15, 0.13), 0.24, 0.53),
    }
    low, high, smooth, rough = palettes[name]
    mat.diffuse_color = (*low, 1)
    if name == "glass":
        for socket, value in (
            ("Base Color", (*low, 1)),
            ("IOR", 1.48),
            ("Transmission Weight", 1),
            ("Roughness", smooth),
        ):
            bsdf.inputs[socket].default_value = value
        return mat
    tex = node("ShaderNodeTexCoord", "Object coordinates", -980, 80)
    coords = tex.outputs["Generated"]

    def noise(label, scale, detail, loc, vector):
        n = node("ShaderNodeTexNoise", label, *loc)
        connect(vector, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        return n.outputs["Fac"]

    if name == "oak":
        grain = node("ShaderNodeVectorMath", "Grain along X", -780, 160)
        grain.operation = "MULTIPLY"
        connect(coords, grain.inputs[0])
        grain.inputs[1].default_value = (1, 12, 18)
        pattern = noise("Lengthwise grain", 3.1, 2.6, (-570, 210), grain.outputs[0])
        relief = pattern
    else:
        pattern = noise("Distribution", 5, 3.5, (-680, 270), coords)
        relief = noise(
            "Granularity", 105 if name == "limestone" else 72, 2, (-640, -250), coords
        )
    stops = (0.27, 0.72)
    if name in ("bronze", "painted_iron"):
        # The variation is a layer mask shared by colour, roughness and metalness.
        threshold = 0.93 - 0.78 * wear
        stops = (threshold, min(1.0, threshold + 0.085))
    mask = ramp(
        "Layer boundary / grain", pattern, stops, [(0, 0, 0), (1, 1, 1)], -385, 270
    )
    color = ramp("Surface color", mask, (0, 1), (low, high), -105, 330)
    connect(color, bsdf.inputs["Base Color"])
    connect(
        ramp("Micro-roughness", mask, (0, 1), [(smooth,) * 3, (rough,) * 3], -105, 70),
        bsdf.inputs["Roughness"],
    )
    if name in ("bronze", "painted_iron"):
        metals = (1, 0) if name == "bronze" else (0, 1)
        connect(
            ramp(
                "Exposed metal",
                mask,
                (0, 1),
                [(m, m, m) for m in metals],
                -105,
                -130,
            ),
            bsdf.inputs["Metallic"],
        )
    if name == "ceramic":
        bsdf.inputs["Coat Weight"].default_value = 0.85
        bsdf.inputs["Coat Roughness"].default_value = 0.09
    bump = node("ShaderNodeBump", "Fine relief", -105, -360)
    bump.inputs["Strength"].default_value = 0.20 if name == "limestone" else 0.11
    bump.inputs["Distance"].default_value = 0.009 if name != "ceramic" else 0.002
    connect(relief, bump.inputs["Height"])
    connect(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.location = (220, 220)
    graph.nodes.get("Material Output").location = (560, 220)
    return mat


def load_material_asset(name):
    import bpy

    path = ASSETS / (name + ".blend")
    with bpy.data.libraries.load(str(path), link=False) as (source, target):
        material_name = "Lokalstudio · " + name
        if material_name not in source.materials:
            raise ValueError("Material missing from the library: " + material_name)
        target.materials = [material_name]
    return target.materials[0]


def studio_rig(scene, objects, style):
    import bpy
    from mathutils import Vector

    points = [obj.matrix_world @ Vector(v) for obj in objects for v in obj.bound_box]
    lo = Vector([min(p[i] for p in points) for i in range(3)])
    hi = Vector([max(p[i] for p in points) for i in range(3)])
    center, span = (lo + hi) / 2, max((hi - lo).length * 0.5, 0.02)
    if not scene.camera:
        raise ValueError(
            "Camera-relative studio lighting requires an active camera."
        )
    basis = scene.camera.matrix_world.to_quaternion()
    for old in scene.objects:
        if old.type == "LIGHT":
            old.hide_render = True
    setups = {
        "weich": [
            ((-1.0, 1.35, 1.7), 2.0, 220),
            ((1.5, 0.65, 0.6), 1.5, 95),
            ((0.45, 1.2, -1), 1.0, 240),
        ],
        "streiflicht": [
            ((-2.0, 0.5, 0.1), 0.55, 310),
            ((1, 0.45, 1.5), 1.8, 35),
            ((1, 1, -0.65), 0.7, 100),
        ],
        "gegenlicht": [
            ((-1.3, 0.75, -1), 1.0, 310),
            ((1, 1.3, -0.8), 0.8, 240),
            ((0, 0, 1.6), 2.0, 45),
        ],
    }
    for label, (offset, size, power) in zip(
        ("Key light", "Fill light", "Rim light"), setups[style]
    ):
        data = bpy.data.lights.new(label, "AREA")
        data.shape, data.size, data.energy = "DISK", size * span, power * span * span
        obj = bpy.data.objects.new(label, data)
        scene.collection.objects.link(obj)
        obj.location = center + basis @ (span * Vector(offset))
        obj.rotation_euler = (center - obj.location).to_track_quat("-Z", "Y").to_euler()
    world = bpy.data.worlds.new("Studio room")
    world.use_nodes = True
    world.node_tree.nodes.get("Background").inputs["Color"].default_value = (
        0.32,
        0.36,
        0.43,
        1,
    )
    world.node_tree.nodes.get("Background").inputs["Strength"].default_value = 0.24
    scene.world = world


def environment(scene, path, strength, rotation, color_space):
    import bpy

    world = bpy.data.worlds.new("Studio · " + path.stem)
    world.use_nodes = True
    tree = world.node_tree
    texture = tree.nodes.new("ShaderNodeTexEnvironment")
    texture.image = bpy.data.images.load(
        str(path.resolve(strict=True)), check_existing=False
    )
    texture.image.colorspace_settings.name = color_space
    texture.image.pack()
    coords = tree.nodes.new("ShaderNodeTexCoord")
    mapping = tree.nodes.new("ShaderNodeMapping")
    mapping.inputs["Rotation"].default_value[2] = math.radians(rotation)
    tree.links.new(coords.outputs["Generated"], mapping.inputs["Vector"])
    tree.links.new(mapping.outputs["Vector"], texture.inputs["Vector"])
    bg = tree.nodes.get("Background")
    tree.links.new(texture.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    scene.world = world


def swatches():
    import bpy
    from mathutils import Vector

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"

    def matte(name, color):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes.get("Principled BSDF")
        b.inputs["Base Color"].default_value = (*color, 1)
        b.inputs["Roughness"].default_value = 0.76
        return m

    def box(name, center, scale, mat):
        bpy.ops.mesh.primitive_cube_add(size=1, location=center)
        o = bpy.context.object
        o.name, o.dimensions = name, scale
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        o.data.materials.append(mat)
        bevel = o.modifiers.new("Edge bevel", "BEVEL")
        bevel.width, bevel.segments = 0.024, 3
        o.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")

    wall = matte("Backdrop", (0.046, 0.064, 0.078))
    shelf = matte("Shelf", (0.13, 0.16, 0.18))
    box("Back wall", (0, 1.25, 1.5), (9, 0.25, 5.5), wall)
    for z in (0, 1.60):
        box("Shelf", (0, 0.13, z - 0.08), (5.75, 1.75, 0.16), shelf)
    objects = []
    for i, name in enumerate(RECIPES):
        x, z = ((i % 3) - 1) * 1.8, 2.24 if i < 3 else 0.64
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=64, ring_count=32, radius=0.64, location=(x, 0, z)
        )
        obj = bpy.context.object
        obj.name = f"Sample-{i + 1}-{name}"
        for face in obj.data.polygons:
            face.use_smooth = True
        obj.data.materials.append(make_material(name))
        objects.append(obj)
    # A light stripe behind the transparent sample gives refraction a visible reference.
    box(
        "Line behind glass",
        (-1.83, 1.07, 0.7),
        (0.13, 0.08, 1.50),
        matte("Chalk", (0.64, 0.58, 0.46)),
    )
    bpy.ops.object.camera_add(location=(0, -9.5, 3.0))
    camera = bpy.context.object
    camera.rotation_euler = (
        (Vector((0, 0, 1.42)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    )
    camera.data.type, camera.data.ortho_scale = "ORTHO", 5.85
    scene.camera = camera
    scene.render.engine = "CYCLES"
    scene.cycles.device, scene.cycles.samples, scene.cycles.use_denoising = (
        "CPU",
        32,
        True,
    )
    (
        scene.render.resolution_x,
        scene.render.resolution_y,
        scene.render.resolution_percentage,
    ) = 900, 560, 100
    scene.frame_end = 1
    bpy.context.view_layer.update()
    return objects


def main():
    in_blender = "--" in sys.argv and "bpy" in sys.modules
    p = argparse.ArgumentParser(description=__doc__)
    subs = p.add_subparsers(dest="mode", required=True)
    demo = subs.add_parser(
        "swatches", help="Create an editable material test scene"
    )
    apply = subs.add_parser(
        "apply", help="Change the material or lighting in a copy of the scene"
    )
    apply.add_argument("source", type=Path)
    apply.add_argument(
        "--object",
        required=True,
        action="append",
        help="Object name or glob pattern (repeatable)",
    )
    source = apply.add_mutually_exclusive_group()
    source.add_argument("--material", type=canonical, choices=(*RECIPES, *native_materials()),
                        help="Material identifier; legacy German identifiers are accepted")
    source.add_argument(
        "--albedo", type=Path, help="Local color image for a UV material"
    )
    source.add_argument(
        "--photo", type=Path,
        help="material.json written by material_photo.py; keeps the photo's real-world tile size",
    )
    apply.add_argument("--roughness-map", type=Path)
    apply.add_argument("--metal-map", type=Path)
    apply.add_argument("--orm-map", type=Path, help="Packed data map: green = roughness, blue = metallic")
    apply.add_argument("--normal-map", type=Path, help="Tangent-space normal map")
    apply.add_argument("--normal-convention", choices=("opengl", "directx"),
                       help="Normal map Y axis: opengl (+Y, default) or directx (-Y)")
    apply.add_argument("--tiling", type=float, default=1)
    apply.add_argument("--wear", type=float, default=0.32)
    for sub in (demo, apply):
        sub.add_argument("output", type=Path)
        sub.add_argument("--rig", choices=RIGS, metavar="{soft,raking,rim}",
                         type=lambda name: {"soft":"weich", "raking":"streiflicht", "rim":"gegenlicht"}.get(name, name))
        sub.add_argument(
            "--exposure", type=float, help="Absolute exposure in stops"
        )
        sub.add_argument(
            "--environment",
            type=Path,
            help="Local equirectangular HDR/EXR panorama",
        )
        sub.add_argument("--env-strength", type=float, default=1)
        sub.add_argument("--env-space", default="Linear Rec.709", help="OCIO input color space of the panorama")
        sub.add_argument(
            "--env-rotation", type=float, default=0, help="Panorama rotation in degrees"
        )
    argv = sys.argv[sys.argv.index("--") + 1 :] if in_blender else sys.argv[1:]
    a = p.parse_args(argv)
    dest = a.output.resolve()
    if dest.exists() or dest.suffix.lower() != ".blend":
        p.error("Choose a new .blend file for output.")
    if a.mode == "apply":
        if not 0 <= a.wear <= 1 or not (
            a.material or a.albedo or a.photo or a.rig or a.environment or a.exposure is not None
        ):
            p.error(
                "Select a material, image texture, lighting or exposure. Use a layer fraction between 0 and 1."
            )
        if (
            a.normal_map or a.metal_map or a.roughness_map or a.orm_map or a.tiling != 1
        ) and not a.albedo:
            p.error("A texture set requires --albedo.")
        if a.orm_map and (a.roughness_map or a.metal_map):
            p.error("Choose --orm-map or separate --roughness-map and --metal-map inputs.")
        if a.normal_convention and not a.normal_map:
            p.error("--normal-convention requires --normal-map.")
        if not math.isfinite(a.tiling) or a.tiling <= 0:
            p.error("--tiling must be positive.")
    if a.exposure is not None and (
        not math.isfinite(a.exposure) or abs(a.exposure) > 32
    ):
        p.error("Exposure must be between -32 and 32 EV.")
    if not math.isfinite(a.env_rotation) or not 0 <= a.env_strength <= 10000:
        p.error("Check the environment light strength and angle.")
    if (a.env_strength != 1 or a.env_rotation != 0) and not a.environment:
        p.error("Panorama rotation and strength require --environment.")
    if not in_blender:
        from studio import run_blender

        run_blender("look.py", argv, a.source if a.mode == "apply" else None)
        return
    import bpy

    if a.mode == "swatches":
        targets = swatches()
    else:
        targets = [
            o
            for o in bpy.context.scene.objects
            if o.type == "MESH" and any(matches(o.name, pat) for pat in a.object)
        ]
        if not targets:
            p.error("No matching mesh found.")
        if a.material or a.albedo or a.photo:
            needs_uv = a.albedo or native_materials().get(a.material, {}).get("needs_uv")
            if needs_uv and any(not o.data.uv_layers.active for o in targets):
                p.error("Each selected mesh needs a UV layout for image textures.")
            if a.photo:
                from material_photo import build_material

                mat = build_material(a.photo)
            else:
                mat = texture_material(a) if a.albedo else make_material(a.material, a.wear)
            for o in targets:
                if o.data.users > 1:
                    o.data = o.data.copy()
                o.data.materials.clear()
                o.data.materials.append(mat)
                o.material_slots[0].link = "DATA"
    if a.rig or a.mode == "swatches":
        studio_rig(bpy.context.scene, targets, a.rig or "weich")
    if a.environment:
        environment(bpy.context.scene, a.environment, a.env_strength, a.env_rotation, a.env_space)
    if a.exposure is not None:
        bpy.context.scene.view_settings.exposure = a.exposure
    dest.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(dest), relative_remap=True)


if __name__ == "__main__":
    main()
