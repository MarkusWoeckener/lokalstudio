import json, sys
from pathlib import Path
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_device import RenderDevice
from scene_names import matches

dest, depth, frame, scale, *pats = sys.argv[sys.argv.index("--") + 1 :]
out = Path(dest)
depth = float(depth)
s = bpy.context.scene
device = RenderDevice(images=2)
s.frame_set(int(frame))
cam = s.camera
if not cam or cam.data.type != "PERSP":
    raise ValueError("A perspective camera is required.")
if not cam.data.clip_start < depth < cam.data.clip_end:
    raise ValueError("The card is outside the camera range.")
renderables = [o for o in s.objects if o.type not in ("CAMERA", "LIGHT", "EMPTY", "ARMATURE", "SPEAKER")]
selected = {o for o in renderables if any(matches(o.name, p) for p in pats)}
if not selected:
    raise ValueError("Object selection is empty.")
old = {o: o.hide_render for o in renderables}
alpha = s.render.film_transparent
percent = s.render.resolution_percentage
s.render.resolution_percentage = int(scale)
for o in renderables:
    o.hide_render = o not in selected or old[o]
s.render.image_settings.file_format = "OPEN_EXR"
s.render.image_settings.color_mode = "RGBA"
s.render.film_transparent = True
s.render.filepath = str(out / "volumen.exr")
device.render(s)
img = bpy.data.images.load(s.render.filepath)
img.pack()
for o, v in old.items():
    o.hide_render = v or o in selected
# Blender camera corners may include lens shift. UV is derived from camera-local x/y.
corners = [v * (depth / -v.z) for v in cam.data.view_frame(scene=s)]
lo = (min(v.x for v in corners), min(v.y for v in corners))
hi = (max(v.x for v in corners), max(v.y for v in corners))
coords = [(lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1])]
me = bpy.data.meshes.new("Distant atmosphere")
me.from_pydata([cam.matrix_world @ Vector((x, y, -depth)) for x, y in coords], [], [(0, 1, 2, 3)])
me.update()
o = bpy.data.objects.new(me.name, me)
s.collection.objects.link(o)
uv = me.uv_layers.new()
for d, pos in zip(uv.data, [(0, 0), (1, 0), (1, 1), (0, 1)]):
    d.uv = pos
m = bpy.data.materials.new("Baked atmosphere")
m.use_nodes = True
n = m.node_tree.nodes
l = m.node_tree.links
output = next(t for t in n if t.type == "OUTPUT_MATERIAL")
texture = n.new("ShaderNodeTexImage")
texture.image = img
em = n.new("ShaderNodeEmission")
mix = n.new("ShaderNodeMixShader")
l.new(texture.outputs["Color"], em.inputs["Color"])
l.new(texture.outputs["Alpha"], mix.inputs[0])
l.new(n.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1])
l.new(em.outputs[0], mix.inputs[2])
l.new(mix.outputs[0], output.inputs["Surface"])
o.data.materials.append(m)
o.visible_shadow = False
s.render.film_transparent = alpha
s.render.image_settings.file_format = "PNG"
s.render.filepath = "//preview.png"
bpy.ops.wm.save_as_mainfile(filepath=str(out / "set.blend"), compress=True)
s.render.filepath = str(out / "preview.png")
device.render(s)
(out / "map.json").write_text(
    json.dumps(
        dict(
            kamera=cam.name,
            tiefe_m=depth,
            bild=int(frame),
            ersetzt=sorted(o.name for o in selected),
            aufloesung=list(img.size),
            device=device.report,
        )
    ),
    encoding="utf8",
)
