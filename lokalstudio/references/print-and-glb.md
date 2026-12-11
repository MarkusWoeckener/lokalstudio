# Export for 3D printing and check GLB round trips

[Set up your project folder](../SKILL.md#set-up-the-specialist-examples).

## Export parts for 3D printing

Save the visible mesh objects in their assembled positions in the project scene. In `print.json`, give each object's requested outside size in world X, Y, Z order. Set the dimensional tolerance, minimum wall thickness and minimum gap for each mating pair from the project. All values are in millimetres. Omit `joints` for a single part.

```json
{
  "parts": {"Socket": [20, 20, 10], "Pin": [15, 15, 10]},
  "dimension_tolerance_mm": 0.02,
  "min_wall_mm": 1.2,
  "joints": [{"parts": ["Socket", "Pin"], "min_clearance_mm": 0.4}]
}
```

Run this in your project folder with a new output directory.

```powershell
python "$skill/scripts/run_tool.py" model-builder print-export assembly.blend print.json print-output
```

Each binary STL contains one evaluated part at its saved world position. The export converts the scene's unit scale to millimetres. Select millimetres when opening the files in a slicer. The requested dimensions are acceptance limits, so a wrong-size model remains visible in the report.

Open `print-output/findings.json` for the file and SHA-256 of each named part. The tool reimports each STL into an empty project before measuring outside dimensions and checking that every triangle edge has an oppositely wound neighbour. On closed parts it measures the smallest distance along a triangle's inward normal across the overlapping area of an opposing triangle. Pointed edges can taper to zero. An open part has no verified thickness. For joints the report gives the closest surface distance in assembly position, with zero clearance for interference. A failed geometry check keeps the STLs and report and returns exit code 2.

## Verify a GLB by importing it again

The static export computes normal-map tangents on Blender’s tessellation of each N-gon. For deformable N-gons, it checks the tangent frame on an evaluated copy; the GLB keeps the original morph data and the renderer derives tangents from its UVs. See `tangent_export` in the object’s export report.

When a material uses a different normal-map UV basis or its node graph leaves that basis ambiguous, the whole GLB uses runtime tangents. Each material then uses its exported normal texture coordinates. The export report lists the triggering objects and reasons under `tangent_export`.

~~~powershell
python "$skill/scripts/studio.py" asset quelle.blend work/export --prefix Messgerät --glb --views
python "$skill/scripts/run_tool.py" model-builder reimport quelle.blend work/export/modell.glb work/pruefung --object Messgerät
~~~

Repeat `--object` for every expected mesh. The test imports the GLB into an empty Blender scene and compares the object inventory, world origins, triangle count per material, vertex positions in both directions, triangle winding and per-corner UVs. The positional tolerance (`--tolerance`) defaults to 0.00001 Blender units. The check compares actual corner normals in world space and triangle winding within one degree. The report lists the largest matched corner-normal deviations in both directions under `max_ecknormalen_winkel_grad`. The material check compares directly connected Principled base channels, constants and the image contents of supported color, normal and metallic/roughness maps at 8-bit precision. A mismatched channel or an unresolved node network appears in the findings. Exit code 2 means the comparison completed with discrepancies. This checks static geometry at the current frame. Check animation and appearance in the target renderer separately.

### Check the visible side of a region

Add `--region-views views.json` to the reimport command. Each row names the mesh and a sample on its surface. Give the target and observer in Blender world coordinates after placement, in Blender units. Use points inside faces and repeat samples to cover a larger region.

```json
[
  {"region":"upper panel","object":"Panels","target":[0.2,0.2,0],"observer":[0.2,0.2,2]},
  {"region":"end panel","object":"Panels","target":[2,0.2,0.2],"observer":[4,0.2,0.2]}
]
```

In `findings.json`, each `region_views` row gives the world ray direction from observer to target and the first surface that can block the view (single-sided back faces are skipped until the target). A sample passes when that hit belongs to the requested mesh, lies within `--tolerance` of the target, and presents its geometric front face. Findings are `front`, `back`, `occluded` or `missed`. The check treats mesh geometry as opaque and evaluates winding independently of material shading.
