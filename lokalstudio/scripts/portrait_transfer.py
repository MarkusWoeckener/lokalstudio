"""Bake portrait detail from a project sculpt and repeat the masked lip correction."""
from collections import defaultdict
from contextlib import contextmanager
from hashlib import sha256

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


WITNESSES = "Upper lip witnesses"


def _evaluated(obj):
    bpy.context.view_layer.update()
    return bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))


@contextmanager
def _snapshot(obj):
    mesh = _evaluated(obj)
    try:
        yield mesh
    finally:
        bpy.data.meshes.remove(mesh)


def _object(name, mesh, target):
    obj = bpy.data.objects.new(name, mesh)
    target.users_collection[0].objects.link(obj)
    obj.matrix_world = target.matrix_world.copy()
    return obj


def _active(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.hide_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


def _tree(mesh):
    # Shrinkwrap projects onto Blender's tessellation. Splitting a nonplanar quad
    # along the other diagonal changes its surface near a narrow lip contact.
    mesh.calc_loop_triangles()
    return BVHTree.FromPolygons([v.co for v in mesh.vertices],
                                [t.vertices[:] for t in mesh.loop_triangles], all_triangles=True)


def _topology(mesh):
    """Track vertex correspondence across edits, including same-size remeshes."""
    signature = sha256()
    signature.update(np.asarray([len(mesh.vertices), len(mesh.edges), len(mesh.polygons)], dtype="<i8").tobytes())
    for items, key, width in [(mesh.edges, "vertices", 2), (mesh.polygons, "loop_total", 1),
                              (mesh.loops, "vertex_index", 1)]:
        values = np.empty(len(items) * width, dtype=np.int32)
        items.foreach_get(key, values)
        signature.update(values.astype("<i4", copy=False).tobytes())
    return signature.hexdigest()


def _group_ids(obj, name):
    group = obj.vertex_groups.get(name)
    if group is None:
        raise ValueError(f"Missing portrait vertex group: {name}")
    return [v.index for v in obj.data.vertices if any(g.group == group.index and g.weight > 0 for g in v.groups)]


def _lip_region(target):
    ids = _group_ids(target, target.get("portrait_mouth_group", "Mouth - lip rim"))
    if len(ids) < 4:
        raise ValueError("The lip rim needs a closed ring of cage vertices.")
    points = np.array([target.data.vertices[i].co[:] for i in ids])
    width = float(np.ptp(points[:, 0]))
    if width <= 0:
        raise ValueError("Measure lip width along the target's local X axis.")
    return Vector((points.min(0) + points.max(0)) / 2), width


def _patch_geometry(mesh, selected):
    """Extract the current tessellation of the selected source polygons."""
    ids = sorted({i for f in selected for i in mesh.polygons[f].vertices})
    index = {v: i for i, v in enumerate(ids)}
    triangles = [[index[i] for i in tri.vertices] for tri in mesh.loop_triangles if tri.polygon_index in selected]
    return ids, triangles


def _lip_contact(sculpt_mesh, surface, cage, center, width):
    """Cast a ray from the underside of the upper lip onto the opposing surface."""
    epsilon = width * .0003
    candidates = []
    for v in cage.vertices:
        offsets = (v.co - center) / width
        if abs(offsets.x) > .23 or abs(offsets.y) > .36 or abs(offsets.z) > .20:
            continue
        point, normal, triangle, _ = surface.find_nearest(v.co)
        if normal.z > -.48 or normal.dot(v.normal) < .55:
            continue
        hit, other_normal, _, gap = surface.ray_cast(point + normal * epsilon, normal, width * .12)
        if hit is None or other_normal.dot(normal) > -.60 or gap < width * .003:
            continue
        seed = point.lerp(hit, .84)
        lower, lower_normal, _, _ = surface.find_nearest(seed)
        if lower_normal.dot(normal) < -.60:
            face = sculpt_mesh.loop_triangles[triangle].polygon_index
            candidates.append((gap, v.index, face, point, lower, seed))
    if not candidates:
        raise ValueError("No opposing lip surfaces resolved at the fitted rim. Inspect the mouth gap and the sculpt normals.")

    # Walk across shared edges to isolate a continuous patch of the upper lip.
    edges = defaultdict(list)
    for face in sculpt_mesh.polygons:
        for key in face.edge_keys:
            edges[key].append(face.index)
    for _, _, anchor_face, anchor, _, _ in sorted(candidates, key=lambda c: -c[0]):
        patch_faces = {anchor_face}
        frontier = {anchor_face}
        while frontier:
            neighbours = {j for i in frontier for key in sculpt_mesh.polygons[i].edge_keys for j in edges[key]}
            frontier = {j for j in neighbours - patch_faces
                        if (sculpt_mesh.polygons[j].center - anchor).length < width * .14
                        and sculpt_mesh.polygons[j].normal.z < -.18}
            patch_faces.update(frontier)
        vertices, faces = _patch_geometry(sculpt_mesh, patch_faces)
        points = [sculpt_mesh.vertices[i].co for i in vertices]
        patch_tree = BVHTree.FromPolygons(points, faces)
        witnesses = {}
        for gap, i, face, point, lower, seed in candidates:
            if face not in patch_faces:
                continue
            intended, _, _, distance = patch_tree.find_nearest(lower)
            if distance > .28 * gap and (intended - point).length < .35 * gap:
                witnesses[i] = seed
        if witnesses:
            return sorted(patch_faces), vertices, faces, witnesses
    raise ValueError("The isolated lip patch could not recover a wrong-side projection. Inspect the fitted lip rim.")


def _shrinkwrap(obj, name, source, group):
    mod = obj.modifiers.new(name, "SHRINKWRAP")
    mod.target = source
    mod.wrap_method = "NEAREST_SURFACEPOINT"
    mod.vertex_group = group.name
    mod.show_on_cage = True
    mod.show_in_editmode = True
    return mod


def _folded_vertices(before, after):
    before.calc_loop_triangles()
    after.calc_loop_triangles()
    return {i for a, b in zip(before.loop_triangles, after.loop_triangles)
            if a.normal.dot(b.normal) < .2 for i in a.vertices}


def _coords(mesh):
    coords = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", coords)
    return coords.reshape(-1, 3)


def _reshape(target, mesh, width):
    donor = _object("Portrait reshape input", mesh, target)
    try:
        _active(target)
        donor.select_set(True)
        if bpy.ops.object.multires_reshape(modifier=target["portrait_multires"]) != {"FINISHED"}:
            raise ValueError("Blender could not transfer the projected coordinates to Multires.")
        with _snapshot(target) as baked:
            error = float(np.max(np.linalg.norm(_coords(baked) - _coords(mesh), axis=1)))
            if error > width * .0001:
                raise ValueError("The baked Multires level differs from its projected source.")
    finally:
        bpy.data.objects.remove(donor, do_unlink=True)
    return error


def _mm_per_unit(target):
    scale = target.matrix_world.to_scale()
    if max(scale) - min(scale) > max(scale) * 1e-5:
        raise ValueError("Apply nonuniform scale to the target before measuring lip distances.")
    units = bpy.context.scene.unit_settings
    return 1000 * scale.x * (units.scale_length if units.system != "NONE" else 1)


def _measure(donor, mask, surface, ids, width, mm, *, mode="demonstrate"):
    intended = _tree(mask.data)
    repair = donor.modifiers[donor["portrait_repair"]]
    repair.show_viewport = False
    try:
        with _snapshot(donor) as failed:
            wrong = {}
            for i in ids:
                point = failed.vertices[i].co
                _, upper_normal, _, miss = intended.find_nearest(point)
                _, hit_normal, _, residual = surface.find_nearest(point)
                if residual <= width * .0002 and upper_normal.dot(hit_normal) <= -.35 and miss >= width * .0002:
                    wrong[i] = miss
    finally:
        repair.show_viewport = True
    with _snapshot(donor) as corrected:
        fixed = {i: intended.find_nearest(corrected.vertices[i].co)[3] for i in ids}
    if mode == "select":
        verified = sorted(i for i in wrong if fixed[i] <= width * .0001)
    else:
        verified = sorted(ids)
    if not verified or any(fixed[i] > width * .0001 for i in verified):
        raise ValueError("The corrected witnesses must land on the intended upper lip patch.")
    wrong_ids = sorted(wrong.keys() & set(verified))
    if mode == "demonstrate" and wrong_ids != verified:
        raise ValueError("The unrestricted pass did not reproduce every opposing-lip hit.")
    misses = [wrong[i] * mm for i in wrong_ids]
    return dict(witness_vertices=verified, witness_count=len(verified), wrong_count=len(wrong_ids),
                wrong_vertices=wrong_ids, wrong_min_mm=min(misses, default=None), wrong_max_mm=max(misses, default=None),
                corrected_max_mm=max(fixed[i] for i in verified) * mm)


def transfer(sculpt, target):
    """Build a level-two Multires bake and leave both projection passes available."""
    if target.modifiers:
        raise ValueError("Start with the editable base cage. Use the correction command for an existing transfer.")
    mm = _mm_per_unit(target)
    center, width = _lip_region(target)
    _active(target)
    multires = target.modifiers.new("Portrait detail", "MULTIRES")
    for _ in range(2):
        bpy.ops.object.multires_subdivide(modifier=multires.name)
    target["portrait_multires"] = multires.name
    target["portrait_multires_uid"] = multires.persistent_uid
    donor = _object("Portrait transfer - inspect both passes", _evaluated(target), target)
    with _snapshot(sculpt) as source:
        source.transform(target.matrix_world.inverted() @ sculpt.matrix_world)
        surface = _tree(source)
        patch_faces, vertices, faces, seeds = _lip_contact(source, surface, donor.data, center, width)
        mask_mesh = bpy.data.meshes.new("Upper lip surface")
        mask_mesh.from_pydata([source.vertices[i].co for i in vertices], [], faces)
        mask_mesh.update()
        source_topology = _topology(source)
    mask = _object("Portrait source - upper lip only", mask_mesh, target)
    mask["portrait_source_faces"] = patch_faces
    mask["portrait_source_vertices"] = vertices
    mask["portrait_source_topology"] = source_topology
    mask["portrait_patch_topology"] = _topology(mask.data)
    influence = donor.vertex_groups.new(name="Transfer influence - protect folds")
    influence.add(list(range(len(donor.data.vertices))), 1, "REPLACE")
    witnesses = donor.vertex_groups.new(name=WITNESSES)
    witnesses.add(list(seeds), 1, "REPLACE")
    for i, point in seeds.items():
        donor.data.vertices[i].co = point
    first = _shrinkwrap(donor, "1 - nearest on the project sculpt", sculpt, influence)
    donor["portrait_full_projection"] = first.name
    donor["portrait_influence"] = influence.name
    repair = _shrinkwrap(donor, "2 - constrain upper lip", mask, witnesses)
    donor["portrait_repair"] = repair.name
    protected = set()
    with _snapshot(target) as clean:
        measured = _measure(donor, mask, surface, list(seeds), width, mm, mode="select")
        rejected = sorted(seeds.keys() - set(measured["witness_vertices"]))
        if rejected:
            for i in rejected:
                donor.data.vertices[i].co = clean.vertices[i].co
                del seeds[i]
            witnesses.remove(rejected)
        for _ in range(12):
            with _snapshot(donor) as result:
                folds = _folded_vertices(clean, result)
            if not folds:
                break
            folds |= {i for e in clean.edges if any(j in folds for j in e.vertices) for i in e.vertices}
            if seeds.keys() & folds:
                # A witness next to a fold can be left at its original cage position.
                excluded = list(seeds.keys() & folds)
                for i in excluded:
                    donor.data.vertices[i].co = clean.vertices[i].co
                    del seeds[i]
                witnesses.remove(excluded)
                if not seeds:
                    raise ValueError("All lip witnesses are in a folded region. Revise the mouth fit.")
            influence.add(sorted(folds), 0, "REPLACE")
            protected.update(folds)
        else:
            raise ValueError("The projected mesh still has inverted triangles. Revise the cage fit.")
        report = _measure(donor, mask, surface, list(seeds), width, mm)
        report["before_mean_mm"] = mm * np.mean([surface.find_nearest(v.co)[3] for v in clean.vertices]).item()
    with _snapshot(donor) as result:
        report["after_mean_mm"] = mm * np.mean([surface.find_nearest(v.co)[3] for v in result.vertices]).item()
        report["reshape_max_mm"] = _reshape(target, result, width) * mm
    target["portrait_sculpt"] = sculpt
    target["portrait_donor"] = donor
    target["portrait_mask"] = mask
    target["portrait_cage_topology"] = _topology(target.data)
    donor["portrait_level_topology"] = _topology(donor.data)
    donor["portrait_witness_vertices"] = report["witness_vertices"]
    for obj in (donor, mask):
        obj.hide_set(True)
        obj.hide_render = True
    return dict(report, protected_vertices=len(protected), donor=donor.name, mask=mask.name)


def rebuild(sculpt, target):
    """Refit the entire level-two surface to the current, possibly remeshed, project sculpt."""
    if target.get("portrait_sculpt") != sculpt:
        raise ValueError("Use the project sculpt associated with this target.")
    multires = target.modifiers.get(target.get("portrait_multires", ""))
    if (multires is None or list(target.modifiers) != [multires] or multires.type != "MULTIRES"
            or multires.persistent_uid != target.get("portrait_multires_uid")):
        raise ValueError("Cannot replace the target's modifier stack: expected its original portrait Multires.")
    donor, mask = target.get("portrait_donor"), target.get("portrait_mask")
    if not donor or not mask or len({sculpt, target, donor, mask}) != 4:
        raise ValueError("The original portrait transfer and upper lip mask are required for a rebuild.")
    first = donor.modifiers.get(donor.get("portrait_full_projection", ""))
    repair = donor.modifiers.get(donor.get("portrait_repair", ""))
    if (not first or not repair or list(donor.modifiers) != [first, repair] or mask.modifiers
            or first.type != "SHRINKWRAP" or first.target != sculpt
            or repair.type != "SHRINKWRAP" or repair.target != mask):
        raise ValueError("Cannot replace modified or unrelated portrait projection helpers.")
    collection = target.users_collection[0]
    allowed = {target, donor, collection, bpy.context.scene}
    users = bpy.data.user_map(subset={donor, mask})
    if any(obj.users_collection != (collection,) or users[obj] - allowed for obj in (donor, mask)):
        raise ValueError("Other project data still use the transfer helpers. Keep their references before rebuilding.")

    # Blender stores displacement grids on the mesh. A linked duplicate must
    # retain its grids when we replace this target's modifier.
    if target.data.users > 1:
        target.data = target.data.copy()
    target.modifiers.remove(multires)
    for obj in (donor, mask):
        mesh = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)
    return transfer(sculpt, target)


