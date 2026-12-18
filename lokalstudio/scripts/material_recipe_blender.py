"""Internal: build a Blender material from the maps that material_recipe.py wrote."""

import json
import sys
from pathlib import Path

import bpy

folder, description = (Path(p) for p in sys.argv[sys.argv.index("--") + 1 :][:2])
spec = json.loads(description.read_text("utf8"))
bpy.ops.wm.read_factory_settings(use_empty=True)

material = bpy.data.materials.new("Lokalstudio · " + spec["name"])
material.use_nodes = True
material["lokalstudio_tile_size_m"] = spec["tile_size_m"]
nodes, links = material.node_tree.nodes, material.node_tree.links
shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
coords = nodes.new("ShaderNodeTexCoord")
mapping = nodes.new("ShaderNodeMapping")
mapping.label = "Tiles per UV unit"
links.new(coords.outputs["UV"], mapping.inputs["Vector"])


def texture(kind):
    node = nodes.new("ShaderNodeTexImage")
    node.label = kind
    image = bpy.data.images.load(str(folder / spec["maps"][kind]))
    image.colorspace_settings.name = spec["color_space"][kind]
    image.pack()
    node.image = image
    links.new(mapping.outputs["Vector"], node.inputs["Vector"])
    return node


links.new(texture("color").outputs["Color"], shader.inputs["Base Color"])
channels = nodes.new("ShaderNodeSeparateColor")
links.new(texture("orm").outputs["Color"], channels.inputs["Color"])
links.new(channels.outputs["Green"], shader.inputs["Roughness"])
links.new(channels.outputs["Blue"], shader.inputs["Metallic"])
normal = nodes.new("ShaderNodeNormalMap")
links.new(texture("normal").outputs["Color"], normal.inputs["Color"])
links.new(normal.outputs["Normal"], shader.inputs["Normal"])
if spec.get("emission") and "emission" in spec["maps"]:
    links.new(texture("emission").outputs["Color"], shader.inputs["Emission Color"])
    shader.inputs["Emission Strength"].default_value = spec["emission"]
material.asset_mark()
material.asset_data.description = f"One tile covers {spec['tile_size_m']:g} m. Made by Lokalstudio from a recipe."

# A plane of one tile shows the physical scale.
size = spec["tile_size_m"]
mesh = bpy.data.meshes.new("Tile")
mesh.from_pydata([(0, 0, 0), (size, 0, 0), (size, size, 0), (0, size, 0)], [], [(0, 1, 2, 3)])
uv = mesh.uv_layers.new(name="UVMap")
for loop, coord in zip(uv.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
    loop.uv = coord
mesh.materials.append(material)
plane = bpy.data.objects.new(f"{spec['name']} tile ({size:g} m)", mesh)
bpy.context.scene.collection.objects.link(plane)
bpy.ops.wm.save_as_mainfile(filepath=str(folder / "material.blend"), compress=True)
