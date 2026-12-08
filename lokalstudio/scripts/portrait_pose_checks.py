"""Verify the evaluated portrait, including the subdivided rims and guarded sculpt contacts."""
from collections import defaultdict

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

from mesh_topology import preserve_deformation
from portrait_transfer import _coords, _group_ids, _mm_per_unit, _sides, _snapshot, _topology, _tree


RIMS = ("Eye L - rim", "Eye R - rim", "Mouth - lip rim")


def _ordered_ring(edges, points, name):
    neighbors = defaultdict(list)
    for a, b in edges:
        neighbors[a].append(b)
        neighbors[b].append(a)
    if not neighbors or any(len(adjacent) != 2 for adjacent in neighbors.values()):
        raise ValueError(f"{name} must be a closed ring.")
    start = min(neighbors, key=lambda i: points[i, 0])
    ring = [start]
    previous, vertex = start, neighbors[start][0]
    while vertex != start:
        ring.append(vertex)
        a, b = neighbors[vertex]
        previous, vertex = vertex, a if b == previous else b
    if len(ring) != len(neighbors):
        raise ValueError(f"{name} has disconnected rings.")
    upper, lower = _arcs(points, ring)
    mid = (points[start, 0] + max(points[ring, 0])) * .5
    if _section(upper, mid)[1] < _section(lower, mid)[1]:
        ring = [start, *reversed(ring[1:])]
    return ring


def _arcs(points, ring):
    curve = points[ring]
    end = int(np.argmax(curve[:, 0]))
    return curve[:end+1], np.concatenate((curve[:1], curve[:end-1:-1]))


def _section(arc, x):
    a, b = arc[:-1], arc[1:]
    hits = np.flatnonzero(((a[:, 0] <= x) & (x < b[:, 0])) | ((b[:, 0] <= x) & (x < a[:, 0])))
    if len(hits) != 1:
        raise ValueError("A portrait rim doubles back in the measured section.")
    i = hits[0]
    fraction = (x - a[i, 0]) / (b[i, 0] - a[i, 0])
    return a[i, 1:] + fraction * (b[i, 1:] - a[i, 1:])


def _gaps(points, ring):
    upper, lower = _arcs(points, ring)
    start, end = upper[0, 0], upper[-1, 0]
    width = end - start
    # Omit the corner turns. Inside this interval extrema of the piecewise
    # linear vertical gap and maxima of the 3D distance occur at segment ends.
    low, high = start + .05 * width, end - .05 * width
    xs = points[ring, 0]
    xs = np.unique(np.r_[low, xs[(xs > low) & (xs < high)], (start + end)/2, high])
    gaps = np.array([_section(upper, x) - _section(lower, x) for x in xs])
    # Include the corner turns, where a vertical section can hit one arc twice.
    full_rim = 0.
    for arc, opposite in ((upper, lower), (lower, upper)):
        samples = np.vstack((arc, (arc[:-1] + arc[1:]) / 2))
        delta = samples[:, None] - opposite[:-1]
        segments = np.diff(opposite, axis=0)
        lengths_sq = np.einsum("ij,ij->i", segments, segments)
        along = np.clip(np.einsum("ijk,jk->ij", delta, segments) / np.maximum(lengths_sq, 1e-30), 0, 1)
        distance = np.linalg.norm(delta - along[:, :, None] * segments, axis=2)
        full_rim = max(full_rim, float(distance.min(axis=1).max()))
    return dict(width=width, min_vertical=gaps[:, 1].min(), max_vertical=gaps[:, 1].max(),
                center_vertical=gaps[np.argmin(abs(xs - (start + end)/2)), 1],
                max_distance=np.linalg.norm(gaps, axis=1).max(), full_rim_distance=full_rim)


