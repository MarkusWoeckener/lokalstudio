# Editable railing

The installed Lokalstudio skill generated [railing.blend](railing.blend) from the project’s [dimensions](railing.json) with the documented `model-builder railing` command. Blender 5.3.0 reopened this file before each measurement. Each edit changed one modifier input and evaluated the mesh without running the generator again.

| Edit from the saved defaults | Measured outer span | Measured post-center intervals, left to right |
| --- | --- | --- |
| Saved defaults | 2.45 m | 4 × 0.60 m |
| Length to 3.20 m | 3.20 m | 5 × 0.60 m, then 0.15 m |
| Post Spacing to 0.80 m | 2.45 m | 3 × 0.80 m |
| Length to 2.46 m | 2.46 m | 3 × 0.60 m, then 0.61 m |
| Post Spacing to 3.00 m | 2.45 m | 2.40 m between the end posts |

In all five cases the outer faces of the end posts were flush with the handrail ends. The top faces of all posts met the handrail underside at 0.95 m. The [measurement script](../../blender_railing.py) checks the evaluated horizontal faces to a tolerance of 0.01 mm. To repeat the check from this folder, run `blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ../../blender_railing.py -- railing.blend`.
