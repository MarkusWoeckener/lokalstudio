# Packed material import under raking light

The same UV plane has an asymmetric diagonal groove. A grazing sun lights its broad lower wall and leaves its narrow upper wall dark. The camera, light, mesh and render settings come from one saved scene.

| Separate maps and OpenGL normals | Packed ORM and DirectX normals |
| --- | --- |
| ![A diagonal groove with a broad bright lower wall and a narrow dark upper wall.](separate.png) | ![The same groove with the same bright lower wall and dark upper wall.](packed.png) |

The [regression test](../../blender_packed_material.py) ran from a fresh Windows ZIP installation with Blender 5.3.0. After moving the source textures it reopened both outputs. The embedded Non-Color roughness and metallic channels read 93/255 and 27/255 respectively. The red ORM channel contained a distinct 212/255. Albedo used sRGB.

Across both 128 × 128 renders the largest channel difference was 1/255. The average red values across eight pixels in the middle of each wall were 159.6 on the lower wall and 0.1 on the upper wall in both images. The adjacent flat surface measured 98.0.
