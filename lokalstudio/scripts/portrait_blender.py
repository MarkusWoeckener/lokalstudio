"""Build, refine, revise or reproject a portrait in a separate Blender process."""
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mesh_topology import preserve_deformation
from portrait_fit import build
from portrait_refine import (VIEWS, apply_field, correction_field, frames, mask_edges, reference_mask,
                             refine_silhouettes, mesh_edges, world_points, _outline_error)
from portrait_transfer import _mm_per_unit, _snapshot, _coords, rebuild, retransfer, transfer


ANGLES = {"front": 0, "profile": 90}
LOOPS = ("Eye L - rim", "Eye R - rim", "Mouth - lip rim")


def check_loops(target):
    counts = {}
    for name in LOOPS:
        group = target.vertex_groups.get(name)
        if group is None:
            raise ValueError(f"Missing portrait loop: {name}")
        ids = {v.index for v in target.data.vertices
               if any(g.group == group.index and g.weight > .5 for g in v.groups)}
        adjacency = {i: set() for i in ids}
        for edge in target.data.edges:
            a, b = edge.vertices
            if a in ids and b in ids:
                adjacency[a].add(b)
                adjacency[b].add(a)
        if not ids or any(len(n) != 2 for n in adjacency.values()):
            raise ValueError(f"Expected a closed edge ring in {name}.")
        seen = set()
        pending = [next(iter(ids))]
        while pending:
            vertex = pending.pop()
            if vertex not in seen:
                seen.add(vertex)
                pending.extend(adjacency[vertex] - seen)
        if seen != ids:
            raise ValueError(f"Disconnected edge ring in {name}.")
        counts[name] = len(ids)
    return counts


def add_camera(scene, name, angle, plan, blockout):
    yaw = math.radians(angle)
    backward = Vector((math.sin(yaw), -math.cos(yaw), 0))
    right = Vector((math.cos(yaw), math.sin(yaw), 0))
    # Crop registration centres the observed outline. Use the same blockout origin
    # for the three stages, including the asymmetric three-quarter silhouette.
    projected = [right.dot(blockout.matrix_world @ v.co) for v in blockout.data.vertices]
    center = right * ((min(projected) + max(projected)) / 2)
    center.z = plan["height_m"] / 2
    cam = bpy.data.cameras.new(name)
    cam.type = "ORTHO"
    cam.ortho_scale = plan["camera_span_m"]
    cam.clip_start = cam.ortho_scale / 1000
    cam.clip_end = cam.ortho_scale * 10
    obj = bpy.data.objects.new("Portrait camera " + name, cam)
    scene.collection.objects.link(obj)
    obj.location = center + backward * cam.ortho_scale * 2
    obj.rotation_euler = (-backward).to_track_quat("-Z", "Y").to_euler()
    obj.hide_set(True)
    return obj


def comparison_settings(scene):
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.light = "STUDIO"


def render_stages(scene, stages, output):
    comparison_settings(scene)
    for label, subject in stages.items():
        for obj in scene.objects:
            if obj.type != "CAMERA":
                obj.hide_render = obj != subject
                obj.hide_set(obj != subject)
        for view in VIEWS:
            scene.camera = scene.objects["Portrait camera " + view]
            scene.render.filepath = str(output / f"{label}-{view}.png")
            bpy.ops.render.render(write_still=True)


def show_finished_target(scene, target):
    comparison_settings(scene)
    scene.camera = scene.objects["Portrait camera oblique"]
    scene.render.filepath = "//"
    for obj in scene.objects:
        if obj.type == "MESH":
            obj.hide_render = obj != target
            obj.hide_set(obj != target)
    bpy.ops.object.select_all(action="DESELECT")
    target.select_set(True)
    bpy.context.view_layer.objects.active = target
    for area in bpy.context.screen.areas if bpy.context.screen else ():
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.region_3d.view_perspective = "CAMERA"
            space.region_3d.view_camera_zoom = 10


def saved_portrait(scene, output):
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    if not all(scene.get("portrait_" + key) for key in ("blockout", "sculpt", "target", "markers")):
        raise ValueError("Choose a saved project portrait built by the face command.")
    for view in VIEWS:
        img = bpy.data.images["Portrait reference " + view]
        (output / f"reference-{view}.png").write_bytes(img.packed_file.data)
    return (scene["portrait_" + key] for key in ("blockout", "sculpt", "target"))


