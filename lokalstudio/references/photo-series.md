# Build a model from a photo series

[Set up your project folder](../SKILL.md#set-up-the-specialist-examples).

Use this route when the project has many overlapping photos of one unchanged subject and photogrammetry software is already installed. For a few separate views, drawings or photos of different states of the subject, [model from the references](model-planning.md#multi-view-references) instead.

~~~powershell
python "$skill/scripts/run_tool.py" photo-series detect
python "$skill/scripts/run_tool.py" photo-series build photos work/scan
python "$skill/scripts/run_tool.py" photo-series finish work/scan work/scan-sized --scale scale.json
python "$skill/scripts/run_tool.py" photo-series finish work/scan-sized work/scan-final --crop -0.3 -0.3 0.01 0.3 0.3 0.6
~~~

`build` needs Python with Pillow and NumPy, and Blender. It leaves the source photos untouched. `finish` reuses the reconstruction and takes seconds, so set the scale and crop there. Keep the folder of the first `build`: later results read its `scan/` folder.

## Supported software

`detect` names what it finds. The tool never installs or downloads anything. If nothing is found, tell the user which software would enable this route and continue with the [existing modeling routes](model-planning.md#multi-view-references) unless they choose to install it.

| System | Choice | State |
| --- | --- | --- |
| Windows | RealityScan | Tested with 2.2. `auto` prefers it. Needs a one-time sign-in in its own window. |
| Windows | COLMAP with OpenMVS | Tested with COLMAP 4.2.1 without CUDA and OpenMVS 2.4.0. Free and open source. |
| Linux | COLMAP with OpenMVS | Same commands, not tested. |
| macOS | COLMAP with OpenMVS | Same commands, not tested. |

RealityScan is found through its Windows installation entry. COLMAP and OpenMVS are found on PATH and in their usual folders. For a portable copy, set `LOKALSTUDIO_REALITYSCAN`, `LOKALSTUDIO_COLMAP` or `LOKALSTUDIO_OPENMVS` to the program or its folder. RealityScan and the comparison renders use a supported graphics card. COLMAP uses one only in a build with CUDA, which `colmap help` shows in its first line. Choose a route with `--software realityscan` or `--software colmap`. If one route leaves photos unplaced, try the other: in a real series of 10 photos of a stone relief, RealityScan placed 8 and COLMAP all 10.

## Photos and coverage

Before building, look through the photos. Remove blurred shots and shots where the subject was moved, changed or covered. The software cannot tell that two photos show different states and blends them into one false outline.

`build` reports how many photos were placed and stops before the slow reconstruction when fewer than 8 photos or less than 80 percent of the series were placed, when photos all around the subject share one camera height, or when many photos have no common horizon. The last case means a false placement. Placement can differ between runs, so repeat the build once or use the other software. Pass its capture advice to the user. `--accept-coverage` continues anyway. Use it only when the user accepts a rough model, and report the failed check.

A wall, relief or piece of terrain photographed from one side is allowed. The report names the sector no photo shows. Surfaces there are missing or guessed.

## Set the scale from a known distance

Without a known distance the report says that the scale is unknown and the longest side becomes 1 unit. Do not quote sizes from such a model.

Mark both ends of a measured distance in two or more photos taken from clearly different positions. Read the pixel positions from the copies in `work/scan/scan/photos`, because lens correction shifts them against the originals. The origin is the top left corner.

~~~json
{"distances": [
  {"name": "Base width", "meters": 0.42,
   "from": {"p01.jpg": [612, 1804], "p05.jpg": [388, 1771]},
   "to":   {"p01.jpg": [1490, 1811], "p05.jpg": [1203, 1856]}}
]}
~~~

Choose a long distance between sharp corners. Add a second one: the report shows how far each deviates from the common scale. Marks that do not meet in one point are refused.

## Review and crop

The output contains `model.blend` with the object `Photo model` and one camera per placed photo, `report.md`, `comparison.png` and the reconstruction in `scan/`.

1. Open `comparison.png`. Each row shows the photo, the textured model and the bare surface from the same camera. The texture comes from the photos and looks right even where the surface is wrong, so judge shape in the last column.
2. Remove the ground, people and other surroundings with `--crop X0 Y0 Z0 X1 Y1 Z1`, in the coordinates of the build you pass. The model stands on Z = 0 and the first photo looks toward +Y. The tool already removes loose fragments below 2 percent of the largest part's surface.
3. Complete the [fidelity review](fidelity-review.md#review-a-model-against-its-references). The `Photo ...` cameras are its matched views. Check the outline in several photos, and name regions that no photo shows, holes and surfaces that look melted.

Plain, glossy, transparent and thin parts reconstruct poorly. Rebuild them in Blender on top of the scan.

## Hand off a game mesh

The model has opaque materials with packed textures and goes straight into the [game-mesh handoff](game-handoff.md#hand-off-a-game-mesh-for-a-detailed-model). Crop first, so the triangle budget is spent on the subject. A deviation tolerance in meters needs a known scale.

~~~powershell
python "$skill/scripts/game_asset.py" work/scan-final/model.blend "Photo model" work/scan-game --triangles 8000 --size 2048
~~~

## Measured results

A rendered head with a well-textured surface and known dimensions, 24 photos at three heights:

| | RealityScan 2.2 | COLMAP 4.2.1 without CUDA, OpenMVS 2.4.0 |
| --- | --- | --- |
| Photos placed | 24 of 24 | 24 of 24 |
| Complete run | 43 s | 2 min 9 s |
| Mean deviation in the face | 0.49 mm | 0.43 mm |
| 95 percent of the face within | 1.00 mm | 0.84 mm |

Twelve photos of the same head from a single height are too few. Repeated RealityScan runs placed them differently, and one run bent the head out of shape. The coverage check stops such a series after about 10 s.
