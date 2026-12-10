"""Blender background operations for modellbau.py."""

import hashlib
import json
import math
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, kdtree
from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan_fields import plan_fields
from scene_names import find, resolve
from mesh_normals import orient_faces
from mesh_topology import optimize_static
from model_surface import finish_model, finish_surface
from profile_ledge import profile_ledge
from profilpfad import build_sweep
from railing import build_railing
from assembly_lattice import revise_assembly
from assembly_joins import assemble_modules
from print_export import export_print
from cloth_drape import drape
from body_poses import body_poses
from guide_hair import hairstyle


def vec(value, size):
    if len(value) != size or not all(math.isfinite(v) for v in value):
        raise ValueError(f"Expected {size} finite coordinates.")
    return Vector(value)


def geometry(obj):
    bm = bmesh.new()
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    try:
        bm.from_mesh(mesh)
        unseen = set(bm.verts)
        islands = 0
        while unseen:
            pending = [unseen.pop()]
            islands += 1
            while pending:
                v = pending.pop()
                neighbours = {edge.other_vert(v) for edge in v.link_edges} & unseen
                unseen -= neighbours
                pending.extend(neighbours)
        return dict(
            volumen=bm.calc_volume(signed=True),
            inseln=islands,
            offene_oder_inkonsistente_kanten=sum(
                not e.is_manifold or not e.is_contiguous for e in bm.edges
            ),
            nullflaechen=sum(f.calc_area() <= 1e-15 for f in bm.faces),
        )
    finally:
        bm.free()
        evaluated.to_mesh_clear()


