"""Render the saved frame through existing scene cameras in a background copy."""
import argparse
import json
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_provenance import RenderProof
from scene_names import find

parser = argparse.ArgumentParser()
parser.add_argument("output", type=Path)
parser.add_argument("--camera", action="append", required=True)
parser.add_argument("--collection")
parser.add_argument("--scale", required=True, type=int)
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
scene = bpy.context.scene
cameras = []
for name in args.camera:
    camera = find(scene.objects, name)
    if camera is None or camera.type != "CAMERA":
        parser.error(f"Camera missing from the scene: {name}")
    cameras.append(camera)

if args.collection is not None:
    collections = [scene.collection, *scene.collection.children_recursive]
    selected = find({c.name: c for c in collections}, args.collection)
    if selected is None:
        parser.error(f"Collection missing from the scene: {args.collection}")
    kept = set(selected.all_objects)
    if not any(obj.type not in {"CAMERA", "LIGHT", "ARMATURE"} for obj in kept):
        parser.error(f"Collection contains no subject: {selected.name}")
    for obj in scene.objects:
        if obj not in kept and obj.type not in {"CAMERA", "LIGHT"}:
            obj.hide_render = True

render = scene.render
render.use_sequencer = False
render.use_compositing = False
render.use_multiview = False
render.use_border = False
render.resolution_percentage = args.scale
render.film_transparent = True
render.image_settings.file_format = "PNG"
render.image_settings.color_mode = "RGBA"
views = []
proof = RenderProof(images=len(cameras))
render.use_persistent_data = True
for index, camera in enumerate(cameras, start=1):
    scene.camera = camera
    filename = f"ansicht-{index:02d}.png"
    render.filepath = str(args.output / filename)
    views.append(proof.still(scene))

manifest = {**proof.source, "frame": scene.frame_current,
            "collection": args.collection, "scale": args.scale, "views": views}
(args.output / "views.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