def apply_corrections(scene, sculpt, target, corrections, extra=()):
    """Move the sculpt and cage together so every marked point reaches its reference point."""
    plan = json.loads(scene["portrait_plan"])
    markers = json.loads(scene["portrait_markers"])
    mm = _mm_per_unit(target)
    view_frames = frames(scene)
    references = {view: mask_edges(reference_mask(view)) for view in VIEWS}
    pairs = mesh_edges(sculpt)
    before = {view: _outline_error(world_points(sculpt), pairs, view_frames[view], references[view]) for view in VIEWS}
    field, outside, records = correction_field(scene, sculpt, corrections, plan["height_m"], markers["nose_root"][0])
    apply_field([sculpt, target, *extra], field)
    after = {view: _outline_error(world_points(sculpt), pairs, view_frames[view], references[view]) for view in VIEWS}
    to_mm = view_frames["front"]["span"] / 512 * mm
    errors = {view: {"before": round(before[view] * to_mm, 3), "after": round(after[view] * to_mm, 3)}
              for view in VIEWS}
    warnings = [f"The {view} outline moved away from the reference ({e['before']} -> {e['after']} mm). "
                "Check whether a marked point follows hair, a beard or a shadow instead of the face."
                for view, e in errors.items() if e["after"] > e["before"] + .3]
    warnings += [f"The {r['region']} move of {r['move_mm']} mm needed a reach of {r['radius_mm']} mm instead of "
                 f"{r['radius_enlarged_from_mm']} mm, so it also moves the neighbouring regions."
                 for r in records if "radius_enlarged_from_mm" in r]
    return outside, {"corrections": records, "mean_outline_error_mm": errors, "warnings": warnings}


def main(args):
    operation, directory, *inputs = args
    output = Path(directory)
    if operation == "build":
        plan = json.loads(Path(inputs[0]).read_text(encoding="utf-8"))
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        blockout, sculpt, target, markers = build(plan, Path(inputs[1]))
        for label, obj in (("blockout", blockout), ("sculpt", sculpt), ("target", target)):
            scene["portrait_" + label] = obj
        scene["portrait_markers"] = json.dumps(markers)
        scene["portrait_plan"] = json.dumps({key: plan[key] for key in
                                            ("height_m", "oblique_degrees", "landmarks", "evidence")},
                                           ensure_ascii=False)
        for view, angle in {**ANGLES, "oblique": plan["oblique_degrees"]}.items():
            add_camera(scene, view, angle, plan, blockout)
            img = bpy.data.images.load(str(output / f"reference-{view}.png"))
            img.name = "Portrait reference " + view
            img.pack()
            img.use_fake_user = True
        mm = _mm_per_unit(target)
        refinement = {"silhouettes": None, "corrections": None}
        if plan.get("refine", True):
            refinement["silhouettes"] = refine_silhouettes(scene, {"sculpt": sculpt, "target": target},
                                                           "sculpt", markers, mm)
        if plan.get("corrections"):
            _, refinement["corrections"] = apply_corrections(scene, sculpt, target, plan["corrections"])
        projection = transfer(sculpt, target)
        scene["portrait_revisions"] = json.dumps([])
        show_finished_target(scene, target)
        details = {"refinement": refinement}
    elif operation == "revise":
        scene = bpy.context.scene
        blockout, sculpt, target = saved_portrait(scene, output)
        revision = json.loads(Path(inputs[0]).read_text(encoding="utf-8"))
        donor = target.get("portrait_donor")
        if not donor:
            raise ValueError("The portrait has no transfer. Rebuild it with the face command.")
        mm = _mm_per_unit(target)
        matrix = np.array(target.matrix_world)
        with _snapshot(target) as level:
            original = _coords(level)
        outside, details = apply_corrections(scene, sculpt, target, revision["corrections"], [donor])
        projection = retransfer(sculpt, target)
        with _snapshot(target) as level:
            change = np.linalg.norm(_coords(level) - original, axis=1) * mm
        unaffected = outside(original @ matrix[:3, :3].T + matrix[:3, 3])
        details.update(finding=revision["finding"],
                       target_change_inside_max_mm=round(float(change[~unaffected].max(initial=0.)), 4),
                       target_change_outside_max_mm=round(float(change[unaffected].max(initial=0.)), 6))
        history = json.loads(scene.get("portrait_revisions", "[]"))
        history.append({"finding": revision["finding"], "corrections": details["corrections"]})
        scene["portrait_revisions"] = json.dumps(history, ensure_ascii=False)
    elif operation in ("rerun", "rebuild"):
        scene = bpy.context.scene
        blockout, sculpt, target = saved_portrait(scene, output)
        projection = rebuild(sculpt, target) if operation == "rebuild" else retransfer(sculpt, target)
        details = {}
    else:
        raise ValueError("Unknown portrait operation.")
    loops = check_loops(target)
    geometry = preserve_deformation(target)
    # Save the deliverable before changing visibility, camera or render settings
    # for the inspection renders. A failed render stays inside the staging folder.
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "portrait.blend"), compress=True)
    render_stages(scene, {"blockout": blockout, "sculpt": sculpt, "target": target}, output)
    report = {"operation": operation, "blender": bpy.app.version_string,
              "plan": json.loads(scene["portrait_plan"]), "loops": loops,
              "reference_sha256": {view: hashlib.sha256((output / f"reference-{view}.png").read_bytes()).hexdigest()
                                   for view in VIEWS},
              "geometry": geometry, "projection": projection, **details,
              "revisions": json.loads(scene.get("portrait_revisions", "[]"))}
    (output / "portrait.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:])
