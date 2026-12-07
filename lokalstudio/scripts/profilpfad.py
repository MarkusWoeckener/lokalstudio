"""Build a project sweep using the editable Geometry Nodes setup from the handle example."""

import math
from pathlib import Path

import bpy
from mathutils import Vector, geometry

from model_surface import finish_model
from plan_mesh import path_keep, simplify_closed


def coordinates(rows, dimensions, minimum, unit):
    if len(rows) < minimum or any(len(row) != dimensions or not all(map(math.isfinite, row)) for row in rows):
        raise ValueError(f"Expected at least {minimum} points with {dimensions} finite coordinates each.")
    points = [Vector(row) * unit for row in rows]
    if any(a == b for a, b in zip(points, points[1:])):
        raise ValueError("Consecutive path or profile points must be distinct.")
    return points


def check_outline(points):
    edges = list(zip(points, points[1:] + points[:1]))
    if len(set(map(tuple, points))) != len(points) or sum(a.cross(b) for a, b in edges) <= 0:
        raise ValueError("List distinct profile corners counterclockwise, without repeating the start.")
    for i, (a, b) in enumerate(edges):
        for j in range(i + 2, len(edges)):
            if i == 0 and j == len(edges) - 1:
                continue
            if geometry.intersect_line_line_2d(a, b, *edges[j]) is not None:
                raise ValueError("Profile edges must not cross.")


def collar_mesh(master, profile, thickness):
    n = len(profile)
    vertices = [(1.25 * p.x, 1.25 * p.y, z) for z in (-thickness / 2, thickness / 2) for p in profile]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    mesh = bpy.data.meshes.new("Collar")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    mesh.materials.append(master.data.materials[0])
    master.data = mesh
    finish_model(master)


def sweep_template(scene, name, outline):
    """Link the editable sweep setup from the handle example with this closed section."""
    template = Path(__file__).resolve().parents[1] / "references/examples/curved-handle.blend"
    with bpy.data.libraries.load(str(template)) as (_, target):
        target.objects = ["Handle path"]
    path, = target.objects
    scene.collection.objects.link(path)
    path.name = name
    modifier = path.modifiers[0]
    nodes = modifier.node_group.nodes
    section_socket = nodes["Curve to Mesh"].inputs["Profile Curve"].links[0].from_node.inputs["Object"]
    section = section_socket.default_value
    scene.collection.objects.link(section)
    section.name = path.name + " - Profile"
    section.location = (0, 0, 0)
    section.hide_set(True)
    section.data.splines.clear()
    profile = section.data.splines.new("POLY")
    profile.points.add(len(outline) - 1)
    for point, xy in zip(profile.points, outline):
        point.co = (*xy, 0, 1)
    profile.use_cyclic_u = True
    return path, modifier, nodes, section


def game_sweep(plan, settings, dense_path):
    """The plan's sweep regenerated within the tolerances in `settings` (scene units).

    The section keeps the corners its shape needs within the section tolerance; the
    path keeps both ends, their lead-in and the points the sweep-path tolerance needs.
    The same Geometry Nodes sweep as the detailed part builds the surface.
    """
    if plan.get("zier") is not None:
        raise ValueError("Regenerate a sweep without trim; place the ornaments on the game mesh separately.")
    scene = bpy.context.scene
    unit = 0.001 / scene.unit_settings.scale_length
    centerline = coordinates(plan["pfad_mm"], 3, 2, unit)
    outline = coordinates(plan["profil_mm"], 2, 3, unit)
    check_outline(outline)
    corners = [outline[i] for i in simplify_closed([tuple(v) for v in outline], settings["section"])]
    extent = max((a - b).length for a in outline for b in outline)
    lead_in = settings.get("lead_in", extent)
    dense = dense_path([tuple(v) for v in centerline])
    kept = dense[path_keep(dense, settings["sweep_path"], lead_in)]
    path, modifier, _, section = sweep_template(scene, plan["name"] + " (game)", corners)
    path.data.splines.clear()
    spline = path.data.splines.new("POLY")
    spline.points.add(len(kept) - 1)
    for point, xyz in zip(spline.points, kept):
        point.co = (*xyz, 1)
    toggle = modifier.node_group.interface.items_tree["Show trim"].identifier
    getattr(modifier.properties.inputs, toggle).value = False
    bpy.context.view_layer.update()
    evaluated = path.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    matrix = path.matrix_world
    vertices = [tuple(matrix @ v.co) for v in mesh.vertices]
    faces = [tuple(p.vertices) for p in mesh.polygons]
    smooth = [p.use_smooth for p in mesh.polygons]
    evaluated.to_mesh_clear()
    for obj in (path, section):
        bpy.data.objects.remove(obj)
    return [{"name": plan["name"], "vertices": vertices, "faces": faces, "labels": ["outside"] * len(faces),
             "smooth": smooth, "info": {"path_points": len(kept), "section_corners": len(corners),
                                        "lead_in_m": lead_in * scene.unit_settings.scale_length}}]


