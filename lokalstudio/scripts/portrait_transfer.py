"""Bake portrait detail from a project sculpt and guard every narrow contact against wrong-side projection.

The first Shrinkwrap pass projects the whole level-two transfer mesh onto the
project sculpt. Wherever two sculpt surfaces nearly touch, such as the lips or
the eyelids, a vertex can land on the opposing surface. Each guarded side has
its own source patch, vertex group and second Shrinkwrap pass that restricts
those vertices to the intended surface.
"""
from collections import defaultdict
from contextlib import contextmanager
from hashlib import sha256
import json

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree


# Name, cage loop that locates the contact, and the direction the guarded surface faces.
SIDES = (
    ("Upper lip", "Mouth - lip rim", (0, 0, -1)),
    ("Lower lip", "Mouth - lip rim", (0, 0, 1)),
    ("Eye L - upper lid", "Eye L - rim", (0, 0, -1)),
    ("Eye L - lower lid", "Eye L - rim", (0, 0, 1)),
    ("Eye R - upper lid", "Eye R - rim", (0, 0, -1)),
    ("Eye R - lower lid", "Eye R - rim", (0, 0, 1)),
)
TRANSFERRED = "portrait_transferred_position"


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
    # along the other diagonal changes its surface near a narrow contact.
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


def _region(target, loop):
    ids = _group_ids(target, loop)
    if len(ids) < 4:
        raise ValueError(f"{loop} needs a closed ring of cage vertices.")
    points = np.array([target.data.vertices[i].co[:] for i in ids])
    width = float(np.ptp(points[:, 0]))
    if width <= 0:
        raise ValueError(f"Measure the width of {loop} along the target's local X axis.")
    return Vector((points.min(0) + points.max(0)) / 2), width


def _patch_geometry(mesh, selected):
    """Extract the current tessellation of the selected source polygons."""
    ids = sorted({i for f in selected for i in mesh.polygons[f].vertices})
    index = {v: i for i, v in enumerate(ids)}
    triangles = [[index[i] for i in tri.vertices] for tri in mesh.loop_triangles if tri.polygon_index in selected]
    return ids, triangles


def _contact(sculpt_mesh, surface, cage, center, width, facing, claimed):
    """Find cage vertices whose nearest sculpt point faces `facing` across a narrow gap."""
    facing = Vector(facing)
    epsilon = width * .0003
    candidates = []
    for v in cage.vertices:
        if v.index in claimed:
            continue
        offsets = (v.co - center) / width
        if abs(offsets.x) > .23 or abs(offsets.y) > .36 or abs(offsets.z) > .20:
            continue
        point, normal, triangle, _ = surface.find_nearest(v.co)
        if normal.dot(facing) < .48 or normal.dot(v.normal) < .55:
            continue
        hit, other_normal, _, gap = surface.ray_cast(point + normal * epsilon, normal, width * .12)
        if hit is None or other_normal.dot(normal) > -.60 or gap < width * .003:
            continue
        # Place the vertex in the contact so the unrestricted pass reaches the opposing surface.
        seed = point.lerp(hit, .84)
        opposite, opposite_normal, _, _ = surface.find_nearest(seed)
        if opposite_normal.dot(normal) < -.60:
            face = sculpt_mesh.loop_triangles[triangle].polygon_index
            candidates.append((gap, v.index, face, point, opposite, seed))
    if not candidates:
        return None

    # Walk across shared edges to isolate a continuous patch of the guarded surface.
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
                        and sculpt_mesh.polygons[j].normal.dot(facing) > .18}
            patch_faces.update(frontier)
        vertices, faces = _patch_geometry(sculpt_mesh, patch_faces)
        patch_tree = BVHTree.FromPolygons([sculpt_mesh.vertices[i].co for i in vertices], faces)
        witnesses = {}
        for gap, i, face, point, opposite, seed in candidates:
            if face not in patch_faces:
                continue
            intended, _, _, distance = patch_tree.find_nearest(opposite)
            if distance > .28 * gap and (intended - point).length < .35 * gap:
                witnesses[i] = seed
        if witnesses:
            return sorted(patch_faces), vertices, faces, witnesses
    return None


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
    coords = np.empty(len(mesh.vertices) * 3, dtype=np.float64)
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
            misses = np.linalg.norm(_coords(baked) - _coords(mesh), axis=1)
            error = float(misses.max())
            # Multires reshape is exact to float precision except at creased cut
            # borders, where single vertices can miss by a few micrometres.
            if error > width * .001:
                worst = _coords(mesh)[int(misses.argmax())]
                raise ValueError("The baked Multires level differs from its projected source by up to "
                                 f"{error * _mm_per_unit(target):.3f} mm at {int((misses > width * .001).sum())} "
                                 f"vertices, worst at {np.round(worst, 4).tolist()}.")
    finally:
        bpy.data.objects.remove(donor, do_unlink=True)
    return error


