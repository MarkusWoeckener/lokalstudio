"""Create a measured, non-overlapping UV atlas on the final mesh in Blender."""

import itertools
import math
import time

import bpy
import numpy as np


# Island shapes Blender's packer places. Bounding boxes pack in a fraction of a second;
# convex hulls fill the atlas slightly better but can take tens of seconds on game meshes.
PACKING = {"fast": "AABB", "tight": "CONVEX"}


def _coordinates(layer):
    data = np.empty(len(layer.uv) * 2, dtype=np.float32)
    layer.uv.foreach_get("vector", data)
    return data.reshape(-1, 2)


def _uv_seams(mesh, layer):
    """Recover cuts where adjacent polygons map either shared endpoint differently."""
    uv = _coordinates(layer)
    cuts = np.zeros(len(mesh.edges), dtype=bool)
    if not np.isfinite(uv).all():
        return cuts
    loops = len(mesh.loops)
    vertices = np.empty(loops, dtype=np.int32)
    edges = np.empty(loops, dtype=np.int32)
    mesh.loops.foreach_get("vertex_index", vertices)
    mesh.loops.foreach_get("edge_index", edges)
    following = np.arange(1, loops + 1)
    for poly in mesh.polygons:
        following[poly.loop_start + poly.loop_total - 1] = poly.loop_start
    # Orient both half-edges the same way before comparing their endpoint UVs.
    pairs = np.stack((uv, uv[following]), axis=1)
    reverse = vertices > vertices[following]
    pairs[reverse] = pairs[reverse, ::-1]
    order = np.argsort(edges)
    neighbors = edges[order[1:]] == edges[order[:-1]]
    discontinuity = np.any(np.abs(pairs[order[1:]] - pairs[order[:-1]]) > 1e-6, axis=(1, 2))
    cuts[edges[order[1:][neighbors & discontinuity]]] = True
    return cuts


def _geometry(obj):
    mesh = obj.data
    mesh.calc_loop_triangles()
    loops = np.array([t.loops[:] for t in mesh.loop_triangles], dtype=int)
    verts = np.array([t.vertices[:] for t in mesh.loop_triangles], dtype=int)
    linear = obj.matrix_world.to_3x3()
    points = np.array([tuple(linear @ v.co) for v in mesh.vertices])
    points *= bpy.context.scene.unit_settings.scale_length
    tri = points[verts]
    a, b = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    areas = np.linalg.norm(np.cross(a, b), axis=1) / 2
    if not len(areas) or not np.isfinite(areas).all() or np.any(areas <= 0):
        raise ValueError("The atlas requires finite, nondegenerate surface triangles.")
    return loops, verts, a, b, areas


def _islands(verts, tris):
    """Join triangles across shared mesh edges with identical endpoint UVs."""
    parents = list(range(len(tris)))

    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    edges = {}
    for i, (vertex_ids, uv) in enumerate(zip(verts, tris)):
        for j in range(3):
            a, b = j, (j + 1) % 3
            if vertex_ids[a] > vertex_ids[b]:
                a, b = b, a
            key = (vertex_ids[a], vertex_ids[b], *uv[a], *uv[b])
            edge = edges.get(key)
            if edge is None:
                edges[key] = [i, 1]
            else:
                parents[root(i)] = root(edge[0])
                edge[1] += 1
    roots = np.array([root(i) for i in range(len(tris))])
    boundary = [(key[2:4], key[4:6], roots[i]) for key, (i, n) in edges.items() if n == 1]
    return roots, boundary


def _overlap_pairs(tris):
    """Pairs of triangles with a positive-area intersection, by separating axes."""
    lo, hi = tris.min(axis=1), tris.max(axis=1)
    order = np.argsort(lo[:, 0])
    xs = lo[order, 0]
    pairs = []
    edges = np.roll(tris, -1, axis=1) - tris
    axes = np.stack((-edges[:, :, 1], edges[:, :, 0]), axis=-1)
    for pos, i in enumerate(order):
        candidates = order[pos+1:np.searchsorted(xs, hi[i, 0])]
        candidates = candidates[(lo[candidates, 1] < hi[i, 1]) & (hi[candidates, 1] > lo[i, 1])]
        if not len(candidates):
            continue
        normals = np.concatenate((np.broadcast_to(axes[i], (len(candidates), 3, 2)),
                                  axes[candidates]), axis=1)
        left = np.einsum("mni,pi->mnp", normals, tris[i])
        right = np.einsum("mni,mpi->mnp", normals, tris[candidates])
        depth = np.minimum(left.max(axis=2), right.max(axis=2)) - np.maximum(
            left.min(axis=2), right.min(axis=2))
        hits = candidates[np.all(depth > 1e-14 * np.linalg.norm(normals, axis=2), axis=1)]
        pairs.extend((int(i), int(j)) for j in hits)
    return pairs


