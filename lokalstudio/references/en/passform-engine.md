# Mesh fitting and custom engine capture checks

[Set up PowerShell in your project folder](../../SKILL.md#set-up-the-specialist-examples).

## Fit a character to registered views

~~~powershell
python "$skill/scripts/run_tool.py" fit figure.blend figur.json arbeit/angepasst
~~~

Choose photo and mesh points that identify the same visible feature. The command triangulates each target position from the registered views, deforms the selected meshes around the fit points and saves a Blender file and a measurement report. Under `cameras`, enter relative paths to the outputs of `run_tool.py photo-camera`. For an orthographic camera, you can supply two affine projection rows in `orthographic_px` (orthographic projection in pixels). Each row multiplies `[world X, world Y, world Z, 1]` to give one photo coordinate in pixels, measured from the top left.

~~~json
{
  "mode": "figur",
  "objects": ["Head", "Eyes"],
  "cameras": {"front": "front/kamera.json", "side": "seite/kamera.json"},
  "radius": 0.09,
  "max_rms_px": 8,
  "landmarks": [
    {"name":"Nose tip","object":"Head","vertex":310,
     "pixel":{"front":[215,167],"side":[265,190]}},
    {"name":"Back of head","role":"fest","object":"Head","vertex":67},
    {"name":"Left eye","role":"kontrolle","object":"Eyes","vertex":18,
     "pixel":{"front":"Left pupil"}}
  ]
}
~~~

Keep the literal keys and mode names shown above. Set `mode` to `figur` (character). List mesh objects in `objects` and landmarks in `landmarks`. Each landmark identifies its `object` and vertex. Replace the example names, coordinates and indices with those of your asset. Here `front` and `side` label the front and side cameras. The example tracks the tip of the nose, fixes the back of the head and uses the left eye as a control. For a named photo point, the tool looks up its `points[].name` and reads `px` from the corresponding camera file. Each fit point needs at least two sufficiently different viewing directions. The default minimum angle is 5°. The local influence `radius` is in Blender world units. You can also select a vertex by world coordinates with `search_xyz` (search position) and `search_tolerance` (search tolerance). Indices refer to the evaluated mesh at the selected `frame`.

To select a vertex on the registered source image, add an image anchor to the landmark, for example `"image_anchor":{"camera":"front","px":[139.4,18.2],"max_distance_px":3}`. The ray from the named camera hits the frontmost surface of the specified mesh. The nearest projected vertex of that triangle must lie within `max_distance_px` (maximum distance in pixels). The report gives the hit position in world coordinates and the distance to the selected vertex. The image anchor locates the point on the original model. The separate `pixel` entries locate its target in the reference photos. For orthographic matrices the cross product of the pixel X and pixel Y rows defines the viewing direction.

Fixed points (`role` or role set to `fest`) hold registered locations in place. Give each independent control landmark (`kontrolle`) its own mesh point. For every view, the report gives the target coordinate, projected positions and errors before and after fitting. In addition to the common RMS limit, `"max_view_px":{"side":6}` sets a six-pixel limit for the side view. You can set this limit for the plan or for an individual landmark. Shapes hidden from view beyond the measured points need separate modeling decisions.

## Fit a separate garment mesh to the body

~~~powershell
python "$skill/scripts/run_tool.py" fit arbeit/angepasst/passform.blend kleidung.json arbeit/angezogen
~~~

~~~json
{
  "mode": "kleidung",
  "body": "Torso · Passform",
  "garment": {"file":"kleider.blend","object":"Jacket"},
  "radius": 0.65,
  "clearance": 0.004,
  "reserve": 0.002,
  "alignment_points": [
    {"cloth":{"vertex":12},"body":{"vertex":205},"offset":[0.02,0,0]},
    {"cloth":{"vertex":40},"body":{"vertex":510},"offset":[-0.02,0,0]},
    {"cloth":{"vertex":35},"body":{"vertex":307},"offset":[0,0.02,0]}
  ]
}
~~~

Set the mode to `garment` (clothing) and identify the `body`. The fitted copy of an object named `Torso` has the generated suffix ` · Passform`. Under `garment`, specify the garment's `object` and `file`. Omit the file when the garment is already in the scene. For an external garment, choose at least three non-collinear pairs of corresponding points. Under `alignment_points` (fit points), match the `cloth` (fabric) to the body and specify any `offset`. The points align scale, rotation and position, then adjust the shape locally. You can apply clearance to an already aligned mesh without fit points. The closed, outward-facing collision body and the garment can have different topologies.

The solver considers vertices too close to the body, intersecting fabric triangles and narrow gaps between faces or edges. Vertex correction moves nearby layers of fabric outward together. Set `clearance` for the required clearance, `reserve` for the extra margin and `neighborhood` for the neighbourhood range on the body surface. The acceptance check counts body intersections, self-intersections between triangles with no shared vertices, and degenerate triangles. The minimum surface clearance, `min_flaechenabstand`, is the smallest distance between the triangulated surfaces over all vertex–face and edge–edge pairs in the search region. The minimum vertex clearance, `min_vertexabstand`, supplements the inside/outside test. Both distances must meet the required clearance.

Both modes save an editable static mesh copy of the evaluated pose. The source file is preserved, and the result contains a hidden copy of the original state. For animation, you can add the existing pose check and transfer the rig and weights separately. An unsuitable cut or missing openings require changes to the garment pattern. Exit code 2 indicates a failed acceptance limit and retains the draft so you can measure it. A configuration error produces no result folder.

## Define measurements for Unreal or Unity captures

~~~powershell
python "$skill/scripts/run_tool.py" engine-measure messplan.json arbeit/abnahme.json
~~~

Use your own PNG, JPEG or other Pillow-readable image, or a frame from a film that FFmpeg can read. Choose the source and frame independently for each measurement. Frame numbers start at 0. A SHA-256 entry in the measurement plan pins a capture to a particular file version. The report records the hashes actually checked. A mismatch with a pinned hash stops the tool before image scoring.

~~~json
{
  "images": {
    "contact":{"file":"sequenz.mp4","frame":18},
    "after":{"file":"sequenz.mp4","frame":26}
  },
  "rules": [
    {"name":"Prop moves right","measurement":"bewegung_x",
     "image":"contact","comparison":"after","box_xyxy":[255,120,370,212],
     "rgb_min":[125,65,0],"rgb_max":[255,248,110],"min_pixels":18,"range":[12,50]},
    {"name":"Door marker is legible","measurement":"helligkeit","image":"after",
     "point_xy":[110,200],"radius_px":2,"range":[35,220]}
  ]
}
~~~

List input images under `images`, each with a `file`, and define tests under `rules`. Each rule specifies a `measurement`, a source `image` and its accepted `range`. The example tests whether the prop moves right between the contact image and the later `comparison` image, then measures whether a door marker is visible near `point_xy` (sample point).

Available measurements include grayscale brightness (`helligkeit`, 0–255), the fraction covered by an RGB mask (`farbanteil`, 0–1), mean absolute channel difference (`rgb_mae`), the fraction of pixels changed (`aenderungsanteil`) above a channel threshold (`channel_threshold`), and horizontal or vertical displacement (`bewegung_x` or `bewegung_y`) in pixels. Displacement compares median masked coordinates within the specified window. Too few matches fail the rule. Frame exactly one target of the selected colour in each measurement window. Y increases downward. Right and bottom bounds are exclusive. Compared frames must have the same dimensions. A passing run exits with 0, and a failed image rule exits with 2. Set project-specific limits for a stationary patch, a moving handle or a camera cue.
