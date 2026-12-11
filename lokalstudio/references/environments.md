# Atmosphere and environment building in Blender

[Set up your project folder](../SKILL.md#set-up-the-specialist-examples).

This example creates an editable coast with four rocks, water, a daylight sky, a red-and-light-colored measuring rod and animated ground fog. The fog banks supply the visible motion. The example requires Blender and uses procedural geometry and shaders throughout.

## Create a coastal scene

Blender runs in the background. Choose a new output filename.

```powershell
$blender = $env:LOKALSTUDIO_BLENDER
if (-not $blender) { $blender = "blender" }
& $blender -b --factory-startup --disable-autoexec --threads 4 --python-exit-code 1 --python "$skill/scripts/landscape.py" -- --demo --output work/kueste.blend
python "$skill/scripts/studio.py" render work/kueste.blend work/kueste-start --start 1 --end 1 --scale 50 --samples 8
python "$skill/scripts/studio.py" render work/kueste.blend work/kueste-ende --start 96 --end 96 --scale 50 --samples 8
```

The exercise has 96 frames at 24 fps. The fixed camera makes it possible to attribute the change from start to finish to the fog banks. For a comparison using the same colors in clear air, run the creation command again with a new output name and `--density 0`. Compare renders at the same frame, resolution and sample count.

## Add selected parts to your project

```powershell
& $blender -b --factory-startup --disable-autoexec --threads 4 work/eigene.blend --python-exit-code 1 --python "$skill/scripts/landscape.py" -- --parts fog,scale-marker --density 0.09 --output work/eigene-mit-nebel.blend
```

The new file contains a collection named **Lokalstudio · Coast**. Older files use the German name **Lokalstudio · Küste**. Choose from `fog`, `rock`, `water`, `sky`, `scale-marker`. Selecting `sky` assigns a new world to the active scene. Use `--camera` to activate the supplied coastal camera. Otherwise an existing scene keeps its camera. Open projects with external textures or libraries using their usual Blender project paths.

The script uses Blender units. The demo uses metric units with a scale factor of 1. Each of the rod’s four alternating colored sections is 0.25 units high. Account for the conversion factor if your project uses a different scale. The water lies around Z = 0. Reposition imported elements to suit the project.

## Ground fog and drifting banks

A 30 × 28 × 3.2 unit box bounds the fog. Its relative local height `h` runs from 0 at the ground to 1 at the top. The shader multiplies the maximum density by `(1 − h)²` and a spatial noise pattern. At equal pattern strength, the density halfway up is one quarter of the ground density and it reaches zero at the top. Peaks and taller buildings remain visible as the outlines near the ground change.

`--density` sets the maximum density (default 0.18). From frames 1 to 96, `--drift` shifts the noise pattern along its X coordinate by 1.6 texture units by default. A negative value reverses direction. Use `--drift 0` for stationary fog. Adjust the fog box’s size and position on the object. Its **Coast · height fog** material nodes (**Küste · Höhennebel** in older files) remain editable.

## Water, rock and sky

The water geometry combines waves traveling in two directions and flattens toward the horizon at its outer edge. A second, finer normal pattern breaks up reflections. The water surface is stationary in this example. Spatial noise deforms four different polygonal rock shapes. A color ramp and fine surface relief vary the appearance of the rock. The shapes are original designs.

The world shader lights the scene with Blender’s daylight sky. Change sun elevation and direction on the Sky Texture node. With camera and exposure fixed, check the rock shadows and reflections. [Blender manual on world lighting](https://docs.blender.org/manual/en/latest/render/lights/world.html)

## Bake an existing Blender world sky

~~~powershell
python "$skill/scripts/run_tool.py" scene-tools sky eigene-szene.blend work/himmel --width 1024 --frame 36
~~~

At the selected frame (`--frame`), the command evaluates the active world with a 360° camera and writes a linear, 32-bit EXR with a 2:1 aspect ratio. `--width` is the output width. Objects, compositing and the sequencer are disabled for the background pass. The resulting orientation can be reused as an equirectangular environment texture. Camera-independent light paths and reflection variants from a direction-dependent world shader may require separate settings.

## Add a bounded mist volume

`--mist 0.008` adds a bounded volume with scattering. Use `--mist 0` for the same scene in clear air. Limit the volume to the space visible in the shot. Compare foreground and background outlines. If both fade equally, check the position and extent of the volume. For grainy light shafts, compare a small crop at a higher Cycles sample count.

## Plan an environment

First model walkable surfaces, building masses and the horizon in the intended units. For reconstruction work, use the source floor plan as a reference. From the final camera position, check whether background shapes intersect the subject’s silhouette or give a false impression of scale. Use instances of the same mesh for repeating parts. Keep lighting separate from geometry for variations in weather or time of day.
