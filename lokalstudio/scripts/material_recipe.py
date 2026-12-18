"""Create a tileable PBR material from a short recipe file.

One height structure drives color, relief, roughness and cavity shading, so the channels agree.
The recipe gives the structure (wood, weave, stone or metal), its real-world dimensions in meters,
colors and roughness, plus optional surface layers (scratches, wear, dirt, patina, coating).
Patterns are defined in cycles per tile, so every resolution shows the same pattern and the same
recipe and seed always give the same maps.
"""

import hashlib
import json
import math
import re
import time
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import fft, special

STRUCTURES = ("wood", "weave", "stone", "metal", "panel")
MIN_SIZE, MAX_SIZE = 256, 4096
TEMPLATES = Path(__file__).resolve().parents[1] / "templates" / "material-recipes"

# Field: (kind, allowed, default). Lengths are meters, angles degrees.
COMMON = {
    "name": ("name", None, None),
    "structure": ("choice", STRUCTURES, None),
    "tile_size": ("float", (0.01, 10.0), None),
    "relief_depth": ("float", (0.0, 0.02), 0.0005),
    "colors": ("colors", (1, 4), None),
    "roughness": ("range", (0.0, 1.0), None),
    "metallic": ("float", (0.0, 1.0), 0.0),
    "seed": ("int", (0, 2**31 - 1), 0),
    "emission": ("float", (0.0, 50.0), 0.0),
}
STRUCTURE = {
    "wood": {
        "ring_spacing": ("float", (0.0005, 0.05), 0.004),
        "ring_contrast": ("float", (0.0, 1.0), 0.6),
        "figure": ("float", (0.0, 1.0), 0.4),
        "pores": ("float", (0.0, 1.0), 0.4),
        "pore_size": ("float", (0.0001, 0.005), 0.0006),
        "fiber": ("float", (0.0, 1.0), 0.5),
    },
    "weave": {
        "thread_spacing": ("float", (0.0002, 0.02), 0.001),
        "pattern": ("choice", ("plain", "twill", "basket"), "plain"),
        "weft_color": ("color", None, None),
        "gap": ("float", (0.0, 0.6), 0.12),
        "fuzz": ("float", (0.0, 1.0), 0.3),
        "irregularity": ("float", (0.0, 1.0), 0.3),
    },
    "stone": {
        "grain_size": ("float", (0.0001, 0.02), 0.001),
        "mottling_size": ("float", (0.005, 5.0), 0.1),
        "speckles": ("float", (0.0, 1.0), 0.4),
        "veins": ("float", (0.0, 1.0), 0.0),
        "vein_spacing": ("float", (0.005, 2.0), 0.08),
        "pits": ("float", (0.0, 1.0), 0.2),
    },
    "metal": {
        "brushing": ("float", (0.0, 1.0), 0.5),
        "brush_angle": ("float", (0.0, 180.0), 0.0),
        "mottling": ("float", (0.0, 1.0), 0.3),
    },
    "panel": {
        "panel_size": ("float", (0.01, 5.0), 0.5),
        "aspect": ("float", (0.25, 4.0), 1.0),
        "groove_width": ("float", (0.0005, 0.05), 0.006),
        "grain": ("float", (0.0, 1.0), 0.3),
        "glow": ("choice", ("none", "grooves", "windows"), "none"),
        "window_fraction": ("float", (0.1, 0.9), 0.5),
        "glow_color": ("color", None, None),
    },
}
LAYERS = {
    "scratches": {
        "amount": ("float", (0.0, 1.0), 0.3),
        "length": ("float", (0.001, 1.0), 0.03),
        "width": ("float", (0.00005, 0.002), 0.0002),
        "angle": ("float", (0.0, 180.0), None),
    },
    "wear": {"amount": ("float", (0.0, 1.0), 0.3)},
    "dirt": {"amount": ("float", (0.0, 1.0), 0.3), "color": ("color", None, "3A3128")},
    "patina": {
        "amount": ("float", (0.0, 1.0), 0.3),
        "color": ("color", None, "4E7A62"),
        "roughness": ("float", (0.0, 1.0), 0.8),
    },
    "coating": {
        "coverage": ("float", (0.0, 1.0), 0.85),
        "color": ("color", None, None),
        "roughness": ("float", (0.0, 1.0), 0.45),
    },
}


LENGTHS = {"tile_size", "relief_depth", "ring_spacing", "pore_size", "thread_spacing", "grain_size",
           "mottling_size", "vein_spacing", "length", "width", "panel_size", "groove_width"}