def _rim_touch(a, b, points, arcs, tolerance):
    """Accept contact only if a separating plane touches opposite marked lid margins."""
    for upper, lower in (arcs, arcs[::-1]):
        marked_a = np.array([i in upper for i in a])
        marked_b = np.array([i in lower for i in b])
        if not (marked_a.any() and marked_b.any()):
            continue
        pa, pb = points[a], points[b]
        ea, eb = np.roll(pa, -1, axis=0) - pa, np.roll(pb, -1, axis=0) - pb
        na, nb = np.cross(ea[0], ea[1]), np.cross(eb[0], eb[1])
        # Triangle separating axes, including in-plane axes for coplanar edges.
        axes = np.vstack((na, nb, np.cross(ea[:, None], eb).reshape(-1, 3),
                          np.cross(ea, na), np.cross(eb, nb)))
        # Two triangles can touch along a common edge while both face normals
        # contain an entire triangle. The angle bisector strictly separates
        # their interiors in that case, including a contact at one edge end.
        pair = next((p[marked] for p, marked in ((pa, marked_a), (pb, marked_b))
                     if marked.sum() == 2), None)
        if pair is not None and not (marked_a.all() or marked_b.all()):
            tangent = pair[1] - pair[0]
            tangent /= max(np.linalg.norm(tangent), 1e-30)
            into = np.stack((pa[~marked_a].mean(0), pb[~marked_b].mean(0))) - pair[0]
            into -= (into @ tangent)[:, None] * tangent
            into /= np.maximum(np.linalg.norm(into, axis=1)[:, None], 1e-30)
            axes = np.vstack((axes, into[1] - into[0]))
        lengths = np.linalg.norm(axes, axis=1)
        axes = axes[lengths > 0] / lengths[lengths > 0, None]
        axes = np.vstack((axes, -axes))
        da, db = (pa - pa[0]) @ axes.T, (pb - pa[0]) @ axes.T
        boundary = da.max(0)
        separate = (boundary <= db.min(0) + tolerance)
        marked_only = ((da < boundary - tolerance) | marked_a[:, None]).all(0)
        marked_only &= ((db > db.min(0) + tolerance) | marked_b[:, None]).all(0)
        if (separate & marked_only).any():
            return True
    return False


def _intersections(points, triangles, polygons, arcs=None, tolerance=0., joined=None):
    tree = BVHTree.FromPolygons(points, triangles, all_triangles=True)
    connected = triangles if joined is None else joined[triangles]
    return {tuple(sorted((int(polygons[a]), int(polygons[b])))) for a, b in tree.overlap(tree)
            if a < b and not set(connected[a]).intersection(connected[b])
            and not (arcs and _rim_touch(triangles[a], triangles[b], points, arcs, tolerance))}


def _skin_folds(before, after, triangles):
    """Compare adjacent skin triangles using the actual posed tessellation on both shapes."""
    normals = []
    areas = []
    for surface in (before, after):
        a, b, c = np.moveaxis(surface[triangles], 1, 0)
        cross = np.cross(b - a, c - a)
        area = np.linalg.norm(cross, axis=1)
        normals.append(cross / np.maximum(area[:, None], 1e-30))
        areas.append(area)
    if not len(triangles) or np.any(areas[0] == 0):
        raise ValueError("The region requires measurable neutral skin triangles.")
    edges = np.sort(triangles[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2), axis=1)
    order = np.lexsort((edges[:, 1], edges[:, 0]))
    shared = (edges[order[:-1]] == edges[order[1:]]).all(axis=1)
    left, right = order[:-1][shared] // 3, order[1:][shared] // 3
    rest, posed = [np.einsum("ij,ij->i", n[left], n[right]) for n in normals]
    folded = (rest > np.cos(np.radians(60))) & (posed < np.cos(np.radians(150)))
    return dict(min_skin_triangle_area_ratio=float((areas[1] / areas[0]).min()),
                new_skin_foldbacks=int(folded.sum()))


