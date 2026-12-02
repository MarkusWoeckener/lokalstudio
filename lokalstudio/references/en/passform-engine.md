# Mesh fitting and custom engine capture checks

[Set up PowerShell in your project folder](../../SKILL.md#set-up-the-specialist-examples).

## Fit a character to registered views

~~~powershell
python "$skill/scripts/passform.py" figur.blend figur.json arbeit/angepasst
~~~

Choose photo and mesh points that identify the same visible feature. The command triangulates each target position from the registered views, deforms the selected meshes around the fit points and saves a Blender file and a measurement report. Under `kameras` (cameras), enter relative paths to the outputs of `fotokamera.py`. For an orthographic camera, you can supply two affine projection rows in `orthografisch_px` (orthographic projection in pixels). Each row multiplies `[world X, world Y, world Z, 1]` to give one photo coordinate in pixels, measured from the top left.

~~~json
{
  "modus": "figur",
  "objekte": ["Head", "Eyes"],
  "kameras": {"front": "front/kamera.json", "side": "seite/kamera.json"},
  "radius": 0.09,
  "max_rms_px": 8,
  "marken": [
    {"name":"Nose tip","objekt":"Head","vertex":310,
     "pixel":{"front":[215,167],"side":[265,190]}},
    {"name":"Back of head","rolle":"fest","objekt":"Head","vertex":67},
    {"name":"Left eye","rolle":"kontrolle","objekt":"Eyes","vertex":18,
     "pixel":{"front":"Left pupil"}}
  ]
}
~~~

Keep the literal keys and mode names shown above. Set `modus` (mode) to `figur` (character). List mesh objects in `objekte` and landmarks in `marken`. Each landmark identifies its `objekt` (object) and vertex. Replace the example names, coordinates and indices with those of your asset. Here `front` and `side` label the front and side cameras. The example tracks the tip of the nose, fixes the back of the head and uses the left eye as a control. For a named photo point, the tool looks up its `points[].name` and reads `px` from the corresponding camera file. Each fit point needs at least two sufficiently different viewing directions. The default minimum angle is 5°. The local influence `radius` is in Blender world units. You can also select a vertex by world coordinates with `xyz_suche` (search position) and `suchtoleranz` (search tolerance). Indices refer to the evaluated mesh at the selected `frame`.

To select a vertex on the registered source image, add an image anchor to the landmark, for example `"bildanker":{"kamera":"front","px":[139.4,18.2],"max_abstand_px":3}`. The ray from the named camera hits the frontmost surface of the specified mesh. The nearest projected vertex of that triangle must lie within `max_abstand_px` (maximum distance in pixels). The report gives the hit position in world coordinates and the distance to the selected vertex. The image anchor locates the point on the original model. The separate `pixel` entries locate its target in the reference photos. For orthographic matrices the cross product of the pixel X and pixel Y rows defines the viewing direction.

Fixed points (`rolle` or role set to `fest`) hold registered locations in place. Give each independent control landmark (`kontrolle`) its own mesh point. For every view, the report gives the target coordinate, projected positions and errors before and after fitting. In addition to the common RMS limit, `"max_ansicht_px":{"side":6}` sets a six-pixel limit for the side view. You can set this limit for the plan or for an individual landmark. Shapes hidden from view beyond the measured points need separate modeling decisions.

## Fit a separate garment mesh to the body

~~~powershell
python "$skill/scripts/passform.py" arbeit/angepasst/passform.blend kleidung.json arbeit/angezogen
~~~

~~~json
{
  "modus": "kleidung",
  "koerper": "Torso · Passform",
  "kleidung": {"datei":"kleider.blend","objekt":"Jacket"},
  "radius": 0.65,
  "abstand": 0.004,
  "reserve": 0.002,
  "passpunkte": [
    {"stoff":{"vertex":12},"koerper":{"vertex":205},"versatz":[0.02,0,0]},
    {"stoff":{"vertex":40},"koerper":{"vertex":510},"versatz":[-0.02,0,0]},
    {"stoff":{"vertex":35},"koerper":{"vertex":307},"versatz":[0,0.02,0]}
  ]
}
~~~

Set the mode to `kleidung` (clothing) and identify the `koerper` (body). The fitted copy of an object named `Torso` has the generated suffix ` · Passform`. Under `kleidung`, specify the garment's `objekt` (object) and `datei` (file). Omit the file when the garment is already in the scene. For an external garment, choose at least three non-collinear pairs of corresponding points. Under `passpunkte` (fit points), match the `stoff` (fabric) to the body and specify any `versatz` (offset). The points align scale, rotation and position, then adjust the shape locally. You can apply clearance to an already aligned mesh without fit points. The closed, outward-facing collision body and the garment can have different topologies.

The solver considers vertices too close to the body, intersecting fabric triangles and narrow gaps between faces or edges. Vertex correction moves nearby layers of fabric outward together. Set `abstand` for the required clearance, `reserve` for the extra margin and `nachbarschaft` for the neighbourhood range on the body surface. The acceptance check counts body intersections, self-intersections between triangles with no shared vertices, and degenerate triangles. The minimum surface clearance, `min_flaechenabstand`, is the smallest distance between the triangulated surfaces over all vertex–face and edge–edge pairs in the search region. The minimum vertex clearance, `min_vertexabstand`, supplements the inside/outside test. Both distances must meet the required clearance.

Both modes save an editable static mesh copy of the evaluated pose. The source file is preserved, and the result contains a hidden copy of the original state. For animation, you can add the existing pose check and transfer the rig and weights separately. An unsuitable cut or missing openings require changes to the garment pattern. Exit code 2 indicates a failed acceptance limit and retains the draft so you can measure it. A configuration error produces no result folder.

## Define measurements for Unreal or Unity captures

~~~powershell
python "$skill/scripts/engine_messung.py" messplan.json arbeit/abnahme.json
~~~

Use your own PNG, JPEG or other Pillow-readable image, or a frame from a film that FFmpeg can read. Choose the source and frame independently for each measurement. Frame numbers start at 0. A SHA-256 entry in the measurement plan pins a capture to a particular file version. The report records the hashes actually checked. A mismatch with a pinned hash stops the tool before image scoring.

~~~json
{
  "bilder": {
    "contact":{"datei":"sequenz.mp4","frame":18},
    "after":{"datei":"sequenz.mp4","frame":26}
  },
  "regeln": [
    {"name":"Prop moves right","messung":"bewegung_x",
     "bild":"contact","vergleich":"after","box_xyxy":[255,120,370,212],
     "rgb_min":[125,65,0],"rgb_max":[255,248,110],"min_pixel":18,"bereich":[12,50]},
    {"name":"Door marker is legible","messung":"helligkeit","bild":"after",
     "punkt_xy":[110,200],"radius_px":2,"bereich":[35,220]}
  ]
}
~~~

List input images under `bilder`, each with a `datei` (file), and define tests under `regeln` (rules). Each rule specifies a `messung` (measurement), a source `bild` (image) and its accepted `bereich` (range). The example tests whether the prop moves right between the contact image and the later `vergleich` (comparison) image, then measures whether a door marker is visible near `punkt_xy` (sample point).

Available measurements include grayscale brightness (`helligkeit`, 0–255), the fraction covered by an RGB mask (`farbanteil`, 0–1), mean absolute channel difference (`rgb_mae`), the fraction of pixels changed (`aenderungsanteil`) above a channel threshold (`kanalschwelle`), and horizontal or vertical displacement (`bewegung_x` or `bewegung_y`) in pixels. Displacement compares median masked coordinates within the specified window. Too few matches fail the rule. Frame exactly one target of the selected colour in each measurement window. Y increases downward. Right and bottom bounds are exclusive. Compared frames must have the same dimensions. A passing run exits with 0, and a failed image rule exits with 2. Set project-specific limits for a stationary patch, a moving handle or a camera cue.
