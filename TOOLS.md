# Choose a Lokalstudio tool

Open the folder containing your models, photos, image sequences or recordings. When using an agent, name the skill, the input files and the result you need. The command names below are for terminal use.

## Example requests

- **Plan from a photograph and measurements.** “Use Lokalstudio to plan the arch in gate.jpg using dimensions.csv. Link each target dimension to its source and list the dimensions still needed for a side view.” The result is a plan you can check. A single photograph leaves the depth of hidden surfaces uncertain.
- **Check a model’s shape.** “Compare the left outline of figure.blend with find.jpg. Check that there are enough corresponding photo and model points to align the camera. Overlay the outlines and report their distance in pixels.” The same edge must be visible in both views.
- **Compare materials.** “Show the wall in room.blend first as limestone, then as sandstone. Keep the camera and lighting fixed and deliver two detail images of the same size.”
- **Make a film from existing frames.** “Edit the PNG sequence in walkthrough at 24 frames per second, add ambience.wav and deliver an MP4.” An existing sequence can go straight to editing.

## Modeling and source comparison

- `run_tool.py model-plan` records sources, assumptions and target dimensions, then checks the dimensions on the finished Blender model.
- `run_tool.py model-builder` builds forms from cross sections, aligns props by their grips and checks GLB reimports.
- `run_tool.py shape-study` builds a base form from two aligned silhouettes, and with `face`, `face-revise` and `face-correction` builds, corrects and reprojects an editable portrait from three reference views. `run_tool.py fit` fits an existing mesh to specified views.
- `run_tool.py photo-camera` aligns a Blender camera using points identified in the photo and on the model. Independent control points check the alignment.
- `run_tool.py photo-series` builds a textured Blender model from overlapping photos with installed RealityScan, or COLMAP and OpenMVS. It checks the coverage, sets the scale from a known distance and compares the model with the photos. [Photo series guide](lokalstudio/references/photo-series.md)
- `run_tool.py photo-mask` and `run_tool.py photo-contour` extract the visible silhouette of selected parts and measure the distance to the corresponding photo edge.
- `studio.py asset` measures model geometry and can export a GLB and inspection views.

## Materials, lighting and still images

- `run_tool.py material-recipe` generates a tileable material (color, ORM, normal and height maps plus a Blender asset) from a recipe with real-world dimensions; `material-recipe fit` adjusts a recipe to a reference photograph and reports what the photo cannot determine. `run_tool.py material-families` and `look.py` assign materials and set up lighting for comparisons. `material_photo.py` turns a surface photograph into an evenly lit, tileable material with its real-world size. `material_sheet.py` renders material variants of one object on a labelled sheet in a single Blender run and applies a chosen tile by its label. `bake_asset.py` bakes an opaque static model’s surface to a texture atlas for GLB export. `game_asset.py` turns a detailed model into a GLB within a triangle budget or deviation tolerance and reports the deviation, texture sizes and a same-camera comparison. With `--plan` it regenerates the game mesh from the model's own construction plan within outside, inside, sweep-path and section tolerances.
- `run_tool.py image-design` helps plan composition, focal length and focus. `landscape.py` builds a modular coastal scene. `run_tool.py scene-tools` checks planned movement before rendering.
- `studio.py example` creates the editable arch scene. `studio.py render` renders an existing Blender scene to one PNG or a sequence and uses a supported graphics card automatically. `studio.py views` captures the same model from named scene cameras.
- `studio.py compare` places two equally sized images side by side and calculates the mean color difference. `critique.py` compares regions with the same framing. Lighting, material and camera differences can all affect pixels.
- `run_tool.py image-review` prepares blind comparisons, sequence reviews and model checks. `run_tool.py image-direction`, `run_tool.py cgi-review` and `run_tool.py review-rounds` support image critique, checks of specific visual features and comparisons across revisions.

## Film, sound and delivery

- `run_tool.py film-workshop` and `run_tool.py production` turn shot lists into shots, render variants and prepare the edit. `film_journal.py` records assignments, decisions and approvals across sessions.
- `run_tool.py render-estimate` estimates render time from test images. `run_tool.py scene-test` times scene variants. `run_tool.py render-job` distributes frames among render processes.
- `run_tool.py audio-workshop` searches local sound effects, mixes tracks and finds beat-aligned edit points. It can also retrieve freely licensed recordings from Wikimedia Commons.
- `studio.py cut` uses an edit plan and FFmpeg to combine image sequences and audio tracks into an MP4.
- `run_tool.py film-check` compares cuts, including shot duration and movement. `film_strip.py` extracts frames with their actual playback times. `run_tool.py reference-distance` finds visually similar passages in two films.
- `run_tool.py film-transfer` packages and checks a production folder for another render machine. `run_tool.py film-delivery` prepares a delivery version and an accompanying draft post.

## Interactive views and game engines

- `unreal_route.py` captures the active player camera throughout a movement replay. `compare_routes.py` pairs a reported frame and the full route across two revisions. [Gameplay route guide](lokalstudio/references/game-engines.md#replay-a-reported-gameplay-route)

- The three.js viewer (`web/index.html`) displays a local GLB with keyboard controls for viewpoint, zoom and animation. Example request: “Prepare a local, rotatable view of find.glb and give me the address.”
- `web/render.mjs` exports a PNG sequence from the web scene. `web/poster.mjs` makes a preview. `web/budget.mjs` checks transfer size, triangle counts and display times.
- `unreal_render.py` renders an Unreal Level Sequence with a Movie Render Queue preset. `engine_unity.py` imports and checks an FBX in a new Unity project. `engine_godot.py` imports and checks a GLB in a new Godot 4 project. `game/project.godot` contains the playable Godot example.

## Run tools directly

Start in the project folder with Python 3.11 or newer and Pillow. Set `$skill` to the installation path. Run `py -3.11 "$skill/scripts/studio.py" --help` for the main commands or `py -3.11 "$skill/scripts/studio.py" render --help` for render options. With Blender installed, `py -3.11 "$skill/scripts/look.py" swatches materialstudio.blend` creates an editable scene with six material samples. Choose an unused output filename. [First render](USER-GUIDE.md) · [Specialist guides and setup](lokalstudio/SKILL.md#set-up-the-specialist-examples)
