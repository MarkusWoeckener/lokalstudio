# Render a film directly in Unreal

[Set up PowerShell in your project folder](../../SKILL.md#set-up-the-specialist-examples).

For an existing Unreal scene, Movie Render Queue (MRQ) outputs individual frames at the image size and frame rate set in the preset or Level Sequence. The installation tested here was Unreal Engine 5.8.4 for Windows. The engine runs locally under Epic's licence.

## Make a film from a new project

The example command builds a map with a light, a camera and an animated cube, a one-second Level Sequence and a PNG preset. It generates 24 frames at 320 × 180 pixels. Providing the optional FFmpeg path also produces `clip.mp4`. The editable `.uproject` and its assets remain in the chosen folder. Use a new destination folder.

```powershell
python "$skill/scripts/unreal_example.py" `
  --editor (Get-Command UnrealEditor-Cmd -ErrorAction Stop).Source `
  --directory "arbeit/Mein neuer Testfilm" `
  --ffmpeg (Get-Command ffmpeg -ErrorAction Stop).Source
```

## Prepare a render job

- Use the engine version appropriate for the project and a saved map. The Level Sequence needs a Camera Cuts track covering at least the desired frame range. If the track binds to a camera in the map, use the matching map and sequence together.
- Enable **Movie Render Queue** and save a **Movie Pipeline Primary Config** asset. In the preset choose an image output pass (for example, Deferred Rendering), PNG or EXR output, the image dimensions and a new output directory. Unreal stores the resolution and destination in the preset. Enable the project’s Python plugin if a script will create the assets.
- Supply the package path for the map and the object paths for the sequence and preset, for example `/Game/Film/Set`, `/Game/Film/Clip.Clip` and `/Game/Film/PNG.PNG`. The launcher accepts existing projects and assets. Confirm which working version to use before modifying an existing project.

## Render

Substitute the project, asset paths and log file for your job.

```powershell
python "$skill/scripts/unreal_render.py" `
  --editor (Get-Command UnrealEditor-Cmd -ErrorAction Stop).Source `
  --project "arbeit/MeinFilm.uproject" `
  --map /Game/Film/Set `
  --sequence /Game/Film/Clip.Clip `
  --preset /Game/Film/PNG.PNG `
  --log "arbeit/Ausgaben/Runde-01/render.log"
```

The launcher creates a separate Windows desktop for the process, leaves the active desktop in place and sets `-RenderOffscreen`. Rendering requires a working graphics interface. Reserve `-nullrhi` for commandlets that create assets. If Windows refuses to create the private desktop, the launcher exits before starting the engine.

Check the actual frame count, dimensions and contents of the PNG or EXR images. For a moving shot compare its first and last frames. If frames are black, check the camera binding and the lighting. Encode the film at the sequence frame rate. If there is sound, include the corresponding local WAV in the edit.

**Local test on 28 November 2026.** On this PC, Unreal 5.8.4 and Movie Render Queue created the saved map, sequence, preset and all 24 PNGs. The H.264 file subsequently encoded with FFmpeg decoded in full. All 24 frames measured 320 × 180 pixels and differed from one another. Inspection of the frames showed the lit cube.

[Epic documentation for Movie Render Queue on the command line](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-command-line-rendering-with-move-render-queue-in-unreal-engine?application_version=5.8) · [Microsoft documentation for isolated Windows desktops](https://learn.microsoft.com/en-us/windows/win32/winstation/desktops)