def _mm_per_unit(target):
    scale = target.matrix_world.to_scale()
    if max(scale) - min(scale) > max(scale) * 1e-5:
        raise ValueError("Apply nonuniform scale to the target before measuring distances.")
    units = bpy.context.scene.unit_settings
    return 1000 * scale.x * (units.scale_length if units.system != "NONE" else 1)


def _sides(donor):
    return json.loads(donor.get("portrait_sides", "[]"))


def _measure(donor, side, surface, ids, mm, *, mode="demonstrate"):
    repair = donor.modifiers[side["modifier"]]
    mask = repair.target
    width = side["width"]
    intended = _tree(mask.data)
    repair.show_viewport = False
    try:
        with _snapshot(donor) as failed:
            wrong = {}
            for i in ids:
                point = failed.vertices[i].co
                _, guarded_normal, _, miss = intended.find_nearest(point)
                _, hit_normal, _, residual = surface.find_nearest(point)
                if residual <= width * .0002 and guarded_normal.dot(hit_normal) <= -.35 and miss >= width * .0002:
                    wrong[i] = miss
    finally:
        repair.show_viewport = True
    with _snapshot(donor) as corrected:
        fixed = {i: intended.find_nearest(corrected.vertices[i].co)[3] for i in ids}
    verified = sorted(i for i in wrong if fixed[i] <= width * .0001) if mode == "select" else sorted(ids)
    if not verified or any(fixed[i] > width * .0001 for i in verified):
        raise ValueError(f"The corrected witnesses must land on the intended surface: {side['name']}.")
    wrong_ids = sorted(wrong.keys() & set(verified))
    if mode == "demonstrate" and wrong_ids != verified:
        raise ValueError(f"The unrestricted pass did not reproduce every opposing hit: {side['name']}.")
    misses = [wrong[i] * mm for i in wrong_ids]
    return dict(witness_vertices=verified, witness_count=len(verified), wrong_count=len(wrong_ids),
                wrong_vertices=wrong_ids, wrong_min_mm=min(misses, default=None),
                wrong_max_mm=max(misses, default=None),
                corrected_max_mm=max(fixed[i] for i in verified) * mm)


def _remember_sculpt(sculpt, target):
    """Store the sculpt as transferred, in target space, to locate later edits."""
    with _snapshot(sculpt) as source:
        source.transform(target.matrix_world.inverted() @ sculpt.matrix_world)
        coords = _coords(source)
    mesh = sculpt.data
    if len(mesh.vertices) != len(coords):
        mesh = None
    attribute = sculpt.data.attributes.get(TRANSFERRED)
    if attribute is not None:
        sculpt.data.attributes.remove(attribute)
    if mesh is not None:
        attribute = sculpt.data.attributes.new(TRANSFERRED, "FLOAT_VECTOR", "POINT")
        attribute.data.foreach_set("vector", coords.astype(np.float32).ravel())


