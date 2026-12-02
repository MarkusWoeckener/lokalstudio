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

## Replace an asset in a saved scene

1. Before replacement, capture the feature in the assembled scene. Keep the scene revision, camera pose and lens, framing, resolution, lights and exposure with the image. For an animated shot also record the frame or time.
2. Reopen the source model in the authoring tool. Measure the changed feature in project units after modifiers and transforms. If the export includes other objects, compare the properties at risk against the baseline, such as their mesh, transform and material slots.
3. Import the revision, save the target scene and reopen it from disk. At the intended location, identify the instance mesh and the effective material on the relevant surface, including any instance override. Repeat the original shot. Check that the feature, finish and surrounding objects are visible as intended.

**Enclosure latch.** The latch on the ivory faceplate measured 22 cm wide in the original Blender file and 64 cm in the revised file. The five housing pieces retained their vertices, dimensions, positions and materials. Both saved GLBs were loaded afresh in the [three.js viewer](web-engine.md#interactive-web-scene). In the revised scene the `Latch` instance uses `LatchMesh` with `Ochre`, and the `Faceplate` uses `Ivory`. The wider orange latch is visible left of centre in the same 960 × 540 view.

[Original view](../examples/engine-check/before.png) · [Revised view](../examples/engine-check/after.png) · [Original GLB](../examples/engine-check/before.glb) · [Revised GLB](../examples/engine-check/after.glb) · [Measurements, camera and file hashes](../examples/engine-check/inspection.json)

## Measure the result

`engine_verify.py` uses Pillow and NumPy. For the supplied study, it checks all 48 PNGs and then decodes each film. It measures the hand movement, stillness during contact, displacement of the gold ball, the camera response relative to the stationary head of the left character, and the cut to the second camera. Even with stationary characters, Unreal rendering can vary a few pixels between frames. During the contact pause, the check permits at most 25 of 230,400 pixels to change by more than eight levels in any channel. This tolerance is specific to the study.
