"""Check coverage of a trim seat against the dimensioned gap band."""

from mathutils import Vector

from mesh_abstand import signed_contact


def clip(polygon, distance):
    """Clip a convex polygon to the positive half-space."""
    result = []
    for a, b in zip(polygon[-1:] + polygon[:-1], polygon):
        da, db = distance(a), distance(b)
        if (da < 0) != (db < 0):
            result.append(a.lerp(b, da / (da - db)))
        if db >= 0:
            result.append(b)
    return result


def area(polygon):
    if len(polygon) < 3:
        return 0
    a = polygon[0]
    return sum((b - a).cross(c - a).length for b, c in zip(polygon[1:], polygon[2:])) / 2


def uncovered_area(tri, tree, base_triangles, gap, limit):
    # Along each seat normal, subtract the footprints of opposing base faces
    # inside the permitted clearance band. A recess between probes leaves area.
    a, b, c = tri
    normal = (b - a).cross(c - a).normalized()
    center = (a + b + c) / 3
    radius = max((p - center).length for p in tri) + gap + limit
    remaining = [tri]
    for _, outward, index, _ in tree.find_nearest_range(center, radius + 1e-7):
        if outward.dot(normal) >= 0:
            continue
        face = base_triangles[index]
        depth = lambda p: (p - a).dot(normal)
        band = clip(face, lambda p: depth(p) - gap + limit)
        band = clip(band, lambda p: gap + limit - depth(p))
        if len(band) < 3:
            continue
        # Opposing faces project clockwise when seen from the seat normal.
        footprint = [p - normal * depth(p) for p in band]
        if not area(footprint):
            continue
        outside = []
        for poly in remaining:
            for p, q in zip(footprint, footprint[1:] + footprint[:1]):
                inward = (q - p).cross(normal)
                if not inward.length_squared:
                    continue
                side = lambda v: (v - p).dot(inward)
                piece = clip(poly, lambda v: -side(v))
                if area(piece):
                    outside.append(piece)
                poly = clip(poly, side)
                if len(poly) < 3:
                    break
        remaining = outside
        if not remaining:
            break
    return sum(area(piece) for piece in remaining)


def max_intrusion(points, faces, tree, crossing):
    # Test full solids as well as tagged mating faces. Overlapping triangle
    # interiors add witnesses for crossings away from the mesh vertices.
    worst = min(signed_contact(tree, Vector(p))[2] for p in points)
    for i in crossing:
        a, b, c = (Vector(points[j]) for j in faces[i])
        for p in ((a + b + c) / 3, (a + b) / 2, (b + c) / 2, (c + a) / 2):
            worst = min(worst, signed_contact(tree, p)[2])
    return max(0.0, -worst)
