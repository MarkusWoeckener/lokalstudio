"""Editable Catmull-Clark casing with a dimensioned shoulder, in millimeters."""

import json
import math

import bpy
import numpy as np
from mathutils import Vector


def controls_through(points):
    # A uniform cubic B-spline passes through (previous + 4*current + next)/6
    # at each knot. Fit the cage to the drawing's stations before subdivision.
    n = len(points)
    eye = np.eye(n)
    return np.linalg.solve(4 * eye + np.roll(eye, 1, 0) + np.roll(eye, -1, 0), 6 * points)


def check_convex(points):
    edges = np.roll(points, -1, axis=0) - points
    for i, (dx, dy) in enumerate(edges):
        offsets = np.roll(points, -i, axis=0)[2:] - points[i]
        if np.any(dx * offsets[:, 1] - dy * offsets[:, 0] <= 0):
            raise ValueError("Use an evenly sampled, strictly convex counterclockwise outline. "
                             "Check that the ledge and crown fit inside it.")


def profile(plan):
    points = np.asarray(plan["kontur_mm"], dtype=float)
    if points.ndim != 2 or points.shape[1] != 2 or len(points) < 8 or not np.isfinite(points).all():
        raise ValueError("Provide at least eight finite XY outline stations in millimeters.")
    check_convex(points)
    cage = controls_through(points)
    tangents = np.roll(cage, -1, axis=0) - np.roll(cage, 1, axis=0)
    normals = tangents[:, [1, 0]] * [1, -1]
    normals /= np.linalg.norm(normals, axis=1)[:, None]
    normal_cage = controls_through(normals)

    height, step, width, space, crease, tolerance = (float(plan[k]) for k in (
        "hoehe_mm", "absatzhoehe_mm", "absatzbreite_mm", "stuetzabstand_mm", "kantenfalte", "toleranz_mm"))
    rise = height - step
    if not (all(map(math.isfinite, (height, step, width, space, crease, tolerance)))
            and 0 < space < min(width / 2, step / 4, rise / 6) and 0 <= crease <= 1 and tolerance > 0):
        raise ValueError("Check heights, width, support spacing, crease [0,1] and positive tolerance.")
    # Inside offsets and Z heights. Coplanar cap rings keep the n-gon poles
    # on the flats, away from the highlight crossing the shoulder.
    rings = [
        ("Base inset", space, 0), ("Base rim", 0, 0), ("Base support", 0, space),
        ("Skirt datum", 0, step / 2), ("Lip lower support", 0, step - space),
        ("Lip edge", 0, step), ("Lip upper support", space, step),
        ("Root outer support", width - space, step), ("Root edge", width, step),
        ("Root upper support", width, step + space), ("Body datum", width, step + rise / 3),
        ("Crown spring", width, step + 2 * rise / 3),
        ("Crown shoulder", width + rise / 6, height),
        ("Crown tangent", width + rise / 2, height), ("Cap inset", width + 2 * rise / 3, height),
    ]
    check_convex(cage)
    # Guard against an inset passing through the center and expanding again.
    inner = cage - rings[-1][1] * normal_cage
    check_convex(inner)
    if np.any(np.sum(np.diff(cage, axis=0, append=cage[:1]) *
                     np.diff(inner, axis=0, append=inner[:1]), axis=1) <= 0):
        raise ValueError("The crown inset exceeds the local outline radius.")
    coords = np.vstack([np.column_stack((cage - inset * normal_cage, np.full(len(cage), z)))
                        for _, inset, z in rings]) / 1000
    return cage, [name for name, _, _ in rings], coords


def cage_faces(n, rings):
    faces = [tuple(reversed(range(n)))]
    for row in range(rings - 1):
        for i in range(n):
            a = row * n + i
            b = row * n + (i + 1) % n
            faces.append((a, b, b + n, a + n))
    faces.append(tuple(range((rings - 1) * n, rings * n)))
    return faces


