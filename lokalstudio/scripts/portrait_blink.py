"""Slide the exterior lid rims over the separated ocular inserts of a fitted portrait."""
import numpy as np
from mathutils.bvhtree import BVHTree

from portrait_mouth import rim_distances, surface_neighbors


def _rim_offsets(points, rim, insert):
    """Match both arcs to the same contact polyline, including every bend and both corners."""
    rightmost = int(points[rim, 0].argmax())
    upper = rim[:rightmost + 1]
    lower = np.concatenate((rim[:1], rim[:rightmost-1:-1]))
    left, right = points[upper[[0, -1]], 0]
    stations = np.linspace(left, right, 7)
    anchors = [np.abs(points[arc, 0, None] - stations).argmin(axis=0) for arc in (upper, lower)]
    if any((np.diff(ids) <= 0).any() for ids in anchors):
        raise ValueError("Both lid arcs need distinct contact stations between the eye corners.")
    contact = .35 * points[upper[anchors[0]]] + .65 * points[lower[anchors[1]]]
    width = right - left
    for station in contact[1:-1]:
        distance = abs(insert[:, 0] - station[0])
        nearby = insert[distance <= max(distance.min(), width * .035)]
        station[1] = min(station[1], nearby[:, 1].min() - .04 * width)
    offsets = np.zeros_like(points)
    for arc, ids in zip((upper, lower), anchors):
        # Arc length gives every edge room even where it turns nearly vertical at the canthus.
        length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(points[arc], axis=0), axis=1))]
        x = np.interp(length, length[ids], contact[:, 0])
        shared = np.column_stack([np.interp(x, contact[:, 0], coords) for coords in contact.T])
        offsets[arc] = shared - points[arc]
    return offsets


def _extend_to_skin(edges, moving, fixed, offsets):
    """Harmonically extend the rim displacement into the surrounding skin with an anchored boundary."""
    edges = edges[moving[edges].any(axis=1)]
    ids, local = np.unique(edges, return_inverse=True)
    local = local.reshape(-1, 2)
    a, b = np.concatenate((local, local[:, ::-1])).T
    degree = np.bincount(a)
    free = ~fixed[ids]
    values = offsets[ids].copy()
    for _ in range(350):
        mean = np.column_stack([np.bincount(a, weights=component[b]) / degree for component in values.T])
        values[free] = mean[free]
    offsets[ids] = values


def blink_field(neutral):
    points, faces, ocular = neutral["points"], neutral["triangles"], neutral["ocular"]
    rims = [np.array(neutral["rings"][name]) for name in ("Eye L - rim", "Eye R - rim")]
    skin_edges, neighbors = surface_neighbors(points, faces[~ocular[faces[:, 0]]])
    x = points[:, 0]
    eye = abs(x[:, None] - [x[rim].mean() for rim in rims]).argmin(axis=1)
    offsets = np.zeros_like(points)
    for index, rim in enumerate(rims):
        cap = ocular & (eye == index)
        inside = cap & ~np.isin(neutral["source_ids"], neutral["source_ids"][rim])
        if not inside.any():
            raise ValueError("Choose a generated portrait with an open ocular surface in each lid rim.")
        field = _rim_offsets(points, rim, points[inside])
        left, right = x[rim].min(), x[rim].max()
        width = right - left
        moving = (rim_distances(neighbors, rim) < .61 * width) & (x >= left) & (x <= right)
        fixed = ~moving
        fixed[rim] = True
        _extend_to_skin(skin_edges, moving, fixed, field)
        # Recess the complete insert as one rigid surface while the skin slides over it.
        field[cap, 1] = .06 * width
        offsets += field

    def surface_mask(face_mask):
        selected = faces[face_mask]
        return BVHTree.FromPolygons(points, selected, all_triangles=True), selected

    surfaces = {None: surface_mask(np.ones(len(faces), dtype=bool))}
    surfaces.update({side: surface_mask(ocular[faces[:, 0]] == side) for side in (False, True)})

    def close(coords, ocular=None):
        coords = np.asarray(coords, dtype=float)
        if np.array_equal(coords, points):
            return coords + offsets
        result = coords.copy()
        for side in ((None,) if ocular is None else (False, True)):
            ids = np.arange(len(coords)) if side is None else np.flatnonzero(np.asarray(ocular) == side)
            if not len(ids):
                continue
            tree, triangles = surfaces[side]
            hits = [tree.find_nearest(p) for p in coords[ids]]
            vertices = triangles[[hit[2] for hit in hits]]
            a, b, c = np.moveaxis(points[vertices], 1, 0)
            normal = np.cross(b - a, c - a)
            delta = np.array([hit[0][:] for hit in hits]) - a
            norm_sq = np.einsum("ij,ij->i", normal, normal)
            u = np.einsum("ij,ij->i", np.cross(delta, c-a), normal) / norm_sq
            v = np.einsum("ij,ij->i", np.cross(b-a, delta), normal) / norm_sq
            weights = np.column_stack((1 - u - v, u, v))
            result[ids] += np.einsum("ij,ijk->ik", weights, offsets[vertices])
        return result

    return close
