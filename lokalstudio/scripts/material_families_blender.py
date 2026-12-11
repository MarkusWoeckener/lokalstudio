"""Internal Blender material construction from the canonical offline web texture set."""

import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan_fields import plan_fields
from look import load_material_asset
from material_library import canonical

action, dest, library, *extra = sys.argv[sys.argv.index("--") + 1 :]
out, library = Path(dest), Path(library)
palette = json.loads((library / "materials.json").read_text("utf8"))
cache = {}
if action == "sample":
    bpy.ops.wm.read_factory_settings(use_empty=True)


def material(name):
    if name in cache:
        return cache[name]
    spec = palette[name]
    if action == "assign" and spec.get("blender_asset"):
        cache[name] = load_material_asset(name)
        return cache[name]
    mat = bpy.data.materials.new("Lokalstudio · " + name)
    mat.use_nodes = True
    mat.asset_mark()
    nodes = mat.node_tree.nodes
    link = mat.node_tree.links.new
    bs = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")

    def texture(suffix, srgb):
        node = nodes.new("ShaderNodeTexImage")
        image = bpy.data.images.load(str(library / "material-maps" / f"{name}-{suffix}.png"))
        image.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
        image.pack()
        node.image = image
        return node.outputs["Color"]

    link(texture("color", True), bs.inputs["Base Color"])
    channels = nodes.new("ShaderNodeSeparateColor")
    link(texture("orm", False), channels.inputs["Color"])
    for channel, socket in (("Green", "Roughness"), ("Blue", "Metallic")):
        link(channels.outputs[channel], bs.inputs[socket])
    normal = nodes.new("ShaderNodeNormalMap")
    link(texture("normal", False), normal.inputs["Color"])
    link(normal.outputs["Normal"], bs.inputs["Normal"])
    bs.inputs["IOR"].default_value = spec.get("ior", 1.5)
    bs.inputs["Coat Weight"].default_value = spec.get("clearcoat", 0)
    bs.inputs["Transmission Weight"].default_value = spec.get("transmission", 0)
    if spec.get("emission"):
        link(texture("emission", True), bs.inputs["Emission Color"])
        bs.inputs["Emission Strength"].default_value = spec["emission"]
    cache[name] = mat
    return mat


s = bpy.context.scene
if action == "sample":
    rows = (len(palette) + 5) // 6
    native_samples = []
    for i, name in enumerate(palette):
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=32, ring_count=16, radius=0.46, location=((i % 6 - 2.5) * 1.12, ((rows - 1) / 2 - i // 6) * 1.12, 0)
        )
        mesh = bpy.context.object
        mesh.name = name
        bpy.ops.object.shade_smooth()
        mesh.data.materials.append(material(name))
        if palette[name].get("blender_asset"):
            native_samples.append((mesh, name))
    bpy.ops.export_scene.gltf(filepath=str(out / "materials.glb"), export_format="GLB")
    for mesh, name in native_samples:
        portable = cache[name]
        portable.name += " · PBR"
        cache[name] = load_material_asset(name)
        mesh.data.materials[0] = cache[name]
        bpy.data.materials.remove(portable)
    s.world = bpy.data.worlds.new("Studio light")
    s.world.use_nodes = True
    bg = s.world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.40, 0.40, 0.40, 1)
    bpy.ops.object.camera_add(location=(0, 0, 7))
    s.camera = bpy.context.object
    s.camera.rotation_euler = (0, 0, 0)
    s.camera.data.type = "ORTHO"
    s.camera.data.ortho_scale = max(7, rows * 1.12 + 0.30)
    bpy.ops.object.light_add(type="AREA", location=(-2, -1, 3))
    light = bpy.context.object
    light.rotation_euler = (-light.location).to_track_quat("-Z", "Y").to_euler()
    light.data.energy = 480
    light.data.shape = "DISK"
    light.data.size = 4
    s.render.engine = "CYCLES"
    s.cycles.samples = 6
    s.render.resolution_x = 660
    s.render.resolution_y = max(350, round(rows * 1.12 * 660 / 7) + 28)
    s.render.resolution_percentage = 100
    s.render.filepath = "//materials.png"
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "materials.blend"), compress=True)
    s.render.filepath = str(out / "materials.png")
    bpy.ops.render.render(write_still=True)
else:
    plan = plan_fields(json.loads(Path(extra[0]).read_text("utf-8-sig")), 'material')
    if not plan:
        raise ValueError("Provide at least one material assignment.")
    used = set()
    for row in plan:
        obj = s.objects.get(row["objekt"])
        slot = row.get("slot", 0)
        if not obj or obj.type != "MESH":
            raise ValueError("Missing mesh: " + row["objekt"])
        row["material"] = canonical(row["material"], palette)
        spec = palette[row["material"]]
        if not obj.data.uv_layers.active and (spec.get("needs_uv") or not spec.get("blender_asset")):
            raise ValueError("Missing UV map: " + obj.name)
        if not isinstance(slot, int) or slot < 0 or slot >= max(1, len(obj.material_slots)):
            raise ValueError("Invalid material slot")
        if (obj.name, slot) in used:
            raise ValueError("Duplicate assignment: " + obj.name)
        used.add((obj.name, slot))
        mat = material(row["material"])
        if not obj.material_slots:
            if obj.data.users > 1:
                obj.data = obj.data.copy()
            obj.data.materials.append(mat)
        else:
            obj.material_slots[slot].link = "OBJECT"
            obj.material_slots[slot].material = mat
    bpy.ops.file.make_paths_absolute()
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "scene.blend"), compress=True)
(out / "report.json").write_text(
    json.dumps(
        dict(
            materials=list(cache),
            assigned=plan if action == "assign" else [],
            packed_maps=sum(len(i.packed_files) for i in bpy.data.images),
        ),
        ensure_ascii=False,
        indent=2,
    ),
    "utf8",
)
