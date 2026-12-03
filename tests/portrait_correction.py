"""Background Blender regression on a portrait produced by the installed skill.

Open the generated portrait and pass -- edit NEW.blend. Run the skill's normal
gesicht-korrektur on that file. Open its result and pass -- check NEW.blend to
verify the actual saved displacement inside and outside the correction group.
"""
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


def edit(path):
    if path.exists():
        raise FileExistsError(path)
    scene = bpy.context.scene
    target = scene["portrait_target"]
    sculpt = scene["portrait_sculpt"]
    mask = target["portrait_mask"]
    # A small displacement of the measured upper lip tests use of the *edited* source.
    ids = mask["portrait_source_vertices"]
    height = target.dimensions.z
    step = height * .00005
    for index in ids:
        sculpt.data.vertices[index].co.z += step
    sculpt.data.update()
    scene["test_lip_step"] = step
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
    mask = target["portrait_mask"]
    donor = target["portrait_donor"]
    witnesses = donor.vertex_groups["Upper lip witnesses"].index
    ids = [v.index for v in donor.data.vertices if any(g.group == witnesses for g in v.groups)]
    assert ids, "No local lip witnesses in the saved result."
    after = coordinates(target)
    intended = BVHTree.FromPolygons([v.co for v in mask.data.vertices],
                                    [p.vertices[:] for p in mask.data.polygons])
    misses = [intended.find_nearest(after[i])[3] for i in ids]
    assert max(misses) < target.dimensions.z * .00003, "The baked witnesses missed the upper lip."
    step = scene["test_lip_step"]
    assert not scene.objects["Artist note"].hide_render
    assert scene.objects["Artist linked target"].data != target.data
    bpy.ops.wm.open_mainfile(filepath=str(edited))
    before = coordinates(bpy.context.scene["portrait_target"])
    delta = np.linalg.norm(after - before, axis=1)
    outside = np.ones(len(delta), dtype=bool)
    outside[ids] = False
    assert delta[ids].max() > step * .25, "Rebake did not follow the edited sculpt."
    assert delta[outside].max() < step * .03, "The local rebake changed other vertices."
    print(f"Upper lip witnesses: {len(ids)}. Max movement: {delta[ids].max()*1000:.6f} mm inside, "
          f"{delta[outside].max()*1000:.6f} mm outside. Upper-lip distance: {max(misses)*1000:.6f} mm.")


if __name__ == "__main__":
    operation, path = sys.argv[sys.argv.index("--") + 1:]
    if operation == "edit":
        edit(Path(path).resolve())
    elif operation == "check":
        check(Path(path).resolve(strict=True))
    else:
        raise ValueError("Use edit or check.")
