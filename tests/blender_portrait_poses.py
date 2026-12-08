"""Reopen a generated rig, exercise both sliders together and reject a disconnected blink."""
import sys
from pathlib import Path

import bpy
import numpy as np

skill, source, result = map(Path, sys.argv[sys.argv.index("--") + 1:])
sys.path.insert(0, str(skill / "scripts"))
from portrait_pose_checks import _intersections, _rim_touch, _skin_folds, capture_neutral, check_pose
from portrait_eye_surfaces import split_eyes
from portrait_transfer import _coords, _snapshot


def cameras():
    settings = {}
    for view in ("front", "profile", "oblique"):
        camera = bpy.context.scene.objects["Portrait camera " + view]
        settings[view] = (np.array(camera.matrix_world).tolist(), camera.data.type, camera.data.ortho_scale)
    return settings


bpy.ops.wm.open_mainfile(filepath=str(source.resolve(strict=True)))
source_target = bpy.context.scene["portrait_target"]
neutral = capture_neutral(source_target)
split_eyes(source_target, neutral)
source_cameras = cameras()
bpy.ops.wm.open_mainfile(filepath=str(result.resolve(strict=True)))
assert cameras() == source_cameras, "The pose cameras differ from the original portrait cameras."
target = bpy.context.scene["portrait_target"]
modifier = target.modifiers["Portrait expressions"]


def pose(blink, mouth):
    for label, value in (("Close both eyes", blink), ("Open mouth", mouth)):
        identifier = modifier.node_group.interface.items_tree[label].identifier
        getattr(modifier.properties.inputs, identifier).value = value
    target.update_tag()
    with _snapshot(target) as mesh:
        return _coords(mesh)


with _snapshot(target) as saved:
    np.testing.assert_allclose(_coords(saved), neutral["points"], atol=1e-7, rtol=0)
blink = pose(1, 0)
mouth = pose(0, 1)
mix = pose(.5, .5)
np.testing.assert_allclose(mix, (blink + mouth) / 2, atol=1e-7, rtol=0)
for amount in (.25, .5, .75, .95):
    points = pose(amount, amount)
    with _snapshot(target) as mesh:
        mesh.calc_loop_triangles()
        triangles = np.array([face.vertices[:] for face in mesh.loop_triangles])
        polygons = np.array([face.polygon_index for face in mesh.loop_triangles])
        skin = np.array([face.material_index == 0 for face in mesh.loop_triangles])
    for region, (ids, original, _) in neutral["regions"].items():
        local = np.isin(polygons, ids)
        collisions = _intersections(points, triangles[local], polygons[local])
        assert not collisions - original, (amount, region, collisions - original)
        shape = _skin_folds(neutral["points"], points, triangles[local & skin])
        assert not shape["new_skin_foldbacks"] and shape["min_skin_triangle_area_ratio"] >= .05, (amount, region, shape)
pose(0, 0)
try:
    check_pose(target, neutral, lambda points, **_: points, label="eyes-closed")
except ValueError as error:
    assert "separation" in str(error), error
else:
    raise AssertionError("A disconnected blink was accepted with the eyes still open.")

# Distinct vertices can share a physical lid edge. Crossing the other triangle
# through its interior must still be rejected with the same named edge sets.
points = np.array([(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 0), (1, 0, 0), (0, -1, .3)])
a, b = np.arange(3), np.arange(3, 6)
arcs = ({0, 1}, {3, 4})
assert _rim_touch(a, b, points, arcs, 1e-8)
points[3:] = [(0, .2, .1), (1, .2, -.1), (.5, -1, 0)]
assert not _rim_touch(a, b, points, arcs, 1e-8)
print("Verified saved cameras and neutral, blended controls, inactive blink rejection, and touch versus crossing.")
