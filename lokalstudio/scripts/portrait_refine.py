"""Refine a fitted portrait against its registered views and correct the likeness of any region.

All measurements use the portrait's orthographic comparison cameras. A point in a
matched 512-pixel render and the same feature in the registered reference of that
view define a displacement in the image plane. Depth along the viewing direction
is left to the other views.
"""
import json
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

from portrait_regions import MIDLINE, REGIONS, VIEWS


SIZE = 512


def frames(scene):
    # Newly placed cameras and meshes report their world matrices only after an update.
    bpy.context.view_layer.update()
    result = {}
    for view in VIEWS:
        camera = scene.objects.get("Portrait camera " + view)
        if camera is None or camera.data.type != "ORTHO":
            raise ValueError(f"The portrait needs its orthographic {view} comparison camera.")
        rotation = camera.matrix_world.to_3x3().normalized()
        result[view] = dict(origin=np.array(camera.matrix_world.translation),
                            right=np.array(rotation @ Vector((1, 0, 0))),
                            up=np.array(rotation @ Vector((0, 1, 0))),
                            forward=np.array(rotation @ Vector((0, 0, -1))),
                            span=float(camera.data.ortho_scale))
    return result


def to_pixels(points, frame):
    relative = points - frame["origin"]
    return ((relative @ frame["right"] / frame["span"] + .5) * SIZE,
            (.5 - relative @ frame["up"] / frame["span"]) * SIZE)


def world_points(obj):
    coords = np.empty(len(obj.data.vertices) * 3)
    obj.data.vertices.foreach_get("co", coords)
    coords = coords.reshape(-1, 3)
    matrix = np.array(obj.matrix_world)
    return coords @ matrix[:3, :3].T + matrix[:3, 3]


def set_world_points(obj, points):
    matrix = np.linalg.inv(np.array(obj.matrix_world))
    local = points @ matrix[:3, :3].T + matrix[:3, 3]
    obj.data.vertices.foreach_set("co", local.astype(np.float32).ravel())
    obj.data.update()


