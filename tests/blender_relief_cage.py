"""Run in background Blender with -- INSTALLED_SKILL FRESH_PROJECT_DIRECTORY."""

import json
import math
import os
from pathlib import Path
import subprocess
import sys

import bpy
from mathutils import Vector
import numpy as np


def walls(name, steps, detailed):
    vertices, faces = [], []
    for side in (1, -1):
        start = len(vertices)
        for j in range(steps + 1):
            for i in range(steps + 1):
                x, y = 2*i/steps - 1, 2*j/steps - 1
                depth = .044 * math.exp(-((x-.22)/.065)**2) if detailed and side == 1 else 0
                vertices.append((x, y, -side*(.016 + depth)))
        for j in range(steps):
            for i in range(steps):
                a = start + j*(steps+1) + i
                face = (a, a+1, a+steps+2, a+steps+1)
                faces.append(face if side == 1 else face[::-1])
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    for face in mesh.polygons:
        face.use_smooth = detailed
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def compare(folder, objects):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 8
    scene.cycles.max_bounces = 0
    scene.cycles.use_denoising = False
    scene.render.resolution_x = scene.render.resolution_y = 320
    scene.render.resolution_percentage = 100
    bpy.ops.object.camera_add(location=(0, 0, 0))
    camera = scene.camera = bpy.context.object
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 2.2
    camera.data.clip_start = .001
    bpy.ops.object.light_add(type="SUN")
    sun = bpy.context.object
    sun.data.energy = 3
    report = {}
    for side, view in ((1, "groove"), (-1, "neighbor")):
        # Camera in the gap. Suppress cast shadows from the other wall for all views.
        camera.rotation_euler = (0, 0 if side == 1 else math.pi, 0)
        sun.rotation_euler = Vector((side*3, 1, -side)).to_track_quat("-Z", "Y").to_euler()
        profiles = {}
        for label, obj in objects.items():
            for other in objects.values():
                other.hide_render = other != obj
                other.visible_shadow = False
            path = folder / f"{view}-{label}.png"
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            img = bpy.data.images.load(str(path))
            rgba = np.empty(len(img.pixels), dtype=np.float32)
            img.pixels.foreach_get(rgba)
            # Profiles across the entire groove, measured in 16 consecutive height bands.
            x = side*((np.arange(320)+.5)/320*2.2-1.1)
            strip = rgba.reshape(320, 320, 4)[16:304, abs(x-.22)<.16, 0]
            profiles[label] = strip.reshape(16,18,-1).mean(axis=1)
            bpy.data.images.remove(img)
        for label, bands in profiles.items():
            contrast = np.ptp(bands, axis=1)
            result = {"min_band_contrast": float(min(contrast)), "max_band_contrast": float(max(contrast))}
            if view == "groove" and label == "cage":
                source = profiles["source"]
                result["min_profile_correlation"] = min(float(np.corrcoef(a,b)[0,1])
                                                        for a,b in zip(source, bands))
                result["min_contrast_ratio"] = float(min(contrast / np.ptp(source, axis=1)))
            report[f"{view}-{label}"] = result
    (folder/"measurements.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2), flush=True)
    assert report["groove-source"]["min_band_contrast"] > .15
    assert report["groove-uniform"]["max_band_contrast"] < .025, "Uniform setup must lose the groove"
    assert report["neighbor-source"]["max_band_contrast"] < .025
    assert report["neighbor-uniform"]["min_band_contrast"] > .08, "Uniform setup must transfer the groove"
    assert report["neighbor-cage"]["max_band_contrast"] < .025, "Neighbor must stay clear"
    assert report["groove-cage"]["min_profile_correlation"] > .92
    assert report["groove-cage"]["min_contrast_ratio"] > .8, "Groove must survive along its length"


def check(skill, folder):
    folder.mkdir(parents=True, exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    source = walls("Sculpt", 128, True)
    # A formed sheet carries the groove through to its outer skin. A ray
    # starting beyond that skin can transfer its motif to the opposite wall.
    source.modifiers.new("Sheet thickness", "SOLIDIFY").thickness = .002
    target = walls("Walls", 4, False)
    finish = bpy.data.materials.new("Clay")
    finish.use_nodes = True
    for obj in (target, source):
        obj.data.materials.append(finish)
    cage = target.copy()
    cage.data = target.data.copy()
    cage.name = "Projection cage"
    bpy.context.collection.objects.link(cage)
    for vertex in cage.data.vertices:
        vertex.co.z -= math.copysign(.006 + .002*vertex.co.x, vertex.co.z)
        vertex.co.z += .25
    cage.location.z = -.25  # Same world-space fit, different object origin.
    cage.hide_render = True
    cage.hide_set(True)
    blend = folder / "channel.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    target.hide_render = True
    objects = {"source": source}
    for label, options in (("uniform", []), ("cage", ["--cage", cage.name])):
        dest = folder / label
        subprocess.run(["python", str(skill/"scripts/bake_asset.py"), str(blend), target.name, str(dest),
                        "--detail-source", source.name, "--ray-distance", ".16", "--size", "512", *options],
                       check=True, env=dict(os.environ, LOKALSTUDIO_BLENDER=bpy.app.binary_path))
        before = set(bpy.context.scene.objects)
        bpy.ops.import_scene.gltf(filepath=str(dest/"modell.glb"))
        mapped, = set(bpy.context.scene.objects) - before
        assert mapped.type == "MESH" and len(mapped.data.uv_layers) == 1
        objects[label] = mapped
    compare(folder, objects)

    # Vertex and polygon counts alone cannot detect a reordered face.
    sys.path.insert(0, str(skill/"scripts"))
    from bake_asset import cage_geometry
    cage.data.polygons[0].flip()
    cage.data.update()
    graph = bpy.context.evaluated_depsgraph_get()
    try:
        cage_geometry(bpy.context.scene, cage.name, target.evaluated_get(graph), source, graph)
    except ValueError as exc:
        assert "topology" in str(exc), exc
    else:
        raise AssertionError("Accepted a cage with mismatched corner order")


if __name__ == "__main__":
    check(*(Path(p).resolve() for p in sys.argv[sys.argv.index("--")+1:]))
