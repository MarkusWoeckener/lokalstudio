"""Fit the bundled anatomical topology to a project's silhouettes and measured landmarks.

Input landmarks use front X, profile X (+Y, nose to the left), and height above
the baseline, each as a fraction of the corresponding cropped reference extent.
"""
from collections import defaultdict
from pathlib import Path

import bmesh
import bpy
import numpy as np


STUDY = Path(__file__).resolve().parents[1] / "references/examples/face-study"
# Locations on the bundled licensed anatomical prior, in its original metre frame.
# Paired landmarks name the point on the right of the frontal image.
SOURCE = {
    "chin": (0, -.11624, .15502),
    "lip_seam": (0, -.11488, .18818),
    "mouth_corner": (.01870, -.11024, .18732),
    "nose_wing": (.01148, -.11852, .21028),
    "nose_tip": (0, -.13064, .21665),
    "cheek": (.03528, -.09644, .22685),
    "eye_inner": (.01317, -.09897, .24088),
    "eye_outer": (.03867, -.09293, .23960),
    "nose_root": (0, -.11171, .25065),
}
OPTIONAL = {"upper_lip": (0, -.11887, .19072), "lower_lip": (0, -.11834, .18223)}
PAIRED = {"mouth_corner", "nose_wing", "cheek", "eye_inner", "eye_outer"}
# Constants also define the registration of the two supplied study silhouettes.
SCAN_MIN = np.array([-.17692361, -.13096030, .00076501])
SCAN_MAX = np.array([.185708, .0887032, .3376364])


def mask_sections(path):
    """Sample smoothed left/right silhouette bounds, bottom to top in Blender."""
    image = bpy.data.images.load(str(path), check_existing=False)
    try:
        width, height = image.size
        rgba = np.empty(width * height * 4, dtype=np.float32)
        image.pixels.foreach_get(rgba)
        mask = rgba.reshape(height, width, 4)[:, :, 0] > .5
    finally:
        bpy.data.images.remove(image)
    ys, xs = np.nonzero(mask)
    if not len(ys):
        raise ValueError(f"Empty portrait silhouette: {path}")
    mask = mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    rows = np.flatnonzero(mask.any(axis=1))
    if len(rows) < 4:
        raise ValueError(f"Portrait silhouette needs at least four occupied rows: {path}")
    low = np.argmax(mask[rows], axis=1)
    high = mask.shape[1] - np.argmax(mask[rows, ::-1], axis=1)
    # Broad envelopes constrain cranium, jaw and neck. Fine protrusions are
    # localized later by landmarks rather than swept around an entire section.
    length = max(1, round(mask.shape[0] * .025))
    kernel = np.exp(-.5 * (np.arange(-length, length + 1) / max(1, length / 2)) ** 2)
    kernel /= kernel.sum()
    curves = []
    for edge in (low, high):
        line = np.interp(np.arange(mask.shape[0]), rows, edge) / mask.shape[1]
        curves.append(np.convolve(np.pad(line, length, mode="edge"), kernel, mode="valid"))
    return mask.shape[1] / mask.shape[0], np.array(curves)


def point_map(plan, frame):
    markers = plan["landmarks"]
    missing = set(SOURCE) - markers.keys()
    if missing:
        raise ValueError("Missing portrait landmarks: " + ", ".join(sorted(missing)))
    if ("upper_lid" in markers) != ("lower_lid" in markers):
        raise ValueError("Provide upper_lid and lower_lid together.")
    result = {}
    for name, value in markers.items():
        p = np.asarray(value, dtype=float)
        if p.shape != (3,) or not np.isfinite(p).all() or not ((0 <= p) & (p <= 1)).all():
            raise ValueError(f"{name} needs normalized [front x, profile x, height].")
        result[name] = (p - [.5, .5, 0]) * frame
    return result


