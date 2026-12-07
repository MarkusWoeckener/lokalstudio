"""Tolerance-driven sampling for revolved and swept parts of a construction plan.

The builders give a fixed resolution for the detailed model. For a game mesh they
take a visible-deviation tolerance instead: a profile keeps points only where its
shape needs them, a round section gets as many corners as its size needs, and the
points where parts meet (attachment ends and their lead-in) are always kept.
Pure numpy, so the rules can be tested without Blender.
"""

import math

import numpy as np

# Plan surfaces are stored per face in this integer attribute as their index + 1;
# 0 means the face carries no plan surface (parts built elsewhere).
SURFACE_ATTRIBUTE = "plan_surface"
SURFACES = ("outside", "inside")


def surface_codes(labels):
    return [SURFACES.index(label) + 1 for label in labels]


def segments_for(radius, tolerance, minimum=3, inscribed=False):
    """Corners of a polygon standing in for a circle, and the radius of its corners.

    By default the corners sit slightly outside the circle and the edge midpoints
    slightly inside, so the largest deviation either way is r(1 - cos a) / (1 + cos a)
    for the half angle a: half the plain chord sag for the same count. An inscribed
    polygon keeps its corners on the circle and never reaches past it; attached parts
    use it so their ends cannot grow into the host's cavity.
    """
    if radius <= 0:
        return minimum, radius
    if tolerance <= 0:
        raise ValueError("A tolerance must be positive.")
    count = minimum
    while True:
        c = math.cos(math.pi / count)
        error = radius * (1 - c) if inscribed else radius * (1 - c) / (1 + c)
        if error <= tolerance or count >= 4096:
            return count, radius if inscribed else 2 * radius / (1 + c)
        count += 1


def _distance_to_segment(points, a, b):
    ab = b - a
    length = float(ab @ ab)
    if length == 0:
        return np.linalg.norm(points - a, axis=1)
    t = np.clip((points - a) @ ab / length, 0, 1)
    return np.linalg.norm(points - (a + t[:, None] * ab), axis=1)


def simplify(points, tolerance, keep=()):
    """Indices of an open polyline to keep so no dropped point lies farther than tolerance.

    Douglas-Peucker between every pair of consecutive kept points; the ends and
    the indices in `keep` always stay.
    """
    points = np.asarray(points, dtype=float)
    last = len(points) - 1
    kept = sorted({0, last, *(int(i) for i in keep)})
    if any(i < 0 or i > last for i in kept):
        raise ValueError("A kept index lies outside the polyline.")
    result = set(kept)
    stack = list(zip(kept, kept[1:]))
    while stack:
        start, end = stack.pop()
        if end - start < 2:
            continue
        inner = points[start + 1:end]
        distance = _distance_to_segment(inner, points[start], points[end])
        worst = int(np.argmax(distance))
        if distance[worst] > tolerance:
            middle = start + 1 + worst
            result.add(middle)
            stack += [(start, middle), (middle, end)]
    return sorted(result)


def simplify_closed(points, tolerance):
    """Indices of a closed outline to keep within tolerance, starting at index 0."""
    points = np.asarray(points, dtype=float)
    far = int(np.argmax(np.linalg.norm(points - points[0], axis=1)))
    loop = np.concatenate([points, points[:1]])
    kept = simplify(loop, tolerance, keep=[far])
    return [i for i in kept if i < len(points)]


def path_keep(points, tolerance, lead_in):
    """Indices of a dense sweep path to keep.

    Both ends are attachment points: each keeps its end point and the first point
    at least `lead_in` along the path, so the part enters its host in the planned
    direction. The rest of the path is simplified within tolerance.
    """
    points = np.asarray(points, dtype=float)
    steps = np.linalg.norm(np.diff(points, axis=0), axis=1)
    along = np.concatenate([[0], np.cumsum(steps)])
    total = along[-1]
    if total <= 0:
        raise ValueError("The sweep path has no length.")
    keep = []
    if lead_in > 0 and 2 * lead_in < total:
        keep = [int(np.searchsorted(along, lead_in)),
                int(np.searchsorted(along, total - lead_in, side="right")) - 1]
    return simplify(points, tolerance, keep)


