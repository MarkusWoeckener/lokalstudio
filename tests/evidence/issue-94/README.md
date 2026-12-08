# Moving reflection on a curved backrest

![Frame 3. Above, the bright vertical stripe bends right at the dent. Below, it runs straight through the repaired area. The outer edges coincide.](frame-03.png)

[Play all five matched positions](sweep.gif). The camera looks along the depth of the 560 mm backrest. Both rows use the same orthographic view, temporary silver material and moving white card. The central stripe stays straight above the dent, providing a smooth neighbor in the same shot.

The [fixture](../../blender_dented_backrest.py) uses the project's [curved backrest](../../../lokalstudio/references/examples/assembly-lattice/original.blend). It adds vertical subdivisions to the panel faces and displaces only interior vertices on the front by up to 3 mm. The corrected part restores those vertices and uses a sheared local coordinate system that preserves its world-space surface. This also checks that the review retains the full project transform. Both versions share the same perimeter and material assignments.

The [installed-skill test](../../reflection_sweep.py) ran in background Blender 5.3.0 on Windows. In the 768 × 384 source frames it measures the median horizontal position of bright pixels at rows 125 (smooth) and 192 (dent). In frame 03 the stripe bends right by 31.5 pixels on the dented panel and 0.5 pixels on the corrected panel. The silhouette alpha channels match exactly in all five pairs. Both input files retained their SHA-256 hashes after rendering.

To repeat, run `python tests/reflection_sweep.py "<installed skill folder>" "<new project folder>"` from the repository. The new project contains both editable models and the ten full-resolution PNGs.
