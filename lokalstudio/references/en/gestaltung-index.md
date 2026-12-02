# Choose a look, plan the lens and check the result

[Set up PowerShell in your project folder](../../SKILL.md#set-up-the-specialist-examples).

## Choose a look before writing the shot list

Six editable look cards specify light colors and positions, exposure, focal length and three camera distances. The cards cover a large structure, an evening interior, the sea at night, a morning window, grassland and a forest path. Each card’s `basis` (base set) names a compatible studio set. When editing cards, `motiv` is the subject, `licht` and `fuellung` are the key and fill colors, `lichtort` is the key light position, `ev` the exposure, `fahrt` the three camera distances and `brennweite_mm` the focal length in millimeters. Applying a card to an existing model creates a scene copy with its own camera and two area lights. The copy disables existing scene lights for rendering and retains the materials for comparison. The same seed and card list reproduce the same selection. Copy the bundled file into the project to edit it and select it with `--karten arbeit/lookkarten.json`. [Look card template](../../templates/atelier/lookkarten.json)

~~~powershell
python "$skill/scripts/bildentwurf.py" lookwahl arbeit/vorschlag --los 17 --ohne waldweg
python "$skill/scripts/bildentwurf.py" lookwahl arbeit/abend --auswahl abendzimmer --szene stuhl.blend --motiv Stuhl
~~~

Without a scene, the command returns the selected card. With a scene, it creates a Blender file, renders a preview and records the selection in JSON. Use `--los` (seed) to repeat a draw, `--auswahl` (include) or `--ohne` (exclude) to restrict the cards, and `--karten` for your own catalog in the same format. The examples exclude `waldweg` (forest path) and select `abendzimmer` (evening interior). `--motiv` names the actual subject object. Record the chosen look as a shot goal in the brief. Light power and camera distance scale with the subject. The selected set supplies additional buildings, vegetation or sea.

## Plan framing and depth of field

~~~powershell
python "$skill/scripts/bildentwurf.py" optik arbeit/optik --szene modell.blend --motiv Sitz --motiv Lehne --bildbreite 0.65 --unschaerfe-px 1
~~~

The current perspective camera supplies position and viewing direction. Use `--kamera` and `--frame` to choose another camera or frame. At the selected frame, the tool uses evaluated mesh vertices to compute the focal length for the requested horizontal frame coverage (`--bildbreite`), the subject’s near and far planes, focus distance and aperture. Repeat `--motiv` for a group of named meshes, such as the seat (`Sitz`) and backrest (`Lehne`). The focal length applies to the design camera’s horizontal sensor. A subject clipped by the frame or behind the camera raises an error. For a different perspective, change the camera position in the scene first.

The blur budget (`--unschaerfe-px`) is the geometric circle-of-confusion diameter at the current render width, before motion blur or pixel reconstruction filtering. The focus distance is the harmonic mean of the axial depths. At those two depths, the Cycles perspective camera model gives equal blur diameters. For three.js, the report gives the aperture radius in millimeters. The web renderer’s `--aperture` expects meters. Alternatively, use `--focal` and `--fstop` directly. [Cycles camera rays](https://github.com/blender/blender/blob/main/intern/cycles/kernel/camera/camera.h) · [Aperture conversion in Cycles](https://github.com/blender/blender/blob/main/intern/cycles/blender/camera.cpp)

## Measure a reveal behind a foreground object

~~~powershell
python "$skill/scripts/bildentwurf.py" enthuellung arbeit/aufdeckung --szene film.blend --motiv Figur --frames 1 12 24 --min-zuwachs 0.65
~~~

For each selected frame, compare the subject mask as seen in the scene with its unobstructed mask from the same camera. A visible fraction rising from 0.20 to 0.85 is a gain of 0.65. The rule (`--min-zuwachs`, minimum gain) tests the change from first to last frame and reports all intermediate values. An empty isolated mask in any test frame makes the result inconclusive. This measures occlusion by opaque geometry within the current frame. Assess readability and light transmission separately. An unmet or inconclusive rule returns exit code 2.

## Find passages resembling a reference film

~~~powershell
python "$skill/scripts/referenzabstand.py" vorlage.mp4 entwurf.mp4 arbeit/passagen.json --takt 4 --min-sekunden 1 --max-rms 0.06
~~~

The check reports pairs of continuous matching passages in the two films. Timestamps start at zero for each film. It compares normalized 24 × 16 pixel RGB images sampled at a fixed rate and can detect time shifts or small encoding changes. A match or too little usable material returns exit code 2. If the brief calls for fidelity to a reference, examine those matches against the requested effect. For an original design, review the matching passage. This comparison cannot establish authorship and has limited sensitivity to borrowed concepts, reframing or new viewpoints.
