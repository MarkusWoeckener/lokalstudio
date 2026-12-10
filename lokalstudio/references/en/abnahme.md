# Review images and approve models

[Set up PowerShell in your project folder](../../SKILL.md#set-up-the-specialist-examples).

Run the commands locally with Python, Pillow and NumPy. Choose a new output path. Model checks run Blender in the background.

## Review a model against its references

1. **Set up the comparison.** Identify the intended object, appearance and destination from the request and project. For a revision, preserve the editable baseline and target capture and turn each user observation into a check on a named part. Ask only if a decision would materially change the requested scope. Inspect the available sources, tell the user which files and views you used, and [assign each feature to the view that resolves it](modellplanung.md#multi-view-references). Record what is hidden or uncertain. A profile can establish height while concealing a wrong width, front edge or finish.
2. **Show what the cameras see.** For each materially different view used, match direction, scale and framing on identifiable landmarks, then [check an independent feature or outline](modellplanung.md#compare-the-aligned-camera-view-with-the-visible-outline). Post a clearly labeled source/render pair in chat with a full-resolution image the user can open and zoom. Include the view, revision and what the pair shows in text. If perspective, light or an obstruction could explain a discrepancy, obtain a view or lighting comparison that distinguishes the causes before editing. Identify diagnostic images separately.
3. **Get three independent verdicts.** Start a separate image-capable reviewer for each remit: reference fidelity (proportions and silhouette across views), material appearance (color, texture and highlights under the relevant light), and physical plausibility (construction, support or anatomy). Give each the same revision ID, actual source images, matched renders, available target captures and user findings. Have each inspect the images directly and return a verdict with the feature, view and visible evidence. Collect the verdicts before sharing them with the other reviewers. For blind comparisons between revisions, use the [independent review packets](#independent-image-comparison). If a reviewer cannot inspect the images, report that remit as outstanding.
4. **Correct and recheck.** Fix the cause in the editable asset. [Repeat the disputed view](#recheck-a-reported-defect) with the baseline camera and lighting, and check the other governing views for regressions. For a scene delivery, reopen the saved target and capture the placed object under its intended lighting. For an engine, [reimport and verify the actual instance mesh and materials](enginevergleich.md#replace-an-asset-in-a-saved-scene). Label authoring renders, diagnostic views and reloaded target captures by origin.
5. **Report each substantive round in chat.** Show the changed comparisons, including matched before/after pairs for corrections, and connect them to the findings. Give each critic’s verdict and observable evidence, including disagreements, rejections and withdrawn approvals. Reopen a pass contradicted by another view. Repeat correction and review until all three approve the same final revision and the applicable target checks pass. Identify that revision by the delivered file and its checksum, report remaining visible differences or open checks, and record personal acceptance only when the user gives it.

## Recheck a reported defect

1. Open the saved correction and reproduce the disputed image with the original inspection camera. Match frame or pose, focal length, framing, light and output dimensions. For direct [stills from named cameras](filmwerkstatt.md#render-still-variants-and-prepare-a-handoff), use `studio.py views`. If compositing affects the finding, use the production path that created the original. The [production guide](produktion.md) explains how to verify the render's origin.
2. Compare the same location in the original and corrected frames. If occlusion, depth or contact is ambiguous, add a nearby angle that exposes the feature. If the defect persists or the evidence is unclear, keep the finding open and check the next revision with the original camera again.
3. Record a **partial finding** that identifies the feature, the view that resolves it and any outstanding question. Use `round` in the [journal](atelier.md#record-production-decisions) to attach the comparison images and record what is visible. In a [production job](produktionsrunde.md), close the corresponding direction note only when the corrected image resolves it. Give `probe` (test) the note number via `--resolved` (completed).

Once the finding is resolved, generate the agreed full series from that same revision. **Overall approval** requires checking all agreed views and criteria.

### Inspect a surface patch in context

Capture the suspect surface in the assembled scene. Repeat the shot with only the affected asset visible, keeping its transform, camera and lighting fixed. If the patch disappears, restore suspect neighbors one at a time until the patch returns. Confirm the contributor by hiding just that neighbor in the assembly, then inspect a section through both meshes for an intersection or nearly coplanar faces. If the patch persists with all neighboring geometry hidden, check the material assignments and shading on the asset itself.

**Enclosure faceplate.** The assembled view shows a blue rectangle on the right of the ivory plate. The plate viewed alone is uniformly ivory. Hiding only the blue internal bracket in the complete assembly also removes the rectangle while retaining the latch and housing. A section through the box-shaped parts shows the bracket protruded 3 cm beyond the front face. Moving it 14 cm inward leaves 3 cm between the bracket and the back of the plate. The corrected assembly shows a continuous ivory surface at the original location under the same light.

[Assembled](../examples/engine-check/before.png) · [Faceplate alone](../examples/engine-check/faceplate.png) · [Bracket hidden](../examples/engine-check/isolated.png) · [Corrected assembly](../examples/engine-check/after.png) · [Measured clearance](../examples/engine-check/inspection.json) · [Pixel comparison](../examples/engine-check/isolation.json)

If placement is constrained, obtain approval for a move that changes it. Recheck the required clearance in the corrected scene. Along a travel path, test the affected length across the required width and height and record the narrowest clearance or any obstruction against the project requirement.

## Independent image comparison

Register one reference, at least two candidates and the same criteria for each reviewer in a JSON file. Image paths are relative to that file.

```json
{"reference":"Museum.png","candidates":{"Revision 1":"A.png","Correction":"B.png"},"reviewers":["A","B"],"criteria":["Ear outline","Neck material"]}
```

Save the manifest as `comparison.json` beside its images. Prepare the packets first.

~~~powershell
python -B "$skill/scripts/image_review.py" prepare comparison.json round
~~~

Give each reviewer only their own folder (`P01` or `P02`). Keep the mapping and other verdicts private. Each reviewer compares `reference.png` with the anonymous candidate PNGs and edits their own `verdict.json`. Complete every observation:

- For `preferred`, enter the chosen PNG's code without its extension, `equivalent` or `undecidable`.
- For `severity`, choose `minor` for a local defect, `significant` for a clearly visible discrepancy or `critical` for lost function or image.
- In `evidence`, identify the visible feature and its location or frame. Set `blocks_preferred` to `true` if the defect prevents approval of that candidate.

Collect both saved packets in their original folders before evaluating. An incomplete packet stops evaluation. The report lists each reviewer's preference, severity and evidence for each criterion.

~~~powershell
python -B "$skill/scripts/image_review.py" evaluate round report.json
~~~

For a separate frame-sequence check:

~~~powershell
python "$skill/scripts/run_tool.py" image-review sequence bilder fundstellen.json --cut 0025.png
python "$skill/scripts/run_tool.py" image-review sequence film.mp4 alle-frames.json --cut 00000025.png
~~~

Evaluation verifies image checksums, criteria and submitted evidence. Significant or critical disagreement, or an explicitly blocking finding, sets `stop` to `true`. The output retains every individual judgment. For a correction round, anonymize the original and revised images together again. For sequences, present numbered contact sheets with matching timing for parallel comparison. To judge perceived speed, also play the result at the target frame rate.

Review images respect EXIF orientation and transparency. Semitransparent pixels appear on neutral gray (128/255). If the final background matters to the criterion, composite onto that background first. The private mapping and final report include SHA-256 checksums for the original files.

### Automated review of individual revisions

`run_tool.py image-direction panel` starts the local reviewers and can assess a single candidate. This example selects a crop on a stool seat:

```json
{
  "reference":"vorlage.png",
  "candidates":{"Stool":"hocker.png"},
  "reviewers":["Detail reviewer","Shape reviewer"],
  "criteria":["A grid structure is visible on the seat."],
  "panel_rules":{
    "A grid structure is visible on the seat.":{
      "minimum":3,"region":[0.40,0.44,0.23,0.12]
    }
  }
}
```

```powershell
python "$skill/scripts/run_tool.py" image-direction panel pruefplan.json pruefrunde --binding
```

Under `panel_rules` (panel rules), `region` gives left, top, width and height as fractions of the image width and height measured from the top left. The tool rounds the four edges to whole pixels and excludes the right and bottom edges. If the reference framing differs, set its crop independently with `reference_region`. Omitting crops uses the full view. For each criterion, reviewers receive their own description of the reference crop and score each visible candidate crop separately. The review folders retain the actual crops shown. [Convert the crop for a brief or pixel comparison](produktionsrunde.md)

The default minimum score is 3 (clear). Use 2 (partial) or 1 (weak) where the visual goal permits it. Every role must reach the threshold. If every role reaches the threshold, the criterion shows `passed`. If all roles rate the feature too weak, it shows `failed`. Disagreement on the threshold or an unclear answer gives the criterion `recheck`. The `candidates` section gives the required criteria and overall outcome per candidate. The separate `criteria` section records comparative preference. A preferred candidate can still fail a requirement.

`--binding` (enforce the decision) retains the report and exits with code 2 if the decision is blocked or no candidate meets every criterion. A clear decision with at least one suitable candidate gives code 0. Reviewers use the same image model and may share subject-recognition or attribution errors. For measurable requirements, use the [regional pixel comparison](bildkritik.md) or [custom measurement rules](passform-engine.md).

The sequence scan reads files in lexical order, such as 0001.png, 0002.png. For a film, FFmpeg decodes every frame of the first video stream. The scanner compares brightness samples scaled to 128 × 128. It flags unchanged, nearly black or nearly white frames, marked edge loss and unusually large changes in brightness or image content. Mark planned cuts with `--cut` and the first frame of the new shot. Treat flags as locations to inspect. A deliberately still subject can measure like a frozen frame.

See [film review and follow-up](kritikrunden.md) for reviewing cuts and movement, checking CGI indicators and their intended replacements, calibrating roles and comparing correction rounds.

## Review shape against several photographs

```powershell
python "$skill/scripts/run_tool.py" image-review turnaround figur.blend "Figur" rundum --count 8
python "$skill/scripts/run_tool.py" image-review views register.json bericht.json
```

`turnaround` isolates the selected collection and renders evenly spaced horizontal viewpoints from a slight elevation. Evaluated vertices determine the framing. Each direction gets a still and a labeled position on the contact sheet. If the source has no light, add inspection lighting first. `--count` sets the number of views, and `views` evaluates the view register.

```json
{"required":["Front","Profile","Rear"],"views":[{"name":"Front","photo":"front.jpg","render":"front/modell.png","camera":"front/kamera.json","maximum_rms_px":10,"observations":["The neck outline is visible."]}],"conflicts":["The available photos obscure the rear."]}
```

Set the crop and pixel dimensions for each photograph. Fit its camera using separate fit and check points as described in the [film workshop](filmwerkstatt.md#align-a-camera-to-a-photograph), then assign its `kamera.json`. Without a camera file, the view is recorded as a visual comparison. The report shows missing directions, focal length at the search boundary, RMS distance and largest check-point error. The pixel limit applies at the specified resolution. Model shape, camera pose and manual marking all contribute to the error. Hidden depth remains unresolved even when a projection passes.

For current camera files, view evaluation also verifies the SHA-256 checksums of the reference and rendered image. Substituting an image with the same name fails verification. Older camera results remain readable. Their `camera_evidence` entry shows `sha256_verified` for files with checksums and `legacy_without_checksum` for the others. `all_required_camera_sources_verified` tells you whether every required view is bound to those exact images.

`views --binding` exits with code 2 for a missing required view, unsupported pairing, exceeded RMS or stored camera check-point limit, or unresolved register conflict. The measurement report is retained. A mismatch between an existing hash and the file stops evaluation before it creates the report.

## Check clothing, mechanisms, props and game budgets

```powershell
python "$skill/scripts/run_tool.py" image-review sample beispiel
python "$skill/scripts/run_tool.py" image-review model beispiel/pruefmuster.blend beispiel/rezept.json ergebnis.json
```

`sample` creates an example with two modeled, folded fabric layers with open hems and waists, three poses, a two-piece beveled assembly with a flap, and a simplified hand holding a measuring rod. `model` checks it. Use the editable recipe as a complete template for your own assets.

- `assets` selects collections. The check counts each evaluated mesh, curve, text or surface object once. Use `budget` to set maximum triangles, minimum UV layers and the allowed number of triangles with missing or zero-area active UVs. Counts apply to the viewport evaluation at the chosen frames.
- `collisions` checks surface intersections. With `closed_obstacle`, it measures signed vertex distance and the minimum distance between triangle surfaces including their edges. `min_clearance` applies in Blender scene units in every selected pose. The obstacle must be closed with outward-facing normals.
- `stacks` checks modifier types in evaluation order, zero-area triangles and, optionally, consistent orientation and closure of the evaluated geometry. `segments` checks clear openings and joints, and tests control segments expected to hit actual mesh surfaces.
- `alignments` checks distances and axis angles at attached object or Empty origins. Place the attachment points at the physical grips or bearings. Specify the permissible limits in the recipe.

When a limit is exceeded, the process returns an error status and retains the measured JSON. The test covers static or animated clothing in the specified poses. A dynamic simulation between samples needs additional runtime measurements.
