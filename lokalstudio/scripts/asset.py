"""Inspect evaluated Blender meshes and optionally export the selection and orthographic views."""
import argparse
import json
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mesh_normals import triangulate_for_tangents, validate_shading
from scene_names import spellings


def runtime_tangent_reason(obj, graph):
    """glTF can store only one tangent per vertex; Blender calculates its default UV frame."""
    evaluated = obj.evaluated_get(graph)
    layers = evaluated.data.uv_layers
    if not layers:
        return None
    default = next((uv.name for uv in layers if uv.active_render), layers.active.name)
    for slot in evaluated.material_slots:
        if not slot.material or not slot.material.node_tree:
            continue
        nodes = slot.material.node_tree.nodes
        if any(n.type == "GROUP" for n in nodes):
            return "material group has an unverified normal-map UV basis"
        for node in nodes:
            if node.type != "NORMAL_MAP" or node.space != "TANGENT":
                continue
            if layers.active.name != default or (node.uv_map and node.uv_map != default):
                return "normal-map UV differs from the default tangent basis"
            color = node.inputs["Color"]
            if not color.is_linked:
                continue
            image = color.links[0].from_node
            if image.type != "TEX_IMAGE":
                return "normal texture coordinates are not directly verifiable"
            vector = image.inputs["Vector"]
            if vector.is_linked:
                link = vector.links[0]
                source = link.from_node
                if source.type == "TEX_COORD" and link.from_socket.name == "UV":
                    continue
                if source.type != "UVMAP" or (source.uv_map and source.uv_map != default):
                    return "normal texture uses a different or transformed UV basis"
    return None


def prepare_tangent_export(obj, graph):
    evaluated = obj.evaluated_get(graph)
    mesh = evaluated.data
    if not mesh.uv_layers or not any(len(p.vertices) > 4 for p in mesh.polygons):
        return
    normal_nodes = [node for slot in evaluated.material_slots if slot.material and slot.material.node_tree
                    for node in slot.material.node_tree.nodes if node.type == "NORMAL_MAP" and node.space == "TANGENT"]
    if not normal_nodes:
        return
    default_uv = next((uv.name for uv in mesh.uv_layers if uv.active_render), mesh.uv_layers.active.name)
    maps = sorted({node.uv_map or default_uv for node in normal_nodes})
    if obj.data.shape_keys or obj.find_armature() or obj.animation_data or obj.data.animation_data:
        # Changing N-gon topology can change normals at other morph/animation
        # poses, even when the basis pose matches. glTF permits runtime tangents.
        preview = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
        try:
            checks = [validate_shading(preview, name) for name in maps]
        finally:
            evaluated.to_mesh_clear()
        return dict(mode="derive from UVs at runtime", checks=checks)
    export_mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True,
                                                 depsgraph=graph)
    triangulate_for_tangents(export_mesh)
    obj.modifiers.clear()
    obj.data = export_mesh
    return dict(mode="triangulated static N-gons", checks=[validate_shading(export_mesh, name) for name in maps])


def measure(obj, depsgraph):
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        bm.transform(evaluated.matrix_world)
        if not bm.verts:
            raise ValueError(f"Empty mesh: {obj.name}")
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
    scene.world = bpy.data.worlds.new("Inspection light")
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
parser.add_argument("--view-bounds", "--bildraum", dest="bildraum", type=float, nargs=6, help="Shared world-space bounds for comparing construction stages.")
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
objects = [obj for obj in bpy.context.scene.objects if obj.type == "MESH" and
           (not args.prefix or obj.name.startswith(tuple(s for prefix in args.prefix for s in spellings(prefix))))]
if not objects:
    parser.error("No matching mesh objects found")
rows = [measure(obj, bpy.context.evaluated_depsgraph_get()) for obj in objects]
report = {"unit_system": bpy.context.scene.unit_settings.system,
          "scale_length": bpy.context.scene.unit_settings.scale_length,
          "triangles": sum(r["triangles"] for r in rows), "objects": rows}
if args.glb:
    bpy.ops.object.select_all(action="DESELECT")
    graph = bpy.context.evaluated_depsgraph_get()
    # export_tangents applies to the entire GLB. A runtime-derived frame uses
    # each material's own normalTexture.texCoord even in mixed selections.
    reasons = {obj.name: reason for obj in objects if (reason := runtime_tangent_reason(obj, graph))}
    if reasons:
        report["tangent_export"] = dict(mode="derive from normal texture UVs at runtime", reasons=reasons)
    for obj, row in zip(objects, rows):
        obj.select_set(True)
        if not reasons:
            tangent_export = prepare_tangent_export(obj, graph)
            if tangent_export:
                row["tangent_export"] = tangent_export
    result = bpy.ops.export_scene.gltf(filepath=str(args.folder / "modell.glb"),
                                       export_format="GLB", use_selection=True, export_apply=True,
                                       export_tangents=not reasons)
    if "FINISHED" not in result:
        raise RuntimeError("GLB export failed")
if args.views:
    views(objects, rows, args.folder, args.bildraum)
(args.folder / "modell.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
