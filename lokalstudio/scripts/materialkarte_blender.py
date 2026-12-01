"""Build textured sample geometry and export the same UV/material definition as GLB."""

import sys, json, math
from pathlib import Path
import bpy
from mathutils import Vector

out = Path(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
m = bpy.data.materials.new("Lokalstudio Atlas")
m.use_nodes = True
nt = m.node_tree
bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
for name, key in [("farbe", "Base Color"), ("rauheit", "Roughness"), ("emission", "Emission Color")]:
    n = nt.nodes.new("ShaderNodeTexImage")
    n.image = bpy.data.images.load(str(out / (name + ".png")))
    if name == "rauheit":
        n.image.colorspace_settings.name = "Non-Color"
    n.image.pack()
    nt.links.new(n.outputs["Color"], bs.inputs[key])
bs.inputs["Emission Strength"].default_value = 0.7
for i, f in enumerate(json.loads((out / "atlas.json").read_text())["felder"]):
    bpy.ops.mesh.primitive_plane_add(location=((i % 3 - 1) * 1.1, (0.5 - i // 3) * 1.1, 0), size=1)
    obj = bpy.context.object
    obj.name = f["name"]
    obj.data.materials.append(m)
    a, b, c, d = f["uv"]
    for v in obj.data.uv_layers.active.data:
        x, y = v.uv
        v.uv = (a + (c - a) * x, b + (d - b) * y)
bpy.ops.export_scene.gltf(filepath=str(out / "materialien.glb"), export_format="GLB")
s.render.engine = "CYCLES"
s.cycles.samples = 4
bpy.ops.object.camera_add(location=(0, 0, 5))
s.camera = bpy.context.object
s.camera.rotation_euler = (0, 0, 0)
s.camera.data.type = "ORTHO"
s.camera.data.ortho_scale = 3.6
bpy.ops.object.light_add(type="AREA", location=(-1, -1, 3))
lamp = bpy.context.object
lamp.rotation_euler = (-lamp.location).to_track_quat("-Z", "Y").to_euler()
lamp.data.energy = 250
lamp.data.shape = "DISK"
lamp.data.size = 4
s.render.resolution_x = 480
s.render.resolution_y = 320
s.render.resolution_percentage = 100
s.render.filepath = "//materialien.png"
bpy.ops.wm.save_as_mainfile(filepath=str(out / "materialien.blend"), compress=True)
s.render.filepath = str(out / "materialien.png")
bpy.ops.render.render(write_still=True)
