"""Orient mesh boundaries in local space and validate the final shading frame."""

from collections import defaultdict
import math

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def _shells(mesh):
    """Propagate winding across shared edges without modifying the source mesh."""
    uses = defaultdict(list)
    neighbors = [[] for _ in mesh.polygons]
    for face in mesh.polygons:
        vertices = list(face.vertices)
        for a, b in zip(vertices, vertices[1:] + vertices[:1]):
            uses[min(a, b), max(a, b)].append((face.index, a < b))
    boundaries = set()
    invalid = set()
    for attached in uses.values():
        first, direction = attached[0]
        if len(attached) == 1:
            boundaries.add(first)
        if len(attached) > 2:
            invalid.update(face for face, _ in attached)
        for face, other_direction in attached[1:]:
            relation = direction == other_direction
            neighbors[first].append((face, relation))
            neighbors[face].append((first, relation))
    visited = set()
    for face in mesh.polygons:
        if face.index in visited:
            continue
        flips = {face.index: False}
        pending = [face.index]
        conflict = False
        while pending:
            current = pending.pop()
            for other, relation in neighbors[current]:
                expected = flips[current] ^ relation
                if other in flips:
                    conflict |= flips[other] != expected
                else:
                    flips[other] = expected
                    pending.append(other)
        visited.update(flips)
        yield flips, boundaries.isdisjoint(flips), conflict or not invalid.isdisjoint(flips)


def _contains(shell, point):
    # A nearest-face normal at a concave edge or vertex is ambiguous. The
    # oriented solid angle of a disjoint closed triangle shell is 0 or ±4π.
    angles = []
    for i, j, k in shell["tree_triangles"]:
        a, b, c = (shell["tree_points"][idx] - point for idx in (i, j, k))
        denominator = (a.length * b.length * c.length + a.dot(b) * c.length
                       + b.dot(c) * a.length + c.dot(a) * b.length)
        angles.append(2 * math.atan2(a.dot(b.cross(c)), denominator))
    return abs(math.fsum(angles)) > 2 * math.pi


def orient_faces(mesh, front=None):
    """Set outside/cavity winding, or use a stated local front for an open sheet."""
    if front is not None:
        if len(front) != 3 or not all(math.isfinite(x) for x in front) or Vector(front).length == 0:
            raise ValueError("Specify a finite, nonzero mesh-local front direction.")
        front = Vector(front).normalized()
    mesh.calc_loop_triangles()
    triangles = defaultdict(list)
    for tri in mesh.loop_triangles:
        triangles[tri.polygon_index].append(tuple(tri.vertices))
    points = [v.co.copy() for v in mesh.vertices]
    shells = []
    for flips, closed, conflict in _shells(mesh):
        tris = [tri[::-1] if flip else tri for face, flip in flips.items() for tri in triangles[face]]
        origin = points[tris[0][0]]
        volume = math.fsum((points[a] - origin).dot((points[b] - origin).cross(points[c] - origin))
                           for a, b, c in tris) / 6
        reason = None
        if conflict:
            reason = "non-manifold or contradictory edges"
        elif closed and (volume == 0 or not math.isfinite(volume)):
            reason = "undefined enclosed volume"
        elif not closed and front is None:
            reason = "open surface without a specified front"
        reverse = False
        if not closed and reason is None:
            signed_area = sum(((-1 if flip else 1) * mesh.polygons[i].area *
                               mesh.polygons[i].normal.dot(front)) for i, flip in flips.items())
            area = sum(mesh.polygons[i].area for i in flips)
            if abs(signed_area) <= area * 1e-6:
                reason = "specified front is tangential or balanced across the sheet"
            reverse = signed_area < 0
        tree = None
        shell_points, shell_tris = [], []
        bounds = None
        if closed and reason is None:
            index = {idx: n for n, idx in enumerate(dict.fromkeys(i for tri in tris for i in tri))}
            shell_points = [points[idx] for idx in index]
            shell_tris = [tuple(index[idx] for idx in tri) for tri in tris]
            bounds = [(min(p[k] for p in shell_points), max(p[k] for p in shell_points)) for k in range(3)]
            tree = BVHTree.FromPolygons(shell_points, shell_tris, all_triangles=True)
        shells.append(dict(flips=flips, closed=closed, volume=volume, tree=tree,
                           tree_points=shell_points, tree_triangles=shell_tris, bounds=bounds,
                           sample=origin, depth=0, reverse=reverse, reason=reason))

    closed = [s for s in shells if s["tree"] is not None]
    for i, a in enumerate(closed):
        for b in closed[i + 1:]:
            if any(hi < lo2 or hi2 < lo for (lo, hi), (lo2, hi2) in zip(a["bounds"], b["bounds"])):
                continue
            if a["tree"].overlap(b["tree"]):
                a["reason"] = b["reason"] = "intersecting shell boundaries"
                continue
            for inner, outer in ((a, b), (b, a)):
                if (all(lo <= v <= hi for (lo, hi), v in zip(outer["bounds"], inner["sample"]))
                        and _contains(outer, inner["sample"])):
                    inner["depth"] += 1
    changed = []
    report = []
    for s in shells:
        indices = s["flips"]
        reverse = s["reverse"]
        cavity = bool(s["depth"] % 2)
        if s["closed"]:
            reverse = (s["volume"] < 0) != cavity
        faces = [] if s["reason"] else [i for i, flip in indices.items() if flip != reverse]
        changed.extend(faces)
        report.append(dict(first_face=min(indices), faces=len(indices), closed=s["closed"],
                           cavity=cavity if s["closed"] and not s["reason"] else None,
                           corrected=len(faces), ambiguous=s["reason"]))
    if changed:
        # Blender encodes custom normals in corner-local frames. Keep their actual
        # vectors attached to the same face and vertex across a polygon reversal.
        saved = None
        if mesh.has_custom_normals:
            saved = [{mesh.loops[i].vertex_index: mesh.corner_normals[i].vector.copy()
                      for i in poly.loop_indices} for poly in mesh.polygons]
        for index in changed:
            mesh.polygons[index].flip()
        mesh.update()
        if saved is not None:
            mesh.normals_split_custom_set([saved[poly.index][mesh.loops[i].vertex_index]
                                           for poly in mesh.polygons for i in poly.loop_indices])
            mesh.update()
    return dict(corrected_faces=len(changed), shells=report)


