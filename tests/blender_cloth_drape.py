"""Drape a transformed cloth over a table through the installed modeling command."""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Vector


def exercise(project, python, skill, graded=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    bpy.context.window.view_layer = scene.view_layers.new("Tailoring")
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.1
    scene.frame_set(37)
    bpy.ops.mesh.primitive_cube_add(size=2, location=(2, 0, -1))
    body = bpy.context.object
    body.name = "Table"
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=19, y_subdivisions=19, size=3, location=(2, 0, 0.4))
    cloth = bpy.context.object
    cloth.name = "Cloth"
    cloth.scale.x = 1.1
    pins = [v.index for v in cloth.data.vertices if v.co.x < -1.49]
    edge = cloth.vertex_groups.new(name="Edge")
    edge.add(pins, 1.0, "REPLACE")
    transition = [v.index for v in cloth.data.vertices if -1.49 <= v.co.x < -1.3]
    free = [v.index for v in cloth.data.vertices if v.co.x > 1.49]
    if graded:
        edge.add(transition, 0.25, "REPLACE")
        edge.add(free, 0.0, "REPLACE")
    # A linked instance must keep the cut when the selected garment is frozen.
    other = cloth.copy()
    scene.collection.objects.link(other)
    other.location.x += 10
    original = [v.co.copy() for v in cloth.data.vertices]
    source = project / "table.blend"
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.wm.save_as_mainfile(filepath=str(source))
    plan = project / "plan.json"
    plan.write_text(json.dumps(dict(body="Table", garment="Cloth", pin_group="Edge",
                                    bending_stiffness=0.5)), encoding="utf8")
    dest = project / "result"
    subprocess.run([python, str(skill / "scripts/model_builder.py"), "drape", str(source), str(plan), str(dest)],
                   env={**os.environ, "LOKALSTUDIO_BLENDER": bpy.app.binary_path}, check=True)
    report = json.loads((dest / "findings.json").read_text("utf8"))
    assert report["bestanden"] and report["full_weight_pins"] == len(pins), report
    assert report["quality"] == "standard" and not report["preview"] and report["settled"], report
    assert report["seconds"] >= report["simulation_seconds"] > 0, report
    assert 0 <= report["max_stretch_percent"] < 20 and report["min_body_gap_mm"] >= 0, report
    # A preview that settles cleanly still cannot pass as the finished garment.
    preview = subprocess.run([python, str(skill / "scripts/model_builder.py"), "drape", str(source), str(plan),
                              str(project / "preview"), "--quality", "preview"],
                             env={**os.environ, "LOKALSTUDIO_BLENDER": bpy.app.binary_path})
    sketch = json.loads((project / "preview" / "findings.json").read_text("utf8"))
    assert preview.returncode == 2 and sketch["preview"] and not sketch["bestanden"], sketch
    assert sketch["quality"] == "preview" and sketch["checks_passed"], sketch
    assert report["max_pin_drift_mm"] <= 0.1, report
    bpy.ops.wm.open_mainfile(filepath=str(dest / "model.blend"))
    assert bpy.context.scene.frame_current == 37
    assert bpy.context.view_layer.name == "Tailoring"
    cloth = bpy.context.scene.objects["Cloth"]
    assert not cloth.modifiers and cloth.data.shape_keys is None
    assert [v.co for v in bpy.context.scene.objects["Cloth.001"].data.vertices] == original
    assert all((cloth.data.vertices[i].co - original[i]).length < .001 for i in pins)
    if graded:
        # At 0.1 m per scene unit the soft edge and the free edge each drop over 0.1 mm.
        for indices in (transition, free):
            assert max(original[i].z - cloth.data.vertices[i].co.z for i in indices) > .001
    assert report["pins"] == len(pins) + (len(transition) if graded else 0), report
    centre = min(cloth.data.vertices, key=lambda v: original[v.index].length)
    position = cloth.matrix_world @ centre.co
    assert abs(position.x - 2) < 1 and abs(position.y) < 1 and -.01 <= position.z < .2, position
    assert min((cloth.matrix_world @ v.co).z for v in cloth.data.vertices) < -.1
    rest = centre.co.copy()
    bpy.context.scene.frame_set(90)
    assert centre.co == rest
    centre.co += Vector((0, 0, .1))
    assert centre.co.z > rest.z + .09
    return sum(original[i].z - cloth.data.vertices[i].co.z for i in transition) / len(transition)


if __name__ == "__main__":
    python, skill = sys.argv[sys.argv.index("--") + 1:]
    with TemporaryDirectory() as hard, TemporaryDirectory() as graded:
        free_drop = exercise(Path(hard), python, Path(skill).resolve())
        weighted_drop = exercise(Path(graded), python, Path(skill).resolve(), graded=True)
        assert weighted_drop < free_drop, (weighted_drop, free_drop)
