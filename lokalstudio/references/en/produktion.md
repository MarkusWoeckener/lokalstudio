# Film production

[Set up PowerShell in your project folder](../../SKILL.md#set-up-the-specialist-examples).

## Plan the production

Record the subject, intended use, required cameras, image format, running time and decisive acceptance criterion with the project. For dimensional checks, add an orthographic view. For a camera move, render the start, midpoint and end. Use approved geometry from the project file. Try speculative changes in a copy or separate variant first.

Use one still to settle the most expensive open question. For a vaulted scene, this might be whether the joints are readable at the intended focal length. Hold the camera, exposure, color transform and output dimensions fixed for later comparison. Each completed Blender frame sequence includes `frames.json` with the source file, frame range, frame rate and Blender version.

## Blender film

The included scene is a freely constructed geometry study of a masonry arch. The script builds the arch stones, piers, floor and background as separate mesh objects. The camera moves for three seconds at 24 fps. The scene is an editable Blender file. For your own film, use a file with an active camera.

```powershell
python "$skill/scripts/studio.py" example arbeit/bogen.blend --roughness 0.7 --mist 0.008
python "$skill/scripts/studio.py" render arbeit/bogen.blend arbeit/testbild --start 36 --end 36 --scale 50 --samples 4
python "$skill/scripts/studio.py" render arbeit/bogen.blend arbeit/bilder
```

`--scale` is a percentage of the scene’s saved resolution. `--samples` overrides Cycles sampling for this run. Omit them to use the saved quality settings. Give each command a new destination so that an interrupted run cannot be mistaken for a finished sequence. External textures or linked libraries used by your scene must be accessible locally.

### Verify the source of a set of review images

For each PNG, `studio.py render` records the SHA-256 hashes of the model and image, frame number, camera and geometry objects enabled at render time in `frames.json`. For `studio.py views`, the photo camera and turntable views, this evidence is in `ansichten.json`. Keep the individual images with their render report for reuse.

In the review request, specify the expected model file and every view. Paths are relative to the request. In `required_parts` and `excluded_parts`, use exact Blender object names for the parts required or excluded in each view. Both lists are optional. In this example `Deckel` names the lid and `Schnittmodell` the cutaway model.

```json
{
  "model": "gehaeuse.blend",
  "views": [
    {"name": "Exterior view", "render": "bilder/frame-000001.png",
     "required_parts": ["Deckel"], "excluded_parts": ["Schnittmodell"]},
    {"name": "Cutaway", "render": "detail/ansicht-01.png",
     "required_parts": ["Schnittmodell"], "excluded_parts": ["Deckel"]}
  ]
}
```

```powershell
python "$skill/scripts/run_tool.py" image-review verify-renders arbeit/auftrag.json arbeit/geprueft --contact-sheet
```

The command checks each image against the specified model version and the required state for its view. On success it writes `pruefsatz.json`. Add `--contact-sheet` to create `Tafel.jpg` from the verified image data, in request order. A failure identifies the image and blocks output. Re-render older images that lack render evidence before using them in this check. In an existing photo register for `run_tool.py image-review views`, setting `model` adds the same check to the camera comparison.

You can resubmit a verified `pruefsatz.json` while its individual images and render reports remain accessible. The object list covers geometry instances in the evaluated render layers, including animated visibility, collection exclusions and Cycles camera visibility. Inspect the image to determine whether a part is recognizable, occluded or outside the frame. The model hash covers the opened `.blend` file. External libraries and textures are separate sources.

## Camera and editing

Blender renders from the active camera. To use several cameras in one scene, bind them to timeline markers. For separate shots, combine several frame folders in an edit plan. Compare perspective and movement direction in the two frames immediately either side of a cut. For a continuous move, check distance and viewing direction relative to the subject at the start, midpoint and end.

Save a file such as `schnitt.json` next to the `bilder` folder. Paths are relative to the plan file. `start` and `end` are inclusive original Blender frame numbers. Omit them to use the entire sequence.

```json
{
  "fps": 24,
  "shots": [
    {"frames": "bilder", "start": 1, "end": 24},
    {"frames": "bilder", "start": 49, "end": 72}
  ],
  "audio": []
}
```

```powershell
python "$skill/scripts/studio.py" cut arbeit/schnitt.json arbeit/film.mp4
```

The example produces two seconds. The tool checks every frame, its range, the common frame rate and the dimensions as it joins the sequence. It writes H.264 video with optional AAC audio.

You can also edit PNG sequences directly from Unreal or the web renderer. Specify the filename pattern and the first and last frame numbers. For external sequences, use the frame rate from the project that produced them because PNG files do not carry that information. Use the following `shots` entry for Unreal files named `probe_0000.png` through `probe_0003.png`.

```json
[{"frames": "renders", "pattern": "probe_{frame:04d}.png", "start": 0, "end": 3}]
```

The web sequence uses the pattern `{frame:06d}.png`. The start and end values in the plan always refer to file numbers.

For local color correction, add an optional `grade` section to the edit plan. `saturation: 0` produces grayscale. The neutral value for `contrast`, `gamma` and `saturation` is 1. For `brightness` it is 0. A local 3D LUT (`"lut": "look.cube"`) is applied before these controls. Match the LUT to the color space of the rendered PNGs. The original pixels remain in the frame sequence.

## Film sound

Use local WAV files or another audio format that FFmpeg can read. Enter effects, music or dialogue under `audio` in the edit plan. The entry below plays `schritt.wav` after 0.5 seconds with a 6 dB level reduction. Entries may overlap.

```json
[{"file": "ton/schritt.wav", "at": 0.5, "gain_db": -6}]
```

The mixer resamples to 48 kHz, sums the tracks, limits peaks and stops at the final film frame. Edit the source beforehand if a long sound needs its own fade. Listen to dialogue against music and effects to check intelligibility. You can also measure loudness and peak level in the terminal.

Set `"pan": -1` for left, `1` for right or `0` for center. `"distance_m": 2` attenuates direct sound by about 6 dB compared with one meter. This models free-field attenuation. Use additional recordings or processing for reflections and reverberation. For loudness mastering and the source log, see the [film workshop](filmwerkstatt.md).

```powershell
ffmpeg -hide_banner -i film.mp4 -vn -af ebur128=peak=true -f null -
```

FFmpeg is found on the executable search path or through `LOKALSTUDIO_FFMPEG`. Retain the frames and original audio as lossless working sources.
