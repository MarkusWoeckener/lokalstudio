"""Hand off a grooved two-part model as a game asset, generated and author-made.

Run in background Blender with --python-exit-code 1. An optional directory after --
retains the blend and both handoff folders.
"""

import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import bpy

SCRIPT = Path(__file__).resolve().parents[1] / "lokalstudio/scripts/game_asset.py"


def grooved_ball(name, segments, rings, grooves):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, radius=0.1)
    obj = bpy.context.object
    obj.name = name
    if grooves:
        for v in obj.data.vertices:
            latitude = math.asin(max(-1, min(1, v.co.z / 0.1)))
            depth = sum(0.004 * math.exp(-((latitude - a) / 0.035) ** 2) for a in (-0.5, 0, 0.5))
            v.co *= 1 - depth / 0.1
    bpy.ops.object.shade_smooth()
    return obj


def run(blend, folder, *args, script=SCRIPT):
    # The tool runs with the project's Python (Pillow), not Blender's bundled one.
    result = subprocess.run(["python", str(script), str(blend), *args[:1], str(folder), *args[1:]],
                            capture_output=True, text=True, env=dict(os.environ,
                                                                     LOKALSTUDIO_BLENDER=bpy.app.binary_path))
    if not (folder / "report.json").is_file():
        raise AssertionError(result.stdout[-2000:] + result.stderr[-2000:])
    report = json.loads((folder / "report.json").read_text("utf-8"))
    return result, report


def check(folder):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    material = bpy.data.materials.new("Glaze")
    material.use_nodes = True
    material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.5, 0.3, 0.2, 1)
    detail = bpy.data.collections.new("Detailed")
    bpy.context.scene.collection.children.link(detail)
    ball = grooved_ball("Ball", 128, 64, True)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.02, depth=0.04, location=(0, 0, 0.11))
    knob = bpy.context.object
    knob.name = "Knob"
    for obj in (ball, knob):
        obj.data.materials.append(material)
        for collection in obj.users_collection:
            collection.objects.unlink(obj)
        detail.objects.link(obj)
    author = grooved_ball("Author game mesh", 32, 16, False)
    author.data.materials.append(material)
    blend = folder / "model.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    regions = folder / "regions.json"
    regions.write_text(json.dumps({"regions": [
        {"name": "knob", "box": [[-0.03, -0.03, 0.09], [0.03, 0.03, 0.14]], "tolerance": 0.00001},
        {"name": "outline", "silhouette": [0, 1, 0]}]}), "utf-8")

    # Generated: budget met, overall within tolerance, the tight knob region fails by name.
    result, report = run(blend, folder / "generated", "Detailed", "--triangles", "900", "--tolerance", "0.01",
                         "--regions", str(regions), "--size", "128", "--size", "256")
    print(result.stdout, result.stderr[-2000:])
    assert result.returncode == 1, result.returncode
    assert "Region 'knob'" in result.stderr and report["failures"] == [
        f for f in report["failures"] if "knob" in f], report["failures"]
    assert report["game_generated"] and report["source_parts"] == ["Ball", "Knob"]
    assert all(count <= 900 for count in report["glb_triangles"].values()), report["glb_triangles"]
    assert set(report["textures"]) == {"128", "256"}
    small, large = report["textures"]["128"], report["textures"]["256"]
    assert small["normal.png"] < large["normal.png"] and small["modell.glb"] < large["modell.glb"]
    overall = report["deviation"]
    assert overall["source_to_game"]["max_m"] > 0 and overall["game_to_source"]["max_m"] > 0
    names = [r["name"] for r in overall["regions"]]
    assert names == ["knob", "outline"] and all(r["source_to_game"] for r in overall["regions"])
    def difference(subject):
        return sum(image["difference_to_source"] for row in report["views"] for image in row["images"]
                   if image["subject"] == subject)
    print("difference to source: 256 px", difference("256 px"), "no normal map", difference("no normal map"))
    assert difference("256 px") < difference("no normal map")
    assert (folder / "generated/comparison.png").is_file() and (folder / "generated/report.md").is_file()

    # Author mesh: kept unchanged, over budget, report retained.
    result, report = run(blend, folder / "author", "Detailed", "--game-mesh", "Author game mesh",
                         "--triangles", "500", "--size", "128")
    print(result.stdout, result.stderr[-1000:])
    assert result.returncode == 1 and "Triangle budget exceeded" in result.stderr
    author.data.calc_loop_triangles()
    assert not report["game_generated"]
    assert report["glb_triangles"]["128"] == len(author.data.loop_triangles), report["glb_triangles"]
    assert report["deviation"]["source_to_game"]["max_m"] > 0.003  # the knob is missing


if __name__ == "__main__":
    if "--" in sys.argv:
        folder = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
        folder.mkdir(parents=True, exist_ok=False)
        check(folder)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            check(Path(tmp))
