"""Render material variants of one object into a labelled comparison sheet in one Blender run.

Each tile uses the scene's camera, lights and exposure; only the material changes. `apply`
assigns a chosen tile's material to the project by its label.
"""
import json
import math
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

SCHEMA = "lokalstudio.material-sheet.v1"
# Settings of `look.py apply` that a variant may set, with their types.
SETTINGS = {"material": str, "wear": float, "tiling": float, "albedo": Path, "roughness_map": Path,
            "metal_map": Path, "orm_map": Path, "normal_map": Path, "normal_convention": str}
WEARABLE = ("bronze", "painted_iron")
PATHS = {key for key, kind in SETTINGS.items() if kind is Path}


def label_for(index):
    letters = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        letters = chr(65 + rest) + letters
    return letters


def parse_assignments(text, where):
    settings = {}
    for part in filter(None, (p.strip() for p in text.split(","))):
        key, sep, value = part.partition("=")
        key = key.strip().replace("-", "_")
        if not sep or key not in SETTINGS:
            raise ValueError(f"{where}: use key=value with a key from {', '.join(SETTINGS)}; got {part!r}.")
        settings[key] = value.strip()
    return settings


def normalize(settings, where, base):
    """Check one variant's settings and make its paths absolute."""
    from look import RECIPES, native_materials
    from material_library import canonical

    out = {}
    for key, value in settings.items():
        key = key.replace("-", "_")
        if key not in SETTINGS:
            raise ValueError(f"{where}: unknown setting {key!r}. Allowed: {', '.join(SETTINGS)}.")
        kind = SETTINGS[key]
        if kind is float:
            try:
                value = float(value)
            except (TypeError, ValueError):
                raise ValueError(f"{where}: {key} must be a number, got {value!r}.") from None
            if not math.isfinite(value):
                raise ValueError(f"{where}: {key} must be finite.")
        elif kind is Path:
            path = Path(value)
            path = (base / path if not path.is_absolute() else path).resolve()
            if not path.is_file():
                raise ValueError(f"{where}: {key} file not found: {path}")
            value = str(path)
        out[key] = value
    if "material" in out:
        try:
            out["material"] = canonical(out["material"])
        except ValueError:
            raise ValueError(f"{where}: unknown material {out['material']!r}.") from None
        if out["material"] not in (*RECIPES, *native_materials()):
            raise ValueError(f"{where}: {out['material']!r} has no Blender material; use a recipe or library asset.")
    if ("material" in out) == ("albedo" in out):
        raise ValueError(f"{where}: give exactly one of material or albedo.")
    if not 0 <= out.get("wear", 0.32) <= 1:
        raise ValueError(f"{where}: wear must be between 0 and 1.")
    if "wear" in out and out.get("material") not in WEARABLE:
        raise ValueError(f"{where}: wear only changes {' and '.join(WEARABLE)}.")
    if out.get("tiling", 1) <= 0:
        raise ValueError(f"{where}: tiling must be positive.")
    if "albedo" not in out and set(out) & (PATHS | {"tiling", "normal_convention"}):
        raise ValueError(f"{where}: texture maps and tiling require albedo.")
    if "orm_map" in out and set(out) & {"roughness_map", "metal_map"}:
        raise ValueError(f"{where}: choose orm_map or separate roughness and metal maps.")
    if out.get("normal_convention") not in (None, "opengl", "directx"):
        raise ValueError(f"{where}: normal_convention must be opengl or directx.")
    return out


