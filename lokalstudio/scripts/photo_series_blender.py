"""Blender stage of photo_series.py: level, scale, crop and clean a reconstructed mesh.

Saves the model with one camera per photo and renders the photo comparison.
"""
import json
from pathlib import Path
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_device import RenderDevice

NAME = "Photo model"
VIEW_SIZE = 900
# Keep separate parts of a subject and drop the fragments that float around a reconstruction.
KEEP_SHARE = 0.02


def parts(count, triangles):
    """Label the connected part of each vertex."""
    label = np.arange(count)
    edges = np.concatenate([triangles[:, :2], triangles[:, 1:]])
    while True:
        low = np.minimum(label[edges[:, 0]], label[edges[:, 1]])
        new = label.copy()
        np.minimum.at(new, label[edges[:, 0]], low)
        np.minimum.at(new, label[edges[:, 1]], low)
        while not np.array_equal(new, new[new]):
            new = new[new]
        if np.array_equal(new, label):
            return label
        label = new


def level(up, first):
    """Rotation to Z up with the first photo taken from the front (-Y)."""
    up, turn = np.array(up), np.array(first["rotation"])
    ahead = turn[2] - up * (turn[2] @ up)
    if np.linalg.norm(ahead) < 1e-3:  # the first photo looks straight down or up
        ahead = -turn[1] + up * (turn[1] @ up)
    ahead /= np.linalg.norm(ahead)
    return np.array([np.cross(ahead, up), ahead, up])


def affine(linear, shift):
    matrix = np.eye(4)
    matrix[:3, :3], matrix[:3, 3] = linear, shift
    return matrix


def coordinates(mesh):
    values = np.empty(len(mesh.vertices) * 3)
    mesh.vertices.foreach_get("co", values)
    return values.reshape(-1, 3)


def import_mesh(path):
    bpy.ops.wm.obj_import(filepath=str(path), forward_axis="Y", up_axis="Z")
    objects = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not objects:
        raise ValueError("The reconstruction contains no mesh.")
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    if len(objects) > 1:
        bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = obj.data.name = NAME
    return obj


