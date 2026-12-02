---
name: lokalstudio
description: Create and inspect local 3D models, Blender or Unreal films, soundtracks, three.js scenes and interactive 3D views. Use Lokalstudio for material variants, camera moves and transfers to game engines.
---

# Lokalstudio

[Deutsch](SKILL.de.md)

Load this skill through agent discovery or by its file path. Start with the user’s project. Run commands from the installed skill folder, where the reference guides’ relative paths resolve. Use explicit project paths for inputs and outputs. You need a local terminal and the tools for the chosen task. The examples are practice scenes. For historical reconstructions, take dimensions, material assignments and the state of the building from the project’s sources.

## First render

Run automated modeling and exports in a separate background Blender process. Pass the intended project input and a new output path explicitly. The commands below use this workflow.

For an explicitly requested live edit, check the connected session before the first write. Read `bpy.data.filepath`, resolve it to the intended project file, and inspect `bpy.data.is_dirty`. An empty path identifies an unsaved file. If the file differs, use a separate process for the intended input. If opening, reverting or replacing the scene would discard pending work, use a separate process or ask how to preserve the live edits.

From PowerShell in the installed skill folder, use Python 3.11 or newer with Pillow and a local Blender installation. Choose an unused project folder for the output.

```powershell
$project = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Lokalstudio-Example'
py -3.11 scripts/studio.py --help
py -3.11 scripts/studio.py example "$project\arch.blend"
py -3.11 scripts/studio.py render "$project\arch.blend" "$project\frames" --start 1 --end 1 --scale 25 --samples 2
```

Verify that `frames/frame-000001.png` in the project opens as a 320 × 180 PNG. For an existing scene, start with `render`. For a film, render the required frames and use `cut` with an [edit plan](references/en/produktion.md#camera-and-editing) to create an MP4. The workflow runs locally without an agent, account or network connection.

## Select a workflow

The numbers match the project’s production areas. Run examples from the installed skill folder. Keep German command names, configuration keys and material IDs as shown.

For drawings, character sheets or marked screenshots, [align and weight the reference views](references/en/modellplanung.md#multi-view-references) first. Identify the view that governs each feature and check visible deviations before approval. The same guide covers checking dimensions on the mesh and comparing outlines with photographs.

For a film spanning several areas, start with the [production workflow](references/en/atelier.md). It follows concept variants and a resumable journal through shot lists, render workers, audio tracks and the checked handoff package. Before writing the shot list, [apply look references, calculate lens choices, measure reveals or find similar passages in a reference film](references/en/gestaltung-index.md).

For a historical object photograph, [align the camera with independent control points](references/en/filmwerkstatt.md#align-a-camera-to-a-photograph). For an outline question, [measure the edge in the original crop](references/en/regie-werkzeuge.md#14--check-a-local-photo-crop). For material appearance, compare the same crop in the render and photograph. A [reference-free image critique](references/en/regie-werkzeuge.md#07--automated-review-roles) records observations. Identifying a material requires source evidence.

| Area | Guides |
| --- | --- |
| 00 Production planning | [Brief, review rounds and handoff](references/en/produktionsrunde.md), [film plan and schedule](references/en/filmwerkstatt.md), [designs based on image goals](references/en/regie-werkzeuge.md) |
| 01 Image design | [Looks, lenses, reveals and reference matching](references/en/gestaltung-index.md), [composition and material appearance](references/en/bildgestaltung.md), [photo camera alignment](references/en/filmwerkstatt.md#align-a-camera-to-a-photograph) |
| 02 Blender film | [Render a scene](references/en/produktion.md#blender-film), [measure time per shot](references/en/filmwerkstatt.md#measure-render-time-per-shot), [bake a world sky to EXR](references/en/regie-werkzeuge.md) |
| 03 three.js film | [Web scene and frame sequence](references/en/web-engine.md), [components and contact shadows](references/en/web-bauteile.md), [light baking and film](references/en/web-erweiterung.md) |
| 04 Materials and light | [Material library, custom textures, lighting setups and HDR environments](references/en/materialstudio.md), [shared Blender and web materials](references/en/web-bauteile.md) |
| 05 Camera, motion and editing | [Editing and color correction](references/en/produktion.md#camera-and-editing), [apply reference effects and check movement before rendering](references/en/regie-werkzeuge.md) |
| 06 Film sound | [Mix for position and distance](references/en/produktion.md#film-sound), [master loudness](references/en/filmwerkstatt.md), [find recordings and cut music to the beat](references/en/tonquellen.md) |
| 07 Image critique | [Regional image critique](references/en/bildkritik.md), [blind comparisons and sequences](references/en/abnahme.md), [film review, CGI indicators, calibration and revision rounds](references/en/kritikrunden.md) |
| 08 Atmosphere | [Ground fog and moving fog banks](references/en/landschaft.md), [compare Cycles and EEVEE](references/en/atelier.md), [atmosphere in three.js](references/en/web-erweiterung.md) |
| 09 Environments | [Modular rock, water and sky](references/en/landschaft.md), [build fracture shells and linked gears](references/en/regie-werkzeuge.md) |
| 14 Modeling | [Model plan and dimension checks](references/en/modellplanung.md), [cross sections, grips, folds and GLB round trips](references/en/modellbau.md), [shape study](references/en/formstudie.md), [fit](references/en/passform-engine.md), [multiple views and game budgets](references/en/abnahme.md), [UV atlas](references/en/materialstudio.md#baking-and-handoff-to-game-engines) |
| 15 Game engines | [Unreal and Unity with a standalone Windows player](references/en/enginevergleich.md), [Unreal film rendering](references/en/unreal.md), [apply measurement rules to engine captures](references/en/passform-engine.md) |
| 19 Interactive web 3D | [Offline viewer](references/en/web-engine.md), [scroll, touch, React Three Fiber, fallback view and budgets](references/en/web-erweiterung.md) |

## Runtime

The Blender helpers use Python with Pillow and run Blender in the background. Editing requires local FFmpeg. Set `LOKALSTUDIO_BLENDER` or `LOKALSTUDIO_FFMPEG` to select another executable. For Unreal and browsers, use the background workflows in the guides. Obtain the desktop user’s explicit consent before starting interactive previews. For another installation, see [tools, versions and download sources](references/en/laufzeiten.md).
