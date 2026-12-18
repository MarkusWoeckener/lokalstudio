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

## Turn a surface photograph into a seamless material

```powershell
python "$skill/scripts/material_photo.py" fotos/wall.jpg work/wall-material --width 0.6 --crop 400,300,1800,1800 --neutral 2300,1500,120,120 --neutral-value 0.18
python "$skill/scripts/look.py" apply work/arch.blend work/wall.blend --object "Wedge*" --photo work/wall-material/material.json
```

`--width` is the real width of the crop in meters. The command removes smooth lighting gradients, blends the borders so the tile repeats and writes `color.png`, `material.json`, `preview.png` (the crop next to 2 x 2 tiles) and `material.blend`. The material projects the tile at its real size from object coordinates, so apply the object scale and no UV map is needed. Faces along the object's X axis use the tile height for both directions.

Check the edge step before and after in the output and look at `preview.png`. Mark a gray card or white area with `--neutral` to set the color balance; add `--neutral-value` when its reflectance is known. Without one, the report marks the absolute color as uncertain. The correction keeps the light level at the reference. `--max-correction` (stops, default 1) and `--flatten` (0 to 1) limit how much large color variation is removed; the report warns when much of the crop reaches the limit. `--relief estimate` derives a relief from brightness and labels it as an estimate. Prefer `--height-map` with a tileable height map, for example from a material recipe. Roughness is a constant (`--roughness`).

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