def fitted_coordinates(plan):
    height = float(plan["height_m"])
    if not np.isfinite(height) or height <= 0:
        raise ValueError("A positive finite portrait height is required.")
    measured = [mask_sections(plan[key]) for key in ("front_mask", "profile_mask")]
    source = [mask_sections(STUDY / f"{view}.png")[1] for view in ("front", "profile")]
    frame = height * np.array([measured[0][0], measured[1][0], 1.0])
    landmarks = point_map(plan, frame)
    vertical = ["chin", "lip_seam", "nose_tip", "eye_inner"]
    old_levels = np.array([SCAN_MIN[2], *(SOURCE[k][2] for k in vertical), SCAN_MAX[2]])
    new_levels = [0.0, *(landmarks[k][2] for k in vertical), height]
    if np.any(np.diff(new_levels) < 0) or landmarks["eye_outer"][0] <= landmarks["eye_inner"][0]:
        raise ValueError("Check chin, lip, nose and eye heights and the image-right eye corners.")

    # A face cast can end at the chin. Extend the face scale below it and cut
    # the unused neck at the project baseline instead of flattening the neck.
    cut_neck = new_levels[1] < .36 * height
    if cut_neck:
        scale = (new_levels[3] - new_levels[1]) / (old_levels[3] - old_levels[1])
        if scale <= 0:
            raise ValueError("The nose tip must be above the chin.")
        new_levels[0] = new_levels[1] - (old_levels[1]-old_levels[0])*scale

    def envelope(points):
        old = (points - SCAN_MIN) / (SCAN_MAX - SCAN_MIN)
        z = np.interp(points[:, 2], old_levels, new_levels)
        result = np.empty_like(old)
        for axis in (0, 1):
            template = source[axis]
            project = measured[axis][1]
            lo, hi = [np.interp(old[:, 2], np.linspace(0, 1, len(r)), r) for r in template]
            left, right = [np.interp(z / height, np.linspace(0, 1, len(r)), r) for r in project]
            u = .5 + (old[:, axis] - (lo+hi)/2) / np.maximum(hi - lo, .08)
            result[:, axis] = (left + u * (right - left) - .5) * frame[axis]
        result[:, 2] = z
        return result

    # A smooth, local radial displacement in template space keeps adjacent lip
    # surfaces coherent. Landmarks belong to the project; the back of the head
    # remains governed by its two silhouettes.
    anchors, offsets = [], []
    mirror = np.array([-1., 1., 1.])
    for name, origin in {**SOURCE, **OPTIONAL}.items():
        if name not in landmarks:
            continue
        for sign in ([np.ones(3), mirror] if name in PAIRED else [np.ones(3)]):
            a = np.asarray(origin) * sign
            dest = landmarks[name].copy()
            if sign[0] < 0:
                dest[0] = 2 * landmarks["nose_root"][0] - dest[0]
            anchors.append(a)
            offsets.append(dest - envelope(a[None, :])[0])
    # The envelope already measures the scalp, neck and occiput. Hold these
    # regions while fitting the facial surface with a 3D polyharmonic spline.
    for z in (.01, .105, .163, .235, .295, .33):
        for x, y in [(0,.045), (.067,-.017), (-.067,-.017)]:
            anchors.append((x,y,z))
            offsets.append((0.,0.,0.))
    anchors.extend([(0,-.085,.30),(0,-.043,.105)])
    offsets.extend([(0.,0.,0.),(0.,0.,0.)])
    anchors = np.array(anchors)
    affine = np.column_stack((np.ones(len(anchors)),anchors))
    distance = np.linalg.norm(anchors[:,None]-anchors,axis=2)
    matrix = np.block([[distance - .0009*np.eye(len(anchors)), affine],
                       [affine.T, np.zeros((4,4))]])
    weights = np.linalg.solve(matrix, np.vstack((offsets,np.zeros((4,3)))))
    def fit(points):
        distance = np.linalg.norm(points[:,None]-anchors,axis=2)
        homogeneous = np.column_stack((np.ones(len(points)),points))
        return envelope(points) + distance @ weights[:-4] + homogeneous @ weights[-4:]
    return fit, landmarks, cut_neck