def build_variants(args):
    """Variants from a file, --variant entries, or --material/--materials with --vary values."""
    base = Path.cwd()
    variants = []
    if args.variants:
        data = json.loads(args.variants.read_text(encoding="utf-8"))
        entries = data["variants"] if isinstance(data, dict) else data
        for i, entry in enumerate(entries):
            entry = dict(entry)
            variants.append((entry.pop("label", None), entry, f"{args.variants} entry {i + 1}",
                             args.variants.parent.resolve()))
    for i, text in enumerate(args.variant or []):
        label, sep, rest = text.partition(":")
        if not sep or "=" in label:
            label, rest = None, text
        variants.append((label and label.strip(), parse_assignments(rest, f"--variant {i + 1}"),
                         f"--variant {i + 1}", base))
    materials = args.materials or ([args.material] if args.material else [])
    for material in materials:
        variants.append((None, {"material": material}, f"material {material}", base))
    if args.vary:
        # Every variant, from a material list, --variant or a file, gets one tile per value.
        key, sep, text = args.vary.partition("=")
        key = key.strip().replace("-", "_")
        values = [v.strip() for v in text.split(",") if v.strip()]
        if not sep or SETTINGS.get(key) is not float or not values:
            raise ValueError("--vary takes a numeric setting and values, for example wear=0.2,0.5,0.8.")
        if not variants:
            raise ValueError("--vary needs --material, --materials, --variant or --variants.")
        variants = [(label and f"{label}-{value}", {**settings, key: value}, f"{where}, {key}={value}", folder)
                    for label, settings, where, folder in variants for value in values]
    if not variants:
        raise ValueError("Give variants with --variants, --variant, --material or --materials.")
    tiles, seen = [], set()
    for index, (label, settings, where, folder) in enumerate(variants):
        label = label or label_for(index)
        if label in seen:
            raise ValueError(f"Label {label!r} is used twice.")
        seen.add(label)
        tiles.append({"label": label, "settings": normalize(settings, where, folder)})
    if len(tiles) > 64:
        raise ValueError("Use at most 64 variants per sheet.")
    return tiles


def caption(settings):
    name = settings.get("material") or "image " + Path(settings["albedo"]).name
    extras = [f"{k}={settings[k]:g}" for k in ("wear", "tiling") if k in settings]
    return " ".join([name, *extras])


