# Model a figure from two views, fit clothing and turn a prop

[Set up PowerShell in your project folder](../../SKILL.md#set-up-the-specialist-examples).

These examples produce editable Blender meshes. Figure and spool dimensions are in meters. Python needs Pillow and NumPy. Blender runs in the background. Choose a fresh output folder for each job.

For custom cross sections, seamless joints, cut grooves, grip mounts, folds on an existing garment or a GLB round trip, see [technical modeling](modellbau.md).

## Build a figure from front and side views

```powershell
python "$skill/scripts/formstudie.py" vorlagen --ausgabe arbeit/vorlagen
python "$skill/scripts/formstudie.py" figur --front arbeit/vorlagen/front.png --seite arbeit/vorlagen/seite.png --hoehe 1.72 --raster 96 --ausgabe arbeit/figur
python "$skill/scripts/studio.py" asset arbeit/figur/modell.blend arbeit/kontrolle --prefix Figur --views
```

Generate the practice references with `vorlagen`. For your own figure (`figur`), use two orthographic silhouettes. Match the pixel scale and place the crown and baseline on the same image rows in both views. Image right is +X in the front view and +Y in the side view. Image widths may differ. The default expects a light figure on a dark background. Use `--maske dunkel` for a dark silhouette or `--maske alpha` for a cutout PNG. Register perspective photographs and isolate the figure first. The flags `--seite`, `--hoehe` and `--ausgabe` select the side view, height and output directory.

The method measures occupied width and depth at each height, connects elliptical sections and smooths the surface. Set the vertical sample count with `--raster`. For both views, `vorlagenvergleich.json` gives the intersection of the projected and target silhouettes divided by their union on the selected grid. The overlays show matching areas in white, missing model area in red and excess model area in green. The same comparison is available numerically in the JSON.

Two silhouettes determine only a rough body shape. They do not resolve musculature, surface details or the depth of occluded limbs. A swapped arm or leg can score well in both silhouettes. Inspect an oblique view to catch such ambiguities. [Silhouettes and viewing directions](https://doi.org/10.1109/34.273735)

## Fit a close-fitting garment

```powershell
python "$skill/scripts/formstudie.py" kleidung arbeit/figur/modell.blend --koerper Figur --unten 0.50 --oben 0.63 --abstand 0.007 --staerke 0.002 --ausgabe arbeit/kleidung
python "$skill/scripts/studio.py" asset arbeit/kleidung/modell.blend arbeit/passformbilder --prefix Figur --prefix Kleidungsband --views
```

For `kleidung` (clothing), name the body with `--koerper`. Enter the lower and upper limits (`--unten`, `--oben`) as fractions of total height along world Z. The helper cuts a surface band from the evaluated body, keeps the largest connected surface and offsets it along the body normals. Use this to make a broad waist sash on an upright, closed mesh. Offset (`--abstand`) and thickness (`--staerke`) are in meters. A Solidify modifier keeps the thickness editable. The new Blend file contains the original body and the derived garment.

`modellpruefung.json` checks the finished garment against the body surface. A static fit without penetration requires zero overlapping face pairs and a positive minimum signed vertex distance. If the result is `überarbeiten` (revise), adjust the height limits or offset and check again. Arms in contact with the selected band can become part of its connected surface. Recheck collisions after changing the saved pose. [Blender Solidify modifier](https://docs.blender.org/manual/en/latest/modeling/modifiers/generate/solidify.html)

## Turn a dimensioned prop

```powershell
python "$skill/scripts/formstudie.py" requisite --radius 0.04 --hoehe 0.095 --bohrung 0.01 --ausgabe arbeit/spule
python "$skill/scripts/studio.py" asset arbeit/spule/modell.blend arbeit/spulenpruefung --prefix Spule --views --glb
```

The prop (`requisite`) is a spool made from a closed radial profile. The profile includes the joins between core and flanges, small bevels and the wall of the through-hole. `--bohrung` takes the bore **radius**. One UV axis runs around the circumference and the other follows the profile. Adapt the radii and heights at the functional surfaces in `spool()` to make a turned grip or roller. Check the actual diameter, clear opening and edges.

## Automatic topology

For the spool, `--konturfehler` specifies the maximum radial error in metres (default 0.0001 m). The radius and chord error determine the segment count. The bevel and bore keep their profile rings. A radius of 40 mm uses 48 segments and 1,536 triangles with at most 0.086 mm radial deviation. The analytical UV layout remains available alongside the measured texture atlas.

In static cross-section modeling plans, `topologie` accepts the metre limits `mass_m`, `silhouette_m` and `oberflaeche_m`. Each unspecified limit defaults to 0.1% of the largest dimension. Before UV generation, Lokalstudio checks triangle reduction, openings, sharp features, material boundaries and UV seams. It measures dimensions in world coordinates. It samples surface distance in both directions at vertices, edge midpoints and triangle centres. For silhouettes it compares 64 horizontal and 64 vertical sections of each of three orthographic projections, including openings. The last two measurements are sampled. The report lists candidates and the chosen result.

Figures and garments preserve their existing edge loops, skin weights and shape keys. In a fold plan, set e.g. `"pruefframes": [1, 9, 24]` for specific poses. By default, the skill uses the current frame and the start, middle and end of active object, armature and shape-key actions. For each pose it checks evaluated coordinates and collapsed triangles.

## Measurements from the practice build

The practice silhouettes produced a 1.72 m figure. At 96 samples, silhouette overlap was 95.72% at the front and 95.00% at the side. The mesh had 9,152 faces, zero non-manifold edges and zero zero-area polygons. Blender rendered four check views. In the tested pose, the 2 mm garment band had zero intersecting face pairs and a minimum measured clearance of 6.71 mm. The 80 × 80 × 95 mm spool had a bore diameter of 20 mm, 1,152 faces in the earlier fixed 72-segment build and zero non-manifold edges. It was exported as a GLB.
