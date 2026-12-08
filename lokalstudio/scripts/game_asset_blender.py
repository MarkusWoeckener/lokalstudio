"""Blender stages of the game-asset handoff: prepare the bake setup, then compare.

prepare: join the detailed source, reduce it to a game mesh (or take the author's, or
         regenerate it from the construction plan), measure two-way deviation and
         save the bake setup.
compare: import each baked GLB beside the source, measure it again and render
         the same views with the same light.
Run through game_asset.py.
"""

import json
import math
from pathlib import Path
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from game_asset import worst  # noqa: E402
from plan_game_blender import regenerate  # noqa: E402
from plan_mesh import SURFACE_ATTRIBUTE, SURFACES  # noqa: E402
from uv_atlas import mark_unwrap_seams  # noqa: E402

SOURCE_NAME = "Game source"
GAME_NAME = "Game mesh"
NEUTRAL = "Game neutral"
SILHOUETTE_SIN = math.sin(math.radians(15))
SAMPLES = 40000
RENDERABLE = {"MESH", "CURVE", "SURFACE", "FONT", "META"}


# ---------------------------------------------------------------- geometry

def triangles(obj):
    """World-space vertices and triangle indices of a mesh object (scene units)."""
    mesh = obj.data
    mesh.calc_loop_triangles()
    verts = np.empty(len(mesh.vertices) * 3, dtype=np.float64)
    mesh.vertices.foreach_get("co", verts)
    matrix = np.array(obj.matrix_world)
    verts = verts.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]
    tris = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int64)
    mesh.loop_triangles.foreach_get("vertices", tris)
    return verts, tris.reshape(-1, 3)


def triangle_surfaces(obj):
    """Plan surface index of each loop triangle (-1 where unknown), or None without the attribute."""
    attribute = obj.data.attributes.get(SURFACE_ATTRIBUTE)
    if attribute is None or attribute.domain != "FACE":
        return None
    values = np.empty(len(obj.data.polygons), dtype=np.int32)
    attribute.data.foreach_get("value", values)
    obj.data.calc_loop_triangles()
    polygons = np.empty(len(obj.data.loop_triangles), dtype=np.int64)
    obj.data.loop_triangles.foreach_get("polygon_index", polygons)
    return values[polygons] - 1


def merged_triangles(objects):
    parts = [triangles(o) for o in objects]
    verts, tris, offset = [], [], 0
    for v, t in parts:
        verts.append(v)
        tris.append(t + offset)
        offset += len(v)
    return np.concatenate(verts), np.concatenate(tris)


class Surface:
    """Sample points with normals on a triangle surface and a BVH for nearest queries."""

    def __init__(self, verts, tris, seed, surfaces=None):
        if not len(tris):
            raise ValueError("The surface has no triangles.")
        self.verts, self.tris = verts, tris
        a, b, c = (verts[tris[:, i]] for i in range(3))
        cross = np.cross(b - a, c - a)
        length = np.linalg.norm(cross, axis=1)
        normals = np.divide(cross, length[:, None], out=np.zeros_like(cross), where=length[:, None] > 0)
        area = length / 2
        if area.sum() <= 0:
            raise ValueError("The surface has no area.")
        rng = np.random.default_rng(seed)
        pick = rng.choice(len(tris), SAMPLES, p=area / area.sum())
        s, t = np.sqrt(rng.random(SAMPLES)), rng.random(SAMPLES)
        points = ((1 - s)[:, None] * a[pick] + (s * (1 - t))[:, None] * b[pick]
                  + (s * t)[:, None] * c[pick])
        # Vertices hold the extremes of narrow protrusions that random samples can miss.
        vertex_normals = np.zeros_like(verts)
        for i in range(3):
            np.add.at(vertex_normals, tris[:, i], cross)
        vn = np.linalg.norm(vertex_normals, axis=1)
        used = vn > 0
        vertex_normals = vertex_normals[used] / vn[used, None]
        self.points = np.concatenate([points, verts[used]])
        # Plan surface of each sample where the mesh records it (-1: unknown).
        self.known = None
        if surfaces is not None:
            per_vertex = np.full(len(verts), -1)
            for i in range(3):
                per_vertex[tris[:, i]] = surfaces
            self.known = np.concatenate([surfaces[pick], per_vertex[used]])
        self.labels = None
        self.normals = np.concatenate([normals[pick], vertex_normals])
        self.bvh = BVHTree.FromPolygons(verts.tolist(), tris.tolist(), all_triangles=True)
        self.area = float(area.sum())

    def distances_to(self, other):
        find = other.bvh.find_nearest
        return np.array([find(Vector(p))[3] for p in self.points])


