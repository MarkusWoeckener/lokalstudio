"""Fit the bundled anatomical topology to a project's silhouettes and measured landmarks.

Input landmarks use front X, profile X (+Y, nose to the left), and height above
the baseline, each as a fraction of the corresponding cropped reference extent.
"""
from collections import defaultdict
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils.kdtree import KDTree


STUDY = Path(__file__).resolve().parents[1] / "references/examples/face-study"
# Locations on the bundled licensed anatomical prior, in its original metre frame.
# Paired landmarks name the point on the right of the frontal image.
SOURCE = {
    "chin": (0, -.11624, .15502),
    "lip_seam": (0, -.11488, .18818),
    "mouth_corner": (.01870, -.11024, .18732),
    "nose_wing": (.01148, -.11852, .21028),
    "nose_tip": (0, -.13064, .21665),
    "cheek": (.052, -.083, .221),
    "eye_inner": (.01317, -.09897, .24088),
    "eye_outer": (.03867, -.09293, .23960),
    "nose_root": (0, -.11171, .25065),
}
OPTIONAL = {"upper_lip": (0, -.11887, .19072), "lower_lip": (0, -.11834, .18223)}
# The middle of the image-right ear in profile, at the width of its outer rim.
EAR = (.076, -.029, .222)
# The ear of the prior, as an ellipsoid around its middle in template metres.
EAR_CENTRE, EAR_AXES = np.array((.066, -.029, .222)), np.array((.016, .021, .032))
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
    length = max(1, round(mask.shape[0] * .085))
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
    chin = landmarks["chin"][2]
    eye = landmarks["eye_inner"][2]
    if not chin < landmarks["lip_seam"][2] < landmarks["nose_tip"][2] < eye:
        raise ValueError("Check chin, lip, nose and eye heights.")
    if landmarks["eye_outer"][0] <= landmarks["eye_inner"][0]:
        raise ValueError("Use the corners of the image-right eye.")
    old_levels = [SCAN_MIN[2], SOURCE["chin"][2], SOURCE["eye_inner"][2], SCAN_MAX[2]]
    new_levels = [0., chin, eye, height]
    cut_neck = chin < .36*height
    if cut_neck:
        scale = (eye-chin)/(old_levels[2]-old_levels[1])
        new_levels[0] = chin - (old_levels[1]-old_levels[0])*scale

    # Use the brow-to-forehead span to establish the width and depth of the
    # cranium. A nose tip determines anterior depth only at the nose. Expanding
    # every point at that height would imprint a horizontal ridge across the ears.
    def section(curves, fraction):
        return np.array([np.interp(fraction, np.linspace(0,1,len(line)),line) for line in curves])
    heights = np.linspace(.25,.28,7)
    old_rows = (heights-SCAN_MIN[2])/(SCAN_MAX[2]-SCAN_MIN[2])
    new_rows = np.interp(heights,old_levels,new_levels)/height
    scales = []
    for axis in (0,1):
        scan_bounds = section(source[axis],old_rows)*(SCAN_MAX[axis]-SCAN_MIN[axis])+SCAN_MIN[axis]
        portrait_bounds = (section(measured[axis][1],new_rows)-.5)*frame[axis]
        if axis == 0:
            factors = (portrait_bounds[1]-portrait_bounds[0])/(scan_bounds[1]-scan_bounds[0])
        else:
            factors = (portrait_bounds[1]-landmarks["nose_root"][1])/(scan_bounds[1]-SOURCE["nose_root"][1])
        scales.append(np.median(factors))

    def envelope(points):
        old = (points - SCAN_MIN) / (SCAN_MAX - SCAN_MIN)
        z = np.interp(points[:, 2], old_levels, new_levels)
        result = np.empty_like(old)
        crown = np.clip((points[:,2]-.268)/.041,0,1)
        neck = np.clip((.15-points[:,2])/.05,0,1) if chin>.16*height else 0
        blend = np.maximum(crown,neck)
        blend = blend**2*(3-2*blend)
        for axis in (0, 1):
            lo, hi = section(source[axis], old[:,2])
            left, right = section(measured[axis][1], z/height)
            u = .5 + (old[:,axis]-(lo+hi)/2)/np.maximum(hi-lo,.08)
            contour = (left+u*(right-left)-.5)*frame[axis]
            cranial = (points[:,axis]-SOURCE["nose_root"][axis])*scales[axis]+landmarks["nose_root"][axis]
            result[:,axis] = cranial + blend*(contour-cranial)
        result[:,2] = z
        return result

    # Masks cut on a diagonal have a straight posterior contour up to the
    # occiput. Trim the unobserved volume along it instead of collapsing the ear.
    rear_cut = None
    if chin < .16*height:
        rows = np.linspace(.12,.42,20)
        back = (section(measured[1][1],rows)[1]-.5)*frame[1]
        gradient, intercept = np.polyfit(rows*height,back,1)
        if gradient > .7 and np.max(np.abs(back-(gradient*rows*height+intercept))) < .018*height:
            rear_cut = (intercept, gradient)
    # A smooth, local radial displacement in template space keeps adjacent lip
    # surfaces coherent. Landmarks belong to the project; the back of the head
    # remains governed by its two silhouettes.
    anchors, offsets = [], []
    mirror = np.array([-1., 1., 1.])
    for name, origin in {**SOURCE, **OPTIONAL}.items():
        if name not in landmarks or name == "ear":
            continue
        for sign in ([np.ones(3), mirror] if name in PAIRED else [np.ones(3)]):
            a = np.asarray(origin) * sign
            dest = landmarks[name].copy()
            if sign[0] < 0:
                dest[0] = 2 * landmarks["nose_root"][0] - dest[0]
            anchors.append(a)
            offsets.append(dest - envelope(a[None, :])[0])
    # The malar landmark lies outside the orbit. Carry the orbital margin with
    # its measured corners so moving the cheek cannot pull the lower lid back
    # into the head. Local depth comes from the anatomical prior.
    inner, outer = landmarks["eye_inner"], landmarks["eye_outer"]
    start, end = np.array(SOURCE["eye_inner"]), np.array(SOURCE["eye_outer"])
    orbital_scale = (outer[0]-inner[0]) / (end[0]-start[0])
    for origin in [(.017,-.099,.232),(.027,-.099,.229),(.038,-.094,.229),
                   (.026,-.106,.258),(.038,-.098,.260),(.047,-.085,.245)]:
        origin = np.array(origin)
        t = (origin[0]-start[0]) / (end[0]-start[0])
        destination = inner + t*(outer-inner) + orbital_scale*(origin-start-t*(end-start))
        for sign in (np.ones(3),mirror):
            a = sign*origin
            dest = destination.copy()
            if sign[0]<0:dest[0]=2*landmarks["nose_root"][0]-dest[0]
            anchors.append(a)
            offsets.append(dest-envelope(a[None,:])[0])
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
    return fit, landmarks, cut_neck, rear_cut