def edge_faces(faces):
    result = defaultdict(list)
    for index, face in enumerate(faces):
        for a, b in zip(face, (*face[1:], face[0])):
            result[tuple(sorted((a, b)))].append(index)
    return result


def socket_cycle(mesh, coarse_ids):
    # Un-subdivide in the study retained the original scan vertex IDs. In the
    # denser mesh each edge of the cage socket contains one intermediate vertex.
    neighbours = defaultdict(set)
    for e in mesh.edges:
        a, b = e.vertices
        neighbours[a].add(b)
        neighbours[b].add(a)
    cycle = []
    for a, b in zip(coarse_ids, (*coarse_ids[1:], coarse_ids[0])):
        cycle.append(a)
        if b not in neighbours[a]:
            between = neighbours[a] & neighbours[b]
            if len(between) != 1:
                raise ValueError("The study's coarse and fine eye topology do not correspond.")
            cycle.append(between.pop())
    return cycle


def open_eyes(obj, points, faces, groups, sockets, markers):
    """Replace the closed crease inside each socket with measured lid and ocular rings."""
    links = edge_faces(faces)
    excluded = set()
    vertices = list(points)
    new_faces = []
    for side, socket in sockets.items():
        cycle = socket_cycle(obj.data, socket)
        border = {tuple(sorted(pair)) for pair in zip(cycle, (*cycle[1:], cycle[0]))}
        # The smaller connected patch lies inside the closed socket ring.
        seeds = links[next(iter(border))]
        pending = [{seeds[0]}, {seeds[1]}]
        visited = [set(), set()]
        while all(pending):
            for frontier, seen in zip(pending, visited):
                index = frontier.pop()
                face = faces[index]
                seen.add(index)
                for a, b in zip(face, (*face[1:], face[0])):
                    edge = tuple(sorted((a, b)))
                    if edge not in border:
                        frontier.update(i for i in links[edge] if i not in seen)
        excluded.update(visited[0] if not pending[0] else visited[1])
        corners = [markers[k].copy() for k in ("eye_inner", "eye_outer")]
        lids = [markers[k].copy() for k in ("lower_lid", "upper_lid")]
        if side == "R":  # anatomical right is image left
            for p in corners + lids:
                p[0] = 2 * markers["nose_root"][0] - p[0]
        inner, outer = corners
        width = np.linalg.norm(outer - inner)
        split = int(np.argmax([abs(obj.data.vertices[i].co.x) for i in cycle]))
        lower_first = obj.data.vertices[cycle[1]].co.z < obj.data.vertices[cycle[-1]].co.z
        if not lower_first:
            lids.reverse()
        rim = []
        for i in range(len(cycle)):
            first = i <= split
            t = i / split if first else (len(cycle) - i) / (len(cycle) - split)
            bulge = np.sin(np.pi * t)
            rim.append((1-t)*inner + t*outer + bulge * (lids[0 if first else 1] - (inner+outer)/2))
        rim = np.array(rim)
        centre = np.mean(lids, axis=0)
        centre[1] -= width * .045
        previous = cycle
        for layer, coords in [
                ("plane", .50 * points[cycle] + .50 * rim),
                ("rim", rim),
                ("margin", centre + .93 * (rim - centre) + [0, width*.018, 0]),
                ("eye", centre + .58 * (rim - centre) - [0, width*.022, 0])]:
            ring = list(range(len(vertices), len(vertices) + len(cycle)))
            vertices.extend(coords)
            new_faces.extend([a, b, d, c] for a,b,c,d in zip(previous, previous[1:]+previous[:1],ring,ring[1:]+ring[:1]))
            previous = ring
            if layer == "rim":
                groups[f"Eye {side} - rim"] = ring
        pole = len(vertices)
        vertices.append(centre - [0, width*.03, 0])
        new_faces.extend([a, b, pole] for a,b in zip(previous, previous[1:]+previous[:1]))
    return vertices, [f for i,f in enumerate(faces) if i not in excluded] + new_faces


