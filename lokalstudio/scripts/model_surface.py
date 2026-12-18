"""Finish an editable model's evaluated surface for texturing and export."""
import bpy

from mesh_normals import orient_faces, validate_shading
from mesh_topology import optimize_static, preserve_deformation
from uv_atlas import build_atlas

ATLAS_KEY = "lokalstudio_generated_atlas"


def _material_uses_layer(obj, name, render_name):
    trees = [s.material.node_tree for s in obj.material_slots if s.material and s.material.node_tree]
    seen = set()
    while trees:
        tree = trees.pop()
        if tree in seen:
            continue
        seen.add(tree)
        for node in tree.nodes:
            if node.type == "GROUP" and node.node_tree:
                trees.append(node.node_tree)
            if node.type in {"UVMAP", "NORMAL_MAP"} and (node.uv_map or render_name) == name:
                return True
            if node.type == "ATTRIBUTE" and node.attribute_name == name:
                return True
            if name == render_name and (
                (node.type == "TEX_IMAGE" and not node.inputs["Vector"].is_linked)
                or (node.type == "TEX_COORD" and node.outputs["UV"].is_linked)
            ):
                return True
    return False


def _discard_reference(reference):
    if not bpy.data.user_map(subset=[reference]).get(reference):
        data = reference.data
        bpy.data.objects.remove(reference)
        if not data.users:
            bpy.data.meshes.remove(data)


def finish_model(obj, *, tolerances=None, front=None, frames=None, size=512, pixels_per_meter=None,
                 packing="fast"):
    """Finish a generated mesh in a background modeling job and return its report."""
    if obj.data.users > 1:
        obj.data = obj.data.copy()
    if obj.data.shape_keys or obj.vertex_groups or obj.modifiers:
        topology = preserve_deformation(obj, frames)
    else:
        topology = optimize_static(obj, tolerances)
    orientation = orient_faces(obj.data, front if front is not None else obj.get("front_direction"))
    return {"topologie": topology, "orientierung": orientation,
            **finish_surface(obj, size, pixels_per_meter, packing)}


def finish_surface(obj, size=512, pixels_per_meter=None, packing="fast"):
    """Generate the atlas after modifiers, keeping their stack and source texture UVs."""
    mesh = obj.data
    original_active = mesh.uv_layers.active
    active_name = original_active.name if original_active else None
    render_name = next((layer.name for layer in mesh.uv_layers if layer.active_render), None)
    owned = mesh.get(ATLAS_KEY)
    if not owned or owned not in mesh.uv_layers or _material_uses_layer(obj, owned, render_name):
        owned = None
    graph = bpy.context.evaluated_depsgraph_get()
    if obj.modifiers or mesh.shape_keys:
        # A bevel can create face corners with no equivalent on the editable cage.
        # A topology-mapped layer on the stack keeps the final UVs and the editable bevel.
        evaluated = bpy.data.meshes.new_from_object(obj.evaluated_get(graph),
                                                    preserve_all_data_layers=True, depsgraph=graph)
        reference = bpy.data.objects.new(obj.name + " · UV", evaluated)
        bpy.context.scene.collection.objects.link(reference)
        reference.matrix_world = obj.matrix_world.copy()
        try:
            atlas = build_atlas(reference, size=size, pixels_per_meter=pixels_per_meter, replace_layer=owned,
                                packing=packing)
            shading = validate_shading(evaluated, atlas["layer"])
        except Exception:
            bpy.data.objects.remove(reference, do_unlink=True)
            bpy.data.meshes.remove(evaluated)
            raise
        # Blender keeps modifier targets as weak references. Persist this one across
        # reloads, outside the scene so it cannot render or enter a scene export.
        reference.use_fake_user = True
        reference[ATLAS_KEY] = atlas["layer"]
        bpy.context.scene.collection.objects.unlink(reference)
        layer = mesh.uv_layers[owned] if owned else mesh.uv_layers.new(name=atlas["layer"], do_init=False)
        mesh.uv_layers.active = layer
        layer.active_render = True
        transfer = next((m for m in obj.modifiers if owned and m.type == "DATA_TRANSFER"
                         and m.object and m.object.get(ATLAS_KEY) == owned
                         and m.layers_uv_select_src == owned), None)
        previous = transfer.object if transfer else None
        if transfer is None:
            transfer = obj.modifiers.new("UV · " + layer.name, "DATA_TRANSFER")
        elif obj.modifiers[-1] != transfer:
            obj.modifiers.move(list(obj.modifiers).index(transfer), len(obj.modifiers) - 1)
        transfer.object = reference
        transfer.use_object_transform = False
        transfer.use_loop_data = True
        transfer.data_types_loops = {"UV"}
        if shading["repaired_normals"]:
            transfer.data_types_loops = {"UV", "CUSTOM_NORMAL"}
        transfer.loop_mapping = "TOPOLOGY"
        transfer.layers_uv_select_src = atlas["layer"]
        transfer.layers_uv_select_dst = "NAME"
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.context.view_layer.update()
        final = obj.evaluated_get(graph).data
        expected = evaluated.uv_layers[atlas["layer"]].data
        actual = final.uv_layers[atlas["layer"]].data
        if len(expected) != len(actual) or any(
            (a.uv - b.uv).length_squared > 1e-12 for a, b in zip(expected, actual)
        ):
            raise ValueError("The evaluated modifier stack did not retain its atlas.")
        if validate_shading(final, atlas["layer"])["repaired_normals"]:
            raise ValueError("The evaluated modifier stack lost corrected corner normals.")
        if previous:
            _discard_reference(previous)
    else:
        atlas = build_atlas(obj, size=size, pixels_per_meter=pixels_per_meter, replace_layer=owned, packing=packing)
        shading = validate_shading(mesh, atlas["layer"])
    # Unqualified image textures and normal maps keep sampling their original layer.
    if active_name:
        mesh.uv_layers.active = mesh.uv_layers[active_name]
    if render_name:
        mesh.uv_layers[render_name].active_render = True
    mesh[ATLAS_KEY] = atlas["layer"]
    bpy.context.view_layer.update()
    return {"uv_atlas": atlas, "shading": shading}
