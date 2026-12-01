"""Blender background operations for modellbau.py."""

import hashlib
import json
import math
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, kdtree
import numpy as np


def vec(value, size):
    if len(value) != size or not all(math.isfinite(v) for v in value):
        raise ValueError(f"Erwartet {size} endliche Koordinaten.")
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
        raise ValueError("Jeder Körper braucht mindestens zwei Querschnitte.")
    levels = []
    for ring in rings:
        z = float(ring["z"])
        scale = vec(ring.get("faktor", [1, 1]), 2)
        shift = vec(ring.get("versatz", [0, 0]), 2)
        if not math.isfinite(z) or (levels and z <= levels[-1]) or min(scale) <= 0:
            raise ValueError("Ringhöhen müssen steigen, Querschnittsfaktoren müssen positiv sein.")
        levels.append(z)
        section = [vec(p, 2) * scale + shift for p in ring.get("xy", piece.get("kontur", []))]
        if not pts:
            n = len(section)
        if len(section) != n or n < 3:
            raise ValueError("Alle Querschnitte brauchen gleich viele, mindestens drei Eckpunkte.")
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
            raise ValueError("Ringe als streng konvexe Kontur gegen den Uhrzeigersinn angeben.")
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


def valid_body(stats):
    return (
        stats["inseln"] == 1
        and stats["volumen"] > 0
        and stats["offene_oder_inkonsistente_kanten"] == 0
        and stats["nullflaechen"] == 0
    )


