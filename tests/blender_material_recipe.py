"""Build a recipe material and use it in Blender and in a reimported GLB without node work."""
from pathlib import Path
import json
import subprocess
import sys

import bpy

python, skill, project = sys.argv[sys.argv.index("--") + 1 :][:3]
skill, project = Path(skill), Path(project)
project.mkdir(parents=True, exist_ok=True)
run = [python, str(skill / "scripts/run_tool.py"), "material-recipe"]
subprocess.run([*run, "new", "worn_brass", str(project / "brass.json")], check=True)
subprocess.run([*run, "build", str(project / "brass.json"), str(project / "brass"), "--size", "512"], check=True)
description = json.loads((project / "brass/material.json").read_text("utf8"))
assert description["blender"] == "material.blend" and description["tile_size_m"] == 0.2, description

bpy.ops.wm.open_mainfile(filepath=str(project / "brass/material.blend"))
material = bpy.data.materials["Lokalstudio · worn_brass"]
assert material.asset_data is not None
assert abs(material["lokalstudio_tile_size_m"] - 0.2) < 1e-9
images = [node.image for node in material.node_tree.nodes if node.type == "TEX_IMAGE"]
assert len(images) == 3 and all(image.packed_file for image in images), images
assert {image.colorspace_settings.name for image in images} == {"sRGB", "Non-Color"}

bpy.ops.mesh.primitive_cube_add(size=0.2)
cube = bpy.context.object
cube.data.materials.append(material)
scene = bpy.context.scene
bpy.ops.object.camera_add(location=(0.35, -0.35, 0.3))
scene.camera = bpy.context.object
scene.camera.rotation_euler = (cube.location - scene.camera.location).to_track_quat("-Z", "Y").to_euler()
bpy.ops.object.light_add(type="SUN", rotation=(0.8, 0.2, 0.6))
bpy.context.object.data.energy = 4
scene.render.engine = "CYCLES"
scene.cycles.samples = 4
scene.render.resolution_x = scene.render.resolution_y = 64
scene.render.filepath = str(project / "brass-render.png")
bpy.ops.render.render(write_still=True)
render = bpy.data.images.load(str(project / "brass-render.png"))
pixels = list(render.pixels)
reds = pixels[0::4]
assert max(reds) - min(reds) > 0.05, "The rendered cube shows no shading or texture."

glb = project / "brass.glb"
bpy.ops.object.select_all(action="DESELECT")
cube.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", use_selection=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(glb))
imported = bpy.data.materials["Lokalstudio · worn_brass"]
kinds = {link.to_socket.name for link in imported.node_tree.links
         if link.from_node.type in ("TEX_IMAGE", "NORMAL_MAP", "SEPARATE_COLOR")}
assert {"Base Color", "Roughness", "Metallic", "Normal"} <= kinds, kinds
print("Recipe material: Blender asset, render and GLB round trip passed.")