def stats(values, scale):
    if not len(values):
        return None
    values = values * scale
    return {"max_m": float(values.max()), "mean_m": float(values.mean()),
            "p95_m": float(np.percentile(values, 95)), "samples": int(len(values))}


class Labels:
    """Which plan surface (outside, inside) a sample belongs to, from the regenerated mesh.

    A sample takes the label of the nearest regenerated face that faces the same way.
    Nearness alone fails where a coarse inside surface lies farther from the drawn
    inside than the outside skin does across a thin wall.
    """

    def __init__(self, obj):
        verts, tris = triangles(obj)
        values = triangle_surfaces(obj)
        self.trees = [BVHTree.FromPolygons(verts.tolist(), tris[values == i].tolist(), all_triangles=True)
                      if np.any(values == i) else None for i in range(len(SURFACES))]

    def __call__(self, surface):
        if surface.labels is None:
            labels = surface.known.copy() if surface.known is not None else np.full(len(surface.points), -1)
            for k in np.flatnonzero(labels < 0):
                point, normal, best = Vector(surface.points[k]), Vector(surface.normals[k]), math.inf
                for i, tree in enumerate(self.trees):
                    hit = tree.find_nearest(point) if tree else (None,) * 4
                    if hit[0] is not None and hit[3] < best and hit[1].dot(normal) > 0:
                        labels[k], best = i, hit[3]
            surface.labels = labels
        return surface.labels


def region_mask(surface, region, scale, labels=None):
    if "surface" in region:
        return labels(surface) == SURFACES.index(region["surface"])
    if "box" in region:
        low, high = (np.array(corner, dtype=np.float64) / scale for corner in region["box"])
        return np.all((surface.points >= low) & (surface.points <= high), axis=1)
    view = np.array(region["silhouette"], dtype=np.float64)
    view /= np.linalg.norm(view)
    return np.abs(surface.normals @ view) < SILHOUETTE_SIN


def deviation(source, game, regions, scale, labels=None):
    """Two-way surface deviation, overall and per region, in meters."""
    forward = source.distances_to(game)   # how far the source lies from the game mesh
    backward = game.distances_to(source)  # how far the game mesh lies from the source
    result = {"source_to_game": stats(forward, scale), "game_to_source": stats(backward, scale),
              "regions": []}
    for region in regions:
        a, b = region_mask(source, region, scale, labels), region_mask(game, region, scale, labels)
        result["regions"].append({"name": region["name"],
                                  "source_to_game": stats(forward[a], scale),
                                  "game_to_source": stats(backward[b], scale)})
    return result


def within(result, tolerance, regions):
    if tolerance is not None and worst(result) > tolerance:
        return False
    for region, measured in zip(regions, result["regions"]):
        limit = region.get("tolerance", tolerance)
        value = worst(measured)
        if limit is not None and (value is None or value > limit):
            return False
    return True


# ---------------------------------------------------------------- prepare

def source_parts(name, exclude):
    scene = bpy.context.scene
    obj = scene.objects.get(name)
    collections = [scene.collection, *scene.collection.children_recursive]
    collection = next((c for c in collections if c.name == name), None)
    if obj is not None and collection is not None:
        raise ValueError(f"'{name}' names both an object and a collection; rename one.")
    if obj is not None:
        if obj.type not in RENDERABLE:
            raise ValueError(f"The source '{name}' has no surface.")
        return [obj]
    if collection is None:
        raise ValueError(f"No object or collection named '{name}' in the scene.")
    parts = [o for o in collection.all_objects
             if o.type in RENDERABLE and not o.hide_render and o != exclude]
    if not parts:
        raise ValueError(f"The collection '{name}' contains no rendered surface.")
    return parts


