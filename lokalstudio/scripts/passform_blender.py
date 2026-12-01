"""Blender-Hintergrundteil für bildgestützte Formanpassung und Kleidungsübertragung."""

from collections import Counter
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mesh_abstand import fabric_clearance, signed_contact


def read(path):
    return json.loads(path.read_text("utf-8-sig"))


def coords(obj):
    values = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
    obj.data.vertices.foreach_get("co", values)
    matrix = np.array(obj.matrix_world)
    return values.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]


def write_coords(obj, world):
    matrix = np.array(obj.matrix_world.inverted())
    local = world @ matrix[:3, :3].T + matrix[:3, 3]
    obj.data.vertices.foreach_set("co", np.ascontiguousarray(local.ravel(), dtype=np.float32))
    obj.data.update()


def snapshot(obj, name):
    """Ausgewertete Pose mit UVs, Materialien und angewendeten Modifikatoren kopieren."""
    if obj.type != "MESH":
        raise ValueError("Mesh erforderlich: " + obj.name)
    graph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(graph)
    mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=graph)
    frozen = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(frozen)
    frozen.matrix_world = evaluated.matrix_world.copy()
    return frozen


def camera(record):
    if "orthografisch_px" in record:
        affine = np.asarray(record["orthografisch_px"], float)
        if (
            affine.shape != (2, 4)
            or not np.isfinite(affine).all()
            or np.linalg.matrix_rank(affine[:, :3]) != 2
        ):
            raise ValueError("Zwei unabhängige orthografische Projektionszeilen erforderlich.")
        return np.vstack([affine, [0, 0, 0, 1]])
    width, height = record["bildgroesse"]
    f = record["brennweite_px"]
    if min(width, height, f) <= 0:
        raise ValueError("Ungültige Fotokamera.")
    intrinsics = np.array([[f, 0, -(width - 1) / 2, 0], [0, -f, -(height - 1) / 2, 0], [0, 0, -1, 0]])
    return intrinsics @ np.linalg.inv(np.asarray(record["matrix_world"], float))


def project(cam, point):
    xyw = cam @ np.append(point, 1)
    if xyw[2] <= 0:
        raise ValueError("Landmarke liegt hinter der Kamera.")
    return xyw[:2] / xyw[2]


def target(cams, pixels, min_angle):
    if not 0 < min_angle <= 90:
        raise ValueError("Mindestwinkel muss zwischen 0 (exklusiv) und 90 Grad liegen.")
    if len(pixels) < 2:
        raise ValueError("Fotolandmarke benötigt mindestens zwei registrierte Ansichten.")
    normals = []
    equations = []
    angles = []
    for name, pixel in pixels.items():
        mat = cams[name]
        uv = np.asarray(pixel, float)
        if uv.shape != (2,) or not np.isfinite(uv).all():
            raise ValueError("Jeder Fotopunkt braucht zwei endliche Pixelkoordinaten.")
        eq = mat[:2, :] - uv[:, None] * mat[2, :]
        eq /= np.linalg.norm(eq[:, :3], axis=1)[:, None]
        equations.extend(eq)
        ray = np.cross(eq[0, :3], eq[1, :3])
        ray /= np.linalg.norm(ray)
        for prev in normals:
            angles.append(np.degrees(np.arccos(np.clip(abs(np.dot(ray, prev)), 0, 1))))
        normals.append(ray)
    if max(angles) < min_angle:
        raise ValueError("Fotostrahlen liegen zu nahe beieinander für eine Tiefenbestimmung.")
    linear = np.array(equations)
    estimate = np.linalg.lstsq(linear[:, :3], -linear[:, 3], rcond=None)[0]
    # Minimise residuals in pixels across cropped photos of different focal lengths.
    for _ in range(12):
        residual = np.concatenate([project(cams[k], estimate) - value for k, value in pixels.items()])
        dx = []
        for k in pixels:
            mat = cams[k]
            depth = mat[2] @ np.append(estimate, 1)
            dx.append((mat[:2, :3] - project(mat, estimate)[:, None] * mat[2, :3]) / depth)
        step = np.linalg.lstsq(np.vstack(dx), residual, rcond=None)[0]
        estimate -= step
        if np.linalg.norm(step) < 1e-8:
            break
    return estimate, max(angles)