def capture_neutral(target):
    """Track actual cage edges through Multires and pin witnesses to the original source patches."""
    donor = target.get("portrait_donor")
    multires = target.modifiers.get(target.get("portrait_multires", ""))
    if (not donor or not multires or multires.type != "MULTIRES" or not multires.total_levels
            or multires.levels != multires.render_levels or multires.levels != multires.total_levels):
        raise ValueError("Use the portrait's baked Multires level for measurement and rendering.")
    markers = {}
    try:
        for name in RIMS:
            ids = set(_group_ids(target, name))
            marker = target.data.attributes.new("Pose check " + name, "BOOLEAN", "EDGE")
            markers[name] = marker.name
            marker.data.foreach_set("value", np.array([a in ids and b in ids for a, b in
                                                       (e.vertices for e in target.data.edges)]))
        target.data.update()
        with _snapshot(target) as mesh:
            points = _coords(mesh)
            signature = _topology(mesh)
            if signature != donor.get("portrait_level_topology"):
                raise ValueError("The evaluated target no longer matches the original Multires transfer topology.")
            rings = {}
            for name, marker in markers.items():
                flags = mesh.attributes[marker].data
                edges = [e.vertices[:] for e, value in zip(mesh.edges, flags) if value.value]
                rings[name] = _ordered_ring(edges, points, name)
            mesh.calc_loop_triangles()
            triangles = np.array([t.vertices[:] for t in mesh.loop_triangles])
            polygons = np.array([t.polygon_index for t in mesh.loop_triangles])
    finally:
        for marker in markers.values():
            target.data.attributes.remove(target.data.attributes[marker])
        target.data.update()
    regions = {}
    for name, ring in rings.items():
        bounds = points[ring]
        padding = np.ptp(bounds[:, 0]) * .12
        inside = ((points >= bounds.min(0) - padding) & (points <= bounds.max(0) + padding)).all(axis=1)
        local_polygons = np.unique(polygons[inside[triangles].any(axis=1)])
        local = np.isin(polygons, local_polygons)
        regions[name] = (local_polygons, _intersections(points, triangles[local], polygons[local]), _gaps(points, ring))
    witnesses = {}
    for side in _sides(donor):
        name = side["name"]
        ids = list(donor["portrait_witnesses " + name])
        if not ids or sorted(_group_ids(donor, side["group"])) != sorted(ids):
            raise ValueError(f"Restore the original witnesses for {name}.")
        mask = donor.modifiers[side["modifier"]].target
        with _snapshot(mask) as patch:
            patch.transform(target.matrix_world.inverted() @ mask.matrix_world)
            surface = _tree(patch)
            intended = np.array([surface.find_nearest(points[i])[0][:] for i in ids])
        witnesses[name] = (ids, intended, side["width"])
    sculpt = target["portrait_sculpt"]
    with _snapshot(sculpt) as source:
        source.transform(target.matrix_world.inverted() @ sculpt.matrix_world)
        source.calc_loop_triangles()
        sculpt_points = _coords(source)
        sculpt_faces = [t.vertices[:] for t in source.loop_triangles]
    return dict(points=points, triangles=triangles, rings=rings, topology=signature, regions=regions, witnesses=witnesses,
                sculpt_points=sculpt_points, sculpt_faces=sculpt_faces,
                level=multires.levels)


