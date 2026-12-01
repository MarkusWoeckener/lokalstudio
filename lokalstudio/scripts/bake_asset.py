"""Bake a static opaque Principled asset to a UV atlas and a portable GLB."""

import argparse
import json
from pathlib import Path
import sys
import tempfile


def bake(source_name, folder, size):
    import bpy
    import numpy as np

    scene = bpy.context.scene
    original = scene.objects.get(source_name)
    if original is None or original.type != "MESH":
        raise ValueError("Ein Mesh mit seinem vollständigen Objektnamen angeben.")
    graph = bpy.context.evaluated_depsgraph_get()
    evaluated = original.evaluated_get(graph)
    mesh = bpy.data.meshes.new_from_object(
        evaluated, preserve_all_data_layers=True, depsgraph=graph
    )
    if not mesh.polygons:
        raise ValueError("Mesh enthält keine Flächen.")
    obj = bpy.data.objects.new(source_name + "-Export", mesh)
    scene.collection.objects.link(obj)
    obj.matrix_world = original.matrix_world.copy()
    slots = []
    for i, slot in enumerate(evaluated.material_slots):
        material = slot.material
        if not material or not material.node_tree:
            raise ValueError("Jeder Materialslot braucht ein knotenbasiertes Material.")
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
            raise ValueError("Aktiver Materialausgang fehlt.")
        shader = out.inputs["Surface"].links[0].from_node
        if shader.type != "BSDF_PRINCIPLED":
            raise ValueError(
                "Der Materialausgang muss direkt an einem Principled BSDF hängen."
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
                    f"{material.name}: {key} benötigt einen eigenen Exportpfad."
                )
        slots.append((tree, out, shader))
    if not slots:
        raise ValueError("Das Objekt hat kein Material.")
    source_uv = mesh.uv_layers.active
    # Unqualified UV and Texture Coordinate nodes must keep sampling the original layout.
    if source_uv:
        for tree, out, shader in slots:
            for n in list(tree.nodes):
                if n.type == "UVMAP" and not n.uv_map:
                    n.uv_map = source_uv.name
                if n.type == "NORMAL_MAP" and not n.uv_map:
                    n.uv_map = source_uv.name
                if n.type == "TEX_IMAGE" and not n.inputs["Vector"].is_linked:
                    uv_node = tree.nodes.new("ShaderNodeUVMap")
                    uv_node.uv_map = source_uv.name
                    tree.links.new(uv_node.outputs["UV"], n.inputs["Vector"])
                if n.type == "TEX_COORD" and n.outputs["UV"].is_linked:
                    uv_node = tree.nodes.new("ShaderNodeUVMap")
                    uv_node.uv_map = source_uv.name
                    for link in list(n.outputs["UV"].links):
                        tree.links.new(uv_node.outputs["UV"], link.to_socket)
    atlas = mesh.uv_layers.new(name="Studio-Atlas", do_init=False)
    mesh.uv_layers.active = atlas
    atlas.active_render = True
    for item in scene.objects:
        item.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(island_margin=0.025)
    bpy.ops.object.mode_set(mode="OBJECT")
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
        result = bpy.ops.object.bake(
            type="EMIT" if socket else "NORMAL",
            uv_layer=atlas.name,
            margin=max(2, min(16, size // 64)),
            normal_space="TANGENT",
        )
        if "FINISHED" not in result:
            raise RuntimeError(f"Backen fehlgeschlagen: {label}")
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
    for uv in list(mesh.uv_layers):
        if uv.name != atlas_name:
            mesh.uv_layers.remove(uv)
    mesh.materials.clear()
    mesh.materials.append(mat)
    for face in mesh.polygons:
        face.material_index = 0
    result = bpy.ops.export_scene.gltf(
        filepath=str(folder / "modell.glb"),
        export_format="GLB",
        use_selection=True,
        export_tangents=True,
    )
    if "FINISHED" not in result:
        raise RuntimeError("GLB-Export fehlgeschlagen.")
    mesh.calc_loop_triangles()
    (folder / "asset.json").write_text(
        json.dumps(
            {
                "source": source_name,
                "size": size,
                "triangles": len(mesh.loop_triangles),
                "atlas": atlas_name,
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
    parser.add_argument("object")
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--size", type=int, choices=(64, 128, 256, 512, 1024, 2048, 4096), default=512
    )
    inside = "--" in sys.argv and "bpy" in sys.modules
    a = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if inside else None)
    if inside:
        bake(a.object, a.output, a.size)
        return
    from studio import new_path, run_blender

    dest = new_path(a.output)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix="atlas-") as tmp:
        staged = Path(tmp) / "asset"
        staged.mkdir()
        run_blender(
            "bake_asset.py", [a.blend, a.object, staged, "--size", a.size], a.blend
        )
        staged.rename(dest)


if __name__ == "__main__":
    main()
