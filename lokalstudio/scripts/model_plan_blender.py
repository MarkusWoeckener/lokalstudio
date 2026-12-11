"""Measure directional world extents on evaluated mesh vertices."""

import json
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan_fields import plan_fields
from scene_names import find

record = Path(sys.argv[-1])
data = plan_fields(json.loads(record.read_text("utf8")), "model_plan")
scene = bpy.context.scene
scene.frame_set(scene.frame_current if data["frame"] is None else data["frame"])
data["frame"] = scene.frame_current
scale = scene.unit_settings.scale_length if scene.unit_settings.system != "NONE" else 1.0
data["cm_je_blendereinheit"] = 100 * scale
graph = bpy.context.evaluated_depsgraph_get()
vertices = {}
passed = []
for step in data["schritte"]:
    for rule in step.get("masse", []):
        direction = np.array(rule["richtung"], dtype=float)
        direction /= np.linalg.norm(direction)
        low, high = np.inf, -np.inf
        for name in rule["objekte"]:
            if name not in vertices:
                source = find(scene.objects, name)
                if source is None or source.name not in bpy.context.view_layer.objects or source.type != "MESH":
                    raise ValueError("Named mesh missing from the current view layer: " + name)
                obj = source.evaluated_get(graph)
                mesh = obj.to_mesh()
                try:
                    if not len(mesh.vertices):
                        raise ValueError("Empty mesh: " + name)
                    coords = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
                    mesh.vertices.foreach_get("co", coords)
                    transform = np.asarray(obj.matrix_world)
                    vertices[name] = coords.reshape(-1, 3) @ transform[:3, :3].T + transform[:3, 3]
                finally:
                    obj.to_mesh_clear()
            projected = vertices[name] @ direction
            low, high = min(low, projected.min()), max(high, projected.max())
        length = float(high - low) * 100 * scale
        delta = length - rule["soll_cm"]
        rule.update(ist_cm=length, abweichung_cm=delta, bestanden=abs(delta) <= rule["toleranz_cm"])
        passed.append(rule["bestanden"])
data["masspruefung_bestanden"] = all(passed)
record.write_text(json.dumps(plan_fields(data, "model_plan", english=True), ensure_ascii=False, indent=2, allow_nan=False), encoding="utf8")
