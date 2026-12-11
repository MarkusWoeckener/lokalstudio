"""Run in background Blender with -- PYTHON SKILL_DIR to exercise the installed CLI."""

import json
import math
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import bpy


def exercise(project, python, skill):
    plan = dict(name="Cover", kontur_mm=[[72 * math.cos(i * math.tau / 16),
                                          44 * math.sin(i * math.tau / 16)] for i in range(16)],
                hoehe_mm=22, absatzhoehe_mm=7, absatzbreite_mm=5,
                stuetzabstand_mm=1, kantenfalte=0.35, toleranz_mm=0.25)
    recipe = project / "plan.json"
    command = [python, str(skill / "scripts/model_builder.py"), "profilkante", str(recipe)]
    env = {**os.environ, "LOKALSTUDIO_BLENDER": bpy.app.binary_path}
    recipe.write_text(json.dumps(plan), encoding="utf8")
    subprocess.run([*command, str(project / "first")], check=True, env=env)
    bpy.ops.wm.open_mainfile(filepath=str(project / "first/model.blend"))
    obj = bpy.data.objects["Cover"]
    ring = obj.vertex_groups["Lip edge"].index
    tip = max((v for v in obj.data.vertices if any(g.group == ring for g in v.groups)),
              key=lambda v: v.co.x)
    tip.co.x += 0.012  # an overhang outside the outline but above the skirt gauge
    tip_index, tip_x = tip.index, tip.co.x
    other = obj.copy()
    other.name = "Linked copy"
    bpy.context.collection.objects.link(other)
    texture = bpy.data.images.new("Reference swatch", width=2, height=2)
    texture.filepath_raw = str(project / "swatch.png")
    texture.save()
    texture.use_fake_user = True
    original_points = [tuple(v.co) for v in other.data.vertices]
    source = project / "hand-edited.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(source))
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=str(source))

    plan.update(absatzbreite_mm=7, kantenfalte=0.65)
    recipe.write_text(json.dumps(plan), encoding="utf8")
    revised = project / "revised"
    result = subprocess.run([*command, str(revised), "--szene", str(source)], env=env)
    report = json.loads((revised / "findings.json").read_text())
    assert result.returncode == 2 and not report["bestanden"], report
    assert report["max_outline_error_mm"] > 5 and report["max_ledge_error_mm"] < 0.25, report
    bpy.ops.wm.open_mainfile(filepath=str(revised / "model.blend"))
    obj = bpy.data.objects["Cover"]
    other = bpy.data.objects["Linked copy"]
    assert [tuple(v.co) for v in other.data.vertices] == original_points
    assert obj.data != other.data and obj.data.vertices[tip_index].co.x == tip_x
    assert obj.modifiers[0].type == "SUBSURF"
    swatch = bpy.data.images["Reference swatch"]
    assert swatch.filepath.startswith("//") and Path(bpy.path.abspath(swatch.filepath)).samefile(project / "swatch.png")
    print("Revised the original cage, preserved the linked copy and detected the hand-edited overhang.")


if __name__ == "__main__":
    python, skill = sys.argv[sys.argv.index("--") + 1:]
    with TemporaryDirectory() as directory:
        exercise(Path(directory), python, Path(skill).resolve())
