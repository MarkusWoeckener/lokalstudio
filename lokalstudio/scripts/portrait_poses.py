"""Editable portrait expressions applied after the original Multires displacement."""
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from portrait_blender import render_stages
from portrait_blink import blink_field
from portrait_eye_surfaces import split_eyes
from portrait_mouth import mouth_field, shade_mouth_interior
from portrait_pose_checks import capture_neutral, check_pose
from portrait_transfer import _evaluated, _helpers


def add_controls(target, neutral, fields):
    # Sampling the finished surface keeps the original cage and its displacement
    # grids editable. The same modifier also works at lower inspection levels.
    mesh = _evaluated(target)
    sample = bpy.data.objects.new("Portrait expression samples", mesh)
    target.users_collection[0].objects.link(sample)
    sample.matrix_world = target.matrix_world.copy()
    sample.hide_render = True
    sample.hide_set(True)
    nodes = bpy.data.node_groups.new("Portrait expressions", "GeometryNodeTree")
    nodes.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    nodes.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    sockets = {}
    for name, field in fields.items():
        socket = nodes.interface.new_socket(name=name, in_out="INPUT", socket_type="NodeSocketFloat")
        socket.min_value, socket.max_value = 0, 1
        socket.subtype = "FACTOR"
        sockets[name] = socket.identifier
        attr = mesh.attributes.new(name, "FLOAT_VECTOR", "POINT")
        delta = field(neutral["points"]) - neutral["points"]
        attr.data.foreach_set("vector", delta.astype(np.float32).ravel())
    mesh.update()
    group_in = nodes.nodes.new("NodeGroupInput")
    group_out = nodes.nodes.new("NodeGroupOutput")
    source = nodes.nodes.new("GeometryNodeObjectInfo")
    source.inputs["Object"].default_value = sample
    position = nodes.nodes.new("GeometryNodeInputPosition")
    ocular = nodes.nodes.new("GeometryNodeInputNamedAttribute")
    ocular.data_type = "BOOLEAN"
    ocular.inputs["Name"].default_value = neutral["ocular_attribute"]
    ocular.location = (-260, -380)
    link = nodes.links.new
    offsets = nodes.nodes.new("ShaderNodeVectorMath")
    offsets.operation = "ADD"
    for index, name in enumerate(fields):
        attribute = nodes.nodes.new("GeometryNodeInputNamedAttribute")
        attribute.data_type = "FLOAT_VECTOR"
        attribute.inputs["Name"].default_value = name
        nearest = nodes.nodes.new("GeometryNodeSampleNearestSurface")
        nearest.data_type = "FLOAT_VECTOR"
        link(source.outputs["Geometry"], nearest.inputs["Mesh"])
        link(ocular.outputs["Attribute"], nearest.inputs["Group ID"])
        link(ocular.outputs["Attribute"], nearest.inputs["Sample Group ID"])
        link(position.outputs["Position"], nearest.inputs["Sample Position"])
        link(attribute.outputs["Attribute"], nearest.inputs["Value"])
        scale = nodes.nodes.new("ShaderNodeVectorMath")
        scale.operation = "SCALE"
        link(nearest.outputs["Value"], scale.inputs[0])
        link(group_in.outputs[name], scale.inputs["Scale"])
        link(scale.outputs[0], offsets.inputs[index])
        for column, node in enumerate((attribute, nearest, scale)):
            node.location = (column * 220, -300 * index)
    set_position = nodes.nodes.new("GeometryNodeSetPosition")
    link(group_in.outputs["Geometry"], set_position.inputs["Geometry"])
    link(offsets.outputs[0], set_position.inputs["Offset"])
    link(set_position.outputs["Geometry"], group_out.inputs["Geometry"])
    for node, location in ((group_in, (0, 320)), (source, (-260, 100)), (position, (-260, -200)),
                           (offsets, (660, 0)), (set_position, (880, 150)), (group_out, (1100, 150))):
        node.location = location
    modifier = target.modifiers.new("Portrait expressions", "NODES")
    modifier.node_group = nodes
    return modifier, sockets


def main(output):
    scene = bpy.context.scene
    target = scene.get("portrait_target")
    if target is None:
        raise ValueError("Choose a portrait built by shape-study face.")
    if target.modifiers.get("Portrait expressions"):
        raise ValueError("This portrait already has expression controls. Use the sliders on the target.")
    markers = json.loads(scene["portrait_markers"])
    if "upper_lid" not in markers or markers["upper_lid"][2] <= markers["lower_lid"][2]:
        raise ValueError("The neutral portrait has closed eyes. Build an open-eyed neutral from observed "
                         "upper_lid and lower_lid landmarks before adding a blink.")
    multires, _, _ = _helpers(scene.get("portrait_sculpt"), target)
    if target.data.users > 1:
        target.data = target.data.copy()
    multires.levels = multires.render_levels = multires.total_levels
    shade_mouth_interior(target)
    neutral = capture_neutral(target)
    jaw = mouth_field(neutral)
    jaw_points = jaw(neutral["points"])
    split_eyes(target, neutral)

    def open_mouth(points, ocular=None):
        return jaw_points[neutral["source_ids"]] if points is neutral["points"] else jaw(points)

    fields = {"Close both eyes": blink_field(neutral), "Open mouth": open_mouth}
    modifier, sockets = add_controls(target, neutral, fields)
    modifier_name = modifier.name
    # Save the neutral deliverable first, then exercise the actual serialized rig.
    path = str(output / "portrait.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    bpy.ops.wm.open_mainfile(filepath=path)
    scene = bpy.context.scene
    target = scene["portrait_target"]
    modifier = target.modifiers[modifier_name]
    reports = {}
    for label, active in (("neutral", None), ("eyes-closed", "Close both eyes"), ("mouth-open", "Open mouth")):
        for name, socket in sockets.items():
            getattr(modifier.properties.inputs, socket).value = float(name == active)
        target.update_tag()
        bpy.context.view_layer.update()
        reports[label] = check_pose(target, neutral, fields[active] if active else lambda p, **_: p, label=label)
        render_stages(scene, {label: target}, output)
    (output / "poses.json").write_text(json.dumps(reports, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[sys.argv.index("--") + 1]))
