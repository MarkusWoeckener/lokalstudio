# Local film production

[Set up PowerShell in your project folder](../../SKILL.md#set-up-the-specialist-examples).

Choose unused output paths for new deliverables. The installed package includes the same programs and templates. The examples use Python 3.11 with NumPy, Pillow and SciPy and the configured paths to Blender and FFmpeg.

## Record production decisions

For a new or inherited project, the [guided production round](produktionsrunde.md) proposes a workflow, tests the shot with the greatest technical uncertainty first and tracks usable images, direction notes, quality measurements and the remaining review budget.

`filmjournal.py` saves progress in SQLite. If the idea is still open, `ideen` (ideas) proposes three lighting and camera concepts with specific review questions. Render sketches with `atelier.py` before writing the shot list. For each round (`runde`), record the question, visible differences and decision. Supply `--beleg` (evidence) as often as needed, with optional `--offen` (open issues) and `--feedback`. With a free-form goal, handoff (`uebergabe`) records a technical file check. Select `quer` for landscape format. Confirm `--datenschutz-geprueft` only after personally reviewing the content for privacy. The tool also checks location fields.

~~~powershell
python "$skill/scripts/filmjournal.py" arbeit/film.db ideen --motiv Station --wirkung scale
python "$skill/scripts/filmjournal.py" arbeit/film.db start --ziel "Show the scale using the maintenance door"
python "$skill/scripts/atelier.py" zimmer arbeit/tag
python "$skill/scripts/atelier.py" nacht arbeit/nacht
python "$skill/scripts/filmjournal.py" arbeit/film.db runde --frage "Is the material recognizable?" --variante "Day and night" --befund "The brighter sphere shows the outline more clearly." --entscheidung "Daylight" --beleg arbeit/tag/vorschau.png --beleg arbeit/nacht/vorschau.png
python "$skill/scripts/filmjournal.py" arbeit/film.db stand
python "$skill/scripts/filmjournal.py" arbeit/film.db uebergabe arbeit/tag/vorschau.png --format quer --datenschutz-geprueft
~~~

## Sets, cameras and materials

For a project with shot durations, existing cameras and a planned edit, see [brief and shooting plan](filmwerkstatt.md#turn-a-brief-into-a-blender-scene). For custom camera moves, `shotliste` (shot list) accepts an optional `fps` alongside `shots` in the JSON. It defaults to the scene frame rate. Give camera positions and targets in world coordinates. The transfer replaces intermediate keyframes of the planned channels within each shot and checks the requested poses after Blender evaluates them. Without `--bild` (frame), the preview shows the first planned frame.

`atelier.py` builds editable sets for an interior, night scene, forest, meadow, sea and orbital station. `material` adds material samples. `makro` (macro) adds two matching test charts at different distances. World lighting is supplied as a packed HDR environment and as an EXR. Select a preview frame with `--bild`. In the macro study, focus moves from 40 to 54 cm. Apply a complete move with focus, focal length and exposure to an existing perspective camera.

~~~powershell
python "$skill/scripts/atelier.py" orbital arbeit/station
python "$skill/scripts/atelier.py" shotliste arbeit/film --szene arbeit/station/film.blend --shots "$skill/templates/atelier/shots.json"
python "$skill/scripts/atelier.py" meer arbeit/wasser --welt "$skill/templates/atelier/meer.json"
python "$skill/scripts/atelier.py" orbital arbeit/gross --welt "$skill/templates/atelier/station.json"
python "$skill/scripts/atelier.py" makro arbeit/makro --bild 48
python "$skill/scripts/materialatlas.py" arbeit/atlas
~~~

In the sea template, `wellenlaenge_m` is wavelength along the X axis and `amplitude_m` is amplitude, both in meters. The value in `szene.json` is measured at the generated mesh vertices. In the station template, `stationsradius_m` sets the radius in meters and `massstab` adds scale references. An enlarged station can include a 2.10 m door and a 1.76 m figure as scale references.

The atlas generates color, roughness and emission maps for six surfaces with 16 pixels of padding. It supplies the same UV sample set in a packed Blender file and in GLB. `atlas.json` also compares three downsampled texture levels with separately filtered tiles.

For direct comparison with the web focus test, `python "$skill/scripts/atelier.py" optikvergleich arbeit/optik` uses the same angular sizes, test frequencies and focus planes as `web/focus.js`. The charts stand at 26 and 43 cm. The lens is 46 mm, sensor width is 36 mm and aperture is f/1.8. Frame 25 is the final Blender position.

## Render jobs and geometry cache

~~~powershell
python "$skill/scripts/renderauftrag.py" neu arbeit/film/film.blend arbeit/job --von 1 --bis 24 --skala 65
python "$skill/scripts/renderauftrag.py" arbeiter arbeit/job --max 1
python "$skill/scripts/renderauftrag.py" status arbeit/job
python "$skill/scripts/renderauftrag.py" arbeiter arbeit/job --name A
python "$skill/scripts/renderauftrag.py" ersetzen arbeit/job --von 12 --bis 14
python "$skill/scripts/renderauftrag.py" arbeiter arbeit/job --name Nachlauf
~~~

Several local workers (`arbeiter`) can process the same job. Each claims a frame in a transaction. Orphaned assignments expire after two minutes. When a job resumes, the tool reports mismatches in scene or frame hashes. A new worker repairs missing or corrupt frames. The forecast in worker-seconds uses the durations of completed frames, including Blender startup. For a long film, measure representative cheap and expensive shots first. The prediction assumes comparable subsequent frames.

A complete sequence writes `job/bilder/frames.json` for editing and review against `job/szene.blend`. After `ersetzen` (replace), the report is available again when all frames are ready. When resuming an older job, `arbeiter` rerenders frames that lack render-time evidence.

To move an idle job, include the audio, direction notes and journal. Pack the whole project folder while no worker is writing to it. Configure the same Blender version and local tools on the destination machine. Concurrent access to the SQLite database over a network share has not been validated.

For a forecast weighted by shot duration, run `python "$skill/scripts/renderprognose.py" arbeit/film/film.blend arbeit/prognose --je-einstellung 4`. It renders four samples spread across each shot at the selected resolution. An extra warm-up frame is reported separately. Use `--nachmessen` to measure prediction error against all actual frames of the same scene. When planning a farm, also allow for worker startup, file transfer and available parallelism.

~~~powershell
python "$skill/scripts/filmtransport.py" packen arbeit/projekt arbeit/produktion.zip
python "$skill/scripts/filmtransport.py" auspacken arbeit/produktion.zip arbeit/weiterarbeit
python "$skill/scripts/szenencache.py" backen arbeit/station/film.blend "$skill/templates/atelier/cache.json" arbeit/cache
python "$skill/scripts/szenencache.py" einsetzen arbeit/station/film.blend "$skill/templates/atelier/detail.json" arbeit/mit-cache --cache arbeit/cache
~~~

`packen` and `auspacken` pack and unpack the production. For geometry, `backen` bakes the cache and `einsetzen` applies it. The cache freezes evaluated mesh geometry at the specified frame, including modifiers. Instances share the same stored meshes. In the cache plan, `objekte` selects objects and `grob` sets the reduction ratio. In the detail plan, `quelle_aus` disables the source objects and `einstellungen` selects `Fein` (fine) or `Grob` (coarse) per frame. For moving or deforming parts, choose the intended time explicitly or retain their original animation.

## Check light and atmosphere

~~~powershell
python "$skill/scripts/szenentest.py" arbeit/tag/film.blend "$skill/templates/atelier/lichtmessung.json" arbeit/lichtvergleich
python "$skill/scripts/volumenkarte.py" arbeit/tag/film.blend arbeit/ferndunst --objekt Gasdomäne --tiefe 4 --skala 55
~~~

In the test plan, `skala` sets resolution percentage, `varianten` lists variants and `aus` names objects to disable. The variants list switches object groups, lights, render engine, EEVEE refraction, volume steps and range. `halbieren` (bisect) splits matching object names into two groups. Set `tiefe` (depth) to repeat the subdivision. Each subset yields images and timings. Repeat measurement pairs before deciding which option is faster. Compilation and shader warm-up can substantially extend the first run.

For a fixed viewpoint, the volume map replaces distant atmosphere with a packed EXR plane. Foreground objects can occlude it. For camera moves with noticeable parallax or changes in nearby lighting, render the actual volume.

## Film sound and final checks

In a fresh project, generate the source WAVs, copy the bundled cue plan beside the bank and then mix. Choose a fresh `audio` folder. Paths inside the plan are relative to the plan file.

~~~powershell
python -B "$skill/scripts/audio_workshop.py" bank audio/bank
if ($LASTEXITCODE -ne 0) { throw "Sound bank preparation failed." }
Copy-Item -LiteralPath "$skill/templates/atelier/audio.json" -Destination audio/plan.json -ErrorAction Stop
python -B "$skill/scripts/audio_workshop.py" mix audio/plan.json audio/stems
~~~

The example writes a two-second stereo mix to `audio/stems/mix.wav` and separate Wind, Drive and Contact tracks. Set `duration` and each cue's `start` in seconds. Each cue names its source `file` and output `track`. Use `db` for level, `distance_m` for distance and `pan` or `end_pan` for stereo positions from −1 to +1.

For a separate music, speech or film check, supply your own recordings and rendered film.

~~~powershell
python "$skill/scripts/tonatelier.py" takte musik.wav --schnitt 1.0 1.5
python "$skill/scripts/tonatelier.py" ausschnitt musik.wav arbeit/ausschnitt.wav --dauer 2 --schnitt 1.0 1.5
python "$skill/scripts/tonatelier.py" sprache sprachspur.wav filmmischung.wav
python "$skill/scripts/filmpruefung.py" referenz.mp4 film.mp4 arbeit/filmcheck.json --schnittschwelle 5 --ton-erforderlich
~~~

Listen to the WAV tracks individually. The report gives silence, peak levels and masking for each track. Beat detection uses measured onsets. Match the meter and phrase start to the music. STOI compares a clean, time-aligned speech recording with the mix. The package includes version 0.4.1 of the MIT-licensed Python implementation for offline use. [pystoi implementation and method](https://github.com/mpariente/pystoi)

The film check decodes video and audio. It compares dimensions, frame count, timestamps, duration, candidate cuts, frozen frames and measurable displacements on a 160 × 90 pixel analysis grid. It reports brightness, edge signal and possible technical issues for each shot. Calibrate the threshold against known cuts in the reference film. Inspect the relevant frames for dissolves, camera rotation, parallax and intentionally abrupt transitions. Technical deviations return exit code 2.
