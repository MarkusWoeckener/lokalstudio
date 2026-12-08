"""Run the game-asset handoff on an intact ring and its filled-in simplification."""

import json
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_game_asset import SCRIPT, run


def check(folder, script):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    bpy.ops.mesh.primitive_torus_add(major_segments=48, minor_segments=12, major_radius=0.75, minor_radius=0.25)
    intact = bpy.context.object
    intact.name = "Intact ring"
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=1, depth=0.3)
    filled = bpy.context.object
    filled.name = "Filled ring"
    source = filled.copy()
    source.name = "Ring"
    scene.collection.objects.link(source)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.5, depth=1)
    cutter = bpy.context.object
    cutter.hide_render = True
    opening = source.modifiers.new("Opening at render time", "BOOLEAN")
    opening.operation = "DIFFERENCE"
    opening.object = cutter
    opening.show_viewport = False
    material = bpy.data.materials.new("Ceramic")
    intact.data.materials.append(material)
    filled.data.materials.append(material)
    bpy.ops.object.camera_add(location=(0, 0, 4))
    camera = bpy.context.object
    camera.name = "Delivery camera"
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 4
    camera.data.shift_x = 0.125
    scene.camera = camera
    scene.render.resolution_x, scene.render.resolution_y = 640, 360
    scene.render.resolution_percentage = 50
    blend = folder / "ring.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    for game, status in ((intact, "preserved"), (filled, "closed")):
        output = folder / status
        process, report = run(blend, output, source.name, "--game-mesh", game.name,
                              "--triangles", "2000", "--size", "64", script=script)
        assert process.returncode == 0, process.stderr
        screen = report["screen_space"]
        assert screen["camera"] == camera.name and screen["projection"] == "ORTHO"
        assert screen["resolution_px"] == [320, 180] and screen["shift"] == [0.125, 0]
        result = screen["comparisons"]["64 px"]
        opening, = result["openings"]
        assert opening["status"] == status and 4700 < opening["source_area_px"] < 5200
        assert abs(opening["bounds_xyxy"][0] - 80) <= 1  # camera shift at delivery scale
        assert (output / result["image"]).is_file() and status in (output / "report.md").read_text("utf-8")
        distance = result["source_to_game_max_px"]
        assert (distance == 0 if game == intact else 38 < distance < 42), result
        assert "game_to_source" in report["deviation"]
        print(status, json.dumps(result))


if __name__ == "__main__":
    destination, *installed = sys.argv[sys.argv.index("--") + 1:]
    folder = Path(destination).resolve()
    folder.mkdir(parents=True, exist_ok=False)
    check(folder, Path(installed[0]) / "scripts/game_asset.py" if installed else SCRIPT)