class RecipeError(ValueError):
    pass


def _value(path, kind, allowed, value):
    def fail(rule):
        raise RecipeError(f"{path}: {value!r} {rule}")

    if kind == "name":
        if not isinstance(value, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", value):
            fail("must be lowercase letters, digits, - or _ (start with a letter, at most 64)")
        return value
    if kind == "choice":
        if value not in allowed:
            fail("must be one of " + ", ".join(allowed))
        return value
    if kind == "color":
        if not isinstance(value, str) or not re.fullmatch(r"#?[0-9A-Fa-f]{6}", value):
            fail("must be a hex color such as A78658")
        return value.lstrip("#").upper()
    if kind == "colors":
        if isinstance(value, str):
            value = [value]
        if not isinstance(value, list) or not allowed[0] <= len(value) <= allowed[1]:
            fail(f"must list {allowed[0]} to {allowed[1]} hex colors, light to dark")
        return [_value(f"{path}[{i}]", "color", None, c) for i, c in enumerate(value)]
    if kind == "range":
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            value = [value, value]
        if not isinstance(value, list) or len(value) != 2:
            fail("must be a number or [low, high]")
        low, high = (_value(f"{path}[{i}]", "float", allowed, v) for i, v in enumerate(value))
        if low > high:
            fail("must list the lower value first")
        return [low, high]
    integer = kind == "int"
    if isinstance(value, bool) or not isinstance(value, int if integer else (int, float)) or not math.isfinite(value):
        fail("must be " + ("a whole number" if integer else "a number"))
    if not allowed[0] <= value <= allowed[1]:
        name = path.rsplit(".", 1)[-1].split("[")[0]
        unit = " m" if name in LENGTHS else " degrees" if name.endswith("angle") else ""
        fail(f"is outside the allowed range {allowed[0]:g} to {allowed[1]:g}{unit}")
    return int(value) if integer else float(value)


def _fields(path, spec, given):
    if not isinstance(given, dict):
        raise RecipeError(f"{path or 'recipe'}: must be an object")
    unknown = sorted(set(given) - set(spec))
    if unknown:
        where = f"{path}.{unknown[0]}" if path else unknown[0]
        raise RecipeError(f"{where}: unknown field; allowed: " + ", ".join(spec))
    out = {}
    for key, (kind, allowed, default) in spec.items():
        where = f"{path}.{key}" if path else key
        if given.get(key) is None:
            if default is None and kind not in ("color",) and not (kind == "float" and key == "angle"):
                raise RecipeError(f"{where}: required field is missing")
            out[key] = default
        else:
            out[key] = _value(where, kind, allowed, given[key])
    return out


def validate(recipe):
    """Return the recipe with defaults filled in. An invalid value names its field and allowed range."""
    if not isinstance(recipe, dict):
        raise RecipeError("recipe: must be a JSON object")
    structures = set(STRUCTURE) & set(recipe)
    top = {k: v for k, v in recipe.items() if k not in STRUCTURE and k not in LAYERS}
    out = _fields("", COMMON, top)
    kind = out["structure"]
    if structures - {kind}:
        raise RecipeError(f"{sorted(structures - {kind})[0]}: settings for another structure than {kind!r}")
    out[kind] = _fields(kind, STRUCTURE[kind], recipe.get(kind) or {})
    for layer, spec in LAYERS.items():
        if recipe.get(layer) is not None:
            values = _fields(layer, spec, recipe[layer])
            if layer == "coating" and values["color"] is None:
                raise RecipeError("coating.color: required field is missing")
            out[layer] = values
    return out


def load(path):
    try:
        recipe = json.loads(Path(path).read_text("utf-8-sig"))
    except json.JSONDecodeError as error:
        raise RecipeError(f"{path}: not valid JSON ({error})") from None
    return validate(recipe)


def _linear(hex_color):
    srgb = np.frombuffer(bytes.fromhex(hex_color), np.uint8) / 255.0
    return np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)


def _srgb(linear):
    linear = np.clip(linear, 0, 1)
    return np.where(linear <= 0.0031308, linear * 12.92, 1.055 * linear ** (1 / 2.4) - 0.055)


def _smooth(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0), 0, 1)
    return t * t * (3 - 2 * t)


