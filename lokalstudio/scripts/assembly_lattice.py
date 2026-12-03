"""Revise fitted project meshes together in their shared world-space cage."""

import math

import bpy
import numpy as np
from mathutils import Vector

from assembly_fit import area, intrusion_check, uncovered_area
from mesh_abstand import closed_shell, coords, signed_contact, surface, world_triangles


def weights(obj, name):
    group = obj.vertex_groups[name].index
    return np.array([next((g.weight for g in v.groups if g.group == group), 0.0)
                     for v in obj.data.vertices])


def vector(values):
    if len(values) != 3 or not all(math.isfinite(x) for x in values):
        raise ValueError("Supply three finite world coordinates.")
    return Vector(values)


def tolerance(value):
    if not math.isfinite(value) or value < 0:
        raise ValueError("Supply a finite, nonnegative project tolerance.")
    return value


def make_cage(parts, axis, shift):
    graph = bpy.context.evaluated_depsgraph_get()
    points = np.concatenate([coords(obj.evaluated_get(graph)) for obj in parts])
    low, high = points.min(axis=0), points.max(axis=0)
    if high[axis] <= low[axis]:
        raise ValueError("The assembly has no span along the chosen axis.")
    data = bpy.data.lattices.new("Assembly curvature")
    setattr(data, "points_" + "uvw"[axis], 3)
    setattr(data, "interpolation_type_" + "uvw"[axis], "KEY_CARDINAL")
    cage = bpy.data.objects.new("Assembly curvature", data)
    bpy.context.scene.collection.objects.link(cage)
    cage.location = (low + high) / 2
    rest = np.array([tuple(p.co) for p in data.points])
    size = np.maximum(high - low, (high[axis] - low[axis]) * 1e-5)
    cage.scale = size / (rest.max(axis=0) - rest.min(axis=0))
    bpy.context.view_layer.update()
    local_shift = cage.matrix_world.to_3x3().inverted() @ shift
    for point in data.points:
        if abs(point.co[axis]) < 1e-6:
            point.co_deform = point.co + local_shift
    return cage


def fit_checks(plan, parts, mm):
    graph = bpy.context.evaluated_depsgraph_get()
    meshes = {name: obj.evaluated_get(graph) for name, obj in parts.items()}
    geometry = {}

    bases = {s["base"] for s in plan["fits"]}

    def mesh(name):
        if name not in geometry:
            obj = meshes[name]
            points = coords(obj)
            faces = world_triangles(obj)
            closed = name in bases or closed_shell(faces)
            tree = surface(obj, points, closed=closed, tris=faces)
            geometry[name] = points, faces, tree, closed
        return geometry[name]

    control = plan["control"]
    control_tree = mesh(control["part"])[2]
    distance = control_tree.find_nearest(vector(control["world_mm"]) / mm)[3] * mm
    checks = []
    for seat in plan["fits"]:
        if seat["trim"] == seat["base"]:
            raise ValueError("Select different base and trim meshes.")
        trim = meshes[seat["trim"]]
        base, base_faces, tree, _ = mesh(seat["base"])
        world, trim_faces, trim_tree, trim_closed = mesh(seat["trim"])
        selected = weights(trim, seat["group"]) >= 0.999999
        faces = [tri for tri in trim_faces if all(selected[i] for i in tri)]
        if not faces:
            raise ValueError("The trim contact group must cover at least one evaluated face.")
        # Check the interior and edges of each seat triangle as well as its corners.
        edges = {tuple(sorted((a, b))) for tri in faces for a, b in zip(tri, tri[1:] + tri[:1])}
        samples = np.concatenate((world[selected], world[list(edges)].mean(axis=1),
                                  world[faces].mean(axis=1)))
        distances = [signed_contact(tree, Vector(p))[2] * mm for p in samples]
        target = tolerance(seat["gap_mm"])
        limit = tolerance(seat["tolerance_mm"])
        base_triangles = [[Vector(base[i]) for i in tri] for tri in base_faces]
        uncovered = 0.0
        for ids in faces:
            tri = [Vector(world[i]) for i in ids]
            missing = uncovered_area(tri, tree, base_triangles, target / mm, limit / mm)
            # Ignore float roundoff where adjacent projected triangles share an edge.
            if missing > area(tri) * 1e-5:
                uncovered += missing
        crossings = trim_tree.overlap(tree)
        trim_triangles = [[Vector(world[i]) for i in tri] for tri in trim_faces]
        intrusion, clear = intrusion_check(trim_triangles, tree, base_triangles, crossings, limit / mm)
        if trim_closed:
            reverse, reverse_clear = intrusion_check(base_triangles, trim_tree, trim_triangles,
                                                    [(b, a) for a, b in crossings], limit / mm)
            intrusion = max(intrusion, reverse)
            clear &= reverse_clear
        checks.append(dict(**seat, samples=len(samples), min_mm=min(distances), max_mm=max(distances),
                           uncovered_mm2=uncovered * mm**2, intrusion_mm=intrusion * mm,
                           intrusion_passed=clear, passed=not uncovered and clear
                           and max(abs(d - target) for d in distances) <= limit))
    if not checks:
        raise ValueError("Specify the fitted trim contact faces.")
    return dict(control=dict(**control, error_mm=distance, passed=distance <= tolerance(control["tolerance_mm"])),
                fits=checks)