def kernel(vertices, anchors, radius):
    distance = np.linalg.norm(vertices[:, None] - anchors[None, :], axis=2) / radius
    return np.maximum(1 - distance, 0) ** 4 * (4 * distance + 1)


def warp(vertices, anchors, targets, radius):
    if not radius > 0 or not np.isfinite(radius):
        raise ValueError("Positiven endlichen Einflussradius in Szeneneinheiten wählen.")
    K = kernel(anchors, anchors, radius)
    if np.linalg.cond(K) > 1e10:
        raise ValueError("Doppelte oder schlecht getrennte Passpunkte.")
    weights = np.linalg.solve(K, targets - anchors)
    out = vertices.copy()
    for i in range(0, len(vertices), 2048):
        out[i : i + 2048] += kernel(vertices[i : i + 2048], anchors, radius) @ weights
    return out


def vertex(points, row):
    if "vertex" in row:
        idx = row["vertex"]
        if type(idx) is not int or not 0 <= idx < len(points):
            raise ValueError("Ungültiger Vertexindex.")
        return idx
    position = np.asarray(row["xyz_suche"], float)
    distances = np.linalg.norm(points - position, axis=1)
    idx = int(np.argmin(distances))
    if distances[idx] > row["suchtoleranz"]:
        raise ValueError("Kein Meshpunkt innerhalb der vorgegebenen Orts-Toleranz.")
    return idx


def pick_photo_vertex(obj, points, cam, pixel, limit, tree):
    """Pick on the front surface of the named evaluated mesh, then bound the vertex snap in pixels."""
    pixel = np.asarray(pixel, float)
    if pixel.shape != (2,) or not np.isfinite(pixel).all() or not np.isfinite(limit) or limit < 0:
        raise ValueError("Bildanker braucht gültige Pixelkoordinaten und eine endliche Pixeltoleranz.")
    if np.all(cam[2, :3] == 0):
        axes = cam[:2, :3]
        origin = np.linalg.lstsq(axes, pixel - cam[:2, 3], rcond=None)[0]
        direction = np.cross(axes[0], axes[1])
        direction /= np.linalg.norm(direction)
        origin += direction * (np.min((points - origin) @ direction) - 1)
    else:
        origin = np.linalg.solve(cam[:, :3], -cam[:, 3])
        direction = np.linalg.solve(cam[:, :3], [*pixel, 1])
        direction /= np.linalg.norm(direction)
    hit, _, face, _ = tree.ray_cast(Vector(origin), Vector(direction))
    if hit is None:
        raise ValueError("Bildanker trifft die Oberfläche des gewählten Meshes nicht: " + obj.name)
    options = [
        (int(i), np.linalg.norm(project(cam, points[i]) - pixel))
        for i in obj.data.loop_triangles[face].vertices
    ]
    idx, distance = min(options, key=lambda pair: pair[1])
    if distance > limit:
        raise ValueError(
            f"Bildanker liegt {distance:.2f} px vom nächsten Vertex der getroffenen Fläche entfernt."
        )
    return idx, dict(pixel=pixel.tolist(), oberflaeche_xyz=list(hit), vertexabstand_px=float(distance))


