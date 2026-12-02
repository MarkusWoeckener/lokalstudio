# Film workshop

[Set up PowerShell in your project folder](../../SKILL.md#set-up-the-specialist-examples).

Choose a new output directory for each run. Blender and FFmpeg use the same executable paths as `studio.py`. The motion analysis also needs NumPy in the system Python installation.

## Plan the production and its shots

```powershell
python "$skill/scripts/produktion.py" plan --titel "Architectural detail in raking light" --ausgabe arbeit/dreh
python "$skill/scripts/produktion.py" schnittplan arbeit/dreh/filmplan.json --ausgabe arbeit/zeit
```

Edit `filmplan.json` between these commands. Record the goal, lighting mood, source of the visual reference and the question the image should answer. For each shot, specify the subject, camera name, focal length, effective horizontal sensor width (`sensor_horizontal_mm`), movement (`bewegung`) and continuity into the next cut (`anschluss`). A wide shot can establish location and scale. A detail shot of the same object can reveal a joint or an engraving. Keep framing and light fixed for material comparisons. If the reference is a reconstruction, record which features the evidence establishes.

Source frame numbers `start` and `end` are inclusive. `zeitplan.json` gives the start time and duration of each shot on the shared timeline and the horizontal angle of view of a rectilinear lens. Supply the horizontal sensor width appropriate to the output. The planned angle of view leaves the saved Blender camera settings intact. Once the image sequences exist at the planned locations, run `python "$skill/scripts/studio.py" cut arbeit/zeit/schnitt.json arbeit/film.mp4`. Paths in the film plan are relative to the plan file.

The edit plan inherits each shot’s optional `grade` and the audio cues. Audio paths and a local `grade.lut` path are relative to the film plan folder.

### Turn a brief into a Blender scene

Enter the film title (`titel`), frame rate (`fps`), duration in seconds (`dauer_s`) and visual goal (`gestaltung.ziel`). For each entry in the shot list (`einstellungen`), give the subject (`motiv`), the exact name of an existing perspective camera (`kamera`), duration and focal length in millimeters (`brennweite_mm`). This brief produces a four-second film.

~~~json
{"titel":"Plinth detail","fps":24,"dauer_s":4,"gestaltung":{"ziel":"Show the position and the ledge"},
 "einstellungen":[
   {"id":"uebersicht","motiv":"Entire plinth","kamera":"Filmkamera","dauer_s":2.5,"brennweite_mm":32},
   {"id":"detail","motiv":"Ledge","kamera":"Filmkamera","dauer_s":1.5,"brennweite_mm":65}]}
~~~

~~~powershell
python "$skill/scripts/produktion.py" plan --briefing arbeit/briefing.json --ausgabe arbeit/auftrag
python "$skill/scripts/atelier.py" drehplan arbeit/dreh --szene arbeit/sockel.blend --shots arbeit/auftrag/filmplan.json --vorschau
python "$skill/scripts/studio.py" render arbeit/dreh/einstellung-001.blend arbeit/dreh/bilder-001
python "$skill/scripts/studio.py" render arbeit/dreh/einstellung-002.blend arbeit/dreh/bilder-002
python "$skill/scripts/studio.py" cut arbeit/dreh/schnitt.json arbeit/sockel.mp4
~~~

The scheduler rounds cumulative cut times to whole frames. If you specify a total duration, it must yield the same frame count. Set `quellstart` (source start frame) per shot to reuse parts of an animation or change their order. Defaults are consecutive source frames starting at 1 and a 36 mm horizontal sensor. The editable film plan retains the visual intent, reference notes, movement and continuity. The selected scene camera supplies the motion. To design new moves, use the [camera keyframe and reference direction workflow](regie-werkzeuge.md).

The shooting plan produces an editable scene copy per shot with its frame range, frame rate and lens. `--vorschau` renders the first frame of each shot for preview. Frame numbers in `drehplan.json` refer to the original scene. Times in `zeitplan.json` refer to the edited film. You can also pass an existing film plan with `start` and `end` directly to `drehplan`.

## Align a camera to a photograph

```powershell
python "$skill/scripts/fotokamera.py" figur.blend museumsfoto.jpg passpunkte.json --ausgabe arbeit/fotokamera
```

In `passpunkte.json`, supply a `points` list. Each landmark needs a `name`, Blender world coordinates (`xyz`), matching pixel coordinates (`px`) in the upright photo and a `role` of `fit` or `check`. Example: `{"name":"Left ear tip","xyz":[0.08,-0.07,1.21],"px":[143,15],"role":"fit"}`. The origin is the center of the top-left pixel. In Blender, read coordinates from named landmarks or pick the surface in a known model view. Mark the corresponding points manually on the photo. The Anubis test handoff includes a complete example input.

For a 3D subject, mark at least six distinct fitting points at different depths. For a planar subject with known focal length, use at least four points spread across the plane. [Model planning](modellplanung.md) explains how to set a maximum error per check point and compare the visible model outline. Reserve additional, independently chosen check points and exclude them from the fit. The solver estimates the position, orientation and focal length of a central perspective camera with square pixels. To fix a known effective focal length at the current image resolution, specify `--brennweite-px` in pixels. Lens distortion, an off-center principal point and model errors affect the fit. If the estimate reaches the focal-length search limit or check points show large errors, investigate using additional views.

The output includes a scene copy with the photo camera active, a render, the input points and `kamera.json`. For each landmark the report gives the measured and projected positions and their distance in pixels. It reports RMS, median and maximum error separately for fitting and check points. Blender verifies the projection using its actual camera. Save an animated scene at the intended frame first. The copy uses the photo dimensions and renders directly from the camera.

## Measure render time per shot

```powershell
python "$skill/scripts/produktion.py" renderzeiten szene.blend --bild 1 --skala 35 --wiederholungen 3 --ausgabe arbeit/renderzeiten
```

The background process warms up the scene once. For each supported active setting, it times the baseline and a single change in alternating order. Cycles tests samples, denoising, indirect light paths and motion blur where applicable. EEVEE tests the samples, ray tracing, shadows and motion-blur properties available in the local Blender version. The report lists inactive and unavailable variants separately. Times and images apply to the selected resolution, camera and frame.

`messung.txt` ranks settings by median time difference. `bericht.json` contains the individual timings (including PNG writing), run order and mean image difference. Compare the images to judge the visual cost of a speed gain. If the faster variant changes between runs, increase the repeat count. Diagnostic settings apply only to the test.

## Render still variants and prepare a handoff

`studio.py views` renders the saved frame from several existing cameras for shape or material comparison. This example uses actual camera and collection names from the Anubis model.

```powershell
python "$skill/scripts/studio.py" views Anubis.blend arbeit/figuransichten --camera "Front | Ohren und Brust" --camera "Kopf | Nordprofil" --collection "Anubis | Figur" --scale 50
```

Omit `--collection` to show the full scene. The filter includes the selected collection and its subcollections. Existing lights and world lighting remain active. Hiding geometry also removes its shadows and reflections. The command writes transparent PNGs, camera names and frame number in `ansichten.json`, and an offline `index.html` with enlargable views. The sequence editor and compositor are disabled for these direct camera views. Choose a new output folder.

```powershell
python "$skill/scripts/produktion.py" varianten arbeit/bogen.blend --bild 24 --feld brennweite --werte 35 55 --skala 50 --ausgabe arbeit/objektivtest
python "$skill/scripts/produktion.py" packen arbeit/bogen.blend --ausgabe arbeit/renderpaket
```

Set `--feld` (field) to `brennweite` (focal length) to compare framing from the same perspective camera position, `belichtung` (exposure) to vary exposure in stops, or `samples` for Cycles sampling. Pass the values with `--werte`. The `sekunden` field measures render and write time per frame in the same Blender session. Shader compilation can slow down the first run. Repeat in reverse order before making a timing decision. Compare the PNGs with `studio.py compare`.

`packen` (pack) embeds packable resources in a new `szene.blend`, reopens it and checks Blender’s external file paths. Linked Blender libraries or remaining external files stop the operation. Check the separate transfer of video strips, simulations or add-on dependencies on the target machine. The report records the Blender version and frame range. Use `studio.py render` to produce the handoff frame or sequence.

## Analyze cuts and motion in a reference film

```powershell
python "$skill/scripts/produktion.py" referenz arbeit/referenz.mp4 --schwelle 10 --ausgabe arbeit/referenzmessung
```

`referenz.json` reports each frame’s presentation time, brightness change and FFmpeg scene-change score. `schnittkandidaten` lists candidate cuts. Raise the threshold if there are too many. The tool estimates displacement by phase correlation on a 160 × 90 pixel grid. Positive `dx` means rightward image motion and positive `dy` means downward motion. No displacement is reported at cuts or where the signal is weak. A flash can resemble a cut, and a moving foreground can dominate the measurement. Inspect the affected frames to distinguish subject motion from camera motion.

## Master audio locally and document the sources

```powershell
python "$skill/scripts/produktion.py" master arbeit/mischung.wav --quellen arbeit/dreh/audioquellen.csv --lufs -23 --true-peak -1 --ausgabe arbeit/master
```

For every source in the finished mix, record its file, origin, creator, license or own-recording status, evidence and edits in the CSV. Record any uncertainty about origin. Check rights separately from the source log.

The first FFmpeg pass measures integrated loudness and true peak. The second uses those measurements to write `master.wav` as 24-bit PCM at 48 kHz. The tool then measures the output again. `mastering.json` records the measured values, chosen targets and the linear or dynamic method actually used. Choose targets for the intended outlet and listen for speech intelligibility.

## Results from local examples

Two stone-arch shots produced 72 frames at 24 fps, lasting three seconds. Comparing 35 and 55 mm at the same camera position produced two distinct Cycles renders. A test package embedded an external PNG, reopened without external paths and rendered successfully. In a 24-frame test film, the analyzer detected the sole cut at 1.000 s and the prescribed horizontal displacements of +1 and −2 grid pixels per frame. The five-second audio test went from −35.75 to −22.95 LUFS against a target of −23 LUFS. Listening to an actual mix is a separate check.

These workflows use free software and local files. [FFmpeg filters for scene analysis and loudness](https://ffmpeg.org/ffmpeg-filters.html) · [Blender manual on packed data](https://docs.blender.org/manual/en/latest/files/blend/packed_data.html)
