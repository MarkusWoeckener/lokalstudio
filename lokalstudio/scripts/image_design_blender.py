"""Apply a local art-direction card or derive optics for evaluated subject geometry."""

import json
import math
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from animation_channels_blender import clear_channels
from render_device import RenderDevice
from scene_names import find


def vertices(scene, names):
    deps = bpy.context.evaluated_depsgraph_get()
    blocks = []
    for name in names:
        source = find(scene.objects, name)
        if not source or source.type != "MESH" or source.name not in bpy.context.view_layer.objects:
            raise ValueError(f"Subject mesh missing from the active view layer: {name}")
        obj = source.evaluated_get(deps)
        mesh = obj.to_mesh()
        try:
            if not mesh.vertices:
                raise ValueError(f"Subject mesh has no vertices: {name}")
            xyz = np.empty(3 * len(mesh.vertices), dtype=np.float32)
            mesh.vertices.foreach_get("co", xyz)
            transform = np.asarray(obj.matrix_world)
            blocks.append(xyz.reshape(-1, 3) @ transform[:3, :3].T + transform[:3, 3])
        finally:
            obj.to_mesh_clear()
    return np.vstack(blocks)


def new_camera(scene):
    cam = bpy.data.objects.new("Draft camera", bpy.data.cameras.new("Draft optics"))
    scene.collection.objects.link(cam)
    for marker in scene.timeline_markers:
        marker.camera = None
    scene.camera = cam
    cam.data.sensor_fit = "HORIZONTAL"
    return cam