def joined_source(parts):
    """One world-space mesh object with the evaluated surfaces and materials of all parts."""
    scene = bpy.context.scene
    graph = bpy.context.evaluated_depsgraph_get()
    pieces = []
    for part in parts:
        mesh = bpy.data.meshes.new_from_object(part.evaluated_get(graph), preserve_all_data_layers=True,
                                               depsgraph=graph)
        mesh.transform(part.matrix_world)
        if part.matrix_world.determinant() < 0:
            mesh.flip_normals()
        piece = bpy.data.objects.new(part.name + " (joined)", mesh)
        scene.collection.objects.link(piece)
        pieces.append(piece)
    target = pieces[0]
    if len(pieces) > 1:
        with bpy.context.temp_override(active_object=target, object=target,
                                       selected_objects=pieces, selected_editable_objects=pieces):
            bpy.ops.object.join()
    target.name = SOURCE_NAME
    target.data.name = SOURCE_NAME
    target.data.calc_loop_triangles()
    if not target.data.loop_triangles:
        raise ValueError("The source has no faces.")
    return target


def neutral_material():
    material = bpy.data.materials.get(NEUTRAL) or bpy.data.materials.new(NEUTRAL)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (0.6, 0.6, 0.6, 1)
    shader.inputs["Roughness"].default_value = 0.6
    return material


def repair(edit, size):
    """Remove folded and sliver triangles left by edge collapse.

    A triangle flipped over its neighbor shades as a crease, and a sliver turns over
    or collapses in UV space; either one makes every unwrap overlap or collapse.
    Each such triangle loses its shortest edge until none is left.
    """
    sliver = math.radians(8)
    for _ in range(60):
        edit.normal_update()
        bad = {f for e in edit.edges if len(e.link_faces) == 2
               and e.link_faces[0].normal.dot(e.link_faces[1].normal) < -0.85
               for f in e.link_faces}
        bad |= {f for f in edit.faces if min(loop.calc_angle() for loop in f.loops) < sliver}
        if not bad:
            return
        edges, used = [], set()
        for face in sorted(bad, key=lambda f: f.calc_area()):
            edge = min(face.edges, key=lambda e: e.calc_length())
            if not used.intersection(edge.verts):
                edges.append(edge)
                used.update(v for vert in edge.verts for v in [vert] + [e.other_vert(vert) for e in vert.link_edges])
        bmesh.ops.collapse(edit, edges=edges, uvs=True)
        bmesh.ops.dissolve_degenerate(edit, dist=size * 1e-6, edges=edit.edges[:])


def rebuilt(mesh):
    """A fresh mesh with the same faces, materials, smoothing and UV layers.

    Faces added by bmesh edits can carry stale selection data that makes Smart UV
    Project skip them (seen in Blender 5.3); a mesh built from plain data unwraps fully.
    """
    fresh = bpy.data.meshes.new(mesh.name)
    fresh.from_pydata([v.co[:] for v in mesh.vertices], [], [p.vertices[:] for p in mesh.polygons])
    for material in mesh.materials:
        fresh.materials.append(material)
    for key in ("material_index", "use_smooth"):
        values = [getattr(p, key) for p in mesh.polygons]
        fresh.polygons.foreach_set(key, values)
    order = [i for p in mesh.polygons for i in p.loop_indices]
    for uv in mesh.uv_layers:
        coords = np.empty(len(mesh.loops) * 2, dtype=np.float32)
        uv.uv.foreach_get("vector", coords)
        layer = fresh.uv_layers.new(name=uv.name, do_init=False)
        layer.uv.foreach_set("vector", coords.reshape(-1, 2)[order].ravel())
        layer.active_render = uv.active_render
    fresh.update()
    bpy.data.meshes.remove(mesh)
    return fresh