def _overlaps(tris):
    """Count positive-area intersections using the separating axes of both triangles."""
    return len(_overlap_pairs(tris))


def mark_unwrap_seams(obj, rounds=8):
    """Mark seams on a mesh without usable ones so each unwrapped island lies flat.

    Starts from angle-based islands, then cuts out the triangles of any island that
    overlaps itself or fails to unwrap (deep folds such as ears or nostrils), and
    unwraps again. Returns the number of rounds and seam edges.
    """
    mesh = obj.data
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    previous = mesh.uv_layers.active.name if mesh.uv_layers.active else None
    layer = mesh.uv_layers.new(name="Studio-Seams", do_init=False)
    if layer is None:
        raise ValueError("No free UV layer for seam marking.")
    name = layer.name
    mesh.uv_layers.active = layer
    settings = bpy.context.scene.tool_settings
    sync, settings.use_uv_select_sync = settings.use_uv_select_sync, True
    loops, verts = _geometry(obj)[:2]
    index = {key: edge.index for edge, key in zip(mesh.edges, mesh.edge_keys)}
    try:
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(island_margin=0, correct_aspect=False)
        bpy.ops.uv.seams_from_islands(mark_seams=True, mark_sharp=False)
        for done in range(1, rounds + 1):
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.unwrap(method="MINIMUM_STRETCH", correct_aspect=False)
            bpy.ops.object.mode_set(mode="OBJECT")
            tris = _coordinates(mesh.uv_layers[name])[loops].astype(float)
            roots, _ = _islands(verts, tris)
            cut = {i for pair in _overlap_pairs(tris) if roots[pair[0]] == roots[pair[1]] for i in pair}
            cut.update(np.flatnonzero(~np.isfinite(tris).all(axis=(1, 2)) | (_uv_areas(tris) <= 1e-15)))
            if not cut:
                break
            for i in cut:
                for key in mesh.loop_triangles[int(i)].edge_keys:
                    if key in index:
                        mesh.edges[index[key]].use_seam = True
            bpy.ops.object.mode_set(mode="EDIT")
    finally:
        if obj.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        mesh.uv_layers.remove(mesh.uv_layers[name])
        if previous is not None:
            mesh.uv_layers.active = mesh.uv_layers[previous]
        settings.use_uv_select_sync = sync
    return {"rounds": done, "seam_edges": sum(e.use_seam for e in mesh.edges), "unresolved": bool(cut)}


def _point_distance(points, a, b):
    edge = b - a
    t = np.clip(np.sum((points - a) * edge, axis=-1) / np.sum(edge * edge, axis=-1), 0, 1)
    return np.linalg.norm(points - a - t[..., None] * edge, axis=-1)


def _gap(boundary):
    if len({island for _, _, island in boundary}) < 2:
        return None
    boundary.sort(key=lambda e: min(e[0][0], e[1][0]))
    a, b = (np.array([row[k] for row in boundary]) for k in (0, 1))
    groups = np.array([row[2] for row in boundary])
    lo, hi = np.minimum(a, b), np.maximum(a, b)
    best = math.inf
    for i in range(len(a)):
        end = np.searchsorted(lo[:, 0], hi[i, 0] + best, side="right")
        js = np.arange(i + 1, end)
        js = js[(groups[js] != groups[i]) & (lo[js, 1] <= hi[i, 1]+best)
                & (hi[js, 1] >= lo[i, 1]-best)]
        if len(js):
            best = min(best, *[float(d.min()) for d in (
                _point_distance(a[i], a[js], b[js]), _point_distance(b[i], a[js], b[js]),
                _point_distance(a[js], a[i], b[i]), _point_distance(b[js], a[i], b[i]))])
    return best


def _uv_areas(tris):
    a, b = tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
    return abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / 2