def triangulate_for_tangents(mesh, *, include_quads=False):
    """Use the actual loop triangles for N-gons, or all faces for a matched cage."""
    max_corners = 3 if include_quads else 4
    ngons = {face.index for face in mesh.polygons if len(face.vertices) > max_corners}
    if not ngons:
        return
    mesh.calc_loop_triangles()
    source_normals = [{mesh.loops[i].vertex_index: mesh.corner_normals[i].vector.copy()
                       for i in face.loop_indices} for face in mesh.polygons]
    edit = bmesh.new()
    try:
        edit.from_mesh(mesh)
        edit.faces.ensure_lookup_table()
        originals = list(edit.faces)
        source = {f: f.index for f in originals}
        source_loops = {i: {loop.vert.index: loop for loop in originals[i].loops} for i in ngons}
        for tri in mesh.loop_triangles:
            i = tri.polygon_index
            if i not in ngons:
                continue
            loops = source_loops[i]
            face = edit.faces.new([loops[v].vert for v in tri.vertices], originals[i])
            for loop in face.loops:
                loop.copy_from(loops[loop.vert.index])
            source[face] = i
        for i in ngons:
            edit.faces.remove(originals[i])
        edit.faces.index_update()
        by_face = [None] * len(edit.faces)
        for face in edit.faces:
            by_face[face.index] = source_normals[source[face]]
        edit.to_mesh(mesh)
        mesh.normals_split_custom_set([by_face[face.index][mesh.loops[i].vertex_index]
                                       for face in mesh.polygons for i in face.loop_indices])
        mesh.update()
    finally:
        edit.free()


def validate_shading(mesh, uv_map=None):
    """Use geometric normals only for unusable corner directions; verify UV tangents."""
    normals = [corner.vector.copy() for corner in mesh.corner_normals]
    if len(normals) != len(mesh.loops):
        raise ValueError("Missing corner normals.")
    repaired = 0
    for face in mesh.polygons:
        for idx in face.loop_indices:
            if not math.isfinite(normals[idx].length) or abs(normals[idx].length - 1) > 1e-4:
                if not math.isfinite(face.normal.length) or face.normal.length < 0.99:
                    raise ValueError(f"Undefined shading direction on face {face.index}.")
                normals[idx] = face.normal.copy()
                repaired += 1
    if repaired:
        mesh.normals_split_custom_set(normals)
        mesh.update()
    count = 0
    if uv_map is not None:
        if uv_map not in mesh.uv_layers:
            raise ValueError(f"Missing normal-map UV layer: {uv_map}")
        # Blender's tangent API and glTF exporter accept triangles and quads.
        # Leave the editable cage intact and check the same triangles used for export.
        target = mesh.copy() if any(len(f.vertices) > 4 for f in mesh.polygons) else mesh
        try:
            if target != mesh:
                triangulate_for_tangents(target)
            target.calc_tangents(uvmap=uv_map)
            for loop, corner in zip(target.loops, target.corner_normals):
                tangent = loop.tangent
                if (not math.isfinite(tangent.length) or abs(tangent.length - 1) > 1e-4
                        or abs(corner.vector.dot(tangent)) > 1e-4 or loop.bitangent_sign not in (-1, 1)):
                    raise ValueError(f"Invalid tangent frame on UV layer {uv_map}, corner {loop.index}.")
                count += 1
        finally:
            if target != mesh:
                bpy.data.meshes.remove(target)
    return dict(corners=len(normals), repaired_normals=repaired, tangent_uv=uv_map, tangents=count)
