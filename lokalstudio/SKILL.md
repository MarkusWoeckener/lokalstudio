---
name: lokalstudio
description: Model objects from reference images, revise their likeness and investigate visible 3D mismatches. Create and inspect local 3D models, Blender or Unreal films, soundtracks, three.js scenes and interactive 3D views. Use Lokalstudio for material variants, camera moves and transfers to game engines.
---

# Lokalstudio

Load this skill through agent discovery or by its file path. Start in the user’s project and keep its inputs, intermediate files and deliverables there. You need a local terminal and the tools for the chosen task. The examples are practice scenes. For historical reconstructions, take dimensions, material assignments and the state of the building from the project’s sources.

Choose the workflow for the requested output. For sound, go directly to [mixing tracks](references/film-pipeline.md#film-sound-and-final-checks). For a first-render request, follow [Render your first image](references/first-render.md).

When modeling from references, revising a likeness or investigating a visible mismatch, open the [multi-view fidelity review](references/fidelity-review.md#review-a-model-against-its-references). Show the matched views in chat and engage three separate image reviewers. In your own reply to the user, include a line for each reviewer: **Reference fidelity**, **Material appearance**, **Physical plausibility**. On each line give that reviewer's verdict and one observation from a named view, or identify the outstanding check. A short follow-up about a feature reopens that comparison.

When replacing an asset already installed in a scene, [verify the replacement in the saved target scene](references/game-engines.md#replace-an-asset-in-a-saved-scene). Measure the source geometry, reopen the saved target, identify the actual instance mesh and material, then repeat the original view.

Run automated modeling and exports in a separate background Blender process. Pass the project input and a new output path explicitly.

For an explicitly requested live edit, check the connected session before the first write. Read `bpy.data.filepath`, resolve it to the intended project file, and inspect `bpy.data.is_dirty`. An empty path identifies an unsaved file. If the file differs, use a separate process for the intended input. If opening, reverting or replacing the scene would discard pending work, use a separate process or ask how to preserve the live edits.

## Set up the specialist examples

Set `$skill` to the installed skill folder printed by the installer and run the examples in PowerShell from the chosen project folder. Use the existing project folder for its input files or a fresh folder for a practice example. Create `arbeit` there if needed with `New-Item -ItemType Directory -Path arbeit -Force`. Relative paths, including `arbeit/`, refer to that project unless a guide specifies a different base. `$skill` points to bundled tools and templates. Use your Python 3.11 or newer invocation wherever a guide uses `python`.

## Select a workflow

For a 3D print, [export the named parts as millimetre STLs and check their geometry](references/model-building.md#export-parts-for-3d-printing) against the project's final dimensions, wall thickness and mating clearance.

For a standing humanoid sculpt, [bind the body and check its standing and seated poses](references/model-building.md#pose-a-humanoid-body).

When a generated portrait needs to blink or open its mouth, [add and verify its expression controls](references/figure-modeling.md#make-a-portrait-blink-and-open-its-mouth). Show the three poses from the saved portrait cameras.

For a face or portrait from reference photos or views, [build the subject's editable portrait](references/figure-modeling.md#model-a-face-from-project-references) as part of that multi-view review. Turn each likeness finding, for any region of the face, into a [matched-view correction](references/figure-modeling.md#correct-the-likeness-of-any-region) and run it with the skill's command. Report the guarded lip and lid contacts and the outline bands the template cannot follow, such as hair or a beard.

When a revision changes the curvature of fitted parts together, [revise the existing assembly with a shared lattice](references/model-building.md#revise-the-curvature-of-fitted-parts). Use the project's fixed connections and revised dimensions.

When modeling or revising a part from a drawing, photo or scan, inspect its silhouette and changes of curvature. Where subdivision helps reproduce them, [choose smooth flow, support loops or edge creases locally from the reference](references/model-building.md#choose-edge-controls-from-the-reference) as part of the modeling request. For a curved panel with a continuous dimensioned ledge, use the [profiled-ledge builder](references/model-building.md#curved-panel-with-a-profiled-ledge).

For a handle, rail or molding, [sweep the measured section along the project path](references/model-building.md#sweep-a-handle-and-repeat-trim-along-its-path). Supply trim settings when the design repeats an ornament.

For a straight railing with editable length and post spacing, [generate its Geometry Nodes modifier from project dimensions](references/model-building.md#edit-railing-length-and-post-spacing).

For modular kits, [place the project meshes and inspect their joins](references/model-building.md#assemble-modular-parts) using the project tolerance and textured close-ups.

When the user asks for a game, web or lighter version of an existing model, [hand off a verified game mesh](references/material-studio.md#hand-off-a-game-mesh-for-a-detailed-model). Pass the detailed source, a triangle budget, a deviation tolerance or both, and any regions that matter most. Report the checks, the deviation in both directions, the texture sizes and the comparison image. A failed check keeps the report; name the failing region or budget. If the model was built from a plan with a revolved vessel, profile sweep or profile ledge builder, [regenerate the game mesh from that plan](references/material-studio.md#regenerate-a-game-mesh-from-the-construction-plan) instead of reducing it, and name any part the intrusion check reports.

For a game mesh that needs engravings from a separate sculpt, [bake the project’s detail source onto its target and check the reimported GLB](references/material-studio.md#bake-an-engraving-from-a-separate-mesh).

When writing a project-specific Blender model generator, [finish each generated mesh](references/model-building.md#finish-a-custom-model) before saving. The modeling commands below apply their built-in checks automatically.

The numbers match the project’s production areas. Use the commands and plan fields in the linked guide.

For drawings, character sheets or marked screenshots, [align and weight the reference views](references/model-planning.md#multi-view-references) first. Identify the view that governs each feature and check visible deviations before approval. The [storage-jar tutorial](references/storage-jar/tutorial.md) walks through a model based on a dimensioned drawing.

For a reported visual defect, [repeat the disputed image with the original camera before producing the full series](references/fidelity-review.md#recheck-a-reported-defect).

For a defect seen during gameplay, [replay the player's route and capture the active game viewport](references/game-engines.md#replay-a-reported-gameplay-route). For single-sided mesh regions seen from different directions, [check their front faces in the reimported GLB](references/model-building.md#check-the-visible-side-of-a-region).

For a game model with solid surfaces and open passages, [generate collision boxes and test the saved scene in Unreal](references/game-engines.md#check-collision-shapes-and-passages).

For a film spanning several areas, start with the [production workflow](references/film-pipeline.md). It follows concept variants and a resumable journal through shot lists, render workers, audio tracks and the checked handoff package. Before writing the shot list, [apply look references, calculate lens choices, measure reveals or find similar passages in a reference film](references/look-and-lens.md).

For a historical object photograph, [align the camera with independent control points](references/film-workshop.md#align-a-camera-to-a-photograph). For an outline question, [measure the edge in the original crop](references/direction-tools.md#14--check-a-local-photo-crop). For material appearance, compare the same crop in the render and photograph. A [reference-free image critique](references/direction-tools.md#07--automated-review-roles) records observations. Identifying a material requires source evidence.

| Area | Guides |
| --- | --- |
| 00 Production planning | [Brief, review rounds and handoff](references/production-rounds.md), [film plan and schedule](references/film-workshop.md), [designs based on image goals](references/direction-tools.md) |
| 01 Image design | [Looks, lenses, reveals and reference matching](references/look-and-lens.md), [composition and material appearance](references/composition.md), [photo camera alignment](references/film-workshop.md#align-a-camera-to-a-photograph) |
| 02 Blender film | [Render a scene](references/film-production.md#blender-film), [measure time per shot](references/film-workshop.md#measure-render-time-per-shot), [bake a world sky to EXR](references/direction-tools.md) |
| 03 three.js film | [Web scene and frame sequence](references/web-3d.md), [components and contact shadows](references/web-components.md), [light baking and film](references/web-extensions.md) |
| 04 Materials and light | [Material library, custom textures, lighting setups and HDR environments](references/material-studio.md), [shared Blender and web materials](references/web-components.md) |
| 05 Camera, motion and editing | [Editing and color correction](references/film-production.md#camera-and-editing), [apply reference effects and check movement before rendering](references/direction-tools.md) |
| 06 Film sound | [Mix for position and distance](references/film-production.md#film-sound), [master loudness](references/film-workshop.md), [find recordings and cut music to the beat](references/sound-sources.md) |
| 07 Image critique | [Regional image critique](references/image-review.md), [blind comparisons and sequences](references/fidelity-review.md), [film review, CGI indicators, calibration and revision rounds](references/critique-rounds.md) |
| 08 Atmosphere | [Ground fog and moving fog banks](references/environments.md), [compare Cycles and EEVEE](references/film-pipeline.md), [atmosphere in three.js](references/web-extensions.md) |
| 09 Environments | [Modular rock, water and sky](references/environments.md), [build fracture shells and linked gears](references/direction-tools.md) |
| 14 Modeling | [Model plan and dimension checks](references/model-planning.md), [cross sections, grips, folds and GLB round trips](references/model-building.md), [shape study](references/figure-modeling.md), [fit](references/mesh-fitting.md), [multiple views and game budgets](references/fidelity-review.md), [UV atlas](references/material-studio.md#baking-and-handoff-to-game-engines) |
| 15 Game engines | [Unreal and Unity with a standalone Windows player](references/game-engines.md), [Unreal film rendering](references/unreal-film.md), [Godot scene](references/web-3d.md#game-scene-in-godot), [Roblox export with Rojo](references/web-3d.md#generate-a-roblox-model-locally), [apply measurement rules to engine captures](references/mesh-fitting.md) |
| 19 Interactive web 3D | [Offline viewer](references/web-3d.md), [scroll, touch, React Three Fiber, fallback view and budgets](references/web-extensions.md) |

## Runtime

The Blender helpers use Python with Pillow and run Blender in the background. Editing requires local FFmpeg. Set `LOKALSTUDIO_BLENDER` or `LOKALSTUDIO_FFMPEG` to select another executable. For Unreal and browsers, use the background workflows in the guides. Obtain the desktop user’s explicit consent before starting interactive previews. For another installation, see [tools, versions and download sources](references/runtime-requirements.md).