def optics(scene, plan, points):
    source = find(scene.objects, plan["kamera"]) if plan["kamera"] else scene.camera
    if not source or source.type != "CAMERA" or source.data.type != "PERSP":
        raise ValueError("Lens planning requires a perspective camera.")
    source = source.evaluated_get(bpy.context.evaluated_depsgraph_get())
    pose = source.matrix_world.normalized().copy()
    sensor = source.data.sensor_width
    clips = (source.data.clip_start, source.data.clip_end)
    xyshift = (source.data.shift_x, source.data.shift_y)
    local = (points - np.asarray(pose.translation)) @ np.asarray(pose.to_3x3())
    depths = -local[:, 2]
    near, far = float(depths.min()), float(depths.max())
    if near <= clips[0] or far >= clips[1]:
        raise ValueError("Part of the subject is outside the camera depth range.")
    xy = local[:, :2] / depths[:, None]
    width = float(np.ptp(xy[:, 0]))
    if width <= 1e-12:
        raise ValueError("The projected subject width is zero.")
    lens = plan["bildbreite"] * sensor / width
    # Focus midway in reciprocal depth so both endpoints have equal geometric blur.
    focus = 2 / (1 / near + 1 / far)
    w = max(1, scene.render.resolution_x * scene.render.resolution_percentage // 100)
    blur = lens**2 * 0.001 * w / sensor * abs(1 / near - 1 / focus)
    fstop = max(0.7, blur / plan["unschaerfe_px"])
    cam = new_camera(scene)
    cam.matrix_world = pose
    cd = cam.data
    cd.lens, cd.sensor_width = lens, sensor
    cd.clip_start, cd.clip_end = clips
    cd.shift_x, cd.shift_y = xyshift
    cd.dof.use_dof = True
    cd.dof.focus_distance, cd.dof.aperture_fstop = focus, fstop
    if not all(
        math.isclose(a, b, rel_tol=1e-5)
        for a, b in ((lens, cd.lens), (fstop, cd.dof.aperture_fstop), (focus, cd.dof.focus_distance))
    ):
        raise ValueError("The calculated lens setting is outside the range supported by Blender.")
    # Use Blender's frame plane including lens shift and pixel aspect ratio.
    corners = np.array([tuple(c) for c in cd.view_frame(scene=scene)])
    box = corners[:, :2] / -corners[:, 2:]
    uv = (xy - box.min(axis=0)) / np.ptp(box, axis=0)
    if uv.min() < -1e-5 or uv.max() > 1.00001:
        raise ValueError(
            "The requested width crops the subject. Reframe the camera or choose a smaller width."
        )
    scene.frame_start = scene.frame_end = scene.frame_current
    return dict(
        brennweite_mm=lens,
        fokus_blendereinheiten=focus,
        blende=fstop,
        nah_blendereinheiten=near,
        fern_blendereinheiten=far,
        bildanteil_blender=float(np.ptp(uv[:, 0])),
        zerstreuung_max_px=blur / fstop,
        blendenradius_mm=lens / (2 * fstop),
        kamera=cam.name,
    )


def apply_look(scene, card, points):
    lower, upper = points.min(axis=0), points.max(axis=0)
    center = Vector((lower + upper) / 2)
    size = float(max(upper - lower))
    if (
        size <= 1e-8
        or len(card["fahrt"]) != 3
        or any(not math.isfinite(v) or v <= 0 for v in card["fahrt"])
    ):
        raise ValueError("Provide the subject extent and three positive camera distances.")
    for obj in scene.objects:
        if obj.type == "LIGHT":
            clear_channels(obj, {"hide_render"})
            obj.hide_render = True
    for label, direction, color, power, radius in (
        ("Key", card["lichtort"], card["licht"], 700, 1.4),
        ("Fill", [2, -1, 1], card["fuellung"], 210, 2.3),
    ):
        lamp = bpy.data.lights.new(label, type="AREA")
        lamp.shape = "DISK"
        lamp.size = radius * size
        lamp.energy, lamp.color = power * size**2, color
        ob = bpy.data.objects.new(label, lamp)
        scene.collection.objects.link(ob)
        ob.location = center + Vector(direction) * size
        ob.rotation_euler = (center - ob.location).to_track_quat("-Z", "Y").to_euler()
    scene.world = bpy.data.worlds.new("Draft environment")
    scene.world.color = tuple(0.09 * v for v in card["fuellung"])
    clear_channels(scene, {"view_settings.exposure"})
    scene.view_settings.exposure = card["ev"]
    cam = new_camera(scene)
    cam.data.lens = card["brennweite_mm"]
    cam.data.clip_start = max(0.00001, size / 1000)
    cam.data.clip_end = max(100, size * 50)
    first, last = scene.frame_start, scene.frame_end
    if last - first < 2:
        last = first + 2
        scene.frame_end = last
    for frame, scale, angle in zip((first, (first + last) // 2, last), card["fahrt"], (-0.22, 0, 0.22)):
        ray = Vector((0.45 + angle, -1, 0.39)).normalized()
        cam.location = center + ray * size * scale
        cam.rotation_euler = (-ray).to_track_quat("-Z", "Y").to_euler()
        for prop in ("location", "rotation_euler"):
            cam.keyframe_insert(prop, frame=frame)
    scene.frame_set(first)
    return dict(
        kamera=cam.name, bilder=[first, (first + last) // 2, last], motivweite_blendereinheiten=size
    )


dest = Path(sys.argv[-1])
file = dest / "draft.json"
config = json.loads(file.read_text("utf8"))
s = bpy.context.scene
if s.render.use_border or s.render.use_multiview:
    raise ValueError("Choose an uncropped scene with a single camera.")
s.frame_set(
    s.frame_start
    if config["modus"] == "lookwahl"
    else (s.frame_current if config["frame"] is None else config["frame"])
)
points = vertices(s, config["objekte"])
if config["modus"] == "optik":
    config.update(optics(s, config, points))
else:
    config.update(apply_look(s, config["karte"], points))
bpy.ops.file.make_paths_absolute()
s.render.use_sequencer = s.render.use_compositing = False
s.render.image_settings.file_format = "PNG"
s.render.filepath = "//preview.png"
bpy.ops.wm.save_as_mainfile(filepath=str(dest / "draft.blend"), compress=True, relative_remap=False)
s.render.filepath = str(dest / "preview.png")
RenderDevice().render(s)
file.write_text(json.dumps(config, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf8")
