"""Inspect evaluated Blender meshes and optionally export the selection and orthographic views."""
import argparse
import json
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector


def measure(obj, depsgraph):
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        bm.transform(evaluated.matrix_world)
        if not bm.verts:
            raise ValueError(f"Leeres Mesh: {obj.name}")
        lo = [min(v.co[i] for v in bm.verts) for i in range(3)]
        hi = [max(v.co[i] for v in bm.verts) for i in range(3)]
        mesh.calc_loop_triangles()
        return {"name": obj.name, "triangles": len(mesh.loop_triangles),
                "min": lo, "max": hi, "dimensions": [b-a for a, b in zip(lo, hi)],
                "boundary_edges": sum(e.is_boundary for e in bm.edges),
                "non_manifold_edges": sum(not e.is_manifold for e in bm.edges),
                "zero_area_faces": sum(f.calc_area() < 1e-12 for f in bm.faces),
                "uv_layers": [uv.name for uv in mesh.uv_layers],
                "materials": [m.name if m else None for m in mesh.materials]}
    finally:
        bm.free()
        evaluated.to_mesh_clear()


def views(objects, rows, folder, bounds=None):
    scene = bpy.context.scene
    for obj in scene.objects:
        obj.hide_render = obj not in objects
    lo = Vector([min(r["min"][i] for r in rows) for i in range(3)])
    hi = Vector([max(r["max"][i] for r in rows) for i in range(3)])
    if bounds is not None:
        lo,hi=Vector(bounds[:3]),Vector(bounds[3:])
    center, diameter = (lo + hi) / 2, max((hi - lo).length, 0.01)
    scene.use_nodes = False
    scene.render.use_sequencer = False
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 4
    scene.world = bpy.data.worlds.new("Prüflicht")
    scene.world.color = (0.65, 0.65, 0.65)
    bpy.ops.object.light_add(type="SUN")
    sun = bpy.context.object
    sun.rotation_euler = (0.7, -0.5, -0.2)
    sun.data.energy = 2.0
    bpy.ops.object.camera_add()
    camera = bpy.context.object
    scene.camera = camera
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = diameter * 1.12
    camera.data.clip_start = max(0.0001, diameter / 1000)
    camera.data.clip_end = diameter * 10
    scene.render.resolution_x = scene.render.resolution_y = 384
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    for name, direction in {"vorne": (0,-1,0), "rechts": (1,0,0),
                            "oben": (0,0,1), "schraeg": (1,-2,1)}.items():
        ray = Vector(direction).normalized()
        camera.location = center + ray * diameter * 2
        camera.rotation_euler = (-ray).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(folder / (name + ".png"))
        bpy.ops.render.render(write_still=True)


parser = argparse.ArgumentParser()
parser.add_argument("folder", type=Path)
parser.add_argument("--prefix", action="append", default=[])
parser.add_argument("--glb", action="store_true")
parser.add_argument("--views", action="store_true")
parser.add_argument("--bildraum", type=float, nargs=6, help="Gemeinsame Weltgrenzen für einen Baufortschrittsvergleich.")
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
objects = [obj for obj in bpy.context.scene.objects if obj.type == "MESH" and
           (not args.prefix or obj.name.startswith(tuple(args.prefix)))]
if not objects:
    parser.error("Keine passenden Meshobjekte gefunden")
rows = [measure(obj, bpy.context.evaluated_depsgraph_get()) for obj in objects]
report = {"unit_system": bpy.context.scene.unit_settings.system,
          "scale_length": bpy.context.scene.unit_settings.scale_length,
          "triangles": sum(r["triangles"] for r in rows), "objects": rows}
if args.glb:
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    result = bpy.ops.export_scene.gltf(filepath=str(args.folder / "modell.glb"),
                                       export_format="GLB", use_selection=True, export_apply=True)
    if "FINISHED" not in result:
        raise RuntimeError("GLB-Export fehlgeschlagen")
if args.views:
    views(objects, rows, args.folder, args.bildraum)
(args.folder / "modell.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
