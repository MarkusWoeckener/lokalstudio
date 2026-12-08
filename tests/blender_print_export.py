"""Installed CLI acceptance. Run in background Blender with -- PYTHON SKILL PROJECT."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys

import bpy
from mathutils import Euler


GAUGE_ANGLES = (.3, .5, .75)


def mesh(name, points, faces):
    data = bpy.data.meshes.new(name)
    data.from_pydata(points, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    return obj


def square(left, right, bottom, top, z):
    return [(left, bottom, z), (right, bottom, z), (right, top, z), (left, top, z)]


def make_scene(path, faulty):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = .001
    points = []
    for z in (0, 10):
        points += square(-10, 10, -10, 10, z)
        points += square(-9.5 if faulty else -8, 8, -8, 8, z)
    faces = []
    for i in range(4):
        j = (i + 1) % 4
        faces.extend([(i, j, j+8, i+8), (i+4, i+12, j+12, j+4),
                      (i, i+4, j+4, j), (i+8, j+8, j+12, i+12)])
    mesh("Socket", points, faces)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(.3 if faulty else 0, 0, 5))
    pin = bpy.context.object
    pin.name = "Pin"
    pin.scale = (15, 15, 9 if faulty else 10)
    # Solidify is evaluated by the exporter. Removing it leaves an open sheet.
    tab = mesh("Tab", square(30, 34, 0, 4, 2), [(0, 1, 2, 3)])
    if not faulty:
        tab.modifiers.new("Sheet thickness", "SOLIDIFY").thickness = 2
    bpy.ops.mesh.primitive_cube_add(size=2, location=(3, 5, 17), rotation=GAUGE_ANGLES)
    bpy.context.object.name = "Rotated gauge"
    if not faulty:
        # Same physical model, authored in metres; the STL must still contain millimetres.
        parts = list(bpy.context.scene.objects)
        parent = bpy.data.objects.new("Millimetre assembly", None)
        bpy.context.collection.objects.link(parent)
        for obj in parts:
            obj.parent = parent
        parent.scale = (.001,) * 3
        bpy.context.scene.unit_settings.scale_length = 1
    bpy.ops.wm.save_as_mainfile(filepath=str(path))


python, skill, project = sys.argv[sys.argv.index("--") + 1:]
project = Path(project).resolve()
project.mkdir(parents=True, exist_ok=True)
cli = Path(skill).resolve() / "scripts/run_tool.py"
gauge_size = [2 * sum(map(abs, row)) for row in Euler(GAUGE_ANGLES).to_matrix()]
plan = dict(parts={"Socket": [20, 20, 10], "Pin": [15, 15, 10], "Tab": [4, 4, 2],
                   "Rotated gauge": gauge_size},
            dimension_tolerance_mm=.02, min_wall_mm=1.2,
            joints=[dict(parts=["Socket", "Pin"], min_clearance_mm=.4)])
(project / "plan.json").write_text(json.dumps(plan, indent=2), encoding="utf8")
for faulty, case in ((False, "fitting"), (True, "faulty")):
    scene = project / (case + ".blend")
    make_scene(scene, faulty)
    result = subprocess.run([python, cli, "model-builder", "print-export", scene.name,
                             "plan.json", case], cwd=project)
    assert result.returncode == (2 if faulty else 0), result.returncode
    output = project / case
    report = json.loads((output / "befund.json").read_text("utf8"))
    assert report["bestanden"] == (not faulty)
    socket, pin, tab = (report["parts"][name] for name in ("Socket", "Pin", "Tab"))
    assert socket["closed"] and socket["dimensions_passed"]
    assert abs(socket["measured_wall_mm"] - (.5 if faulty else 2)) < .001, socket
    assert socket["wall_passed"] == (not faulty)
    assert pin["closed"] and pin["wall_passed"] and pin["dimensions_passed"] == (not faulty)
    assert abs(pin["measured_mm"][2] - (9 if faulty else 10)) < .001
    assert tab["closed"] == (not faulty) and tab["passed"] == (not faulty)
    gauge = report["parts"]["Rotated gauge"]
    assert gauge["passed"] and abs(gauge["measured_wall_mm"] - 2) < .001, gauge
    joint, = report["joints"]
    assert joint["parts"] == ["Socket", "Pin"] and joint["passed"] == (not faulty)
    assert abs(joint["measured_clearance_mm"] - (.2 if faulty else .5)) < .001, joint
    for row in report["parts"].values():
        assert hashlib.sha256((output / row["file"]).read_bytes()).hexdigest() == row["sha256"]
    print(f"{case}: wall {socket['measured_wall_mm']:.3f} mm, gap {joint['measured_clearance_mm']:.3f} mm")
