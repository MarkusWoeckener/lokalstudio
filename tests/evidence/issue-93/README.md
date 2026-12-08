# A visible opening at delivery resolution

The [Blender regression](../../blender_game_silhouette.py) cuts a central hole using a render-only Boolean. It bakes, exports and reimports two game meshes. Both use the saved orthographic camera with a horizontal shift of 0.125. The project renders 640 × 360 at 50%, giving 320 × 180 measured pixels.

## Intact opening

The GLB preserves all 5,016 pixels of the source opening. Both maximum contour distances are 0 px.

![Intact ring with a black central opening surrounded by matching grey surface.](preserved.png)

## Closed opening

The simplified GLB fills all 5,016 pixels. Its outer edge still matches the source, so the maximum distance from the GLB contour to the source contour is 0 px. From the source contour to the GLB contour it is 39.446 px. The missing inner edge accounts for the difference.

![The added GLB surface fills the numbered opening in orange. The outer ring remains grey.](closed.png)