def make_mesh(name, coords, faces, groups=None):
    used = np.unique(np.concatenate(faces))
    remap = np.full(len(coords), -1)
    remap[used] = np.arange(len(used))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(np.asarray(coords)[used].tolist(), [], [remap[list(f)].tolist() for f in faces])
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(mesh)
    finally:
        bm.free()
    mesh.update()
    for face in mesh.polygons:
        face.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    for label, ids in (groups or {}).items():
        obj.vertex_groups.new(name=label).add([int(remap[i]) for i in ids if remap[i]>=0],1,'REPLACE')
    return obj


def ordered_sockets(cage, groups):
    links = defaultdict(set)
    for e in cage.data.edges:
        a, b = e.vertices
        links[a].add(b)
        links[b].add(a)
    sockets = {}
    for side in ("L", "R"):
        ids = set(groups[f"Eye {side} - socket"])
        start = min(ids, key=lambda i: abs(cage.data.vertices[i].co.x))
        cycle = [start]
        while len(cycle) < len(ids):
            next_ids = (links[cycle[-1]] & ids) - set(cycle)
            cycle.append(min(next_ids))
        sockets[side] = cycle
    return sockets


def trim_neck(mesh):
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        cut = bmesh.ops.bisect_plane(
            bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=(0, 0, 0),
            plane_no=(0, 0, 1), dist=1e-8, clear_inner=True)
        border = [item for item in cut["geom_cut"] if isinstance(item, bmesh.types.BMEdge)
                  and item.is_valid and item.is_boundary]
        if border:
            caps = bmesh.ops.holes_fill(bm, edges=border)["faces"]
            bmesh.ops.triangulate(bm, faces=caps)
        bm.to_mesh(mesh)
        mesh.update()
    finally:
        bm.free()


def build(plan, blockout_path):
    """Return independent, co-registered blockout, dense sculpt and editable cage."""
    fit, markers, cut_neck = fitted_coordinates(plan)
    with np.load(blockout_path, allow_pickle=False) as figure:
        block = make_mesh("Blockout", figure["vertices"], figure["faces"])
    credit = bpy.data.texts.new("Portrait source credits")
    credit.use_fake_user = True
    credit.write((STUDY / "License.txt").read_text(encoding="utf-8"))
    credit.write("\nSource: https://github.com/keijiro/InfiniteScan/tree/150b6c46ebb6a011b93ed2e0fee9b612df78281b"
                 "\nAdaptations: silhouette and landmark fitting, project sculpt and retopology.\n")
    with bpy.data.libraries.load(str(STUDY / "face-study.blend")) as (_, library):
        library.objects = ["01 Reference - Infinite Scan", "04 Target - editable cage"]
    reference, cage = library.objects
    groups = {g.name: [v.index for v in cage.data.vertices if any(a.group==g.index for a in v.groups)]
              for g in cage.vertex_groups}
    sockets = ordered_sockets(cage, groups)
    portraits = []
    for template, label in [(reference, "Sculpt"), (cage, "Target")]:
        coords = fit(np.array([v.co[:] for v in template.data.vertices]))
        faces = [p.vertices[:] for p in template.data.polygons]
        active_groups = dict(groups) if template == cage else {}
        if "upper_lid" in markers and markers["upper_lid"][2] > markers["lower_lid"][2]:
            coords, faces = open_eyes(template, coords, faces, active_groups, sockets, markers)
        obj = make_mesh(label, coords, faces, active_groups)
        if cut_neck:
            trim_neck(obj.data)
        portraits.append(obj)
    sculpt, target = portraits
    sub = sculpt.modifiers.new("Sculpt sampling", 'SUBSURF')
    sub.levels = sub.render_levels = 1
    depsgraph = bpy.context.evaluated_depsgraph_get()
    dense = bpy.data.meshes.new_from_object(sculpt.evaluated_get(depsgraph))
    old = sculpt.data
    sculpt.modifiers.clear()
    sculpt.data = dense
    bpy.data.meshes.remove(old)
    for template in (reference, cage):
        bpy.data.objects.remove(template)
    return block, sculpt, target
