"""Measure the saved railing after independent modifier edits. Run with Blender -b."""

import math
import sys

import bpy


def check(length, spacing, expected):
    # Reopen for each edit so both cases start with the delivered defaults.
    bpy.ops.wm.open_mainfile(filepath=scene_path)
    obj = bpy.context.scene.objects["Gallery railing"]
    modifier = obj.modifiers["Railing dimensions"]
    for name, value in (("Length", length), ("Post Spacing", spacing)):
        if value is None:
            continue
        key = modifier.node_group.interface.items_tree[name].identifier
        if hasattr(modifier, "properties"):
            getattr(modifier.properties.inputs, key).value = value
        else:
            modifier[key] = value
        obj.update_tag()
    graph = bpy.context.evaluated_depsgraph_get()
    mesh = obj.evaluated_get(graph).data
    # Horizontal faces identify both sides of every joint independently of vertex order.
    faces = []
    for face in mesh.polygons:
        if abs(face.normal.z) > .99:
            corners = [mesh.vertices[i].co for i in face.vertices]
            faces.append((face.normal.z, face.center.z, min(v.x for v in corners),
                          max(v.x for v in corners), min(v.y for v in corners), max(v.y for v in corners)))
    span = 2.45 if length is None else length
    def surfaces(direction, z):
        return sorted(row[2:] for row in faces if row[0] * direction > 0 and abs(row[1] - z) < 1e-5)

    def equal(actual, target):
        assert len(actual) == len(target), (actual, target)
        for face, wanted in zip(actual, target):
            assert all(math.isclose(a, b, abs_tol=1e-5) for a, b in zip(face, wanted)), (face, wanted)

    rail = [(0, span, -.025, .025)]
    equal(surfaces(1, 1), rail)
    equal(surfaces(-1, .95), rail)
    posts = [(x - .025, x + .025, -.025, .025) for x in expected]
    equal(surfaces(-1, 0), posts)
    tops = surfaces(1, .95)
    equal(tops, posts)
    centers = [round((a + b) / 2, 5) for a, b, _, _ in tops]
    print(f"Length {surfaces(1, 1)[0][1]:.3f} m, post centers (m) {centers}, both end joints flush")


scene_path = sys.argv[sys.argv.index("--") + 1]
check(None, None, [.025, .625, 1.225, 1.825, 2.425])
check(3.2, None, [.025, .625, 1.225, 1.825, 2.425, 3.025, 3.175])
check(None, .8, [.025, .825, 1.625, 2.425])
check(2.46, None, [.025, .625, 1.225, 1.825, 2.435])
check(None, 3.0, [.025, 2.425])
