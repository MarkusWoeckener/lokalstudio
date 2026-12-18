"""Turn a photograph of a surface into a seamless, physically sized material.

The command evens out slow lighting changes, makes the crop tileable, records its real-world
size and writes color (and optionally height and normal) maps, a report, a preview with a
2 x 2 tiling next to the original crop and a Blender file with the material.
"""
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

SCHEMA = "lokalstudio.photo-material.v1"


# --- Image processing (NumPy and Pillow, outside Blender) -----------------------------------

def to_linear(srgb):
    import numpy as np
    return np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)


def to_srgb(linear):
    import numpy as np
    linear = np.clip(linear, 0, 1)
    return np.where(linear <= 0.0031308, linear * 12.92, 1.055 * linear ** (1 / 2.4) - 0.055)


def luminance(rgb):
    return rgb[..., 0] * 0.2126 + rgb[..., 1] * 0.7152 + rgb[..., 2] * 0.0722


def box(text, name):
    try:
        values = [int(v) for v in text.split(",")]
    except ValueError:
        values = []
    if len(values) != 4 or values[2] <= 0 or values[3] <= 0 or min(values[:2]) < 0:
        raise ValueError(f"{name} needs x,y,width,height in pixels, for example 120,80,1600,1600.")
    return values


def inside(region, size, name):
    x, y, w, h = region
    if x + w > size[0] or y + h > size[1]:
        raise ValueError(f"{name} {x},{y},{w},{h} lies outside the {size[0]} x {size[1]} photograph.")


def smooth(values, sigma, wrap=False):
    """Gaussian blur of a 2D array; large radii are computed on a reduced copy."""
    import numpy as np
    from PIL import Image

    height, width = values.shape
    factor = max(1, int(sigma / 4))
    small = values
    if factor > 1:
        size = (max(4, round(width / factor)), max(4, round(height / factor)))
        small = np.asarray(Image.fromarray(values.astype(np.float32), "F").resize(size, Image.BOX))
    s = sigma / factor
    radius = max(1, int(3 * s))
    offsets = np.arange(-radius, radius + 1)
    kernel = np.exp(-0.5 * (offsets / s) ** 2)
    kernel /= kernel.sum()
    out = small.astype(np.float64)
    for axis in (0, 1):
        mode = "wrap" if wrap else "reflect"
        pad = [(0, 0), (0, 0)]
        pad[axis] = (radius, radius)
        padded = np.pad(out, pad, mode=mode)
        out = sum(k * np.take(padded, range(i, i + out.shape[axis]), axis=axis)
                  for i, k in enumerate(kernel))
    if factor > 1:
        out = np.asarray(Image.fromarray(out.astype(np.float32), "F").resize((width, height), Image.BILINEAR))
    return out.astype(np.float64)


def edge_step(srgb):
    """Seam step across the wrap-around edges compared with the step between neighbors."""
    import numpy as np

    pixels = srgb * 255
    seam = np.concatenate([np.abs(pixels[:, 0] - pixels[:, -1]).ravel(),
                           np.abs(pixels[0] - pixels[-1]).ravel()]).mean()
    inner = np.concatenate([np.abs(np.diff(pixels, axis=1)).ravel(),
                            np.abs(np.diff(pixels, axis=0)).ravel()]).mean()
    return {"edge": round(float(seam), 2), "neighbors": round(float(inner), 2),
            "ratio": round(float(seam / max(inner, 1e-6)), 2)}


def neutral_balance(linear, region, target):
    import numpy as np

    x, y, w, h = region
    patch = linear[y:y + h, x:x + w].reshape(-1, 3)
    mean = patch.mean(axis=0)
    if mean.min() <= 1e-4 or patch.max() >= 0.999:
        raise ValueError("The neutral reference is black or clipped. Choose an evenly lit gray or white area.")
    level = target if target is not None else float(mean.mean())
    gains = level / mean
    return linear * gains, [round(float(g), 4) for g in gains]