def revise_assembly(plan, dest):
    scene = bpy.context.scene
    mm = 1000 * (scene.unit_settings.scale_length if scene.unit_settings.system != "NONE" else 1)
    parts = {name: bpy.context.view_layer.objects[name] for name in plan["parts"]}
    if len(parts) < 2 or any(obj.type != "MESH" for obj in parts.values()):
        raise ValueError("Choose at least two mesh parts in the current view layer.")
    shift = vector(plan["center_shift_mm"]) / mm
    if not shift.length:
        raise ValueError("Specify the change at the middle of the span.")
    before = fit_checks(plan, parts, mm)
    cage = make_cage(parts.values(), ("X", "Y", "Z").index(plan["span_axis"]), shift)
    graph = bpy.context.evaluated_depsgraph_get()
    fixed = []
    for name, obj in parts.items():
        evaluated = obj.evaluated_get(graph)
        for group, limit in plan["parts"][name].items():
            ids = np.flatnonzero(weights(evaluated, group) >= 0.999999)
            if not len(ids):
                raise ValueError(f"No fully protected evaluated vertices in {name}/{group}.")
            fixed.append((name, group, tolerance(limit), ids, coords(evaluated)[ids]))
    if not fixed:
        raise ValueError("Identify the protected project connections.")
    for name, obj in parts.items():
        # Group assignments live on the mesh and may otherwise affect linked copies.
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        protected = np.zeros(len(obj.data.vertices))
        for group in plan["parts"][name]:
            protected = np.maximum(protected, weights(obj, group))
        mask = obj.vertex_groups.new(name="Assembly curvature influence")
        for index, protection in enumerate(protected):
            mask.add([index], 1 - protection, "REPLACE")
        mod = obj.modifiers.new("Assembly curvature", "LATTICE")
        mod.object = cage
        mod.vertex_group = mask.name
    bpy.context.view_layer.update()
    after = fit_checks(plan, parts, mm)
    connections = []
    for name, group, limit, ids, original in fixed:
        current = coords(parts[name].evaluated_get(graph))[ids]
        drift = float(np.linalg.norm(current - original, axis=1).max() * mm)
        connections.append(dict(part=name, group=group, vertices=len(ids), max_drift_mm=drift,
                                tolerance_mm=limit, passed=drift <= limit))
    passed = after["control"]["passed"] and all(c["passed"] for c in after["fits"] + connections)
    bpy.ops.wm.save_as_mainfile(filepath=str(dest / "modell.blend"), compress=True)
    return dict(bestanden=passed, lattice=cage.name, before=before, after=after, connections=connections)
