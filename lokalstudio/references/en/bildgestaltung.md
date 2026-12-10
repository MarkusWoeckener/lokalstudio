# Image, space and model

[Set up PowerShell in your project folder](../../SKILL.md#set-up-the-specialist-examples).

## Composition

Before the first shot, decide which detail the viewer should recognize and which visible reference establishes scale. For an arch, a frontal orthographic view shows the curve in outline. An offset perspective camera also reveals the depth of the stones. Save the camera position so you can compare a variant from the same viewpoint. Record the reference, camera position, focal length and any uncertain details separately.

### Three starting points for a look

- **Material board.** Use an orthographic camera, identical sample geometry and the neutral `weich` (soft) lighting setup. Keep the sample size in the frame constant to compare grain, texture, color and reflections.
- **Architecture in raking light.** Place a perspective camera at the documented viewpoint and apply `streiflicht` (raking light) to the facade. With the example’s 36 mm sensor, first compare 35 and 55 mm lenses from the same position. Then use the reference to choose the crop and check whether the shadowed side of the joint is readable. Moving the camera also changes perspective.
- **Transparent close-up.** Place one bright and one dark shape behind the object and use `gegenlicht` (backlighting). The shapes help distinguish refraction from the outline. In Blender’s perspective camera data, enable **Depth of Field** and focus on the front surface. Start by comparing f/2.8 and f/8 with the same lens. The smaller aperture (f/8) extends the depth of field. At the final output size, check that you can see the entire detail under review.

Use the [material studio](materialstudio.md) to apply lighting setups to your own named objects. The [film workshop](filmwerkstatt.md) compares focal lengths on a perspective camera and generates the shot list.

## Materials and light

In the example, `surface()` defines the materials and `area()` defines two independent light sources. Roughness controls the spread of reflections. Noise affects only the small-scale surface normals. Change roughness while keeping base color, bump, camera and lighting fixed. For a historical material, compare the documented surface type against a suitable reference photo.

```powershell
python "$skill/scripts/studio.py" example work/matt.blend --roughness 0.85
python "$skill/scripts/studio.py" example work/glatt.blend --roughness 0.18
python "$skill/scripts/studio.py" render work/matt.blend work/mattbild --start 36 --end 36
python "$skill/scripts/studio.py" render work/glatt.blend work/glattbild --start 36 --end 36
python "$skill/scripts/studio.py" compare work/mattbild/frame-000036.png work/glattbild/frame-000036.png work/vergleich
```

To test the lighting, vary the rotation, area or power of just one light. Use the same view transform. With raking light, inspect the shadow at the joint edge facing away from the light.

## Image critique

`compare` creates a side-by-side view and a readable JSON report. It gives the mean absolute channel difference on a 0–255 scale, mean brightness and the fractions of very dark and very bright pixels. Match camera position for material comparisons. A difference between animation frames only establishes that the image content changed. Check silhouette, contact with neighboring objects, relative size and agreement with the source separately. For each finding give the frame number, location and required correction.

## Atmosphere

`--mist 0.008` adds a bounded volume with scattering. Use `--mist 0` for the same scene in clear air. Limit the volume to the space visible in the shot. Compare foreground and background outlines. If both fade equally, check the position and extent of the volume. For grainy light shafts, compare a small crop at a higher Cycles sample count.

## Environment building

First model walkable surfaces, building masses and the horizon in the intended units. For reconstruction work, use the source floor plan as a reference. From the final camera position, check whether background shapes intersect the subject’s silhouette or give a false impression of scale. Use instances of the same mesh for repeating parts. Keep lighting separate from geometry for variations in weather or time of day.

## Modeling

`scripts/build_arch.py` defines a parametric voussoir (wedge-shaped arch stone) using inner radius, outer radius and angular interval. For your own object, record the dimensions and reference points on the model. Add small bevels once the silhouette and mating faces are correct.

```powershell
python "$skill/scripts/studio.py" asset work/bogen.blend work/modellpruefung --prefix Wedge --prefix Pillar --views --glb
```

The command processes mesh objects in the current scene whose names match the given prefixes (`Wedge` for arch stones and `Pillar` for piers in the example). Scenes built before the English names still match, because the tool also tries the legacy German spellings such as `Keil` and `Pfeiler`, at the saved frame. Omit the prefixes to include all mesh objects. `modell.json` records world-space bounds after modifiers, triangle count, UV layers, materials, open edges and zero-area polygons. Dimensions are in Blender units. `scale_length` records the configured scale factor. Investigate open edges on solid parts. An intentionally open surface may correctly have them.

`--views` writes four orthographic inspection images under neutral lighting. `--glb` writes the selected mesh objects to `modell.glb`. The helper is intended for static meshes. Before engine export, map procedural Blender shading to exportable material channels and textures where needed. For acceptance, inspect the imported model in the target engine for scale, orientation and visible material differences.