def light_field(lum):
    """Fit a smooth quadratic surface to log brightness; returns a function of (row, column)."""
    import numpy as np
    from PIL import Image

    rows, cols = lum.shape
    step = max(1, max(rows, cols) // 96)
    small = np.log(np.asarray(Image.fromarray(lum.astype(np.float32), "F")
                              .resize((max(2, cols // step), max(2, rows // step)), Image.BOX), dtype=np.float64))
    v, u = (np.mgrid[:small.shape[0], :small.shape[1]] + 0.5) / np.array(small.shape)[:, None, None]

    def terms(v, u):
        return np.stack([np.ones_like(u), u, v, u * u, u * v, v * v], axis=-1)

    coeffs = np.linalg.lstsq(terms(v, u).reshape(-1, 6), small.ravel(), rcond=None)[0]
    return lambda row, col: np.exp(terms(np.asarray(row) / rows, np.asarray(col) / cols) @ coeffs)


def flatten(linear, strength, limit, anchor=None):
    """Divide out smooth lighting gradients within limits.

    The light level at `anchor` (row, column in crop pixels, may lie outside the crop), such as
    a neutral reference, is kept; without one the average light level is kept.
    """
    import numpy as np

    field = light_field(np.maximum(luminance(linear), 1e-5))
    rows, cols = np.mgrid[:linear.shape[0], :linear.shape[1]] + 0.5
    low = field(rows, cols)
    level = float(field(*anchor)) if anchor else np.exp(np.log(low).mean())
    stops = np.log2(level / low)
    spread = np.percentile(np.log2(low), [5, 95])
    correction = np.clip(stops * strength, -limit, limit)
    limited = float(np.mean(np.abs(stops * strength) > limit + 1e-9))
    out = linear * (2.0 ** correction)[..., None]
    return out, {"light_falloff_stops": round(float(spread[1] - spread[0]), 2),
                 "largest_correction_stops": round(float(np.abs(correction).max()), 2),
                 "share_at_limit": round(limited, 3)}


def blend_weights(n, band):
    import numpy as np

    width = max(1, int(round(n * band)))
    distance = np.minimum(np.arange(n), n - 1 - np.arange(n)).astype(np.float64)
    t = np.clip(distance / width, 0, 1)
    return t * t * (3 - 2 * t)


def make_seamless(values, band):
    """Cross-fade each border with the shifted image, keeping the local contrast."""
    import numpy as np

    out = values
    for axis in (1, 0):
        n = out.shape[axis]
        shifted = np.roll(out, n // 2, axis=axis)
        w = blend_weights(n, band)
        shape = [1] * out.ndim
        shape[axis] = n
        w = w.reshape(shape)
        mean = out.mean(axis=(0, 1), keepdims=True)
        mix = w * out + (1 - w) * shifted
        # Averaging two uncorrelated textures lowers their contrast; restore it.
        mix = (mix - mean) / np.sqrt(w * w + (1 - w) ** 2) + mean
        out = mix
    return out


def height_to_normal(height, pixel_size, depth):
    import numpy as np

    h = height * depth
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) / (2 * pixel_size)
    dy = (np.roll(h, 1, axis=0) - np.roll(h, -1, axis=0)) / (2 * pixel_size)
    normal = np.stack([-dx, -dy, np.ones_like(h)], axis=-1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    return normal * 0.5 + 0.5


def estimate_height(linear, scale):
    import numpy as np

    lum = np.log(np.maximum(luminance(linear), 1e-5))
    detail = lum - smooth(lum, max(1.0, scale * linear.shape[1] / 2), wrap=True)
    spread = np.percentile(detail, [2, 98])
    return np.clip((detail - spread[0]) / max(spread[1] - spread[0], 1e-6), 0, 1)


def save(array, path, mode="RGB"):
    import numpy as np
    from PIL import Image

    data = np.clip(np.round(array * 255), 0, 255).astype(np.uint8)
    Image.fromarray(data, mode if data.ndim == 3 else "L").save(path)


def preview(original, tile, path, labels):
    from PIL import Image, ImageDraw, ImageFont

    # Original and tiles share one pixel scale, so the seams are as visible as in the photo.
    height = 384
    left = original.resize((max(1, round(original.width * height / original.height)), height), Image.LANCZOS)
    cell = tile.resize((max(1, round(tile.width * height / tile.height)), height), Image.LANCZOS)
    gap, band = 16, 34
    sheet = Image.new("RGB", (left.width + gap + 2 * cell.width, 2 * height + band), (34, 36, 40))
    sheet.paste(left, (0, band))
    for i in range(4):
        sheet.paste(cell, (left.width + gap + (i % 2) * cell.width, band + (i // 2) * cell.height))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.load_default(size=18)
    except TypeError:
        font = ImageFont.load_default()
    draw.text((8, 7), labels[0], fill=(235, 235, 235), font=font)
    draw.text((left.width + gap + 8, 7), labels[1], fill=(235, 235, 235), font=font)
    sheet.save(path)


def process(args):
    import numpy as np
    from PIL import Image, ImageOps

    with Image.open(args.photo) as source:
        photo = ImageOps.exif_transpose(source).convert("RGB")
    crop = box(args.crop, "--crop") if args.crop else [0, 0, photo.width, photo.height]
    inside(crop, photo.size, "--crop")
    neutral = box(args.neutral, "--neutral") if args.neutral else None
    if neutral:
        inside(neutral, photo.size, "--neutral")

    linear = to_linear(np.asarray(photo, dtype=np.float64) / 255)
    gains = None
    if neutral:
        linear, gains = neutral_balance(linear, neutral, args.neutral_value)
    x, y, w, h = crop
    original = photo.crop((x, y, x + w, y + h))
    linear = linear[y:y + h, x:x + w]
    scale = min(1.0, args.size / max(w, h))
    if scale < 1:
        size = (max(8, round(w * scale)), max(8, round(h * scale)))
        linear = np.stack([np.asarray(Image.fromarray(linear[..., c].astype(np.float32), "F")
                                      .resize(size, Image.LANCZOS)) for c in range(3)], axis=-1)
        linear = np.clip(linear.astype(np.float64), 0, None)

    before = edge_step(to_srgb(linear))
    anchor = None
    if neutral:
        # The reference was lit by the light at its position; keep that level in the crop.
        cx, cy = neutral[0] + neutral[2] / 2 - x, neutral[1] + neutral[3] / 2 - y
        anchor = (cy * linear.shape[0] / h, cx * linear.shape[1] / w)
    flat, lighting = flatten(linear, args.flatten, args.max_correction, anchor)
    tile = np.clip(make_seamless(flat, args.blend), 0, 1)
    color = to_srgb(tile)
    after = edge_step(color)

    out = args.output
    out.mkdir(parents=True)
    save(color, out / "color.png")
    width_m = args.width
    height_m = width_m * tile.shape[0] / tile.shape[1]
    pixel = width_m / tile.shape[1]
    maps = {"color": "color.png"}
    relief = {"source": "none"}
    if args.height_map:
        with Image.open(args.height_map) as source:
            given = source.convert("F").resize((tile.shape[1], tile.shape[0]), Image.BICUBIC)
        height = np.asarray(given, dtype=np.float64)
        span = height.max() - height.min()
        height = (height - height.min()) / span if span > 0 else height * 0
        relief = {"source": "supplied", "file": str(args.height_map), "edge_step": edge_step(height[..., None])}
    elif args.relief == "estimate":
        height = estimate_height(tile, args.relief_scale)
        relief = {"source": "estimate",
                  "note": "Estimated from brightness: dark is treated as low. Not a measurement."}
    if relief["source"] != "none":
        relief["depth_mm"] = args.relief_depth
        name = "height-estimate.png" if relief["source"] == "estimate" else "height.png"
        save(height, out / name)
        save(height_to_normal(height, pixel, args.relief_depth / 1000), out / name.replace("height", "normal"))
        maps["height"], maps["normal"] = name, name.replace("height", "normal")

    preview(original, Image.open(out / "color.png"), out / "preview.png",
            ("Photo crop", "2 x 2 tiles of the material"))
    note = ("Balanced on the neutral reference" + (f" at linear {args.neutral_value}" if args.neutral_value else "")
            if neutral else "Uncertain: no neutral reference in the photograph; hue and brightness follow the camera.")
    warnings = []
    if lighting["share_at_limit"] > 0.05:
        warnings.append(f"{lighting['share_at_limit']:.0%} of the crop reached the correction limit of "
                        f"{args.max_correction} stops. If that is natural color variation, keep it; "
                        "otherwise raise --max-correction or crop a more evenly lit area.")
    if after["ratio"] > 1.5:
        warnings.append("The edge step is still visible. Increase --blend or choose a more uniform crop.")
    report = {
        "schema": SCHEMA, "photo": str(args.photo), "crop": crop,
        "tile_size_m": [round(width_m, 6), round(height_m, 6)],
        "pixels": [int(tile.shape[1]), int(tile.shape[0])],
        "maps": maps, "roughness": args.roughness,
        "roughness_note": "Constant value chosen by the user, not measured from the photograph.",
        "color": {"neutral_reference": neutral, "channel_gains": gains, "certainty": note},
        "lighting": {**lighting, "strength": args.flatten, "limit_stops": args.max_correction,
                     "model": "Smooth quadratic brightness gradient across the crop"},
        "edge_step": {"before": before, "after": after, "blend": args.blend},
        "relief": relief, "preview": "preview.png", "warnings": warnings,
    }
    (out / "material.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


# --- Blender material (runs inside Blender, no Pillow) --------------------------------------

def build_material(spec_path):
    """Create the photo material from material.json, projected at its physical size."""
    import bpy

    spec_path = Path(spec_path).resolve(strict=True)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    if spec.get("schema") != SCHEMA:
        raise ValueError(f"{spec_path} is not a photo material description.")
    folder = spec_path.parent
    width, height = spec["tile_size_m"]
    material = bpy.data.materials.new("Photo · " + folder.name)
    material.use_nodes = True
    material["lokalstudio_tile_size_m"] = [width, height]
    material["lokalstudio_color_certainty"] = spec["color"]["certainty"]
    tree = material.node_tree
    shader = tree.nodes.get("Principled BSDF")
    shader.inputs["Roughness"].default_value = spec["roughness"]
    coords = tree.nodes.new("ShaderNodeTexCoord")
    mapping = tree.nodes.new("ShaderNodeMapping")
    mapping.label = f"Tile {width * 100:.1f} x {height * 100:.1f} cm (object meters)"
    # Box projection keeps the tile at its real size without UVs; faces along X use the height scale.
    # Object coordinates are in scene units; convert them to meters first.
    meters = bpy.context.scene.unit_settings.scale_length
    mapping.inputs["Scale"].default_value = (meters / width, meters / height, meters / height)
    tree.links.new(coords.outputs["Object"], mapping.inputs["Vector"])
    coords.location, mapping.location, shader.location = (-900, 0), (-700, 0), (250, 0)
    tree.nodes.get("Material Output").location = (550, 0)

    def image(name, colorspace, y):
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.location = (-420, y)
        tex.projection, tex.projection_blend = "BOX", 0.25
        tex.image = bpy.data.images.load(str((folder / name).resolve(strict=True)), check_existing=False)
        tex.image.colorspace_settings.name = colorspace
        tex.image.pack()
        tree.links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
        return tex

    color = image(spec["maps"]["color"], "sRGB", 250)
    tree.links.new(color.outputs["Color"], shader.inputs["Base Color"])
    if "height" in spec["maps"]:
        relief = spec["relief"]
        tex = image(spec["maps"]["height"], "Non-Color", -50)
        bump = tree.nodes.new("ShaderNodeBump")
        bump.location = (-120, -100)
        bump.label = "Estimated relief" if relief["source"] == "estimate" else "Supplied relief"
        bump.inputs["Distance"].default_value = relief["depth_mm"] / 1000
        tree.links.new(tex.outputs["Color"], bump.inputs["Height"])
        tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return material


def blender_main(spec, output):
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    material = build_material(spec)
    material.use_fake_user = True
    width, height = material["lokalstudio_tile_size_m"]
    bpy.ops.mesh.primitive_plane_add(size=1)
    plane = bpy.context.object
    plane.name = "Photo material preview (2 x 2 tiles)"
    plane.scale = (2 * width, 2 * height, 1)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    plane.data.materials.append(material)
    bpy.ops.wm.save_as_mainfile(filepath=str(output), relative_remap=True)


def main():
    if "--" in sys.argv and "bpy" in sys.modules:
        spec, output = sys.argv[sys.argv.index("--") + 1:]
        return blender_main(spec, output)
    from cli_help import ArgumentParser

    p = ArgumentParser(description=__doc__)
    p.add_argument("photo", type=Path, help="Photograph of the surface (PNG, JPEG, TIFF ...)")
    p.add_argument("output", type=Path, help="New folder for the maps, report, preview and material.blend")
    p.add_argument("--width", type=float, required=True,
                   help="Real-world width of the crop in meters, for example 0.6")
    p.add_argument("--crop", help="Area to use: x,y,width,height in photo pixels (default: whole photo)")
    p.add_argument("--neutral", help="Gray or white reference in the photo: x,y,width,height in pixels")
    p.add_argument("--neutral-value", type=float,
                   help="Known linear reflectance of the reference, for example 0.18 for an 18 percent gray card")
    p.add_argument("--flatten", type=float, default=1.0,
                   help="Strength of the lighting correction, 0 (off) to 1 (default)")
    p.add_argument("--max-correction", type=float, default=1.0,
                   help="Largest brightening or darkening in stops (default 1). Limits removal of natural variation")
    p.add_argument("--blend", type=float, default=0.15,
                   help="Width of the seam cross-fade as a fraction of the tile (default 0.15)")
    p.add_argument("--size", type=int, default=2048, help="Longest side of the maps in pixels (default 2048)")
    p.add_argument("--roughness", type=float, default=0.6, help="Constant roughness, 0 to 1 (default 0.6)")
    relief = p.add_mutually_exclusive_group()
    relief.add_argument("--relief", choices=("none", "estimate"), default="none",
                        help="estimate: derive an approximate relief from brightness (labelled as an estimate)")
    relief.add_argument("--height-map", type=Path,
                        help="Tileable height map to use as relief, for example from a material recipe")
    p.add_argument("--relief-scale", type=float, default=0.05,
                   help="Largest relief feature for --relief estimate as a fraction of the width (default 0.05)")
    p.add_argument("--relief-depth", type=float, default=0.5, help="Relief depth in millimeters (default 0.5)")
    p.add_argument("--maps-only", action="store_true", help="Skip Blender and write only maps and report")
    a = p.parse_args()
    checks = [
        (math.isfinite(a.width) and a.width > 0, "--width must be a positive width in meters."),
        (0 <= a.flatten <= 1, "--flatten must be between 0 and 1."),
        (0 <= a.max_correction <= 8, "--max-correction must be between 0 and 8 stops."),
        (0 < a.blend <= 0.5, "--blend must be between 0 and 0.5."),
        (16 <= a.size <= 16384, "--size must be between 16 and 16384 pixels."),
        (0 <= a.roughness <= 1, "--roughness must be between 0 and 1."),
        (0 < a.relief_scale <= 0.5, "--relief-scale must be between 0 and 0.5."),
        (0 <= a.relief_depth <= 100, "--relief-depth must be between 0 and 100 mm."),
        (a.neutral_value is None or 0 < a.neutral_value <= 1, "--neutral-value must be between 0 and 1."),
        (a.neutral or a.neutral_value is None, "--neutral-value requires --neutral."),
        (not a.output.exists(), f"Choose a new output folder; {a.output} exists."),
    ]
    for ok, message in checks:
        if not ok:
            p.error(message)
    try:
        report = process(a)
    except ValueError as error:
        p.error(str(error))
    if not a.maps_only:
        from studio import run_blender
        run_blender("material_photo.py", [a.output / "material.json", a.output / "material.blend"])
    step = report["edge_step"]
    print(f"Tile: {report['tile_size_m'][0]} x {report['tile_size_m'][1]} m, {report['pixels'][0]} x {report['pixels'][1]} px")
    print(f"Edge step: {step['before']['edge']} -> {step['after']['edge']} (neighbor step {step['after']['neighbors']})")
    print(f"Lighting corrected: up to {report['lighting']['largest_correction_stops']} stops")
    print("Color: " + report["color"]["certainty"])
    if report["relief"]["source"] == "estimate":
        print("Relief: estimated from brightness, not measured.")
    for warning in report["warnings"]:
        print("Warning: " + warning)
    print(f"Wrote {a.output}")


if __name__ == "__main__":
    main()
