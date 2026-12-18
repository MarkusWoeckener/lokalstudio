---
name: lokalstudio
description: Local 3D production with Blender. Model objects, figures and portraits from reference images or drawings, revise their likeness and investigate visible mismatches. Export 3D-print parts, game meshes and Unreal assets, build three.js and interactive web views, and render films with sound. Use for 3D modeling, materials and lighting, camera moves, image review and engine handoff.
---

# Lokalstudio

Start in the user’s project and keep its inputs, intermediate files and deliverables there. You need a local terminal and the tools for the chosen task. The examples are practice scenes. For reconstructions, take dimensions, material assignments and the state of the object from the project’s sources.

## Review against references

When modeling from references, revising a likeness or investigating a visible mismatch, follow the [multi-view fidelity review](references/fidelity-review.md#review-a-model-against-its-references). It is the completion check for that work. In your own reply to the user, include a line for each of its three reviewers: **Reference fidelity**, **Material appearance**, **Physical plausibility**. On each line give that reviewer's verdict and one observation from a named view, or identify the outstanding check. A short follow-up about a feature reopens that comparison.

## Work safely in Blender

Run automated modeling and exports in a separate background Blender process. Pass the project input and a new output path explicitly.

For an explicitly requested live edit, check the connected session before the first write. Read `bpy.data.filepath`, resolve it to the intended project file, and inspect `bpy.data.is_dirty`. An empty path identifies an unsaved file. If the file differs, use a separate process for the intended input. If opening, reverting or replacing the scene would discard pending work, use a separate process or ask how to preserve the live edits.

## Set up the specialist examples

Set `$skill` to the installed skill folder printed by the installer and run commands from the project folder. Use the existing project folder for its input files or a fresh folder for a practice example, and create `work/` there if needed. Relative paths, including `work/`, refer to that project unless a guide specifies a different base. `$skill` points to bundled tools and templates. Use your Python 3.11 or newer invocation wherever a guide uses `python`.

The guides write commands in PowerShell syntax. In another shell, keep the arguments and translate variables, `&` calls and backtick line continuations. For example, use `skill="$HOME/.agents/skills/lokalstudio"` and `python3 "$skill/scripts/studio.py" --help` in bash or zsh. [Workflows limited to Windows](references/runtime-requirements.md#operating-systems)

## Select a workflow

For a first-render request, follow [Render your first image](references/first-render.md).

### Modeling

- Drawings, character sheets or marked screenshots: [align and weight the reference views](references/model-planning.md#multi-view-references) first, identify the view that governs each feature and check visible deviations before approval. Then [plan the build and measure the finished model](references/model-planning.md#plan-the-build-and-measure-the-finished-model). The [storage-jar tutorial](references/storage-jar/tutorial.md) walks through a model based on a dimensioned drawing.
- A series of overlapping photos of one unchanged subject: [build the model with installed photogrammetry software](references/photo-series.md). Run `photo-series detect` first. Without supported software, use the reference routes in this list. Report the photos placed, whether the scale is known and the deviations you see in the bare surface.
- A part from a drawing, photo or scan: inspect its silhouette and changes of curvature. Where subdivision helps reproduce them, [choose smooth flow, support loops or edge creases locally from the reference](references/model-building.md#choose-edge-controls-from-the-reference). For a curved panel with a continuous dimensioned ledge, use the [profiled-ledge builder](references/model-building.md#curved-panel-with-a-profiled-ledge). For a solid of changing section, [build it from cross sections](references/model-building.md#build-a-solid-from-cross-sections).
- A handle, rail or molding: [sweep the measured section along the project path](references/model-building.md#sweep-a-handle-and-repeat-trim-along-its-path). Supply trim settings when the design repeats an ornament. For a straight railing with editable length and post spacing, [generate its Geometry Nodes modifier](references/model-building.md#edit-railing-length-and-post-spacing).
- Fitted parts whose curvature changes together: [revise the assembly with a shared lattice](references/model-building.md#revise-the-curvature-of-fitted-parts), keeping the project's fixed connections.
- Modular kits: [place the project meshes and inspect their joins](references/model-building.md#assemble-modular-parts) using the project tolerance and textured close-ups.
- A project-specific Blender model generator: [finish each generated mesh](references/model-building.md#finish-a-custom-model) before saving. The bundled modeling commands apply these checks themselves.
- A 3D print: [export the named parts as millimetre STLs and check their geometry](references/print-and-glb.md#export-parts-for-3d-printing) against the final dimensions, wall thickness and mating clearance.
- A GLB handoff: [import it again and verify it](references/print-and-glb.md#verify-a-glb-by-importing-it-again). For single-sided regions seen from different directions, [check their front faces](references/print-and-glb.md#check-the-visible-side-of-a-region).
- Fractured shells and gear trains: [build them from the bundled generators](references/model-building.md#build-a-fractured-shell-and-a-linked-spur-gear-train).

### Figures, faces and garments

- A figure from front and side views: [build it from the two views](references/figure-modeling.md#build-a-figure-from-front-and-side-views). To fit a body to registered views, use [mesh fitting](references/mesh-fitting.md#fit-a-character-to-registered-views).
- A face or portrait from reference photos or views: [build the subject's editable portrait](references/figure-modeling.md#model-a-face-from-project-references) as part of the fidelity review. Turn each likeness finding, for any region of the face, into a [matched-view correction](references/figure-modeling.md#correct-the-likeness-of-any-region) and run it with the skill's command. Report the guarded lip and lid contacts and the outline bands the template cannot follow, such as hair or a beard.
- A portrait that needs to blink or open its mouth: [add and verify its expression controls](references/figure-modeling.md#make-a-portrait-blink-and-open-its-mouth). Show the three poses from the saved portrait cameras.
- A standing humanoid sculpt: [bind the body and check its standing and seated poses](references/garments-and-hair.md#pose-a-humanoid-body).
- Hair: [grow a hairstyle from guide strands](references/garments-and-hair.md#grow-a-hairstyle-from-guide-strands).
- Garments: [fit a close-fitting garment](references/figure-modeling.md#fit-a-close-fitting-garment), [fit a separate garment mesh to the body](references/mesh-fitting.md#fit-a-separate-garment-mesh-to-the-body), [add folds](references/garments-and-hair.md#add-folds-to-an-existing-garment-mesh) or [drape it under gravity](references/garments-and-hair.md#drape-a-garment-under-gravity). To hold a prop, [mount it on a hand anchor](references/garments-and-hair.md#mount-a-prop-on-a-hand-anchor).

### Review and critique

- A reported visual defect: [repeat the disputed image with the original camera before producing the full series](references/fidelity-review.md#recheck-a-reported-defect).
- An outline question: [measure the edge in the original crop](references/image-review.md#check-a-local-photo-crop) or [compare shapes using a photo or render mask](references/image-review.md#compare-shapes-using-a-photo-or-render-mask). For material appearance, compare the same crop in the render and photograph. Identifying a material requires source evidence.
- A camera matched to a photograph: [align it with independent control points](references/film-workshop.md#align-a-camera-to-a-photograph).
- Image critique: [regional review against a reference](references/image-review.md), [blind comparisons between revisions](references/fidelity-review.md#independent-image-comparison), a [reference-free critique](references/image-review.md#automated-review-roles) that records observations, and [film review and revision rounds](references/critique-rounds.md).

### Materials and light

- Material library, custom textures, lighting setups and HDR environments: [material studio](references/material-studio.md). For a material that is not in the library, [create it from a recipe](references/material-studio.md#create-a-material-from-a-recipe) with its real-world dimensions, and [fit the recipe to a reference photo](references/material-studio.md#fit-a-recipe-to-a-reference-photograph) instead of judging renders by eye. For materials shared between Blender and the web, use the [shared PBR library](references/web-components.md#shared-pbr-library-for-blender-and-the-web). To turn a surface photograph into a seamless material of known size, use [photo materials](references/material-studio.md#turn-a-surface-photograph-into-a-seamless-material). To choose between several materials or settings, [render them on one labelled sheet](references/material-studio.md#compare-material-variants-on-one-sheet) and apply the chosen tile by its label.
- Composition of a shot: [plan the composition](references/look-and-lens.md#plan-the-composition). Compare [surface roughness and light](references/material-studio.md#compare-surface-roughness-and-light). To bake an existing world sky to EXR, see [bake a world sky](references/environments.md#bake-an-existing-blender-world-sky).
- Atmosphere and environments: [fog, rock, water and sky](references/environments.md), and [compare light and atmosphere in Cycles and EEVEE](references/film-pipeline.md#check-light-and-atmosphere).

### Game engines

- A game, web or lighter version of an existing model: [hand off a verified game mesh](references/game-handoff.md#hand-off-a-game-mesh-for-a-detailed-model). Pass the detailed source, a triangle budget, a deviation tolerance or both, and any regions that matter most. Report the checks, the deviation in both directions, the texture sizes and the comparison image. A failed check keeps the report; name the failing region or budget. If the model was built from a plan with a revolved vessel, profile sweep or profile ledge builder, [regenerate the game mesh from that plan](references/game-handoff.md#regenerate-a-game-mesh-from-the-construction-plan) instead of reducing it, and name any part the intrusion check reports.
- Engravings from a separate sculpt: [bake the detail source onto its target and check the reimported GLB](references/game-handoff.md#bake-an-engraving-from-a-separate-mesh). For a UV atlas, see [bake an asset for a game engine](references/game-handoff.md#bake-an-asset-for-a-game-engine).
- Replacing an asset already installed in a scene: [verify the replacement in the saved target scene](references/game-engines.md#replace-an-asset-in-a-saved-scene). Measure the source geometry, reopen the saved target, identify the actual instance mesh and material, then repeat the original view.
- A defect seen during gameplay: [replay the player's route and capture the active game viewport](references/game-engines.md#replay-a-reported-gameplay-route).
- Solid surfaces and open passages: [generate collision boxes and test the saved scene](references/game-engines.md#check-collision-shapes-and-passages).
- Unreal and Unity scenes: [cutscene test projects](references/game-engines.md), [Unreal film rendering](references/unreal-film.md) and [measurement rules for engine captures](references/mesh-fitting.md#define-measurements-for-unreal-or-unity-captures). Further engine exports are in [web and game engines](references/web-3d.md).

### Web 3D

- A local web scene, offline viewer or frame sequence: [web 3D](references/web-3d.md). Build sets from a plan with [web components and contact shadows](references/web-components.md), and add [light baking, focus, scrolling, React Three Fiber and budgets](references/web-extensions.md).

### Film and sound

- A film spanning several areas: start with the [production workflow](references/film-pipeline.md). It follows concept variants and a resumable journal through shot lists, render workers, audio tracks and the checked handoff package. For a brief and its review rounds, see [production rounds](references/production-rounds.md).
- Before writing the shot list, [apply look references, calculate lens choices, measure reveals or find similar passages in a reference film](references/look-and-lens.md). To select designs against image goals or transfer reference effects, see [select designs](references/look-and-lens.md#select-designs-against-visual-goals) and [transfer reference effects](references/look-and-lens.md#transfer-reference-effects-to-a-shot-list).
- A Blender film: [render a scene](references/film-production.md#blender-film), [measure render time per shot](references/film-workshop.md#measure-render-time-per-shot), [edit and color-correct](references/film-production.md#camera-and-editing) and [check motion before rendering](references/film-production.md#check-motion-before-rendering).
- Sound: the [sound guide](references/sound.md) covers mixing for position and distance, final film checks, loudness mastering, openly licensed recordings and cutting music to the beat.

## Runtime

The Blender helpers use Python with Pillow and run Blender in the background. Editing requires local FFmpeg. Set `LOKALSTUDIO_BLENDER` or `LOKALSTUDIO_FFMPEG` to select another executable. For Unreal and browsers, use the background workflows in the guides. Obtain the desktop user’s explicit consent before starting interactive previews. For another installation, see [tools, versions and download sources](references/runtime-requirements.md).