def measure_layout(obj, layer, size, geometry=None):
    loops, verts, a, b, areas = geometry if geometry is not None else _geometry(obj)
    tris = _coordinates(layer)[loops].astype(float)
    if not np.isfinite(tris).all():
        return {"invalid": "non-finite UV triangle"}
    uv_areas = _uv_areas(tris)
    if np.any(uv_areas <= 1e-15):
        return {"invalid": "collapsed UV triangle"}
    if tris.min() < -1e-7 or tris.max() > 1 + 1e-7:
        return {"invalid": "UV outside the atlas"}
    overlaps = _overlaps(tris)
    if overlaps:
        return {"invalid": "overlapping UV triangles", "overlap_pairs": overlaps}
    roots, boundary = _islands(verts, tris)
    gap = _gap(boundary)
    density = np.sqrt(uv_areas / areas) * size
    u, v = tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
    def dot(p, q):
        return np.einsum("ij,ij->i", p, q)
    # Half the sum of the principal stretches' ratio and its reciprocal (isometry = 1).
    distortion = (dot(b, b)*dot(u, u) - 2*dot(a, b)*dot(u, v) + dot(a, a)*dot(v, v)) / (8*areas*uv_areas)
    mean = float(np.average(density, weights=areas))
    return dict(overlap_pairs=0, islands=len(set(roots)),
                minimum_gap_px=None if gap is None else float(gap*size),
                occupied_fraction=float(uv_areas.sum()), pixels_per_meter=float(size * np.sqrt(uv_areas.sum()/areas.sum())),
                density_variation=float(np.sqrt(np.average((density/mean-1)**2, weights=areas))),
                distortion=float(np.average(distortion, weights=areas)))


def _scale_islands(layer, geometry, density, size):
    loops, verts, _, _, areas = geometry
    coords = _coordinates(layer)
    tris = coords[loops].astype(float)
    uv_areas = _uv_areas(tris)
    if not np.isfinite(uv_areas).all() or np.any(uv_areas <= 1e-15):
        raise ValueError("collapsed or non-finite UV triangle")
    roots, _ = _islands(verts, tris)
    _, groups = np.unique(roots, return_inverse=True)
    world = np.bincount(groups, weights=areas)
    uv = np.bincount(groups, weights=uv_areas)
    density = density or size / math.sqrt(areas.sum())
    factors = density / size * np.sqrt(world/uv)
    # Packing determines island positions. Scaling around the origin needs no centroids.
    coords[loops] = tris * factors[groups, None, None]
    layer.uv.foreach_set("vector", coords.ravel())


