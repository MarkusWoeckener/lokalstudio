# Modeling from reference images and dimension records

[Set up PowerShell in your project folder](../../SKILL.md#set-up-the-specialist-examples).

## Multi-view references

1. **Align the views.** Give the front, side and rear views a common baseline and scale. Use a known length or, if the object's size is unknown, the same reference height. Check left and right, pose and viewing direction. For perspective screenshots, [fit a camera to each view](filmwerkstatt.md#align-a-camera-to-a-photograph). For orthographic drawings, [specify the projections directly](passform-engine.md#fit-a-character-to-registered-views).
2. **Choose the governing view for each feature.** On a chair, the front view shows the width of the backrest and the side view shows its tilt. If a mark specifies a correction, use it as the target. If an arrow only points to a location, read the outline from the original. When views disagree, record both observations and explain [which source takes precedence](modellbau.md#source-precedence-in-the-model-plan). Label any assumption where the shape is hidden or the choice of source remains unresolved.
3. **Reserve a check point.** Before fitting, choose a clearly visible point on the feature. Keep it out of both alignment and shape fitting. Then compare the corresponding point on the model with the reference in the same projection. Use an overlay or a check mark in the fit report.
4. **Describe the visible result.** Record the model revision, view, location, direction and size of the discrepancy. For example, “In the side render the top corner of the backrest sits 6 px farther back than in the drawing.” Before approval, use the image comparison and any agreed tolerance to decide whether the feature fits or needs correction.

### Worked example: measure the neck and foot separately

Both practice variants of this storage jar have the same height in the front view. Compare their right edge with the [illustrated front view](../examples/feature-measurement/front.png), cropped from the [reference sheet](storage-jar/reference.png). Both orthographic Blender masks use the jar axis at x = 127.5 px, the baseline at y = 342.5 px and a height of about 334 px. Only the neck and foot were adjusted for this comparison. The right edge of the belly near mid-height was held out of both alignment and correction as an independent check.

- **Neck:** The model edge started 6.5 px too far inward. Widening the neck reduced the inward error to 0.2 px.
- **Foot:** The model edge started 14.1 px too far outward. Narrowing the foot reduced the outward error to 1.3 px.
- **Belly check:** Both versions extend 16.8 px too far outward. The two edited features improved. The belly still differs from the illustration in this view.

These are median distances along short edge segments, measured in pixels of the 256 × 352 px reference crop. Oblique views foreshorten projected lengths, and an indistinct edge makes its position uncertain. These distances do not establish a physical diameter.

Run the three bundled contour plans in PowerShell. The project receives one `measurements.json` per feature under `measurements/`. In each report, `signed_median_px` is positive when the model edge lies too far inward.

~~~powershell
$example = "$skill/references/examples/feature-measurement"
$comparison = 'measurements'
foreach ($part in 'neck', 'foot', 'belly') {
    python -B "$skill/scripts/photo_contour.py" "$example/front.png" "$example/$part.json" "$comparison/$part"
    if ($LASTEXITCODE -ne 0) { throw "Contour measurement failed for $part" }
    Get-Content -Raw -LiteralPath "$comparison/$part/measurements.json"
}
~~~

## Plan the build and measure the finished model

`run_tool.py model-plan` orders your modeling steps by dependency. Each step can record sources, design assumptions, target dimensions and an open visual question. Use the same plan to measure the Blender file later.

~~~powershell
python "$skill/scripts/run_tool.py" model-plan stuhl.json arbeit/planung
python "$skill/scripts/run_tool.py" model-plan stuhl.json arbeit/messung --scene stuhl.blend
~~~

~~~json
{
  "goal": "Model the chair height and backrest profile from the references",
  "sources": {
    "Card": {"file": "masskarte.jpg", "location": "Height entry"},
    "Side": {"file": "seite.png", "location": "Side drawing, backrest profile"},
    "Detail": {"file": "detail.png", "location": "Marked oblique view of backrest"}
  },
  "steps": [
    {"name": "Body", "work": "Set overall height", "sources": ["Card"],
     "measurements": [{"name": "Height", "objects": ["Stuhl"], "direction": [0,0,1],
                "target_cm": 71, "tolerance_cm": 0.1}]},
    {"name": "Backrest", "after": ["Body"], "sources": ["Side", "Detail"],
     "work": "Use the side drawing for tilt because it shows the profile without foreshortening",
     "findings": {"Backrest tilt": {
       "observations": {"Side": "Tilts backward", "Detail": "Appears almost vertical"},
       "source_priority": ["Side", "Detail"]}},
     "assumption": "The hidden cross section is estimated",
     "visual_question": "Where does the reserved upper corner appear relative to the side drawing?"}
  ]
}
~~~

Use the fields shown above. `goal` is the goal, `sources` the sources, `file` the file and `location` the location within it. In `steps`, `work` describes the work and `after` lists prerequisites. For `measurements` (dimensions), enter the scene object names in `objects`, the world direction in `direction`, and the target and tolerance in centimeters in `target_cm` and `tolerance_cm`. Under `findings`, record the source statements in `observations` and their order of precedence in `source_priority`. Use `assumption` for an assumption and `visual_question` for a question to check in the image.

The check projects evaluated mesh vertices onto the chosen world direction and measures the span between the extremes. Multiple objects can contribute to one measurement. It accounts for parent transforms, evaluated modifiers, the selected frame and the scene's length unit. With units set to None, one Blender unit represents one meter. Rotate the measurement direction to match a rotated assembly. Realize Geometry Nodes instances in a working copy before measuring. The text and JSON reports distinguish planned dimensions, measurements and open visual questions. A dimension outside tolerance gives exit code 2. An optional `sha256` on a source entry binds later checks to the same file revision.

## Compare the aligned camera view with the visible outline

For a flat panel, relief background or plane of known scale, [photo alignment](filmwerkstatt.md#align-a-camera-to-a-photograph) accepts four distinct coplanar fit points when the effective focal length in pixels is known. The points must span an area. Reserve at least one independent check point. For a 3D object with unknown focal length, use at least six fit points distributed in three dimensions. With `--max-check-error-px 3`, each check point must fall within 3 px. Choose the limit for the project. If it is exceeded, the report and check render remain available and the command exits with code 2.

~~~powershell
python "$skill/scripts/run_tool.py" photo-mask arbeit/ausrichtung/fotokamera.blend arbeit/ohrmaske --object Ohr --factor 2
python "$skill/scripts/run_tool.py" photo-contour museum.jpg ohrkontur.json arbeit/kantenpruefung
~~~

The mask shows the named object as seen by the active camera. Repeat `--object` (object) to form a combined outline. Geometry in front occludes the target. Select the frame, camera and view layer with `--frame`, `--camera` and `--plane`. The mask treats geometry as opaque and captures a sharp instant. Use a separate comparison that accounts for transparency, lens blur, compositing or cropping when these affect the image. The report records the camera, mask dimensions, visible pixel count and checksums of the scene and mask.

~~~json
{
  "points_px": [[34,21],[31,32],[29,43]],
  "masks": {"Ohr": "arbeit/ohrmaske/maske.png"},
  "acceptance": {"min_fraction": 0.95, "masks": {"Ohr": {"p95_px": 2}}}
}
~~~

Enter `points_px` (points in pixels) on the EXIF-oriented photo. Under `acceptance`, `min_fraction` is the minimum fraction of the traced contour that must have a sufficient image gradient. Under `masks`, `p95_px` limits the 95th percentile of the absolute distance to the mask boundary. You can also set `median_px` or `max_px`. A positive signed median means the photo points lie predominantly outside the model mask. The report separates measurements from the acceptance decision. An undetectable edge or missed target gives exit code 2. For a transparent mask, specify its file and channel as `{"file":"ohr.png","channel":"alpha"}`. Use `photo_sha256` in the plan and `sha256` on a mask to detect swapped images.