def build(plan, dest):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    pieces = plan["teile"]
    if not pieces or len({p["name"] for p in pieces}) != len(pieces):
        raise ValueError("Benannte, eindeutige Teilkörper angeben.")
    operations = []
    checkpoints = []
    extent = []
    base = None
    for piece in pieces:
        op = piece.get("operation", "vereinigen")
        if op not in ("vereinigen", "abziehen") or (base is None and op != "vereinigen"):
            raise ValueError("Zuerst Grundkörper, danach vereinigen oder abziehen.")
        obj = loft(piece)
        piece_stats = geometry(obj)
        if not valid_body(piece_stats):
            raise ValueError("Ungültiger Ausgangskörper: " + piece["name"])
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
            bpy.context.view_layer.update()
            stats = geometry(base)
            volume_change = (stats["volumen"] - prev) * (1 if op == "vereinigen" else -1)
            if not valid_body(stats) or volume_change <= max(1e-15, abs(prev) * 1e-9):
                raise ValueError(
                    f"{piece['name']}: Verbindung oder Ausschnitt ohne gültige Volumenänderung."
                )
        operations.append(dict(teil=piece["name"], operation=op, **stats))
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
    bpy.ops.object.select_all(action="DESELECT")
    base.select_set(True)
    bpy.context.view_layer.objects.active = base
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(island_margin=0.03)
    bpy.ops.object.mode_set(mode="OBJECT")
    width = float(plan.get("fase", 0))
    if not math.isfinite(width) or width < 0:
        raise ValueError("Fasenbreite muss endlich und nichtnegativ sein.")
    if width:
        mod = base.modifiers.new("Kantenradius", "BEVEL")
        mod.width = width
        mod.segments = 3
        mod.harden_normals = True
        for face in base.data.polygons:
            face.use_smooth = True
        base.modifiers.new("Gewichtete Flächennormalen", "WEIGHTED_NORMAL")
    mat = bpy.data.materials.new(plan.get("material", "Gehäusematerial"))
    mat.use_nodes = True
    mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (0.14, 0.24, 0.32, 1)
    base.data.materials.clear()
    base.data.materials.append(mat)
    for face in base.data.polygons:
        face.material_index = 0
    bpy.context.view_layer.update()
    result = geometry(base)
    if not valid_body(result):
        raise ValueError(f"Ausgewertete Endgeometrie ist kein geschlossener Körper: {result}")
    bpy.ops.wm.save_as_mainfile(filepath=str(dest / "modell.blend"))
    report = dict(bestanden=True, schritte=operations, ergebnis=result)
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
        raise ValueError("Vorne und Oben müssen zwei senkrechte, von null verschiedene Richtungen sein.")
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
    socket = sc.objects.get(plan["handanker"])
    named = plan["objekte"]
    if not socket or not named or len(set(named)) != len(named) or socket.name in named:
        raise ValueError("Eindeutige Requisitenteilnamen und einen separaten Handanker angeben.")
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
            raise ValueError("Requisitenmesh fehlt: " + name)
        evaluated = source.evaluated_get(graph)
        data = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=graph)
        m = basis.inverted() @ evaluated.matrix_world
        data.transform(m)
        if m.to_3x3().determinant() < 0:
            data.flip_normals()
        copy = bpy.data.objects.new(name + " · montiert", data)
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
        raise ValueError("Handanker braucht ein unverzerrtes rechtshändiges Koordinatensystem.")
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
    ob = scene.objects.get(plan["objekt"])
    if ob is None or ob.type != "MESH":
        raise ValueError("Ein vorhandenes Kleidungsmesh angeben.")
    wavelength = float(plan["wellenlaenge_m"])
    amplitude = float(plan["amplitude_m"])
    phase = math.radians(float(plan.get("phase_grad", 0)))
    if not all(math.isfinite(x) for x in (wavelength, amplitude, phase)) or min(wavelength, amplitude) <= 0:
        raise ValueError("Wellenlänge und Amplitude müssen endlich und positiv sein.")
    advance, offset = vec(plan["verlauf"], 3), vec(plan["hub"], 3)
    if (
        min(advance.length, offset.length) < 1e-8
        or abs(advance.normalized().dot(offset.normalized())) > 1e-4
    ):
        raise ValueError("Verlauf und Hub müssen senkrechte Richtungen sein.")
    advance.normalize()
    offset.normalize()
    name = plan.get("name", "Modellierte Falten")
    if ob.data.shape_keys and (
        not ob.data.shape_keys.use_relative or name in ob.data.shape_keys.key_blocks
    ):
        raise ValueError("Relative Formschlüssel und einen neuen Schlüsselnamen verwenden.")
    ob.data = ob.data.copy()
    group = ob.vertex_groups.get(plan["gruppe"]) if "gruppe" in plan else None
    if "gruppe" in plan and group is None:
        raise ValueError("Gewichtsgruppe fehlt: " + plan["gruppe"])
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
            f"Die gewichteten Netzpunkte lösen den Faltenverlauf nicht auf ({len(values)} gewichtet, {fixed} fixiert)."
        )
    key.value = 1
    bpy.ops.file.make_paths_absolute()
    bpy.ops.wm.save_as_mainfile(filepath=str(dest / "modell.blend"), relative_remap=False)
    return dict(
        bestanden=True,
        objekt=ob.name,
        formschluessel=key.name,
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
            raise ValueError("Leeres Mesh: " + obj.name)
        # Triangle corners carry UV seams and per-face materials independently of vertex splitting.
        pts = [ob.matrix_world @ v.co for v in mesh.vertices]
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
            normal = (b - a).cross(c - a).normalized()
            for vi, li in zip(tri.vertices, tri.loops):
                group.append((pts[vi], tuple(tuple(uv.data[li].uv) for uv in mesh.uv_layers), normal))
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
    uv_failures = 0
    for key, rows in left.items():
        matches = right.get(key, [])
        if not matches:
            return None, len(rows)
        tree = kdtree.KDTree(len(matches))
        for i, (point, _, _) in enumerate(matches):
            tree.insert(point, i)
        tree.balance()
        for point, uvs, normal in rows:
            closest = tree.find(point)[2]
            worst = max(worst, closest)
            # Several UV islands can legitimately share the same geometric corner.
            near = tree.find_range(point, max(tolerance, 1e-7))
            if not any(
                normal.dot(matches[idx][2]) >= 0.99985
                and len(uvs) == len(matches[idx][1])
                and all(math.dist(a, b) <= 1e-5 for a, b in zip(uvs, matches[idx][1]))
                for _, idx, _ in near
            ):
                uv_failures += 1
    return worst, uv_failures


def check_glb(plan, dest):
    names = plan["objekte"]
    tol = plan["toleranz"]
    if not math.isfinite(tol) or tol <= 0 or len(set(names)) != len(names):
        raise ValueError("Positive Toleranz und eindeutige Objektnamen angeben.")
    cache = {}
    before = {name: snapshot(bpy.context.scene.objects[name], cache) for name in names}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result = bpy.ops.import_scene.gltf(filepath=plan["glb"])
    if "FINISHED" not in result:
        raise ValueError("glTF-Rückimport fehlgeschlagen.")
    bpy.context.view_layer.update()
    actual = {o.name for o in bpy.context.scene.objects if o.type == "MESH"}
    missing = sorted(set(names) - actual)
    extra = sorted(actual - set(names))
    findings = []
    cache = {}
    for name in sorted(set(names) & actual):
        a, b = before[name], snapshot(bpy.context.scene.objects[name], cache)
        dist1, uv1 = corner_error(a["corners"], b["corners"], tol)
        dist2, uv2 = corner_error(b["corners"], a["corners"], tol)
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
            and uv1 + uv2 == 0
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
                ecken_mit_abweichung=uv1 + uv2,
                ursprungsabstand=origin,
            )
        )
    return dict(
        bestanden=not (missing or extra) and all(r["bestanden"] for r in findings),
        fehlend=missing,
        zusaetzlich=extra,
        pruefung=findings,
    )


cmd, directory = sys.argv[sys.argv.index("--") + 1 :]
dest = Path(directory)
plan = json.loads((dest / "auftrag.json").read_text("utf8"))
report = {"querschnitte": build, "griff": grip, "falten": folds, "rueckimport": check_glb}[cmd](plan, dest)
(dest / "befund.json").write_text(
    json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf8"
)
