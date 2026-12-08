"""Compare the installed material importer on a UV plane under a grazing sun."""
import os
from pathlib import Path
from statistics import mean
import subprocess
import sys

import bpy
from mathutils import Vector


def texture(path, size, rows):
    image = bpy.data.images.new(path.stem, width=size, height=size, alpha=False)
    image.colorspace_settings.name = "Non-Color"
    image.pixels.foreach_set([value / 255 for rgb in rows for value in (*rgb, 255)])
    image.filepath_raw = str(path)
    image.file_format = "PNG"
    image.save()
    bpy.data.images.remove(image)


def fixture(project):
    maps = project / "textures"
    maps.mkdir(parents=True)
    for name, rgb in (("color", (180, 150, 110)), ("rough", (93,) * 3),
                      ("metal", (27,) * 3), ("orm", (212, 93, 27))):
        texture(maps / (name + ".png"), 1, [rgb])
    # A slanted trench descends over a broad lower wall and rises over a narrow upper wall.
    normals = []
    for y in range(64):
        for x in range(64):
            distance = y - 30 - (x - 32) / 4
            slope = -0.5 if -12 <= distance < 0 else 1 if 0 <= distance < 6 else 0
            normal = Vector((slope / 4, -slope, 1)).normalized()
            normals.append(tuple(round((v + 1) * 127.5) for v in normal))
    texture(maps / "gl.png", 64, normals)
    texture(maps / "dx.png", 64, [(r, 255 - g, b) for r, g, b in normals])

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add()
    bpy.ops.object.camera_add(location=(0, 0, 3), rotation=(0, 0, 0))
    scene.camera = bpy.context.object
    scene.camera.data.type = "ORTHO"
    scene.camera.data.ortho_scale = 2
    bpy.ops.object.light_add(type="SUN")
    bpy.context.object.rotation_euler = Vector((0, -1, -.35)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.object.data.energy = 3
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 8
    scene.cycles.use_denoising = False
    scene.render.resolution_x = scene.render.resolution_y = 128
    scene.render.resolution_percentage = 100
    bpy.ops.wm.save_as_mainfile(filepath=str(project / "plane.blend"))


def check_saved(project, name):
    bpy.ops.wm.open_mainfile(filepath=str(project / (name + ".blend")))
    nodes = bpy.data.objects["Plane"].active_material.node_tree.nodes
    shader = nodes.get("Principled BSDF")
    for node in nodes:
        if node.type == "TEX_IMAGE":
            color = Path(node.image.filepath).stem == "color"
            assert node.image.colorspace_settings.name == ("sRGB" if color else "Non-Color")
            assert node.image.packed_file
    for slot, channel, expected in (("Roughness", "Green", 93), ("Metallic", "Blue", 27)):
        link = shader.inputs[slot].links[0]
        source = link.from_node
        index = 0
        if name == "packed":
            assert source.type == "SEPARATE_COLOR" and source.mode == "RGB"
            assert link.from_socket.name == channel
            source = source.inputs["Color"].links[0].from_node
            index = {"Green": 1, "Blue": 2}[channel]
        assert round(source.image.pixels[index] * 255) == expected
    png = project / (name + ".png")
    bpy.context.scene.render.filepath = str(png)
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(str(png))
    image.colorspace_settings.name = "Non-Color"
    pixels = [round(v * 255) for v in image.pixels[:]]

    def wall(y):
        return mean(pixels[4 * (128 * y + x)] for x in range(60, 68))

    lower, upper, flat = wall(49), wall(66), wall(90)
    assert lower > flat + 15 and upper < flat - 15, (lower, flat, upper)
    print(f"{name}: lower wall {lower:.1f}, flat {flat:.1f}, upper wall {upper:.1f} (red / 255)")
    return pixels


def check(python, skill, project):
    fixture(project)
    apply = [python, str(skill / "scripts/look.py"), "apply", "plane.blend"]
    for name, args in (("separate", ["--roughness-map", "textures/rough.png", "--metal-map",
                                     "textures/metal.png", "--normal-map", "textures/gl.png"]),
                       ("packed", ["--orm-map", "textures/orm.png", "--normal-map",
                                   "textures/dx.png", "--normal-convention", "directx"])):
        subprocess.run([*apply, name + ".blend", "--object", "Plane", "--albedo", "textures/color.png",
                        *args], cwd=project, env={**os.environ, "LOKALSTUDIO_BLENDER": bpy.app.binary_path},
                       check=True)
    (project / "textures").rename(project / "original textures")
    separate, packed = (check_saved(project, name) for name in ("separate", "packed"))
    difference = max(abs(a - b) for a, b in zip(separate, packed, strict=True))
    print(f"Maximum rendered channel difference: {difference}/255")
    assert difference <= 1


if __name__ == "__main__":
    python, skill, project = sys.argv[sys.argv.index("--") + 1:]
    check(python, Path(skill).resolve(), Path(project).resolve())