def build_sweep(plan, dest):
    if "szene" not in plan["eingaben"]:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.unit_settings.system = "METRIC"
    elif bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    scene = bpy.context.scene
    unit = 0.001 / scene.unit_settings.scale_length
    centerline = coordinates(plan["pfad_mm"], 3, 2, unit)
    outline = coordinates(plan["profil_mm"], 2, 3, unit)
    check_outline(outline)
    trim = plan.get("zier")
    project_master = None
    if trim is not None:
        count = trim["anzahl"]
        start, end = trim.get("bereich", [0, 1])
        if type(count) is not int or count < 2 or not 0 <= start < end <= 1:
            raise ValueError("Trim needs at least two copies and a range within [0, 1].")
        if "objekt" in trim:
            project_master = scene.objects.get(trim["objekt"])
            if project_master is None or project_master.type != "MESH":
                raise ValueError("The ornament must name a mesh in the input scene.")

    path, modifier, nodes, section = sweep_template(scene, plan["name"], outline)
    path.data.splines.clear()
    spline = path.data.splines.new("BEZIER")
    spline.resolution_u = 48
    spline.bezier_points.add(len(centerline) - 1)
    for point, xyz in zip(spline.bezier_points, centerline):
        point.co = xyz
        point.handle_left_type = point.handle_right_type = "AUTO"

    master_socket = nodes["Instance on Points"].inputs["Instance"].links[0].from_node.inputs["Object"]
    if trim is None or project_master:
        master_socket.default_value = project_master
    else:
        thickness = trim["dicke_mm"] * unit
        if not math.isfinite(thickness) or thickness <= 0:
            raise ValueError("Collar thickness must be positive.")
        master = master_socket.default_value
        scene.collection.objects.link(master)
        master.name = path.name + " - Collar"
        master.location = (0, 0, 0)
        collar_mesh(master, outline, thickness)
        master.hide_set(True)
    toggle = modifier.node_group.interface.items_tree["Show trim"].identifier
    getattr(modifier.properties.inputs, toggle).value = trim is not None
    if trim is not None:
        nodes["Trim Curve"].inputs["Start"].default_value = start
        nodes["Trim Curve"].inputs["End"].default_value = end
        nodes["Curve to Points"].inputs["Count"].default_value = count
    path.update_tag()
    bpy.context.view_layer.update()
    evaluated = path.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    rings, remainder = divmod(len(mesh.vertices), len(outline))
    evaluated.to_mesh_clear()
    if rings < 2 or remainder:
        raise ValueError("Blender did not evaluate the requested sweep.")
    bpy.ops.object.select_all(action="DESELECT")
    path.select_set(True)
    bpy.context.view_layer.objects.active = path
    bpy.ops.wm.save_as_mainfile(filepath=str(dest / "modell.blend"), compress=True)
    return {"bestanden": True, "pfad": path.name, "profil": section.name, "querschnitte": rings}