def ear_weights(points):
    """Weight 1 on each ear of the prior, fading to 0 where it meets the head."""
    weights = {}
    for side, sign in (("L", 1.), ("R", -1.)):
        centre = EAR_CENTRE * [sign, 1, 1]
        distance = np.linalg.norm((points - centre) / EAR_AXES, axis=1)
        weights[side] = np.clip((1.25 - distance) / .4, 0, 1) * (points[:, 0] * sign > .052)
    return weights


def ear_offsets(fit, landmarks):
    """Displacement that carries each fitted ear to the measured ear landmark."""
    if "ear" not in landmarks:
        return {}
    offsets = {}
    for side, sign in (("L", 1.), ("R", -1.)):
        destination = landmarks["ear"].copy()
        if sign < 0:
            destination[0] = 2 * landmarks["nose_root"][0] - destination[0]
        offsets[side] = destination - fit(np.array([EAR]) * [sign, 1, 1])[0]
    return offsets


def move_ears(template, coords, weights, offsets, scale):
    """Translate each ear as a whole and let the surrounding head follow smoothly.

    A point field anchored on the ear would stretch its rim into a point. The ear
    keeps its fitted shape, and the reach grows with the move.
    """
    for side, offset in offsets.items():
        core = template[weights[side] > .5]
        reach = max(.025, 3 * np.linalg.norm(offset) / scale)
        tree = KDTree(len(core))
        for i, point in enumerate(core):
            tree.insert(point, i)
        tree.balance()
        distance = np.array([tree.find(point)[2] for point in template])
        t = np.clip(distance / reach, 0, 1)
        coords += ((1 - t) ** 4 * (4 * t + 1))[:, None] * offset
    return coords


def head_pitch(landmarks, fit):
    """Estimate how far the reference head is tilted against the prior (positive: chin down)."""
    if "ear" not in landmarks:
        return None
    measured = landmarks["ear"] - landmarks["eye_outer"]
    prior = fit(np.array([EAR]))[0] - fit(np.array([SOURCE["eye_outer"]]))[0]
    angle = [np.degrees(np.arctan2(v[2], v[1])) for v in (measured, prior)]
    return float(angle[0] - angle[1])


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
    new_faces, material_ids = [], []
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
        centre[1] -= width * .08
        radial = rim - centre
        radius = np.linalg.norm(radial[:, [0,2]], axis=1)
        # The top and bottom lids cover part of the iris. Bound its circular
        # outline by the actual opening instead of painting an eye on a closed lid.
        iris_fraction = np.minimum(.92, .19*width / np.maximum(radius, width*.005))
        pupil_fraction = np.minimum(.70*iris_fraction, .075*width / np.maximum(radius,width*.005))
        def globe(fraction):
            f = np.broadcast_to(fraction, radius.shape)[:, None]
            surface = centre + f * radial
            surface[:, 1] -= width*.035*(1 - f[:,0]**2)
            return surface
        margin = globe(.95)
        margin[:, 1] += width*.023
        lid_plane = .48*points[cycle] + .52*rim
        lid_roll = .15*points[cycle] + .85*rim
        lid_roll[:, 1] -= width*.043
        previous = cycle
        for layer, coords, material in [
                ("plane", lid_plane, 0), ("roll", lid_roll, 0), ("rim", rim, 0),
                ("margin", margin, 0), ("iris", globe(iris_fraction), 1),
                ("pupil", globe(pupil_fraction), 2)]:
            ring = list(range(len(vertices), len(vertices) + len(cycle)))
            vertices.extend(coords)
            new_faces.extend([a, b, d, c] for a,b,c,d in zip(previous, previous[1:]+previous[:1],
                                                                 ring,ring[1:]+ring[:1]))
            material_ids.extend([material]*len(cycle))
            previous = ring
            if layer == "rim":
                groups[f"Eye {side} - rim"] = ring
        pole = len(vertices)
        vertices.append(centre - [0, width*.035, 0])
        new_faces.extend([a, b, pole] for a,b in zip(previous, previous[1:]+previous[:1]))
        material_ids.extend([3]*len(cycle))
    retained = [f for i,f in enumerate(faces) if i not in excluded]
    return vertices, retained + new_faces, [0]*len(retained) + material_ids


