"""Check coverage of a trim seat against the dimensioned gap band."""

from mathutils import Vector
from mathutils.geometry import closest_point_on_tri

from mesh_distance import signed_contact


def clip(polygon, distance):
    """Clip a convex polygon to the positive half-space."""
    result = []
    for a, b in zip(polygon[-1:] + polygon[:-1], polygon):
        da, db = distance(a), distance(b)
        if (da < 0) != (db < 0):
            result.append(a + (b - a) * (da / (da - db)))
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


def intersection_cells(triangle, cutting_faces):
    cells = [triangle]
    for a, b, c in cutting_faces:
        normal = (b - a).cross(c - a).normalized()
        side = lambda p: (p - a).dot(normal)
        pieces = []
        for cell in cells:
            distances = [side(p) for p in cell]
            if min(distances) < -1e-8 and max(distances) > 1e-8:
                pieces.extend([clip(cell, side), clip(cell, lambda p: -side(p))])
            else:
                pieces.append(cell)
        cells = pieces
    return cells


def bisect(poly):
    if len(poly) > 3:
        return [[poly[0], b, c] for b, c in zip(poly[1:], poly[2:])]
    # Bisect the longest edge so that every child shrinks.
    edge = max(range(3), key=lambda i: (poly[i] - poly[(i + 1) % 3]).length_squared)
    a, b, c = (poly[(edge + i) % 3] for i in range(3))
    mid = (a + b) / 2
    return [[a, mid, c], [mid, b, c]]


def cell_intrusion(cell, tree, obstacle, limit):
    worst = 0.0
    pending = [(cell, 0)]
    while pending:
        poly, level = pending.pop()
        middle = sum(poly, Vector()) / len(poly)
        depth = -signed_contact(tree, middle)[2]
        if depth <= 0:
            continue
        worst = max(worst, depth)
        if depth > limit:
            return worst, False
        # Distance to one convex obstacle face is bounded by its maximum
        # at the cell vertices. Subdivide only ambiguous interior regions.
        nearest = obstacle[tree.find_nearest(middle)[2]]
        if all((p - closest_point_on_tri(p, *nearest)).length <= limit + 1e-8 for p in poly):
            continue
        radius = max((p - middle).length for p in poly)
        if depth + radius <= limit + 1e-8:
            continue
        if level == 24:
            return worst, False
        pending.extend((piece, level + 1) for piece in bisect(poly))
    return worst, True


def intrusion_check(triangles, tree, obstacle, crossings, limit):
    # Surface intersections partition each triangle into cells of constant
    # inside/outside classification. A narrow crossing need not contain any
    # original vertex, edge midpoint or triangle centre.
    cuts = {}
    for source, other in crossings:
        cuts.setdefault(source, []).append(obstacle[other])
    worst = 0.0
    passed = True
    for index, triangle in enumerate(triangles):
        for cell in intersection_cells(triangle, cuts.get(index, ())):
            if area(cell):
                depth, clear = cell_intrusion(cell, tree, obstacle, limit)
                worst = max(worst, depth)
                passed &= clear
    return worst, passed