def reference_mask(view):
    image = bpy.data.images.get("Portrait reference " + view)
    if image is None:
        raise ValueError(f"The portrait has no packed {view} reference.")
    width, height = image.size
    pixels = np.empty(width * height * 4, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    # Blender stores rows from the bottom.
    alpha = pixels.reshape(height, width, 4)[::-1, :, 3]
    if (width, height) != (SIZE, SIZE):
        raise ValueError("Portrait references must be registered at 512 × 512 pixels.")
    return alpha >= .5


def mask_edges(mask):
    valid = mask.any(axis=1)
    left = np.argmax(mask, axis=1).astype(float)
    right = (mask.shape[1] - np.argmax(mask[:, ::-1], axis=1)).astype(float)
    return left, right, valid


def mesh_edges(obj):
    pairs = np.empty(len(obj.data.edges) * 2, dtype=np.int64)
    obj.data.edges.foreach_get("vertices", pairs)
    return pairs.reshape(-1, 2)


def outline(x, y, pairs):
    """Leftmost and rightmost covered pixel of each row, sampling every edge at subpixel spacing."""
    steps = np.ceil(np.hypot(x[pairs[:, 1]] - x[pairs[:, 0]], y[pairs[:, 1]] - y[pairs[:, 0]]) * 2).astype(int) + 1
    edge = np.repeat(np.arange(len(pairs)), steps)
    start = np.cumsum(steps) - steps
    t = (np.arange(steps.sum()) - start[edge]) / np.maximum(steps[edge] - 1, 1)
    a, b = pairs[edge, 0], pairs[edge, 1]
    return point_edges(x[a] + t * (x[b] - x[a]), y[a] + t * (y[b] - y[a]))


def point_edges(x, y):
    rows = np.floor(y).astype(int)
    inside = (rows >= 0) & (rows < SIZE)
    left = np.full(SIZE, np.inf)
    right = np.full(SIZE, -np.inf)
    np.minimum.at(left, rows[inside], x[inside])
    np.maximum.at(right, rows[inside], x[inside])
    valid = np.isfinite(left)
    # Fill rows that no vertex happened to sample between occupied rows.
    occupied = np.flatnonzero(valid)
    if len(occupied) < 8:
        raise ValueError("The portrait sculpt does not cover its comparison view.")
    span = np.arange(occupied[0], occupied[-1] + 1)
    left[span] = np.interp(span, occupied, left[occupied])
    right[span] = np.interp(span, occupied, right[occupied])
    valid[span] = True
    return left, right, valid


def smooth(values, valid, sigma):
    radius = max(1, int(3 * sigma))
    kernel = np.exp(-.5 * (np.arange(-radius, radius + 1) / sigma) ** 2)
    weight = np.convolve(valid.astype(float), kernel, "same")
    total = np.convolve(np.where(valid, values, 0.), kernel, "same")
    return np.where(weight > 1e-6, total / np.maximum(weight, 1e-6), 0.)


def aligned(reference, model):
    """Shift the reference outline so both outlines share a horizontal centre.

    Each reference is cropped to its own silhouette, so its horizontal position in
    the comparison frame carries no information. Relative positions within the
    outline, such as the nose against the back of the head, are preserved.
    """
    centre = [(edges[0][edges[2]].min() + edges[1][edges[2]].max()) / 2 for edges in (reference, model)]
    shift = centre[1] - centre[0]
    return reference[0] + shift, reference[1] + shift, reference[2]


def _rows(y):
    return np.clip(np.floor(y).astype(int), 0, SIZE - 1)


def relax(values, pairs, count, reach):
    """Average a per-vertex value over mesh neighbours until it varies smoothly across `reach`."""
    if not len(pairs):
        return values
    lengths = np.linalg.norm(count[pairs[:, 0]] - count[pairs[:, 1]], axis=1)
    steps = int(np.clip((reach / max(np.median(lengths), 1e-9)) ** 2 / 2, 1, 200))
    degree = np.bincount(pairs.ravel(), minlength=len(values)).astype(float)
    for _ in range(steps):
        total = np.zeros_like(values)
        np.add.at(total, pairs[:, 0], values[pairs[:, 1]])
        np.add.at(total, pairs[:, 1], values[pairs[:, 0]])
        values = np.where(degree > 0, .5 * values + .5 * total / np.maximum(degree, 1), values)
    return values


def group_weights(obj, name):
    group = obj.vertex_groups.get(name)
    weights = np.zeros(len(obj.data.vertices))
    if group is not None:
        for v in obj.data.vertices:
            for g in v.groups:
                if g.group == group.index:
                    weights[v.index] = g.weight
    return weights


def ear_weights(obj):
    return [w for w in (group_weights(obj, "Ear L"), group_weights(obj, "Ear R")) if w.max() > .5]


def keep_rigid(move, rigid):
    """Give each rigid feature, such as an ear, the mean move of its core."""
    for weight in rigid or ():
        core = weight > .5
        move = (1 - weight) * move + weight * move[core].mean()
    return move


def silhouette_pass(points, key, pairs, frame, reference, *, gain=.8, limit=.05, sigma=6., edges=None, rigid=None):
    """Move each mesh in the camera plane so the sculpt's outline approaches the reference outline.

    The row-by-row outline change is relaxed over each mesh, so neighbouring rows
    cannot leave horizontal ridges across the face.
    """
    model = outline(*to_pixels(points[key], frame), pairs)
    reference = aligned(reference, model)
    both = reference[2] & model[2]
    changes = []
    for side in (0, 1):
        difference = np.where(both, reference[side] - model[side], 0.)
        changes.append(np.clip(smooth(difference, both, sigma), -limit * SIZE, limit * SIZE) * both)
    for name, coords in points.items():
        px, py = to_pixels(coords, frame)
        row = _rows(py)
        width = np.maximum(model[1][row] - model[0][row], 1.)
        fraction = np.clip((px - model[0][row]) / width, 0, 1)
        move = gain * ((1 - fraction) ** 4 * changes[0][row] + fraction ** 4 * changes[1][row])
        if edges is not None and name in edges:
            move = relax(move, edges[name], coords, frame["span"] * .03)
        # A thin ear rim would follow the outline row by row and turn into a point.
        move = keep_rigid(move, (rigid or {}).get(name))
        coords += move[:, None] * frame["right"] * frame["span"] / SIZE
    return float(np.abs(np.concatenate(changes)).max())


def outline_residual(points, pairs, frame, reference, markers, mm, tolerance=3.):
    """Report outline bands that the sculpt still misses, for example hair or a beard."""
    model = outline(*to_pixels(points, frame), pairs)
    reference = aligned(reference, model)
    rows = np.arange(SIZE)
    bands = []
    for side, label in ((0, "left"), (1, "right")):
        sign = -1 if side == 0 else 1
        # Positive values are reference outside the model, negative values model outside the reference.
        gap = np.where(reference[2] & model[2], sign * (reference[side] - model[side]), 0.)
        # Rows of the reference that the sculpt does not reach at all, such as hair above the crown.
        gap = np.where(reference[2] & ~model[2], (reference[1] - reference[0]) / 2, gap)
        missing = np.abs(gap) > tolerance
        start = None
        for row in list(rows) + [SIZE]:
            if row < SIZE and missing[row]:
                start = row if start is None else start
                continue
            if start is not None and row - start >= 4:
                part = gap[start:row]
                height = (.5 - ((start + row) / 2) / SIZE) * frame["span"] + frame["origin"][2]
                bands.append({"side": label, "rows": [int(start), int(row - 1)],
                              "reference_outside_model": bool(part.mean() > 0),
                              "max_mm": round(float(np.abs(part).max()) * frame["span"] / SIZE * mm, 2),
                              "region_hint": region_at_height(height, markers)})
            start = None
    return bands


def region_at_height(height, markers):
    chin, mouth, nose, eye = (markers[name][2] for name in ("chin", "lip_seam", "nose_tip", "eye_inner"))
    if height > eye + (eye - nose) * 1.6:
        return "cranium or hair"
    if height > eye:
        return "forehead, brow or ears"
    if height > nose:
        return "eyes, cheeks or ears"
    if height > mouth:
        return "nose or upper lip"
    if height > chin:
        return "mouth, chin or beard"
    return "jaw, neck or beard"


def refine_silhouettes(scene, meshes, sculpt_key, markers, mm, passes=3):
    """Align the sculpt's outlines in all three views and carry the other meshes with it."""
    view_frames = frames(scene)
    references = {view: mask_edges(reference_mask(view)) for view in VIEWS}
    points = {key: world_points(obj) for key, obj in meshes.items()}
    edges = {key: mesh_edges(obj) for key, obj in meshes.items()}
    rigid = {key: ear_weights(obj) for key, obj in meshes.items()}
    pairs = edges[sculpt_key]
    before = {view: _outline_error(points[sculpt_key], pairs, view_frames[view], references[view]) for view in VIEWS}
    moves = []
    for _ in range(passes):
        for view in VIEWS:
            moves.append(silhouette_pass(points, sculpt_key, pairs, view_frames[view], references[view],
                                         edges=edges, rigid=rigid))
    for key, obj in meshes.items():
        set_world_points(obj, points[key])
    after = {view: _outline_error(points[sculpt_key], pairs, view_frames[view], references[view]) for view in VIEWS}
    span = next(iter(view_frames.values()))["span"]
    residual = {view: outline_residual(points[sculpt_key], pairs, view_frames[view], references[view], markers, mm)
                for view in VIEWS}
    to_mm = span / SIZE * mm
    return {"passes": passes,
            "mean_outline_error_mm": {view: {"before": round(before[view] * to_mm, 3),
                                             "after": round(after[view] * to_mm, 3)} for view in VIEWS},
            "largest_step_mm": round(max(moves) * to_mm, 3),
            "uncertain_outline": residual}


def _outline_error(points, pairs, frame, reference):
    model = outline(*to_pixels(points, frame), pairs)
    reference = aligned(reference, model)
    both = reference[2] & model[2]
    return float(np.mean(np.abs(np.concatenate([reference[0][both] - model[0][both],
                                                reference[1][both] - model[1][both]]))))


def wendland(t):
    t = np.clip(t, 0, 1)
    return (1 - t) ** 4 * (4 * t + 1)


def midline_point(obj, frame, pixel, midline, height):
    """The frontmost midline surface at a profile pixel, or the pixel's point on the midline plane."""
    x, y = pixel
    marked = (frame["origin"] + frame["right"] * (x / SIZE - .5) * frame["span"]
              + frame["up"] * (.5 - y / SIZE) * frame["span"])
    marked[0] = midline
    points = world_points(obj)
    obj.data.calc_loop_triangles()
    tree = BVHTree.FromPolygons([Vector(p) for p in points], [t.vertices[:] for t in obj.data.loop_triangles],
                                all_triangles=True)
    # The face looks toward -Y; approach the midline from in front of the face.
    start = marked - np.array([0., frame["span"], 0.])
    hit = tree.ray_cast(Vector(start), Vector((0., 1., 0.)), frame["span"] * 2)[0]
    if hit is not None and abs(hit[1] - marked[1]) < .03 * height:
        return np.array(hit)
    return marked


def surface_point(obj, frame, pixel):
    """The visible surface point under a pixel of a matched render."""
    points = world_points(obj)
    obj.data.calc_loop_triangles()
    triangles = [t.vertices[:] for t in obj.data.loop_triangles]
    tree = BVHTree.FromPolygons([Vector(p) for p in points], triangles, all_triangles=True)
    x, y = pixel
    origin = (frame["origin"] + frame["right"] * (x / SIZE - .5) * frame["span"]
              + frame["up"] * (.5 - y / SIZE) * frame["span"] - frame["forward"] * frame["span"] * 4)
    hit = tree.ray_cast(Vector(origin), Vector(frame["forward"]), frame["span"] * 10)[0]
    return None if hit is None else np.array(hit)


MOVE_TO_RADIUS = 3.
# Lateral stretch of the reach of a midline correction made in profile.
MIDLINE_WIDTH = 2.5


def cut_damping(cuts, height, band=.04):
    """Fade a correction to zero at each planar cast cut, so the cut stays flat."""
    def damping(points):
        result = np.ones(len(points))
        for cut in cuts:
            t = np.clip(np.abs((points - cut["point"]) @ np.asarray(cut["normal"])) / (band * height), 0, 1)
            result *= t * t * (3 - 2 * t)
        return result
    return damping


def correction_field(scene, sculpt, corrections, height, midline):
    """Solve a compact field that moves each marked model point to its reference point.

    Ear corrections move the whole ear: its marked points define one translation
    per ear, and the head around it follows with a compact falloff.
    """
    view_frames = frames(scene)
    points = world_points(sculpt)
    ears = {"L": group_weights(sculpt, "Ear L"), "R": group_weights(sculpt, "Ear R")}
    whole_ears = all(w.max() > .5 for w in ears.values())
    anchors, targets, radii, scales, records = [], [], [], [], []
    ear_rows = {"L": [], "R": []}
    mirror = np.array([-1., 1., 1.])
    for index, item in enumerate(corrections):
        frame = view_frames[item["view"]]
        model = np.asarray(item["model"], dtype=float) * SIZE
        reference = np.asarray(item["reference"], dtype=float) * SIZE
        on_midline = item["view"] == "profile" and item["region"] in MIDLINE
        anchor = (midline_point(sculpt, frame, model, midline, height) if on_midline
                  else surface_point(sculpt, frame, model))
        if anchor is None:
            raise ValueError(f"Correction {index + 1}: the model point does not lie on the sculpt in the "
                             f"{item['view']} render. Mark it on the sculpt.")
        move = (frame["right"] * (reference[0] - model[0]) + frame["up"] * (model[1] - reference[1])) * frame["span"] / SIZE
        record = {"region": item["region"], "view": item["view"], "anchor_m": [round(float(v), 5) for v in anchor],
                  "move_mm": round(float(np.linalg.norm(move)) * 1000, 3), "symmetric": bool(item.get("symmetric")),
                  **({"on_midline": True} if on_midline else {})}
        records.append(record)
        if item["region"] == "ear" and whole_ears:
            side = "L" if anchor[0] > midline else "R"
            plane = np.outer(frame["right"], frame["right"]) + np.outer(frame["up"], frame["up"])
            ear_rows[side].append((plane, move))
            if item.get("symmetric"):
                ear_rows["R" if side == "L" else "L"].append((plane * np.outer(mirror, mirror), move * mirror))
            record["moves_whole_ear"] = True
            continue
        asked = float(item.get("radius_m") or REGIONS[item["region"]] * height)
        # A compact field folds or drags the surface into points when the move
        # approaches its radius (its slope peaks near 2.1 x move / radius).
        radius = max(asked, MOVE_TO_RADIUS * float(np.linalg.norm(move)))
        record["radius_mm"] = round(radius * 1000, 2)
        if radius > asked:
            record["radius_enlarged_from_mm"] = round(asked * 1000, 2)
        pairs = [(anchor, move)]
        if item.get("symmetric") and not on_midline:
            pairs.append(((anchor - [midline, 0, 0]) * mirror + [midline, 0, 0], move * mirror))
        # A midline correction seen in profile moves a feature that is wide across
        # the face, such as a lip; a round reach would push up a narrow ridge.
        scale = np.array([1 / MIDLINE_WIDTH, 1., 1.]) if on_midline else np.ones(3)
        for point, vector in pairs:
            anchors.append(point)
            targets.append(vector)
            radii.append(radius)
            scales.append(scale)
    anchors, targets, radii, scales = (np.array(v, dtype=float).reshape(-1, *shape) for v, shape in
                                       ((anchors, (3,)), (targets, (3,)), (radii, ()), (scales, (3,))))

    def support(points):
        return wendland(np.linalg.norm((points[:, None] - anchors[None]) * scales[None], axis=2) / radii[None])

    weights = np.zeros((0, 3))
    if len(anchors):
        matrix = support(anchors)
        try:
            weights = np.linalg.solve(matrix, targets)
        except np.linalg.LinAlgError:
            raise ValueError("Two corrections mark the same point with different targets. Merge them.") from None
    # Each view constrains the ear's move within its image plane. The least-squares
    # translation combines them; a direction no view observes stays unchanged.
    ear_moves = []
    for side, rows in ear_rows.items():
        if not rows:
            continue
        translation = np.linalg.lstsq(sum(p for p, _ in rows), sum(m for _, m in rows), rcond=None)[0]
        reach = max(REGIONS["ear"] * height, MOVE_TO_RADIUS * float(np.linalg.norm(translation)))
        tree = KDTree(int((ears[side] > .5).sum()))
        for i, point in enumerate(points[ears[side] > .5]):
            tree.insert(point, i)
        tree.balance()
        ear_moves.append((tree, translation, reach))
        records.append({"region": "ear", "side": side, "whole_ear_move_mm": [round(float(v) * 1000, 3) for v in translation],
                        "reach_mm": round(reach * 1000, 2)})

    def ear_distance(tree, chunk):
        return np.array([tree.find(p)[2] for p in chunk])

    damping = cut_damping(json.loads(scene.get("portrait_cuts", "[]")), height)

    def field(chunk):
        result = np.zeros_like(chunk)
        if len(anchors):
            result += support(chunk) @ weights
        for tree, translation, reach in ear_moves:
            result += wendland(ear_distance(tree, chunk) / reach)[:, None] * translation
        return result * damping(chunk)[:, None]

    def outside(chunk, margin=0.):
        result = np.ones(len(chunk), dtype=bool)
        if len(anchors):
            distance = np.linalg.norm((chunk[:, None] - anchors[None]) * scales[None], axis=2)
            result &= np.all(distance >= radii[None] + margin, axis=1)
        for tree, _, reach in ear_moves:
            result &= ear_distance(tree, chunk) >= reach + margin
        return result

    return field, outside, records


def apply_field(objects, field, chunk=20000):
    for obj in objects:
        points = world_points(obj)
        for start in range(0, len(points), chunk):
            points[start:start + chunk] += field(points[start:start + chunk])
        set_world_points(obj, points)
