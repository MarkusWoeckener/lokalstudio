---
name: lokalstudio
description: Create and inspect local 3D models, Blender or Unreal films, soundtracks, three.js scenes and interactive 3D views. Use Lokalstudio for material variants, camera moves and transfers to game engines.
---

# Lokalstudio

[Deutsch](SKILL.de.md)

Load this skill through agent discovery or by its file path. Start with the user’s project. Run commands from the installed skill folder, where the reference guides’ relative paths resolve. Use explicit project paths for inputs and outputs. You need a local terminal and the tools for the chosen task. The examples are practice scenes. For historical reconstructions, take dimensions, material assignments and the state of the building from the project’s sources.

## First render

From PowerShell in the installed skill folder, use Python 3.11 or newer with Pillow and a local Blender installation. Choose an unused project folder for the output.

```powershell
$project = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Lokalstudio-Example'
py -3.11 scripts/studio.py --help
py -3.11 scripts/studio.py example "$project\arch.blend"
py -3.11 scripts/studio.py render "$project\arch.blend" "$project\frames" --start 1 --end 1 --scale 25 --samples 2
```

Verify that `frames/frame-000001.png` in the project opens as a 320 × 180 PNG. For an existing scene, start with `render`. For a film, render the required frames and use `cut` with an [edit plan](references/produktion.md#kamera-und-schnitt) to create an MP4. The workflow runs locally without an agent, account or network connection.

## Select a workflow

The specialist guides below are in German. The numbers match the project’s production areas.

For drawings, character sheets or marked screenshots, [align and weight the reference views](references/modellplanung.md#mehransichtsvorlagen) first. Identify the view that governs each feature and check visible deviations before approval. The same guide covers checking dimensions on the mesh and comparing outlines with photographs.

For a film spanning several areas, start with the [production workflow](references/atelier.md). It follows concept variants and a resumable journal through shot lists, render workers, audio tracks and the checked handoff package. Before writing the shot list, [apply look references, calculate lens choices, measure reveals or find similar passages in a reference film](references/gestaltung-index.md).

For a historical object photograph, [align the camera with independent control points](references/filmwerkstatt.md#kamera-am-foto-ausrichten). For an outline question, [measure the edge in the original crop](references/regie-werkzeuge.md#14--lokalen-fotoausschnitt-prüfen). For material appearance, compare the same crop in the render and photograph. A [reference-free image critique](references/regie-werkzeuge.md#07--automatische-prüfrollen) records observations. Identifying a material requires source evidence.

| Area | Guides |
| --- | --- |
| 00 Production planning | [Brief, review rounds and handoff](references/produktionsrunde.md), [film plan and schedule](references/filmwerkstatt.md), [designs based on image goals](references/regie-werkzeuge.md) |
| 01 Image design | [Looks, lenses, reveals and reference matching](references/gestaltung-index.md), [composition and material appearance](references/bildgestaltung.md), [photo camera alignment](references/filmwerkstatt.md#kamera-am-foto-ausrichten) |
| 02 Blender film | [Render a scene](references/produktion.md#blender-film), [measure time per shot](references/filmwerkstatt.md#renderzeiten-je-einstellung), [bake a world sky to EXR](references/regie-werkzeuge.md) |
| 03 three.js film | [Web scene and frame sequence](references/web-engine.md), [components and contact shadows](references/web-bauteile.md), [light baking and film](references/web-erweiterung.md) |
| 04 Materials and light | [Material library, custom textures, lighting setups and HDR environments](references/materialstudio.md), [shared Blender and web materials](references/web-bauteile.md) |
| 05 Camera, motion and editing | [Editing and color correction](references/produktion.md#kamera-und-schnitt), [apply reference effects and check movement before rendering](references/regie-werkzeuge.md) |
| 06 Film sound | [Mix for position and distance](references/produktion.md#filmton), [master loudness](references/filmwerkstatt.md), [find recordings and cut music to the beat](references/tonquellen.md) |
| 07 Image critique | [Regional image critique](references/bildkritik.md), [blind comparisons and sequences](references/abnahme.md), [film review, CGI indicators, calibration and revision rounds](references/kritikrunden.md) |
| 08 Atmosphere | [Ground fog and moving fog banks](references/landschaft.md), [compare Cycles and EEVEE](references/atelier.md), [atmosphere in three.js](references/web-erweiterung.md) |
| 09 Environments | [Modular rock, water and sky](references/landschaft.md), [build fracture shells and linked gears](references/regie-werkzeuge.md) |
| 14 Modeling | [Model plan and dimension checks](references/modellplanung.md), [cross sections, grips, folds and GLB round trips](references/modellbau.md), [shape study](references/formstudie.md), [fit](references/passform-engine.md), [multiple views and game budgets](references/abnahme.md), [UV atlas](references/materialstudio.md#backen-und-übergabe-an-spiel-engines) |
| 15 Game engines | [Unreal and Unity with a standalone Windows player](references/enginevergleich.md), [Unreal film rendering](references/unreal.md), [apply measurement rules to engine captures](references/passform-engine.md) |
| 19 Interactive web 3D | [Offline viewer](references/web-engine.md), [scroll, touch, React Three Fiber, fallback view and budgets](references/web-erweiterung.md) |

## Runtime

The Blender helpers use Python with Pillow and run Blender in the background. Editing requires local FFmpeg. Set `LOKALSTUDIO_BLENDER` or `LOKALSTUDIO_FFMPEG` to select another executable. For Unreal and browsers, use the background workflows in the guides. Obtain the desktop user’s explicit consent before starting interactive previews. For another installation, see [tools, versions and download sources](references/laufzeiten.md).
