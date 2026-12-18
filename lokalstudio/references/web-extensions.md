# Reading room, focus and web viewer

[Set up your project folder](../SKILL.md#set-up-the-specialist-examples). Copy `"$skill/web"` to `web/` in your project and stay in the project folder. Reuse an existing web working copy.

From the project folder, run `python -m http.server 8771 --bind 127.0.0.1 --directory web` to start the local viewer. The included browser files and lightmaps support offline operation. Open the furnished reading room at `http://127.0.0.1:8771/?scene=interior`.

## Film the reading room

```powershell
node "web/render.mjs" work/zimmer 48 24 tracking --scene interior --profile
node "web/render.mjs" work/zimmer 72 24 tracking --scene interior --resume
node "web/render.mjs" work/film 72 12 sequence --scene interior
```

The second command extends the shot to 72 frames. `render.json` records settings and SHA-256 hashes of the sources and frames. Resuming skips valid frames, replaces damaged frames and rejects changes to the sources or options. `metrics.json` reports timings including PNG output. With `--profile`, the exporter hides each object group in turn to measure its contribution to draw calls, triangles and synchronously measured frame time. Timings depend on browser, machine and background load.

Choose a new output folder for a shorter sequence. `--resume` rejects requests to shorten an existing sequence. Supported `--scene` values are `wheel`, `interior`, `workshop` and `focus`.

The third command creates the complete six-second sample sequence. A wide shot establishes the room, a close-up shows the glass on the table, and a final camera move shows the furniture from the opposite side.

`web/interior.js` contains reusable constructions for tables, a chair, a bookcase, books, folded curtains, a rug, a vessel with liquid, a branching potted plant and a hanging vine. Edit positions, counts, dimensions and colours at the constructor calls. Hide groups for comparison shots with `--omit plants`, `--omit cloth` or a comma-separated list.

To encode an existing image sequence as H.264 with FFmpeg, run `ffmpeg -framerate 24 -i work/zimmer/%06d.png -c:v libx264 -pix_fmt yuv420p -movflags +faststart zimmer.mp4`.

## Lighting, glass and atmosphere

Light in the Cycles bake passes through the window and is occluded by its glazing bars. Six UV-mapped surfaces for the floor, walls and ceiling receive separate maps for sunlight/skylight and the interior lamp. The maps contain direct and indirect diffuse light and are weighted linearly. Specular reflections, glass refraction, liquid and shadows on the furnishings remain dynamic. Static furniture, plants and fabrics cast shadows in the bake. Bake new maps after changing this geometry. The small example uses median-filtered LDR lightmaps.

```powershell
node "web/render.mjs" work/entwurf 1 24 wide --scene interior --light live --layout work/raum.json
python "$skill/web/bake_room.py" work/raum.json work/licht --blender blender --workers 3 --size 128 --samples 192
```

Copy the twelve PNGs to `web/lightmaps/` in the project copy. Keep the JSON records in the working folder so the bake can resume or repair results. For separate machines, use the same inputs and a shared output folder. Run worker A with `--partition 1/2` and worker B with `--partition 2/2`. Each partition processes its own receivers and light sources. The workers (`--workers`) share the processor threads of their machine. The acceptance check used three local processes and tested both partitions separately on the same machine.

| Parameter | Effect |
| --- | --- |
| `--day 0`, `--lamp 0` | Turn off daylight or the interior light, respectively. |
| `--omit contact,refraction,grade` | Disable contact occlusion and sun shadow, physical transmission, or ACES colour rendering for comparison. Use `--omit ao` and `--omit shadow` to isolate the two shadow contributions. |
| `--omit beam`, `--omit dust`, `--omit volume` | Hide the light beam, dust particles or both. |
| `--steps 4` to `48` | Set density samples per viewing ray within the bounded gas volume. The default is 16. |
| `--edge 0.16`, `--density 0.29`, `--glow 0.09` | Set transition width, density and the glowing haze around the lamp. |
| `--distance 18` | Set the maximum integration distance. The renderer skips the depth pass for a volume entirely beyond that distance. |
| `--scale 0.5` | Halve both image dimensions, from 960 × 540 to 480 × 270 pixels. |

The depth pass stops haze at solid surfaces. The window opening modulates density along the sun direction. Animated gas and dust use absolute film time. Browser and exporter use the same parameters, for example `?scene=interior&density=.45&steps=24`.

## Optical focus

```powershell
node "web/render.mjs" work/fokus 3 2 wide --scene focus --front --radius .35 --focal 46 --fstop 1.8 --focus .26 --focusEnd .43 --pullSeconds 1 --samples 16 --shutter 0
```

The two test charts stand 26 and 43 cm in front of the sensor. The camera has a 36 mm sensor width and 46 mm focal length. Focus moves from the left chart to the right in one second. Each lens position uses a parallel camera with an offset projection window. Distances are in metres when one scene unit equals one metre. The standard GLB viewer normalizes imported models to a presentation size. For metric comparisons, use the same scale, frame width, viewing direction and focus plane.

## Product view, scrolling and React Three Fiber

```powershell
node "web/poster.mjs" web/my-model.glb
node "web/poster.mjs" web/mein-atlas.glb web/mein-atlas.jpg --top
```

At `?model=my-model.glb`, the viewer displays the JPEG with the same basename if WebGL is unavailable. Use `&poster=anderer-name.jpg` to select a different local image. Product images are included for the waterwheel and reading room. Enable the scroll camera with **Control the camera by scrolling**. `?scroll=1` respects the system's reduced-motion preference. A horizontal swipe rotates the model while vertical scrolling remains available.

The second entry page, `fiber.html?model=my-model.glb`, uses React Three Fiber and renders on change. `FiberModel.jsx` exports the `StudioModel` component for an existing R3F canvas. The bundled module works offline. To rebuild it, run `npm ci --ignore-scripts` and then `node build.cjs` in `web/fiber-build`. The lockfile pins versions. Downloading missing npm packages requires internet access once.

## Load time and memory budgets

```powershell
node "web/budget.mjs" --output work/budget.json --transferMiB 32 --geometryMiB 64 --textureMiB 128 --triangles 1000000 --readyMs 10000 --p95Ms 500 modell-a.glb modell-b.glb
```

The tool starts a separate browser context for each model. The report gives the number of local asset bytes read without HTTP compression, the size of typed geometry buffers, an RGBA estimate of material texture memory including mipmaps, load time and 95th-percentile frame time. Timings cover twelve camera positions with synchronous pixel readback. The tool exits with status 1 if a limit is exceeded. Measure driver allocations, internal render targets and actual smartphone memory use on the target device.
