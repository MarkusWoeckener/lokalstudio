"""Prepare one source-camera shot for a production plan in background Blender."""

import json
import math
from pathlib import Path
import sys

import bpy


sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan_fields import plan_fields
from animation_channels_blender import clear_channels
from render_device import RenderDevice
from scene_names import find


path, index, output, engine, preview = sys.argv[sys.argv.index("--") + 1:]
plan = plan_fields(json.loads(Path(path).read_text(encoding="utf-8-sig")), 'film')
shot = plan["einstellungen"][int(index)]
scene = bpy.context.scene
cam = find(scene.objects, shot["kamera"])
if not cam or cam.type != "CAMERA" or cam.data.type != "PERSP":
    raise ValueError(f'{shot["id"]}: Perspective camera "{shot["kamera"]}" is missing from the scene.')
for marker in scene.timeline_markers:
    if marker.camera:
        marker.camera = None
scene.camera = cam
cam.data = cam.data.copy()
clear_channels(cam.data, {"lens", "sensor_width", "sensor_fit"})
cam.data.lens = float(shot["brennweite_mm"])
cam.data.sensor_width = float(shot["sensor_horizontal_mm"])
cam.data.sensor_fit = "HORIZONTAL"
fps = float(plan["fps"])
scene.render.fps = math.ceil(fps)
scene.render.fps_base = scene.render.fps / fps
scene.frame_start, scene.frame_end = shot["start"], shot["end"]
scene.frame_set(scene.frame_start)
if (scene.frame_start, scene.frame_end) != (shot["start"], shot["end"]) or not all((
    math.isclose(scene.render.fps / scene.render.fps_base, fps, rel_tol=1e-6),
    math.isclose(cam.data.lens, float(shot["brennweite_mm"]), rel_tol=1e-6),
    math.isclose(cam.data.sensor_width, float(shot["sensor_horizontal_mm"]), rel_tol=1e-6),
)):
    raise ValueError(f'{shot["id"]}: Blender could not apply the requested camera or timing settings.')
scene.render.use_sequencer = False
if engine != "beibehalten":
    scene.render.engine = engine
bpy.ops.file.make_paths_absolute()
bpy.ops.wm.save_as_mainfile(filepath=output + ".blend", relative_remap=False, compress=True)
if int(preview):
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = output + ".png"
    RenderDevice().render(scene)