def fit_figure(plan, base):
    scene = bpy.context.scene
    records = {name: read((base / file).resolve(strict=True)) for name, file in plan["kameras"].items()}
    cams = {name: camera(data) for name, data in records.items()}
    photo_marks = {
        name: {p["name"]: p["px"] for p in data.get("points", [])} for name, data in records.items()
    }
    duplicates, geometry = {}, {}
    for name in plan["objekte"]:
        if name in duplicates:
            raise ValueError("Doppelte Objektauswahl.")
        obj = scene.objects[name]
        duplicates[name] = snapshot(obj, obj.name + " · Passform")
        geometry[name] = coords(duplicates[name])
    rows = []
    trees = {}
    for item in plan["marken"]:
        row = dict(item)
        row["pixel"] = {
            k: photo_marks[k][v] if isinstance(v, str) else v for k, v in item.get("pixel", {}).items()
        }
        name = row["objekt"]
        if "bildanker" in row:
            if "vertex" in row or "xyz_suche" in row:
                raise ValueError("Nur eine Methode zur Auswahl des Meshpunkts angeben.")
            anchor = row["bildanker"]
            view = anchor["kamera"]
            px = anchor["px"]
            if isinstance(px, str):
                px = photo_marks[view][px]
            if name not in trees:
                trees[name] = surface(duplicates[name], geometry[name])
            idx, evidence = pick_photo_vertex(
                duplicates[name], geometry[name], cams[view], px, anchor["max_abstand_px"], trees[name]
            )
            row["auswahl"] = dict(kamera=view, **evidence)
        else:
            idx = vertex(geometry[name], row)
        point = geometry[name][idx]
        mode = row.get("rolle", "fit")
        if mode not in ("fit", "fest", "kontrolle"):
            raise ValueError("Unbekannte Landmarkenrolle: " + mode)
        dest, angle = point, None
        if mode == "fit":
            dest, angle = target(cams, row["pixel"], plan.get("min_winkel_grad", 5))
        elif mode == "kontrolle":
            if not row["pixel"]:
                raise ValueError("Kontrollmarke ohne Fotobeobachtung.")
            dest = None
        rows.append((row, mode, idx, point, dest, angle))
    control = [(x, y) for _, mode, _, x, y, _ in rows if mode != "kontrolle"]
    if not any(mode == "fit" for _, mode, *_ in rows):
        raise ValueError("Mindestens eine Fit-Landmarke erforderlich.")
    anchors, targets = map(np.array, zip(*control))
    for row, mode, _, point, *_ in rows:
        if mode == "kontrolle" and np.any(np.linalg.norm(anchors - point, axis=1) < 1e-7):
            raise ValueError("Kontrollpunkt bereits als Fit- oder Fixpunkt verwendet: " + row["name"])
    migrated = {}
    for name, obj in duplicates.items():
        write_coords(obj, warp(geometry[name], anchors, targets, plan["radius"]))
        migrated[name] = coords(obj)
        scene.objects[name].hide_render = True
        scene.objects[name].hide_set(True)
    checks = []
    for row, mode, idx, point, dest, angle in rows:
        after = migrated[row["objekt"]][idx]
        entry = dict(
            name=row["name"],
            rolle=mode,
            vertex=idx,
            verschiebung=float(np.linalg.norm(after - point)),
            winkel_grad=angle,
            vorher_xyz=point.tolist(),
            ziel_xyz=dest.tolist() if dest is not None else None,
            nachher_xyz=after.tolist(),
        )
        if "bildanker" in row:
            entry["bildanker"] = row["auswahl"]
        if mode != "fest":
            limits = {**plan.get("max_ansicht_px", {}), **row.get("max_ansicht_px", {})}
            if set(limits) - set(cams) or any(not np.isfinite(v) or v < 0 for v in limits.values()):
                raise ValueError("Ungültige Einzelansicht oder Pixelgrenze.")
            if set(row.get("max_ansicht_px", {})) - set(row["pixel"]):
                raise ValueError("Einzelgrenze ohne Beobachtung dieser Marke.")
            views = {k: {"ziel_px": list(px)} for k, px in row["pixel"].items()}
            for label, position in [("vorher", point), ("nachher", after)]:
                differences = []
                for k, px in row["pixel"].items():
                    projected = project(cams[k], position)
                    if np.asarray(px).shape != (2,) or not np.isfinite(px).all():
                        raise ValueError("Fotopunkte brauchen zwei endliche Pixelkoordinaten.")
                    error = float(np.linalg.norm(projected - px))
                    views[k][label + "_px"] = projected.tolist()
                    views[k][label + "_fehler_px"] = error
                    differences.append(error)
                entry[label + "_rms_px"] = float(np.sqrt(np.mean(np.square(differences))))
            entry["grenze_px"] = float(row["max_rms_px"] if "max_rms_px" in row else plan["max_rms_px"])
            if not np.isfinite(entry["grenze_px"]) or entry["grenze_px"] < 0:
                raise ValueError("Endliche nichtnegative RMS-Grenze erforderlich.")
            for k in views.keys() & limits.keys():
                views[k].update(grenze_px=limits[k], bestanden=views[k]["nachher_fehler_px"] <= limits[k])
            entry["ansichten"] = views
            entry["bestanden"] = entry["nachher_rms_px"] <= entry["grenze_px"] and all(
                obs.get("bestanden", True) for obs in views.values()
            )
        else:
            entry["bestanden"] = entry["verschiebung"] <= 1e-5
        checks.append(entry)
    return dict(
        bestanden=all(r["bestanden"] for r in checks),
        landmarken=checks,
        registrierungen={
            name: {
                k: data[k] for k in ("quelle_foto", "brennweite_an_suchgrenze", "fit", "check") if k in data
            }
            for name, data in records.items()
        },
        bearbeitete_objekte={k: v.name for k, v in duplicates.items()},
    )


