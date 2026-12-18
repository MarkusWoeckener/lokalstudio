"""Fit the parameters of a material recipe to a reference image.

The fit compares the color distribution and the size and direction of the structure on the same
physical window, so no render is needed per attempt. It writes the adjusted recipe, a report with the
mismatch before and after, and a side-by-side image. A single photograph does not show roughness,
metallic or relief depth under unknown light; the report names these and any parameter the image
leaves open, and says when the recipe's structure cannot match the reference.
"""

import copy
import json
import math
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

import material_recipe as recipes

ANALYSIS = 160  # pixels across the compared window
RADIAL_BINS = 12
ANGLE_BINS = 12
# Verdict limits, calibrated on synthetic recipes and CC0 photographs (tests/test_material_fit.py).
MATCH = {"size": 0.25, "direction": 0.25, "pattern": 0.2, "color": 5.0}
NO_MATCH = {"size": 0.4, "direction": 0.4, "pattern": 0.3, "color": 12.0}
# The fit does not optimize regularity, so it can still tell tiles, cobbles or tread from noise.
REGULARITY_GAP = 0.12

# Fitted parameters per structure: field, low, high, logarithmic.
STRUCTURE = {
    "wood": [("ring_spacing", 0.001, 0.03, True), ("ring_contrast", 0.0, 1.0, False), ("figure", 0.0, 1.0, False),
             ("pores", 0.0, 1.0, False), ("pore_size", 0.0002, 0.003, True), ("fiber", 0.0, 1.0, False)],
    "weave": [("thread_spacing", 0.0002, 0.02, True), ("gap", 0.0, 0.6, False), ("fuzz", 0.0, 1.0, False),
              ("irregularity", 0.0, 1.0, False)],
    "stone": [("grain_size", 0.0002, 0.02, True), ("mottling_size", 0.01, 2.0, True), ("speckles", 0.0, 1.0, False),
              ("veins", 0.0, 1.0, False), ("vein_spacing", 0.01, 1.0, True), ("pits", 0.0, 1.0, False)],
    "metal": [("brushing", 0.0, 1.0, False), ("brush_angle", 0.0, 180.0, False), ("mottling", 0.0, 1.0, False)],
    "panel": [("panel_size", 0.02, 2.0, True), ("groove_width", 0.0005, 0.03, True), ("grain", 0.0, 1.0, False)],
}
LAYER_FIELDS = {"scratches": "amount", "wear": "amount", "dirt": "amount", "patina": "amount", "coating": "coverage"}
UNSEEN = {
    "roughness": "a single photograph under unknown light does not separate gloss from color",
    "metallic": "a single photograph under unknown light does not separate metal from color",
    "relief_depth": "the height of the relief needs a second light direction",
    "seed": "the seed only places features at random",
}


def _lab(srgb):
    linear = np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)
    xyz = linear @ np.array([[0.4124, 0.2126, 0.0193], [0.3576, 0.7152, 0.1192], [0.1805, 0.0722, 0.9505]])
    xyz /= np.array([0.9505, 1.0, 1.089])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack((116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])), axis=-1)