def reduced(source, target):
    """Collapse-decimated copy of the source with at most `target` triangles, if reachable."""
    scene = bpy.context.scene
    total = len(source.data.loop_triangles)
    ratio = min(1.0, target / total)
    mesh = None
    for _ in range(8):
        if mesh is not None:
            bpy.data.meshes.remove(mesh)
        probe = bpy.data.objects.new("Game reduction", source.data)
        scene.collection.objects.link(probe)
        modifier = probe.modifiers.new("Reduce", "DECIMATE")
        modifier.decimate_type = "COLLAPSE"
        modifier.ratio = ratio
        modifier.use_collapse_triangulate = True
        graph = bpy.context.evaluated_depsgraph_get()
        mesh = bpy.data.meshes.new_from_object(probe.evaluated_get(graph), preserve_all_data_layers=True,
                                               depsgraph=graph)
        bpy.data.objects.remove(probe)
        edit = bmesh.new()
        edit.from_mesh(mesh)
        size = max(source.dimensions) or 1
        bmesh.ops.dissolve_degenerate(edit, dist=size * 1e-6, edges=edit.edges[:])
        bmesh.ops.triangulate(edit, faces=[f for f in edit.faces if len(f.verts) > 3])
        repair(edit, size)
        bmesh.ops.delete(edit, geom=[v for v in edit.verts if not v.link_faces], context="VERTS")
        edit.to_mesh(mesh)
        edit.free()
        mesh = rebuilt(mesh)
        count = len(mesh.polygons)
        if count <= target or ratio < 1e-4:
            break
        ratio *= target / count * 0.995
    return mesh, count