def surface(obj, world, closed=False):
    obj.data.calc_loop_triangles()
    tris = [tuple(t.vertices) for t in obj.data.loop_triangles]
    if not tris:
        raise ValueError("Keine Dreiecke: " + obj.name)
    if closed:
        edges = Counter((a, b) for tri in tris for a, b in zip(tri, tri[1:] + tri[:1]))
        if any(n != 1 or edges[b, a] != 1 for (a, b), n in edges.items()):
            raise ValueError("Kollisionskörper muss geschlossen und konsistent orientiert sein.")
        vertices = world[np.asarray(tris)] - world.mean(axis=0)
        volume = np.einsum("ij,ij->i", vertices[:, 0], np.cross(vertices[:, 1], vertices[:, 2])).sum()
        if volume <= 0:
            raise ValueError("Körpernormalen zeigen nach innen.")
    return BVHTree.FromPolygons(world.tolist(), tris, all_triangles=True)


def source_garment(config, base):
    name = config["objekt"]
    if "datei" not in config:
        return bpy.context.scene.objects[name]
    path = (base / config["datei"]).resolve(strict=True)
    with bpy.data.libraries.load(str(path), link=False) as (src, dst):
        if name not in src.objects:
            raise ValueError("Kleidungsobjekt fehlt: " + name)
        dst.objects = [name]
    obj = dst.objects[0]
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    return obj


