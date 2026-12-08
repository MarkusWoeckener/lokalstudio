"""Reopen a generated rig, exercise both sliders together and reject a disconnected blink."""
import sys
from pathlib import Path

import bpy
import numpy as np

skill, source, result = map(Path, sys.argv[sys.argv.index("--") + 1:])
sys.path.insert(0, str(skill / "scripts"))
from portrait_pose_checks import capture_neutral, check_pose
from portrait_transfer import _coords, _snapshot

bpy.ops.wm.open_mainfile(filepath=str(source.resolve(strict=True)))
neutral = capture_neutral(bpy.context.scene["portrait_target"])
bpy.ops.wm.open_mainfile(filepath=str(result.resolve(strict=True)))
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
pose(0, 0)
try:
    check_pose(target, neutral, lambda points: points, label="eyes-closed")
except ValueError as error:
    assert "separation" in str(error), error
else:
    raise AssertionError("A disconnected blink was accepted with the eyes still open.")
print("Verified saved neutral, simultaneous half-strength controls and rejection of an inactive blink.")
