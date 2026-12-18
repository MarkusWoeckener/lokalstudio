# Film production

[Set up your project folder](../SKILL.md#set-up-the-specialist-examples).

## Plan the production

Record the subject, intended use, required cameras, image format, running time and decisive acceptance criterion with the project. For dimensional checks, add an orthographic view. For a camera move, render the start, midpoint and end. Use approved geometry from the project file. Try speculative changes in a copy or separate variant first.

Use one still to settle the most expensive open question. For a vaulted scene, this might be whether the joints are readable at the intended focal length. Hold the camera, exposure, color transform and output dimensions fixed for later comparison. Each completed Blender frame sequence includes `frames.json` with the source file, frame range, frame rate and Blender version.

## Blender film

The included scene is a freely constructed geometry study of a masonry arch. The script builds the arch stones, piers, floor and background as separate mesh objects. The camera moves for three seconds at 24 fps. The scene is an editable Blender file. For your own film, use a file with an active camera.

```powershell
python "$skill/scripts/studio.py" example work/arch.blend --roughness 0.7 --mist 0.008
python "$skill/scripts/studio.py" render work/arch.blend work/test-image --start 36 --end 36 --scale 50 --samples 4
python "$skill/scripts/studio.py" render work/arch.blend work/bilder
```

`--scale` is a percentage of the scene’s saved resolution. `--samples` overrides Cycles sampling for this run. Omit them to use the saved quality settings. Give each command a new destination so that an interrupted run cannot be mistaken for a finished sequence. External textures or linked libraries used by your scene must be accessible locally.

### Graphics card or processor

Cycles jobs use a graphics card automatically when Blender supports it and it saves time. Before the first use, a small test image checks the card. This takes about 15 seconds, or several minutes if the driver compiles its kernels. The result is stored in `~/.cache/lokalstudio/render-device.json` until the card, the driver or the Blender version changes. Small jobs, unsupported cards and failed tests use the processor. If the card fails during a job, for example for lack of memory, the job continues on the processor.

`frames.json` lists every device and the reason for its choice under `devices`. Use `--device cpu` for images that must match an earlier processor render exactly, and `--device gpu` to use the card for small jobs too. For commands without this option, set `LOKALSTUDIO_DEVICE` to `cpu` or `gpu`. If Blender itself crashes in such a command, repeat it with `cpu`. EEVEE chooses its own device.

### Choose the sample count

Leave denoising on and keep the sample count low. Blender enables denoising in new scenes, and `frames.json` records it per frame as `denoising`.

| Purpose | `--samples` with denoising |
| --- | --- |
| Composition, camera and lighting previews | 8 to 12 |
| Final images | 64 |
| Final images with fine texture, hair, glass or dim interiors | 128, then 256 if a full-size crop still looks smeared |

Measured against a 4096-sample reference, 12 denoised samples had about half the error of 64 samples without denoising in an interior and a material scene, and the same error in the simple arch scene. Compare a full-size crop before raising the count for a whole sequence. Denoising can smooth away fine surface relief and can flicker between frames, so check three consecutive frames before a film render. Masks, measurements and comparison tools switch denoising off themselves. Leave those settings unchanged.

### Verify the source of a set of review images

For each PNG, `studio.py render` records the SHA-256 hashes of the model and image, frame number, camera and geometry objects enabled at render time in `frames.json`. For `studio.py views`, the photo camera and turntable views, this evidence is in `views.json`. Keep the individual images with their render report for reuse.

In the review request, specify the expected model file and every view. Paths are relative to the request. In `required_parts` and `excluded_parts`, use exact Blender object names for the parts required or excluded in each view. Both lists are optional. In this example `Deckel` names the lid and `Cutaway` the cutaway model.

```json
{
  "model": "gehaeuse.blend",
  "views": [
    {"name": "Exterior view", "render": "images/frame-000001.png",
     "required_parts": ["Lid"], "excluded_parts": ["Cutaway"]},
    {"name": "Cutaway", "render": "detail/ansicht-01.png",
     "required_parts": ["Cutaway"], "excluded_parts": ["Lid"]}
  ]
}
```

```powershell
python "$skill/scripts/run_tool.py" image-review verify-renders work/brief.json work/geprueft --contact-sheet
```

The command checks each image against the specified model version and the required state for its view. On success it writes `render-set.json`. Add `--contact-sheet` to create `Tafel.jpg` from the verified image data, in request order. A failure identifies the image and blocks output. Re-render older images that lack render evidence before using them in this check. In an existing photo register for `run_tool.py image-review views`, setting `model` adds the same check to the camera comparison.

You can resubmit a verified `render-set.json` while its individual images and render reports remain accessible. The object list covers geometry instances in the evaluated render layers, including animated visibility, collection exclusions and Cycles camera visibility. Inspect the image to determine whether a part is recognizable, occluded or outside the frame. The model hash covers the opened `.blend` file. External libraries and textures are separate sources.

## Camera and editing

Blender renders from the active camera. To use several cameras in one scene, bind them to timeline markers. For separate shots, combine several frame folders in an edit plan. Compare perspective and movement direction in the two frames immediately either side of a cut. For a continuous move, check distance and viewing direction relative to the subject at the start, midpoint and end.

Save a file such as `cut.json` next to the `bilder` folder. Paths are relative to the plan file. `start` and `end` are inclusive original Blender frame numbers. Omit them to use the entire sequence.

```json
{
  "fps": 24,
  "shots": [
    {"frames": "images", "start": 1, "end": 24},
    {"frames": "images", "start": 49, "end": 72}
  ],
  "audio": []
}
```

```powershell
python "$skill/scripts/studio.py" cut work/cut.json work/film.mp4
```

The example produces two seconds. The tool checks every frame, its range, the common frame rate and the dimensions as it joins the sequence. It writes H.264 video with optional AAC audio.

You can also edit PNG sequences directly from Unreal or the web renderer. Specify the filename pattern and the first and last frame numbers. For external sequences, use the frame rate from the project that produced them because PNG files do not carry that information. Use the following `shots` entry for Unreal files named `probe_0000.png` through `probe_0003.png`.

```json
[{"frames": "renders", "pattern": "probe_{frame:04d}.png", "start": 0, "end": 3}]
```

The web sequence uses the pattern `{frame:06d}.png`. The start and end values in the plan always refer to file numbers.

For local color correction, add an optional `grade` section to the edit plan. `saturation: 0` produces grayscale. The neutral value for `contrast`, `gamma` and `saturation` is 1. For `brightness` it is 0. A local 3D LUT (`"lut": "look.cube"`) is applied before these controls. Match the LUT to the color space of the rendered PNGs. The original pixels remain in the frame sequence.

## Check motion before rendering

~~~powershell
python "$skill/scripts/run_tool.py" scene-tools motion eigene-szene.blend bewegungsplan.json work/precheck
~~~

This plan checks frames `start` (from) through `end` (to). `objects` lists object names, `cuts` lists cuts and `rules` contains rules for `@kamera` (the camera) and each named object. `Wagen` is the example scene’s cart.

~~~json
{"start":1,"end":48,"objects":["Wagen"],"cuts":[25],"rules":{"@kamera":{"min_travel_m":0.3},"Wagen":{"max_image_step_px":20,"in_frame":true,"min_rotation_degrees":5}}}
~~~

At every frame, the tool reads evaluated world transforms, the active camera and the projections of the chosen object origins. Camera markers and additional declared cuts divide the sequence for jump detection. Rules can require minimum travel (`min_travel_m`, meters) or rotation (`min_rotation_degrees`, degrees) and limit step distance, rotation or projected movement (`max_image_step_px`, pixels per frame). Exit code 2 and the reported frame numbers identify violations. `in_frame` (in frame) checks whether the object origin is within the camera frame. Use image inspection to assess occlusion, shadows and the visible mesh.
