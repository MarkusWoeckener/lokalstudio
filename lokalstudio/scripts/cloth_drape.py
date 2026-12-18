"""Drape the evaluated garment at the project's current pose in a metre-scale solver scene."""

import math
import time
from collections import defaultdict

import bpy
import numpy as np
from mathutils import Vector

from assembly_fit import intrusion_check
from mesh_distance import coords, surface, world_triangles


# Solver steps per frame, collision iterations and the settling rule for each quality.
# Standard keeps the settings the command used before qualities existed.
QUALITIES = {
    "preview": dict(steps=5, collision=2, still_mm=1.0, still_frames=4, max_frames=160),
    "standard": dict(steps=8, collision=4, still_mm=0.5, still_frames=8, max_frames=240),
    "final": dict(steps=16, collision=6, still_mm=0.25, still_frames=12, max_frames=360),
}


def proxy(scene, name, points, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points.tolist(), [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    return obj


def settle(scene, cloth, collider, pins_by_weight, stiffness, preset):
    collider.modifiers.new("Body contact", "COLLISION")
    collider.collision.thickness_outer = 0.003
    group = cloth.vertex_groups.new(name="Pins")
    for weight, indices in pins_by_weight.items():
        group.add(indices, weight, "REPLACE")
    mod = cloth.modifiers.new("Fabric", "CLOTH")
    mod.settings.vertex_group_mass = group.name
    mod.settings.quality = preset["steps"]
    mod.settings.bending_model = "ANGULAR"
    mod.settings.bending_stiffness = stiffness
    mod.settings.air_damping = 3
    mod.collision_settings.collision_quality = preset["collision"]
    mod.collision_settings.distance_min = 0.003
    mod.collision_settings.use_self_collision = True
    mod.collision_settings.self_distance_min = 0.004
    scene.render.fps = 24
    scene.gravity = (0, 0, -9.81)
    scene.frame_end = mod.point_cache.frame_end = preset["max_frames"]
    graph = bpy.context.evaluated_depsgraph_get()
    quiet_frames = 0
    previous = None
    for frame in range(1, scene.frame_end + 1):
        scene.frame_set(frame)
        current = coords(cloth.evaluated_get(graph))
        if not np.isfinite(current).all():
            raise ValueError("The cloth solver produced invalid positions. Check the cut and initial fit.")
        if previous is not None:
            motion = float(np.linalg.norm(current - previous, axis=1).max())
            quiet_frames = quiet_frames + 1 if motion <= preset["still_mm"] / 1000 else 0
            if quiet_frames >= preset["still_frames"]:
                break
        previous = current
    return current, frame, quiet_frames >= preset["still_frames"], motion


def collision_body(body, graph, scale):
    evaluated = body.evaluated_get(graph)
    points = coords(evaluated) * scale
    faces = world_triangles(evaluated)
    return points, faces, surface(evaluated, points, closed=True, tris=faces)


def edge_stretch(rest, settled, polygons):
    """Largest relative lengthening of a cut edge, in percent of its rest length."""
    edges = {tuple(sorted((poly[i], poly[i - 1]))) for poly in polygons for i in range(len(poly))}
    pairs = np.array(sorted(edges))
    before = np.linalg.norm(rest[pairs[:, 0]] - rest[pairs[:, 1]], axis=1)
    after = np.linalg.norm(settled[pairs[:, 0]] - settled[pairs[:, 1]], axis=1)
    used = before > 0
    return float((after[used] / before[used] - 1).max()) * 100


def drape(plan, dest):
    started = time.perf_counter()
    quality = plan.get("quality", "standard")
    if quality not in QUALITIES:
        raise ValueError("Use quality preview, standard or final.")
    scene = bpy.context.scene
    view_layer = bpy.context.view_layer
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    graph = bpy.context.evaluated_depsgraph_get()
    body, garment = (bpy.context.view_layer.objects[plan[key]] for key in ("body", "garment"))
    if body == garment or body.type != "MESH" or garment.type != "MESH":
        raise ValueError("Select separate body and garment meshes in the current view layer.")
    if not garment.is_editable or garment.override_library:
        raise ValueError("Make the garment object local before draping it.")
    stiffness = float(plan["bending_stiffness"])
    if not math.isfinite(stiffness) or not 0 <= stiffness <= 10000:
        raise ValueError("Use a finite bending stiffness between 0 and 10000.")
    scale = scene.unit_settings.scale_length if scene.unit_settings.system != "NONE" else 1.0
    body_points, body_faces, _ = collision_body(body, graph, scale)
    cut = garment.evaluated_get(graph)
    start = coords(cut) * scale
    polygons = [tuple(p.vertices) for p in cut.data.polygons]
    if not polygons:
        raise ValueError("The garment needs faces.")
    group = cut.vertex_groups[plan["pin_group"]].index
    pins_by_weight = defaultdict(list)
    for vertex in cut.data.vertices:
        for membership in vertex.groups:
            if membership.group == group and membership.weight > 0:
                pins_by_weight[membership.weight].append(vertex.index)
    anchors = pins_by_weight.get(1.0, [])
    if not pins_by_weight or len(anchors) == len(start):
        raise ValueError("The garment needs some pin influence and some freedom to move.")
    mesh = bpy.data.meshes.new_from_object(cut, preserve_all_data_layers=True, depsgraph=graph)
    transform = cut.matrix_world.copy()
    inverse = transform.inverted()

    # Only the requested body and the frozen cut participate in this simulation.
    solver = bpy.data.scenes.new("Drape simulation")
    collider = proxy(solver, "Collider", body_points, body_faces)
    cloth = proxy(solver, "Cut", start, polygons)
    bpy.context.window.scene = solver
    solve_started = time.perf_counter()
    settled, frames, quiet, motion = settle(solver, cloth, collider, pins_by_weight, stiffness, QUALITIES[quality])
    solve_seconds = time.perf_counter() - solve_started
    bpy.context.window.scene = scene
    bpy.context.window.view_layer = view_layer
    bpy.data.scenes.remove(solver)
    for obj in (cloth, collider):
        data = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(data)

    for vertex, point in zip(mesh.vertices, settled):
        vertex.co = inverse @ Vector(point / scale)
    mesh.update()
    garment.modifiers.clear()
    garment.data = mesh
    if garment.data != mesh:
        raise ValueError("Could not assign the settled mesh to the garment.")
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    result = garment.evaluated_get(graph)
    final = coords(result) * scale
    faces = world_triangles(result)
    cloth_tree = surface(result, final, tris=faces)
    body_points, body_faces, body_tree = collision_body(body, graph, scale)
    depth, clear = intrusion_check(
        [[Vector(final[i]) for i in tri] for tri in faces], body_tree,
        [[Vector(body_points[i]) for i in tri] for tri in body_faces], cloth_tree.overlap(body_tree), 0.001)
    drift_mm = float(np.linalg.norm(final[anchors] - start[anchors], axis=1).max()) * 1000 if anchors else None
    gap_mm = min(body_tree.find_nearest(point)[3] for point in final.tolist()) * 1000
    bpy.ops.wm.save_as_mainfile(filepath=str(dest / "model.blend"), compress=True)
    checks = quiet and clear and (drift_mm is None or drift_mm <= 0.1)
    # A preview only guides the next cut; the finished garment needs a standard or final run.
    return dict(bestanden=checks and quality != "preview", quality=quality, preview=quality == "preview",
                checks_passed=checks, seconds=round(time.perf_counter() - started, 2),
                simulation_seconds=round(solve_seconds, 2), settled=quiet, frames=frames,
                vertices=len(start), pins=sum(map(len, pins_by_weight.values())), full_weight_pins=len(anchors),
                bending_stiffness=stiffness, last_step_mm=motion * 1000, max_pin_drift_mm=drift_mm,
                max_stretch_percent=edge_stretch(start, final, polygons), min_body_gap_mm=gap_mm,
                observed_penetration_mm=depth * 1000, penetration_within_1mm=clear)