def compose(folder, job, tiles):
    """Grid of equally sized tiles with a label band under each one."""
    from PIL import Image, ImageDraw, ImageFont

    images = [Image.open(folder / tile["image"]).convert("RGB") for tile in tiles]
    width, height = images[0].size
    columns = job["columns"] or min(len(images), max(1, math.ceil(math.sqrt(len(images) * 1.4))))
    rows = math.ceil(len(images) / columns)
    band, gap = 30, 6
    sheet = Image.new("RGB", (columns * (width + gap) + gap, rows * (height + band + gap) + gap), (40, 42, 46))
    draw = ImageDraw.Draw(sheet)
    try:
        bold, small = ImageFont.load_default(size=18), ImageFont.load_default(size=13)
    except TypeError:
        bold = small = ImageFont.load_default()
    for i, (tile, image) in enumerate(zip(tiles, images)):
        x = gap + (i % columns) * (width + gap)
        y = gap + (i // columns) * (height + band + gap)
        sheet.paste(image, (x, y))
        draw.text((x + 6, y + height + 5), tile["label"], fill=(255, 255, 255), font=bold)
        draw.text((x + 40, y + height + 9), caption(tile["settings"])[: max(8, width // 7)],
                  fill=(205, 205, 205), font=small)
    sheet.save(folder / "sheet.png")


def render(args):
    from studio import run_blender

    out = args.output
    if out.exists():
        raise ValueError(f"Choose a new output folder; {out} exists.")
    if not args.blend.is_file():
        raise ValueError(f"Scene not found: {args.blend}")
    tiles = build_variants(args)
    out.mkdir(parents=True)
    job = {"schema": SCHEMA, "scene": str(args.blend.resolve()), "objects": args.object,
           "size": args.size, "samples": args.samples, "rig": args.rig, "exposure": args.exposure,
           "columns": args.columns, "tiles": tiles}
    (out / "job.json").write_text(json.dumps(job, indent=2), encoding="utf-8")
    start = time.perf_counter()
    run_blender("material_sheet.py", ["--render-job", out / "job.json"], args.blend)
    rendered = json.loads((out / "job.json").read_text(encoding="utf-8"))
    rendered["seconds_total"] = round(time.perf_counter() - start, 2)
    rendered["blender_starts"] = 1
    compose(out, rendered, rendered["tiles"])
    rendered["sheet"] = "sheet.png"
    (out / "sheet.json").write_text(json.dumps(rendered, indent=2) + "\n", encoding="utf-8")
    (out / "job.json").unlink()
    for tile in rendered["tiles"]:
        print(f"{tile['label']:>3}  {caption(tile['settings'])}  ({tile['seconds']} s)")
    print(f"{len(rendered['tiles'])} variants in {rendered['seconds_total']} s with one Blender start. "
          f"Wrote {out / 'sheet.png'} and {out / 'sheet.json'}")


def apply(args):
    sheet = json.loads(args.sheet.read_text(encoding="utf-8"))
    if sheet.get("schema") != SCHEMA:
        raise ValueError(f"{args.sheet} is not a material sheet.")
    tile = next((t for t in sheet["tiles"] if t["label"] == args.label), None)
    if tile is None:
        raise ValueError(f"No tile {args.label!r}. Labels: {', '.join(t['label'] for t in sheet['tiles'])}.")
    command = [sys.executable, str(HERE / "look.py"), "apply", str(args.source), str(args.output)]
    for pattern in args.object or sheet["objects"]:
        command += ["--object", pattern]
    for key, value in tile["settings"].items():
        command += ["--" + key.replace("_", "-"), str(value)]
    if args.with_light:
        if sheet.get("rig") and sheet.get("camera_added"):
            raise ValueError("The sheet's rig was placed around a camera that the source scene does not have. "
                             "Add a camera to the scene, or apply without --with-light.")
        if sheet.get("rig"):
            command += ["--rig", sheet["rig"]]
        if sheet.get("exposure") is not None:
            command += ["--exposure", str(sheet["exposure"])]
    print("Applying " + tile["label"] + ": " + caption(tile["settings"]))
    subprocess.run(command, check=True)


# --- Inside Blender ------------------------------------------------------------------------

def frame_camera(scene, objects):
    """Add a three-quarter camera around the objects when the scene has none."""
    import bpy
    from mathutils import Vector

    points = [o.matrix_world @ Vector(c) for o in objects for c in o.bound_box]
    lo = Vector([min(p[i] for p in points) for i in range(3)])
    hi = Vector([max(p[i] for p in points) for i in range(3)])
    center, radius = (lo + hi) / 2, max((hi - lo).length / 2, 0.01)
    data = bpy.data.cameras.new("Material sheet camera")
    data.lens = 50
    camera = bpy.data.objects.new("Material sheet camera", data)
    scene.collection.objects.link(camera)
    direction = Vector((0.55, -1.0, 0.45)).normalized()
    distance = radius / math.sin(math.atan(data.sensor_width / 2 / data.lens)) * 1.1
    camera.location = center + direction * distance
    camera.rotation_euler = (center - camera.location).to_track_quat("-Z", "Y").to_euler()
    data.clip_end = max(100, distance * 4)
    scene.camera = camera


def render_job(path):
    import bpy
    from types import SimpleNamespace
    from look import make_material, studio_rig, texture_material
    from scene_names import matches

    job = json.loads(Path(path).read_text(encoding="utf-8"))
    # Blender resolves a relative render path against the drive root, not the working folder.
    folder = Path(path).resolve().parent
    scene = bpy.context.scene
    targets = [o for o in scene.objects if o.type == "MESH" and any(matches(o.name, p) for p in job["objects"])]
    if not targets:
        raise ValueError("No mesh matches " + ", ".join(job["objects"]))
    from look import native_materials

    textured = [t["label"] for t in job["tiles"] if "albedo" in t["settings"]
                or native_materials().get(t["settings"].get("material"), {}).get("needs_uv")]
    if textured and any(not o.data.uv_layers.active for o in targets):
        raise ValueError("Variants " + ", ".join(textured) + " use image textures and need a UV layout "
                         "on each selected mesh.")
    job["camera_added"] = not scene.camera
    if not scene.camera:
        frame_camera(scene, targets)
    if job["rig"]:
        studio_rig(scene, targets, job["rig"])
    if job["exposure"] is not None:
        scene.view_settings.exposure = job["exposure"]
    scale = job["size"] / max(scene.render.resolution_x, scene.render.resolution_y)
    scene.render.resolution_x = max(8, round(scene.render.resolution_x * scale))
    scene.render.resolution_y = max(8, round(scene.render.resolution_y * scale))
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    if scene.render.engine == "CYCLES":
        scene.cycles.samples = job["samples"]
        scene.cycles.use_denoising = True
        # Keep the scene's acceleration structures between tiles; only the material changes.
        scene.render.use_persistent_data = True
    for o in targets:
        if o.data.users > 1:
            o.data = o.data.copy()
    for tile in job["tiles"]:
        s = tile["settings"]
        options = SimpleNamespace(
            albedo=Path(s["albedo"]) if "albedo" in s else None,
            **{k: Path(s[k]) if k in s else None for k in ("roughness_map", "metal_map", "orm_map", "normal_map")},
            normal_convention=s.get("normal_convention"), tiling=s.get("tiling", 1))
        material = texture_material(options) if options.albedo else make_material(s["material"], s.get("wear", 0.32))
        for o in targets:
            o.data.materials.clear()
            o.data.materials.append(material)
            o.material_slots[0].link = "DATA"
        tile["image"] = f"tile-{tile['label']}.png"
        scene.render.filepath = str(folder / tile["image"])
        start = time.perf_counter()
        bpy.ops.render.render(write_still=True)
        tile["seconds"] = round(time.perf_counter() - start, 2)
    job.update(engine=scene.render.engine, camera=scene.camera.name,
               resolution=[scene.render.resolution_x, scene.render.resolution_y],
               exposure=scene.view_settings.exposure, view_transform=scene.view_settings.view_transform,
               blender=bpy.app.version_string)
    Path(path).write_text(json.dumps(job, indent=2), encoding="utf-8")


def main():
    if "--" in sys.argv and "bpy" in sys.modules:
        argv = sys.argv[sys.argv.index("--") + 1:]
        return render_job(argv[1])
    from cli_help import ArgumentParser
    from look import RIGS

    p = ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="mode", required=True)
    r = sub.add_parser("render", help="Render all variants into one labelled sheet")
    r.add_argument("blend", type=Path, help="Scene with the object, camera and lights")
    r.add_argument("output", type=Path, help="New folder for sheet.png, sheet.json and the tiles")
    r.add_argument("--object", required=True, action="append", help="Object name or glob pattern (repeatable)")
    r.add_argument("--variants", type=Path, help="JSON list of variants: {label?, material|albedo, wear, ...}")
    r.add_argument("--variant", action="append",
                   help="One variant as [label:]key=value,..., for example 'worn:material=bronze,wear=0.8'")
    r.add_argument("--material", help="Base material for --vary")
    r.add_argument("--materials", nargs="+", help="Several library materials, one tile each (or one row with --vary)")
    r.add_argument("--vary", help="Numeric setting and values for every variant, for example wear=0.2,0.5,0.8 "
                                  "or tiling=1,2,4 with an albedo --variant")
    r.add_argument("--size", type=int, default=360, help="Longest tile side in pixels (default 360)")
    r.add_argument("--samples", type=int, default=16, help="Cycles samples per tile, denoised (default 16)")
    r.add_argument("--rig", choices=RIGS, metavar="{soft,raking,rim}",
                   type=lambda name: {"soft": "weich", "raking": "streiflicht", "rim": "gegenlicht"}.get(name, name),
                   help="Studio light rig for all tiles (default: the scene's lights)")
    r.add_argument("--exposure", type=float, help="Exposure in stops for all tiles (default: the scene's)")
    r.add_argument("--columns", type=int, help="Tiles per row (default: about square)")
    a_ = sub.add_parser("apply", help="Assign a tile's material to a copy of the project scene by its label")
    a_.add_argument("sheet", type=Path, help="sheet.json from the render step")
    a_.add_argument("label", help="Tile label, for example C")
    a_.add_argument("source", type=Path, help="Project .blend")
    a_.add_argument("output", type=Path, help="New .blend")
    a_.add_argument("--object", action="append", help="Objects to change (default: the sheet's objects)")
    a_.add_argument("--with-light", action="store_true", help="Also apply the sheet's rig and exposure")
    a = p.parse_args()
    try:
        if a.mode == "render":
            if not 32 <= a.size <= 4096 or not 1 <= a.samples <= 4096 or (a.columns is not None and a.columns < 1):
                raise ValueError("Use --size 32-4096, --samples 1-4096 and a positive --columns.")
            if a.exposure is not None and (not math.isfinite(a.exposure) or abs(a.exposure) > 32):
                raise ValueError("--exposure must be between -32 and 32 stops.")
            if a.material and a.materials:
                raise ValueError("Choose --material or --materials.")
            render(a)
        else:
            apply(a)
    except ValueError as error:
        p.error(str(error))


if __name__ == "__main__":
    main()
