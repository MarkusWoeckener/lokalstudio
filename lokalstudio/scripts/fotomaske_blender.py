"""Render an opaque geometric object mask in an isolated Blender process."""

import json
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scene_names import find, resolve

directory = Path(sys.argv[-1])
recipe = directory / "measurement.json"
data = json.loads(recipe.read_text("utf8"))
scene = bpy.context.scene
scene.frame_set(scene.frame_current if data["frame"] is None else data["frame"])
camera = find(scene.objects, data["kamera"]) if data["kamera"] else scene.camera
if camera is None or camera.type != "CAMERA":
    raise ValueError("The requested camera is missing.")
scene.camera = camera
enabled = [layer for layer in scene.view_layers if layer.use]
if data["ebene"]:
    layer = scene.view_layers[data["ebene"]]
elif scene.render.use_single_layer:
    layer = bpy.context.view_layer
elif len(enabled) == 1:
    layer = enabled[0]
else:
    raise ValueError("For multiple render layers, select one with --ebene.")
targets = {resolve(scene.objects, name) for name in data["objekte"]}
missing = targets - {obj.name for obj in scene.objects}
if missing:
    raise ValueError("Missing objects: " + ", ".join(sorted(missing)))
if any(scene.objects[name].type not in {"MESH", "CURVE", "SURFACE", "FONT", "META"} for name in targets):
    raise ValueError("Select geometry that can be rendered directly.")
render = scene.render
if render.use_border or render.use_multiview:
    raise ValueError("Contour measurement requires an uncropped image from a single camera.")

# Use an object-index shader for both the target and all opaque occluders.
# Never save the scene being measured.
mat = bpy.data.materials.new("Lokalstudio outline")
mat.use_nodes = True
nodes = mat.node_tree.nodes
nodes.clear()
index = nodes.new("ShaderNodeObjectInfo")
match = nodes.new("ShaderNodeMath")
match.operation = "COMPARE"
# A reserved value avoids counting pre-existing IDs on collection instances.
used = {obj.pass_index for obj in bpy.data.objects}
marker = next(i for i in range(1, 32768) if i not in used)
match.inputs[1].default_value = marker
match.inputs[2].default_value = 0.1
emit = nodes.new("ShaderNodeEmission")
out = nodes.new("ShaderNodeOutputMaterial")
mat.node_tree.links.new(index.outputs["Object Index"], match.inputs[0])
mat.node_tree.links.new(match.outputs[0], emit.inputs["Color"])
mat.node_tree.links.new(emit.outputs[0], out.inputs["Surface"])
for name in targets:
    scene.objects[name].pass_index = marker
layer.material_override = mat
for other in scene.view_layers:
    other.use = other == layer
render.use_single_layer = False
scene.world = bpy.data.worlds.new("Mask background")
scene.world.color = (0, 0, 0)
render.engine = "CYCLES"
scene.cycles.samples = 1
scene.cycles.use_denoising = False
render.film_transparent = False
render.use_motion_blur = False
camera.data.dof.use_dof = False
render.use_sequencer = render.use_compositing = False
render.use_stamp = False
render.dither_intensity = 0
scene.view_settings.view_transform = "Raw"
scene.view_settings.exposure = 0
scene.view_settings.gamma = 1
scene.view_settings.use_curve_mapping = False
factor = data["faktor"]
percent = render.resolution_percentage
w, h = [max(1, v * percent // 100) for v in (render.resolution_x, render.resolution_y)]
render.resolution_x, render.resolution_y = w * factor, h * factor
render.resolution_percentage = 100
render.image_settings.file_format = "PNG"
render.image_settings.color_mode = "BW"
render.image_settings.color_depth = "8"
render.filepath = str(directory / "maske.png")
bpy.ops.render.render(write_still=True, layer=layer.name)
if data.get("deckungsprobe"):
    # Keep target dependencies evaluated. Switch off only other camera-ray surfaces.
    for obj in bpy.data.objects:
        if obj.name not in targets and obj.type not in {"CAMERA", "LIGHT", "ARMATURE"}:
            obj.visible_camera = False
    render.filepath = str(directory / "ohne_verdeckung.png")
    bpy.ops.render.render(write_still=True, layer=layer.name)
data.update(frame=scene.frame_current, kamera=camera.name, ebene=layer.name,
            matrix_world=[list(row) for row in camera.matrix_world], fotogroesse_px=[w, h],
            maskengroesse_px=[w * factor, h * factor])
recipe.write_text(json.dumps(data), encoding="utf8")