def prepare(args):
    regions = json.loads(Path(args.regions).read_text("utf-8"))["regions"] if args.regions else []
    scene = bpy.context.scene
    scale = scene.unit_settings.scale_length
    author = None
    if args.game_mesh is not None and args.plan is not None:
        raise ValueError("Give either a game mesh or a construction plan, not both.")
    if args.game_mesh is not None:
        author = scene.objects.get(args.game_mesh)
        if author is None or author.type != "MESH":
            raise ValueError(f"The game mesh '{args.game_mesh}' must name a mesh object in the scene.")
    for name in (SOURCE_NAME, GAME_NAME):
        if name in bpy.data.objects:
            raise ValueError(f"Rename the existing object '{name}'; the handoff uses that name.")
    parts = source_parts(args.source, author)
    if author in parts:
        raise ValueError("The game mesh must be separate from the source.")
    source = joined_source(parts)
    source.hide_render = True
    source_tris = len(source.data.loop_triangles)
    source_surface = Surface(*triangles(source), seed=1, surfaces=triangle_surfaces(source))
    labels = None

    def measure(obj):
        obj.data.calc_loop_triangles()
        graph = bpy.context.evaluated_depsgraph_get()
        evaluated = obj.evaluated_get(graph)
        mesh = bpy.data.meshes.new_from_object(evaluated, depsgraph=graph)
        probe = bpy.data.objects.new("Game measure", mesh)
        probe.matrix_world = obj.matrix_world
        surface = Surface(*triangles(probe), seed=2)
        count = len(mesh.loop_triangles)
        bpy.data.objects.remove(probe)
        bpy.data.meshes.remove(mesh)
        return count, deviation(source_surface, surface, regions, scale, labels)

    search, seams, regeneration, found, comparison = [], None, None, [], None
    if author is not None:
        game = author
        count, measured = measure(game)
        search.append({"triangles": count, "worst_m": worst(measured)})
    elif args.plan is not None:
        settings = {key: getattr(args, key) / scale for key in ("outside", "inside", "sweep_path", "section")}
        if args.lead_in is not None:
            settings["lead_in"] = args.lead_in / scale
        game, regeneration, found = regenerate(args.plan, settings, GAME_NAME)
        labels = Labels(game)
        if not game.data.materials:
            game.data.materials.append(neutral_material())
        seams = mark_unwrap_seams(game)
        count, measured = measure(game)
        # The same budget spent by reducing the detailed source, for comparison.
        mesh, reduced_count = reduced(source, count)
        probe = bpy.data.objects.new("Game reduction probe", mesh)
        scene.collection.objects.link(probe)
        _, reduced_measured = measure(probe)
        bpy.data.objects.remove(probe)
        bpy.data.meshes.remove(mesh)
        comparison = {"triangles": reduced_count, "deviation": reduced_measured}
    else:
        game = bpy.data.objects.new(GAME_NAME, bpy.data.meshes.new(GAME_NAME))
        scene.collection.objects.link(game)
        trials = {}

        def trial(target):
            mesh, count = reduced(source, target)
            if count in trials:
                bpy.data.meshes.remove(mesh)
                return count
            previous = game.data
            game.data = mesh
            _, measured = measure(game)
            game.data = previous
            trials[count] = (mesh, measured)
            search.append({"requested": target, "triangles": count, "worst_m": worst(measured)})
            return count

        high = min(args.triangles or source_tris, source_tris)
        chosen = trial(high)
        if (args.tolerance is not None or any("tolerance" in r for r in regions)) \
                and within(trials[chosen][1], args.tolerance, regions):
            low = 12
            for _ in range(9):
                if high <= low * 1.05:
                    break
                middle = int(math.sqrt(low * high))
                count = trial(middle)
                if within(trials[count][1], args.tolerance, regions):
                    chosen = min(chosen, count)
                    high = middle
                else:
                    low = middle
        old = game.data
        game.data = trials[chosen][0]
        bpy.data.meshes.remove(old)
        game.data.name = GAME_NAME
        for count, (mesh, _) in trials.items():
            if count != chosen:
                bpy.data.meshes.remove(mesh)
        if not game.data.materials:
            game.data.materials.append(neutral_material())
        seams = mark_unwrap_seams(game)
        count, measured = measure(game)
    if not source.data.materials:
        source.data.materials.append(neutral_material())
    diagonal = (Vector(source.dimensions)).length
    ray = args.ray_distance / scale if args.ray_distance else min(
        max(3 * worst(measured) / scale, 0.002 * diagonal), 0.1 * diagonal)
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(args.setup).resolve()), copy=True)
    Path(args.measure).write_text(json.dumps({
        "source": args.source,
        "source_parts": [p.name for p in parts],
        "source_object": source.name,
        "source_triangles": source_tris,
        "game_object": game.name,
        "game_generated": author is None and args.plan is None,
        "regeneration": regeneration,
        "intrusions": found,
        "reduction_at_budget": comparison,
        "game_triangles": count,
        "search": search,
        "seams": seams,
        "deviation": measured,
        "ray_distance": ray,
        "scale_length": scale,
    }, indent=2), "utf-8")


# ---------------------------------------------------------------- compare

def frame(scene, points, direction, center, extent=None):
    """Orthographic camera looking along `direction`, fitting the points or a given extent."""
    direction = Vector(direction).normalized()
    rotation = direction.to_track_quat("-Z", "Y").to_matrix()
    local = (np.asarray(points) - center) @ np.array(rotation)
    if extent is None:
        extent = 2 * max(np.abs(local[:, 0]).max(), np.abs(local[:, 1]).max())
    depth = float(np.abs(local).max()) * 4 + 1e-3
    data = bpy.data.cameras.new("Game compare")
    data.type = "ORTHO"
    data.ortho_scale = extent * 1.15
    data.clip_start, data.clip_end = depth / 1000, depth * 4
    camera = bpy.data.objects.new("Game compare", data)
    scene.collection.objects.link(camera)
    camera.matrix_world = Matrix.Translation(Vector(center) - direction * depth * 1.5) @ rotation.to_4x4()
    return camera


def views(center, size, regions, scale):
    result = [("front", (0, 1, 0), center, None), ("side", (-1, 0, 0), center, None),
              ("oblique", (1, 1.6, -0.9), center, None)]
    box = next((r for r in regions if "box" in r), None)
    if box is not None:
        low, high = (Vector(c) / scale for c in box["box"])
        result.append(("close-up " + box["name"], (0.35, 1, -0.35), (low + high) / 2,
                       max(high - low) * 1.3))
    else:
        result.append(("close-up", (0.35, 1, -0.35), center, size / 3))
    return result