def _square(image):
    w, h = image.size
    side = min(w, h)
    return image.crop(((w - side) // 2, (h - side) // 2, (w - side) // 2 + side, (h - side) // 2 + side))


def _array(image, size=ANALYSIS):
    return np.asarray(image.convert("RGB").resize((size, size), Image.BOX), np.float64) / 255.0


_FREQ = None


def _frequencies():
    global _FREQ
    if _FREQ is None:
        f = np.fft.fftfreq(ANALYSIS) * ANALYSIS
        fx, fy = np.meshgrid(f, f)
        radius = np.hypot(fx, fy)
        edges = np.geomspace(2, ANALYSIS / 2, RADIAL_BINS + 1)
        radial = np.digitize(radius, edges) - 1
        angle = np.mod(np.arctan2(fy, fx), np.pi)
        angular = np.minimum((angle / np.pi * ANGLE_BINS).astype(int), ANGLE_BINS - 1)
        window = np.outer(np.hanning(ANALYSIS), np.hanning(ANALYSIS))
        _FREQ = fx, fy, radius, radial, angular, window, edges
    return _FREQ


def features(srgb):
    """Color quantiles in Lab, and the luminance spectrum by scale and by direction."""
    fx, fy, radius, radial, angular, window, edges = _frequencies()
    lab = _lab(srgb)
    quantiles = np.percentile(lab.reshape(-1, 3), [5, 25, 50, 75, 95], axis=0)
    lum = lab[..., 0]
    lum = (lum - lum.mean()) * window
    power = np.abs(np.fft.fft2(lum)) ** 2
    valid = (radial >= 0) & (radial < RADIAL_BINS)
    by_size = np.bincount(radial[valid], power[valid], RADIAL_BINS)
    by_size = by_size / (by_size.sum() or 1)
    mid = valid & (radius >= 4)
    by_angle = np.bincount(angular[mid], power[mid], ANGLE_BINS)
    by_angle = by_angle / (by_angle.sum() or 1)
    jxx, jyy, jxy = (float(np.sum(power[mid] * a[mid] * b[mid])) for a, b in ((fx, fx), (fy, fy), (fx, fy)))
    coherence = math.hypot(jxx - jyy, 2 * jxy) / ((jxx + jyy) or 1)
    # The spectrum is perpendicular to stripes; report the direction of the stripes in the image.
    spectral = 0.5 * math.degrees(math.atan2(2 * jxy, jxx - jyy))
    # Image rows run down: flip to counterclockwise degrees from the right.
    direction = (-spectral + 90) % 180
    peak = float(np.sum(by_size * np.sqrt(edges[:-1] * edges[1:])))
    # Sparsity of the features at three scales: pores, speckles and joints raise the kurtosis of the
    # band-pass luminance; random mottling keeps it near 3.
    norm = (lab[..., 0] - lab[..., 0].mean()) / (lab[..., 0].std() + 1e-6)
    sparsity = []
    for sigma in (1.0, 2.5, 6.0):
        band = ndimage.gaussian_filter(norm, sigma, mode="wrap") - ndimage.gaussian_filter(norm, 2 * sigma, mode="wrap")
        z = (band - band.mean()) / (band.std() + 1e-9)
        # A uniform image has no band-pass contrast at all; keep its kurtosis finite.
        sparsity.append(math.log(max(float(np.mean(z**4)), 1e-3)))
    return {"quantiles": quantiles, "size": by_size, "angle": by_angle, "coherence": coherence,
            "direction": direction, "peak": peak, "contrast": float(np.std(lab[..., 0])),
            "sparsity": np.array(sparsity)}


def regularity(srgb):
    """Strongest repeat of the luminance outside the central blob of its autocorrelation (0 to 1)."""
    lum = _lab(srgb)[..., 0]
    lum = lum - lum.mean()
    window = _frequencies()[5]
    acf = np.fft.fftshift(np.real(np.fft.ifft2(np.abs(np.fft.fft2(lum * window)) ** 2)))
    if acf.max() <= 1e-12:  # a uniform image does not repeat
        return 0.0
    base = np.fft.fftshift(np.real(np.fft.ifft2(np.abs(np.fft.fft2(window)) ** 2)))
    acf, base = acf / acf.max(), base / base.max()
    n = acf.shape[0]
    y, x = np.mgrid[:n, :n]
    radius = np.hypot(x - n // 2, y - n // 2)
    rings = radius.astype(int)
    profile = np.bincount(rings.ravel(), acf.ravel()) / np.bincount(rings.ravel())
    lobe = int(np.argmax(profile < 0.3)) or 2
    ratio = acf / np.maximum(base, 0.2)
    return float(ratio[(radius > 1.5 * lobe) & (radius < n / 3)].max())


def mismatch(a, b):
    color = float(np.mean(np.abs(a["quantiles"] - b["quantiles"])))
    # Mean factor between the spectra per band, as a base-10 logarithm: 0.3 is a factor of 2.
    # Bands with almost no power (JPEG noise, the finest band) count less.
    def spectrum(x, y):
        weight = np.sqrt(x + y)
        return float(np.average(np.abs(np.log10((x + 1e-5) / (y + 1e-5))), weights=weight))

    size = spectrum(a["size"], b["size"])
    direction = spectrum(a["angle"], b["angle"])
    pattern = float(np.mean(np.abs(a["sparsity"] - b["sparsity"])))
    return {"total": color / 10 + 2 * size + 2 * direction + 2 * pattern, "color": color, "size": size,
            "direction": direction, "pattern": pattern}


def view(recipe, width, extras=None, size=ANALYSIS):
    """The material as seen on a window `width` meters wide, at `size` pixels.

    A tile larger than the window is replaced by one that spans the window: the statistics stay the
    same and the variant stays cheap. A smaller tile repeats across the window.
    """
    tile = recipe["tile_size"]
    if tile >= width:
        # Twice the pixels, averaged down, so sharp threads and pores do not alias.
        recipe = {**recipe, "tile_size": width}
        n = side = 2 * size
    else:
        n = max(64, int(round(size * tile / width)))
        side = int(round(width / tile * n))
    maps, _ = recipes.generate(recipe, n, extras, minimum=64)
    tiled = _repeat(maps["color"], n, side, 2 * size)
    image = Image.fromarray(np.uint8(np.rint(np.clip(tiled, 0, 1) * 255)))
    if tiled.shape[0] != size:
        image = image.resize((size, size), Image.BOX)
    return np.asarray(image, np.float64) / 255.0, n, side


def _repeat(field, n, side, limit):
    """`field` (n pixels per tile) repeated over `side` pixels, sampled at most `limit` pixels wide.

    A small tile on a wide window would need side x side pixels; above `limit` the repeat is sampled
    at `limit` pixels instead, box-filtered with up to 4 x 4 samples per pixel, so memory stays bounded.
    """
    if side <= limit:
        reps = int(math.ceil(side / n))
        tiled = np.tile(field, (reps, reps) + (1,) * (field.ndim - 2)) if reps > 1 else field
        return tiled[:side, :side]
    step = side / limit
    sub = min(4, int(math.ceil(step)))
    total = np.zeros((limit, limit) + field.shape[2:], np.float64)
    for a in range(sub):
        rows = np.floor((np.arange(limit) + (a + 0.5) / sub) * step).astype(np.int64) % n
        picked = field[rows]
        for b in range(sub):
            cols = np.floor((np.arange(limit) + (b + 0.5) / sub) * step).astype(np.int64) % n
            total += picked[:, cols]
    return total / (sub * sub)


def _parameters(recipe, fit_lengths):
    kind = recipe["structure"]
    params = []
    for field, low, high, log in STRUCTURE[kind]:
        if log and not fit_lengths:
            continue
        params.append(((kind, field), low, high, log))
    for layer, field in LAYER_FIELDS.items():
        if layer in recipe:
            params.append(((layer, field), 0.0, 1.0, False))
    return params


def _get(recipe, path):
    return recipe[path[0]][path[1]]


def _set(recipe, path, value):
    recipe[path[0]][path[1]] = float(value)


def _to_unit(value, low, high, log):
    if log:
        return (math.log(value) - math.log(low)) / (math.log(high) - math.log(low))
    return (value - low) / (high - low)


def _from_unit(unit, low, high, log):
    unit = min(max(unit, 0.0), 1.0)
    if log:
        return math.exp(math.log(low) + unit * (math.log(high) - math.log(low)))
    return low + unit * (high - low)


def _scale_lengths(recipe, factor):
    kind = recipe["structure"]
    for field, low, high, log in STRUCTURE[kind]:
        if log:
            spec = recipes.STRUCTURE[kind][field][1]
            _set(recipe, (kind, field), min(max(_get(recipe, (kind, field)) * factor, spec[0]), spec[1]))


def _fit_colors(recipe, reference, width, rounds=3):
    """Move the color stops and layer colors toward the reference by luminance rank."""
    ref = reference.reshape(-1, 3)
    ref_linear = np.where(ref <= 0.04045, ref / 12.92, ((ref + 0.055) / 1.055) ** 2.4)
    ref_lum = ref_linear @ np.array([0.2126, 0.7152, 0.0722])
    order = np.argsort(ref_lum)
    bins = 24
    ref_bins = np.array([chunk.mean(axis=0) for chunk in np.array_split(ref_linear[order], bins)])
    for _ in range(rounds):
        extras = {}
        image, n, side = view(recipe, width, extras)
        gen = image.reshape(-1, 3)
        gen_linear = np.where(gen <= 0.04045, gen / 12.92, ((gen + 0.055) / 1.055) ** 2.4)
        gen_lum = gen_linear @ np.array([0.2126, 0.7152, 0.0722])
        rank = np.empty(len(gen_lum), int)
        rank[np.argsort(gen_lum)] = np.arange(len(gen_lum))
        target = ref_bins[np.minimum(rank * bins // len(gen_lum), bins - 1)]
        tone = _crop(extras["tone"], recipe, width, n, side).reshape(-1)
        masks = {k: _crop(v, recipe, width, n, side).reshape(-1) for k, v in extras["masks"].items()}
        base = np.ones_like(tone)
        for mask in masks.values():
            base = base * (1 - mask)
        stops = recipe["colors"]
        for i, hex_color in enumerate(stops):
            position = i / max(len(stops) - 1, 1)
            weight = np.clip(1 - np.abs(tone - position) * max(len(stops) - 1, 1), 0, 1) * base
            if len(stops) == 1:
                weight = base
            if weight.sum() < 20:
                continue
            ratio = (weight @ target + 1e-4) / (weight @ gen_linear + 1e-4)
            stops[i] = _hex(recipes._linear(hex_color) * np.clip(ratio, 0.25, 4))
        for layer, mask in masks.items():
            key = {"weft": None}.get(layer, layer)
            strong = mask > 0.6
            if key is None:
                if strong.sum() > 20:
                    ratio = (target[strong].mean(0) + 1e-4) / (gen_linear[strong].mean(0) + 1e-4)
                    weft = recipe["weave"]["weft_color"]
                    recipe["weave"]["weft_color"] = _hex(recipes._linear(weft) * np.clip(ratio, 0.25, 4))
            elif strong.sum() > 20 and "color" in recipe.get(key, {}):
                recipe[key]["color"] = _hex(target[strong].mean(0))
    return recipe


def _crop(field, recipe, width, n, side):
    tiled = _repeat(field, n, side, 2 * ANALYSIS)
    image = Image.fromarray(np.float32(tiled), mode="F")
    if tiled.shape[0] != ANALYSIS:
        image = image.resize((ANALYSIS, ANALYSIS), Image.BOX)
    return np.asarray(image, np.float64)


def _hex(linear):
    srgb = recipes._srgb(np.clip(np.asarray(linear, float), 0, 1))
    return "".join(f"{int(round(v * 255)):02X}" for v in srgb)


def _rotate(image, degrees):
    """Rotate a square reference and keep the central square that stays filled.

    Returns the image and the share of the original width that it still shows.
    """
    degrees = degrees % 180
    turns = round(degrees / 90)
    if abs(degrees - 90 * turns) < 8:
        return (image.rotate(90 * turns, expand=True) if turns % 2 else image), 1.0
    rotated = image.rotate(degrees, resample=Image.BICUBIC)
    side = image.size[0]
    inner = int(side / (abs(math.cos(math.radians(degrees))) + abs(math.sin(math.radians(degrees)))))
    offset = (side - inner) // 2
    return rotated.crop((offset, offset, offset + inner, offset + inner)), inner / side


def _evaluate(recipe, width, target):
    image, _, _ = view(recipe, width)
    return mismatch(features(image), target), image


def fit(recipe, reference_path, image_width=None, budget=300, seed=0):
    """Fit recipe to the reference photograph and return (fitted recipe, report dict, images)."""
    started = time.perf_counter()
    recipe = recipes.validate(copy.deepcopy(recipe))
    original = copy.deepcopy(recipe)
    with Image.open(reference_path) as opened:
        full = opened.size[0]
        photo = _square(opened.convert("RGB"))
    # --image-width is the width of the whole photograph; the square crop shows less of it.
    if image_width is not None:
        image_width = image_width * photo.size[0] / full
    kind = recipe["structure"]
    rng = np.random.default_rng(seed)
    evaluations = 0
    notes = []

    # 1. Image width: given, or estimated from the recipe's own structure size.
    reference = _array(photo)
    ref_features = features(reference)
    fit_lengths = image_width is not None
    width = image_width
    if width is None:
        own, _, _ = view(recipe, recipe["tile_size"])
        own_peak = features(own)["peak"] / recipe["tile_size"]  # cycles per meter
        width = float(np.clip(ref_features["peak"] / own_peak, 0.005, 20))
        candidates = [width * f for f in (0.5, 0.71, 1.0, 1.41, 2.0)]
        width = min(candidates, key=lambda w: _evaluate(recipe, w, ref_features)[0]["total"])
        evaluations += len(candidates) + 1

    # 2. Direction: turn the reference so its structure runs like the recipe's.
    rotation = 0.0
    own_image, _, _ = view(recipe, width)
    own_features = features(own_image)
    if kind != "metal" and ref_features["coherence"] > 0.15 and own_features["coherence"] > 0.15:
        rotation = (own_features["direction"] - ref_features["direction"]) % 180
        if rotation > 90:
            rotation -= 180
        if abs(rotation) >= 3:
            photo, kept = _rotate(photo, rotation)
            if kept != 1.0:
                width *= kept
                own_features = features(view(recipe, width)[0])
                evaluations += 1
            reference = _array(photo)
            ref_features = features(reference)
        else:
            rotation = 0.0

    before, before_image = _evaluate(recipe, width, ref_features)
    evaluations += 1
    if fit_lengths:
        factor = own_features["peak"] / max(ref_features["peak"], 1e-6) * (recipe["tile_size"] / width)
        trial = copy.deepcopy(recipe)
        _scale_lengths(trial, factor)
        score, _ = _evaluate(trial, width, ref_features)
        evaluations += 1
        if score["total"] < before["total"]:
            recipe = trial

    recipe = _fit_colors(recipe, reference, width)
    evaluations += 3
    if kind == "weave":
        options = []
        for pattern in ("plain", "twill", "basket"):
            trial = copy.deepcopy(recipe)
            trial["weave"]["pattern"] = pattern
            options.append((_evaluate(trial, width, ref_features)[0]["total"], pattern))
        evaluations += 3
        recipe["weave"]["pattern"] = min(options)[1]

    # 3. Local random search in normalized parameter space, with a shrinking step.
    params = _parameters(recipe, fit_lengths)
    best, _ = _evaluate(recipe, width, ref_features)
    evaluations += 1
    search = max(budget - evaluations - 2 * len(params) - 6, 0)
    for i in range(search):
        step = 0.3 * (0.05 / 0.3) ** (i / max(search - 1, 1))
        trial = copy.deepcopy(recipe)
        changed = rng.random(len(params)) < max(0.3, 1.5 / max(len(params), 1))
        if not changed.any():
            changed[rng.integers(len(params))] = True
        for (path, low, high, log), move in zip(params, changed):
            if move:
                unit = _to_unit(_get(trial, path), low, high, log) + step * rng.standard_normal()
                _set(trial, path, _from_unit(unit, low, high, log))
        score, _ = _evaluate(trial, width, ref_features)
        evaluations += 1
        if score["total"] < best["total"]:
            recipe, best = trial, score
    recipe = _fit_colors(recipe, reference, width)
    evaluations += 3
    after, after_image = _evaluate(recipe, width, ref_features)
    evaluations += 1

    # 4. Parameters the image does not determine: moving them barely changes the mismatch.
    undetermined = [{"field": k, "reason": v} for k, v in UNSEEN.items()]
    if not fit_lengths:
        undetermined.append({"field": "lengths", "reason": "the image width is unknown; the lengths are kept and "
                             f"the image is taken to span {width:.3g} m. Pass --image-width to fit them"})
    for path, low, high, log in params:
        unit = _to_unit(_get(recipe, path), low, high, log)
        change = 0.0
        for delta in (-0.15, 0.15):
            trial = copy.deepcopy(recipe)
            _set(trial, path, _from_unit(unit + delta, low, high, log))
            change = max(change, abs(_evaluate(trial, width, ref_features)[0]["total"] - after["total"]))
            evaluations += 1
        if change < 0.02 * max(after["total"], 0.05):
            undetermined.append({"field": ".".join(path), "reason": "changing it barely changes the mismatch"})

    gap = regularity(reference) - regularity(after_image)
    verdict, reasons = _verdict(after, gap)
    for key in ("tile_size", "relief_depth", "roughness", "metallic"):
        recipe[key] = original[key]
    if not fit_lengths:
        notes.append(f"The image is taken to span {width:.3g} m.")
    report = {
        "verdict": verdict,
        "reasons": reasons,
        "structure": kind,
        "before": before,
        "after": after,
        "improvement": round(before["total"] / max(after["total"], 1e-6), 2),
        "regularity_gap": round(gap, 3),
        "image_width_m": round(width, 5),
        "image_width_given": fit_lengths,
        "rotate_material_deg": round(-rotation, 1),
        "reference_direction_deg": round(ref_features["direction"], 1),
        "undetermined": undetermined,
        "changed": _changes(original, recipe),
        "evaluations": evaluations,
        "seconds": round(time.perf_counter() - started, 1),
        "notes": notes,
    }
    return recipe, report, (reference, before_image, after_image)


def _verdict(score, gap=0.0):
    reasons = []
    if gap > REGULARITY_GAP:
        reasons.append(f"the reference repeats a regular pattern (such as tiles, cobbles or tread) that this "
                       f"structure does not produce (regularity gap {gap:.2f}, limit {REGULARITY_GAP})")
    for key, label in (("size", "the size distribution of the structure"),
                       ("direction", "the direction of the structure"),
                       ("pattern", "the kind of pattern (how sparse or blocky its features are)"),
                       ("color", "the color distribution")):
        if score[key] > NO_MATCH[key]:
            reasons.append(f"{label} still differs ({key} mismatch {score[key]:.2f}, limit {NO_MATCH[key]})")
    if reasons:
        return "no match", reasons
    weak = [key for key in MATCH if score[key] > MATCH[key]]
    if weak:
        return "approximate", [f"{key} mismatch {score[key]:.2f} is above {MATCH[key]}" for key in weak]
    return "match", []


def _changes(old, new):
    out = []

    def walk(a, b, prefix):
        for key in b:
            path = f"{prefix}.{key}" if prefix else key
            if isinstance(b[key], dict):
                walk(a.get(key, {}), b[key], path)
            elif a.get(key) != b[key]:
                before, after = a.get(key), b[key]
                if isinstance(after, float):
                    after = round(after, 6)
                out.append({"field": path, "before": before, "after": after})

    walk(old, new, "")
    return out


def comparison(images, report, path, size=320):
    labels = ["Reference" + (f" (turned {report['rotate_material_deg']:+g}°)" if report["rotate_material_deg"] else ""),
              f"Recipe before ({report['before']['total']:.2f})", f"Fitted ({report['after']['total']:.2f})"]
    sheet = Image.new("RGB", (size * 3 + 40, size + 56), (245, 245, 245))
    draw = ImageDraw.Draw(sheet)
    for i, (pixels, label) in enumerate(zip(images, labels)):
        tile = Image.fromarray(np.uint8(np.rint(np.clip(pixels, 0, 1) * 255))).resize((size, size), Image.NEAREST)
        sheet.paste(tile, (10 + i * (size + 10), 10))
        draw.text((10 + i * (size + 10), size + 16), label, fill=(20, 20, 20))
    draw.text((10, size + 34), f"{report['verdict']} · window {report['image_width_m']:g} m", fill=(20, 20, 20))
    sheet.save(path)


def markdown(report, recipe_name):
    lines = [f"# Fit of `{recipe_name}` to the reference", "",
             f"**Result: {report['verdict']}.**" + (" " + "; ".join(report["reasons"])[:1].upper()
                                                  + "; ".join(report["reasons"])[1:] + "." if report["reasons"] else ""),
             "", "| Mismatch | Before | After |", "| --- | --- | --- |"]
    for key in ("total", "color", "size", "direction", "pattern"):
        lines.append(f"| {key} | {report['before'][key]:.3f} | {report['after'][key]:.3f} |")
    lines += ["", f"Improvement: {report['improvement']}x in {report['evaluations']} variants, {report['seconds']} s.",
              f"Compared window: {report['image_width_m']:g} m "
              + ("(from the given image width, after cropping)." if report["image_width_given"] else "(estimated from the recipe's sizes).")]
    if report["rotate_material_deg"]:
        lines.append(f"Turn the material by {report['rotate_material_deg']:+g}° on the object (for example in its UV "
                     "mapping) to match the direction of the reference.")
    lines += ["", "## Changed fields", ""]
    lines += [f"- `{c['field']}`: {c['before']} → {c['after']}" for c in report["changed"]] or ["- none"]
    lines += ["", "## Not determined by the image", ""]
    lines += [f"- `{u['field']}`: {u['reason']}." for u in report["undetermined"]]
    lines += ["", "Color mismatch is the mean Lab difference of the 5th to 95th percentiles. Size and direction "
              "mismatch are the mean factor between the luminance spectra by scale and by angle, as a base-10 "
              "logarithm (0.3 is a factor of 2). Pattern mismatch compares the kurtosis of the luminance at three "
              "scales, which separates sparse or blocky features from even ones.", ""]
    return "\n".join(lines)


def write(recipe, report, images, folder):
    (folder / "recipe.json").write_text(json.dumps(recipe, indent=2) + "\n", "utf8")
    (folder / "report.json").write_text(json.dumps(report, indent=2) + "\n", "utf8")
    (folder / "report.md").write_text(markdown(report, recipe["name"]), "utf8")
    comparison(images, report, folder / "comparison.png")
