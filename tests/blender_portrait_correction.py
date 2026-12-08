"""Background Blender regression on a portrait produced by the installed skill.

Open the generated portrait and pass -- edit REGION NEW.blend, where REGION is
cheek or upper_lip. Run the skill's face-correction on NEW.blend. Open its
result and pass -- check NEW.blend to verify the saved displacement inside and
outside the edited region and the guarded contact surfaces.
"""
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree


def coordinates(obj):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    try:
        return np.array([v.co[:] for v in mesh.vertices])
    finally:
        evaluated.to_mesh_clear()


def edit(region, path):
    if path.exists():
        raise FileExistsError(path)
    scene = bpy.context.scene
    target, sculpt = scene["portrait_target"], scene["portrait_sculpt"]
    height = target.dimensions.z
    points = np.array([v.co[:] for v in sculpt.data.vertices])
    if region == "cheek":
        # A broad sculpt edit away from every guarded contact.
        centre = np.array(json.loads(scene["portrait_markers"])["cheek"])
        weight = np.clip(1 - np.linalg.norm(points - centre, axis=1) / (height * .05), 0, 1) ** 2
        step = np.array([height * .008, 0, 0])
    elif region == "upper_lip":
        donor = target["portrait_donor"]
        side = next(s for s in json.loads(donor["portrait_sides"]) if s["name"] == "Upper lip")
        ids = donor.modifiers[side["modifier"]].target["portrait_source_vertices"]
        weight = np.zeros(len(points))
        weight[list(ids)] = 1
        step = np.array([0, 0, height * .00005])
    else:
        raise ValueError("Edit the cheek or the upper lip.")
    moved = weight > 0
    points[moved] += weight[moved, None] * step
    sculpt.data.vertices.foreach_set("co", points.astype(np.float32).ravel())
    sculpt.data.update()
    scene["test_region"] = region
    scene["test_step"] = float(np.linalg.norm(step))
    note = bpy.data.curves.new("Artist note", "FONT")
    note.body = "Portrait working copy"
    scene.collection.objects.link(bpy.data.objects.new("Artist note", note))
    linked = target.copy()
    linked.name = "Artist linked target"
    scene.collection.objects.link(linked)
    linked.hide_render = True
    linked.hide_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True)


def check(edited):
    scene = bpy.context.scene
    target = scene["portrait_target"]
    donor = target["portrait_donor"]
    report = json.loads((Path(bpy.data.filepath).parent / "portrait.json").read_text(encoding="utf-8"))
    projection = report["projection"]
    region, step = scene["test_region"], scene["test_step"]
    after = coordinates(target)
    assert not scene.objects["Artist note"].hide_render
    assert scene.objects["Artist linked target"].data != target.data
    for side in json.loads(donor["portrait_sides"]):
        mask = donor.modifiers[side["modifier"]].target
        ids = donor["portrait_witnesses " + side["name"]]
        intended = BVHTree.FromPolygons([v.co for v in mask.data.vertices],
                                        [p.vertices[:] for p in mask.data.polygons])
        misses = [intended.find_nearest(after[i])[3] for i in ids]
        assert max(misses) < target.dimensions.z * .00003, f"The baked witnesses missed: {side['name']}."
    bpy.ops.wm.open_mainfile(filepath=str(edited))
    before = coordinates(bpy.context.scene["portrait_target"])
    delta = np.linalg.norm(after - before, axis=1)
    assert projection["changed_sculpt_vertices"] > 0, "The correction did not detect the sculpt edit."
    assert delta.max() > step * .25, "The transfer did not follow the edited sculpt."
    # Multires reshape misses single vertices on a creased cast cut by a few
    # micrometres; a 12 µm lip edit needs that floor.
    assert projection["outside_max_change_mm"] < max(step * 1000 * .03, .01), "The local transfer changed other regions."
    print(f"{region}: {projection['changed_sculpt_vertices']} sculpt vertices edited, "
          f"{projection['affected_target_vertices']} target vertices reprojected. "
          f"Max movement {delta.max() * 1000:.4f} mm inside, {projection['outside_max_change_mm']:.6f} mm outside.")


if __name__ == "__main__":
    operation, *values = sys.argv[sys.argv.index("--") + 1:]
    if operation == "edit":
        edit(values[0], Path(values[1]).resolve())
    elif operation == "check":
        check(Path(values[0]).resolve(strict=True))
    else:
        raise ValueError("Use edit or check.")
