# Material and lighting studio

[Set up your project folder](../SKILL.md#set-up-the-specialist-examples).

The tools launch Blender in the background. Save each variant to a separate file. To bake a finished model into a light mesh for a game engine or the web, use [baking and game handoff](game-handoff.md).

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

## Create a material from a recipe

When no catalog material fits, describe the surface in a short recipe and let the skill generate it. One height structure drives color, relief, roughness and cavity shading, so the maps agree with each other. The command needs NumPy and SciPy (`python -m pip install numpy scipy`); Blender is only needed for the `.blend` file.

```powershell
python "$skill/scripts/run_tool.py" material-recipe list
python "$skill/scripts/run_tool.py" material-recipe new oak work/walnut.json
python "$skill/scripts/run_tool.py" material-recipe check work/walnut.json
python "$skill/scripts/run_tool.py" material-recipe build work/walnut.json work/walnut --size 2048
```

`list` names the bundled recipes: the 18 shared-library materials built from recipes, such as `oak`, `walnut`, `linen`, `wool`, `basalt`, `brass`, `bronze` and `glowing_seam`, plus `granite` and `worn_brass` (metal with scratches, wear and patina). `new` copies one to edit. `check` prints the recipe with every default filled in. An invalid value names its field and allowed range, for example `wood.ring_spacing: 0.2 is outside the allowed range 0.0005 to 0.05 m`. `build` writes a new folder with:

- `NAME-color.png` (sRGB), `NAME-orm.png` (red ambient occlusion, green roughness, blue metallic), `NAME-normal.png` (OpenGL, +Y) and a 16-bit `NAME-height.png`. All maps tile.
- `material.json`: the tile size in meters, the height range in meters, the map names and the full recipe.
- `material.blend`: the material, marked as an asset with packed maps, on a plane of one tile. Skip it with `--maps-only`.
- `preview.png`: 2 × 2 tiles under a raking light. Check the pattern and the tile edges here before you render.

The same recipe and seed give the same maps. `--seed` gives a variant. Every size from 256 to 4096 pixels shows the same pattern; larger sizes add fine detail. A 2048-pixel map takes one to two seconds, so try a recipe at `--size 512` first.

### Use the material

One texture repeat covers one tile in the material's UV space. If your UVs are in meters, repeat the tile `1 / tile_size` times per UV unit: the build prints this number. Apply the maps to named objects with the [PBR texture workflow](#use-surface-photographs-and-pbr-textures):

```powershell
python "$skill/scripts/look.py" apply work/table.blend work/table-walnut.blend --object "Top*" --albedo work/walnut/walnut-color.png --orm-map work/walnut/walnut-orm.png --normal-map work/walnut/walnut-normal.png --tiling 2.5
```

Or append the material from `material.blend` (**File → Append → Material**) and set the scale of its *Tiles per UV unit* mapping node. It exports to glTF without changes. In a three.js page, `await loadRecipeMaterial("walnut/", {metersPerUv: 1})` from `web/materials.js` returns the matching `MeshStandardMaterial`.

### Fit a recipe to a reference photograph

Instead of judging each attempt in a render, let the skill adjust the recipe to a photograph of the surface:

```powershell
python "$skill/scripts/run_tool.py" material-recipe fit work/walnut.json refs/walnut-board.jpg work/walnut-fit --image-width 0.3
python "$skill/scripts/run_tool.py" material-recipe build work/walnut-fit/recipe.json work/walnut-material
```

Use a photo of a flat part of the surface, seen straight on under even light, without the object's outline. The command compares the color distribution and the size, direction and sparsity of the structure on the same physical window, so it tries about 300 variants in 5 to 15 seconds without rendering. `--image-width` gives the width the photo spans in meters and lets the fit change the lengths, such as the ring or thread spacing. Without it, the recipe's lengths stay and the fit estimates the width instead.

The output folder holds `recipe.json` (the adjusted recipe), `report.md` and `report.json`, and `comparison.png` (reference, recipe before, fitted recipe). Read the report in this order:

1. **Result.** *match*, *approximate* or *no match*. *No match* names what still differs, for example a regular pattern of tiles, cobbles or tread plate that the structure cannot produce, and a better recipe would need another structure or hand modeling. Do not present such a result as a match.
2. **Mismatch before and after**, in total and for color, size, direction and pattern.
3. **Turn the material** if the report gives an angle: the reference's structure runs in another direction than the recipe's, so rotate the texture on the object.
4. **Not determined by the image.** A single photo under unknown light does not show roughness, metallic or relief depth, and the seed only places features. The report also names fitted parameters that barely change the mismatch. Take these values from the project's sources, or compare renders under the [raking light rig](#compare-lighting).

### Write a recipe

```json
{
  "name": "denim",
  "structure": "weave",
  "tile_size": 0.05,
  "relief_depth": 0.0003,
  "colors": ["2F4A6E", "1D2F4A"],
  "roughness": [0.75, 0.95],
  "weave": {"thread_spacing": 0.0006, "pattern": "twill", "weft_color": "D9D4C7"},
  "wear": {"amount": 0.3}
}
```

1. Choose the structure closest to the surface: `wood` (growth rings, fibers, pores), `weave` (threads), `stone` (mineral grains, mottling, veins, pits), `metal` (brushing, mottling) or `panel` (a grid of joints or grooves, optionally glowing). Start from the bundled recipe nearest to it.
2. Take the dimensions from the project's sources and give them in meters: ring spacing, thread spacing, grain size. Choose a tile size that holds several of the largest features; one tile repeats across the surface.
3. Give one to four `colors` from light to dark, sampled from a reference under neutral light, and the `roughness` as `[low, high]`. Darker structure (latewood, mica, gaps between threads) takes the darker colors and the higher roughness.
4. Add surface layers if the object shows them: `scratches`, `wear` (polished high points), `dirt` (in cavities), `patina` (crusts in cavities, non-metallic) and `coating` (paint that wears off the high points).
5. Build at 512 pixels, compare `preview.png` with the reference, adjust and build the final size.

| Field | Values | Default |
| --- | --- | --- |
| `name` | lowercase letters, digits, `-`, `_` | required |
| `structure` | `wood`, `weave`, `stone`, `metal`, `panel` | required |
| `tile_size` | 0.01 to 10 m | required |
| `relief_depth` | 0 to 0.02 m, the height of the structure | 0.0005 |
| `colors` | 1 to 4 hex colors, light to dark | required |
| `roughness` | 0 to 1, a number or `[low, high]` | required |
| `metallic`, `seed` | 0 to 1; whole number | 0; 0 |
| `emission` | 0 to 50, strength of an emission map (the panel's glow, otherwise the whole surface) | 0 |
| `wood` | `ring_spacing` 0.0005–0.05 m, `ring_contrast`, `figure`, `pores`, `fiber` 0–1, `pore_size` 0.0001–0.005 m | 0.004, 0.6, 0.4, 0.4, 0.5, 0.0006 |
| `weave` | `thread_spacing` 0.0002–0.02 m, `pattern` `plain`/`twill`/`basket`, `weft_color`, `gap` 0–0.6, `fuzz`, `irregularity` 0–1 | 0.001, plain, none, 0.12, 0.3, 0.3 |
| `stone` | `grain_size` 0.0001–0.02 m, `mottling_size` 0.005–5 m, `speckles`, `veins`, `pits` 0–1, `vein_spacing` 0.005–2 m | 0.001, 0.1, 0.4, 0, 0.2, 0.08 |
| `metal` | `brushing`, `mottling` 0–1, `brush_angle` 0–180° | 0.5, 0.3, 0 |
| `panel` | `panel_size` 0.01–5 m, `aspect` 0.25–4 (height / width), `groove_width` 0.0005–0.05 m, `grain` 0–1, `glow` `none`/`grooves`/`windows`, `window_fraction` 0.1–0.9, `glow_color` | 0.5, 1, 0.006, 0.3, none, 0.5, first color |
| `scratches` | `amount` 0–1, `length` 0.001–1 m, `width` 0.00005–0.002 m, `angle` 0–180° (omit for mixed directions) | 0.3, 0.03, 0.0002 |
| `wear`, `dirt`, `patina` | `amount` 0–1; `dirt.color`; `patina.color`, `patina.roughness` | 0.3; 3A3128; 4E7A62, 0.8 |
| `coating` | `color` (required), `coverage`, `roughness` 0–1 | 0.85, 0.45 |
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
