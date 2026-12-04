# Film workshop

[Set up PowerShell in your project folder](../../SKILL.md#set-up-the-specialist-examples).

Choose a new output directory for each run. Blender and FFmpeg use the same executable paths as `studio.py`. The motion analysis also needs NumPy in the system Python installation.

## Plan the production and its shots

```powershell
python "$skill/scripts/run_tool.py" production plan --title "Architectural detail in raking light" --output arbeit/dreh
python "$skill/scripts/run_tool.py" production edit-plan arbeit/dreh/filmplan.json --output arbeit/zeit
```

Edit `filmplan.json` between these commands. Record the goal, lighting mood, source of the visual reference and the question the image should answer. For each shot, specify the subject, camera name, focal length, effective horizontal sensor width (`sensor_horizontal_mm`), movement (`movement`) and continuity into the next cut (`continuity`). A wide shot can establish location and scale. A detail shot of the same object can reveal a joint or an engraving. Keep framing and light fixed for material comparisons. If the reference is a reconstruction, record which features the evidence establishes.

Source frame numbers `start` and `end` are inclusive. `zeitplan.json` gives the start time and duration of each shot on the shared timeline and the horizontal angle of view of a rectilinear lens. Supply the horizontal sensor width appropriate to the output. The planned angle of view leaves the saved Blender camera settings intact. Once the image sequences exist at the planned locations, run `python "$skill/scripts/studio.py" cut arbeit/zeit/schnitt.json arbeit/film.mp4`. Paths in the film plan are relative to the plan file.

The edit plan inherits each shot’s optional `grade` and the audio cues. Audio paths and a local `grade.lut` path are relative to the film plan folder.

### Turn a brief into a Blender scene

Enter the film title (`title`), frame rate (`fps`), duration in seconds (`duration_s`) and visual goal (`design.goal`). For each entry in the shot list (`shots`), give the subject (`subject`), the exact name of an existing perspective camera (`camera`), duration and focal length in millimeters (`focal_length_mm`). This brief produces a four-second film.

~~~json
{"title":"Plinth detail","fps":24,"duration_s":4,"design":{"goal":"Show the position and the ledge"},
 "shots":[
   {"id":"uebersicht","subject":"Entire plinth","camera":"Filmkamera","duration_s":2.5,"focal_length_mm":32},
   {"id":"detail","subject":"Ledge","camera":"Filmkamera","duration_s":1.5,"focal_length_mm":65}]}
~~~

~~~powershell
python "$skill/scripts/run_tool.py" production plan --briefing arbeit/briefing.json --output arbeit/auftrag
python "$skill/scripts/run_tool.py" film-workshop shooting-plan arbeit/dreh --scene arbeit/sockel.blend --shots arbeit/auftrag/filmplan.json --preview
python "$skill/scripts/studio.py" render arbeit/dreh/einstellung-001.blend arbeit/dreh/bilder-001
python "$skill/scripts/studio.py" render arbeit/dreh/einstellung-002.blend arbeit/dreh/bilder-002
python "$skill/scripts/studio.py" cut arbeit/dreh/schnitt.json arbeit/sockel.mp4
~~~

The scheduler rounds cumulative cut times to whole frames. If you specify a total duration, it must yield the same frame count. Set `source_start` (source start frame) per shot to reuse parts of an animation or change their order. Defaults are consecutive source frames starting at 1 and a 36 mm horizontal sensor. The editable film plan retains the visual intent, reference notes, movement and continuity. The selected scene camera supplies the motion. To design new moves, use the [camera keyframe and reference direction workflow](regie-werkzeuge.md).

The shooting plan produces an editable scene copy per shot with its frame range, frame rate and lens. `--preview` renders the first frame of each shot for preview. Frame numbers in `drehplan.json` refer to the original scene. Times in `zeitplan.json` refer to the edited film. You can also pass an existing film plan with `start` and `end` directly to `shooting-plan`.

## Align a camera to a photograph

```powershell
python "$skill/scripts/run_tool.py" photo-camera figure.blend museumsfoto.jpg passpunkte.json --output arbeit/fotokamera
```

In `passpunkte.json`, supply a `points` list. Each landmark needs a `name`, Blender world coordinates (`xyz`), matching pixel coordinates (`px`) in the upright photo and a `role` of `fit` or `check`. Example: `{"name":"Left ear tip","xyz":[0.08,-0.07,1.21],"px":[143,15],"role":"fit"}`. The origin is the center of the top-left pixel. In Blender, read coordinates from named landmarks or pick the surface in a known model view. Mark the corresponding points manually on the photo. The Anubis test handoff includes a complete example input.

For a 3D subject, mark at least six distinct fitting points at different depths. For a planar subject with known focal length, use at least four points spread across the plane. [Model planning](modellplanung.md) explains how to set a maximum error per check point and compare the visible model outline. Reserve additional, independently chosen check points and exclude them from the fit. The solver estimates the position, orientation and focal length of a central perspective camera with square pixels. To fix a known effective focal length at the current image resolution, specify `--focal-length-px` in pixels. Lens distortion, an off-center principal point and model errors affect the fit. If the estimate reaches the focal-length search limit or check points show large errors, investigate using additional views.

The output includes a scene copy with the photo camera active, a render, the input points and `kamera.json`. For each landmark the report gives the measured and projected positions and their distance in pixels. It reports RMS, median and maximum error separately for fitting and check points. Blender verifies the projection using its actual camera. Save an animated scene at the intended frame first. The copy uses the photo dimensions and renders directly from the camera.

## Measure render time per shot

```powershell
python "$skill/scripts/run_tool.py" production render-times szene.blend --frame 1 --scale 35 --repeats 3 --output arbeit/renderzeiten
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
python "$skill/scripts/run_tool.py" production variants arbeit/bogen.blend --frame 24 --field focal-length --values 35 55 --scale 50 --output arbeit/objektivtest
python "$skill/scripts/run_tool.py" production pack arbeit/bogen.blend --output arbeit/renderpaket
```

Set `--field` (field) to `brennweite` (focal length) to compare framing from the same perspective camera position, `belichtung` (exposure) to vary exposure in stops, or `samples` for Cycles sampling. Pass the values with `--values`. The `sekunden` field measures render and write time per frame in the same Blender session. Shader compilation can slow down the first run. Repeat in reverse order before making a timing decision. Compare the PNGs with `studio.py compare`.

`pack` embeds packable resources in a new `szene.blend`, reopens it and checks Blender’s external file paths. Linked Blender libraries or remaining external files stop the operation. Check the separate transfer of video strips, simulations or add-on dependencies on the target machine. The report records the Blender version and frame range. Use `studio.py render` to produce the handoff frame or sequence.

## Analyze cuts and motion in a reference film

```powershell
python "$skill/scripts/run_tool.py" production reference arbeit/referenz.mp4 --threshold 10 --output arbeit/referenzmessung
```

`referenz.json` reports each frame’s presentation time, brightness change and FFmpeg scene-change score. `schnittkandidaten` lists candidate cuts. Raise the threshold if there are too many. The tool estimates displacement by phase correlation on a 160 × 90 pixel grid. Positive `dx` means rightward image motion and positive `dy` means downward motion. No displacement is reported at cuts or where the signal is weak. A flash can resemble a cut, and a moving foreground can dominate the measurement. Inspect the affected frames to distinguish subject motion from camera motion.

## Master audio locally and document the sources

```powershell
python "$skill/scripts/run_tool.py" production master arbeit/mischung.wav --sources arbeit/dreh/audioquellen.csv --lufs -23 --true-peak -1 --output arbeit/master
```

For every source in the finished mix, record its file, origin, creator, license or own-recording status, evidence and edits in the CSV. Record any uncertainty about origin. Check rights separately from the source log.

The first FFmpeg pass measures integrated loudness and true peak. The second uses those measurements to write `master.wav` as 24-bit PCM at 48 kHz. The tool then measures the output again. `mastering.json` records the measured values, chosen targets and the linear or dynamic method actually used. Choose targets for the intended outlet and listen for speech intelligibility.

## Results from local examples

Two stone-arch shots produced 72 frames at 24 fps, lasting three seconds. Comparing 35 and 55 mm at the same camera position produced two distinct Cycles renders. A test package embedded an external PNG, reopened without external paths and rendered successfully. In a 24-frame test film, the analyzer detected the sole cut at 1.000 s and the prescribed horizontal displacements of +1 and −2 grid pixels per frame. The five-second audio test went from −35.75 to −22.95 LUFS against a target of −23 LUFS. Listening to an actual mix is a separate check.

These workflows use free software and local files. [FFmpeg filters for scene analysis and loudness](https://ffmpeg.org/ffmpeg-filters.html) · [Blender manual on packed data](https://docs.blender.org/manual/en/latest/files/blend/packed_data.html)
