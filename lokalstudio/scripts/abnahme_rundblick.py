"""Rendert die gewählte Collection in gleichmäßig verteilten Ansichten."""
import math
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from renderherkunft import RenderProof

collection, target, count = sys.argv[sys.argv.index("--")+1:]
dest = Path(target)
count = int(count)
if not 4 <= count <= 72:
    raise ValueError("4 bis 72 Ansichten wählen.")
scene = bpy.context.scene
objects = set(bpy.data.collections[collection].all_objects)
graph = bpy.context.evaluated_depsgraph_get()
low,high = Vector((math.inf,)*3),Vector((-math.inf,)*3)
for obj in objects:
    if obj.type not in ("MESH","CURVE","SURFACE","FONT") or obj.hide_render:
        continue
    evaluated = obj.evaluated_get(graph)
    mesh = evaluated.to_mesh()
    try:
        for vertex in mesh.vertices:
            point = evaluated.matrix_world @ vertex.co
            for axis in range(3):
                low[axis] = min(low[axis],point[axis])
                high[axis] = max(high[axis],point[axis])
    finally:
        evaluated.to_mesh_clear()
if not math.isfinite(low.x):
    raise ValueError("Keine Geometrie in der Sammlung.")
center = (low+high)/2
radius = (high-low).length/2
cam = bpy.data.objects.new("Prüfkamera",bpy.data.cameras.new("Prüfkamera"))
scene.collection.objects.link(cam)
cam.data.type = "ORTHO"
cam.data.shift_x = cam.data.shift_y = 0
cam.data.ortho_scale = radius*2.18
cam.data.clip_start = radius*.01
cam.data.clip_end = radius*10
scene.camera = cam
for obj in scene.objects:
    if obj.type not in ("LIGHT","CAMERA","EMPTY","ARMATURE") and obj not in objects:
        obj.hide_render = True
scene.render.resolution_x = scene.render.resolution_y = 420
scene.render.resolution_percentage = 100
scene.render.use_border = False
scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1
scene.render.image_settings.file_format = "PNG"
scene.cycles.samples = 4
proof = RenderProof()
views = []
for i in range(count):
    angle = math.tau*i/count
    direction = Vector((math.cos(angle),math.sin(angle),.18)).normalized()
    cam.location = center+direction*radius*4
    cam.rotation_euler = (-direction).to_track_quat("-Z","Y").to_euler()
    scene.render.filepath = str(dest/f"ansicht-{i:02}.png")
    views.append(proof.still(scene))
(dest / "ansichten.json").write_text(json.dumps({**proof.source, "views": views}), encoding="utf-8")
