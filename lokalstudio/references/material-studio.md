# Material and lighting studio

[Set up your project folder](../SKILL.md#set-up-the-specialist-examples).

The tools launch Blender in the background. Save each variant to a separate file.

## Inspect and modify six surfaces

```powershell
python "$skill/scripts/look.py" swatches work/materialstudio.blend
python "$skill/scripts/studio.py" render work/materialstudio.blend work/soft --samples 20
```

The six spheres share the same geometry. From left to right, the upper row shows limestone, oak and bronze. The lower row shows glass, glazed ceramic and painted iron. The white line behind the glass reveals refraction. Edit the materials in Blender or use **File → Append → Material** to bring them into another project.

- **Limestone** (`limestone`) combines two mineral colors with local roughness changes and fine-grained relief.
- **Oak** (`oak`) has procedural grain stretched along one local object axis.
- **Bronze** (`bronze`) combines polished metal with duller green patina. One mask controls color, metallic and roughness.
- **Glass** (`glass`) uses transmission and an index of refraction of 1.48. Model a closed volume to evaluate refraction.
- **Ceramic** (`ceramic`) has a colored body under a clear glaze. The highlight responds separately to glaze roughness.
- **Painted iron** (`painted_iron`) has exposed metal beneath red paint. As with bronze, `--wear` controls the visible distribution of the two layers from 0 to 1. The pattern is procedural. Place documented historical damage and inscriptions using sources for the object.

Apply a material to existing parts with:

```powershell
python "$skill/scripts/look.py" apply work/arch.blend work/bronze.blend --object "Wedge*" --material bronze --wear 0.72
```

`--object` accepts a name or pattern and can be repeated. Here `Wedge*` matches names starting with “Wedge”. The tool copies shared mesh data before replacing every material slot on matching meshes in the new file. To retain separate material regions on a part, assign the material to the intended slot in Blender.

For warm white, satin-finished **alabaster**, use `look.py apply … --material alabaster` or the shared library key `alabaster`. The standalone Blender asset is `templates/materials/alabaster.blend`. Volumetric veining passes through the object. With object scale applied, the material uses meters and a scattering scale of 4.8 mm. It works in Blender without a UV map.

## Portrait materials and catalog keys

Use the catalog keys with `look.py apply` or `run_tool.py material-families assign` (“assign”). The guides describe scale, uses and sources. Catalog keys are English (`web/materials.json`). Each entry lists its legacy keys under `aliases`. [Skin, eyes and hair](portrait-materials.md) · [Reviewed material samples](material-samples.html)

## Use surface photographs and PBR textures

```powershell
python "$skill/scripts/look.py" apply work/arch.blend work/stein.blend --object "Wedge*" --albedo stein/farbe.png --roughness-map stein/rauheit.png --normal-map stein/normale.png --tiling 2
```

Run from the project folder. The mesh needs UV coordinates. The tool reads `--albedo` as sRGB and embeds all images in the new Blender file. For separate grayscale maps use `--roughness-map` and/or `--metal-map`. For a packed ORM texture use the following command. Green supplies roughness, blue supplies metallic, and red (ambient occlusion) is unused. Both workflows read material data and normals as Non-Color.

```powershell
python "$skill/scripts/look.py" apply work/arch.blend work/stein-orm.blend --object "Wedge*" --albedo stein/farbe.png --orm-map stein/orm.png --normal-map stein/normal-dx.png --normal-convention directx
```

Tangent-space normals default to OpenGL (+Y). Use `--normal-convention directx` for −Y maps with either packing. `--tiling` sets repeats per UV unit. Match the UV unwrap to the photograph’s physical scale. Shadows already present in a photograph may appear doubled under another light.

## Turn a surface photograph into a seamless material

```powershell
python "$skill/scripts/material_photo.py" fotos/wall.jpg work/wall-material --width 0.6 --crop 400,300,1800,1800 --neutral 2300,1500,120,120 --neutral-value 0.18
python "$skill/scripts/look.py" apply work/arch.blend work/wall.blend --object "Wedge*" --photo work/wall-material/material.json
```

`--width` is the real width of the crop in meters. The command removes smooth lighting gradients, blends the borders so the tile repeats and writes `color.png`, `material.json`, `preview.png` (the crop next to 2 x 2 tiles) and `material.blend`. The material projects the tile at its real size from object coordinates, so apply the object scale and no UV map is needed. Faces along the object's X axis use the tile height for both directions.

Check the edge step before and after in the output and look at `preview.png`. Mark a gray card or white area with `--neutral` to set the color balance; add `--neutral-value` when its reflectance is known. Without one, the report marks the absolute color as uncertain. The correction keeps the light level at the reference. `--max-correction` (stops, default 1) and `--flatten` (0 to 1) limit how much large color variation is removed; the report warns when much of the crop reaches the limit. `--relief estimate` derives a relief from brightness and labels it as an estimate. Prefer `--height-map` with a tileable height map, for example from a material recipe. Roughness is a constant (`--roughness`).

## Compare material variants on one sheet

```powershell
python "$skill/scripts/material_sheet.py" render work/vase.blend work/vase-materials --object "Vase*" --materials bronze painted_iron --vary wear=0.2,0.5,0.8
python "$skill/scripts/material_sheet.py" apply work/vase-materials/sheet.json E work/vase.blend work/vase-chosen.blend
```

One Blender run renders every variant with the scene's camera, lights and exposure and writes `sheet.png` with a label under each tile, plus `sheet.json`, which maps each label to its settings. Without a scene camera it adds a three-quarter view. `--rig` and `--exposure` set the same studio light or exposure for all tiles. Give variants as `--materials` (one tile each), repeatable `--variant "worn:material=bronze,wear=0.9"` or a JSON list with `--variants`. `--vary` repeats every variant for each value: `wear=…` for bronze and painted iron, `tiling=…` for image variants such as `--variant "brick:albedo=bricks/color.png"`. A variant takes the `look.py apply` settings `material`, `wear`, `albedo`, `roughness_map`, `metal_map`, `orm_map`, `normal_map`, `normal_convention` and `tiling`. `--size` (default 360 px) and `--samples` (default 16, denoised) keep previews quick. `apply` assigns the chosen tile to a copy of the project with `look.py apply`; `--with-light` also copies the sheet's rig and exposure; a rig needs a camera in the project scene.

## Compare lighting

```powershell
python "$skill/scripts/look.py" apply work/materialstudio.blend work/streif.blend --object "Sample-*" --rig raking
python "$skill/scripts/look.py" apply work/materialstudio.blend work/kontur.blend --object "Sample-*" --rig rim
python "$skill/scripts/studio.py" render work/streif.blend work/streif --samples 20
```

`Sample-*` matches the sample meshes. Select `soft` for broad reflections and soft shadows, `raking` to bring out contours from the side, or `rim` to emphasize the silhouette and transparent materials. The rig is positioned relative to the active camera and the extent of the selected meshes. The new file hides the original lights for rendering and uses a studio world. Emissive geometry still contributes. In animated scenes, check the lights and the selection at the frame chosen for comparison.

Embed an equirectangular HDR or EXR panorama as world lighting. The default input color space is Linear Rec.709. For other encodings, pass the creator’s OCIO color space with `--env-space`. Use `--env-rotation` to rotate the panorama around Z and `--env-strength` to scale its brightness. Existing lights remain active if you do not select another rig.

```powershell
python "$skill/scripts/look.py" apply work/materialstudio.blend work/hoflicht.blend --object "Sample-*" --environment licht/hof.exr --env-strength 0.6 --env-rotation 45
```

To isolate exposure, copy the same scene with `--exposure -4`. This keeps the camera and lights in place. [Regional image critique](image-review.md)

## Inspect both faces of a relief

First match a physical landmark shared by the reference and the model, such as a clipped corner, hinge or foot. Record the face, viewing direction and what points up. If a mirrored reproduction or a hidden landmark leaves two plausible assignments, record both and the view needed to resolve them.

In this [plaque design](examples/relief/design.svg), A has a clipped upper right corner and a ring. B has the same corner at upper left and two chevrons. With local +Y up, inspect face A from +Z looking toward −Z, then face B from −Z looking toward +Z. Turning the plaque about its vertical axis puts the corner on the expected side in each view.

For the surface check, these orthographic Cycles renders use the same framing and a light about 16° above the face, from the upper left of each image. Follow the raised edges and their cast shadows, then inspect the flat fields beyond the shadows. On A the ring casts a curved shadow. On B each chevron casts its own angular shadow. The broad fields below and beside the motifs show a gradual change in brightness with no repeated ridges.

![Face A, clipped upper right corner and raised ring on a smooth field](examples/relief/ring.png)

![Face B, clipped upper left corner and two raised chevrons with clear fields below them](examples/relief/chevrons.png)

## Baking and handoff to game engines

```powershell
python "$skill/scripts/bake_asset.py" work/materialstudio.blend Sample-2-oak work/oak-export --size 512
```

The tool takes the static mesh with evaluated modifiers and builds a dedicated UV atlas. Cycles bakes albedo, roughness, metallic and tangent-space normals. The output contains three PNGs and `model.glb` with embedded textures. In the combined map, green stores roughness and blue stores metallic. Import the GLB directly into the target engine.

Modeling and baking compare two layouts on the finished geometry. *Minimum Stretch* uses marked seams. Without seam marks it recovers cuts from existing UV discontinuities, such as the 0/1 wrap of a turned body, checking the render UV before the active editor UV. If neither provides cuts, it derives them from angle projection. *Smart UV Project* supplies the second candidate. Islands receive consistent mean texel density per unit of surface area and space for the bake to extend edge pixels. For example, `--size 1024 --pixels-per-meter 256` requests 256 pixels per meter. With no fixed density the tool fills the available atlas. Islands are packed by their bounding boxes, which takes well under a second. `--packing tight` packs their convex hulls instead: it can fill the atlas a few percent more fully but takes seconds to tens of seconds on dense meshes, so use it when texel density matters more than turnaround. If no bounding-box layout fits, the tool falls back to convex hulls on its own. Baking continues to sample photographs, masks and inscriptions through their source UVs.

`uv_atlas` in the model report or `asset.json` records the packing (`requested` mode, island `shape`, `fallback`, total packing `seconds` and the selected layout’s `occupied_fraction`) and each valid candidate’s area-weighted distortion (1 means angle preserving), relative density variation, occupied fraction and measured minimum island gap in pixels. A single island has no inter-island gap. Collapsed, non-finite, overlapping and out-of-bounds triangles disqualify a layout, as does insufficient padding. Among valid candidates the tool minimizes the sum of excess distortion, density variation and unoccupied fraction. If all candidates fail, the error identifies their reasons. Increase the atlas resolution or reduce the requested density if the islands do not fit.

Use opaque surfaces with a Principled BSDF connected directly to the material output in each slot. Source validation rejects transparency and clearcoat. To represent other properties such as emission, subsurface scattering or anisotropy, use a suitable shader in the target engine. Narrow UV islands and extreme close-ups may need higher atlas resolution.

### Hand off a game mesh for a detailed model

Use this handoff when a finished, detailed model needs a light game, web or real-time version: a sculpt, a boolean-merged or subdivided object, or a collection of parts such as a jar with its handles. Give the detailed source and a game target. The target is a triangle budget, a deviation tolerance in meters, or both. The first command runs in the [storage-jar tutorial](storage-jar/tutorial.md) folder on its `result/jar.blend`. Without `--game-mesh` the tool reduces the source itself. With `--game-mesh` it takes your own low mesh unchanged and runs the same bake, export and report.

```powershell
python "$skill/scripts/game_asset.py" result/jar.blend "Storage jar" jar-game --triangles 1500 --size 256 --size 1024
python "$skill/scripts/game_asset.py" "$skill/references/examples/face-study/face-study.blend" "04 Target - editable cage" work/face-game --triangles 3000 --tolerance 0.003 --regions work/face-regions.json --size 1024
```

The source is a mesh or a collection. For a collection, every rendered surface in it is joined in world space, so curves such as the jar handles count as well. Without a budget, the tool searches for the fewest triangles that meet the tolerance. With both, it stays within the budget and reports whether the tolerance holds. Relief, fillets and fine grooves the game mesh drops are baked from the source into the tangent-space normal map. Color, roughness and metal come from the source material, or a neutral gray if the source has none. The ray distance defaults to three times the measured deviation. Set `--ray-distance` in meters when an opposite wall lies closer. Each `--size` gives one baked folder from the same setup. `--packing tight` selects the slower, tighter UV packing described above.

Regions name the parts that matter most. A box covers a part seen up close in world meters. A silhouette covers the surface seen edge-on from a view direction, within 15°. A region without its own tolerance uses `--tolerance`.

```json
{"regions": [
  {"name": "mouth", "box": [[-0.03, -0.14, 0.16], [0.03, -0.06, 0.2]], "tolerance": 0.001},
  {"name": "profile", "silhouette": [1, 0, 0], "tolerance": 0.002}
]}
```

The output folder holds `report.md`, `report.json`, `comparison.png`, the bake setup `setup.blend` and one folder per texture size with `model.glb` and its PNGs. Read the report in this order:

1. **Result.** A failed check exits with status 1 and keeps the measured report. Each failure names the budget, the overall tolerance or the region.
2. **Triangles.** Counted in each reimported GLB against the budget.
3. **Deviation.** Measured on the reimported GLB in both directions. *Source → game* shows detail that the game mesh lost, such as a rounded edge it cuts across or a part it dropped. *Game → source* shows where the game mesh leaves the surface. One direction alone can hide a problem: a coarse mesh can lie on the source surface and still miss a whole rounded edge. The maximum decides the check. The 95th percentile and the mean show whether it is a local spike or a general offset. A region over its tolerance fails even when the overall figure passes.
4. **Textures.** The file size of each map and GLB for each size. *Difference to source* is the mean RGB difference in each view. The same mesh rendered without its normal map gives the baseline, so a lower figure with the map shows the relief it restores.
   **UV atlas** names the packing mode and island shape, the packing time and the occupied atlas fraction for each size. If a low fraction wastes texels you need, rerun with `--packing tight`.
5. **Comparison.** One row per view (front, side, oblique and a close-up of the first box region) and one column each for the source, every texture size and the game mesh without its normal map. All columns share the cameras and the light. Look at the close-up for the difference between sizes. A ragged fringe along a hard edge or a lip line means the rays found the wrong surface. Shorten `--ray-distance`, add triangles, or give the part a region with its own tolerance.

On the face study, the reduction stops at 2,831 triangles from the 71,312-triangle target and keeps the head within 2.0 mm, inside the 3 mm tolerance. The normal map restores the eyelids, nostrils and ear folds that the bare game mesh loses. The check still fails: the mouth region deviates 1.74 mm against its 1 mm tolerance, and the close-up shows a jagged lip line. Allow more triangles before using this mesh for close-ups of the mouth. The jar collection reduces from 8,676 to under 1,500 triangles, and the baked map smooths the faceted handles.

For a screen-size check, save the active delivery camera, frame and output resolution (including the render percentage) in the project blend. The same handoff then renders opaque masks of the source and each reimport. The measurement uses NumPy and SciPy in the command-line Python (`python -m pip install numpy scipy`). The **Project-camera silhouette** section reports the maximum nearest-edge distance in each direction in output pixels, including edges inside handles. The overlay marks lost surface in blue and added surface in orange. Each numbered opening records whether an enclosed opening overlaps it, its source position is filled, or it connects to the exterior. These measurements supplement the triangle and world-distance checks. A project without an active camera keeps the existing views and reports the missing camera.

### Regenerate a game mesh from the construction plan

If you built the model from a plan with the skill's own builders, regenerate the game mesh from that plan rather than reducing the finished mesh. A reduction spreads triangles evenly and can break flowing shapes. The builder places points only where the shape needs them: a profile keeps points where its curvature changes, and a round section gets as many corners as its size needs. Pass the plan with `--plan`. The result goes through the same bake, export and report as above.

```powershell
python "$skill/scripts/game_asset.py" result/jar.blend "Storage jar" jar-plan-game --plan jar.json --outside 0.0015 --size 512
python "$skill/scripts/game_asset.py" molding/model.blend Molding molding-game --plan molding.json --outside 0.0005
```

These builders can regenerate their parts:

- **Revolved vessel** (storage-jar plan): revolved body with swept handles.
- **Profile sweep** (`profile-sweep` plan): rails, moldings, handles and other sections swept along a path. Plans with trim copies are refused; place ornaments on the game mesh separately.
- **Profile ledge** (`profile-ledge` plan): the subdivision casing. The outside tolerance picks the coarsest subdivision level that stays within it.

Sculpted or freeform sources without a plan stay on the reduction route or need manual retopology. Changes you made by hand after the build are not in the plan either. The regenerated mesh rebuilds what the plan says, and the deviation report shows where the detailed model differs.

Choose the tolerances in meters:

| Flag | What it limits | Default |
| --- | --- | --- |
| `--outside` | Visible deviation on surfaces seen in play. A revolved profile splits it between dropped profile points and ring corners. The lip of a vessel counts as outside. | `--tolerance` |
| `--inside` | Rarely seen surfaces such as the inside of a vessel. Inside corners stay on the drawn surface, so the cavity never widens into the wall. | 4 × outside |
| `--sweep-path` | How far a resampled sweep path may cut across its curve. | half the outside |
| `--section` | How far section corners may leave the drawn section. Round sections of attached parts stay inside their circle. | half the outside |
| `--lead-in` | Length kept in the planned direction at each attachment end. | the section's width |

Start the outside tolerance at about 0.5 % of the object's size and tighten it for close-ups. An attachment end and its lead-in are always kept, so a part enters its host in the planned direction. Parts that the detailed model joins with a boolean simply interpenetrate in the game mesh, and the baked normal map supplies the seam. The tool checks that no attached part reaches through the surface of its host that it must stay behind, such as the inside of a jar. A failure names the part. For example, `--sweep-path 0.03 --lead-in 0.001` straightens the jar handles so that they cut into the cavity: *Part 'Right handle' reaches through the inside surface of 'Jar body'*. The handoff then stops before baking and keeps the report. Lengthen the lead-in or tighten the sweep path.

The report adds a table of the regenerated parts (rings and corners, path points, section corners, subdivision level). It also adds the regions *outside surface* and *inside surface*, each with its own tolerance, a check of the overall dimensions against the outside tolerance, and the deviation of a reduction to the same budget, measured before export.

On the storage jar, 1.5 mm outside and the default 6 mm inside give 1,034 triangles from 8,676, about one eighth. The outside skin stays within 1.20 mm, and the dimensions match to 1.4 mm. A reduction to the same budget deviates 1.94 mm on the outside. The default spends few triangles inside, so its overall figure is worse than the reduction's. Compare the *outside surface* row. With `--inside 0.0015` (1,378 triangles), the regenerated jar holds 1.20 mm overall against 3.04 mm for the reduction.

Regenerate when a plan exists and the shape is revolved or swept with long flowing outlines, especially at low budgets. Reduce when there is no plan, when the detail is sculpted, or when the detailed model was edited by hand after the build.

### Bake an engraving from a separate mesh

Open your project’s blend file and identify the aligned sculpt and game mesh by object name. Pass the game mesh as the positional object and the sculpt after `--detail-source`. Choose a fresh output directory and set the projection length for this pair.

In the [two-sided plate example](examples/relief/engraving.blend), `Plate` supplies the 20 cm outline, square through-hole and opaque material in 324 triangles. The aligned `Engraving` mesh supplies the narrow grooves in 102,240 triangles. Run the bake from your project folder.

```powershell
python "$skill/scripts/bake_asset.py" "$skill/references/examples/relief/engraving.blend" Plate work/plate-export --detail-source Engraving --ray-distance 0.04 --size 1024
```

Cycles uses *Selected to Active* for the tangent-space normal map. Albedo, roughness and metallic still come from the target. Apply the target’s object scale for predictable distances. Rays start half the specified length outside the target and travel inward along its normal. The length is in Blender units. On this plate, 0.04 spans 0.02 on either side of the surface, enough for the 0.011-deep ring groove. The back is 0.092 away. For another asset, cover the deepest groove and highest ridge while keeping the opposite face outside the ray segment. Keep cutouts and silhouette changes in the target geometry.

If that reach picks up a neighboring wall, duplicate the target in place as a projection cage. Move its vertices outward past raised details but keep them inside the gap to the next wall. Keep the evaluated vertex indices, faces and face order identical to the target. Rays start on the cage and point toward the corresponding target surface. Set the distance to reach the groove floor from there. For example, with objects named `Walls`, `Sculpt` and `Projection cage` in your project:

```powershell
python "$skill/scripts/bake_asset.py" channel.blend Walls work/channel-export --detail-source Sculpt --cage "Projection cage" --ray-distance 0.16
```

Reimport `model.glb` and compare both faces under the same raking light. The clipped corner is upper right on the ring side and upper left on the chevron side. Follow each groove across the central UV seam, then check the flat field behind the other face’s motif. The source and the [exported game mesh](examples/relief/engraving.glb) are shown side by side below.

![Two rows in matching raking light. The source is on the left and the reimported GLB on the right. Both show one engraved ring on the front and two chevrons on the back, with the square hole open.](examples/relief/engraving-comparison.jpg)

[Principled BSDF](https://docs.blender.org/manual/en/latest/render/shader_nodes/shader/principled.html) · [Cycles texture baking](https://docs.blender.org/manual/en/latest/render/cycles/baking.html) · [glTF materials](https://docs.blender.org/manual/en/latest/addons/import_export/scene_gltf2.html)

## Compare surface roughness and light

In the example, `surface()` defines the materials and `area()` defines two independent light sources. Roughness controls the spread of reflections. Noise affects only the small-scale surface normals. Change roughness while keeping base color, bump, camera and lighting fixed. For a historical material, compare the documented surface type against a suitable reference photo.

```powershell
python "$skill/scripts/studio.py" example work/matte.blend --roughness 0.85
python "$skill/scripts/studio.py" example work/glossy.blend --roughness 0.18
python "$skill/scripts/studio.py" render work/matte.blend work/matte-render --start 36 --end 36
python "$skill/scripts/studio.py" render work/glossy.blend work/glossy-render --start 36 --end 36
python "$skill/scripts/studio.py" compare work/matte-render/frame-000036.png work/glossy-render/frame-000036.png work/comparison
```

To test the lighting, vary the rotation, area or power of just one light. Use the same view transform. With raking light, inspect the shadow at the joint edge facing away from the light.
