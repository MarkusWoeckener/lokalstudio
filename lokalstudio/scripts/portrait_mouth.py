"""Open the generated portrait's existing oral cavity from the named lip rim."""
from heapq import heappop, heappush

import numpy as np
import bpy
from mathutils.bvhtree import BVHTree
from portrait_fit import edge_faces
from portrait_transfer import _group_ids


def shade_mouth_interior(target):
    """Keep the lip roll in clay and darken the recessed surfaces inside the oral cavity."""
    mesh = target.data
    ids = set(_group_ids(target, "Mouth - lip rim"))
    faces = [p.vertices[:] for p in mesh.polygons]
    links = edge_faces(faces)
    border = {edge for edge in links if edge[0] in ids and edge[1] in ids}
    if not border or any(len(links[e]) != 2 for e in border):
        raise ValueError("The lip rim must separate the mouth cavity from the face.")
    pockets = []
    for seed in links[next(iter(border))]:
        seen, pending = {seed}, [seed]
        while pending:
            face = faces[pending.pop()]
            for a, b in zip(face, (*face[1:], face[0])):
                edge = tuple(sorted((a, b)))
                if edge not in border:
                    for other in links[edge]:
                        if other not in seen:
                            seen.add(other)
                            pending.append(other)
        pockets.append(seen)
    if pockets[0] == pockets[1]:
        raise ValueError("The lip rim does not enclose a separate oral surface.")
    rim = np.array([mesh.vertices[i].co[:] for i in ids])
    # Keep the transition behind the mouth corners where the opening already occludes it.
    inner = [mesh.polygons[i] for i in min(pockets, key=len)
             if mesh.polygons[i].center.y > rim[:, 1].max() + .04 * np.ptp(rim[:, 0])]
    if not inner:
        raise ValueError("The generated portrait has no recessed oral cavity behind the lips.")
    if any(p.material_index != 0 for p in inner):
        return
    material = bpy.data.materials.new("Recessed mouth interior")
    material.diffuse_color = (.045, .032, .030, 1)
    material.use_nodes = True
    material.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = material.diffuse_color
    mesh.materials.append(material)
    for face in inner:
        face.material_index = len(mesh.materials) - 1


def _rim_distances(neighbors, rim):
    """Follow mesh edges so opposing lips across the air gap stay independent."""
    distances = np.full(len(neighbors), np.inf)
    queue = []
    for i in rim:
        distances[i] = 0
        heappush(queue, (0., i))
    while queue:
        distance, i = heappop(queue)
        if distance > distances[i]:
            continue
        for j, length in neighbors[i]:
            candidate = distance + length
            if candidate < distances[j]:
                distances[j] = candidate
                heappush(queue, (candidate, j))
    return distances


def _smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def mouth_field(neutral):
    points, faces = neutral["points"], neutral["triangles"]
    ring = neutral["rings"]["Mouth - lip rim"]
    corners = [ring[0], ring[int(np.argmax(points[ring, 0]))]]
    center = points[corners].mean(axis=0)
    width = np.ptp(points[ring, 0])
    split = ring.index(corners[1])
    upper, lower = ring[1:split], ring[split+1:]
    if not upper or not lower or width <= 0:
        raise ValueError("The mouth needs distinct upper and lower lip arcs.")
    edges = np.unique(np.sort(faces[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2), axis=1), axis=0)
    lengths = np.linalg.norm(points[edges[:, 0]] - points[edges[:, 1]], axis=1)
    neighbors = [[] for _ in points]
    for (a, b), length in zip(edges, lengths):
        neighbors[a].append((b, length))
        neighbors[b].append((a, length))
    top = _rim_distances(neighbors, upper)
    bottom = _rim_distances(neighbors, lower)
    local = np.isfinite(top + bottom)
    lip_weight = np.zeros(len(points))
    lip_weight[local] = _smooth(top[local] / (top[local] + bottom[local]))
    x, y, z = ((points - center) / width).T
    near_lips = np.exp(-(np.minimum(top, bottom) / (.52 * width)) ** 2)
    jaw = _smooth((.20 - z) / .64)
    weight = jaw + near_lips * (lip_weight - jaw)
    weight *= _smooth((2.3 - np.abs(x)) / 1.4) * _smooth((2.2 - y) / 1.4) * _smooth((z + 2.4) / .9)
    # Fair the weights across one edge at a time around the tight corner turn,
    # while keeping each measured lip arc attached to its own jaw.
    a, b = np.concatenate((edges, edges[:, ::-1])).T
    mean = np.bincount(a, weights=weight[b], minlength=len(points)) / np.maximum(1, np.bincount(a, minlength=len(points)))
    smoothed = (weight + mean) / 2
    smoothed[ring] = weight[ring]
    weight = smoothed
    # Rotate about a transverse jaw hinge above and behind the lip corners.
    hinge_y, hinge_z = center[1] + width * 1.35, center[2] + width * .85
    tree = BVHTree.FromPolygons(points, faces, all_triangles=True)

    def pose(coords):
        coords = np.asarray(coords, dtype=float)
        if np.array_equal(coords, points):
            influence = weight
        else:
            # Interpolate the same neutral skin weights onto the sculpt's independent witnesses.
            influence = []
            for point in coords:
                nearest, _, face, _ = tree.find_nearest(point)
                ids = faces[face]
                a, b, c = points[ids]
                bary = np.linalg.lstsq(np.stack((b-a, c-a), axis=1), np.array(nearest)-a, rcond=None)[0]
                influence.append(weight[ids[0]] + np.dot(bary, weight[ids[1:]] - weight[ids[0]]))
            influence = np.array(influence)
        angle = .18 * influence
        cosine, sine = np.cos(angle), np.sin(angle)
        y, z = coords[:, 1] - hinge_y, coords[:, 2] - hinge_z
        posed = coords.copy()
        posed[:, 1] += (cosine-1)*y - sine*z
        posed[:, 2] += sine*y + (cosine-1)*z
        return posed

    return pose