def rerun(sculpt, target):
    """Refresh the same anatomical patch after a sculpt edit and rebake only its witnesses."""
    if target.get("portrait_sculpt") != sculpt:
        raise ValueError("Use the project sculpt associated with this target.")
    mm = _mm_per_unit(target)
    _, width = _lip_region(target)
    donor, mask = target["portrait_donor"], target["portrait_mask"]
    if (_topology(target.data) != target["portrait_cage_topology"]
            or _topology(donor.data) != donor["portrait_level_topology"]
            or _topology(mask.data) != mask["portrait_patch_topology"]):
        raise ValueError("The cage, transfer or mask topology changed. Rebuild the projection setup.")
    first = donor.modifiers.get(donor["portrait_full_projection"])
    repair = donor.modifiers.get(donor["portrait_repair"])
    if (not first or not repair or list(donor.modifiers) != [first, repair]
            or first.type != "SHRINKWRAP" or repair.type != "SHRINKWRAP"
            or first.target != sculpt or repair.target != mask
            or not first.show_viewport or first.vertex_group != donor["portrait_influence"]
            or donor.vertex_groups.get(first.vertex_group) is None
            or repair.vertex_group != WITNESSES):
        raise ValueError("Restore the donor's two Shrinkwrap passes, project sculpt and upper-lip mask.")
    mr = target.modifiers.get(target["portrait_multires"])
    if not mr or list(target.modifiers) != [mr] or mr.type != "MULTIRES" or not mr.show_viewport:
        raise ValueError("Restore the target's active portrait Multires modifier before rebaking.")
    ids = sorted(_group_ids(donor, WITNESSES))
    if ids != list(donor.get("portrait_witness_vertices", ids)):
        raise ValueError("Restore the original upper-lip witness group before rebaking.")
    with _snapshot(sculpt) as source:
        if _topology(source) != mask["portrait_source_topology"]:
            raise ValueError("The sculpt topology changed. Build a new transfer to locate the current lip surface.")
        source.transform(target.matrix_world.inverted() @ sculpt.matrix_world)
        surface = _tree(source)
        vertices, triangles = _patch_geometry(source, set(mask["portrait_source_faces"]))
        if mask.data.users > 1:
            mask.data = mask.data.copy()
        mask.data.clear_geometry()
        mask.data.from_pydata([source.vertices[i].co for i in vertices], [], triangles)
        mask.data.update()
        mask["portrait_patch_topology"] = _topology(mask.data)
    mr.levels = mr.total_levels
    report = _measure(donor, mask, surface, ids, width, mm, mode="rerun")
    with _snapshot(donor) as projected, _snapshot(target) as current:
        if _topology(current) != donor["portrait_level_topology"]:
            raise ValueError("The target topology or its Multires level changed. Build a new transfer.")
        old = _coords(current)
        for i in ids:
            current.vertices[i].co = projected.vertices[i].co
        current.update()
        with _snapshot(target) as previous:
            if _folded_vertices(previous, current):
                raise ValueError("The local correction folds the lip. Reduce the sculpt edit or revise the cage.")
        if target.data.users > 1:
            target.data = target.data.copy()
        report["reshape_max_mm"] = _reshape(target, current, width) * mm
        with _snapshot(target) as baked:
            delta = np.linalg.norm(_coords(baked) - old, axis=1) * mm
            unchanged = np.ones(len(delta), dtype=bool)
            unchanged[ids] = False
            report["outside_patch_max_change_mm"] = float(delta[unchanged].max())
            report["witness_max_change_mm"] = float(delta[ids].max())
    return report
