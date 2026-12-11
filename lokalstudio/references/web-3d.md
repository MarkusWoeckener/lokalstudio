# Run web 3D and game engines locally

[Set up PowerShell in your project folder](../SKILL.md#set-up-the-specialist-examples). Stay in the project folder for these examples. The setup below marks each copy with its example type. On reuse it checks the marker and entry file. If a name already belongs to another folder or an older unmarked copy, leave it in place and choose a fresh name by changing the first line of the block. Keep the selected folder variable for the following commands.

## Interactive web scene

`$web/index.html` displays the waterwheel or your own GLB model. The `$web/vendor` folder includes three.js 0.180.0, its matching GLTFLoader and their MIT licence. Serve the files in your working copy over local HTTP. [Installing three.js](https://threejs.org/manual/en/installation.html) · [GLTFLoader](https://threejs.org/docs/pages/GLTFLoader.html)

```powershell
$web = 'web'
python -B "$skill/scripts/project_copy.py" web "$web"
if ($LASTEXITCODE -ne 0) { throw "Choose a new destination, for example web-preview, and rerun this block." }
python -m http.server 8771 --bind 127.0.0.1 --directory "$web"
```

Open `http://127.0.0.1:8771/`. To use your own model, place a file such as `modell.glb` in the web working copy and open `http://127.0.0.1:8771/?model=modell.glb`. The viewer centres the model for preview and can play its first embedded animation clip. The original file retains its dimensions in metres. For offline exchange, export a self-contained GLB with embedded textures and no Draco, Meshopt or KTX2 extensions.

Use Tab to reach **Camera angle**, **Zoom**, **Camera shot** and **Play animation**. Press Space on **Play animation** to start or pause motion. The button shows its pressed state. Drag to rotate, or hold Shift and use the mouse wheel to zoom. Motion starts on user input and stops when the system preference changes to reduced motion. After a temporary WebGL context loss, the camera state is restored with motion paused. The page reports WebGL errors as text. Stop the server with Ctrl+C when finished. [WebGL context restoration](https://developer.mozilla.org/en-US/docs/Web/API/HTMLCanvasElement/webglcontextrestored_event)

## Camera and frame export

Use the web working copy created above for export. In `$web/world.js`, `buildWaterwheel` creates the geometry. `$web/scene.js` sets the camera position, target and time. The exporter supports a wide shot (`wide`), close-up (`detail`) and timed camera move (`tracking`). Aim a close-up at the feature you want to show. The centre of a large object can be some distance from the intended focus point.

```powershell
node "$web/render.mjs" work/web-bilder 48 24
node "$web/render.mjs" work/fahrt 48 24 tracking meine-szene.glb
node "$web/render.mjs" work/detail 24 24 detail --samples 8 --shutter 0.5 --aperture 0.035
```

The first example outputs two seconds of motion as 48 PNGs at 960 × 540 pixels. Use a new or empty target folder. One sample is sufficient for preview. With multiple samples, the tool averages exposures in linear RGB. `--shutter` sets exposure time as a fraction of the frame duration. `--aperture` sets lens radius in preview scene units. Multiple offset camera views sharing a focus target approximate depth of field geometrically. Process the resulting sequence with the local film-editing workflow.

The exporter runs Chrome or Edge without a visible window, using software WebGL and a local `playwright-core` package. It reads page data from your `$web/` working copy and any GLB you provide. For an unchanged example, you can also run `node "$skill/web/render.mjs" work/web-bilder 48 24` from the project folder. On other installations, set `STUDIO_CHROMIUM` to the Chromium executable and `STUDIO_PLAYWRIGHT` to the local package directory. The interactive viewer itself only needs the browser. Each export reports load time, triangle count, draw calls, and median and 95th-percentile times for capturing and writing a PNG. These times include image compression.

### Bake the lighting

The metal axle reflects a locally generated studio environment. PBR material roughness controls the sharpness of the reflection. Moving objects do not reflect one another. The waterwheel floor also uses `floor-indirect.png`, baked in Blender Cycles. It contains the indirect diffuse light contribution from the stationary bearings. You can adjust direct lighting in three.js. The viewer omits the example lightmap for imported models. [three.js material properties](https://threejs.org/docs/pages/MeshStandardMaterial.html) · [Cycles baking](https://docs.blender.org/manual/en/latest/render/cycles/baking.html)

```powershell
blender --background --factory-startup --threads 3 --python-exit-code 1 --python "$skill/web/bake_light.py" -- work/boden.png
blender --background --disable-autoexec meine-szene.blend --python-exit-code 1 --python "$skill/web/bake_light.py" -- work/wand.png --object Wand --size 512 --samples 64
```

Replace `blender` with your local Blender executable if necessary. The receiver needs an active, non-overlapping UV map. The helper saves only the new PNG. In your web material, assign the receiver UVs to the lightmap channel. Bake again if the lighting or static geometry changes.

## Game scene in Godot

TODO (#124): this workflow is a demo scene; importing a project asset still needs the manual step below.

`$game/project.godot` loads a standalone 3D scene with a camera, light, ground and moving wheel. `$game/waterwheel.gd` holds the geometry and animation. Change `radians_per_second` to set the speed. Set the optional `imported_scene` field in `main.tscn` to replace the generated wheel with an imported model.

```powershell
$game = 'game'
python -B "$skill/scripts/project_copy.py" game "$game"
if ($LASTEXITCODE -ne 0) { throw "Choose a new destination, for example game-preview, and rerun this block." }
$godot = (Get-Command godot -ErrorAction Stop).Source
& $godot --headless --path "$game" --fixed-fps 60 --quit-after 180 -- --studio-test
```

The test loads the entire scene. After twelve physics steps it checks the meshes, active camera and measurable rotation. To test an asset from Blender, first export a `.glb` with embedded materials and the correct origin into the folder selected by `$game`. From the project folder run `& $godot --headless --path "$game" --import`. Register the asset as a `PackedScene` in `$game/main.tscn` and assign it to the wheel with `imported_scene = ExtResource("…")`. Run the test again and compare the reported mesh count with your model. Judge the camera and lighting from an actual render in the target project. [Godot command line](https://docs.godotengine.org/en/stable/tutorials/editor/command_line_tutorial.html)

The portable Windows runtime came from the official Godot 4.5.1 release. The downloaded ZIP had SHA-256 `defccc78669e644861b4247626b01ae362cd9f23975edf19c8bfd2eb1f6a1783`. [Godot release](https://github.com/godotengine/godot-builds/releases/tag/4.5.1-stable) · [Godot licence](https://godotengine.org/license/)

For a cutscene, add `--studio-cutscene` after `--studio-test` in the same command. In the Godot scene, enable `play_cutscene` for the same sequence. The camera moves forward in the wide shot and cuts to a close-up at 2.0 seconds. Both shots use the physics clock.

## Import a Blender asset into Unity

```powershell
python "$skill/scripts/engine_unity.py" work/modell.fbx work/neues-unity-projekt
```

The tool creates a separate project with an empty package manifest. The installed editor imports the FBX in batch mode without a graphics window, creates a camera and light, saves `Assets/StudioScene.unity` and reloads the scene. `studio-result.json` records the Unity version, renderer information, triangle count and dimensions in Unity units. Check `studio-unity.log` for import and licensing diagnostics. Existing projects remain intact. If multiple versions are installed, the helper selects the highest version number it finds. Set `LOKALSTUDIO_UNITY` to select a specific editor. Unity requires a valid local activation and access to its licence service. Godot is also available as a free engine. [Unity batch mode](https://docs.unity3d.com/6000.0/Documentation/Manual/EditorCommandLineArguments.html)

## Generate a Roblox model locally

TODO (#125): this export covers cuboids and bounding boxes only; real mesh export is not implemented yet.

```powershell
blender --background --disable-autoexec bauwerk.blend --python-exit-code 1 --python "$skill/scripts/engine_roblox.py" -- work/bauwerk.rbxmx
```

The helper sends Blender cuboids to the free local Rojo compiler to create a native model with anchored block Parts. Choose human-readable `.rbxmx` or binary `.rbxm` output. World position, rotation, size and basic material colour are preserved. The default scale is 0.28 m per stud. Use `--metres-per-stud` if the project uses a different scale. `--selected` limits the export to selected meshes. [Roblox units](https://create.roblox.com/docs/physics/units) · [Rojo data types](https://rojo.space/docs/v7/properties/)

With `--bounds`, the helper can export arbitrary meshes as explicitly named bounding boxes for collision or blockouts. By default it reports shapes that block Parts cannot represent. To transfer the actual complex surface, use the separate FBX/mesh import in Roblox Studio. The local workflow creates model files without signing in or publishing. Provide Rojo 7.7.1 through `LOKALSTUDIO_ROJO` or on PATH. The official ZIP had SHA-256 `d4dfa3493a1613a43fc87312d6dac660d7c8bf38e6a99aa5dcd0d26154ba0b82`. [Rojo release](https://github.com/rojo-rbx/rojo/releases/tag/v7.7.1) · [Roblox export requirements](https://create.roblox.com/docs/art/modeling/export-requirements)

## Recorded test results

- **Web viewer.** Chrome produced three distinct 960 × 540 PNGs without a visible window. Comparing them confirmed movement in the wheel area. Setting the angle to −50° changed both the camera image and the angle label. Start and stop changed the control state and status text.
- **Godot.** Godot 4.5.1 reported 25 wheel meshes and −0.160 radians after twelve physics steps. A GLB test sphere created in Blender 5.3 was imported and loaded in a fresh project copy. It showed one mesh and the same rotation. This Godot test verified the scene, import and runtime behaviour. It produced no engine render.
- **Web exports and controls.** Local tests produced twelve distinct frames of the camera move, loaded a custom GLB and rendered a close-up with four exposures. The twelve-frame run used 2,182 triangles and 31 draw calls. The page was ready after 817 ms. On software WebGL, median and 95th-percentile PNG export times were 86 and 315 ms in that run. Dragging, scroll zoom, pausing on a change to reduced motion, and context loss and restoration were tested in an isolated browser. It recorded zero requests to external addresses.
- **Game engines.** The Godot cutscene reached the close-up after 150 physics steps. Unity 6000.6.2f1 imported a Blender cube with one renderer, twelve triangles and dimensions of 2 × 2 × 2 units. Both tests inspected engine state. Evaluating the image composition requires a render from the target engine.
- **Roblox handoff.** Rojo's XML for a cuboid rotated by 90° had dimensions of 2 × 3 × 4 studs, position (5, 2, −10) and the expected rotation matrix. The default mode rejected a sphere. With the explicit bounding-box option it was exported as “Hülle Kugel” (sphere bounding box). This offline test did not include a Roblox Studio play session.
