"""Bake a static opaque Principled asset to a UV atlas and a portable GLB."""

import argparse
import json
import math
from pathlib import Path
import sys
import tempfile


def bind_source_uv(tree, name, groups):
    """Pin implicit UV inputs on bake-only material and group copies."""
    uv_node = None
    for node in list(tree.nodes):
        if node.type == "GROUP" and node.node_tree:
            source = node.node_tree
            if source not in groups:
                groups[source] = source.copy()
                bind_source_uv(groups[source], name, groups)
            node.node_tree = groups[source]
        if node.type in {"UVMAP", "NORMAL_MAP"} and not node.uv_map:
            node.uv_map = name
        inputs = []
        if node.type == "TEX_IMAGE" and not node.inputs["Vector"].is_linked:
            inputs.append(node.inputs["Vector"])
        if node.type == "TEX_COORD":
            inputs.extend(link.to_socket for link in node.outputs["UV"].links)
        if inputs and uv_node is None:
            uv_node = tree.nodes.new("ShaderNodeUVMap")
            uv_node.uv_map = name
        for input_socket in inputs:
            tree.links.new(uv_node.outputs["UV"], input_socket)


def cage_geometry(scene, name, target, detail, graph):
    import numpy as np

    cage = scene.objects.get(name)
    if cage is None or cage.type != "MESH" or cage in (target.original, detail):
        raise ValueError("--cage must name a separate mesh copied from the target.")
    cage = cage.evaluated_get(graph)
    mesh = cage.data
    if (len(mesh.vertices) != len(target.data.vertices)
            or len(mesh.polygons) != len(target.data.polygons)
            or any(a.vertices[:] != b.vertices[:]
                   for a, b in zip(mesh.polygons, target.data.polygons))):
        raise ValueError("Cage and target must have matching evaluated topology and face order.")
    positions = np.empty(3 * len(mesh.vertices), dtype=np.float32)
    mesh.vertices.foreach_get("co", positions)
    return positions, cage.matrix_world.copy()


