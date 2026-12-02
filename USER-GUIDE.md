# Render your first image

[Deutsch](ANLEITUNG.md)

Both examples create the same masonry arch. You need the installed Lokalstudio skill, Python 3.11 or newer with Pillow, and Blender. Run the [installation checks](INSTALL.md) first. The example supplies the geometry, camera and lighting.

## With an agent

Open the project folder where you want the results. Give your agent access to the local terminal and the installed skill. If necessary, supply the full path to its `SKILL.md`. Ask:

> Use Lokalstudio to create the bundled arch example as arch.blend in a new subfolder of this project. Render frame 1 in the background at 25 percent resolution with two samples. Verify that frames/frame-000001.png is a readable 320 × 180 PNG. Give me the full paths to the scene and image.

## From PowerShell

Start in the **installed skill folder** printed by the installer. This example writes to `Lokalstudio-Example` in your Documents folder. Choose a fresh folder name for a second run. If your installation uses a different Python invocation, substitute it for `py -3.11`.

```powershell
$project = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Lokalstudio-Example'
py -3.11 scripts/studio.py example "$project\arch.blend"
py -3.11 scripts/studio.py render "$project\arch.blend" "$project\frames" --start 1 --end 1 --scale 25 --samples 2
py -3.11 -c "from PIL import Image; import sys; im = Image.open(sys.argv[1]); im.load(); print(im.format, im.size)" "$project\frames\frame-000001.png"
```

The last line prints `PNG (320, 180)`. The project folder contains the editable scene `arch.blend`, the image `frames\frame-000001.png` and the render report `frames\frames.json`, including image dimensions, render time and Blender version.

## Use your own material

Open the project containing the source files. Tell the agent what to use, what to produce and how to judge the result. For example:

> Use Lokalstudio to compare old.png and new.png. Both show the same camera view. Place them side by side and report the measured image difference.

For an existing Blender scene, pass its path directly to `render`. For a film, render multiple frames and pass the sequence and an edit plan to `cut`. For photo alignment, start with the model plan. [Tool overview](TOOLS.md) · [Film production (German)](lokalstudio/references/produktion.md) · [Model planning (German)](lokalstudio/references/modellplanung.md)
