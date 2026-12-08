# A cutscene for Unity and Unreal

[Set up PowerShell in your project folder](../../SKILL.md#set-up-the-specialist-examples).

Two characters pass a gold ball. The left hand reaches the ball at frame 13 and holds still through frame 18. The ball then moves to the right, the camera recoils sideways, and the film cuts to a second shot at frame 28. The film runs for two seconds at 24 frames per second. Both engines read the same character dimensions, motion keys and camera data.

## Create test projects

On Windows you need a working local Unity Editor with Windows Build Support or an Unreal Editor with Movie Render Queue, plus FFmpeg and Python 3. The grooved prop also requires Blender. Choose new project directories and a new FBX output path. Each engine command creates a separate project, image sequence, soundtrack and finished MP4.

```powershell
$ffmpeg = (Get-Command ffmpeg -ErrorAction Stop).Source
$unreal = (Get-Command UnrealEditor-Cmd -ErrorAction Stop).Source
$blender = (Get-Command blender -ErrorAction Stop).Source
& $blender -b --factory-startup -P "$skill/scripts/engine_ball_blender.py" -- Kugel.fbx
python "$skill/scripts/engine_encounter.py" unity UnityFilm --prop Kugel.fbx --ffmpeg $ffmpeg
python "$skill/scripts/engine_encounter.py" unreal UnrealFilm --editor $unreal --prop Kugel.fbx --ffmpeg $ffmpeg
python "$skill/scripts/engine_verify.py" --unity UnityFilm --unreal UnrealFilm --ffmpeg $ffmpeg
```

Unity writes a standalone Windows player to `Player/Encounter.exe`. Distribute the entire `Player` folder. When launched manually, the player loops the sequence. The automated image test runs the player on its own hidden Windows desktop. Unreal creates the map `/Game/Film/Set`, the editable Level Sequence `/Game/Film/Clip` and the MRQ preset `/Game/Film/PNG`. Unreal also captures its frames on a separate Windows desktop. The working editor remains available during both workflows.

## Adapt the scene

In `score.json`, shared positions are in metres, with coordinates ordered right, depth, height. Each camera has a position, target, vertical field of view and starting frame. The sideways camera response is under `reaction`. Pass your modified file to both commands with `--score MeinFilm.json`. For the object `Ball`, `--prop` accepts a centred static FBX prop one metre in diameter. Both engines use a built-in sphere by default.

The contact sound is synthesized locally and supplied as a WAV and as an audio track in the finished film. Unity loads it as an AudioClip and Unreal as a SoundWave on a Sequencer audio track. FFmpeg combines the timed WAV with the engine frames in the MP4. The acceptance check measures sound onset from the decoded AAC track without using speakers.

## Check collision shapes and passages

Start from the game's visible model and a list of the surfaces that should block movement. Export the model as one static, self-contained GLB mesh with its transforms applied at the project origin. Define the collision intent in a separate JSON file. The [arch plan](../examples/collision/arch.json) and [visible arch](../examples/collision/arch.glb) are a working pair.

Use the model's glTF axes (X right, Y up, Z toward the viewer) and metres. For each axis-aligned box, set a unique `name`, `center` and full `size`. Name each sphere sweep and set its `start`, `end`, `radius` and expected first `hit`. Use a box name for a blocking surface or `null` for a clear passage. The example requests collision on the two pillars.

```powershell
$example = Join-Path $skill 'references/examples/collision'
$tool = Join-Path $skill 'scripts/collision_shapes.py'
python $tool godot "$example/arch.glb" "$example/arch.json" ArchGodot
$editor = (Get-Command UnrealEditor-Cmd -ErrorAction Stop).Source
python $tool unreal "$example/arch.glb" "$example/arch.json" ArchUnreal --editor $editor
```

Choose a new output directory for each run. Godot 4 can open the generated `project.godot` and its editable `collision.tscn`. If Unreal is outside your PATH, set `$editor` to the full path of your installed `UnrealEditor-Cmd.exe`. The Unreal command saves the visible mesh and simple collision in a map, then reopens it in a separate game process on a non-displayed Windows desktop. Inspect `probes.json` for the expected and actual first hit of each sweep. Exit code 2 means at least one path failed. For a negative control, add a box across the opening, keep the same probes and run again.

## Replace an asset in a saved scene

1. Before replacement, capture the feature in the assembled scene. Keep the scene revision, camera pose and lens, framing, resolution, lights and exposure with the image. For an animated shot also record the frame or time.
2. Reopen the source model in the authoring tool. Measure the changed feature in project units after modifiers and transforms. If the export includes other objects, compare the properties at risk against the baseline, such as their mesh, transform and material slots.
3. Import the revision, save the target scene and reopen it from disk. At the intended location, identify the instance mesh and the effective material on the relevant surface, including any instance override. Repeat the original shot. Check that the feature, finish and surrounding objects are visible as intended.

**Enclosure latch.** The latch on the ivory faceplate measured 22 cm wide in the original Blender file and 64 cm in the revised file. The five housing pieces retained their vertices, dimensions, positions and materials. Both saved GLBs were loaded afresh in the [three.js viewer](web-engine.md#interactive-web-scene). In the revised scene the `Latch` instance uses `LatchMesh` with `Ochre`, and the `Faceplate` uses `Ivory`. The wider orange latch is visible left of centre in the same 960 × 540 view.

[Original view](../examples/engine-check/before.png) · [Revised view](../examples/engine-check/after.png) · [Original GLB](../examples/engine-check/before.glb) · [Revised GLB](../examples/engine-check/after.glb) · [Measurements, camera and file hashes](../examples/engine-check/inspection.json)

## Replay a reported gameplay route

Use a saved Windows Unreal project with the Python Editor Script Plugin enabled, one local player and a pawn that consumes movement input. Save the project revision and the player's reported start, look and movement. Use the same game mode, camera settings, resolution and scene conditions as the report. The runner starts a separate offscreen `-game` process on a verified non-displayed desktop.

1. Copy the [route JSON](../examples/gameplay-route/route.json). Set `map` to your saved map package. Set `start` to the pawn origin in world centimetres. Each `look` is controller pitch and yaw in degrees. Each leg holds its world-space movement vector (length 0–1) and look for the specified number of game frames. Use zero movement for a pause. Include the actual return movement and look. The possessed pawn handles acceleration and collisions, and its game camera supplies the view.
2. Capture the reported state with the first command below. Inspect the PNG sequence and note the frame where the defect occurs. Save the fix, then repeat the identical route and resolution into a new folder. Give each run its actual project revision, including external assets. The capture also records the saved map's SHA-256.
3. Compare at the previously failing frame. The result contains a side-by-side PNG at that position and an MP4 covering the whole route, before on the left. The comparison checks each PNG against its capture hash and checks pawn and camera positions to 1 cm, rotation and field of view to 0.1°. Review the images for the reported defect. Viewport rays at the centre, right and top also check projection, including orthographic width. A movement leg with a stationary pawn is flagged.

```powershell
$editor = (Get-Command UnrealEditor-Cmd -ErrorAction Stop).Source
python "$skill/scripts/unreal_route.py" MyGame.uproject route.json before --editor $editor --revision $beforeRevision
python "$skill/scripts/unreal_route.py" MyGame.uproject route.json after --editor $editor --revision $afterRevision
python "$skill/scripts/compare_routes.py" before after comparison --frame 7
```

Set `--width` and `--height` on both captures for the reported resolution. Comparison uses FFmpeg with libx264. Each `capture.json` identifies the gameplay camera manager, view target, actual pose, FOV, pawn position and world time per image. The route replays pawn movement input. Projects that implement a custom input scheme must map the reported controls to that pawn's movement, or use their own native gameplay replay.

In the corridor demonstration, both endpoints and the editor view show a clear wall. A red panel appears during both passes before the fix. Frame 7 catches it on the outward journey. [Gameplay comparison](../examples/gameplay-route/comparison.mp4) · [Frame 7](../examples/gameplay-route/checkpoint-00007.png) · [Editor control](../examples/gameplay-route/editor.png) · [Measured evidence](../examples/gameplay-route/comparison.json) · [Before camera track](../examples/gameplay-route/before.json) · [After camera track](../examples/gameplay-route/after.json)

## Measure the result

`engine_verify.py` uses Pillow and NumPy. For the supplied study, it checks all 48 PNGs and then decodes each film. It measures the hand movement, stillness during contact, displacement of the gold ball, the camera response relative to the stationary head of the left character, and the cut to the second camera. Even with stationary characters, Unreal rendering can vary a few pixels between frames. During the contact pause, the check permits at most 25 of 230,400 pixels to change by more than eight levels in any channel. This tolerance is specific to the study.