def loft(piece):
    pts = []
    rings = piece["ringe"]
    if len(rings) < 2:
        raise ValueError("Each solid needs at least two cross sections.")
    levels = []
    for ring in rings:
        z = float(ring["z"])
        scale = vec(ring.get("faktor", [1, 1]), 2)
        shift = vec(ring.get("versatz", [0, 0]), 2)
        if not math.isfinite(z) or (levels and z <= levels[-1]) or min(scale) <= 0:
            raise ValueError("Ring heights must increase and cross-section scale factors must be positive.")
        levels.append(z)
        section = [vec(p, 2) * scale + shift for p in ring.get("xy", piece.get("kontur", []))]
        if not pts:
            n = len(section)
        if len(section) != n or n < 3:
            raise ValueError("All cross sections must have the same number of vertices, at least three.")
        # Consistent strictly convex sections avoid crossed caps and ambiguous point order.
        crosses = [
            (section[(i + 1) % n] - section[i]).cross(section[(i + 2) % n] - section[(i + 1) % n])
            for i in range(n)
        ]
        if min(crosses) <= 0 or any(
            (section[(i + 1) % n] - section[i]).cross(section[k] - section[i]) <= 0
            for i in range(n)
            for k in range(n)
            if k not in (i, (i + 1) % n)
        ):
            raise ValueError("Specify each ring as a strictly convex counterclockwise contour.")
        pts.extend((p.x, p.y, z) for p in section)
    faces = [tuple(reversed(range(n)))]
    for idx in range(len(rings) - 1):
        start = idx * n
        for i in range(n):
            j = (i + 1) % n
            faces.append((start + i, start + j, start + n + j, start + n + i))
    faces.append(tuple(range(len(pts) - n, len(pts))))
    mesh = bpy.data.meshes.new(piece["name"])
    mesh.from_pydata(pts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(piece["name"], mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    return obj


def valid_body(stats, orientation):
    shells = orientation["shells"]
    return (
        all(shell["closed"] and not shell["ambiguous"] for shell in shells)
        and sum(shell["cavity"] is False for shell in shells) == 1
        and stats["inseln"] == len(shells)
        and stats["volumen"] > 0
        and stats["offene_oder_inkonsistente_kanten"] == 0
        and stats["nullflaechen"] == 0
    )


def build(plan, dest):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    pieces = plan["teile"]
    if not pieces or len({p["name"] for p in pieces}) != len(pieces):
        raise ValueError("Give each component solid a unique name.")
    operations = []
    checkpoints = []
    extent = []
    base = None
    for piece in pieces:
        op = piece.get("operation", "vereinigen")
        if op not in ("vereinigen", "abziehen") or (base is None and op != "vereinigen"):
            raise ValueError("Start with a base solid, then add or subtract solids.")
        obj = loft(piece)
        orientation = orient_faces(obj.data)
        piece_stats = geometry(obj)
        if not valid_body(piece_stats, orientation):
            raise ValueError("Invalid base solid: " + piece["name"])
        if base is None:
            base = obj
            stats = piece_stats
        else:
            prev = stats["volumen"]
            mod = base.modifiers.new(piece["name"], "BOOLEAN")
            mod.object = obj
            mod.solver = "EXACT"
            mod.operation = "UNION" if op == "vereinigen" else "DIFFERENCE"
            bpy.context.view_layer.objects.active = base
            bpy.ops.object.modifier_apply(modifier=mod.name)
            bpy.data.objects.remove(obj, do_unlink=True)
            orientation = orient_faces(base.data)
            bpy.context.view_layer.update()
            stats = geometry(base)
            volume_change = (stats["volumen"] - prev) * (1 if op == "vereinigen" else -1)
            if not valid_body(stats, orientation) or volume_change <= max(1e-15, abs(prev) * 1e-9):
                raise ValueError(
                    f"{piece['name']}: Union or cut produced no valid volume change."
                )
        operations.append(dict(teil=piece["name"], operation=op, orientierung=orientation, **stats))
        if plan.get("zwischenansichten"):
            directory = dest / f"stand-{len(operations):02d}"
            directory.mkdir()
            filename = directory / "modell.blend"
            bpy.ops.wm.save_as_mainfile(filepath=str(filename), copy=True, compress=True)
            extent.extend(tuple(v.co) for v in base.data.vertices)
            checkpoints.append(
                dict(teil=piece["name"], ordner=directory.name, szene=filename.relative_to(dest).as_posix())
            )
    base.name = plan["name"]
    topology = optimize_static(base, plan.get("topologie"))
    orientation = orient_faces(base.data)
    bpy.ops.object.select_all(action="DESELECT")
    base.select_set(True)
    bpy.context.view_layer.objects.active = base
    width = float(plan.get("fase", 0))
    if not math.isfinite(width) or width < 0:
        raise ValueError("Bevel width must be finite and nonnegative.")
    if width:
        mod = base.modifiers.new("Edge radius", "BEVEL")
        mod.width = width
        mod.segments = 3
        mod.harden_normals = True
        for face in base.data.polygons:
            face.use_smooth = True
        base.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
    mat = bpy.data.materials.new(plan.get("material", "Housing material"))
    mat.use_nodes = True
    mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (0.14, 0.24, 0.32, 1)
    base.data.materials.clear()
    base.data.materials.append(mat)
    for face in base.data.polygons:
        face.material_index = 0
    bpy.context.view_layer.update()
    surface = finish_surface(base, plan.get("atlasgroesse", 512), plan.get("texeldichte"))
    result = geometry(base)
    if not valid_body(result, orientation):
        raise ValueError(f"The evaluated geometry is not a closed solid: {result}")
    bpy.ops.wm.save_as_mainfile(filepath=str(dest / "modell.blend"))
    report = dict(bestanden=True, schritte=operations, ergebnis=result,
                  topologie=topology, orientierung=orientation, **surface)
    if checkpoints:
        directory = dest / "endansichten"
        directory.mkdir()
        checkpoints.append(dict(teil="Endstand", ordner=directory.name, szene="modell.blend"))
        report.update(
            kontrollstaende=checkpoints,
            bildraum=[fn(p[i] for p in extent) for fn in (min, max) for i in range(3)],
        )
    return report


def frame_matrix(origin, forward, up):
    y, z = vec(forward, 3), vec(up, 3)
    if min(y.length, z.length) < 1e-8 or abs(y.normalized().dot(z.normalized())) > 1e-4:
        raise ValueError("Front and up must be perpendicular, nonzero directions.")
    y.normalize()
    z.normalize()
    m = Matrix((y.cross(z), y, z)).transposed().to_4x4()
    m.translation = vec(origin, 3)
    return m


def grip(plan, dest):
    sc = bpy.context.scene
    if "frame" in plan:
        sc.frame_set(plan["frame"])
    frame = sc.frame_current
    socket = find(sc.objects, plan["handanker"])
    named = [resolve(sc.objects, name) for name in plan["objekte"]]
    if not socket or not named or len(set(named)) != len(named) or socket.name in named:
        raise ValueError("Give each prop part a unique name and specify a separate hand anchor.")
    basis = frame_matrix(plan["ursprung"], plan["vorne"], plan["oben"])
    mount = bpy.data.objects.new(plan["name"], None)
    sc.collection.objects.link(mount)
    mount.parent = socket
    mount.matrix_parent_inverse = Matrix.Identity(4)
    mount.matrix_basis = frame_matrix(
        plan.get("versatz", [0, 0, 0]), plan.get("ankervorne", [0, 1, 0]), plan.get("ankeroben", [0, 0, 1])
    )
    graph = bpy.context.evaluated_depsgraph_get()
    copies = []
    for name in named:
        source = sc.objects.get(name)
        if source is None or source.type != "MESH":
            raise ValueError("Missing prop mesh: " + name)
        evaluated = source.evaluated_get(graph)
        data = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=graph)
        m = basis.inverted() @ evaluated.matrix_world
        data.transform(m)
        if m.to_3x3().determinant() < 0:
            data.flip_normals()
        copy = bpy.data.objects.new(name + " · mounted", data)
        sc.collection.objects.link(copy)
        copy.parent = mount
        copies.append(copy.name)
    for name in named:
        sc.objects[name].hide_render = True
        sc.objects[name].hide_set(True)
    bpy.context.view_layer.update()
    if (
        any(abs(s - 1) > 1e-5 for s in socket.matrix_world.to_scale())
        or socket.matrix_world.to_3x3().determinant() <= 0
    ):
        raise ValueError("The hand anchor requires an undistorted right-handed coordinate system.")
    bpy.ops.file.make_paths_absolute()
    bpy.ops.wm.save_as_mainfile(filepath=str(dest / "modell.blend"), relative_remap=False)
    return dict(
        bestanden=True,
        frame=frame,
        anker=socket.name,
        griff=mount.name,
        kopien=copies,
        ursprungsbasis=[list(row) for row in basis],
        griff_matrix=[list(row) for row in mount.matrix_world],
    )


def folds(plan, dest):
    scene = bpy.context.scene
    ob = find(scene.objects, plan["objekt"])
    if ob is None or ob.type != "MESH":
        raise ValueError("Specify an existing garment mesh.")
    wavelength = float(plan["wellenlaenge_m"])
    amplitude = float(plan["amplitude_m"])
    phase = math.radians(float(plan.get("phase_grad", 0)))
    if not all(math.isfinite(x) for x in (wavelength, amplitude, phase)) or min(wavelength, amplitude) <= 0:
        raise ValueError("Wavelength and amplitude must be finite and positive.")
    advance, offset = vec(plan["verlauf"], 3), vec(plan["hub"], 3)
    if (
        min(advance.length, offset.length) < 1e-8
        or abs(advance.normalized().dot(offset.normalized())) > 1e-4
    ):
        raise ValueError("Fold direction and displacement must be perpendicular.")
    advance.normalize()
    offset.normalize()
    name = plan.get("name", "Modeled folds")
    if ob.data.shape_keys and (
        not ob.data.shape_keys.use_relative or name in ob.data.shape_keys.key_blocks
    ):
        raise ValueError("Use relative shape keys and a new key name.")
    ob.data = ob.data.copy()
    group = ob.vertex_groups.get(plan["gruppe"]) if "gruppe" in plan else None
    if "gruppe" in plan and group is None:
        raise ValueError("Missing vertex weight group: " + plan["gruppe"])
    if not ob.data.shape_keys:
        ob.shape_key_add(name="Basis", from_mix=False)
    basis = ob.data.shape_keys.reference_key
    key = ob.shape_key_add(name=name, from_mix=False)
    units = scene.unit_settings.scale_length if scene.unit_settings.system != "NONE" else 1
    inv = ob.matrix_world.to_3x3().inverted()
    origin = vec(plan.get("ursprung", [0, 0, 0]), 3)
    values = []
    fixed = 0
    for vertex, source, target in zip(ob.data.vertices, basis.data, key.data):
        weight = (
            1 if group is None else next((g.weight for g in vertex.groups if g.group == group.index), 0)
        )
        world = ob.matrix_world @ source.co
        distance = (world - origin).dot(advance) * units
        shift = amplitude * weight * math.sin(math.tau * distance / wavelength + phase)
        target.co = source.co + inv @ (offset * (shift / units))
        if weight > 0:
            values.append(shift)
        else:
            fixed += 1
    if not values or max(values) - min(values) < amplitude * 0.1:
        raise ValueError(
            f"The weighted vertices cannot resolve the fold pattern ({len(values)} weighted, {fixed} fixed)."
        )
    key.value = 1
    model = finish_model(ob, frames=plan.get("pruefframes"), front=plan.get("vorderseite"),
                         size=plan.get("atlasgroesse", 512), pixels_per_meter=plan.get("texeldichte"))
    bpy.ops.file.make_paths_absolute()
    bpy.ops.wm.save_as_mainfile(filepath=str(dest / "modell.blend"), relative_remap=False)
    return dict(
        bestanden=True,
        objekt=ob.name,
        formschluessel=key.name,
        **model,
        gewichtete_punkte=len(values),
        fixierte_punkte=fixed,
        hub_min_m=min(values),
        hub_max_m=max(values),
    )


def snapshot(obj, material_cache):
    ob = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = ob.to_mesh()
    try:
        mesh.calc_loop_triangles()
        tris = mesh.loop_triangles
        if not tris:
            raise ValueError("Empty mesh: " + obj.name)
        # Triangle corners carry UV seams and per-face materials independently of vertex splitting.
        pts = [ob.matrix_world @ v.co for v in mesh.vertices]
        normal_transform = ob.matrix_world.to_3x3().inverted().transposed()
        shading = [(normal_transform @ c.vector).normalized() for c in mesh.corner_normals]
        mats = mesh.materials
        materials = {}
        corners = {}
        for tri in tris:
            slot = tri.material_index
            material = mats[slot].name if slot < len(mats) and mats[slot] else ""
            if material and material not in materials:
                if material not in material_cache:
                    material_cache[material] = material_state(mats[slot])
                materials[material] = material_cache[material]
            group = corners.setdefault(material, [])
            a, b, c = (pts[i] for i in tri.vertices)
            winding = (b - a).cross(c - a).normalized()
            for j, (vi, li) in enumerate(zip(tri.vertices, tri.loops)):
                group.append((pts[vi], tuple(tuple(uv.data[li].uv) for uv in mesh.uv_layers),
                              winding, shading[li], pts[tri.vertices[(j + 1) % 3]],
                              pts[tri.vertices[(j + 2) % 3]]))
        return dict(
            corners=corners,
            triangles=len(tris),
            origin=ob.matrix_world.translation.copy(),
            uv=len(mesh.uv_layers),
            materialien=materials,
        )
    finally:
        ob.to_mesh_clear()


def material_state(mat):
    nodes = mat.node_tree.nodes if mat.node_tree else []
    output = next((n for n in nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    if not output or not output.inputs["Surface"].is_linked:
        return dict(vergleichbar=False)
    shader = output.inputs["Surface"].links[0].from_node
    if shader.type != "BSDF_PRINCIPLED":
        return dict(vergleichbar=False)
    state = {"vergleichbar": True}
    for channel in (
        "Base Color",
        "Metallic",
        "Roughness",
        "Normal",
        "Emission Color",
        "Emission Strength",
        "Alpha",
    ):
        socket = shader.inputs[channel]
        if not socket.is_linked:
            value = socket.default_value
            state[channel] = (
                [round(float(x), 5) for x in value]
                if hasattr(value, "__iter__")
                else round(float(value), 5)
            )
            continue
        link = socket.links[0]
        node = link.from_node
        component = "A" if link.from_socket.name == "Alpha" else "RGB"
        if node.type == "NORMAL_MAP" and node.inputs["Color"].is_linked:
            state["Normal Strength"] = round(node.inputs["Strength"].default_value, 5)
            node = node.inputs["Color"].links[0].from_node
        if node.type in ("SEPARATE_COLOR", "SEPRGB") and node.inputs[0].is_linked:
            component = link.from_socket.name[0].upper()
            node = node.inputs[0].links[0].from_node
        if node.type != "TEX_IMAGE" or not node.image or not all(node.image.size):
            state["vergleichbar"] = False
            continue
        coord = node.inputs["Vector"]
        if coord.is_linked and coord.links[0].from_node.type not in ("UVMAP", "TEX_COORD"):
            state["vergleichbar"] = False
        if (
            coord.is_linked
            and coord.links[0].from_node.type == "TEX_COORD"
            and coord.links[0].from_socket.name != "UV"
        ):
            state["vergleichbar"] = False
        im = node.image
        pixels = np.empty(len(im.pixels), dtype=np.float32)
        im.pixels.foreach_get(pixels)
        pixels = pixels.reshape(-1, im.channels)
        if component in ("R", "G", "B", "A"):
            pixels = pixels[:, {"R": 0, "G": 1, "B": 2, "A": 3}[component]]
        else:
            pixels = pixels[:, :3]
        state[channel] = dict(
            groesse=list(im.size),
            inhalt=hashlib.sha256(
                np.rint(np.clip(pixels, 0, 1) * 255).astype(np.uint8).tobytes()
            ).hexdigest(),
        )
    # glTF tools can omit a black emitter regardless of the configured strength.
    if state.get("Emission Color") == [0.0, 0.0, 0.0, 1.0] or state.get("Emission Strength") == 0:
        state.pop("Emission Color", None)
        state.pop("Emission Strength", None)
    return state


def corner_error(left, right, tolerance):
    worst = 0.0
    failures = 0
    worst_angle = 0.0
    for key, rows in left.items():
        matches = right.get(key, [])
        if not matches:
            return None, len(rows), None
        tree = kdtree.KDTree(len(matches))
        for i, row in enumerate(matches):
            tree.insert(row[0], i)
        tree.balance()
        for point, uvs, winding, shading, next_point, prev_point in rows:
            closest = tree.find(point)[2]
            worst = max(worst, closest)
            # Compare the corner of the same oriented triangle. Adjacent smooth
            # and sharp faces can share a position, UV and geometric face normal.
            angles = []
            for _, idx, _ in tree.find_range(point, tolerance):
                _, other_uvs, other_winding, other_normal, next_other, prev_other = matches[idx]
                if ((next_point - next_other).length <= tolerance and
                        (prev_point - prev_other).length <= tolerance and
                        winding.dot(other_winding) >= math.cos(math.radians(1)) and
                        len(uvs) == len(other_uvs) and
                        all(math.dist(a, b) <= 1e-5 for a, b in zip(uvs, other_uvs))):
                    angles.append(math.degrees(shading.angle(other_normal, math.pi)))
            if angles:
                worst_angle = max(worst_angle, min(angles))
            if not angles or min(angles) > 1:
                failures += 1
    return worst, failures, worst_angle


def region_hit(graph, observer, target, direction, name, tolerance):
    nearest = None
    best_distance = (target - observer).length + tolerance
    target_exists = False
    for instance in graph.object_instances:
        obj = instance.object
        if obj.type != "MESH":
            continue
        matrix = instance.matrix_world
        inverse = matrix.inverted()
        start = inverse @ observer
        local_ray = inverse.to_3x3() @ direction
        scale = local_ray.length
        local_ray.normalize()
        target_face = -1
        if obj.name == name:
            band_start = inverse @ target - local_ray * (scale * tolerance)
            found, _, _, index = obj.ray_cast(band_start, local_ray, distance=2 * scale * tolerance)
            if found:
                target_exists = True
                target_face = index
        found, point, _, index = obj.ray_cast(start, local_ray, distance=best_distance * scale)
        if not found:
            continue
        mesh = obj.data

        def contributes(face):
            if face.index == target_face or face.normal.dot(local_ray) < 0:
                return True
            material = mesh.materials[face.material_index] if face.material_index < len(mesh.materials) else None
            return material is not None and not material.use_backface_culling

        if not contributes(mesh.polygons[index]):
            # The nearest face is culled. Cast from the same origin against
            # eligible faces so even adjacent sheets at large translations survive.
            faces = [f for f in mesh.polygons if contributes(f)]
            if not faces:
                continue
            tree = BVHTree.FromPolygons([v.co for v in mesh.vertices], [f.vertices[:] for f in faces])
            point, _, slot, _ = tree.ray_cast(start, local_ray, best_distance * scale)
            if point is None:
                continue
            index = faces[slot].index
        world_point = matrix @ point
        distance = (world_point - observer).dot(direction)
        if distance <= best_distance:
            # The inverse transpose preserves glTF's local front side for mirrored nodes.
            normal = (inverse.to_3x3().transposed() @ mesh.polygons[index].normal).normalized()
            nearest = obj.name, world_point, normal.dot(-direction)
            best_distance = distance
    return nearest, target_exists


def check_region_views(views, names, tolerance):
    if not isinstance(views, list) or not views:
        raise ValueError("Supply at least one region view.")
    graph = bpy.context.evaluated_depsgraph_get()
    findings = []
    for view in views:
        region, name = view["region"], view["object"]
        if not isinstance(region, str) or not region.strip() or name not in names:
            raise ValueError("Each view needs a region label and a selected object.")
        observer, target = (Vector(view[key]) for key in ("observer", "target"))
        if any(len(v) != 3 or not all(map(math.isfinite, v)) for v in (observer, target)):
            raise ValueError("Observer and target must have three finite world coordinates.")
        ray = target - observer
        if ray.length <= tolerance:
            raise ValueError("Observer and target must be farther apart than tolerance.")
        direction = ray.normalized()
        hit, target_exists = region_hit(graph, observer, target, direction, name, tolerance)
        row = dict(region=region, object=name, observer=list(observer), target=list(target),
                   direction=list(direction), finding="missed")
        if hit:
            hit_name, point, cosine = hit
            row.update(hit_object=hit_name, hit_point=list(point))
            if hit_name == name and (point - target).length <= tolerance:
                row.update(facing_cosine=cosine, finding="front" if cosine > 1e-6 else "back")
            elif target_exists:
                row["finding"] = "occluded"
        findings.append(row)
    return findings


def check_glb(plan, dest):
    names = plan["objekte"]
    tol = plan["toleranz"]
    if not math.isfinite(tol) or tol <= 0 or len(set(names)) != len(names):
        raise ValueError("Specify a positive tolerance and unique object names.")
    cache = {}
    before = {name: snapshot(bpy.context.scene.objects[name], cache) for name in names}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result = bpy.ops.import_scene.gltf(filepath=plan["glb"])
    if "FINISHED" not in result:
        raise ValueError("glTF reimport failed.")
    bpy.context.view_layer.update()
    actual = {o.name for o in bpy.context.scene.objects if o.type == "MESH"}
    missing = sorted(set(names) - actual)
    extra = sorted(actual - set(names))
    findings = []
    cache = {}
    for name in sorted(set(names) & actual):
        a, b = before[name], snapshot(bpy.context.scene.objects[name], cache)
        dist1, differences1, angle1 = corner_error(a["corners"], b["corners"], tol)
        dist2, differences2, angle2 = corner_error(b["corners"], a["corners"], tol)
        origin = (a["origin"] - b["origin"]).length
        counts = lambda item: {k: len(v) // 3 for k, v in item["corners"].items()}
        known_materials = counts(a) == counts(b)
        different = {
            k: sorted(
                f
                for f in set(original) | set(b["materialien"].get(k, {}))
                if original.get(f) != b["materialien"].get(k, {}).get(f)
            )
            for k, original in a["materialien"].items()
        }
        unknown = [
            k
            for k, v in a["materialien"].items()
            if not v["vergleichbar"] or not b["materialien"].get(k, {}).get("vergleichbar")
        ]
        passed = (
            known_materials
            and not any(different.values())
            and not unknown
            and a["triangles"] == b["triangles"]
            and a["uv"] == b["uv"]
            and origin <= tol
            and all(d is not None and d <= tol for d in (dist1, dist2))
            and differences1 + differences2 == 0
        )
        findings.append(
            dict(
                objekt=name,
                bestanden=passed,
                dreiecke=[a["triangles"], b["triangles"]],
                uv_lagen=[a["uv"], b["uv"]],
                materialdreiecke=[counts(a), counts(b)],
                pbr_abweichungen=different,
                material_ungeklaert=unknown,
                max_punktabstand=[dist1, dist2],
                max_ecknormalen_winkel_grad=[angle1, angle2],
                ecken_mit_abweichung=differences1 + differences2,
                ursprungsabstand=origin,
            )
        )
    result = dict(
        bestanden=not (missing or extra) and all(r["bestanden"] for r in findings),
        fehlend=missing,
        zusaetzlich=extra,
        pruefung=findings,
    )
    if "region_views" in plan:
        result["region_views"] = check_region_views(plan["region_views"], names, tol)
        result["bestanden"] &= all(row["finding"] == "front" for row in result["region_views"])
    return result


cmd, directory = sys.argv[sys.argv.index("--") + 1 :]
dest = Path(directory)
record = json.loads((dest / "brief.json").read_text("utf8"))
plan = plan_fields(plan_fields(record, "build_record"), cmd)
report = {"querschnitte": build, "profilkante": profile_ledge, "profilpfad": build_sweep, "baugruppe": revise_assembly,
          "railing": build_railing, "modular-joins": assemble_modules, "griff": grip, "falten": folds, "drape": drape, "frisur": hairstyle,
          "body-poses": body_poses, "print-export": export_print, "rueckimport": check_glb}[cmd](plan, dest)
(dest / "findings.json").write_text(
    json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf8"
)
