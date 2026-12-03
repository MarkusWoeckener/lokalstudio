"""Make independent project inputs, or inspect an installed skill's GLB outputs.

Use background Blender with --python-exit-code 1 --python THIS_FILE -- make DIR.
Run the installed bake on the two objects, then on the target alone. Use
-- check PAIR.glb SINGLE.glb to measure their embedded normals after reimport.
"""

import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector, geometry
import numpy as np


GROOVES = (-.009, .001, .011)


def medallion(name, detailed):
    sectors = 192 if detailed else 48
    rings = 80 if detailed else 1
    vertices, faces = [], []
    for side in (1, -1):
        center = len(vertices)
        vertices.append((0, 0, side * .0015))
        for r in range(1, rings + 1):
            for i in range(sectors):
                angle = math.tau * i / sectors
                x = .03 * r / rings * math.cos(angle)
                y = .021 * r / rings * math.sin(angle)
                depth = 0
                if detailed and side == 1:
                    for j, groove in enumerate(GROOVES):
                        end = max(abs(y) - (.006 + .002 * j), 0)
                        depth += .0004 * math.exp(-((x-groove)**2 + end**2) / .001**2)
                vertices.append((x, y, side * .0015 - depth))
            start = center + 1 + (r - 1) * sectors
            for i in range(sectors):
                a, b = start + i, start + (i + 1) % sectors
                face = (center, a, b) if r == 1 else (a-sectors, a, b, b-sectors)
                faces.append(face if side == 1 else face[::-1])
        if side == 1:
            front_rim = start
    panel_faces = len(faces)
    for i in range(sectors):
        j = (i + 1) % sectors
        faces.append((start+i, start+j, front_rim+j, front_rim+i))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    for face in mesh.polygons:
        face.use_smooth = detailed and face.index < panel_faces
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mat = bpy.data.materials.new(name + " finish")
    mat.use_nodes = True
    color = (.5, .52, .54, 1) if detailed else (.19, .29, .24, 1)
    mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = color
    mesh.materials.append(mat)
    return obj


def make(folder):
    folder.mkdir(parents=True, exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    medallion("Feinschnitt", True)
    medallion("Rohling", False).hide_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / "anhaenger.blend"))


def check(path, detailed):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    obj, = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    mesh = obj.data
    assert len(mesh.polygons) == 192 and len(mesh.uv_layers) == 1
    shader = next(n for n in mesh.materials[0].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    normal = shader.inputs["Normal"].links[0].from_node
    assert normal.type == "NORMAL_MAP" and normal.space == "TANGENT"
    image = normal.inputs["Color"].links[0].from_node.image
    assert image.packed_file
    pixels = np.empty(len(image.pixels), dtype=np.float32)
    image.pixels.foreach_get(pixels)
    width, height = image.size[:]
    xy = pixels.reshape(height, width, 4)[:, :, :2] * 2 - 1

    def tilt(x, y, side):
        hit, point, _, index = obj.ray_cast(Vector((x, y, side*.01)), Vector((0, 0, -side)))
        assert hit and abs(point.z - side*.0015) < 1e-6
        face = mesh.polygons[index]
        coords = [mesh.vertices[i].co for i in face.vertices]
        uvs = [mesh.uv_layers.active.uv[i].vector.to_3d() for i in face.loop_indices]
        uv = geometry.barycentric_transform(point, *coords, *uvs)
        return float(np.linalg.norm(xy[int(uv.y*height), int(uv.x*width)]))

    report = {}
    for side, name in ((1, "front"), (-1, "back")):
        for center in (*GROOVES, -.019):
            samples = [tilt(center + dx, y, side) for dx in np.linspace(-.0014, .0014, 17)
                       for y in np.linspace(-.004, .004, 7)]
            p90 = float(np.percentile(samples, 90))
            report[f"{name} {center*1000:+.0f} mm"] = round(p90, 4)
            if detailed and side == 1 and center in GROOVES:
                assert p90 > .15, report
            else:
                assert max(samples) < .03, report
    print(path.name, "normal XY magnitude (90th percentile)", json.dumps(report))


if __name__ == "__main__":
    mode, *paths = sys.argv[sys.argv.index("--")+1:]
    if mode == "make":
        make(Path(paths[0]).resolve())
    elif mode == "check":
        pair, single = [Path(p).resolve(strict=True) for p in paths]
        check(pair, True)
        check(single, False)
    else:
        raise ValueError("Use make or check.")