def bake(source_name, folder, size, pixels_per_meter=None, detail_source=None, ray_distance=None,
         cage_name=None, packing="fast"):
    import bpy
    import numpy as np
    from mathutils import Matrix
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from uv_atlas import build_atlas
    from mesh_normals import orient_faces, triangulate_for_tangents, validate_shading

    scene = bpy.context.scene
    original = scene.objects.get(source_name)
    if original is None or original.type != "MESH":
        raise ValueError("Specify a mesh by its full object name.")
    detail = None
    if detail_source is not None:
        detail = scene.objects.get(detail_source)
        if detail is None or detail.type != "MESH" or detail == original:
            raise ValueError("The detail source must name a separate mesh in the scene.")
        if ray_distance is None or not math.isfinite(ray_distance) or ray_distance <= 0:
            raise ValueError("Set --ray-distance to a finite positive projection distance.")
    elif ray_distance is not None:
        raise ValueError("--ray-distance requires --detail-source.")
    elif cage_name is not None:
        raise ValueError("--cage requires --detail-source.")
    graph = bpy.context.evaluated_depsgraph_get()
    evaluated = original.evaluated_get(graph)
    cage_data = cage_geometry(scene, cage_name, evaluated, detail, graph) if cage_name is not None else None
    mesh = bpy.data.meshes.new_from_object(
        evaluated, preserve_all_data_layers=True, depsgraph=graph
    )
    if not mesh.polygons:
        raise ValueError("The mesh has no faces.")
    obj = bpy.data.objects.new(source_name + "-Export", mesh)
    scene.collection.objects.link(obj)
    obj.matrix_world = original.matrix_world.copy()
    orientation = orient_faces(mesh, original.get("front_direction"))
    slots = []
    for i, slot in enumerate(evaluated.material_slots):
        material = slot.material
        if not material or not material.node_tree:
            raise ValueError("Each material slot needs a node-based material.")
        material = material.copy()
        mesh.materials[i] = material
        tree = material.node_tree
        out = next(
            (
                n
                for n in tree.nodes
                if n.type == "OUTPUT_MATERIAL" and n.is_active_output
            ),
            None,
        )
        if not out or not out.inputs["Surface"].is_linked:
            raise ValueError("Missing active material output.")
        shader = out.inputs["Surface"].links[0].from_node
        if shader.type != "BSDF_PRINCIPLED":
            raise ValueError(
                "Connect a Principled BSDF directly to the material output."
            )
        for key, default in (
            ("Transmission Weight", 0),
            ("Alpha", 1),
            ("Coat Weight", 0),
        ):
            if (
                shader.inputs[key].is_linked
                or abs(shader.inputs[key].default_value - default) > 1e-6
            ):
                raise ValueError(
                    f"{material.name}: {key} requires its own export path."
                )
        slots.append((tree, out, shader))
    if not slots:
        raise ValueError("The object has no material.")
    source_uv = next((layer for layer in mesh.uv_layers if layer.active_render), mesh.uv_layers.active)
    if source_uv:
        groups = {}
        for tree, out, shader in slots:
            bind_source_uv(tree, source_uv.name, groups)
    uv_report = build_atlas(obj, size, pixels_per_meter, packing=packing)
    # An edited cage quad may tessellate on the opposite diagonal.
    triangulate_for_tangents(mesh, include_quads=cage_data is not None)
    atlas = mesh.uv_layers[uv_report["layer"]]
    shading = validate_shading(mesh, atlas.name)
    scene.render.engine = "CYCLES"
    scene.cycles.device, scene.cycles.samples = "CPU", 1
    scene.render.bake.use_selected_to_active = False
    scene.render.bake.target = "IMAGE_TEXTURES"
    maps = {}
    for label, socket in (
        ("albedo", "Base Color"),
        ("rauheit", "Roughness"),
        ("metall", "Metallic"),
        ("normal", None),
    ):
        image = bpy.data.images.new(label, size, size, alpha=False)
        image.colorspace_settings.name = "sRGB" if label == "albedo" else "Non-Color"
        # Neutral normal in padding outside the islands.
        if label == "normal":
            image.generated_color = (0.5, 0.5, 1, 1)
        temp_nodes = []
        for tree, out, shader in slots:
            target = tree.nodes.new("ShaderNodeTexImage")
            target.image = image
            tree.nodes.active = target
            emit = None
            if socket:
                emit = tree.nodes.new("ShaderNodeEmission")
                s = shader.inputs[socket]
                if s.is_linked:
                    tree.links.new(s.links[0].from_socket, emit.inputs["Color"])
                else:
                    val = s.default_value
                    emit.inputs["Color"].default_value = (
                        (val, val, val, 1) if isinstance(val, float) else val
                    )
                tree.links.new(emit.outputs[0], out.inputs["Surface"])
            tree.nodes.active = target
            temp_nodes.append((target, emit))
        projection = {}
        if detail is not None and label == "normal":
            # Link a private instance so a hidden sculpt can be used without changing
            # its collection, transforms, modifier stack or material overrides.
            sculpt = detail.copy()
            scene.collection.objects.link(sculpt)
            sculpt.hide_render = sculpt.hide_viewport = sculpt.hide_select = False
            sculpt.select_set(True)
            projection = dict(use_selected_to_active=True, use_cage=False, cage_object="",
                              max_ray_distance=ray_distance, cage_extrusion=ray_distance / 2,
                              normal_r="POS_X", normal_g="POS_Y", normal_b="POS_Z")
            if cage_data is not None:
                # Match ray endpoints after winding correction and triangulation.
                cage_mesh = mesh.copy()
                positions, transform = cage_data
                cage_mesh.vertices.foreach_set("co", positions)
                cage_mesh.update()
                cage = bpy.data.objects.new("Bake cage", cage_mesh)
                scene.collection.objects.link(cage)
                cage.matrix_world = transform
                projection.update(use_cage=True, cage_object=cage.name, cage_extrusion=0)
        result = bpy.ops.object.bake(
            type="EMIT" if socket else "NORMAL",
            uv_layer=atlas.name,
            margin=uv_report["bake_padding_px"],
            normal_space="TANGENT",
            **projection,
        )
        if projection:
            bpy.data.objects.remove(sculpt, do_unlink=True)
            if cage_data is not None:
                bpy.data.objects.remove(cage, do_unlink=True)
                bpy.data.meshes.remove(cage_mesh)
        if "FINISHED" not in result:
            raise RuntimeError(f"Bake failed: {label}")
        for (tree, out, shader), (target, emit) in zip(slots, temp_nodes):
            if emit:
                tree.nodes.remove(emit)
                tree.links.new(shader.outputs[0], out.inputs["Surface"])
            tree.nodes.remove(target)
        maps[label] = image
    packed = bpy.data.images.new("metall-rauheit", size, size, alpha=False)
    packed.colorspace_settings.name = "Non-Color"
    pixels = np.ones((size * size, 4), dtype=np.float32)
    data = np.empty(size * size * 4, dtype=np.float32)
    for channel, label in [(1, "rauheit"), (2, "metall")]:
        maps[label].pixels.foreach_get(data)
        pixels[:, channel] = data.reshape(-1, 4)[:, 0]
    packed.pixels.foreach_set(pixels.ravel())
    packed.update()
    mat = bpy.data.materials.new(source_name + " PBR")
    mat.use_nodes = True
    tree = mat.node_tree
    shader = tree.nodes.get("Principled BSDF")
    for i, (label, image) in enumerate(
        [
            ("albedo", maps["albedo"]),
            ("normal", maps["normal"]),
            ("metall-rauheit", packed),
        ]
    ):
        image.filepath_raw = str(folder / (label + ".png"))
        image.file_format = "PNG"
        image.save()
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.image = image
        tex.location = (-500, 320 - 260 * i)
        if label == "albedo":
            tree.links.new(tex.outputs["Color"], shader.inputs["Base Color"])
        elif label == "normal":
            normal = tree.nodes.new("ShaderNodeNormalMap")
            tree.links.new(tex.outputs["Color"], normal.inputs["Color"])
            tree.links.new(normal.outputs["Normal"], shader.inputs["Normal"])
        else:
            sep = tree.nodes.new("ShaderNodeSeparateColor")
            tree.links.new(tex.outputs["Color"], sep.inputs["Color"])
            tree.links.new(sep.outputs["Green"], shader.inputs["Roughness"])
            tree.links.new(sep.outputs["Blue"], shader.inputs["Metallic"])
    atlas_name = atlas.name
    for name in [uv.name for uv in mesh.uv_layers if uv.name != atlas_name]:
        mesh.uv_layers.remove(mesh.uv_layers[name])
    mesh.materials.clear()
    mesh.materials.append(mat)
    for face in mesh.polygons:
        face.material_index = 0
    # glTF coordinates are meters. Blender's exporter takes the object's world
    # transform as-is, while the importer converts meters back to scene units.
    obj.matrix_world = Matrix.Scale(scene.unit_settings.scale_length, 4) @ obj.matrix_world
    result = bpy.ops.export_scene.gltf(
        filepath=str(folder / "model.glb"),
        export_format="GLB",
        use_selection=True,
        export_tangents=True,
    )
    if "FINISHED" not in result:
        raise RuntimeError("GLB export failed.")
    mesh.calc_loop_triangles()
    (folder / "asset.json").write_text(
        json.dumps(
            {
                "source": source_name,
                **({"detail_source": detail_source, "ray_distance": ray_distance,
                    **({"cage": cage_name} if cage_name is not None else {"ray_offset": ray_distance / 2})}
                   if detail_source is not None else {}),
                "size": size,
                "triangles": len(mesh.loop_triangles),
                "atlas": atlas_name,
                "uv_atlas": uv_report,
                "orientation": orientation,
                "shading": shading,
                "channels": {
                    "albedo": "sRGB",
                    "normal": "Tangentenraum +Y",
                    "metall-rauheit": "G roughness, B metallic",
                },
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blend", type=Path)
    parser.add_argument("object", help="Target mesh supplying the geometry and PBR material.")
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--size", type=int, choices=(64, 128, 256, 512, 1024, 2048, 4096), default=512
    )
    parser.add_argument("--pixels-per-meter", type=float, help="Required atlas texel density in world space.")
    parser.add_argument("--detail-source", help="Separate mesh supplying relief for the tangent normal map.")
    parser.add_argument("--ray-distance", type=float, help="Projection length in Blender units. Default origin: half this distance outside a unit-scale target.")
    parser.add_argument("--cage", help="Aligned copy of the target with locally edited ray origins.")
    parser.add_argument("--packing", choices=("fast", "tight"), default="fast",
                        help="UV island packing: fast bounding boxes (default) or slower, tighter convex hulls.")
    inside = "--" in sys.argv and "bpy" in sys.modules
    a = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if inside else None)
    if inside:
        bake(a.object, a.output, a.size, a.pixels_per_meter, a.detail_source, a.ray_distance, a.cage, a.packing)
        return
    from studio import new_path, run_blender

    dest = new_path(a.output)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix="atlas-") as tmp:
        staged = Path(tmp) / "asset"
        staged.mkdir()
        args = [a.blend, a.object, staged, "--size", a.size, "--packing", a.packing]
        if a.pixels_per_meter is not None:
            args.extend(["--pixels-per-meter", a.pixels_per_meter])
        if a.detail_source is not None:
            args.extend(["--detail-source", a.detail_source])
        if a.ray_distance is not None:
            args.extend(["--ray-distance", a.ray_distance])
        if a.cage is not None:
            args.extend(["--cage", a.cage])
        run_blender("bake_asset.py", args, a.blend)
        staged.rename(dest)


if __name__ == "__main__":
    main()
