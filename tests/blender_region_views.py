"""Run with blender -b --factory-startup --python-exit-code 1 -P THIS -- SYSTEM_PYTHON SKILL."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import bpy
from mathutils import Vector

PYTHON, SKILL = sys.argv[sys.argv.index("--") + 1:]
CLI = Path(SKILL).resolve() / "scripts/run_tool.py"


def check(folder, rotated, reversed_face=False, two_sided=False, thin_gap=None, offset=0):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh = bpy.data.meshes.new("Panels")
    side = 2 if rotated else 1
    vertices = [(0, 0, 0), (side, 0, 0), (0, 1, 0), (2, 0, 0), (2, 1, 0), (2, 0, side)]
    faces = [(0, 1, 2), (3, 5, 4) if reversed_face else (3, 4, 5)]
    if thin_gap is not None:
        vertices.extend([(0, 0, thin_gap), (1, 0, thin_gap), (0, 1, thin_gap)])
        faces.append((8, 7, 6))
    mesh.from_pydata(vertices, [], faces)
    obj = bpy.data.objects.new("Panels", mesh)
    bpy.context.collection.objects.link(obj)
    mat = bpy.data.materials.new("Single sided")
    mat.use_nodes = True
    mat.use_backface_culling = not two_sided
    mesh.materials.append(mat)
    if rotated:
        obj.rotation_euler = (0.4, 0.2, -0.7)
        obj.scale = (-1.2, 0.8, 1.5)
        obj.location = (4, -2, 1)
    else:
        obj.location.x = offset
    bpy.context.view_layer.update()
    def region(name, target, observer):
        return dict(region=name, object=obj.name, target=list(obj.matrix_world @ Vector(target)),
                    observer=list(obj.matrix_world @ Vector(observer)))
    views = [region("top", (.2, .2, 0), (.2, .2, 2)),
             region("end", (2, .2, .2), (4, .2, .2))]
    if reversed_face:
        views += [region("outside", (2, 3, 3), (4, 3, 3)),
                  region("behind end", (.2, .2, 0), (4, .2, .5)),
                  region("outside behind end", (0, .2, .2), (4, .2, .2))]
    (folder / "views.json").write_text(json.dumps(views))
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / "source.blend"))
    bpy.ops.export_scene.gltf(filepath=str(folder / "panels.glb"))
    command = [PYTHON, str(CLI), "model-builder", "reimport", "source.blend", "panels.glb",
               "result", "--object", obj.name, "--region-views", "views.json"]
    result = subprocess.run(command, cwd=folder,
                            env={**os.environ, "LOKALSTUDIO_BLENDER": bpy.app.binary_path})
    assert result.returncode == (2 if reversed_face else 0), result.returncode
    report = json.loads((folder / "result/findings.json").read_text("utf8"))
    behind = "occluded" if two_sided else "front"
    expected = ["front", "back", "missed", behind, "missed"] if reversed_face else ["front", "front"]
    assert [r["finding"] for r in report["region_views"]] == expected, report
    assert report["bestanden"] == (not reversed_face)


for rotated, reverse, two_sided in [(False, False, False), (True, False, False),
                                    (True, True, False), (True, True, True)]:
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp), rotated, reverse, two_sided)

for offset, gap in [(0, .00015), (100000, .01)]:
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp), False, thin_gap=gap, offset=offset)
