"""Exercise guide editing, rest shape, attachment and baked playback through the installed CLI."""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import bpy


def exercise(folder, python, skill):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 3, 48
    bpy.ops.mesh.primitive_plane_add(size=.1, location=(.3, -.2, .4))
    scalp = bpy.context.object
    scalp.name = "Scalp"
    scalp.scale.x = 1.5
    scalp.rotation_euler.z = .2
    scalp.keyframe_insert(data_path="rotation_euler", frame=3)
    scalp.rotation_euler.z = 1
    scalp.keyframe_insert(data_path="rotation_euler", frame=12)
    guides = bpy.data.curves.new("Guides", "CURVE")
    guides.dimensions = "3D"
    guides.bevel_depth = .001
    obj = bpy.data.objects.new("Guides", guides)
    scene.collection.objects.link(obj)
    obj.parent = scalp
    for x in (-.04, .04):
        spline = guides.splines.new("POLY")
        spline.points.add(2)
        for p, xyz in zip(spline.points, [(x, 0, 0), (x, .05, -.03), (x, .075, -.1)]):
            p.co = (*xyz, 1)
    scene.frame_set(3)
    source = folder / "input.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(source))

    def generate(source, name, simulate, guide_count=2):
        plan = folder / "plan.json"
        plan.write_text(json.dumps(dict(scalp="Scalp", guides="Guides", density_per_cm2=1,
                                        simulate=simulate)), encoding="utf8")
        dest = folder / name
        subprocess.run([python, str(skill / "scripts/modellbau.py"), "frisur", str(source),
                        str(plan), str(dest)], check=True,
                       env={**os.environ, "LOKALSTUDIO_BLENDER": bpy.app.binary_path})
        report = json.loads((dest / "befund.json").read_text("utf8"))
        assert report["bestanden"] and report["strands"] == 150 and report["guides"] == guide_count
        saved = dest / "modell.blend"
        bpy.ops.wm.open_mainfile(filepath=str(saved))
        guide_obj = bpy.context.scene.objects["Guides"]
        assert guide_obj.hide_render and guide_obj.hide_get()
        return [bpy.context.scene.objects[n] for n in report["sections"]]

    def ends(obj, frame):
        bpy.context.scene.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        evaluated = obj.evaluated_get(graph)
        curve = evaluated.to_curve(graph, apply_modifiers=True)
        result = [(evaluated.matrix_world @ s.points[0].co.xyz, evaluated.matrix_world @ s.points[-1].co.xyz)
                  for s in curve.splines]
        evaluated.to_curve_clear()
        return result

    still = generate(source, "still", False)
    rest = ends(still[0], 3)
    during = ends(still[0], 7)
    stopped = ends(still[0], 12)
    other_rest = ends(still[1], 3)
    assert len(rest) + len(other_rest) == 150
    assert all(o.data.shape_keys is None for o in still)
    moving = generate(folder / "still/modell.blend", "moving", True)
    assert sum(o.type == "CURVE" for o in bpy.context.scene.objects) == 3
    for a, b in zip(ends(moving[0], 3), rest):
        assert max((a[i] - b[i]).length for i in (0, 1)) < 1e-6
    positions = [ends(moving[0], frame) for frame in (12, 17, 23, 48)]
    for pose in positions:
        assert max((r - target[0]).length for (r, _), target in zip(pose, stopped)) < 1e-6
    offsets = [pose[0][1] - stopped[0][1] for pose in positions]
    lag = ends(moving[0], 7)[0][1] - during[0][1]
    turn = during[0][1] - rest[0][1]
    assert lag.dot(turn) < 0 and lag.length > .003, lag
    assert any(delta.dot(offsets[0]) < 0 for delta in offsets[1:3]), offsets
    assert offsets[-1].length < .001, offsets
    print("Tip lag during turn (mm):", round(lag.length * 1000, 3))

    bpy.context.scene.frame_set(3)
    guide = bpy.context.scene.objects["Guides"].data.splines[0]
    guide.points[-1].co.x -= .025
    duplicate = moving[0].copy()
    duplicate.name = "Independent copy"
    bpy.context.scene.collection.objects.link(duplicate)
    constraint = duplicate.constraints.new("COPY_LOCATION")
    constraint.target = moving[0]
    edited = folder / "edited.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(edited))
    revised = generate(edited, "revised", False)
    duplicate = bpy.context.scene.objects["Independent copy"]
    assert duplicate.constraints[0].target == revised[0]
    assert duplicate.data.shape_keys and revised[0].data.shape_keys is None
    result = ends(revised[0], 3)
    assert max((p[0] - q[0]).length for p, q in zip(result, rest)) < 1e-6
    assert sum((p[1] - q[1]).length > .005 for p, q in zip(result, rest)) > len(rest) // 2
    assert (ends(revised[1], 3)[0][1] - other_rest[0][1]).length < 1e-6

    # Removing a guide retires only its generated section.
    guides = bpy.context.scene.objects["Guides"].data.splines
    guides.remove(guides[-1])
    fewer = folder / "fewer.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(fewer))
    remaining, = generate(fewer, "one-guide", False, guide_count=1)
    assert len(remaining.data.splines) == 150
    assert sum(o.type == "CURVE" for o in bpy.context.scene.objects) == 3


if __name__ == "__main__":
    python, skill = sys.argv[sys.argv.index("--") + 1:]
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp), python, Path(skill).resolve())
