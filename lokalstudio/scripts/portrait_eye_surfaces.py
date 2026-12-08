"""Separate the ocular inserts at the evaluated lid margins, leaving the Multires cage intact."""
import bpy
import numpy as np

from portrait_mouth import enclosed_faces
from portrait_transfer import _coords, _group_ids, _snapshot, _topology


def split_eyes(target, neutral):
    mesh = target.data
    names = ("Eye L - rim", "Eye R - rim")
    rings = [set(_group_ids(target, name)) for name in names]
    border = mesh.attributes.new("Portrait lid margin", "BOOLEAN", "EDGE")
    border.data.foreach_set("value", np.array([any(a in r and b in r for r in rings)
                                              for a, b in (e.vertices for e in mesh.edges)]))
    border_name = border.name
    caps = set.union(*(enclosed_faces(target, name) for name in names))
    flag = mesh.attributes.new("Portrait ocular surface", "BOOLEAN", "FACE")
    flag.data.foreach_set("value", np.array([f.index in caps for f in mesh.polygons]))
    flag_name = flag.name
    mesh.update()

    nodes = bpy.data.node_groups.new("Separate ocular inserts", "GeometryNodeTree")
    for direction in ("INPUT", "OUTPUT"):
        nodes.interface.new_socket(name="Geometry", in_out=direction, socket_type="NodeSocketGeometry")
    node, link = nodes.nodes.new, nodes.links.new
    source, output = node("NodeGroupInput"), node("NodeGroupOutput")
    marker = node("GeometryNodeInputNamedAttribute")
    marker.data_type = "BOOLEAN"
    marker.inputs["Name"].default_value = border_name
    index = node("GeometryNodeInputIndex")
    record = node("GeometryNodeStoreNamedAttribute")
    record.data_type = "INT"
    record.domain = "POINT"
    record.inputs["Name"].default_value = "Portrait transfer index"
    split = node("GeometryNodeSplitEdges")
    link(source.outputs["Geometry"], record.inputs["Geometry"])
    link(index.outputs[0], record.inputs["Value"])
    link(record.outputs["Geometry"], split.inputs["Mesh"])
    link(marker.outputs[0], split.inputs["Selection"])
    link(split.outputs["Mesh"], output.inputs["Geometry"])
    for item, x, y in ((source, 0, 100), (index, 0, -80), (record, 220, 100), (marker, 220, -180),
                       (split, 460, 100), (output, 680, 100)):
        item.location = (x, y)
    modifier = target.modifiers.new("Separate ocular inserts", "NODES")
    modifier.node_group = nodes

    with _snapshot(target) as level:
        ids = np.empty(len(level.vertices), dtype=np.int32)
        level.attributes["Portrait transfer index"].data.foreach_get("value", ids)
        points = _coords(level)
        level.calc_loop_triangles()
        triangles = np.array([f.vertices[:] for f in level.loop_triangles])
        if (not np.array_equal(points, neutral["points"][ids])
                or not np.array_equal(ids[triangles], neutral["triangles"])):
            raise ValueError("Separating the eyes changed the transferred surface.")
        cap_faces = np.array([v.value for v in level.attributes[flag_name].data])
        cap_triangles = np.array([cap_faces[f.polygon_index] for f in level.loop_triangles])
        ocular = np.zeros(len(points), dtype=bool)
        ocular[triangles[cap_triangles]] = True
        if ocular[triangles[~cap_triangles]].any():
            raise ValueError("The ocular inserts are still attached to the lid skin.")
        topology = _topology(level)

    skin_ids = np.flatnonzero(~ocular)
    skin_map = np.full(len(neutral["points"]), -1)
    skin_map[ids[skin_ids]] = skin_ids
    for name in names:
        rim = skin_map[neutral["rings"][name]]
        if (rim < 0).any():
            raise ValueError(f"The exterior skin lost its named loop {name}.")
        neutral["rings"][name] = rim.tolist()
    # A witness exactly on a split margin belongs to both surfaces.
    for name, (original, anchors, width) in neutral["witnesses"].items():
        tracked = np.flatnonzero(np.isin(ids, original))
        order = {index: i for i, index in enumerate(original)}
        neutral["witnesses"][name] = (tracked.tolist(), anchors[[order[ids[i]] for i in tracked]], width)
    cap_ids = np.flatnonzero(ocular)
    twins = [(skin_map[ids[i]], i) for i in cap_ids if skin_map[ids[i]] >= 0]
    neutral.update(points=points, triangles=triangles, topology=topology, source_ids=ids, ocular=ocular,
                   margin_twins=np.array(twins),
                   ocular_attribute=flag_name)
