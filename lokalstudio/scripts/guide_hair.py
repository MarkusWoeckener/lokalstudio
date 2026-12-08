"""Interpolate editable hair curves on a rigid scalp and bake guide-tip inertia."""

from bisect import bisect_right
from collections import defaultdict
from itertools import accumulate, count
import math
import random

import bpy
from bpy_extras.mesh_utils import mesh_linked_triangles
from mathutils import Matrix, Vector, geometry
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import numpy as np


def guide_points(spline, transform):
    if spline.use_cyclic_u:
        raise ValueError("Hair guides must be open, ordered from root to tip.")
    if spline.type == "POLY":
        return [transform @ p.co.xyz for p in spline.points]
    if spline.type == "BEZIER":
        points = spline.bezier_points
        path = [points[0].co]
        for a, b in zip(points, list(points)[1:]):
            path.extend(geometry.interpolate_bezier(a.co, a.handle_right, b.handle_left, b.co,
                                                    max(2, spline.resolution_u + 1))[1:])
        return [transform @ p for p in path]
    raise ValueError("Use Poly or Bezier splines for the hair guides.")


def offsets(path, count):
    lengths = [0.0, *accumulate((b - a).length for a, b in zip(path, path[1:]))]
    if lengths[-1] == 0:
        raise ValueError("Each guide needs a root and a distinct tip or intermediate point.")
    result = []
    for step in range(count - 1):
        distance = lengths[-1] * step / (count - 1)
        i = bisect_right(lengths, distance) - 1
        t = (distance - lengths[i]) / (lengths[i + 1] - lengths[i])
        result.append(path[i].lerp(path[i + 1], t) - path[0])
    return [*result, path[-1] - path[0]]


def distribute_roots(mesh, transform, paths, density, part_by_islands):
    vertices = [transform @ v.co for v in mesh.vertices]
    mesh.calc_loop_triangles()
    faces = [tuple(tri.vertices) for tri in mesh.loop_triangles]
    areas = list(accumulate(geometry.area_tri(*(vertices[i] for i in tri)) for tri in faces))
    if not areas or areas[-1] <= 0:
        raise ValueError("The scalp needs a surface with positive area.")
    surface = BVHTree.FromPolygons(vertices, faces, all_triangles=True)
    islands = [0] * len(faces)
    if part_by_islands:
        for island, triangles in enumerate(mesh_linked_triangles(mesh)):
            for tri in triangles:
                islands[tri.index] = island
    roots = []
    for path in paths:
        root, _, face, _ = surface.find_nearest(path[0])
        roots.append((root, islands[face]))
    if len({tuple(root) for root, _ in roots}) != len(roots):
        raise ValueError("Place guide roots at distinct positions on the scalp.")
    if set(islands) - {island for _, island in roots}:
        raise ValueError("Place at least one guide root inside each scalp island.")
    count = round(areas[-1] * density)
    if count < len(roots):
        raise ValueError("Increase density to allow at least one strand per guide.")
    rng = random.Random(13)
    for _ in range(count - len(roots)):
        face = bisect_right(areas, rng.random() * areas[-1])
        a, b, c = (vertices[i] for i in faces[face])
        u, v = math.sqrt(rng.random()), rng.random()
        roots.append(((1 - u) * a + u * ((1 - v) * b + v * c), islands[face]))
    return roots


def grow_strands(curves, paths, roots):
    guides_by_island = defaultdict(list)
    for i, (_, island) in enumerate(roots[:len(paths)]):
        guides_by_island[island].append(i)
    trees = {}
    for island, indices in guides_by_island.items():
        tree = KDTree(len(indices))
        for i in indices:
            tree.insert(roots[i][0], i)
        tree.balance()
        trees[island] = tree
    count = max(16, max(map(len, paths)))
    profiles = [offsets(path, count) for path in paths]
    for root, island in roots:
        nearest = trees[island].find_n(root, min(3, len(guides_by_island[island])))
        _, owner, distance = nearest[0]
        if distance == 0:
            weights = [(owner, 1.0)]
        else:
            weights = [(i, (distance / d) ** 2) for _, i, d in nearest]
        total = sum(w for _, w in weights)
        strand = curves[owner].data.splines.new("POLY")
        strand.points.add(count - 1)
        for j, point in enumerate(strand.points):
            offset = sum((profiles[i][j] * (w / total) for i, w in weights), Vector())
            point.co = (*(root + offset), 1)
            point.radius = 1.0 - 0.85 * j / (count - 1)


def tip_motion(tip, transforms, dt):
    # Exact underdamped spring step with the current rigid tip as its equilibrium.
    # At rest the spring has zero displacement and velocity, preserving the style.
    position, velocity = transforms[0] @ tip, Vector()
    damping, frequency = 5.0, 13.0
    decay = math.exp(-damping * dt)
    cosine, sine = math.cos(frequency * dt), math.sin(frequency * dt) / frequency
    stiffness = damping ** 2 + frequency ** 2
    for matrix in transforms:
        goal = matrix @ tip
        delta = position - goal
        position = goal + decay * (cosine * delta + sine * (velocity + damping * delta))
        velocity = decay * (cosine * velocity - sine * (stiffness * delta + damping * velocity))
        yield matrix.inverted().to_3x3() @ (position - goal)