def transfer(sculpt, target):
    """Build a level-two Multires bake and leave every projection pass available."""
    if target.modifiers:
        raise ValueError("Start with the editable base cage. Use the correction command for an existing transfer.")
    mm = _mm_per_unit(target)
    regions = {}
    for _, loop, _ in SIDES:
        if loop not in regions and target.vertex_groups.get(loop) is not None:
            regions[loop] = _region(target, loop)
    if "Mouth - lip rim" not in regions:
        raise ValueError("The target needs its Mouth - lip rim loop.")
    _active(target)
    multires = target.modifiers.new("Portrait detail", "MULTIRES")
    for _ in range(2):
        bpy.ops.object.multires_subdivide(modifier=multires.name)
    target["portrait_multires"] = multires.name
    target["portrait_multires_uid"] = multires.persistent_uid
    donor = _object("Portrait transfer - inspect all passes", _evaluated(target), target)
    influence = donor.vertex_groups.new(name="Transfer influence - protect folds")
    influence.add(list(range(len(donor.data.vertices))), 1, "REPLACE")
    first = _shrinkwrap(donor, "1 - nearest on the project sculpt", sculpt, influence)
    donor["portrait_full_projection"] = first.name
    donor["portrait_influence"] = influence.name
    sides, seeds, unguarded = [], {}, {}
    with _snapshot(sculpt) as source:
        source.transform(target.matrix_world.inverted() @ sculpt.matrix_world)
        surface = _tree(source)
        source_topology = _topology(source)
        claimed = set()
        for name, loop, facing in SIDES:
            if loop not in regions:
                unguarded[name] = f"The target has no {loop} loop."
                continue
            center, width = regions[loop]
            found = _contact(source, surface, donor.data, center, width, facing, claimed)
            if found is None:
                unguarded[name] = "No opposing surface lies within the contact gap."
                continue
            patch_faces, vertices, faces, witnesses = found
            claimed.update(witnesses)
            mesh = bpy.data.meshes.new(f"{name} surface")
            mesh.from_pydata([source.vertices[i].co for i in vertices], [], faces)
            mesh.update()
            mask = _object(f"Portrait source - {name.lower()} only", mesh, target)
            mask["portrait_source_faces"] = patch_faces
            mask["portrait_source_vertices"] = vertices
            mask["portrait_source_topology"] = source_topology
            mask["portrait_patch_topology"] = _topology(mask.data)
            group = donor.vertex_groups.new(name=f"{name} witnesses")
            group.add(list(witnesses), 1, "REPLACE")
            repair = _shrinkwrap(donor, f"2 - constrain {name.lower()}", mask, group)
            sides.append({"name": name, "loop": loop, "modifier": repair.name, "group": group.name, "width": width})
            seeds[name] = witnesses
    if not any(side["loop"] == "Mouth - lip rim" for side in sides):
        raise ValueError("No opposing lip surfaces resolved at the fitted rim. Inspect the mouth gap and the sculpt normals.")
    for side in sides:
        for i, point in seeds[side["name"]].items():
            donor.data.vertices[i].co = point
    donor["portrait_sides"] = json.dumps(sides)
    protected = set()
    reports = {}
    with _snapshot(target) as clean:
        for side in sides:
            witnesses = seeds[side["name"]]
            measured = _measure(donor, side, surface, list(witnesses), mm, mode="select")
            rejected = sorted(witnesses.keys() - set(measured["witness_vertices"]))
            for i in rejected:
                donor.data.vertices[i].co = clean.vertices[i].co
                del witnesses[i]
            if rejected:
                donor.vertex_groups[side["group"]].remove(rejected)
        for _ in range(12):
            with _snapshot(donor) as result:
                folds = _folded_vertices(clean, result)
            if not folds:
                break
            folds |= {i for e in clean.edges if any(j in folds for j in e.vertices) for i in e.vertices}
            for side in sides:
                witnesses = seeds[side["name"]]
                excluded = sorted(witnesses.keys() & folds)
                # A witness next to a fold can be left at its original cage position.
                for i in excluded:
                    donor.data.vertices[i].co = clean.vertices[i].co
                    del witnesses[i]
                if excluded:
                    donor.vertex_groups[side["group"]].remove(excluded)
            influence.add(sorted(folds), 0, "REPLACE")
            protected.update(folds)
        else:
            raise ValueError("The projected mesh still has inverted triangles. Revise the cage fit.")
        for side in list(sides):
            if not seeds[side["name"]]:
                unguarded[side["name"]] = "Every witness lies in a folded region."
                _remove_side(donor, side)
                sides.remove(side)
                continue
            reports[side["name"]] = _measure(donor, side, surface, list(seeds[side["name"]]), mm)
        donor["portrait_sides"] = json.dumps(sides)
        before = mm * np.mean([surface.find_nearest(v.co)[3] for v in clean.vertices]).item()
    with _snapshot(donor) as result:
        after = mm * np.mean([surface.find_nearest(v.co)[3] for v in result.vertices]).item()
        reshape = _reshape(target, result, regions["Mouth - lip rim"][1]) * mm
    target["portrait_sculpt"] = sculpt
    target["portrait_donor"] = donor
    target["portrait_cage_topology"] = _topology(target.data)
    donor["portrait_level_topology"] = _topology(donor.data)
    for side in sides:
        donor["portrait_witnesses " + side["name"]] = reports[side["name"]]["witness_vertices"]
        mask = donor.modifiers[side["modifier"]].target
        mask.hide_set(True)
        mask.hide_render = True
    donor.hide_set(True)
    donor.hide_render = True
    _remember_sculpt(sculpt, target)
    return {"guarded": reports, "unguarded": unguarded, "before_mean_mm": before, "after_mean_mm": after,
            "reshape_max_mm": reshape, "protected_vertices": len(protected), "donor": donor.name}