class Field:
    """Tileable fields on an n x n grid. Patterns live in cycles per tile, so they do not depend on n."""

    def __init__(self, n, tile, seed):
        self.n, self.tile, self.seed = n, tile, seed
        axis = (np.arange(n, dtype=np.float32) + 0.5) / n
        # u runs to the right, v runs up the image, as in texture coordinates.
        self.u, self.v = np.meshgrid(axis, axis[::-1])

    def _rng(self, key):
        digest = hashlib.sha256(f"{self.seed}:{key}".encode()).digest()
        return np.random.default_rng(int.from_bytes(digest[:8], "little"))

    def noise(self, key, shortest, longest, slope=1.0, stretch=1.0, angle=90.0):
        """Gaussian noise with unit deviation and wavelengths from shortest to longest (meters).

        stretch > 1 elongates features along angle (degrees from the u axis). Random coefficients are
        drawn in frequency shells with their own seeds, so a shell is the same at every n; n only
        decides how many shells fit.
        """
        lo, hi = self.tile / max(longest, shortest), self.tile / shortest
        if hi < 1:  # even the shortest wavelength is longer than the tile
            return np.zeros((self.n, self.n), np.float32)
        full = min(int(math.ceil(hi * 1.3)), MAX_SIZE // 2)
        k = min(full, self.n // 2 - 1)
        a = math.radians(angle)
        cos, sin = np.float32(math.cos(a)), np.float32(math.sin(a))

        def weight(kx, ky):
            along = kx * cos + ky * sin
            across = ky * cos - kx * sin
            f2 = np.maximum((along * np.float32(stretch)) ** 2 + across**2, np.float32(1e-6))
            w = f2 ** np.float32(-slope / 2)
            w *= 1 - np.exp(-((f2 / np.float32(lo * lo)) ** 2))
            w *= np.exp(-((f2 / np.float32(hi * hi)) ** 2))
            return np.where((kx == 0) & (ky == 0), np.float32(0), w)

        # Expected deviation of the whole band, from a grid sampled coarsely enough to stay cheap.
        step = max(1, full // 192)
        gx = np.arange(0, full + 1, step, dtype=np.float32)[None, :]
        gy = np.arange(-full, full + 1, step, dtype=np.float32)[:, None]
        rms = math.sqrt(4 * float(np.sum(weight(gx, gy).astype(np.float64) ** 2)) * step * step)
        if rms < 1e-9:
            return np.zeros((self.n, self.n), np.float32)

        real = np.zeros((2 * k + 1, k + 1), np.float32)
        imag = np.zeros_like(real)
        low, shell = 0, 0
        while low <= k:
            high = 2 if shell == 0 else low * 2  # Chebyshev radius [low, high)
            rng = self._rng(f"{key}:{shell}")
            draw = rng.standard_normal((2, 2 * high + 1, high + 1), dtype=np.float32)
            span = min(high - 1, k)
            ys, xs = slice(k - span, k + span + 1), slice(0, span + 1)
            ky = np.arange(-span, span + 1)[:, None]
            kx = np.arange(span + 1)[None, :]
            ring = np.maximum(np.abs(ky), kx) >= low
            sub = (slice(high - span, high + span + 1), slice(0, span + 1))
            real[ys, xs] = np.where(ring, draw[0][sub], real[ys, xs])
            imag[ys, xs] = np.where(ring, draw[1][sub], imag[ys, xs])
            low, shell = high, shell + 1
        w = weight(np.arange(k + 1, dtype=np.float32)[None, :], np.arange(-k, k + 1, dtype=np.float32)[:, None])
        spectrum = np.zeros((self.n, self.n // 2 + 1), np.complex64)
        rows = np.arange(-k, k + 1) % self.n
        spectrum[rows, : k + 1] = (real * w) + 1j * (imag * w)
        out = fft.irfft2(spectrum, s=(self.n, self.n), workers=-1) * (self.n * self.n / rms)
        # Image rows run downward while v runs upward.
        return np.ascontiguousarray(out[::-1]).astype(np.float32)

    def blur(self, values, radius):
        """Gaussian blur with a radius in meters, wrapping at the tile edges."""
        sigma = radius / self.tile  # in tile units
        fy = np.fft.fftfreq(self.n)[:, None] * self.n
        fx = np.fft.rfftfreq(self.n)[None, :] * self.n
        transfer = np.exp(-2 * (math.pi * sigma) ** 2 * (fx**2 + fy**2))
        return fft.irfft2(fft.rfft2(values, workers=-1) * transfer, s=values.shape, workers=-1).astype(np.float32)

    def periodic(self, phase, profile):
        """Evaluate a periodic profile (function on [0, 1)) at phase, limited to the harmonics the grid can show."""
        gy, gx = np.gradient(phase)
        step = float(np.percentile(np.hypot(gx, gy), 95)) or 1e-6
        harmonics = int(np.clip(0.45 / step, 1, 24))
        samples = profile(np.arange(512) / 512)
        spectrum = np.fft.rfft(samples)
        spectrum[harmonics + 1 :] = 0
        table = np.fft.irfft(spectrum, 512)
        table = np.append(table, table[0])
        return np.interp(np.mod(phase, 1.0) * 512, np.arange(513), table).astype(np.float32)


def _wood(g, p):
    count = max(1, round(g.tile / p["ring_spacing"]))
    # Rings bend slowly along the grain and drift a little across it.
    shift = p["figure"] * (0.05 * g.noise("figure", g.tile / 2, g.tile, slope=1.5, stretch=1.5, angle=0)
                           + 0.025 * g.noise("drift", g.tile / 3, g.tile, slope=1.5, stretch=2))
    shift += 0.25 / count * g.noise("wiggle", p["ring_spacing"] * 3, g.tile / 4, stretch=4)
    phase = count * (g.u + shift)
    late = g.periodic(phase, lambda t: _smooth(0.45, 0.88, t) * (1 - _smooth(0.9, 1.0, t)))
    fiber = g.noise("fiber", 0.0003, 0.004, stretch=14) * p["fiber"]
    pore_field = g.noise("pores", p["pore_size"] * 0.7, p["pore_size"] * 2.5, stretch=5)
    pores = np.clip((pore_field - (2.6 - 1.5 * p["pores"])) / 0.7, 0, 1) * (1 - 0.6 * late) * (p["pores"] > 0)
    mottle = g.noise("mottle", g.tile / 10, g.tile, stretch=2)
    c = p["ring_contrast"]
    height = 0.4 * c * late + 0.12 * fiber - 0.9 * pores
    tone = 0.22 + 0.55 * c * late + 0.07 * fiber + 0.07 * mottle + 0.45 * pores
    rough = 0.55 + 0.3 * (1 - late) * c + 0.4 * pores + 0.05 * fiber
    return height, tone, rough, None


def _weave(g, p, colors):
    period = {"plain": 2, "twill": 4, "basket": 4}[p["pattern"]]
    count = max(period, int(round(g.tile / p["thread_spacing"] / period)) * period)
    u, v = g.u * count, g.v * count
    rng = g._rng("threads")
    thick = 1 + p["irregularity"] * 0.25 * rng.standard_normal((2, count)).astype(np.float32)
    shade = p["irregularity"] * 0.12 * rng.standard_normal((2, count)).astype(np.float32)

    def over(i, j):  # +1 where the warp thread i passes over weft j
        i, j = np.mod(i, count), np.mod(j, count)
        if p["pattern"] == "plain":
            up = (i + j) % 2 == 0
        elif p["pattern"] == "twill":
            up = (i + j) % 4 < 2
        else:
            up = (i // 2 + j // 2) % 2 == 0
        return np.where(up, 1.0, -1.0).astype(np.float32)

    # When a pixel spans a good part of one thread, point samples would land on
    # threads or gaps by chance and alias. Fade the profiles towards their
    # average over a thread period instead (band-limiting the weave).
    footprint = count / g.n
    smooth = float(np.clip((footprint - 0.25) / 0.5, 0, 1))

    def thread(across, along, own, other_sign):
        index = np.floor(across).astype(np.int64) % count
        width = (1 - p["gap"]) * 0.5 * thick[own][index]
        offset = np.mod(across, 1.0) - 0.5
        profile = np.sqrt(np.clip(1 - (offset / np.maximum(width, 1e-3)) ** 2, 0, 1))
        position = along - 0.5
        j0 = np.floor(position).astype(np.int64)
        t = position - j0
        a = other_sign(index, j0)
        b = other_sign(index, j0 + 1)
        lift = a + (b - a) * (1 - np.cos(np.pi * t)) / 2
        if smooth:
            profile = (1 - smooth) * profile + smooth * (np.pi / 2) * width
            lift = (1 - smooth) * lift
        return profile * (0.55 + 0.45 * lift), profile, shade[own][index]

    warp, warp_profile, warp_shade = thread(u, v, 0, lambda i, j: over(i, j))
    weft, weft_profile, weft_shade = thread(v, u, 1, lambda j, i: -over(i, j))
    fuzz = g.noise("fuzz", g.tile / count / 6, g.tile / count, stretch=1) * p["fuzz"]
    top_warp = warp >= weft
    height = np.maximum(warp, weft) + 0.08 * fuzz - 0.5
    gap = np.clip(1 - np.maximum(warp_profile, weft_profile) * 3, 0, 1)
    tone = 0.3 + np.where(top_warp, warp_shade, weft_shade) + 0.06 * fuzz + 0.5 * gap
    rough = 0.6 + 0.2 * p["fuzz"] * np.abs(fuzz) + 0.2 * gap
    override = None
    if p["weft_color"]:
        override = (~top_warp).astype(np.float32), _linear(p["weft_color"])
    return height, tone, rough, override


def _stone(g, p):
    grain = p["grain_size"]
    mottle = g.noise("mottle", max(grain * 4, p["mottling_size"] / 20), p["mottling_size"], slope=1.2)
    fine = g.noise("fine", grain * 0.6, grain * 6)
    # Interlocking mineral grains: each class covers a share of the surface that grows with speckles.
    minerals = g.noise("minerals", grain * 0.8, grain * 2.5)
    quartz = g.noise("quartz", grain * 0.8, grain * 2.5)
    dark = _smooth(-0.15, 0.15, minerals - float(special.ndtri(1 - (0.03 + 0.3 * p["speckles"]))))
    light = _smooth(-0.15, 0.15, quartz - float(special.ndtri(1 - (0.05 + 0.35 * p["speckles"])))) * (1 - dark)
    vein_noise = g.noise("veins", p["vein_spacing"] / 2, p["vein_spacing"] * 4, slope=1.4)
    vein_noise += 0.25 * g.noise("vein-detail", grain * 4, p["vein_spacing"] / 2)
    veins = np.exp(-((vein_noise / 0.07) ** 2)) * p["veins"]
    pit_field = g.noise("pits", grain, grain * 5)
    pits = np.clip((pit_field - (3.2 - 1.2 * p["pits"])) / 0.5, 0, 1) * (p["pits"] > 0)
    height = 0.12 * mottle + 0.3 * fine + 0.1 * dark - 0.15 * light - 0.8 * pits - 0.1 * veins
    tone = 0.38 + 0.08 * mottle + 0.05 * fine + 0.55 * dark - 0.3 * light + 0.6 * veins + 0.3 * pits
    rough = 0.6 + 0.2 * fine + 0.3 * pits - 0.2 * light
    return height, tone, rough, None


def _metal(g, p):
    stretch = 1 + 40 * p["brushing"]
    brush = g.noise("brush", 0.00008, 0.002, stretch=stretch, angle=p["brush_angle"])
    mottle = g.noise("mottle", g.tile / 12, g.tile) * p["mottling"]
    height = 0.15 * brush * (0.3 + p["brushing"])
    tone = 0.25 + 0.05 * brush + 0.12 * mottle
    rough = 0.5 + 0.12 * brush * p["brushing"] + 0.15 * mottle
    return height, tone, rough, None


def _panel(g, p):
    columns = max(1, round(g.tile / p["panel_size"]))
    rows = max(1, round(g.tile / (p["panel_size"] * p["aspect"])))
    fu, fv = np.mod(g.u * columns, 1.0), np.mod(g.v * rows, 1.0)
    # Distance to the nearest joint in meters.
    du = np.minimum(fu, 1 - fu) * g.tile / columns
    dv = np.minimum(fv, 1 - fv) * g.tile / rows
    half = p["groove_width"] / 2
    groove = 1 - _smooth(half * 0.5, half * 1.3, np.minimum(du, dv))
    grain = g.noise("grain", g.tile / 60, g.tile / 4) * p["grain"]
    height = -0.7 * groove + 0.08 * grain
    tone = 0.25 + 0.45 * groove + 0.08 * grain
    rough = 0.45 + 0.35 * groove + 0.1 * grain
    glow = None
    if p["glow"] == "grooves":
        glow = groove
    elif p["glow"] == "windows":
        inside = (1 - _smooth(0.32, 0.36, np.abs(fu - 0.5)))
        inside = inside * (1 - _smooth(p["window_fraction"] / 2 - 0.02, p["window_fraction"] / 2 + 0.02,
                                       np.abs(fv - 0.5)))
        glow = inside
        height = height - 0.2 * inside
    g.glow = glow
    return height, tone, rough, None


def _scratches(g, layer):
    angles = [layer["angle"]] if layer["angle"] is not None else [15.0, 75.0, 130.0]
    lines = np.zeros((g.n, g.n), np.float32)
    for i, angle in enumerate(angles):
        stretch = max(2.0, layer["length"] / (layer["width"] * 6))
        field = g.noise(f"scratch-{i}", layer["width"] * 6, layer["length"] * 2, stretch=min(stretch, 60),
                        angle=angle)
        line = np.exp(-((field / (0.06 + 0.02 * i)) ** 2))
        keep = g.noise(f"scratch-mask-{i}", layer["length"] / 2, layer["length"] * 4)
        lines = np.maximum(lines, line * np.clip((keep - (2.0 - 1.8 * layer["amount"])) / 0.4, 0, 1))
    return lines


def generate(recipe, size, extras=None, minimum=MIN_SIZE):
    """Return the material maps as float arrays (color is sRGB) and the measured height range.

    extras, if given, receives the tone that selects the colors and the masks of the color layers.
    """
    if not minimum <= size <= MAX_SIZE:
        raise RecipeError(f"size: {size} is outside the allowed range {MIN_SIZE} to {MAX_SIZE}")
    g = Field(size, recipe["tile_size"], recipe["seed"])
    kind = recipe["structure"]
    p = recipe[kind]
    if kind == "weave":
        height, tone, rough, override = _weave(g, p, recipe["colors"])
    else:
        height, tone, rough, override = {"wood": _wood, "stone": _stone, "metal": _metal, "panel": _panel}[kind](g, p)
    metal = np.full((size, size), recipe["metallic"], np.float32)
    if recipe.get("scratches") and recipe["scratches"]["amount"] > 0:
        lines = _scratches(g, recipe["scratches"])
        height = height - 0.5 * lines
        tone = tone - 0.15 * lines
        rough = rough - 0.15 * lines
    # Cavities sit below their surroundings at the scale of about 2 mm.
    radius = min(0.002, recipe["tile_size"] / 20)
    cavity = g.blur(height, radius) - height
    spread = float(np.std(cavity)) or 1.0
    cavity /= 3 * spread
    hollow, peak = np.clip(cavity, 0, 1), np.clip(-cavity, 0, 1)
    variation = g.noise("layer-variation", recipe["tile_size"] / 30, recipe["tile_size"] / 3)

    stops = np.stack([_linear(c) for c in recipe["colors"]])
    t = np.clip(tone, 0, 1)
    if len(stops) == 1:
        color = np.broadcast_to(stops[0], (size, size, 3)) * (1.15 - 0.3 * t)[..., None]
    else:
        position = t * (len(stops) - 1)
        index = np.minimum(position.astype(int), len(stops) - 2)
        frac = (position - index)[..., None]
        color = stops[index] * (1 - frac) + stops[index + 1] * frac
    masks = {}
    if override is not None:
        mask, weft = override
        masks["weft"] = mask
        color = color * (1 - mask[..., None]) + weft * (1.15 - 0.3 * t)[..., None] * mask[..., None]
    low, high = recipe["roughness"]
    roughness = low + (high - low) * np.clip(rough, 0, 1)

    if "wear" in recipe:
        polish = np.clip(peak * 1.6 + 0.3 * variation - 0.2, 0, 1) * recipe["wear"]["amount"]
        roughness = roughness - 0.35 * polish * roughness
        color = color * (1 + 0.25 * polish[..., None])
    if "dirt" in recipe:
        dirt = np.clip(hollow * 1.5 + 0.2 * variation, 0, 1) * recipe["dirt"]["amount"]
        color = color * (1 - dirt[..., None]) + _linear(recipe["dirt"]["color"]) * 0.6 * dirt[..., None]
        masks["dirt"] = dirt
        roughness = roughness + (0.9 - roughness) * dirt * 0.6
    if "patina" in recipe:
        layer = recipe["patina"]
        crust = np.clip(hollow * 1.8 + 0.5 * variation - (1.6 - 2.0 * layer["amount"]), 0, 1)
        crust = _smooth(0.0, 1.0, crust)
        masks["patina"] = crust
        color = color * (1 - crust[..., None]) + _linear(layer["color"]) * crust[..., None]
        roughness = roughness * (1 - crust) + layer["roughness"] * crust
        metal = metal * (1 - crust)
        height = height + 0.2 * crust
    if "coating" in recipe:
        layer = recipe["coating"]
        exposure = peak * 1.2 + 0.6 * g.noise("coating-wear", recipe["tile_size"] / 40, recipe["tile_size"] / 4)
        paint = _smooth(-0.15, 0.15, (2.2 * layer["coverage"] - 1.1) - exposure)
        masks["coating"] = paint
        color = color * (1 - paint[..., None]) + _linear(layer["color"]) * paint[..., None]
        roughness = roughness * (1 - paint) + layer["roughness"] * paint
        metal = metal * (1 - paint)
        height = height + 0.15 * paint

    meters = height * recipe["relief_depth"]
    step = recipe["tile_size"] / size
    dx = (np.roll(meters, 1, 1) - np.roll(meters, -1, 1)) / (2 * step)
    dy = (np.roll(meters, -1, 0) - np.roll(meters, 1, 0)) / (2 * step)
    normal = np.stack((dx, dy, np.ones_like(dx)), axis=2)
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    occlusion = 1 - 0.45 * np.clip(cavity * 1.5, 0, 1)
    low_m, high_m = float(meters.min()), float(meters.max())
    if extras is not None:
        extras["tone"] = t
        extras["masks"] = masks
    maps = {
        "color": _srgb(color),
        "orm": np.stack((occlusion, np.clip(roughness, 0.02, 1), np.clip(metal, 0, 1)), axis=2),
        "normal": normal * 0.5 + 0.5,
        "height": (meters - low_m) / ((high_m - low_m) or 1.0),
    }
    if recipe["emission"] > 0:
        glow = getattr(g, "glow", None)
        glow = np.ones((size, size), np.float32) if glow is None else glow
        tint = (p.get("glow_color") if kind == "panel" else None) or recipe["colors"][0]
        maps["emission"] = glow[..., None] * (np.frombuffer(bytes.fromhex(tint), np.uint8) / 255.0)
    return maps, (low_m, high_m)


def _save(pixels, path, bits=8):
    pixels = np.clip(pixels, 0, 1)
    if bits == 16:
        Image.fromarray(np.uint16(np.rint(pixels * 65535))).save(path, optimize=False)
    else:
        Image.fromarray(np.uint8(np.rint(pixels * 255))).save(path, optimize=False)


def preview(maps, path, width=768):
    """2 x 2 tiles under a raking light from the upper left, to check the pattern and the tile edges."""
    tile = width // 2
    image = Image.fromarray(np.uint8(np.rint(np.clip(maps["color"], 0, 1) * 255))).resize((tile, tile), Image.BOX)
    normal = Image.fromarray(np.uint8(np.rint(maps["normal"] * 255))).resize((tile, tile), Image.BOX)
    albedo = _linear_image(np.asarray(image) / 255.0)
    n = np.asarray(normal) / 255.0 * 2 - 1
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    light = np.array([-0.55, 0.45, 0.7])
    light /= np.linalg.norm(light)
    shade = np.clip(n @ light, 0, 1) * 1.1 + 0.15
    lit = _srgb(albedo * shade[..., None])
    tiled = np.tile(lit, (2, 2, 1))
    Image.fromarray(np.uint8(np.rint(tiled * 255))).save(path)


def _linear_image(srgb):
    return np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)


def write_maps(recipe, size, folder, prefix=None, kinds=None, describe=True, occlusion=True):
    """Write <name>-color/-orm/-normal/-height (and -emission) PNGs and material.json into folder.

    occlusion=False leaves the ORM red channel at 1, as the shared library does: its renderers read only
    roughness and metallic, and the constant channel keeps the files smaller.
    """
    started = time.perf_counter()
    maps, (low, high) = generate(recipe, size)
    if not occlusion:
        maps["orm"][..., 0] = 1.0
    seconds = time.perf_counter() - started
    prefix = prefix or recipe["name"]
    files = {}
    for kind in kinds or maps:
        files[kind] = f"{prefix}-{kind}.png"
        _save(maps[kind], folder / files[kind], 16 if kind == "height" else 8)
    description = {
        "name": recipe["name"],
        "tile_size_m": recipe["tile_size"],
        "resolution": size,
        "maps": files,
        "color_space": {"color": "sRGB", "orm": "Non-Color", "normal": "Non-Color", "height": "Non-Color",
                        "emission": "sRGB"},
        "emission": recipe["emission"],
        "orm": "red: ambient occlusion, green: roughness, blue: metallic",
        "normal_convention": "opengl",
        "height_range_m": [round(low, 7), round(high, 7)],
        "seconds": round(seconds, 2),
        "recipe": recipe,
    }
    if describe:
        (folder / "material.json").write_text(json.dumps(description, indent=2) + "\n", "utf8")
    return description, maps


def templates():
    return sorted(p.stem for p in TEMPLATES.glob("*.json"))


def main():
    import shutil
    import sys
    import tempfile

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from cli_help import ArgumentParser
    from studio import new_path, run_blender

    parser = ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("list", help="list the bundled starter recipes")
    new = commands.add_parser("new", help="copy a starter recipe to edit")
    new.add_argument("template", choices=templates())
    new.add_argument("recipe", type=Path)
    check = commands.add_parser("check", help="validate a recipe and print it with defaults")
    check.add_argument("recipe", type=Path)
    build = commands.add_parser("build", help="write the maps, material.json and a Blender material")
    build.add_argument("recipe", type=Path)
    build.add_argument("output")
    build.add_argument("--size", type=int, default=2048, help=f"pixels per side, {MIN_SIZE} to {MAX_SIZE}")
    build.add_argument("--seed", type=int, help="replace the recipe's seed")
    build.add_argument("--maps-only", action="store_true", help="skip the Blender material")
    fit = commands.add_parser("fit", help="adjust a recipe to a reference photograph")
    fit.add_argument("recipe", type=Path)
    fit.add_argument("reference", type=Path, help="a photo of the flat surface, seen straight on")
    fit.add_argument("output")
    fit.add_argument("--image-width", type=float, help="meters the reference spans; fits the lengths")
    fit.add_argument("--variants", type=int, default=300, help="recipe variants to compare (default 300)")
    a = parser.parse_args()
    if a.action == "list":
        print("\n".join(templates()))
        return
    if a.action == "new":
        target = new_path(a.recipe)
        shutil.copyfile(TEMPLATES / f"{a.template}.json", target)
        print(target)
        return
    try:
        recipe = load(a.recipe)
        if a.action == "build" and a.seed is not None:
            recipe = validate({**recipe, "seed": a.seed})
        if a.action == "build" and not MIN_SIZE <= a.size <= MAX_SIZE:
            raise RecipeError(f"--size: {a.size} is outside the allowed range {MIN_SIZE} to {MAX_SIZE}")
    except RecipeError as error:
        parser.error(str(error))
    if a.action == "check":
        print(json.dumps(recipe, indent=2))
        return
    if a.action == "fit":
        import material_fit

        if a.image_width is not None and not 0.001 <= a.image_width <= 100:
            parser.error(f"--image-width: {a.image_width:g} is outside the allowed range 0.001 to 100 m")
        if not 20 <= a.variants <= 5000:
            parser.error(f"--variants: {a.variants} is outside the allowed range 20 to 5000")
        dest = new_path(a.output)
        with tempfile.TemporaryDirectory(prefix="fit-", dir=dest.parent) as tmp:
            stage = Path(tmp) / "fit"
            stage.mkdir()
            fitted, report, images = material_fit.fit(recipe, a.reference.resolve(strict=True), a.image_width,
                                                      a.variants)
            material_fit.write(fitted, report, images, stage)
            stage.rename(dest)
        b, f = report["before"]["total"], report["after"]["total"]
        print(f"{report['verdict']}: mismatch {b:.2f} -> {f:.2f} in {report['evaluations']} variants, "
              f"{report['seconds']} s -> {dest}")
        for reason in report["reasons"]:
            print("  " + reason)
        return
    dest = new_path(a.output)
    with tempfile.TemporaryDirectory(prefix="recipe-", dir=dest.parent) as tmp:
        stage = Path(tmp) / "material"
        stage.mkdir()
        description, maps = write_maps(recipe, a.size, stage)
        preview(maps, stage / "preview.png")
        if not a.maps_only:
            run_blender("material_recipe_blender.py", [stage, stage / "material.json"])
            description["blender"] = "material.blend"
            (stage / "material.json").write_text(json.dumps(description, indent=2) + "\n", "utf8")
        stage.rename(dest)
    tile = recipe["tile_size"]
    print(f"{recipe['name']}: {a.size} px, one tile = {tile:g} m, maps in {description['seconds']} s -> {dest}")
    print(f"For UVs in meters, apply with look.py apply ... --tiling {1 / tile:.4g}")


if __name__ == "__main__":
    main()