def bezier(controls, left, right, per_segment):
    """Points of a cubic Bezier spline given its control points and handles."""
    controls, left, right = (np.asarray(v, dtype=float) for v in (controls, left, right))
    t = np.linspace(0, 1, per_segment, endpoint=False)[:, None]
    pieces = []
    for i in range(len(controls) - 1):
        p0, p1, p2, p3 = controls[i], right[i], left[i + 1], controls[i + 1]
        pieces.append((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t * t * p2 + t ** 3 * p3)
    pieces.append(controls[-1:])
    return np.concatenate(pieces)


def _zip(lower, upper, a, b):
    """Faces joining ring `lower` (a corners) to ring `upper` (b corners), outward facing."""
    if a == b:
        return [(lower + i, lower + (i + 1) % a, upper + (i + 1) % a, upper + i) for i in range(a)]
    faces, i, j = [], 0, 0
    while i < a or j < b:
        # Advance the ring whose next corner comes first around the axis.
        if j >= b or (i < a and (i + 1) / a <= (j + 1) / b):
            faces.append((lower + i, lower + (i + 1) % a, upper + j % b))
            i += 1
        else:
            faces.append((lower + i % a, upper + (j + 1) % b, upper + j))
            j += 1
    return faces


def revolve(rings, corners):
    """Mesh of a profile revolved about Z, capped at both ends.

    rings: (z, radius, label) from the first to the last ring of the profile.
    corners: (count, corner radius) per ring. Returns vertices, faces, and the
    label and smooth flag of each face. A band takes the label of its lower ring
    in profile order (so a lip from outside to inside counts as outside); the
    first cap takes the first ring's label, the last cap the last ring's.
    """
    vertices, starts = [], []
    for (z, _, _), (count, radius) in zip(rings, corners):
        starts.append(len(vertices))
        vertices += [(radius * math.cos(i * math.tau / count), radius * math.sin(i * math.tau / count), z)
                     for i in range(count)]
    faces, labels, smooth = [], [], []
    for k in range(len(rings) - 1):
        band = _zip(starts[k], starts[k + 1], corners[k][0], corners[k + 1][0])
        faces += band
        labels += [rings[k][2]] * len(band)
        smooth += [True] * len(band)
    faces += [tuple(reversed(range(corners[0][0]))),
              tuple(range(starts[-1], starts[-1] + corners[-1][0]))]
    labels += [rings[0][2], rings[-1][2]]
    smooth += [False, False]
    return vertices, faces, labels, smooth


def frames(points):
    """Rotation-minimizing (tangent, normal, binormal) frames along a polyline."""
    points = np.asarray(points, dtype=float)
    tangents = np.gradient(points, axis=0)
    tangents /= np.linalg.norm(tangents, axis=1)[:, None]
    seed = np.eye(3)[int(np.argmin(np.abs(tangents[0])))]
    normal = np.cross(tangents[0], seed)
    normal /= np.linalg.norm(normal)
    normals = [normal]
    for i in range(1, len(points)):
        # Double reflection (Wang et al. 2008).
        v1 = points[i] - points[i - 1]
        c1 = v1 @ v1
        r = normals[-1] - (2 / c1) * (v1 @ normals[-1]) * v1 if c1 else normals[-1]
        t = tangents[i - 1] - (2 / c1) * (v1 @ tangents[i - 1]) * v1 if c1 else tangents[i - 1]
        v2 = tangents[i] - t
        c2 = v2 @ v2
        normal = r - (2 / c2) * (v2 @ r) * v2 if c2 else r
        normals.append(normal / np.linalg.norm(normal))
    normals = np.array(normals)
    return tangents, normals, np.cross(tangents, normals)


def tube(points, corners, radius):
    """A closed round section of `corners` corners at `radius` swept along points, capped."""
    _, normals, binormals = frames(points)
    angles = np.arange(corners) * math.tau / corners
    vertices = []
    for p, n, b in zip(np.asarray(points, dtype=float), normals, binormals):
        vertices += [tuple(p + radius * (math.cos(a) * n + math.sin(a) * b)) for a in angles]
    faces = []
    for k in range(len(points) - 1):
        faces += _zip(k * corners, (k + 1) * corners, corners, corners)
    last = (len(points) - 1) * corners
    faces += [tuple(reversed(range(corners))), tuple(range(last, last + corners))]
    smooth = [True] * (len(faces) - 2) + [False, False]
    return vertices, faces, smooth
