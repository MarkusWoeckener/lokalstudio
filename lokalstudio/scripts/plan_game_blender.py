"""Regenerate a game mesh from a model's own construction plan, inside Blender.

Every builder listed in BUILDERS recognizes its own plan and rebuilds its parts
from the same tolerance inputs: outside, inside, sweep path, section corners and
lead-in. Revolved profiles and swept sections use plan_mesh for the sampling;
subdivision casings pick the coarsest level within the outside tolerance.
Parts meet by interpenetration; the intrusion check makes sure no part reaches
through the surface of its host that it must not cross (for a vessel, its inside).
Run through game_asset.py --plan.
"""

import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan_fields import plan_fields  # noqa: E402
from plan_mesh import SURFACE_ATTRIBUTE, SURFACES, bezier, surface_codes  # noqa: E402


def bezier_path(controls, per_segment=64):
    """Dense points of the Bezier spline Blender makes through `controls` with automatic handles."""
    curve = bpy.data.curves.new("Plan path probe", "CURVE")
    curve.dimensions = "3D"
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(controls) - 1)
    for point, co in zip(spline.bezier_points, controls):
        point.co = co
        point.handle_left_type = point.handle_right_type = "AUTO"
    left = [tuple(p.handle_left) for p in spline.bezier_points]
    right = [tuple(p.handle_right) for p in spline.bezier_points]
    bpy.data.curves.remove(curve)
    return bezier(controls, left, right, per_segment)


def _jar(data):
    if "outer_profile_cm" not in data:
        return None
    from storage_jar import game_parts
    return data, lambda plan, settings: game_parts(plan, settings, bezier_path)


def _sweep(data):
    plan = plan_fields(plan_fields(data, "build_record"), "profilpfad")
    if "pfad_mm" not in plan or "profil_mm" not in plan:
        return None
    plan.setdefault("name", "Sweep")
    from profile_path import game_sweep
    return plan, lambda plan, settings: game_sweep(plan, settings, bezier_path)


def _ledge(data):
    plan = plan_fields(plan_fields(data, "build_record"), "profilkante")
    if "kontur_mm" not in plan or "absatzhoehe_mm" not in plan:
        return None
    plan.setdefault("name", "Casing")
    from profile_ledge import game_casing
    return plan, game_casing


# Each builder that can regenerate its parts recognizes its own plan here and returns
# (normalized plan, build(plan, settings) -> parts). A part is a dict with name,
# vertices, faces, labels ('outside' or 'inside' per face), smooth, info and, for a
# part attached to another, host and forbidden (the host surface it must not cross).
BUILDERS = {"revolved vessel": _jar, "profile sweep": _sweep, "profile ledge": _ledge}


def read_plan(path):
    """(builder name, plan, build) for a construction plan file."""
    data = json.loads(Path(path).read_text("utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("The construction plan must be a JSON object.")
    for name, recognize in BUILDERS.items():
        found = recognize(data)
        if found is not None:
            return (name, *found)
    raise ValueError("No regenerating builder recognizes this plan (" + ", ".join(BUILDERS)
                     + "). Reduce the source instead (leave out --plan).")


def part_object(part):
    mesh = bpy.data.meshes.new(part["name"] + " (game)")
    mesh.from_pydata(part["vertices"], [], part["faces"])
    mesh.polygons.foreach_set("use_smooth", part["smooth"])
    labels = mesh.attributes.new(SURFACE_ATTRIBUTE, "INT", "FACE")
    labels.data.foreach_set("value", surface_codes(part["labels"]))
    mesh.update()
    obj = bpy.data.objects.new(part["name"] + " (game)", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _world_triangles(obj, faces=None):
    mesh = obj.data
    mesh.calc_loop_triangles()
    matrix = obj.matrix_world
    verts = [matrix @ v.co for v in mesh.vertices]
    tris = [t.vertices[:] for t in mesh.loop_triangles if faces is None or t.polygon_index in faces]
    return verts, tris


def _crossings(edges_obj, surface_verts, surface_tris):
    """Midpoints of the edges of `edges_obj` that pass through the given triangles."""
    if not surface_tris:
        return []
    tree = BVHTree.FromPolygons(surface_verts, surface_tris, all_triangles=True)
    matrix = edges_obj.matrix_world
    verts = [matrix @ v.co for v in edges_obj.data.vertices]
    hits = []
    for edge in edges_obj.data.edges:
        a, b = (verts[i] for i in edge.vertices)
        length = (b - a).length
        if length and tree.ray_cast(a, (b - a) / length, length)[0] is not None:
            hits.append((a + b) / 2)
    return hits


def intrusions(parts, objects, scale):
    """Parts that cross the surface of their host they must not reach, by name."""
    found = []
    for part in parts:
        if "host" not in part:
            continue
        host = objects[part["host"]]
        obj = objects[part["name"]]
        forbidden = SURFACES.index(part["forbidden"]) + 1
        values = np.empty(len(host.data.polygons), dtype=np.int32)
        host.data.attributes[SURFACE_ATTRIBUTE].data.foreach_get("value", values)
        faces = set(np.flatnonzero(values == forbidden).tolist())
        hits = _crossings(obj, *_world_triangles(host, faces))
        # A face of the part can enclose a host edge without any part edge crossing.
        probe = _subset(host, faces)
        hits += _crossings(probe, *_world_triangles(obj))
        mesh = probe.data
        bpy.data.objects.remove(probe)
        bpy.data.meshes.remove(mesh)
        if hits:
            near = Vector(np.mean([tuple(h) for h in hits], axis=0)) * scale
            found.append({"part": part["name"], "host": part["host"], "surface": part["forbidden"],
                          "crossings": len(hits), "near_m": [round(c, 5) for c in near]})
    return found


def _subset(obj, faces):
    """A temporary object holding only the given faces of `obj`."""
    mesh = obj.data
    used = sorted({v for i in faces for v in mesh.polygons[i].vertices})
    index = {v: k for k, v in enumerate(used)}
    probe = bpy.data.meshes.new("Plan intrusion probe")
    probe.from_pydata([mesh.vertices[v].co[:] for v in used], [],
                      [[index[v] for v in mesh.polygons[i].vertices] for i in sorted(faces)])
    probe.update()
    copy = bpy.data.objects.new("Plan intrusion probe", probe)
    copy.matrix_world = obj.matrix_world
    return copy


def regenerate(plan_path, settings, name):
    """Build the game mesh from the plan as one object called `name`.

    settings: outside, inside, sweep_path, section and optional lead_in, in scene units.
    Returns the object, a summary of each part and the intrusions found.
    """
    scale = bpy.context.scene.unit_settings.scale_length
    kind, plan, build = read_plan(plan_path)
    parts = build(plan, settings)
    objects = {part["name"]: part_object(part) for part in parts}
    found = intrusions(parts, objects, scale)
    pieces = list(objects.values())
    target = pieces[0]
    if len(pieces) > 1:
        with bpy.context.temp_override(active_object=target, object=target,
                                       selected_objects=pieces, selected_editable_objects=pieces):
            bpy.ops.object.join()
    target.name = target.data.name = name
    summary = [{"part": part["name"], "faces": len(part["faces"]), **part["info"]} for part in parts]
    return target, {"kind": kind, "parts": summary}, found