def clean(obj, inside):
    """Remove cropped, degenerate and loose triangles. Return how many and the open edges left."""
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    before = len(bm.faces)
    bmesh.ops.delete(bm, geom=[v for v, keep in zip(bm.verts, inside) if not keep], context="VERTS")
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-12)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    if not bm.faces:
        raise ValueError("Nothing of the model lies inside the crop box.")
    bm.verts.index_update()
    triangles = np.array([[v.index for v in f.verts] for f in bm.faces])
    label = parts(len(bm.verts), triangles)[triangles[:, 0]]
    area = np.bincount(label, weights=[f.calc_area() for f in bm.faces])
    loose = area[label] < KEEP_SHARE * area.max()
    bmesh.ops.delete(bm, geom=[f for f, drop in zip(bm.faces, loose) if drop], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    open_edges = sum(e.is_boundary for e in bm.edges)
    bm.to_mesh(mesh)
    bm.free()
    return before - len(mesh.polygons), open_edges


def materials(obj):
    """Opaque Principled materials with the photo texture, ready for the bake handoff."""
    for attribute in list(obj.data.color_attributes):
        obj.data.color_attributes.remove(attribute)
    for slot in obj.material_slots:
        tree = slot.material.node_tree
        image = next((n.image for n in tree.nodes if n.type == "TEX_IMAGE" and n.image), None)
        tree.nodes.clear()
        output = tree.nodes.new("ShaderNodeOutputMaterial")
        shader = tree.nodes.new("ShaderNodeBsdfPrincipled")
        shader.inputs["Roughness"].default_value = 0.8
        tree.links.new(shader.outputs[0], output.inputs["Surface"])
        if image:
            image.pack()
            texture = tree.nodes.new("ShaderNodeTexImage")
            texture.image = image
            tree.links.new(texture.outputs["Color"], shader.inputs["Base Color"])


def add_cameras(scan, cameras, transform, points):
    collection = bpy.data.collections.new("Photo cameras")
    bpy.context.scene.collection.children.link(collection)
    turn = transform[:3, :3] / np.cbrt(np.linalg.det(transform[:3, :3]))
    objects = []
    for row in cameras:
        data = bpy.data.cameras.new(row["photo"])
        width, height = row["size"]
        longest = max(width, height)
        data.sensor_fit = "HORIZONTAL" if width >= height else "VERTICAL"
        data.sensor_width = data.sensor_height = 36
        # Blender has one focal length, along the longer side. The render pixel aspect carries the other.
        focal = np.array(row["focal"])
        main = focal[0] if width >= height else focal[1]
        data.lens = 36 * main / longest
        offset = (np.array(row["center"]) - [width / 2, height / 2]) * main / focal / longest
        data.shift_x, data.shift_y = -offset[0], offset[1]
        position = transform[:3, :3] @ np.array(row["position"]) + transform[:3, 3]
        distance = np.linalg.norm(points - position, axis=1)
        data.clip_end = 2 * distance.max()
        data.clip_start = max(distance.min() / 2, data.clip_end * 1e-5)
        facing = turn @ np.array(row["rotation"]).T @ np.diag([1, -1, -1])
        obj = bpy.data.objects.new("Photo " + Path(row["photo"]).stem, data)
        obj.matrix_world = Matrix(affine(facing, position).tolist())
        data.background_images.new().image = bpy.data.images.load(str(scan / "photos" / row["photo"]))
        data.show_background_images = True
        collection.objects.link(obj)
        objects.append(obj)
    bpy.context.view_layer.update()
    return objects


def spread(objects, center, count=4):
    """Cameras that look from the most different directions, beginning with the first."""
    rays = np.array([np.array(o.matrix_world.translation) - center for o in objects])
    rays /= np.linalg.norm(rays, axis=1)[:, None]
    chosen = [0]
    while len(chosen) < min(count, len(objects)):
        nearest = (rays @ rays[chosen].T).max(axis=1)
        nearest[chosen] = 2
        chosen.append(int(nearest.argmin()))
    return chosen


def pixel_aspect(scene, focal):
    scene.render.pixel_aspect_x = max(1, focal[1] / focal[0])
    scene.render.pixel_aspect_y = max(1, focal[0] / focal[1])


def compare(stage, scan, obj, rows, cameras):
    """Render the textured model without added light, then its bare surface under a side light."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.use_denoising = False
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format = "PNG"
    scene.render.resolution_percentage = 100
    scene.world = bpy.data.worlds.new("Neutral")
    scene.world.use_nodes = True
    sky = next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND")
    sky.inputs["Color"].default_value = (0.3, 0.3, 0.3, 1)
    sun = bpy.data.objects.new("Side light", bpy.data.lights.new("Side light", "SUN"))
    sun.data.energy = 2
    scene.collection.objects.link(sun)
    plain = bpy.data.materials.new("Surface only")
    plain.use_nodes = True
    shader = next(n for n in plain.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = (0.5, 0.5, 0.5, 1)
    shader.inputs["Roughness"].default_value = 1
    glow = []
    for slot in obj.material_slots:
        tree = slot.material.node_tree
        texture = next((n for n in tree.nodes if n.type == "TEX_IMAGE"), None)
        if texture:
            output = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
            emission = tree.nodes.new("ShaderNodeEmission")
            tree.links.new(texture.outputs["Color"], emission.inputs["Color"])
            tree.links.new(emission.outputs[0], output.inputs["Surface"])
            glow.append((tree, emission, output))
    chosen = spread(cameras, coordinates(obj.data).mean(axis=0))
    device = RenderDevice(images=2 * len(chosen))
    for kind, samples, override in (("textured", 4, None), ("plain", 16, plain)):
        bpy.context.view_layer.material_override = override
        scene.cycles.samples = samples
        for number, index in enumerate(chosen, 1):
            width, height = rows[index]["size"]
            factor = VIEW_SIZE / max(width, height)
            scene.render.resolution_x, scene.render.resolution_y = round(width * factor), round(height * factor)
            pixel_aspect(scene, rows[index]["focal"])
            scene.camera = cameras[index]
            sun.matrix_world = cameras[index].matrix_world @ Matrix.Rotation(-0.9, 4, "Y") @ Matrix.Rotation(-0.6, 4, "X")
            scene.render.filepath = str(stage / "views" / f"{number}-{kind}.png")
            device.render(scene)
    bpy.context.view_layer.material_override = None
    bpy.data.materials.remove(plain)
    for tree, emission, output in glow:
        tree.nodes.remove(emission)
        shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
        tree.links.new(shader.outputs[0], output.inputs["Surface"])
    pixel_aspect(scene, rows[0]["focal"])
    scene.camera = cameras[0]
    scene.render.resolution_x, scene.render.resolution_y = rows[0]["size"]
    scene.render.filepath = "//"
    return [{"camera": rows[index]["photo"], "textured": f"{number}-textured.png", "plain": f"{number}-plain.png"}
            for number, index in enumerate(chosen, 1)]


def main():
    job_file, stage = (Path(a) for a in sys.argv[sys.argv.index("--") + 1:])
    job = json.loads(job_file.read_text("utf-8"))
    scan = Path(job["scan"])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    units = bpy.context.scene.unit_settings
    units.system, units.scale_length = "METRIC", 1
    obj = import_mesh(scan / job["mesh"])
    # Positions in the frame shared with the cameras.
    points = coordinates(obj.data) @ np.array(job["mesh_axes"], float).T
    inside = np.ones(len(points), bool)
    for crop in job["crops"]:
        frame = np.array(crop["frame"])
        shown = points @ frame[:3, :3].T + frame[:3, 3]
        inside &= ((shown >= crop["box"][:3]) & (shown <= crop["box"][3:])).all(axis=1)
    turn = level(job["up"], job["cameras"][0])
    obj.data.vertices.foreach_set("co", (points @ turn.T).ravel())
    removed, open_edges = clean(obj, inside)
    points = coordinates(obj.data)
    low, high = points.min(axis=0), points.max(axis=0)
    scale = job["scale"] or 1 / (high - low).max()
    origin = np.array([*(low + high)[:2] / 2, low[2]])
    obj.data.vertices.foreach_set("co", ((points - origin) * scale).ravel())
    obj.data.shade_smooth()
    obj.data.update()
    obj["scale_known"] = job["scale"] is not None
    materials(obj)
    transform = affine(turn * scale, -origin * scale)
    cameras = add_cameras(scan, job["cameras"], transform, coordinates(obj.data))
    views = compare(stage, scan, obj, job["cameras"], cameras)
    blend = stage / "model.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend), compress=True)
    if stage in scan.parents:  # the finished folder moves as a whole
        bpy.ops.file.make_paths_relative()
        bpy.ops.wm.save_mainfile(compress=True)
    (stage / "model.json").write_text(json.dumps({
        "object": NAME, "triangles": len(obj.data.polygons), "open_edges": open_edges,
        "removed_triangles": removed, "size": ((high - low) * scale).tolist(),
        "transform": transform.tolist(), "views": views}), "utf-8")


if __name__ == "__main__":
    main()