def build_cage(name, coords, faces, rings, n):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(coords.tolist(), [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    for i, ring in enumerate(rings):
        obj.vertex_groups.new(name=ring).add(list(range(i*n, (i+1)*n)), 1.0, "REPLACE")
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    sub = obj.modifiers.new("Profile subdivision", "SUBSURF")
    sub.levels = sub.render_levels = 3
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            view = area.spaces.active.region_3d
            view.view_location = (coords.max(axis=0) + coords.min(axis=0)) / 2
            view.view_distance = float(np.ptp(coords, axis=0).max()) * 1.8
    return obj


def revise_cage(plan, coords, faces):
    obj = bpy.context.scene.objects.get(plan["name"])
    if obj is None or "profile_ledge_plan" not in obj:
        raise ValueError("Select a casing created with profilkante by its original name.")
    previous = json.loads(obj["profile_ledge_plan"])
    if previous["kontur_mm"] != plan["kontur_mm"]:
        raise ValueError("For a different reference outline, start a new project cage.")
    if (len(obj.data.vertices) != len(coords)
            or [tuple(p.vertices) for p in obj.data.polygons] != faces
            or obj.data.shape_keys or not np.allclose(obj.matrix_world.to_scale(), (1, 1, 1))):
        raise ValueError("Dimensioned revisions require the original cage connectivity and unit scale.")
    # Keep hand-edited vertex offsets while moving the same support rings.
    _, _, previous_coords = profile(previous)
    if obj.data.users > 1:
        obj.data = obj.data.copy()
    for vertex, delta in zip(obj.data.vertices, coords - previous_coords):
        vertex.co += Vector(delta)
    obj.data.update()
    return obj


def measurements(obj, cage, plan):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.data
    vertices = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", vertices)
    xy = vertices.reshape(-1, 3)[:, :2].astype(float) * 1000
    edge_indices = np.empty(len(mesh.edges) * 2, dtype=np.int32)
    mesh.edges.foreach_get("vertices", edge_indices)
    start, end = edge_indices.reshape(-1, 2).T
    step = plan["absatzhoehe_mm"]
    rise = plan["hoehe_mm"] - step
    reach = float(np.ptp(cage, axis=0).max()) * 2
    silhouette, widths = [], []
    # Follow the cubic drawing between its stations as well as at the knots.
    for i in range(len(cage)):
        section = cage[(np.arange(i - 1, i + 3)) % len(cage)]
        for t in np.arange(8) / 8:
            weights = np.array([(1-t)**3, 3*t**3-6*t*t+4, -3*t**3+3*t*t+3*t+1, t**3]) / 6
            tangent = np.array([-(1-t)**2, 3*t*t-4*t, -3*t*t+2*t+1, t*t]) @ section
            outward = tangent[[1, 0]] * [1, -1] / np.linalg.norm(tangent)
            ref = weights @ section
            hits = []
            for z in (step / 2, step + rise / 3):
                origin = Vector((*((ref + outward * reach) / 1000), z / 1000))
                hit, point, _, _ = evaluated.ray_cast(origin, Vector((*(-outward), 0)))
                if not hit:
                    raise ValueError("The evaluated casing missed a reference section.")
                hits.append(float((np.array(point[:2]) * 1000 - ref) @ outward))
            # In top view a hand-edited crown can overhang the skirt datum.
            # Intersect the projected mesh edges with this reference normal
            # and take the outermost crossing anywhere on the surface.
            along = xy[:, 0] * tangent[0] + xy[:, 1] * tangent[1] - ref @ tangent
            crossings = (along[start] <= 0) != (along[end] <= 0)
            a, b = start[crossings], end[crossings]
            fraction = (along[a] / (along[a] - along[b]))[:, None]
            points = xy[a] + fraction * (xy[b] - xy[a])
            silhouette.append(abs(float(np.max((points - ref) @ outward))))
            widths.append(hits[0] - hits[1])
    return dict(samples=len(widths), max_outline_error_mm=max(silhouette),
                ledge_min_mm=min(widths), ledge_max_mm=max(widths),
                max_ledge_error_mm=max(abs(w - plan["absatzbreite_mm"]) for w in widths))


def crease_controlled_edges(mesh, rings, n, value):
    """Crease the lip and root loops of the cage, where the drawing has its sharp edges."""
    crease = mesh.attributes.get("crease_edge")
    if crease is None:
        crease = mesh.attributes.new("crease_edge", "FLOAT", "EDGE")
    controlled = {rings.index("Lip edge"), rings.index("Root edge")}
    for edge in mesh.edges:
        a, b = edge.vertices
        if a // n == b // n and a // n in controlled:
            crease.data[edge.index].value = value


def profile_ledge(plan, dest):
    cage, rings, coords = profile(plan)
    n = len(cage)
    faces = cage_faces(n, len(rings))
    if "szene" in plan["eingaben"]:
        obj = revise_cage(plan, coords, faces)
    else:
        obj = build_cage(plan["name"], coords, faces, rings, n)
    if not any(m.type == "SUBSURF" and m.subdivision_type == "CATMULL_CLARK"
               and m.show_viewport and m.show_render and m.levels == m.render_levels and m.levels > 0
               for m in obj.modifiers):
        raise ValueError("Keep an active Catmull-Clark modifier with matching viewport and render levels.")
    crease_controlled_edges(obj.data, rings, n, plan["kantenfalte"])
    obj["profile_ledge_plan"] = json.dumps({k: v for k, v in plan.items() if k != "eingaben"})
    bpy.context.view_layer.update()
    result = measurements(obj, cage, plan)
    bpy.ops.wm.save_as_mainfile(filepath=str(dest / "modell.blend"), compress=True)
    passed = max(result["max_outline_error_mm"], result["max_ledge_error_mm"]) <= plan["toleranz_mm"]
    return dict(bestanden=passed, control_vertices=len(coords), **result)


def game_casing(plan, settings):
    """The casing regenerated as the coarsest subdivision level within the outside tolerance.

    The cage, its support loops and creases come from the plan as in the detailed
    build. Each level from the bare cage up to the detailed level is compared both ways
    with the detailed limit surface; the first within tolerance becomes the game part.
    """
    from mathutils.bvhtree import BVHTree

    cage, rings, coords = profile(plan)
    n = len(cage)
    faces = cage_faces(n, len(rings))
    mesh = bpy.data.meshes.new("Casing probe")
    mesh.from_pydata(coords.tolist(), [], faces)
    crease_controlled_edges(mesh, rings, n, plan["kantenfalte"])
    mesh.update()
    probe = bpy.data.objects.new("Casing probe", mesh)
    bpy.context.scene.collection.objects.link(probe)
    sub = probe.modifiers.new("Profile subdivision", "SUBSURF")

    def level(count):
        sub.levels = count
        graph = bpy.context.evaluated_depsgraph_get()
        evaluated = bpy.data.meshes.new_from_object(probe.evaluated_get(graph), depsgraph=graph)
        verts = [v.co.copy() for v in evaluated.vertices]
        polys = [tuple(p.vertices) for p in evaluated.polygons]
        bpy.data.meshes.remove(evaluated)
        return verts, polys

    def samples(verts, polys):
        return verts + [sum((verts[i] for i in p), Vector()) / len(p) for p in polys]

    detailed = level(3)
    reference = BVHTree.FromPolygons(*detailed)
    chosen = None
    for count in range(4):
        verts, polys = level(count)
        candidate = BVHTree.FromPolygons(verts, polys)
        error = max(max(reference.find_nearest(p)[3] for p in samples(verts, polys)),
                    max(candidate.find_nearest(p)[3] for p in samples(*detailed)))
        if error <= settings["outside"] or count == 3:
            chosen = (count, verts, polys, error)
            break
    bpy.data.objects.remove(probe)
    bpy.data.meshes.remove(mesh)
    count, verts, polys, error = chosen
    return [{"name": plan["name"], "vertices": [tuple(v) for v in verts], "faces": polys,
             "labels": ["outside"] * len(polys), "smooth": [True] * len(polys),
             "info": {"subdivision_level": count, "estimated_deviation_m": error}}]
