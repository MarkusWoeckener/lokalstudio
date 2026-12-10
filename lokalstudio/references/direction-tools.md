# Visual goals, image critique and direction from references

[Set up PowerShell](../SKILL.md#set-up-the-specialist-examples) and stay in your project folder for all direction commands. Relative input and output paths belong to that project. Use `$skill` only to read installed tools, templates and bundled references.

To try a direction measurement in a fresh project, copy the practice images and their contour plans together. The plan resolves its masks beside the project copy of the photo.

~~~powershell
Copy-Item -LiteralPath "$skill/references/examples/feature-measurement" -Destination source -Recurse -ErrorAction Stop
python -B "$skill/scripts/photo_contour.py" source/front.png source/neck.json direction/neck
~~~

Read `direction/neck/measurements.json` in your project.

On Windows, CPU-based image review runs llama.cpp and Qwen3-VL-2B-Instruct locally. On another machine, run `python "$skill/scripts/run_tool.py" vision-setup --destination PATH` once to install the pinned runtime and both model components with SHA-256 verification. Select the new path with `LOKALSTUDIO_VISION` or `--runtime`. Inference then runs offline. The model weights total about 1.55 GB. [Model and license](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF) · [llama.cpp](https://github.com/ggml-org/llama.cpp)

## 00 and 01 · Select designs against visual goals

~~~powershell
python "$skill/scripts/run_tool.py" image-direction design "$skill/templates/atelier/bildziele.json" arbeit/entscheidung tag.png nacht.png
~~~

The goal plan combines weighted measurements of image regions with visual yes/no questions in your own words. Define each region in normalized coordinates as x, y, width and height from the top left. In `goals`, set `metric` or `question` and optionally `weight`. Metrics are `brightness` (brightness), `contrast` (contrast), `edges` (edge signal), `warmth` (warmth), `light_clipping` and `dark_clipping` (light and dark clipping fractions). A weight of 2 counts twice. For each design, the report gives the individual findings and weighted goal attainment and reports a tie if applicable. Interpret the result against the stated goals and verify visual model judgments against the images.

## 01 and 05 · Transfer reference effects to a shot list

~~~powershell
python "$skill/scripts/run_tool.py" image-direction reference-direction referenz.mp4 arbeit/regie --image-analysis
python "$skill/scripts/run_tool.py" film-workshop shot-list arbeit/film --scene kulisse.blend --shots arbeit/regie/shots.json
~~~

The report measures cut times, sustained directional image motion, isolated flashes and continuous brightness changes. It generates corresponding keyframes for light movement and brightness changes. Optional image analysis (`--image-analysis`) extracts a visible design idea per shot with evidence from the actual extracted frame. Set `--base kamera.json` to supply the starting camera name, position, target, lens, focus and exposure (`camera`, `position`, `target`, `lens`, `focus`, `ev`). The default camera is named `Filmkamera`. A pan, a traveling camera and a moving subject can produce similar image motion. Treat the proposed camera keyframes as an editable draft and inspect very brief or similar-looking shots at the reported timestamps.

## 02 · Bake an existing Blender world sky

~~~powershell
python "$skill/scripts/run_tool.py" scene-tools sky eigene-szene.blend arbeit/himmel --width 1024 --frame 36
~~~

At the selected frame (`--frame`), the command evaluates the active world with a 360° camera and writes a linear, 32-bit EXR with a 2:1 aspect ratio. `--width` is the output width. Objects, compositing and the sequencer are disabled for the background pass. The resulting orientation can be reused as an equirectangular environment texture. Camera-independent light paths and reflection variants from a direction-dependent world shader may require separate settings.

## 05 · Check motion before rendering

~~~powershell
python "$skill/scripts/run_tool.py" scene-tools motion eigene-szene.blend bewegungsplan.json arbeit/vorpruefung
~~~

This plan checks frames `start` (from) through `end` (to). `objects` lists object names, `cuts` lists cuts and `rules` contains rules for `@kamera` (the camera) and each named object. `Wagen` is the example scene’s cart.

~~~json
{"start":1,"end":48,"objects":["Wagen"],"cuts":[25],"rules":{"@kamera":{"min_travel_m":0.3},"Wagen":{"max_image_step_px":20,"in_frame":true,"min_rotation_degrees":5}}}
~~~

At every frame, the tool reads evaluated world transforms, the active camera and the projections of the chosen object origins. Camera markers and additional declared cuts divide the sequence for jump detection. Rules can require minimum travel (`min_travel_m`, meters) or rotation (`min_rotation_degrees`, degrees) and limit step distance, rotation or projected movement (`max_image_step_px`, pixels per frame). Exit code 2 and the reported frame numbers identify violations. `in_frame` (in frame) checks whether the object origin is within the camera frame. Use image inspection to assess occlusion, shadows and the visible mesh.

## 07 · Automated review roles

~~~powershell
python "$skill/scripts/run_tool.py" image-direction critique render.png arbeit/kritik
python "$skill/scripts/run_tool.py" image-direction panel blindplan.json arbeit/prüfrunde
~~~

`critique` (single-image critique) takes exactly one image. Separate local model processes assess design, realism and detail. Use `--region 0.3 0.2 0.4 0.6` to review a crop. The three observations in `befund.json` are machine-generated suggestions. Establish historical identity, dimensions and materials from the project’s sources.

The panel uses a [blind review manifest with optional thresholds and crops](fidelity-review.md#automated-review-of-individual-revisions). It compares a reference with one or more candidates. Each role first describes the visible reference feature and then judges the anonymized candidates separately. `runde` contains the crops actually shown and the individual evidence. `befund.json` lists met, missed and inconclusive criteria per version. With `--binding` (binding), a blocked review round returns exit code 2.

## 09 · Build a fractured shell and a linked spur gear train

~~~powershell
python "$skill/scripts/run_tool.py" scene-tools mechanism "$skill/templates/atelier/mechanik.json" arbeit/mechanik
~~~

Under `shell`, set `opening_degrees` (opening angle in degrees), `radius_m` (radius) and `wall_m` (wall thickness in meters). The plan also controls sampling. The open edges have modeled wall faces. Under `gear_train` (gear train), list the tooth counts in `teeth`. Module (`module_m`), face width (`width_m`) and bore radius (`bore_radius_m`) are in meters. The generator calculates tooth flanks with a 20° pressure angle, center distances and opposing rotation ratios. The first gear drives the others through Blender drivers. Use the model for 3D design and motion checks.

## 14 · Check a local photo crop

~~~powershell
python -B "$skill/scripts/photo_contour.py" photo.jpg contour.json results/contour
~~~

Supply `points_px` (guide points in pixels) along the approximate path of the desired feature. Between these points, the tool searches along local normals for a continuous image edge. Optional keys are `search_radius_px` (search radius), `spacing_px` (spacing), `min_gradient` (minimum gradient), `direction` (direction: `both` for both, `light` for light, `dark` for dark) and `masks` (map variant names to registered mask files). White indicates the model surface. Use the same crop and perspective for photo and masks. A higher-resolution mask is supported. Output includes photo points, edge strength, signed distances, median, P95, maximum and a visual check. Close neighbors such as an ear outline and an inlay edge may be confused. Weak edges are flagged.