def bake_motion(obj, motion, start):
    obj.shape_key_add(name="Rest")
    for axis, label in enumerate("XYZ"):
        magnitude = max(abs(delta[axis]) for delta in motion)
        if magnitude < 1e-9:
            continue
        key = obj.shape_key_add(name="Tip motion " + label, from_mix=False)
        key.slider_min = -1
        index = 0
        for strand in obj.data.splines:
            for j in range(len(strand.points)):
                key.data[index].co[axis] += magnitude * (j / (len(strand.points) - 1)) ** 2
                index += 1
        for frame, delta in enumerate(motion, start):
            key.value = delta[axis] / magnitude
            key.keyframe_insert(data_path="value", frame=frame)


def scalp_vertices(scalp):
    vertices = scalp.data.vertices
    coordinates = np.empty(len(vertices) * 3, dtype=np.float32)
    vertices.foreach_get("co", coordinates)
    return coordinates


def section_registry(scene, scalp, guides, size):
    """Remember actual outputs so duplicates and external object references survive a rebuild."""
    tag = "lokalstudio_hairstyles"
    if tag not in scene:
        scene[tag] = {}
    styles = scene[tag]
    for style in styles.values():
        if style["scalp"] == scalp and style["guides"] == guides:
            break
    else:
        key = next(str(i) for i in count() if str(i) not in styles)
        styles[key] = {"scalp": scalp, "guides": guides, "sections": {}}
        style = styles[key]
    sections = style["sections"]
    for key, obj in list(sections.items()):
        if obj is None or scene not in obj.users_scene:
            del sections[key]
            continue
        if len(obj.users_scene) != 1:
            raise ValueError(f"Separate the shared hair section {obj.name} before regenerating.")
        if int(key) >= size:
            # The scene registry and one collection each own a reference.
            users = bpy.data.user_map(subset={obj})[obj]
            if users - {scene, *obj.users_collection} or obj.use_fake_user or len(obj.users_collection) != 1:
                raise ValueError(f"Remove external references to obsolete hair section {obj.name} first.")
            del sections[key]
            bpy.data.objects.remove(obj, do_unlink=True)
    return sections


def hairstyle(plan, dest):
    scene = bpy.context.scene
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    scalp, guides = (bpy.context.view_layer.objects[plan[k]] for k in ("scalp", "guides"))
    if scalp.type != "MESH" or guides.type != "CURVE":
        raise ValueError("Choose a scalp mesh and a curve object containing the guides.")
    density = plan["density_per_cm2"]
    simulate = plan.get("simulate", False)
    part_by_islands = plan.get("part_by_islands", False)
    if type(density) not in (int, float) or not math.isfinite(density) or density <= 0:
        raise ValueError("density_per_cm2 must be a positive finite number.")
    if type(simulate) is not bool:
        raise ValueError("simulate must be true or false.")
    if type(part_by_islands) is not bool:
        raise ValueError("part_by_islands must be true or false.")
    if simulate:
        scene.frame_set(scene.frame_start)
    graph = bpy.context.evaluated_depsgraph_get()
    rest = scalp.evaluated_get(graph).matrix_world.copy()
    origin = Matrix.Translation(rest.translation)
    binding = rest.inverted() @ origin
    unit = scene.unit_settings.scale_length if scene.unit_settings.system != "NONE" else 1.0
    source = guides.evaluated_get(graph)
    curve = source.to_curve(graph, apply_modifiers=True)
    paths = [guide_points(s, origin.inverted() @ source.matrix_world) for s in curve.splines]
    source.to_curve_clear()
    if not paths:
        raise ValueError("Add at least one guide spline.")
    roots = distribute_roots(scalp.evaluated_get(graph).data, binding.inverted(), paths,
                             density * (100 * unit) ** 2, part_by_islands)
    sections = section_registry(scene, scalp, guides, len(paths))
    curves = []
    for i in range(len(paths)):
        name = f"{guides.name} Hair {i + 1}"
        data = bpy.data.curves.new(name, "CURVE")
        data.dimensions = "3D"
        data.bevel_depth = 0.00005 / unit
        if guides.active_material:
            data.materials.append(guides.active_material)
        obj = sections.get(str(i))
        if obj is None:
            obj = bpy.data.objects.new(name, data)
            scene.collection.objects.link(obj)
            sections[str(i)] = obj
        else:
            obj.data = data
        obj.parent = scalp
        obj.matrix_parent_inverse = binding
        curves.append(obj)
    grow_strands(curves, paths, roots)
    # Keep the editable source in the Outliner without drawing rigid guide fibres.
    guides.hide_set(True)
    if not guides.hide_render:
        if len(guides.users_scene) > 1 or not guides.is_editable:
            raise ValueError("Disable render visibility for shared or linked guides before generating.")
        guides.hide_render = True
    if simulate:
        matrices = []
        reference = scalp_vertices(scalp.evaluated_get(graph))
        for frame in range(scene.frame_start, scene.frame_end + 1):
            scene.frame_set(frame)
            evaluated = scalp.evaluated_get(graph)
            if not np.array_equal(scalp_vertices(evaluated), reference):
                raise ValueError("Use a rigid scalp patch parented to the head object or bone.")
            matrices.append(evaluated.matrix_world @ binding)
        dt = scene.render.fps_base / scene.render.fps
        for obj, path, (root, _) in zip(curves, paths, roots):
            motion = list(tip_motion(root + path[-1] - path[0], matrices, dt))
            bake_motion(obj, motion, scene.frame_start)
        scene.frame_set(scene.frame_start)
    bpy.ops.wm.save_as_mainfile(filepath=str(dest / "modell.blend"), compress=True)
    return dict(bestanden=True, guides=len(paths), strands=len(roots), density_per_cm2=density,
                simulated=simulate, sections=[o.name for o in curves])