def project_masks(project, subjects, folder):
    """Render isolated opaque geometry through the saved camera at delivery resolution."""
    if project.camera is None:
        return {"unavailable": "The project scene has no active camera."}
    graph = bpy.context.evaluated_depsgraph_get()
    camera = project.camera.evaluated_get(graph)
    scene = bpy.data.scenes.new("Project silhouette")
    scene.frame_set(project.frame_current, subframe=project.frame_subframe)
    data = camera.data.copy()
    data.animation_data_clear()
    data.dof.use_dof = False
    view = bpy.data.objects.new("Silhouette camera", data)
    scene.collection.objects.link(view)
    view.matrix_world = camera.matrix_world.copy()
    scene.camera = view
    render = scene.render
    for key in ("resolution_x", "resolution_y", "resolution_percentage", "pixel_aspect_x", "pixel_aspect_y",
                "use_border", "use_crop_to_border", "border_min_x", "border_min_y", "border_max_x", "border_max_y"):
        setattr(render, key, getattr(project.render, key))
    render.engine = "CYCLES"
    scene.cycles.samples = 8
    scene.cycles.use_denoising = False
    render.film_transparent = True
    render.image_settings.file_format = "PNG"
    render.image_settings.color_mode = "RGBA"
    scene.view_layers[0].material_override = bpy.data.materials.new("Opaque silhouette")
    info = {"camera": camera.name, "frame": project.frame_current, "projection": data.type,
            "world_matrix": [list(row) for row in view.matrix_world], "lens_mm": data.lens,
            "ortho_scale": data.ortho_scale, "shift": [data.shift_x, data.shift_y],
            "sensor_fit": data.sensor_fit, "sensor_mm": [data.sensor_width, data.sensor_height],
            "clip": [data.clip_start, data.clip_end], "pixel_aspect": [render.pixel_aspect_x, render.pixel_aspect_y],
            "resolution_percentage": render.resolution_percentage,
            "project_resolution": [render.resolution_x, render.resolution_y],
            "border": ([render.border_min_x, render.border_min_y, render.border_max_x, render.border_max_y]
                       if render.use_border else None), "crop_to_border": render.use_crop_to_border, "masks": {}}
    for label, objects in subjects:
        # Link the source parts themselves so Blender evaluates render-only modifiers,
        # curves, and their dependencies in the render graph.
        hidden = [obj.hide_render for obj in objects]
        for obj in objects:
            scene.collection.objects.link(obj)
            obj.hide_render = False
        path = f"silhouette-{label.split()[0]}.png"
        render.filepath = str(folder / path)
        bpy.ops.render.render(scene=scene.name, write_still=True)
        info["masks"][label] = path
        for obj, was_hidden in zip(objects, hidden):
            scene.collection.objects.unlink(obj)
            obj.hide_render = was_hidden
    return info


