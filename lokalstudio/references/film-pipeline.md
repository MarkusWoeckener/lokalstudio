# Local film production

[Set up your project folder](../SKILL.md#set-up-the-specialist-examples).

Choose unused output paths for new deliverables. The installed package includes the same programs and templates. The examples use Python 3.11 with NumPy, Pillow and SciPy and the configured paths to Blender and FFmpeg.

## Record production decisions

For a new or inherited project, the [guided production round](production-rounds.md) proposes a workflow, tests the shot with the greatest technical uncertainty first and tracks usable images, direction notes, quality measurements and the remaining review budget.

`film_journal.py` saves progress in SQLite. If the idea is still open, `ideas` proposes three lighting and camera concepts with specific review questions. Render sketches with `run_tool.py film-workshop` before writing the shot list. For each round (`round`), record the question, visible differences and decision. Supply `--evidence` (evidence) as often as needed, with optional `--open` (open issues) and `--feedback`. With a free-form goal, handoff (`handoff`) records a technical file check. Select `quer` for landscape format. Confirm `--privacy-reviewed` only after personally reviewing the content for privacy. The tool also checks location fields.

~~~powershell
python "$skill/scripts/film_journal.py" work/film.db ideas --subject Station --effect scale
python "$skill/scripts/film_journal.py" work/film.db start --goal "Show the scale using the maintenance door"
python "$skill/scripts/run_tool.py" film-workshop room work/tag
python "$skill/scripts/run_tool.py" film-workshop night work/nacht
python "$skill/scripts/film_journal.py" work/film.db round --question "Is the material recognizable?" --variant "Day and night" --finding "The brighter sphere shows the outline more clearly." --decision "Daylight" --evidence work/tag/preview.png --evidence work/nacht/preview.png
python "$skill/scripts/film_journal.py" work/film.db history
python "$skill/scripts/film_journal.py" work/film.db handoff work/tag/preview.png --format landscape --privacy-reviewed
~~~

## Sets, cameras and materials

For a project with shot durations, existing cameras and a planned edit, see [brief and shooting plan](film-workshop.md#turn-a-brief-into-a-blender-scene). For custom camera moves, `shot-list` accepts an optional `fps` alongside `shots` in the JSON. It defaults to the scene frame rate. Give camera positions and targets in world coordinates. The transfer replaces intermediate keyframes of the planned channels within each shot and checks the requested poses after Blender evaluates them. Without `--frame` (frame), the preview shows the first planned frame.

`run_tool.py film-workshop` builds editable sets for an interior, night scene, forest, meadow, sea and orbital station. `material` adds material samples. `macro` adds two matching test charts at different distances. World lighting is supplied as a packed HDR environment and as an EXR. Select a preview frame with `--frame`. In the macro study, focus moves from 40 to 54 cm. Apply a complete move with focus, focal length and exposure to an existing perspective camera.

~~~powershell
python "$skill/scripts/run_tool.py" film-workshop orbital work/station
python "$skill/scripts/run_tool.py" film-workshop shot-list work/film --scene work/station/film.blend --shots "$skill/templates/atelier/shots.json"
python "$skill/scripts/run_tool.py" film-workshop sea work/wasser --world "$skill/templates/atelier/sea.json"
python "$skill/scripts/run_tool.py" film-workshop orbital work/gross --world "$skill/templates/atelier/station.json"
python "$skill/scripts/run_tool.py" film-workshop macro work/makro --frame 48
python "$skill/scripts/run_tool.py" material-atlas work/atlas
~~~

In the sea template, `wavelength_m` is wavelength along the X axis and `amplitude_m` is amplitude, both in meters. The value in `scene.json` is measured at the generated mesh vertices. In the station template, `station_radius_m` sets the radius in meters and `scale_marker` adds scale references. An enlarged station can include a 2.10 m door and a 1.76 m figure as scale references.

The atlas generates color, roughness and emission maps for six surfaces with 16 pixels of padding. It supplies the same UV sample set in a packed Blender file and in GLB. `atlas.json` also compares three downsampled texture levels with separately filtered tiles.

For direct comparison with the web focus test, `python "$skill/scripts/run_tool.py" film-workshop optics-comparison work/optik` uses the same angular sizes, test frequencies and focus planes as `web/focus.js`. The charts stand at 26 and 43 cm. The lens is 46 mm, sensor width is 36 mm and aperture is f/1.8. Frame 25 is the final Blender position.

## Render jobs and geometry cache

~~~powershell
python "$skill/scripts/run_tool.py" render-job new work/film/film.blend work/job --start 1 --end 24 --scale 65
python "$skill/scripts/run_tool.py" render-job worker work/job --max 1
python "$skill/scripts/run_tool.py" render-job status work/job
python "$skill/scripts/run_tool.py" render-job worker work/job --name A
python "$skill/scripts/run_tool.py" render-job replace work/job --start 12 --end 14
python "$skill/scripts/run_tool.py" render-job worker work/job --name Nachlauf
~~~

Several local workers (`worker`) can process the same job. Each claims a frame in a transaction. Each worker loads the scene once and keeps it in memory between frames, so one worker is usually enough. Several workers on one machine divide the processor threads and share the graphics card. Select the device with `--device auto`, `cpu` or `gpu`. Orphaned assignments expire after two minutes. When a job resumes, the tool reports mismatches in scene or frame hashes. A new worker repairs missing or corrupt frames. The forecast in worker-seconds uses the durations of completed frames. The first frame of each worker includes Blender startup. For a long film, measure representative cheap and expensive shots first. The prediction assumes comparable subsequent frames.

A complete sequence writes `job/images/frames.json` for editing and review against `job/scene.blend`. After `replace`, the report is available again when all frames are ready. When resuming an older job, `worker` rerenders frames that lack render-time evidence.

To move an idle job, include the audio, direction notes and journal. Pack the whole project folder while no worker is writing to it. Configure the same Blender version and local tools on the destination machine. Concurrent access to the SQLite database over a network share has not been validated.

For a forecast weighted by shot duration, run `python "$skill/scripts/run_tool.py" render-estimate work/film/film.blend work/prognose --per-shot 4`. It renders four samples spread across each shot at the selected resolution. An extra warm-up frame is reported separately. Use `--remeasure` to measure prediction error against all actual frames of the same scene. When planning a farm, also allow for worker startup, file transfer and available parallelism.

~~~powershell
python "$skill/scripts/run_tool.py" film-transfer pack work/projekt work/produktion.zip
python "$skill/scripts/run_tool.py" film-transfer unpack work/produktion.zip work/weiterarbeit
python "$skill/scripts/run_tool.py" scene-cache bake work/station/film.blend "$skill/templates/atelier/cache.json" work/cache
python "$skill/scripts/run_tool.py" scene-cache apply work/station/film.blend "$skill/templates/atelier/detail.json" work/mit-cache --cache work/cache
~~~

`pack` and `unpack` pack and unpack the production. For geometry, `bake` bakes the cache and `apply` applies it. The cache freezes evaluated mesh geometry at the specified frame, including modifiers. Instances share the same stored meshes. In the cache plan, `objects` selects objects and `coarse_ratio` sets the reduction ratio. In the detail plan, `hide_sources` disables the source objects and `settings` selects `Fine` or `Coarse` per frame. The legacy German values `Fein` and `Grob` still work. For moving or deforming parts, choose the intended time explicitly or retain their original animation.

## Check light and atmosphere

~~~powershell
python "$skill/scripts/run_tool.py" scene-test work/tag/film.blend "$skill/templates/atelier/light-measurement.json" work/light-comparison
python "$skill/scripts/run_tool.py" volume-map work/tag/film.blend work/ferndunst --object "Gas domain" --depth 4 --scale 55
~~~

In the test plan, `scale` sets resolution percentage, `variants` lists variants and `disable` names objects to disable. The variants list switches object groups, lights, render engine, EEVEE refraction, volume steps and range. `bisect` (bisect) splits matching object names into two groups. Set `depth` (depth) to repeat the subdivision. Each subset yields images and timings. Repeat measurement pairs before deciding which option is faster. Compilation and shader warm-up can substantially extend the first run.

For a fixed viewpoint, the volume map replaces distant atmosphere with a packed EXR plane. Foreground objects can occlude it. For camera moves with noticeable parallax or changes in nearby lighting, render the actual volume.
