# Model a figure from two views, fit clothing and turn a prop

[Set up PowerShell in your project folder](../../SKILL.md#set-up-the-specialist-examples).

These examples produce editable Blender meshes. Figure and spool dimensions are in meters. Python needs Pillow and NumPy. Blender runs in the background. Choose a fresh output folder for each job.

For custom cross sections, seamless joints, cut grooves, grip mounts, folds on an existing garment or a GLB round trip, see [technical modeling](modellbau.md).

## Build a figure from front and side views

```powershell
python "$skill/scripts/run_tool.py" shape-study templates --output arbeit/vorlagen
python "$skill/scripts/run_tool.py" shape-study figure --front arbeit/vorlagen/front.png --side arbeit/vorlagen/seite.png --height 1.72 --grid 96 --output arbeit/figur
python "$skill/scripts/studio.py" asset arbeit/figur/modell.blend arbeit/kontrolle --prefix Figur --views
```

Generate the practice references with `templates`. For your own figure (`figure`), use two orthographic silhouettes. Match the pixel scale and place the crown and baseline on the same image rows in both views. Image right is +X in the front view and +Y in the side view. Image widths may differ. The default expects a light figure on a dark background. Use `--mask dunkel` for a dark silhouette or `--mask alpha` for a cutout PNG. Register perspective photographs and isolate the figure first. The flags `--side`, `--height` and `--output` select the side view, height and output directory.

The method measures occupied width and depth at each height, connects elliptical sections and smooths the surface. Set the vertical sample count with `--grid`. For both views, `vorlagenvergleich.json` gives the intersection of the projected and target silhouettes divided by their union on the selected grid. The overlays show matching areas in white, missing model area in red and excess model area in green. The same comparison is available numerically in the JSON.

Two silhouettes determine only a rough body shape. They do not resolve musculature, surface details or the depth of occluded limbs. A swapped arm or leg can score well in both silhouettes. Inspect an oblique view to catch such ambiguities. [Silhouettes and viewing directions](https://doi.org/10.1109/34.273735)

## Model a face from project references

For a new static portrait, start in its project folder. Use the person's front view for widths, the profile for the nose and lip projection, and the oblique view to check the turn of the cheeks and jaw. Record which features are visible and where occlusion, perspective or expression make the depth uncertain. Every stage below runs through the skill's commands; do not write project scripts to move the mesh. Show each comparison in chat and run the [multi-view fidelity review](abnahme.md#review-a-model-against-its-references) on it. The [scan study below](#sculpt-and-retopologize-a-static-portrait) illustrates how to inspect the result.

1. Split a sheet into front, profile and oblique images. Register the crown, eye line and base. Use the same physical extent in each view. The profile faces left. A positive oblique angle shows the nose pointing left, with 0° at the front and 90° at the left-facing profile. Reflect a right-facing **profile** and its mask before measuring it. Preserve the handedness of the other views. For perspective photographs, align the cameras first or record the orthographic approximation.
2. Write a project JSON plan. Supply `front`, `profile` and `oblique` as objects such as `{"image":"front.png"}` for a transparent cutout or `{"image":"front.jpg","mask":"front-mask.png"}` for an opaque photograph with a white-on-black silhouette. Paths are relative to the plan. Add the subject's `height_m` (mark an assumed scale), your best estimate of the signed `oblique_degrees`, and an `evidence` object with observations under `nose`, `lips`, `cheeks` and `uncertain_depth`.
3. In `landmarks`, give each named point as **[frontal horizontal position, profile horizontal position, height above base]**. Measure within the tight silhouette rectangle of each image. Left and bottom are 0, right and top are 1. For example, a tip 122 pixels across a 240-pixel front silhouette, 8 pixels across a 215-pixel profile silhouette, and 109 pixels above a 300-pixel baseline is `"nose_tip": [0.508, 0.037, 0.363]`. Measure the actual subject for every entry. Use `nose_root`, `nose_tip`, `nose_wing`, `mouth_corner`, `lip_seam`, `cheek`, `eye_inner`, `eye_outer` and `chin`. For bilateral points use the side on the **right in the frontal image**. The fitter reflects them about the midline. Mark inferred depths explicitly. Supply `upper_lid` and `lower_lid` together at the pupil for the observed lid opening; equal heights keep the eyes closed. Supply `upper_lip` and `lower_lip` at the centre of each lip for its fullness, or at the inner lip edges for an open mouth. Supply `ear` whenever an ear is visible: the front position of the outer rim of the image-right ear, and the profile position and height of the middle of the ear. The build carries each ear of the template there as a whole. The build rejects a landmark that lies outside the subject in the front or profile view.
4. Run the build and inspect `comparison.jpg`. Each row compares front, profile and oblique for one stage.

```powershell
python "$skill/scripts/run_tool.py" shape-study face portrait.json --output portrait-build
```

The build starts with elliptical sections of the measured silhouettes, adapts the licensed anatomical template to the landmarks, and then refines the sculpt and cage together until their outlines follow all three references. `refinement.silhouettes` in `portrait.json` reports the mean outline error of each view before and after. `uncertain_outline` lists the bands the template cannot follow, with the view, image rows, distance and a region hint. Hair, a beard, a collar or a cast edge typically appear there. Name them as uncertain in your reply instead of treating the outline as resolved. The ears keep their shape during the refinement and move only as a whole. Set `"refine": false` to skip the outline refinement. `pose` reports the registration of the references. `pose.oblique` compares the planned oblique angle with the angle whose outline fits the built head best, within 15° of the plan. The build uses the fitted angle and warns when it differs by more than 5°; write the fitted angle into the plan when you agree. `pose.pitch_degrees` compares the eye-to-ear line with the anatomical prior. Beyond 8° the build warns: either the reference head is tilted, or the ear is unusual. Settle this in the profile before you correct eye, nose or chin heights, since a tilted head shifts all of them. Every warning also appears in `warnings` and on the console. The scene contains the blockout, editable project sculpt, base cage, baked Multires target, matched cameras and packed reference images. Judge facial depth on the untextured renders.

### Correct the likeness of any region

Turn each finding from the review or the user into a correction of the region it concerns: `forehead`, `brow`, `eye`, `nose`, `cheek`, `upper_lip`, `lower_lip`, `mouth`, `chin`, `jaw`, `ear`, `cranium` or `neck`. Choose the view that resolves it, for example the profile for nose projection, the front for cheek width or the oblique for the turn of the jaw. In the matched pair, mark the feature on `sculpt-<view>.png` as `model` and the same feature on `reference-<view>.png` as `reference`. Both are `[x, y]` fractions of the 512-pixel image from its top left corner. Add `"symmetric": true` to apply the change to both sides of the face, or `radius_m` to override the region's default reach. An `ear` correction moves the whole ear: its marked points from all views combine into one translation per ear, and the head around it follows within the reported reach. Mark ears on the ear itself, such as the top of the helix or the lobe. A whole-ear move cannot change the ear's size, tilt or rim; sculpt those by hand and run `face-correction`. A profile correction of `forehead`, `nose`, `upper_lip`, `lower_lip`, `mouth` or `chin` acts on the facial midline, with a reach 2.5 times wider across the face, so it needs no `symmetric`. The report marks it `on_midline`.

```json
{"finding": "The nose tip sits too high and does not project enough.",
 "corrections": [{"region": "nose", "view": "profile", "model": [0.088, 0.619], "reference": [0.076, 0.627]}]}
```

```powershell
python "$skill/scripts/run_tool.py" shape-study face-revise portrait-build/portrait.blend --revision nose.json --output portrait-nose
```

The command moves the sculpt, cage and transfer helpers together with a smooth falloff that ends at the region's reach, so each marked point arrives at its reference point. It then transfers only the changed part of the sculpt to the target again. `portrait.json` lists each correction with its displacement and reach, the outline error of every view before and after, the largest target change inside the region and the largest change outside it. The outside value starts one cage edge beyond the reach (`outside_starts_mm_beyond_reach`) and should stay near zero on the face. A correction fades out within 4% of the head height of a planar cast cut, so the cut stays flat. A move larger than a third of the region's reach widens the reach to three times the move. `warnings` names each widened reach and every view whose outline error rose by more than 0.3 mm; the command also prints them. A rising outline error usually means a marked point follows hair, a beard or a shadow. Discard that revision and mark the point on the face itself. `projection.kept_to_avoid_folds` counts target vertices that kept their position because the reprojection would have turned a triangle over. Keep every revision folder, including rejected ones, with its revision file, so the review history stays traceable. Put several corrections from one round into the same file. Show the new comparison and repeat the review until the critics accept the same revision. The same `corrections` list can also go into the build plan.

### Make a portrait blink and open its mouth

Start from the finished `portrait.blend` built by `shape-study face`, including any accepted likeness corrections. The neutral needs visibly open eyes. For a closed-eye source, use an open-eye reference to establish the neutral lid landmarks first.

```powershell
python "$skill/scripts/run_tool.py" shape-study face-poses portrait-build/portrait.blend --output portrait-expressions
```

Open the new `portrait.blend` and select the target. In its **Portrait expressions** modifier, drag **Close both eyes** or **Open mouth** between 0 and 1. Both controls can be keyframed. After Multires, the rig separates the eye surfaces at the named rims so the lids can slide over the eyes. The mouth control opens the modeled oral cavity with the jaw. For later sculpt or projection revisions, run the correction on the original portrait and bind the revised result.

Show `comparison.jpg` in chat. The rows show neutral, eyes closed and mouth open. Each uses the portrait's front, profile and oblique cameras. In `poses.json`, read the rim gaps, intersecting face pairs, distances to the intended sculpt contacts and deviation from the posed detailed surface. The command checks the reopened Blender file before delivering the output.

### Guard the narrow contacts

Wherever two sculpt surfaces nearly touch, a nearest-surface projection can land on the wrong one. The transfer locates these contacts from the named loops on the cage: upper and lower lip at `Mouth - lip rim`, and the upper and lower lid of each eye at `Eye L - rim` and `Eye R - rim`. Each guarded side gets its own source patch (`Portrait source - … only`), a witness group on the transfer mesh and a second Shrinkwrap pass. `projection.guarded` in `portrait.json` reports for every side how many witness vertices the unrestricted pass sent to the opposing surface, how far they missed, and their distance to the intended surface after the restriction. `projection.unguarded` names each side without a resolvable contact and the reason, for example an open eye whose lids do not meet.

On the target, set Multires to level 0 to select the eye and lip rim groups in Edit Mode. On the transfer mesh, select a witness group such as **Upper lip witnesses** or **Eye L - upper lid witnesses**. Disabling its constrain pass reproduces the hit on the opposing surface. Re-enabling it restricts those vertices to their intended surface.

### Transfer an edited sculpt again

After sculpting the project mesh in Blender anywhere on the face, save a project copy without changing its vertex order or topology and run the correction command on it:

```powershell
python "$skill/scripts/run_tool.py" shape-study face-correction portrait-build/portrait.blend --output portrait-recheck
```

It compares the sculpt with its shape at the last transfer, projects only the target vertices near the edited area, and refreshes every guarded patch. The report gives the number of edited sculpt vertices, the reprojected target vertices, the largest change inside that area and outside it. After remeshing the sculpt, or when the edit changes the overall form, add `--full` to rebuild the complete transfer onto the current base cage. A new output directory preserves the previous model and measurements.

## Sculpt and retopologize a static portrait

Open the [worked face in Blender](../examples/face-study/face-study.blend). It opens on the finished target. The six numbered meshes are aligned in world space. In the Outliner, hide the current mesh with its eye icon and show the stage you want. For a render, also switch the camera icons for those meshes. Choose the same Front, Profile or Oblique camera for each stage.

![Four rows show the reference scan, silhouette blockout, sculpt and finished target. In profile the blockout already projects at the nose, but from the front the same ridge reaches both cheeks. The sculpt localizes the bridge, separates the lips and restores the cheek turn.](../examples/face-study/comparison.jpg)

### Read the face from the three views

The reference row shows orthographic renders of Lee Perry-Smith’s scan. To rebuild **02 Silhouette blockout**, use the two supplied masks with the figure command above. The height of 0.33687 m is the scale chosen for this bust.

```powershell
$face = "$skill/references/examples/face-study"
python "$skill/scripts/run_tool.py" shape-study figure --front "$face/front.png" --side "$face/profile.png" --height 0.33687 --grid 96 --output arbeit/gesichtsblock
```

The outline overlap is 98.42% in front and 98.57% in profile. The oblique view still shows a shelf across the middle of the face. On **03 Sculpt**, set both shape keys to zero. Raise **Primary planes** first, then **Lips, lids and creases**. The layers start on the blockout surface and use smoothed positions sampled from the scan. This gives the exercise a known depth reference.

- **Nose.** In front, use the alae to set the base width. In profile, bring the bridge and tip forward. In the oblique view, turn the sidewall back toward the inner eye so the bridge stops at the nose.
- **Lips.** Place the corners and the mouth seam from the front. The profile establishes the projecting upper lip and the recess below the lower lip. The oblique view shows how quickly the volume falls away toward the corners. The closed seam obscures the inner contact surfaces.
- **Cheeks.** Follow the break below the outer eye in the oblique view. Carry the cheekbone outward, then turn the lower cheek back toward the jaw. The frontal shading alone leaves this depth ambiguous.

### Inspect the cage and repeat the transfer

**04 Target** has 2,256 base faces. The cage was built by unsubdividing the scan’s quad layout twice and retaining its anatomical rings. At Multires viewport level 0, enter Edit Mode, deselect all vertices, choose a vertex group and click **Select**. Each lip ring has 24 connected edges. Each eye has a 16-edge lid rim and a 19-edge socket loop. This example preserves the closed-eye, closed-mouth expression of the scan as a static bust.

**05 Transfer** is a mesh copy of the target’s subdivided level 2. Its first Shrinkwrap uses **Nearest Surface Point** on **03 Sculpt**. To reproduce the failure, show **05** alone and disable its second modifier in the viewport. The 19 vertices in **Upper lip witnesses** were deliberately moved toward the opposing surface before projection. In Edit Mode, deselect all, select the witness group and use **Frame Selected**. Look along the mouth seam with X-Ray enabled. Both modifiers show their effect on the edit cage, so the selected vertices follow the switch. A short distance to the whole sculpt can still mean a hit on the lower lip.

Enable the second Shrinkwrap. It acts only on the witness group and uses **06 Source mask**, a connected patch taken from the upper lip. All 19 vertices return to within 0.001 mm of the intended patch, compared with 0.31–1.61 mm in the failed pass. For an eyelid, isolate the intended lid the same way. Around tight folds the transfer also preserves cage positions where projection would turn triangles over.

![Section near the centre of the mouth. The same transfer vertex lands on the lower surface with unrestricted projection and moves back onto the upper surface with the isolated source.](../examples/face-study/lip-section.png)

To repeat the bake, duplicate **05** with both modifiers enabled and convert the duplicate to a mesh. Show **04** again. Select the converted mesh, then Shift-select **04 Target** as the active object in Object Mode. Set its Multires viewport level to 2 and click **Reshape**. The saved target already contains the result. Its level 2 has 35,656 faces. Across its vertices the mean distance to the sculpt fell from 0.378 mm before transfer to 0.0034 mm. The last two rows of the comparison show where the target retains the lip line, nose profile and cheek contour.

The example and illustrations adapt *Infinite, 3D Head Scan* by Lee Perry-Smith. Morgan McGuire and Guedis Cardenas converted the data. Keijiro Takahashi prepared the FBX. [Source](https://github.com/keijiro/InfiniteScan/tree/150b6c46ebb6a011b93ed2e0fee9b612df78281b) · [CC BY 3.0 and original credits](../examples/face-study/License.txt)

## Fit a close-fitting garment

```powershell
python "$skill/scripts/run_tool.py" shape-study garment arbeit/figur/modell.blend --body Figur --lower 0.50 --upper 0.63 --clearance 0.007 --thickness 0.002 --output arbeit/kleidung
python "$skill/scripts/studio.py" asset arbeit/kleidung/modell.blend arbeit/passformbilder --prefix Figur --prefix Kleidungsband --views
```

For `garment` (clothing), name the body with `--body`. Enter the lower and upper limits (`--lower`, `--upper`) as fractions of total height along world Z. The helper cuts a surface band from the evaluated body, keeps the largest connected surface and offsets it along the body normals. Use this to make a broad waist sash on an upright, closed mesh. Offset (`--clearance`) and thickness (`--thickness`) are in meters. A Solidify modifier keeps the thickness editable. The new Blend file contains the original body and the derived garment.

`modellpruefung.json` checks the finished garment against the body surface. A static fit without penetration requires zero overlapping face pairs and a positive minimum signed vertex distance. If the result is `überarbeiten` (revise), adjust the height limits or offset and check again. Arms in contact with the selected band can become part of its connected surface. Recheck collisions after changing the saved pose. [Blender Solidify modifier](https://docs.blender.org/manual/en/latest/modeling/modifiers/generate/solidify.html)

## Turn a dimensioned prop

```powershell
python "$skill/scripts/run_tool.py" shape-study prop --radius 0.04 --height 0.095 --bore 0.01 --output arbeit/spule
python "$skill/scripts/studio.py" asset arbeit/spule/modell.blend arbeit/spulenpruefung --prefix Spule --views --glb
```

The prop (`prop`) is a spool made from a closed radial profile. The profile includes the joins between core and flanges, small bevels and the wall of the through-hole. `--bore` takes the bore **radius**. One UV axis runs around the circumference and the other follows the profile. Adapt the radii and heights at the functional surfaces in `spool()` to make a turned grip or roller. Check the actual diameter, clear opening and edges.

## Automatic topology

For the spool, `--contour-error` specifies the maximum radial error in metres (default 0.0001 m). The radius and chord error determine the segment count. The bevel and bore keep their profile rings. A radius of 40 mm uses 48 segments and 1,536 triangles with at most 0.086 mm radial deviation. The analytical UV layout remains available alongside the measured texture atlas.

In static cross-section modeling plans, `topology` accepts the metre limits `dimension_m`, `silhouette_m` and `surface_m`. Each unspecified limit defaults to 0.1% of the largest dimension. Before UV generation, Lokalstudio checks triangle reduction, openings, sharp features, material boundaries and UV seams. It measures dimensions in world coordinates. It samples surface distance in both directions at vertices, edge midpoints and triangle centres. For silhouettes it compares 64 horizontal and 64 vertical sections of each of three orthographic projections, including openings. The last two measurements are sampled. The report lists candidates and the chosen result.

Figures and garments preserve their existing edge loops, skin weights and shape keys. In a fold plan, set e.g. `"test_frames": [1, 9, 24]` for specific poses. By default, the skill uses the current frame and the start, middle and end of active object, armature and shape-key actions. For each pose it checks evaluated coordinates and collapsed triangles.

## Measurements from the practice build

The practice silhouettes produced a 1.72 m figure. At 96 samples, silhouette overlap was 95.72% at the front and 95.00% at the side. The mesh had 9,152 faces, zero non-manifold edges and zero zero-area polygons. Blender rendered four check views. In the tested pose, the 2 mm garment band had zero intersecting face pairs and a minimum measured clearance of 6.71 mm. The 80 × 80 × 95 mm spool had a bore diameter of 20 mm, 1,152 faces in the earlier fixed 72-segment build and zero non-manifold edges. It was exported as a GLB.
