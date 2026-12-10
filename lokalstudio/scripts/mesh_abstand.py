"""Distances between evaluated triangle faces in Blender world coordinates."""

from collections import Counter

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import closest_point_on_tri, intersect_line_line


def closest_surfaces(fabric, body):
    """Closest points on disjoint triangles: vertex/face or interiors of two edges."""
    pairs = [(p, closest_point_on_tri(p, *body)) for p in fabric]
    pairs.extend((closest_point_on_tri(p, *fabric), p) for p in body)
    for i, a in enumerate(fabric):
        b = fabric[(i + 1) % 3]
        for j, c in enumerate(body):
            d = body[(j + 1) % 3]
            nearest = intersect_line_line(a, b, c, d)
            if nearest is None:
                continue
            p, q = nearest
            if (p - a).dot(p - b) <= 0 and (q - c).dot(q - d) <= 0:
                pairs.append((p, q))
    p, q = min(pairs, key=lambda pair: (pair[0] - pair[1]).length_squared)
    return (p - q).length, p, q


def fabric_clearance(points, faces, obstacle_faces, hull, gap):
    """BVH sphere query encloses each whole cloth triangle plus the search distance."""
    # Nearest vertex-to-body distance bounds the global minimum from above.
    minimum = min(hull.find_nearest(Vector(p))[3] for p in points)
    corrections = {}
    for i, ids in enumerate(faces):
        fabric = tuple(Vector(points[idx]) for idx in ids)
        center = sum(fabric, Vector()) / 3
        radius = max((v - center).length for v in fabric)
        bound = max(gap, minimum)
        best = None
        for _, normal, index, _ in hull.find_nearest_range(center, radius + bound + 1e-7):
            candidate = closest_surfaces(fabric, obstacle_faces[index])
            distance = candidate[0]
            minimum = min(minimum, distance)
            if distance < gap - 1e-7 and (best is None or distance < best[0]):
                p, q = candidate[1:]
                direction = (p - q).normalized() if distance > 1e-7 else normal
                best = distance, direction
        if best is not None:
            corrections[i] = best
    return minimum, corrections


def signed_contact(hull, point):
    """Signed Euclidean distance and escape direction for an oriented closed solid."""
    near, normal, _, length = hull.find_nearest(point)
    if length < 1e-8:
        return near, normal, 0.0
    direction = (point - near).normalized()
    orientation = direction.dot(normal)
    if abs(orientation) > 0.99999:
        inside = orientation < 0
    else:
        # At a crease the selected triangle normal alone cannot identify the side.
        # Vary the ray direction to avoid counting a tangency at a triangle edge.
        votes = []
        for ray in ((0.71, 0.36, 0.59), (-0.43, 0.83, 0.35), (0.31, -0.41, 0.86)):
            ray = Vector(ray).normalized()
            origin = point
            crossings = 0
            while True:
                hit, _, _, _ = hull.ray_cast(origin, ray)
                if hit is None:
                    break
                crossings += 1
                epsilon = max(1e-7, max(map(abs, hit)) * 5e-7)
                origin = hit + ray * epsilon
            votes.append(crossings % 2 == 1)
            if len(votes) == 2 and votes[0] == votes[1]:
                break
        inside = sum(votes) > len(votes) / 2
    return near, -direction if inside else direction, -length if inside else length


def coords(obj):
    values = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
    obj.data.vertices.foreach_get("co", values)
    matrix = np.array(obj.matrix_world)
    return values.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]


def world_triangles(obj):
    obj.data.calc_loop_triangles()
    mirrored = obj.matrix_world.to_3x3().determinant() < 0
    return [tuple(reversed(t.vertices)) if mirrored else tuple(t.vertices)
            for t in obj.data.loop_triangles]


def closed_shell(tris):
    edges = Counter((a, b) for tri in tris for a, b in zip(tri, tri[1:] + tri[:1]))
    return all(n == 1 and edges[b, a] == 1 for (a, b), n in edges.items())


def surface(obj, world, closed=False, *, tris=None):
    if tris is None:
        tris = world_triangles(obj)
    if not tris:
        raise ValueError("No triangles: " + obj.name)
    if closed:
        if not closed_shell(tris):
            raise ValueError("The collision body must be closed with consistently oriented faces.")
        vertices = world[np.asarray(tris)] - world.mean(axis=0)
        volume = np.einsum("ij,ij->i", vertices[:, 0], np.cross(vertices[:, 1], vertices[:, 2])).sum()
        if volume <= 0:
            raise ValueError("Body normals point inward.")
    return BVHTree.FromPolygons(world.tolist(), tris, all_triangles=True)
