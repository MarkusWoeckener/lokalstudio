"""A straight handrail on regularly spaced square posts with flush end posts."""

import math

import bpy


def build_railing(plan, dest):
    length, spacing, width, height, depth = (
        plan[key] for key in ("length_m", "post_spacing_m", "post_width_m", "post_height_m", "rail_depth_m")
    )
    if not all(type(v) in (float, int) and math.isfinite(v) and v > 0
               for v in (length, spacing, width, height, depth)):
        raise ValueError("Railing dimensions must be positive, finite numbers in meters.")
    if length < 2 * width or spacing < width:
        raise ValueError("Allow room for both end posts and at least one post width per interval.")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    obj = bpy.data.objects.new(plan["name"], bpy.data.meshes.new("Railing"))
    scene.collection.objects.link(obj)
    tree = bpy.data.node_groups.new(obj.name, "GeometryNodeTree")
    tree.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    for name, value, minimum in (("Length", length, 2 * width), ("Post Spacing", spacing, width)):
        socket = tree.interface.new_socket(name=name, in_out="INPUT", socket_type="NodeSocketFloat")
        socket.subtype = "DISTANCE"
        socket.min_value = minimum
        socket.default_value = value

    def node(kind, label, x, y):
        n = tree.nodes.new(kind)
        n.label = label
        n.location = (x, y)
        return n

    def feed(target, value):
        if isinstance(value, bpy.types.NodeSocket):
            tree.links.new(value, target)
        else:
            target.default_value = value

    def math_node(operation, label, x, y, a, b=None):
        n = node("ShaderNodeMath", label, x, y)
        n.operation = operation
        feed(n.inputs[0], a)
        if b is not None:
            feed(n.inputs[1], b)
        return n.outputs[0]

    def vector(label, x, y, x_value, y_value, z_value):
        n = node("ShaderNodeCombineXYZ", label, x, y)
        for target, value in zip(n.inputs, (x_value, y_value, z_value)):
            feed(target, value)
        return n.outputs[0]

    controls = node("NodeGroupInput", "Railing dimensions", 0, 0).outputs
    length, spacing = controls["Length"], controls["Post Spacing"]
    # Reserve the far post's width before counting full center-to-center intervals.
    run = math_node("SUBTRACT", "Room between end posts", 220, 0, length, 2 * width)
    bays = math_node("DIVIDE", "Full intervals", 420, 0, run, spacing)
    whole = math_node("FLOOR", "Whole intervals", 620, 0, bays)
    count = math_node("ADD", "Include first post", 820, 0, whole, 1)
    offset = vector("Post pitch", 820, -200, spacing, 0, 0)
    row = node("GeometryNodeMeshLine", "Regular post centers", 1040, 0)
    feed(row.inputs["Count"], count)
    feed(row.inputs["Start Location"], (width / 2, 0, height / 2))
    feed(row.inputs["Offset"], offset)

    last_x = math_node("SUBTRACT", "Far post center", 620, -460, length, width / 2)
    last_center = vector("End position", 820, -460, last_x, 0, height / 2)
    last = node("GeometryNodeMeshLine", "Far end post", 1040, -360)
    feed(last.inputs["Count"], 1)
    feed(last.inputs["Start Location"], last_center)
    centers = node("GeometryNodeJoinGeometry", "All post centers", 1260, 0)
    for line in (row, last):
        feed(centers.inputs[0], line.outputs["Mesh"])
    post = node("GeometryNodeMeshCube", "Post section and height", 1260, -240)
    feed(post.inputs["Size"], (width, width, height))
    repeat = node("GeometryNodeInstanceOnPoints", "Place posts", 1480, 0)
    feed(repeat.inputs["Points"], centers.outputs[0])
    feed(repeat.inputs["Instance"], post.outputs["Mesh"])
    realize = node("GeometryNodeRealizeInstances", "Post meshes", 1700, 0)
    feed(realize.inputs["Geometry"], repeat.outputs["Instances"])

    rail_size = vector("Handrail dimensions", 820, 620, length, width, depth)
    rail = node("GeometryNodeMeshCube", "Handrail", 1040, 620)
    feed(rail.inputs["Size"], rail_size)
    half = math_node("MULTIPLY", "Half length", 820, 330, length, .5)
    center = vector("Seat on posts", 1040, 330, half, 0, height + depth / 2)
    seat = node("GeometryNodeTransform", "Position handrail", 1480, 620)
    feed(seat.inputs["Geometry"], rail.outputs["Mesh"])
    feed(seat.inputs["Translation"], center)
    joined = node("GeometryNodeJoinGeometry", "Railing", 1920, 350)
    feed(joined.inputs[0], seat.outputs["Geometry"])
    feed(joined.inputs[0], realize.outputs["Geometry"])
    output = node("NodeGroupOutput", "Result", 2140, 350)
    feed(output.inputs["Geometry"], joined.outputs[0])

    obj.modifiers.new("Railing dimensions", "NODES").node_group = tree
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    for area in bpy.context.screen.areas:
        if area.type == "PROPERTIES":
            area.spaces.active.context = "MODIFIER"
    bpy.ops.wm.save_as_mainfile(filepath=str(dest / "modell.blend"), compress=True)
    return {"bestanden": True, "object": obj.name}
