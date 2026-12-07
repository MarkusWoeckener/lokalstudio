"""Local controls for a project's editable Catmull-Clark cage (Blender BMesh)."""

import math

import bmesh


def _segments(path, closed):
    if len(path) < (3 if closed else 2) or len(set(path)) != len(path):
        raise ValueError("Give the ordered vertices of one path, each once.")
    return list(zip(path, path[1:])) + ([(path[-1], path[0])] if closed else [])


def set_crease(bm, path, weight, *, closed=False):
    """Set a crease on the existing edges of one open or closed feature line."""
    if not 0 <= weight <= 1:
        raise ValueError("Crease weight must be in [0, 1].")
    segments = _segments(path, closed)
    if any(bm.edges.get(pair) is None for pair in segments):
        raise ValueError("The feature path must follow existing cage edges.")
    layer = bm.edges.layers.float.get("crease_edge")
    if layer is None:
        layer = bm.edges.layers.float.new("crease_edge")
    # Creating an edge layer invalidates BMEdge handles on an existing mesh.
    for pair in segments:
        bm.edges.get(pair)[layer] = weight


def support_loop(bm, feature, neighbor, distance, *, closed=False):
    """Cut a row of quads at a local-space distance from the feature row.

    The two rows contain corresponding BMVerts. An open strip must end on
    mesh boundaries. Return the inserted row, in the same order.
    """
    if len(feature) != len(neighbor) or set(feature) & set(neighbor):
        raise ValueError("Supply two disjoint, corresponding rows of vertices.")
    segments = _segments(feature, closed)
    opposite = _segments(neighbor, closed)
    cross_edges = [bm.edges.get(pair) for pair in zip(feature, neighbor)]
    if not math.isfinite(distance) or distance <= 0 or any(
        edge is None or distance >= edge.calc_length() for edge in cross_edges
    ):
        raise ValueError("Choose a positive spacing that fits on every cross edge.")
    faces = []
    for (a, b), (c, d) in zip(segments, opposite):
        face = bm.faces.get((a, b, d, c))
        if face is None or any(bm.edges.get(pair) not in face.edges
                               for pair in ((a, b), (b, d), (d, c), (c, a))):
            raise ValueError("The selected rows must bound a continuous strip of quads.")
        faces.append(face)
    strip = set(faces)
    for edge in cross_edges:
        if any(face not in strip for face in edge.link_faces):
            raise ValueError("Continue the strip to a boundary or close it around the mesh.")

    inserted = [bmesh.utils.edge_split(edge, start, distance / edge.calc_length())[1]
                for start, edge in zip(feature, cross_edges)]
    for face, (a, b) in zip(faces, _segments(inserted, closed)):
        bmesh.utils.face_split(face, a, b)
    return inserted