def compare(args):
    info = json.loads(Path(args.measure).read_text("utf-8"))
    regions = json.loads(Path(args.regions).read_text("utf-8"))["regions"] if args.regions else []
    scene = bpy.context.scene
    scale = scene.unit_settings.scale_length
    source = scene.objects[info["source_object"]]
    labels = Labels(scene.objects[info["game_object"]]) if info["regeneration"] else None
    for obj in scene.objects:
        obj.hide_render = True
    subjects = [("source", [source])]
    source_surface = Surface(*triangles(source), seed=1, surfaces=triangle_surfaces(source))
    measured = None
    glb_triangles = {}
    for size in args.sizes:
        before = set(scene.objects)
        result = bpy.ops.import_scene.gltf(filepath=str(Path(args.folder) / str(size) / "modell.glb"))
        if "FINISHED" not in result:
            raise RuntimeError(f"GLB import failed: {size}")
        meshes = [o for o in set(scene.objects) - before if o.type == "MESH"]
        for obj in set(scene.objects) - before:
            obj.hide_render = obj.type != "MESH"
        for obj in meshes:
            obj.data.calc_loop_triangles()
        glb_triangles[size] = sum(len(o.data.loop_triangles) for o in meshes)
        if measured is None:
            game_verts, game_tris = merged_triangles(meshes)
            measured = deviation(source_surface, Surface(game_verts, game_tris, seed=2), regions, scale, labels)
            dimensions = {"source_m": ((np.ptp(source_surface.verts, axis=0)) * scale).tolist(),
                          "game_m": (np.ptp(game_verts[np.unique(game_tris)], axis=0) * scale).tolist()}
            flat = []
            for obj in meshes:
                copy = obj.copy()
                copy.data = obj.data.copy()
                scene.collection.objects.link(copy)
                for slot in copy.material_slots:
                    material = slot.material.copy()
                    for link in list(material.node_tree.links):
                        if link.to_socket.name == "Normal" and link.to_node.type == "BSDF_PRINCIPLED":
                            material.node_tree.links.remove(link)
                    slot.material = material
                flat.append(copy)
        subjects.append((f"{size} px", meshes))
    parts = [scene.objects[name] for name in info["source_parts"]]
    screen = project_masks(scene, [("source", parts), *subjects[1:]], Path(args.folder))
    subjects.append(("no normal map", flat))
    for obj in [o for _, objs in subjects for o in objs]:
        obj.hide_render = True

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = False
    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = args.resolution
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1
    scene.render.use_border = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.use_compositing = scene.render.use_sequencer = False
    scene.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("Game compare")
    world.color = (0.18, 0.18, 0.18)
    world.use_nodes = False
    scene.world = world
    sun = bpy.data.objects.new("Game compare key", bpy.data.lights.new("Game compare key", "SUN"))
    sun.data.energy = 3.5
    sun.data.angle = math.radians(2)
    scene.collection.objects.link(sun)
    # A low key from the upper left of every view rakes across relief.
    sun.rotation_euler = Vector((0.9, 1.0, -0.55)).to_track_quat("-Z", "Y").to_euler()

    verts = source_surface.verts
    low, high = verts.min(axis=0), verts.max(axis=0)
    center, size = (low + high) / 2, float(np.linalg.norm(high - low))
    rendered = []
    out = Path(args.folder) / "views"
    out.mkdir()
    for index, (label, direction, focus, extent) in enumerate(views(center, size, regions, scale)):
        camera = frame(scene, verts, direction, np.asarray(focus, dtype=np.float64), extent)
        scene.camera = camera
        row = {"view": label, "images": []}
        for name, objects in subjects:
            for obj in objects:
                obj.hide_render = False
            path = out / f"{index}-{name.replace(' ', '-')}.png"
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            for obj in objects:
                obj.hide_render = True
            row["images"].append({"subject": name, "path": f"views/{path.name}"})
        rendered.append(row)
    Path(args.result).write_text(json.dumps({
        "glb_triangles": {str(k): v for k, v in glb_triangles.items()},
        "deviation": measured,
        "dimensions": dimensions,
        "screen_space": screen,
        "views": rendered,
    }, indent=2), "utf-8")


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    stages = parser.add_subparsers(dest="stage", required=True)
    first = stages.add_parser("prepare")
    first.add_argument("setup")
    first.add_argument("measure")
    first.add_argument("--source", required=True)
    first.add_argument("--game-mesh")
    first.add_argument("--triangles", type=int)
    first.add_argument("--tolerance", type=float)
    first.add_argument("--regions")
    first.add_argument("--ray-distance", type=float)
    first.add_argument("--plan")
    for name in ("--outside", "--inside", "--sweep-path", "--section", "--lead-in"):
        first.add_argument(name, type=float)
    second = stages.add_parser("compare")
    second.add_argument("folder")
    second.add_argument("measure")
    second.add_argument("result")
    second.add_argument("--sizes", type=int, nargs="+", required=True)
    second.add_argument("--regions")
    second.add_argument("--resolution", type=int, default=480)
    second.add_argument("--samples", type=int, default=16)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    (prepare if args.stage == "prepare" else compare)(args)


if __name__ == "__main__":
    main()
