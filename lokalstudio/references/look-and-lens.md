# Choose a look, plan the lens and check the result

[Set up your project folder](../SKILL.md#set-up-the-specialist-examples).

## Choose a look before writing the shot list

Six editable look cards specify light colors and positions, exposure, focal length and three camera distances. The cards cover a large structure, an evening interior, the sea at night, a morning window, grassland and a forest path. Each card’s `base` (base set) names a compatible studio set. When editing cards, `subject` is the subject, `light` and `fill` are the key and fill colors, `light_position` is the key light position, `ev` the exposure, `camera_move` the three camera distances and `focal_length_mm` the focal length in millimeters. Applying a card to an existing model creates a scene copy with its own camera and two area lights. The copy disables existing scene lights for rendering and retains the materials for comparison. The same seed and card list reproduce the same selection. Copy the bundled file into the project to edit it and select it with `--cards work/lookkarten.json`. [Look card template](../templates/atelier/lookkarten.json)

~~~powershell
python "$skill/scripts/run_tool.py" image-design choose-look work/vorschlag --seed 17 --omit waldweg
python "$skill/scripts/run_tool.py" image-design choose-look work/abend --selection abendzimmer --scene stuhl.blend --subject Stuhl
~~~

Without a scene, the command returns the selected card. With a scene, it creates a Blender file, renders a preview and records the selection in JSON. Use `--seed` (seed) to repeat a draw, `--selection` (include) or `--omit` (exclude) to restrict the cards, and `--cards` for your own catalog in the same format. The examples exclude `waldweg` (forest path) and select `abendzimmer` (evening interior). `--subject` names the actual subject object. Record the chosen look as a shot goal in the brief. Light power and camera distance scale with the subject. The selected set supplies additional buildings, vegetation or sea.

## Plan framing and depth of field

~~~powershell
python "$skill/scripts/run_tool.py" image-design optics work/optik --scene modell.blend --subject Sitz --subject Lehne --image-width 0.65 --blur-px 1
~~~

The current perspective camera supplies position and viewing direction. Use `--camera` and `--frame` to choose another camera or frame. At the selected frame, the tool uses evaluated mesh vertices to compute the focal length for the requested horizontal frame coverage (`--image-width`), the subject’s near and far planes, focus distance and aperture. Repeat `--subject` for a group of named meshes, such as the seat (`Sitz`) and backrest (`Lehne`). The focal length applies to the design camera’s horizontal sensor. A subject clipped by the frame or behind the camera raises an error. For a different perspective, change the camera position in the scene first.

The blur budget (`--blur-px`) is the geometric circle-of-confusion diameter at the current render width, before motion blur or pixel reconstruction filtering. The focus distance is the harmonic mean of the axial depths. At those two depths, the Cycles perspective camera model gives equal blur diameters. For three.js, the report gives the aperture radius in millimeters. The web renderer’s `--aperture` expects meters. Alternatively, use `--focal` and `--fstop` directly. [Cycles camera rays](https://github.com/blender/blender/blob/main/intern/cycles/kernel/camera/camera.h) · [Aperture conversion in Cycles](https://github.com/blender/blender/blob/main/intern/cycles/blender/camera.cpp)

## Measure a reveal behind a foreground object

~~~powershell
python "$skill/scripts/run_tool.py" image-design reveal work/aufdeckung --scene film.blend --subject Figur --frames 1 12 24 --min-gain 0.65
~~~

For each selected frame, compare the subject mask as seen in the scene with its unobstructed mask from the same camera. A visible fraction rising from 0.20 to 0.85 is a gain of 0.65. The rule (`--min-gain`, minimum gain) tests the change from first to last frame and reports all intermediate values. An empty isolated mask in any test frame makes the result inconclusive. This measures occlusion by opaque geometry within the current frame. Assess readability and light transmission separately. An unmet or inconclusive rule returns exit code 2.

## Find passages resembling a reference film

~~~powershell
python "$skill/scripts/run_tool.py" reference-distance vorlage.mp4 entwurf.mp4 work/passagen.json --beat 4 --min-seconds 1 --max-rms 0.06
~~~

The check reports pairs of continuous matching passages in the two films. Timestamps start at zero for each film. It compares normalized 24 × 16 pixel RGB images sampled at a fixed rate and can detect time shifts or small encoding changes. A match or too little usable material returns exit code 2. If the brief calls for fidelity to a reference, examine those matches against the requested effect. For an original design, review the matching passage. This comparison cannot establish authorship and has limited sensitivity to borrowed concepts, reframing or new viewpoints.

## Select designs against visual goals

~~~powershell
python "$skill/scripts/run_tool.py" image-direction design "$skill/templates/atelier/bildziele.json" work/entscheidung tag.png nacht.png
~~~

The goal plan combines weighted measurements of image regions with visual yes/no questions in your own words. Define each region in normalized coordinates as x, y, width and height from the top left. In `goals`, set `metric` or `question` and optionally `weight`. Metrics are `brightness` (brightness), `contrast` (contrast), `edges` (edge signal), `warmth` (warmth), `light_clipping` and `dark_clipping` (light and dark clipping fractions). A weight of 2 counts twice. For each design, the report gives the individual findings and weighted goal attainment and reports a tie if applicable. Interpret the result against the stated goals and verify visual model judgments against the images.

## Transfer reference effects to a shot list

~~~powershell
python "$skill/scripts/run_tool.py" image-direction reference-direction referenz.mp4 work/regie --image-analysis
python "$skill/scripts/run_tool.py" film-workshop shot-list work/film --scene kulisse.blend --shots work/regie/shots.json
~~~

The report measures cut times, sustained directional image motion, isolated flashes and continuous brightness changes. It generates corresponding keyframes for light movement and brightness changes. Optional image analysis (`--image-analysis`) extracts a visible design idea per shot with evidence from the actual extracted frame. Set `--base kamera.json` to supply the starting camera name, position, target, lens, focus and exposure (`camera`, `position`, `target`, `lens`, `focus`, `ev`). The default camera is named `Film camera`. A pan, a traveling camera and a moving subject can produce similar image motion. Treat the proposed camera keyframes as an editable draft and inspect very brief or similar-looking shots at the reported timestamps.

## Plan the composition

Before the first shot, decide which detail the viewer should recognize and which visible reference establishes scale. For an arch, a frontal orthographic view shows the curve in outline. An offset perspective camera also reveals the depth of the stones. Save the camera position so you can compare a variant from the same viewpoint. Record the reference, camera position, focal length and any uncertain details separately.

### Three starting points for a look

- **Material board.** Use an orthographic camera, identical sample geometry and the neutral `weich` (soft) lighting setup. Keep the sample size in the frame constant to compare grain, texture, color and reflections.
- **Architecture in raking light.** Place a perspective camera at the documented viewpoint and apply `streiflicht` (raking light) to the facade. With the example’s 36 mm sensor, first compare 35 and 55 mm lenses from the same position. Then use the reference to choose the crop and check whether the shadowed side of the joint is readable. Moving the camera also changes perspective.
- **Transparent close-up.** Place one bright and one dark shape behind the object and use `gegenlicht` (backlighting). The shapes help distinguish refraction from the outline. In Blender’s perspective camera data, enable **Depth of Field** and focus on the front surface. Start by comparing f/2.8 and f/8 with the same lens. The smaller aperture (f/8) extends the depth of field. At the final output size, check that you can see the entire detail under review.

Use the [material studio](material-studio.md) to apply lighting setups to your own named objects. The [film workshop](film-workshop.md) compares focal lengths on a perspective camera and generates the shot list.
