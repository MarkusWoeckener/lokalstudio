"""Check evaluated geometry in the given poses in background Blender."""
import json
import math
import sys
from collections import Counter
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mesh_distance import fabric_clearance, signed_contact
from scene_names import find, resolve


def surface(ob, graph, geometry):
    obj = ob.evaluated_get(graph)
    mesh = obj.to_mesh()
    try:
        mesh.calc_loop_triangles()
        if not mesh.loop_triangles:
            raise ValueError("Empty mesh: " + obj.name)
        uv = mesh.uv_layers.active
        invalid_uv = 0
        if uv:
            for t in mesh.loop_triangles:
                a,b,c = (uv.data[i].uv for i in t.loops)
                area = (b.x-a.x)*(c.y-a.y) - (b.y-a.y)*(c.x-a.x)
                invalid_uv += not math.isfinite(area) or abs(area) < 1e-12
        summary = dict(triangles=len(mesh.loop_triangles), uv_layers=len(mesh.uv_layers),
                       invalid_uv=invalid_uv if uv else len(mesh.loop_triangles))
        if not geometry:
            return summary
        vertices = [obj.matrix_world @ v.co for v in mesh.vertices]
        triangles = [tuple(t.vertices) for t in mesh.loop_triangles]
        edges = Counter((a,b) for tri in triangles for a,b in zip(tri,(tri[1],tri[2],tri[0])))
        inconsistent = sum(n for (a,b), n in edges.items() if n != 1 or edges[b,a] != 1)
        zero_area = sum((vertices[b]-vertices[a]).cross(vertices[c]-vertices[a]).length_squared < 1e-24
                        for a,b,c in triangles)
        volume = sum(vertices[a].dot(vertices[b].cross(vertices[c])) for a,b,c in triangles) / 6
        return dict(**summary, vertices=vertices, faces=triangles, tree=BVHTree.FromPolygons(vertices, triangles, all_triangles=True),
                    inconsistent_edges=inconsistent, volume=volume,
                    zero_area=zero_area)
    finally:
        obj.to_mesh_clear()


def main():
    recipe, output = map(Path, sys.argv[sys.argv.index("--")+1:])
    data = json.loads(recipe.read_text(encoding="utf-8-sig"))
    if not data["frames"] or not data["assets"]:
        raise ValueError("Specify poses and an asset set.")
    scene = bpy.context.scene
    # A recipe and its scene may spell an object in English or in the legacy German.
    for item in data.get("stacks", []):
        item["object"] = resolve(scene.objects, item["object"])
    for item in data.get("collisions", []) + data.get("alignments", []):
        for key in ("obstacle", "outside", "first", "second"):
            if key in item:
                item[key] = resolve(scene.objects, item[key])
    for item in data.get("segments", []):
        item["objects"] = [resolve(scene.objects, name) for name in item["objects"]]
    report = []
    detailed = {item["object"] for item in data.get("stacks", [])}
    detailed.update(item[key] for item in data.get("collisions", []) for key in ("obstacle","outside"))
    detailed.update(name for item in data.get("segments", []) for name in item["objects"])
    for frame in data["frames"]:
        scene.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        surfaces = {}
        def mesh(name):
            if name not in surfaces:
                surfaces[name] = surface(scene.objects[name], graph, name in detailed)
            return surfaces[name]
        def result(name, passed, **details):
            report.append(dict(frame=frame, check=name, passed=bool(passed), **details))
        members = set()
        for name in data["assets"]:
            group = find(bpy.data.collections, name)
            if group is None:
                raise KeyError(name)
            active = {o.name for o in group.all_objects if o.type in ("MESH","CURVE","SURFACE","FONT","META")
                      and o.name in scene.objects}
            if not active:
                raise ValueError("Empty asset group: " + name)
            members.update(active)
        total = sum(mesh(name)["triangles"] for name in members)
        budget = data["budget"]
        invalid = sum(mesh(name)["invalid_uv"] for name in members)
        uv_missing = sorted(name for name in members if mesh(name)["uv_layers"] < budget["min_uv_layers"])
        result("Game asset budget", total <= budget["max_triangles"] and not uv_missing and invalid <= budget["max_invalid_uv"],
               triangles=total, mesh_count=len(members), invalid_uv_triangles=invalid, missing_uv=uv_missing, limits=budget)
        for item in data.get("stacks", []):
            obj = scene.objects[item["object"]]
            types = [m.type for m in obj.modifiers if m.show_viewport]
            st = mesh(obj.name)
            good = types == item["types"] and not st["zero_area"]
            if item.get("closed_oriented"):
                good = good and not st["inconsistent_edges"] and st["volume"] > 0
            result("Modifier stack and mesh: " + obj.name, good, modifiers=types,
                   inconsistent_edges=st["inconsistent_edges"], zero_area=st["zero_area"], signed_volume=st["volume"])
        for item in data.get("collisions", []):
            a,b = mesh(item["outside"]),mesh(item["obstacle"])
            hits = len(a["tree"].overlap(b["tree"]))
            good = hits == 0
            min_distance = None
            surface_distance = 0.0 if hits else None
            clearance = item.get("min_clearance", 0)
            if not math.isfinite(clearance) or clearance < 0:
                raise ValueError("Specify a finite, nonnegative minimum distance.")
            if clearance > 0 and not item.get("closed_obstacle"):
                raise ValueError("A positive exterior clearance requires closed_obstacle.")
            if item.get("closed_obstacle"):
                if b["inconsistent_edges"] or b["volume"] <= 0:
                    raise ValueError("Signed distances require a closed obstacle mesh with consistent face orientation.")
                min_distance = min(signed_contact(b["tree"], v)[2] for v in a["vertices"])
                if not hits:
                    body_faces = [tuple(b["vertices"][i] for i in face) for face in b["faces"]]
                    surface_distance, _ = fabric_clearance(a["vertices"], a["faces"], body_faces, b["tree"], clearance)
                good = good and min(min_distance, surface_distance) >= clearance - 1e-7
            result("Collision: " + item["outside"] + " / " + item["obstacle"], good,
                   surface_intersections=hits, minimum_signed_vertex_distance=min_distance,
                   minimum_surface_distance=surface_distance, minimum_required=clearance)
        for item in data.get("segments", []):
            start,end = Vector(item["start"]),Vector(item["end"])
            direction = end-start
            if direction.length == 0:
                raise ValueError("Measurement segment has zero length.")
            hits = [n for n in item["objects"] if mesh(n)["tree"].ray_cast(start,direction.normalized(),direction.length)[0] is not None]
            result(item["name"], bool(hits) == item["expect_hit"], hit_objects=hits)
        for item in data.get("alignments", []):
            a,b = (scene.objects[item[key]].evaluated_get(graph).matrix_world for key in ("first","second"))
            distance = (a.translation-b.translation).length
            axis = Vector(item["axis"])
            angle = math.degrees((a.to_3x3()@axis).angle(b.to_3x3()@axis))
            lo,hi = item["distance_range"]
            result(item["name"], lo <= distance <= hi and angle <= item["max_degrees"],
                   distance=distance, angle_degrees=angle)
    passed = all(row["passed"] for row in report)
    output.write_text(json.dumps({"passed":passed,"checks":report}, ensure_ascii=False, indent=2),encoding="utf-8")
    if not passed:
        raise ValueError("One or more limits were exceeded. Measurement log: " + str(output))


main()
