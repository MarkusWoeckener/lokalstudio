"""Inspect the reopened, installed-skill result and introduce a real, unilateral knee collapse."""
import json
import sys
from pathlib import Path

import bpy
import numpy as np


skill, output = map(Path, sys.argv[sys.argv.index("--") + 1:])
sys.path.insert(0, str(skill / "scripts"))
from body_poses import check_pose, evaluated_points, points, triangles

plan = json.loads((output / "auftrag.json").read_text("utf8"))
report = json.loads((output / "befund.json").read_text("utf8"))
bpy.ops.wm.open_mainfile(filepath=plan["inputs"]["scene"]["file"])
source = bpy.context.scene.objects[plan["body"]]
normal_matrix = source.matrix_world.to_3x3().inverted().transposed()
source_normals = np.array([tuple((normal_matrix @ p.normal).normalized()) for p in source.data.polygons])
bpy.ops.wm.open_mainfile(filepath=str(output / "modell.blend"))
scene = bpy.context.scene
body, rig = scene.objects[report["body"]], scene.objects[report["rig"]]
assert body.find_armature() == rig and rig.animation_data.action
assert report["bestanden"] and report["neutral_max_distance"] <= plan["neutral_tolerance"]
rest = points(body.data)
normals = np.array([tuple(p.normal) for p in body.data.polygons])
assert np.all(np.einsum("ij,ij->i", normals, source_normals) > .99)
topology, polygon_ids = triangles(body.data)
floors = []
for name in ("Standing", "Seated"):
    scene.frame_set(scene.timeline_markers[name].frame)
    coords = evaluated_points(body)
    floors.append(coords[:, 2].min())
    for side in ("L", "R"):
        thigh = rig.pose.bones[f"hip.{side}"].vector.normalized()
        shin = rig.pose.bones[f"knee.{side}"].vector.normalized()
        assert shin.z < -.9 and (thigh.z < -.9 if name == "Standing" else thigh.y < -.9)
    assert report["poses"][name]["passed"]
    for view in ("front", "oblique"):
        assert (output / f"{name.lower()}-{view}.png").stat().st_size > 1000
assert abs(floors[1] - floors[0]) <= plan["neutral_tolerance"]

# Pinch the actual mesh around the left knee before armature evaluation.
pivot = np.array(rig.data.bones["knee.L"].head_local)
inside = np.flatnonzero(np.linalg.norm(rest - pivot, axis=1) < plan["joint_radii"]["knee.L"])
body.shape_key_add(name="Basis")
damage = body.shape_key_add(name="Crushed left knee")
for i in inside:
    damage.data[int(i)].co = pivot + .01 * (rest[i] - pivot)
damage.value = 1
bpy.context.view_layer.update()
failed = check_pose(rest, evaluated_points(body), topology, polygon_ids, plan["joint_radii"], rig, plan)
knee = failed["regions"]["knee.L"]
assert not failed["passed"] and knee["collapsed_faces"] and not knee["volume_passed"], knee
assert all(r["volume_passed"] and not r["collapsed_faces"]
           for name, r in failed["regions"].items() if name != "knee.L")
print(f"Crushed left knee: {len(knee['collapsed_faces'])} collapsed faces, "
      f"{knee['volume_ratio']:.2%} rest volume retained.")
