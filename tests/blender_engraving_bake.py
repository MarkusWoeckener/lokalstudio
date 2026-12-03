"""Compare a sculpt and its reimported game mesh under two-sided raking light.

Run in background Blender with --python-exit-code 1. An optional directory
after -- retains the blend, normal atlas, portable GLB and comparison images.
"""

import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import bmesh
import bpy
import numpy as np
from mathutils import Vector


def plate(name, steps, engraved):
    """The same clipped outline and through-hole at two mesh resolutions."""
    vertices, faces, indices, boundary = [], [], {}, set()

    def vertex(i, j, side):
        key = (i, j, side)
        if key not in indices:
            x, y = 2*i/steps - 1, 2*j/steps - 1
            y -= 1.6 * max(0, x-.5) * max(0, y-.5)
            depth = 0
            if engraved:
                if side == 1:
                    distance = math.hypot(x, y-.16) - .32
                    depth = .011 * math.exp(-(distance/.019)**2)
                elif abs(x) < .43:
                    depth = sum(.009 * math.exp(-((y-level+.42*abs(x))/.022)**2)
                                for level in (-.38, -.64))
            indices[key] = len(vertices)
            vertices.append((x, y, side*(.046-depth)))
        return indices[key]

    for j in range(steps):
        for i in range(steps):
            if steps//8 <= i < steps//4 and steps//8 <= j < steps//4:
                continue
            corners = [(i, j), (i+1, j), (i+1, j+1), (i, j+1)]
            for side in (1, -1):
                face = [vertex(*p, side) for p in corners]
                faces.append(face if side == 1 else face[::-1])
            for a, b in zip(corners, corners[1:] + corners[:1]):
                if (b, a) in boundary:
                    boundary.remove((b, a))
                else:
                    boundary.add((a, b))
    panel_face_count = len(faces)
    for a, b in sorted(boundary):
        faces.append([vertex(*a, -1), vertex(*b, -1), vertex(*b, 1), vertex(*a, 1)])
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    if engraved:
        for poly in mesh.polygons:
            poly.use_smooth = poly.index < panel_face_count
    else:
        edit = bmesh.new()
        edit.from_mesh(mesh)
        for edge in edit.edges:
            center = all(abs(v.co.x) < 1e-7 for v in edge.verts)
            edge.seam = center or edge.calc_face_angle() > .25
        edit.to_mesh(mesh)
        edit.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def render_pair(folder, source, mapped):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 12
    scene.cycles.use_denoising = False
    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = 480
    scene.render.resolution_percentage = 100
    bpy.ops.object.camera_add()
    camera = scene.camera = bpy.context.object
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 2.2
    bpy.ops.object.light_add(type="SUN")
    light = bpy.context.object
    light.data.energy = 3
    light.data.angle = .04
    for side, view in ((1, "front"), (-1, "back")):
        camera.location = (0, 0, side*4)
        camera.rotation_euler = (0, 0 if side == 1 else math.pi, 0)
        # Rake from the upper left, at an angle to both arms of the chevrons.
        light.rotation_euler = Vector((side*2.4, -4.5, -side*1.45)).to_track_quat("-Z", "Y").to_euler()
        images = []
        for obj, label in ((source, "source"), (mapped, "glb")):
            source.hide_render = obj != source
            mapped.hide_render = obj != mapped
            path = folder / f"{view}-{label}.png"
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            image = bpy.data.images.load(str(path))
            pixels = np.empty(480*480*4, dtype=np.float32)
            image.pixels.foreach_get(pixels)
            images.append(pixels.reshape(480,480,4))
            bpy.data.images.remove(image)
        ref, glb = images
        # Coordinates match the plaque on both sides (+Y up, X mirrored on B).
        y, x = ((axis+.5)/480*2.2-1.1 for axis in np.indices((480,480)))
        x *= side
        ring = abs(np.hypot(x,y-.16)-.32) < .055
        chevrons = (abs(x) < .41) & (np.minimum(abs(y+.38+.42*abs(x)),
                                                abs(y+.64+.42*abs(x))) < .055)
        motif, clear = (ring, chevrons) if side == 1 else (chevrons, ring)
        assert np.array_equal(ref[:,:,3] > .5, glb[:,:,3] > .5), view + " silhouette or hole"
        for label, mask in (("grooves", motif), ("UV seam", motif & (abs(x) < .025))):
            a, b = ref[:,:,0][mask], glb[:,:,0][mask]
            corr = np.corrcoef(a,b)[0,1]
            amplitude = b.std()/a.std()
            print(view, label, "correlation", round(corr,3), "contrast ratio", round(amplitude,3))
            assert a.std() > .025 and corr > .87 and .72 < amplitude < 1.28, (view,label)
        spread = np.percentile(glb[:,:,0][clear], 99) - np.percentile(glb[:,:,0][clear], 1)
        print(view, "opposite motif field, brightness spread", round(spread,4))
        assert spread < .025, view + " opposite-face leakage"


def check(folder):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    source = plate("Engraving", 160, True)
    target = plate("Plate", 8, False)
    mat = bpy.data.materials.new("Plate finish")
    mat.use_nodes = True
    source.data.materials.append(mat)
    target.data.materials.append(mat)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = .1
    source.hide_render = True  # A sculpt is commonly hidden in the authoring file.
    target.hide_set(True)
    source.select_set(True)
    bpy.context.view_layer.objects.active = source
    blend = folder / "plate.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    script = Path(__file__).resolve().parents[1] / "lokalstudio/scripts/bake_asset.py"
    dest = folder / "asset"
    subprocess.run(["python", str(script), str(blend), target.name, str(dest), "--detail-source",
                    source.name, "--ray-distance", ".04", "--size", "1024"], check=True,
                   env=dict(os.environ, LOKALSTUDIO_BLENDER=bpy.app.binary_path))
    target.hide_render = True
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(dest/"modell.glb"))
    mapped, = [o for o in set(bpy.context.scene.objects)-before if o.type == "MESH"]
    target.data.calc_loop_triangles()
    mapped.data.calc_loop_triangles()
    assert len(mapped.data.loop_triangles) == len(target.data.loop_triangles)
    assert len(mapped.data.uv_layers) == 1
    # Require two actual UV coordinates at each interior vertex of the
    # central seam on both faces of the delivered asset.
    centers = {}
    uvs = mapped.data.uv_layers.active.uv
    for loop in mapped.data.loops:
        point = mapped.matrix_world @ mapped.data.vertices[loop.vertex_index].co
        if abs(point.x) < 1e-5 and abs(point.y) < .99:
            key = (round(point.y, 4), round(point.z, 4))
            centers.setdefault(key, set()).add(tuple(uvs[loop.index].vector))
    assert len(centers) == 14 and all(len(coords) >= 2 for coords in centers.values()), centers
    print("Triangles, source vs GLB:", 2*len(source.data.polygons), len(mapped.data.loop_triangles))
    render_pair(folder, source, mapped)


if __name__ == "__main__":
    if "--" in sys.argv:
        folder = Path(sys.argv[sys.argv.index("--")+1]).resolve()
        folder.mkdir(parents=True, exist_ok=False)
        check(folder)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            check(Path(tmp))