def check_pose(target, neutral, deform_points, *, label):
    """Compare the evaluated rig with the independently posed detailed surface and contact patches."""
    if label not in ("neutral", "eyes-closed", "mouth-open"):
        raise ValueError(f"Unknown portrait pose: {label}")
    geometry = preserve_deformation(target, frames=[bpy.context.scene.frame_current])
    mm = _mm_per_unit(target)
    with _snapshot(target) as mesh:
        if _topology(mesh) != neutral["topology"]:
            raise ValueError(f"{label} changed the Multires topology or vertex order.")
        actual = _coords(mesh)
        mesh.calc_loop_triangles()
        triangles = np.array([t.vertices[:] for t in mesh.loop_triangles])
        polygons = np.array([t.polygon_index for t in mesh.loop_triangles])
        skin = np.array([t.material_index == 0 for t in mesh.loop_triangles])
    expected = np.asarray(deform_points(neutral["points"]))
    if expected.shape != actual.shape:
        raise ValueError(f"{label} needs one reference position per evaluated surface vertex.")
    deviations = np.linalg.norm(actual - expected, axis=1)
    width = neutral["regions"]["Mouth - lip rim"][2]["width"]
    if not np.isfinite(deviations).all() or deviations.max() > width * .001:
        raise ValueError(f"{label} deviates from the posed detailed surface by {deviations.max() * mm:.4f} mm.")
    guarded = {}
    for name, (ids, intended, side_width) in neutral["witnesses"].items():
        reference = deform_points(intended, ocular=neutral["ocular"][ids])
        miss = np.linalg.norm(actual[ids] - reference, axis=1)
        if not np.isfinite(miss).all() or miss.max() > side_width * .001:
            raise ValueError(f"{label}: {name} lost its guarded sculpt contact ({miss.max()*mm:.4f} mm).")
        # A field can keep every witness on its assigned point while flattening
        # the entire correction to a line. Measure its material neighbourhood too.
        patch = triangles[np.isin(triangles, ids).any(axis=1)]
        before, after = neutral["points"][patch], actual[patch]
        old = np.cross(before[:, 1] - before[:, 0], before[:, 2] - before[:, 0])
        new = np.cross(after[:, 1] - after[:, 0], after[:, 2] - after[:, 0])
        areas = np.linalg.norm(new, axis=1) / np.linalg.norm(old, axis=1)
        if not np.isfinite(areas).all() or areas.min() < .05:
            raise ValueError(f"{label}: {name} flattened a guarded detail triangle to {areas.min():.2%} of its area.")
        guarded[name] = dict(witness_count=len(ids), max_deviation_mm=float(miss.max() * mm),
                             min_triangle_area_ratio=float(areas.min()), mean_triangle_area_ratio=float(areas.mean()))
    contacts = {}
    joined = np.arange(len(actual))
    for a, b in neutral["margin_twins"]:
        if np.linalg.norm(actual[a] - actual[b]) <= width * 1e-6:
            joined[b] = a
    for name, ring in neutral["rings"].items():
        local_polygons, existing, rest = neutral["regions"][name]
        local = np.isin(polygons, local_polygons)
        folds = _skin_folds(neutral["points"], actual, triangles[local & skin])
        if folds["new_skin_foldbacks"] or folds["min_skin_triangle_area_ratio"] < .05:
            raise ValueError(f"{label}: {name} has {folds['new_skin_foldbacks']} new skin foldbacks. "
                             f"The smallest retained skin triangle area is {folds['min_skin_triangle_area_ratio']:.2%}.")
        closing = label == "eyes-closed" and name.startswith("Eye")
        # Float coordinates at head scale resolve a submicrometre rim gap.
        tolerance = rest["width"] * .00004
        split = int(np.argmax(neutral["points"][ring, 0]))
        arcs = (set(ring[:split+1]), set([ring[0], *ring[split:]])) if closing else None
        overlaps = _intersections(actual, triangles[local], polygons[local], arcs, tolerance, joined)
        new = overlaps - existing
        if new:
            raise ValueError(f"{label}: {name} introduced {len(new)} intersecting surface face pairs.")
        gaps = _gaps(actual, ring)
        if closing:
            if overlaps:
                raise ValueError(f"{label}: {name} has {len(overlaps)} intersecting surface face pairs.")
            separation = max(gaps["max_distance"], gaps["full_rim_distance"])
            if separation > tolerance or gaps["min_vertical"] < -tolerance:
                raise ValueError(f"{label}: {name} has up to {separation*mm:.3f} mm separation "
                                 f"and {gaps['min_vertical']*mm:.3f} mm minimum signed gap.")
        if label == "mouth-open" and name.startswith("Mouth"):
            if overlaps:
                raise ValueError(f"{label}: the mouth has {len(overlaps)} intersecting surface face pairs.")
            if gaps["min_vertical"] <= 0 or gaps["center_vertical"] < rest["center_vertical"] + rest["width"] * .05:
                raise ValueError(f"{label}: the lips did not separate in their original order.")
        contacts[name] = dict(**folds, dense_ring_vertices=len(ring), section_width_fraction=[.05, .95],
                              center_vertical_gap_mm=float(gaps["center_vertical"] * mm),
                              min_vertical_gap_mm=float(gaps["min_vertical"] * mm),
                              max_separation_mm=float(gaps["max_distance"] * mm),
                              full_rim_sampled_distance_mm=gaps["full_rim_distance"] * mm,
                              local_triangles=int(local.sum()), neutral_intersections=len(existing),
                              remaining_intersections=len(overlaps), new_intersections=len(new))
    sculpt = BVHTree.FromPolygons(deform_points(neutral["sculpt_points"]), neutral["sculpt_faces"], all_triangles=True)
    distances = np.array([sculpt.find_nearest(p)[3] for p in actual]) * mm
    return dict(multires_level=neutral["level"], evaluated_vertices=len(actual),
                evaluated_triangles=geometry["posen"][0]["dreiecke"],
                mean_distance_to_posed_sculpt_mm=float(distances.mean()),
                max_distance_to_posed_sculpt_mm=float(distances.max()),
                mean_surface_deviation_mm=float(deviations.mean() * mm),
                max_surface_deviation_mm=float(deviations.max() * mm), guarded=guarded, loops=contacts)
