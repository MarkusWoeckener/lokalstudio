"""Export the project's parts in assembly coordinates and inspect the resulting STLs in mm."""

import hashlib
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from assembly_fit import clip
from mesh_abstand import closed_shell, coords, fabric_clearance, signed_contact, world_triangles


def limit(value, label, *, allow_zero=False):
    if (type(value) not in (int, float) or not math.isfinite(value)
            or value < 0 or (value == 0 and not allow_zero)):
        raise ValueError(f"Invalid {label}: {value!r}")
    return value


def validate(plan):
    limit(plan["dimension_tolerance_mm"], "dimension_tolerance_mm", allow_zero=True)
    limit(plan["min_wall_mm"], "min_wall_mm")
    if not isinstance(plan["parts"], dict) or not plan["parts"]:
        raise ValueError("Supply the mesh names and requested XYZ sizes in parts.")
    for name, size in plan["parts"].items():
        if not isinstance(size, list) or len(size) != 3:
            raise ValueError(f"Expected three outside dimensions for {name}.")
        for value in size:
            limit(value, f"outside dimension of {name}")
    for joint in plan.get("joints", []):
        a, b = joint["parts"]
        if a == b or a not in plan["parts"] or b not in plan["parts"]:
            raise ValueError(f"Unknown or repeated mating part in {joint}.")
        limit(joint["min_clearance_mm"], "min_clearance_mm")


def normal_thickness(points, faces, tree):
    """Least distance through material along a facet normal over an opposing facet footprint."""
    triangles = points[np.asarray(faces)]
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    lengths = np.linalg.norm(normals, axis=1)
    if np.any(lengths == 0):
        return None
    normals /= lengths[:, None]
    centres = triangles.mean(axis=1)
    radii = np.linalg.norm(triangles - centres[:, None], axis=2).max(axis=1)
    edges = np.roll(triangles, -1, axis=1) - triangles
    inward = np.cross(normals[:, None], edges)
    # Quantising STL vertices can tilt two perpendicular facets towards one another.
    # Bound that angular uncertainty using coordinate precision and triangle altitude.
    altitude = lengths / np.linalg.norm(edges, axis=2).max(axis=1)
    ulp = np.spacing(np.abs(triangles).max(axis=(1, 2)).astype(np.float32))
    angle_error = 4 * ulp / altitude
    # A finite search radius for the first face. Tighten it as thinner walls are found.
    best = math.inf
    diameter = np.linalg.norm(np.ptp(points, axis=0))
    for i, (face, normal, centre, radius) in enumerate(zip(triangles, normals, centres, radii)):
        # Cover the normal extrusion with narrow spheres. A single sphere of
        # diameter-scale radius visits the entire surface of a rounded part.
        reach = min(best, diameter)
        slabs = min(64, max(1, math.ceil(reach / (2 * radius))))
        half = reach / (2 * slabs)
        search = math.hypot(radius, half) * (1 + 1e-6)
        ids = set()
        for slab in range(slabs):
            middle = centre - normal * ((2 * slab + 1) * half)
            ids.update(j for _, _, j, _ in tree.find_nearest_range(Vector(middle), search))
        indices = np.fromiter(ids, dtype=np.intp)
        indices = indices[(normals[indices] @ normal) < -(angle_error[i] + angle_error[indices])]
        candidates = triangles[indices]
        depths = (face[0] - candidates) @ normal
        nearby = (depths.max(axis=1) >= 0) & (depths.min(axis=1) < best)
        for a, side in zip(face, inward[i]):
            nearby &= ((candidates - a) @ side).max(axis=1) >= 0
        for j in indices[nearby]:
            depth = lambda p: (face[0] - p).dot(normal)
            patch = clip(list(triangles[j]), depth)
            for a, side in zip(face, inward[i]):
                if len(patch) < 3:
                    break
                patch = clip(patch, lambda p: (p - a).dot(side))
            if len(patch) < 3:
                continue
            # A common edge alone has no opposing surface area.
            offsets = np.asarray(patch[1:]) - patch[0]
            area = abs(np.cross(offsets[:-1], offsets[1:]).sum(axis=0).dot(normal))
            if area > lengths[i] * 1e-14:
                best = min(best, max(0.0, min(map(depth, patch))))
                if best == 0:
                    return 0.0
    return float(best) if math.isfinite(best) else None


class PrintedPart:
    def __init__(self, path):
        if bpy.ops.wm.stl_import(filepath=str(path), use_mesh_validate=False) != {"FINISHED"}:
            raise ValueError(f"Cannot import {path.name}")
        obj, = bpy.context.selected_objects
        self.points = coords(obj)
        self.faces = world_triangles(obj)
        if not self.faces or not np.isfinite(self.points).all():
            raise ValueError(f"No finite printable surface in {path.name}")
        self.tree = BVHTree.FromPolygons(self.points.tolist(), self.faces, all_triangles=True)
        self.closed = closed_shell(self.faces)

    def clearance(self, other):
        if self.tree.overlap(other.tree):
            return 0.0
        for part, obstacle in ((self, other), (other, self)):
            if obstacle.closed and any(signed_contact(obstacle.tree, Vector(p))[2] < 0 for p in part.points):
                return 0.0
        other_faces = [[Vector(other.points[i]) for i in tri] for tri in other.faces]
        distance, _ = fabric_clearance(self.points, self.faces, other_faces, other.tree, 0)
        return distance


def export_print(plan, dest):
    validate(plan)
    layer = bpy.context.view_layer
    scale = 1000 * bpy.context.scene.unit_settings.scale_length
    paths = {}
    for index, name in enumerate(plan["parts"], 1):
        obj = layer.objects.get(name)
        if obj is None or obj.type != "MESH" or not obj.visible_get():
            raise ValueError(f"Expected a visible mesh in the active view layer: {name}")
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        layer.objects.active = obj
        path = dest / f"part-{index}.stl"
        result = bpy.ops.wm.stl_export(filepath=str(path), export_selected_objects=True,
                                       global_scale=scale, use_scene_unit=False, apply_modifiers=True)
        if result != {"FINISHED"}:
            raise ValueError(f"STL export failed for {name}")
        paths[name] = path

    bpy.ops.wm.read_factory_settings(use_empty=True)
    parts = {name: PrintedPart(path) for name, path in paths.items()}
    tolerance = plan["dimension_tolerance_mm"]
    wall_limit = plan["min_wall_mm"]
    rows = {}
    for name, part in parts.items():
        size = np.ptp(part.points, axis=0).tolist()
        target = plan["parts"][name]
        dimensions_ok = all(abs(m - t) <= tolerance for m, t in zip(size, target))
        wall = normal_thickness(part.points, part.faces, part.tree) if part.closed else None
        wall_ok = wall is not None and wall >= wall_limit
        with paths[name].open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        rows[name] = dict(file=paths[name].name, sha256=digest, closed=part.closed,
                          requested_mm=target, measured_mm=size, dimensions_passed=dimensions_ok,
                          measured_wall_mm=wall, wall_passed=wall_ok,
                          passed=part.closed and dimensions_ok and wall_ok)
    joints = []
    for joint in plan.get("joints", []):
        a, b = (parts[name] for name in joint["parts"])
        gap = a.clearance(b)
        joints.append(dict(**joint, measured_clearance_mm=gap,
                           passed=a.closed and b.closed and gap >= joint["min_clearance_mm"]))
    return dict(bestanden=all(row["passed"] for row in [*rows.values(), *joints]),
                dimension_tolerance_mm=tolerance, min_wall_mm=wall_limit, parts=rows, joints=joints)