def _remove_side(donor, side):
    repair = donor.modifiers.get(side["modifier"])
    mask = repair.target if repair else None
    if repair:
        donor.modifiers.remove(repair)
    group = donor.vertex_groups.get(side["group"])
    if group:
        donor.vertex_groups.remove(group)
    if mask is not None:
        mesh = mask.data
        bpy.data.objects.remove(mask, do_unlink=True)
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)


def _helpers(sculpt, target):
    """Validate the saved transfer and return its donor and guarded sides."""
    if target.get("portrait_sculpt") != sculpt:
        raise ValueError("Use the project sculpt associated with this target.")
    multires = target.modifiers.get(target.get("portrait_multires", ""))
    if (multires is None or list(target.modifiers) != [multires] or multires.type != "MULTIRES"
            or multires.persistent_uid != target.get("portrait_multires_uid")):
        raise ValueError("Restore the target's original portrait Multires modifier.")
    donor = target.get("portrait_donor")
    if not donor or donor in (sculpt, target):
        raise ValueError("The original portrait transfer is required.")
    sides = _sides(donor)
    first = donor.modifiers.get(donor.get("portrait_full_projection", ""))
    repairs = [donor.modifiers.get(side["modifier"]) for side in sides]
    if (not first or None in repairs or list(donor.modifiers) != [first, *repairs]
            or first.type != "SHRINKWRAP" or first.target != sculpt
            or donor.vertex_groups.get(first.vertex_group) is None
            or any(r.type != "SHRINKWRAP" or not r.target or r.target.modifiers or r.vertex_group != s["group"]
                   for r, s in zip(repairs, sides))):
        raise ValueError("Restore the donor's Shrinkwrap passes, the project sculpt and the guarded source patches.")
    return multires, donor, sides


def rebuild(sculpt, target):
    """Refit the entire level-two surface to the current, possibly remeshed, project sculpt."""
    multires, donor, sides = _helpers(sculpt, target)
    masks = [donor.modifiers[side["modifier"]].target for side in sides]
    collection = target.users_collection[0]
    allowed = {target, donor, collection, bpy.context.scene}
    users = bpy.data.user_map(subset={donor, *masks})
    if any(obj.users_collection != (collection,) or users[obj] - allowed for obj in (donor, *masks)):
        raise ValueError("Other project data still use the transfer helpers. Keep their references before rebuilding.")
    # Blender stores displacement grids on the mesh. A linked duplicate must
    # retain its grids when we replace this target's modifier.
    if target.data.users > 1:
        target.data = target.data.copy()
    target.modifiers.remove(multires)
    for obj in (donor, *masks):
        mesh = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)
    return dict(transfer(sculpt, target), operation="rebuild")


