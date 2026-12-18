# Review an image against a reference

[Set up your project folder](../SKILL.md#set-up-the-specialist-examples).

## Compare shapes using a photo or render mask

The [camera views](film-workshop.md#render-still-variants-and-prepare-a-handoff) produce transparent PNGs. For an aligned photo mask of the same dimensions with a white subject on black, run:

```powershell
python "$skill/scripts/run_tool.py" shape-study compare-contours fotomaske.png render.png --reference-mask light --output work/kontur
```

Here `compare-contours` compares outlines, `--reference-mask light` selects a light reference mask and `--output` sets the output folder. For two transparent images omit the mask option. `contours.json` reports missing, extra and shared subject pixels, and their intersection divided by their union. The check image shows missing pixels in red, extra pixels in green and shared pixels in white. The threshold is 128 out of 255. Match perspective, scale and position first. Compare interior features, such as a missing eye inlay, in a separate detail view.

Use `scripts/critique.py` to locate a change from an approved render and identify the image property that changed. It runs locally with Python 3 and Pillow and writes a text report, with optional JSON for all regional measurements. Use the same view, a named subject region and an unchanged control region.

## First comparison

Use two opaque 8-bit images of equal dimensions, from the same camera and with the same color transform. Blender PNGs with fully opaque alpha work. Composite transparent images over the same background first. Deliberately convert higher bit depths or other color spaces before comparing. Measuring different camera positions also measures the camera movement.

```powershell
python "$skill/scripts/critique.py" work/referenz.png work/variante.png
```

The default grid has nine cells. Each finding includes the pixel location, reference and candidate values, difference and tolerance. A small defect can disappear in a cell average. For acceptance, name a region closely surrounding each feature.

```powershell
python "$skill/scripts/critique.py" work/referenz.png work/variante.png --region Bogen:70,26,180,114 --region Kontrollfeld:0,0,30,25 --report work/critique.txt --json work/critique.json
```

Coordinates are left, top, width and height in whole pixels from the upper left. Left plus width and top plus height give the exclusive right and bottom edges. The example needs images at least 250 × 140 px and existing output directories. Explicit regions replace the grid. Exit code 0 means all values are within tolerance, 1 indicates measured differences and 2 indicates invalid input. An intentional lighting change may produce code 1. [Convert the crop for a brief or panel](production-rounds.md)

Use the visible EXIF orientation for coordinates. The JSON report records the SHA-256 checksums of both files. On a repeat run, supply the expected reference and candidate checksums with `--reference-sha256` and `--candidate-sha256` to detect substituted images before comparison.

## What to inspect

- **Composition.** Compare mean brightness and contrast within each region. For a backlit entrance, select the opening and its surround separately. Check whether the transition is still legible and whether the change serves the brief.
- **Realism and detail.** The mean brightness difference between adjacent pixels measures local edge strength. If it falls only in masonry where texture should be visible, compare focus, texture resolution and lighting at that location. Noise or added texture can also increase the value. Check sharpness and material fidelity visually.
- **Technical quality.** Mean absolute RGB difference detects color changes at similar brightness. A sharp rise in nearly black or nearly white pixels warrants inspection for clipped tones. A uniform black or white material may intentionally produce those values.

Record the frame, region, measurement, visible feature and decision. For example, “Frame 36, crown of the arch. Edge strength fell from 3.0 to 1.5. The shadow edge at the second joint from the left has disappeared. Recheck focus with the same camera.” Inspect the image to identify the feature. The measurement alone cannot establish the cause.

## Visual review without an approved reference

1. **Define the task.** Before looking, name a recognizable feature and its position, such as “The top-center sample should show longitudinal wood grain.” For an original design, use the image brief. Leave the material identification open if there is no supporting specification.
2. **Inspect composition.** View the whole image at output size. Can you find the subject and distinguish it from the background? Record an observation at a precise location.
3. **Inspect material and realism.** At native resolution describe grain, edges, reflections and contact with the supporting surface separately. Try a second light if either the light or the material could explain the result. In the sample board, the top-center patch changes from brown stripes to mottled turquoise. The surfaces are visually distinguishable. Glaze composition, layer structure or historical material identity require a material definition or independent evidence.
4. **Inspect technical quality.** Check a bright, a dark and a detailed region for lost detail, noise and jagged edges. For moving shots, compare neighboring frames for flicker. Once an approved frame exists, quantify observations with the regional report.
5. **Decide and close the round.** Record the frame, location, visible feature and failed criterion for each finding. **Blocking** means a required feature is missing or impossible to inspect. **Correction** means the evidence shows a discrepancy with an identifiable remedy. **Note** covers taste or an open interpretation. Address the most consequential supported finding first and repeat the same view. Close the round when the required features pass and all necessary corrections have been checked. Refer unresolved factual questions to the person responsible and record the approved image revision and scope of their decision.

## Tolerances

The defaults are starting points for equally framed views. For a binding comparison, first measure several accepted renders under normal conditions and record project tolerances with the acceptance criterion. Each metric counts separately. One exposure change can trigger four findings.

- `--brightness 12` allows an absolute change in mean brightness of 12 levels on the 0–255 scale. `--contrast 8` allows an absolute change of 8 in the standard deviation on the same scale. These are output pixel values.
- `--edge-percent 35 --edge-floor 0.8` flags an edge-strength change only when it exceeds **both** limits. The absolute floor suppresses large percentage changes on almost uniform reference areas.
- `--difference 12` allows a mean absolute RGB difference of 12 levels per channel and pixel.
- `--clipping 3` allows a three-percentage-point increase in each of the brightness ranges 0–4 and 251–255. An individual color channel can clip without taking brightness outside these bounds.

The JSON includes regions within tolerance. The right and bottom bounds in `box_xyxy` are exclusive. Pillow calculates the pixel statistics and channel differences. [Pillow ImageStat](https://pillow.readthedocs.io/en/stable/reference/ImageStat.html) · [Pillow ImageChops](https://pillow.readthedocs.io/en/stable/reference/ImageChops.html)

## Measured controls

A 320 × 180 render of the included stone arch in Blender 5.3.0 served as the baseline. The following changes were made to the image after rendering so their type and location were known. The test compared the arch region and an unchanged corner.

- An identical copy stayed within tolerance in all nine grid cells.
- A Gaussian blur of radius 4 on the arch reduced local edge strength from 3.03 to 1.54. Only that metric exceeded tolerance.
- Darkening the arch region to 50% reduced its mean brightness from 131.68 to 65.55. The control region stayed within tolerance.
- Filling the arch region with white triggered five differences, including an increase in nearly white pixels. The control stayed within tolerance.

These controls check measurement, localization and exit codes. A new resolution, a moving camera or a conclusion about the geometry needs its own reference.

## Set up direction measurements and local image review

Stay in your project folder for all direction commands. Relative input and output paths belong to that project. Use `$skill` only to read installed tools, templates and bundled references.

To try a direction measurement in a fresh project, copy the practice images and their contour plans together. The plan resolves its masks beside the project copy of the photo.

~~~powershell
Copy-Item -LiteralPath "$skill/references/examples/feature-measurement" -Destination source -Recurse -ErrorAction Stop
python -B "$skill/scripts/photo_contour.py" source/front.png source/neck.json direction/neck
~~~

Read `direction/neck/measurements.json` in your project.

The bundled image reviewer needs Windows x64. It runs llama.cpp and Qwen3-VL-2B-Instruct locally on the CPU. On another Windows machine, run `python "$skill/scripts/run_tool.py" vision-setup --destination PATH` once to install the pinned runtime and both model components with SHA-256 verification. Select the new path with `LOKALSTUDIO_VISION` or `--runtime`. Inference then runs offline. The model weights total about 1.55 GB. [Model and license](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF) · [llama.cpp](https://github.com/ggml-org/llama.cpp)

## Automated review roles

~~~powershell
python "$skill/scripts/run_tool.py" image-direction critique render.png work/kritik
python "$skill/scripts/run_tool.py" image-direction panel blindplan.json work/prüfrunde
~~~

`critique` (single-image critique) takes exactly one image. Separate local model processes assess design, realism and detail. Use `--region 0.3 0.2 0.4 0.6` to review a crop. The three observations in `findings.json` are machine-generated suggestions. Establish historical identity, dimensions and materials from the project’s sources.

The panel uses a [blind review manifest with optional thresholds and crops](fidelity-review.md#automated-review-of-individual-revisions). It compares a reference with one or more candidates. Each role first describes the visible reference feature and then judges the anonymized candidates separately. `round` contains the crops actually shown and the individual evidence. `findings.json` lists passed, failed and recheck criteria per version. With `--binding` (binding), a blocked review round returns exit code 2.

## Check a local photo crop

~~~powershell
python -B "$skill/scripts/photo_contour.py" photo.jpg contour.json results/contour
~~~

Supply `points_px` (guide points in pixels) along the approximate path of the desired feature. Between these points, the tool searches along local normals for a continuous image edge. Optional keys are `search_radius_px` (search radius), `spacing_px` (spacing), `min_gradient` (minimum gradient), `direction` (direction: `both` for both, `light` for light, `dark` for dark) and `masks` (map variant names to registered mask files). White indicates the model surface. Use the same crop and perspective for photo and masks. A higher-resolution mask is supported. Output includes photo points, edge strength, signed distances, median, P95, maximum and a visual check. Close neighbors such as an ear outline and an inlay edge may be confused. Weak edges are flagged.

## Compare two renders

`compare` creates a side-by-side view and a readable JSON report. It gives the mean absolute channel difference on a 0–255 scale, mean brightness and the fractions of very dark and very bright pixels. Match camera position for material comparisons. A difference between animation frames only establishes that the image content changed. Check silhouette, contact with neighboring objects, relative size and agreement with the source separately. For each finding give the frame number, location and required correction.