def make_mesh(name, coords, faces, groups=None, materials=(), material_ids=None, weights=None):
    used = np.unique(np.concatenate(faces))
    remap = np.full(len(coords), -1)
    remap[used] = np.arange(len(used))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(np.asarray(coords)[used].tolist(), [], [remap[list(f)].tolist() for f in faces])
    for material in materials:
        mesh.materials.append(material)
    if material_ids is not None:
        mesh.polygons.foreach_set("material_index", np.array(material_ids,dtype=np.int32))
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
    for label, values in (weights or {}).items():
        group = obj.vertex_groups.new(name=label)
        for i in np.flatnonzero(values > 0):
            if remap[i] >= 0:
                group.add([int(remap[i])], float(values[i]), 'REPLACE')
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


def trim_mesh(mesh, plane_co, plane_no):
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        crease = bm.edges.layers.float.get("crease_edge") or bm.edges.layers.float.new("crease_edge")
        cut = bmesh.ops.bisect_plane(
            bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=plane_co,
            plane_no=plane_no, dist=1e-8, clear_inner=True)
        border = [item for item in cut["geom_cut"] if isinstance(item, bmesh.types.BMEdge)
                  and item.is_valid and item.is_boundary]
        if border:
            # Keep a planar cast cut planar across Catmull-Clark and Multires.
            for edge in border:
                edge[crease] = 1.0
            caps = bmesh.ops.holes_fill(bm, edges=border)["faces"]
            bmesh.ops.triangulate(bm, faces=caps)
        bm.to_mesh(mesh)
        mesh.update()
    finally:
        bm.free()


def build(plan, blockout_path):
    """Return independent, co-registered blockout, dense sculpt, editable cage and fitted landmarks."""
    fit, markers, cut_neck, rear_cut = fitted_coordinates(plan)
    offsets = ear_offsets(fit, markers)
    scale = float(plan["height_m"]) / (SCAN_MAX[2] - SCAN_MIN[2])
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
    materials = []
    for name, gray in [("Portrait clay", .63), ("Sclera", .80), ("Iris", .20), ("Pupil", .035)]:
        material = bpy.data.materials.new(name)
        material.diffuse_color = (gray,gray,gray,1.)
        materials.append(material)
    portraits = []
    for template, label in [(reference, "Sculpt"), (cage, "Target")]:
        source = np.array([v.co[:] for v in template.data.vertices])
        ears = ear_weights(source)
        coords = move_ears(source, fit(source), ears, offsets, scale)
        faces = [p.vertices[:] for p in template.data.polygons]
        active_groups = dict(groups) if template == cage else {}
        material_ids = None
        if "upper_lid" in markers and markers["upper_lid"][2] > markers["lower_lid"][2]:
            coords, faces, material_ids = open_eyes(template, coords, faces, active_groups, sockets, markers)
        obj = make_mesh(label, coords, faces, active_groups, materials, material_ids,
                        {f"Ear {side}": weight for side, weight in ears.items()})
        if cut_neck:
            trim_mesh(obj.data, (0,0,0), (0,0,1))
        if rear_cut:
            intercept, gradient = rear_cut
            trim_mesh(obj.data, (0,intercept,0), (0,-1,gradient))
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
    cuts = []
    if cut_neck:
        cuts.append({"point": [0., 0., 0.], "normal": [0., 0., 1.]})
    if rear_cut:
        normal = np.array([0., -1., rear_cut[1]])
        cuts.append({"point": [0., float(rear_cut[0]), 0.], "normal": (normal / np.linalg.norm(normal)).tolist()})
    pose = {"cuts": cuts, "pitch_degrees": head_pitch(markers, fit),
            "ear_move_mm": {side: [round(float(v) * 1000, 2) for v in o] for side, o in offsets.items()}}
    return block, sculpt, target, {name: [float(v) for v in point] for name, point in markers.items()}, pose