def retransfer(sculpt, target, reach=None):
    """Project the regions of the target whose source changed since the last transfer.

    Every guarded patch is refreshed from the current sculpt. Only level-two vertices
    within `reach` of a changed sculpt vertex take their new projection, so the rest
    of the target keeps its baked detail.
    """
    multires, donor, sides = _helpers(sculpt, target)
    mm = _mm_per_unit(target)
    _, width = _region(target, "Mouth - lip rim")
    if _topology(target.data) != target["portrait_cage_topology"] or _topology(donor.data) != donor["portrait_level_topology"]:
        raise ValueError("The cage or transfer topology changed. Rebuild the projection setup with --full.")
    stored = sculpt.data.attributes.get(TRANSFERRED)
    with _snapshot(sculpt) as source:
        for side in sides:
            if _topology(source) != donor.modifiers[side["modifier"]].target["portrait_source_topology"]:
                raise ValueError("The sculpt topology changed. Rebuild the transfer with --full to locate the guarded surfaces.")
        source.transform(target.matrix_world.inverted() @ sculpt.matrix_world)
        surface = _tree(source)
        current = _coords(source)
        if stored is None or len(stored.data) != len(current):
            raise ValueError("The sculpt has no record of its transferred shape. Rebuild the transfer with --full.")
        previous = np.empty(len(current) * 3, dtype=np.float32)
        stored.data.foreach_get("vector", previous)
        previous = previous.reshape(-1, 3)
        moved = np.linalg.norm(current - previous, axis=1)
        # The faint tail of a smooth edit needs no new projection; reprojecting it
        # would trade the baked surface for the projection residual.
        changed = np.flatnonzero(moved > max(width * 1e-5, float(moved.max(initial=0.)) * .02))
        for side in sides:
            mask = donor.modifiers[side["modifier"]].target
            vertices, triangles = _patch_geometry(source, set(mask["portrait_source_faces"]))
            if mask.data.users > 1:
                mask.data = mask.data.copy()
            mask.data.clear_geometry()
            mask.data.from_pydata([source.vertices[i].co for i in vertices], [], triangles)
            mask.data.update()
            mask["portrait_patch_topology"] = _topology(mask.data)
    multires.levels = multires.total_levels
    guarded = {}
    for side in sides:
        ids = sorted(_group_ids(donor, side["group"]))
        if ids != list(donor.get("portrait_witnesses " + side["name"], ids)):
            raise ValueError(f"Restore the original witness group: {side['group']}.")
        guarded[side["name"]] = _measure(donor, side, surface, ids, mm, mode="rerun")
    report = {"operation": "local", "changed_sculpt_vertices": int(len(changed)), "guarded": guarded}
    if not len(changed):
        report.update(affected_target_vertices=0, inside_max_change_mm=0., outside_max_change_mm=0.)
        return report
    if reach is None:
        reach = float(moved.max()) * 2 + width * .15
    tree = KDTree(2 * len(changed))
    for n, i in enumerate(changed):
        tree.insert(current[i], 2 * n)
        tree.insert(previous[i], 2 * n + 1)
    tree.balance()
    with _snapshot(donor) as projected, _snapshot(target) as level:
        if _topology(level) != donor["portrait_level_topology"]:
            raise ValueError("The target topology or its Multires level changed. Rebuild the transfer with --full.")
        old = _coords(level)
        affected = {i for i, v in enumerate(level.vertices) if tree.find(v.co)[2] <= reach}
        kept = set()
        with _snapshot(target) as before:
            # As in the first transfer, a vertex whose projection would turn a
            # triangle over keeps its current position, together with its neighbours.
            for _ in range(12):
                for i in range(len(old)):
                    level.vertices[i].co = projected.vertices[i].co if i in affected else before.vertices[i].co
                level.update()
                folds = _folded_vertices(before, level)
                if not folds:
                    break
                folds |= {i for e in before.edges if any(j in folds for j in e.vertices) for i in e.vertices}
                if not folds & affected:
                    raise ValueError("The local transfer folds the surface. Reduce the sculpt edit or revise the cage.")
                kept |= folds & affected
                affected -= folds
            else:
                raise ValueError("The local transfer folds the surface. Reduce the sculpt edit or revise the cage.")
        affected = sorted(affected)
        if target.data.users > 1:
            target.data = target.data.copy()
        report["reshape_max_mm"] = _reshape(target, level, width) * mm
    with _snapshot(target) as baked:
        delta = np.linalg.norm(_coords(baked) - old, axis=1) * mm
    inside = np.zeros(len(delta), dtype=bool)
    inside[affected] = True
    report.update(affected_target_vertices=len(affected), kept_to_avoid_folds=len(kept), reach_mm=float(reach * mm),
                  inside_max_change_mm=float(delta[inside].max(initial=0.)),
                  outside_max_change_mm=float(delta[~inside].max(initial=0.)))
    _remember_sculpt(sculpt, target)
    return report