def fit_clothing(plan, base):
    sc = bpy.context.scene
    body = snapshot(sc.objects[plan["koerper"]], "Passform-Kollisionskörper")
    source = source_garment(plan["kleidung"], base)
    fabric = snapshot(source, source.name + " · angepasst")
    source.hide_render = True
    source.hide_set(True)
    garment = coords(fabric)
    obstacle = coords(body)
    hull = surface(body, obstacle, True)
    obstacle_vectors = [Vector(p) for p in obstacle]
    obstacle_faces = [tuple(obstacle_vectors[i] for i in tri.vertices) for tri in body.data.loop_triangles]
    bpy.data.objects.remove(body, do_unlink=True)
    anchors = []
    goals = []
    for row in plan.get("passpunkte", []):
        anchors.append(garment[vertex(garment, row["stoff"])])
        goals.append(obstacle[vertex(obstacle, row["koerper"])] + np.array(row.get("versatz", [0, 0, 0])))
    if anchors:
        # Align donor scale/pose from paired 3D landmarks before resolving local clearance.
        A, B = np.array(anchors), np.array(goals)
        if min(np.linalg.matrix_rank(A - A.mean(0)), np.linalg.matrix_rank(B - B.mean(0))) < 2:
            raise ValueError("Mindestens drei nicht kollineare Kleidungs-Passpunkte angeben.")
        U, S, Vt = np.linalg.svd((A - A.mean(0)).T @ (B - B.mean(0)))
        sign = -1 if np.linalg.det(U @ Vt) < 0 else 1
        U[:, -1] *= sign
        rotation = U @ Vt
        scale = (S[0] + S[1] + sign * S[2]) / np.square(A - A.mean(0)).sum()
        aligned = (garment - A.mean(0)) @ rotation * scale + B.mean(0)
        aligned_A = (A - A.mean(0)) @ rotation * scale + B.mean(0)
        garment = warp(aligned, aligned_A, B, plan["radius"])
    gap = float(plan["abstand"])
    guard = float(plan.get("reserve", gap * 0.2))
    if gap <= 0 or guard < 0:
        raise ValueError("Positiven Abstand und nichtnegative Reserve wählen.")
    before = len(surface(fabric, garment).overlap(hull))
    corrected = set()
    support = float(plan.get("nachbarschaft", max(gap * 4, 1e-5)))
    if not np.isfinite([gap, guard, support]).all() or support <= 0:
        raise ValueError("Endliche Abstände und positive Nachbarschaft erforderlich.")
    triangles = [tuple(t.vertices) for t in fabric.data.loop_triangles]
    initial_clearance = (
        0.0 if before else fabric_clearance(garment, triangles, obstacle_faces, hull, gap)[0]
    )
    for _ in range(16):
        near_points = []
        normals = []
        needed = []
        for idx, p in enumerate(garment):
            near, n, dist = signed_contact(hull, Vector(p))
            near_points.append(near)
            normals.append(n)
            needed.append(max(0, gap + guard - dist))
        # Long edges may cut across a hip even if their ends clear the skin.
        colliding = {face for face, _ in surface(fabric, garment).overlap(hull)}
        for face in colliding:
            tri = list(triangles[face])
            points = garment[tri]
            probes = [points.mean(axis=0), *((points + np.roll(points, 1, axis=0)) * 0.5)]
            clearance = gap + guard
            for probe in probes:
                _, _, distance = signed_contact(hull, Vector(probe))
                clearance = max(clearance, gap + guard - distance)
            for index in tri:
                needed[index] = max(needed[index], clearance)
        if not colliding and max(needed) < 1e-7:
            _, narrow = fabric_clearance(garment, triangles, obstacle_faces, hull, gap)
            if not narrow:
                break
            # All three corners move together at the closest surface feature. Retain
            # the strongest request when adjacent triangles share a vertex.
            moves = {}
            for face, (distance, direction) in narrow.items():
                for idx in triangles[face]:
                    if idx not in moves or distance < moves[idx][0]:
                        moves[idx] = (distance, direction)
            for idx, (distance, direction) in moves.items():
                garment[idx] += (gap + guard - distance) * np.asarray(direction)
                corrected.add(idx)
            continue
        # Layered garments share outward displacement near the same skin contact.
        tree = KDTree(len(near_points))
        for i, p in enumerate(near_points):
            tree.insert(p, i)
        tree.balance()
        for i, p in enumerate(near_points):
            offset = max(
                needed[j] * max(0, 1 - (d / support) ** 2) for _, j, d in tree.find_range(p, support)
            )
            if offset > 1e-7:
                garment[i] += offset * np.asarray(normals[i])
                corrected.add(i)
    write_coords(fabric, garment)
    garment = coords(fabric)
    gaps = []
    for p in garment:
        gaps.append(signed_contact(hull, Vector(p))[2])
    fabric_tree = surface(fabric, garment)
    overlaps = len(fabric_tree.overlap(hull))
    if overlaps:
        surface_gap = 0.0
    else:
        surface_gap, _ = fabric_clearance(garment, triangles, obstacle_faces, hull, gap)
    triangles = np.asarray([tuple(t.vertices) for t in fabric.data.loop_triangles])
    tv = garment[triangles]
    areas = np.linalg.norm(np.cross(tv[:, 1] - tv[:, 0], tv[:, 2] - tv[:, 0]), axis=1) * 0.5
    flat = int(np.count_nonzero(areas <= max(1e-18, float(np.median(areas)) * 1e-8)))
    self_hits = sum(
        1
        for a, b in fabric_tree.overlap(fabric_tree)
        if a < b and not set(triangles[a]).intersection(triangles[b])
    )
    return dict(
        bestanden=bool(
            min(gaps) >= gap - 1e-7
            and surface_gap >= gap - 1e-7
            and not overlaps
            and not flat
            and not self_hits
        ),
        kleidung=fabric.name,
        koerper=plan["koerper"],
        passpunkte=len(anchors),
        korrigierte_vertices=len(corrected),
        vorher_schnittpaare=before,
        nachher_schnittpaare=overlaps,
        selbstschnitte=self_hits,
        degenerierte_dreiecke=flat,
        min_vertexabstand=min(gaps),
        soll_vertexabstand=gap,
        vorher_flaechenabstand=initial_clearance,
        min_flaechenabstand=surface_gap,
        soll_flaechenabstand=gap,
        anzahl_vertices=len(garment),
    )


def main():
    file, out = map(Path, sys.argv[-2:])
    plan = read(file)
    bpy.context.scene.frame_set(plan.get("frame", bpy.context.scene.frame_current))
    result = {"figur": fit_figure, "kleidung": fit_clothing}[plan["modus"]](plan, file.parent)
    result.update(modus=plan["modus"], frame=bpy.context.scene.frame_current)
    bpy.ops.file.make_paths_absolute()
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "passform.blend"), compress=True, relative_remap=False)
    (out / "bericht.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False), "utf8"
    )


main()
