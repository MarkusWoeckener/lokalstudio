# Fast and tight UV packing compared

[`blender_uv_packing.py`](../../blender_uv_packing.py) builds four models, generates a 1024 px atlas on each with
`packing="fast"` (island bounding boxes) and `packing="tight"` (convex hulls) and checks that the selected layout has
no overlapping triangles, stays inside the atlas and keeps the required island gap. Times are the summed packing time
of both layout candidates (Minimum Stretch and Smart UV Project). Run with Blender 5.3.1 (bpy module, Linux, CPU).

| Model | Triangles | Islands | Fast s | Fast occupied | Tight s | Tight occupied |
| --- | --- | --- | --- | --- | --- | --- |
| Reduced organic head (game mesh) | 9446 | 5 | 0.01 | 36.9% | 14.16 | 43.1% |
| Turned body | 4608 | 3 | 0.01 | 25.0% | 4.32 | 30.9% |
| 300 separate small parts | 3600 | 300 | 0.02 | 7.9% | 1.91 | 7.9% |
| Faceted sphere | 5120 | 13 | 0.01 | 49.3% | 19.96 | 49.3% |

Fast packing was 100 to 2,000 times quicker. On two models it filled the atlas exactly as well. On the organic head
and the turned body, where a few large curved islands dominate, convex hulls used 6 percentage points more of the atlas.