def build_atlas(obj, size=512, pixels_per_meter=None, *, replace_layer=None, packing="fast"):
    """Set an independent active atlas layer and return measured candidate decisions.

    ``packing`` "fast" packs island bounding boxes and falls back to convex hulls only
    when no bounding-box layout is valid; "tight" packs convex hulls directly.
    """
    if packing not in PACKING:
        raise ValueError(f"Choose the UV packing from {', '.join(PACKING)}.")
    if size < 1 or (pixels_per_meter is not None and (
            not math.isfinite(pixels_per_meter) or pixels_per_meter <= 0)):
        raise ValueError("Specify a positive atlas size and texel density.")
    mesh = obj.data
    geometry = _geometry(obj)
    padding = max(2, min(16, size // 64))
    gap = 2 * padding
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    old_layer = mesh.uv_layers.active.name if mesh.uv_layers.active else None
    old_render = next((uv.name for uv in mesh.uv_layers if uv.active_render), None)
    layer = mesh.uv_layers[replace_layer] if replace_layer else mesh.uv_layers.new(name="Studio-Atlas", do_init=False)
    if layer is None:
        raise ValueError("No free UV layer for the generated atlas.")
    old_coords = _coordinates(layer) if replace_layer else None
    name = layer.name
    mesh.uv_layers.active = layer
    sync = bpy.context.scene.tool_settings.use_uv_select_sync
    bpy.context.scene.tool_settings.use_uv_select_sync = True
    report = dict(layer=name, size=size, required_gap_px=gap, bake_padding_px=padding,
                  target_pixels_per_meter=pixels_per_meter, candidates=[])
    shapes = list(dict.fromkeys((PACKING[packing], PACKING["tight"])))
    best_score = math.inf
    best_coords = None
    seams = np.empty(len(mesh.edges), dtype=bool)
    mesh.edges.foreach_get("use_seam", seams)
    construction = seams
    seam_uv = None
    if not seams.any():
        for source in dict.fromkeys((old_render, old_layer)):
            if source is not None:
                cuts = _uv_seams(mesh, mesh.uv_layers[source])
                if cuts.any():
                    construction, seam_uv = cuts, source
                    break
    try:
        for shape, method in itertools.product(shapes, ("minimum_stretch", "smart_project")):
            if best_coords is not None and shape != shapes[0] and method == "minimum_stretch":
                break  # Enter the fallback shape only when the requested one found no valid layout.
            entry = {"method": method, "pack_shape": shape}
            report["candidates"].append(entry)
            try:
                if method == "minimum_stretch":
                    entry.update(seam_uv=seam_uv, seam_edges=int(construction.sum()))
                    mesh.edges.foreach_set("use_seam", construction)
                bpy.ops.object.mode_set(mode="EDIT")
                bpy.ops.mesh.select_all(action="SELECT")
                if method == "minimum_stretch":
                    if not construction.any():
                        bpy.ops.uv.smart_project(island_margin=0, correct_aspect=False)
                        bpy.ops.uv.seams_from_islands(mark_seams=True, mark_sharp=False)
                    bpy.ops.uv.unwrap(method="MINIMUM_STRETCH", correct_aspect=False)
                else:
                    bpy.ops.uv.smart_project(island_margin=0, correct_aspect=False)
                bpy.ops.object.mode_set(mode="OBJECT")
                _scale_islands(mesh.uv_layers[name], geometry, pixels_per_meter, size)
                bpy.ops.object.mode_set(mode="EDIT")
                start = time.perf_counter()
                bpy.ops.uv.pack_islands(udim_source="ACTIVE_UDIM", scale=pixels_per_meter is None,
                                        margin_method="FRACTION", margin=(padding+0.5)/size,
                                        shape_method=shape)
                entry["pack_seconds"] = round(time.perf_counter() - start, 4)
                bpy.ops.object.mode_set(mode="OBJECT")
                layer = mesh.uv_layers[name]
                entry.update(measure_layout(obj, layer, size, geometry))
                actual_gap = entry.get("minimum_gap_px")
                if actual_gap is not None and actual_gap + 0.01 < gap:
                    entry["invalid"] = "insufficient measured padding"
                if pixels_per_meter is not None and "pixels_per_meter" in entry and not math.isclose(
                        entry["pixels_per_meter"], pixels_per_meter, rel_tol=0.001):
                    entry["invalid"] = "target density does not fit at this resolution"
                if "invalid" in entry:
                    continue
                score = (entry["distortion"] - 1
                         + entry["density_variation"]
                         + (1 - entry["occupied_fraction"]))
                if score < best_score:
                    best_score, best_coords = score, _coordinates(layer)
                    report["selected"] = method
                    winner = entry
            except (RuntimeError, ValueError) as exc:
                entry["invalid"] = str(exc)
            finally:
                if obj.mode != "OBJECT":
                    bpy.ops.object.mode_set(mode="OBJECT")
        if best_coords is None:
            reasons = ", ".join(f"{e['method']} ({e['pack_shape']}): {e['invalid']}" for e in report["candidates"])
            raise ValueError("No usable atlas at this resolution: " + reasons)
        layer = mesh.uv_layers[name]
        layer.uv.foreach_set("vector", best_coords.ravel())
        layer.active_render = True
        report["packing"] = dict(
            requested=packing, shape=winner["pack_shape"], fallback=winner["pack_shape"] != PACKING[packing],
            seconds=round(sum(e.get("pack_seconds", 0) for e in report["candidates"]), 4),
            occupied_fraction=winner["occupied_fraction"])
    except Exception:
        if old_coords is None:
            mesh.uv_layers.remove(mesh.uv_layers[name])
        else:
            mesh.uv_layers[name].uv.foreach_set("vector", old_coords.ravel())
        if old_layer is not None:
            mesh.uv_layers.active = mesh.uv_layers[old_layer]
        if old_render is not None:
            mesh.uv_layers[old_render].active_render = True
        raise
    finally:
        mesh.edges.foreach_set("use_seam", seams)
        bpy.context.scene.tool_settings.use_uv_select_sync = sync
    return report
