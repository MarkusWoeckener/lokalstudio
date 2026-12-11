"""Place project modules and compare corresponding connector corners in world space."""

import math

import bpy
from mathutils import Euler, Matrix

from assembly_lattice import tolerance, vector
from render_provenance import RenderProof


def connector_points(endpoint, parts, graph):
    obj = parts[endpoint["part"]].evaluated_get(graph)
    vertices = obj.data.vertices
    ids = endpoint["vertices"]
    if (len(ids) < 3 or any(type(i) is not int or not 0 <= i < len(vertices) for i in ids)
            or len(ids) != len(set(ids))):
        raise ValueError(f"{obj.name}: select at least three distinct evaluated connector vertices.")
    points = [obj.matrix_world @ vertices[i].co for i in ids]
    axis = points[1] - points[0]
    if not any(axis.cross(p - points[0]).length > 0 for p in points[2:]):
        raise ValueError(f"{obj.name}: the connector corners must span a face.")
    return points


def assemble_modules(plan, dest):
    scene = bpy.context.scene
    meters = scene.unit_settings.scale_length if scene.unit_settings.system != "NONE" else 1.0
    limit = tolerance(plan["tolerance_mm"])
    if not plan["joins"]:
        raise ValueError("Specify at least one join.")
    for name, pose in plan["parts"].items():
        obj = scene.objects[name]
        if obj.type != "MESH" or obj.parent:
            raise ValueError(f"{name}: select a top-level project mesh.")
        rotation = Euler(tuple(map(math.radians, vector(pose["rotation_deg"]))))
        obj.matrix_world = Matrix.LocRotScale(vector(pose["position_m"]) / meters, rotation, obj.scale)
    path = str(dest / "model.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path)
    scene = bpy.context.scene
    parts = {name: scene.objects[name] for name in plan["parts"]}
    graph = bpy.context.evaluated_depsgraph_get()
    proof = RenderProof()
    findings = []
    for number, join in enumerate(plan["joins"], 1):
        a, b = join["a"], join["b"]
        left, right = (connector_points(end, parts, graph) for end in (a, b))
        if a["part"] == b["part"] or len(left) != len(right):
            raise ValueError("Match equally many corners on two different parts.")
        deviation = max((x - y).length for x, y in zip(left, right)) * meters * 1000
        camera = scene.objects[join["camera"]]
        if camera.type != "CAMERA":
            raise ValueError(f"{camera.name}: select a project close-up camera.")
        image = f"join-{number:02}.png"
        scene.camera = camera
        scene.render.use_sequencer = scene.render.use_compositing = False
        scene.render.image_settings.file_format = "PNG"
        scene.render.filepath = str(dest / image)
        frame = proof.still(scene)
        findings.append(dict(parts=[a["part"], b["part"]], max_deviation_mm=deviation,
                             passed=deviation <= limit, camera=frame["camera"], image=image,
                             image_sha256=frame["sha256"]))
    return dict(bestanden=all(row["passed"] for row in findings), tolerance_mm=limit,
                model_sha256=proof.source["source_sha256"], joins=findings)
