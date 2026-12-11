"""Generate tileable, renderer-independent base color, ORM, normal and emissive textures."""

import hashlib
from pathlib import Path
import shutil

import numpy as np
from PIL import Image


def generate(palette, directory):
    n = 128
    y, x = np.mgrid[:n, :n] / n * (2 * np.pi)
    for name, spec in palette.items():
        if spec.get("blender_asset"):
            # These portable maps are sampled from the native material.
            shipped = Path(__file__).resolve().parents[1] / "web" / "material-maps"
            for kind in ("color", "orm", "normal"):
                filename = f"{name}-{kind}.png"
                shutil.copyfile(shipped / filename, directory / filename)
            continue
        # Seed with the first published identifier so regenerated maps match the shipped ones.
        seed_name = (spec.get("aliases") or [name])[0]
        seed = int(hashlib.sha256(seed_name.encode()).hexdigest()[:8], 16)
        random = np.random.default_rng(seed)
        phases = random.uniform(0, 2 * np.pi, 5)
        grain = (
            np.sin(2 * x + 3 * y + phases[0])
            + 0.52 * np.cos(7 * x - 5 * y + phases[1])
            + 0.28 * np.sin(13 * x + 19 * y + phases[2])
            + 0.2 * np.cos(39 * x - 23 * y + phases[3])
        ) / 2
        rough = spec["roughness"] + 0.08 * grain
        height = 0.05 * grain
        tone = 1 + 0.05 * grain
        glow = np.zeros_like(x)
        kind = spec["pattern"]
        if kind == "wood":
            ring = np.sin(15 * x + 1.8 * np.sin(2 * y) + 1.3 * grain)
            pores = np.maximum(0, np.cos(59 * x + np.sin(y)) - 0.76)
            height = 0.32 * ring - 1.6 * pores
            tone += 0.19 * ring - 0.75 * pores
        elif kind in ("metal", "lacquer"):
            scratch = np.maximum(0, np.cos(17 * x + np.sin(2 * y) + phases[0]) - 0.94) * 12
            wear = np.clip((grain - 0.4) * 2, 0, 1)
            height = -0.22 * scratch
            tone += 0.21 * wear - 0.18 * scratch
            rough += 0.23 * wear + 0.10 * scratch
        elif kind == "fabric":
            warp, weft = np.cos(28 * x), np.cos(28 * y)
            height = 0.3 * (warp + weft) + 0.32 * np.cos(14 * x) * np.cos(14 * y)
            tone += 0.25 * height
        elif kind in ("stone", "crater"):
            height = 0.8 * grain
            if kind == "crater":
                for _ in range(12):
                    px, py = random.uniform(0, 2 * np.pi, 2)
                    radius = random.uniform(0.22, 0.75)
                    dx = (x - px + np.pi) % (2 * np.pi) - np.pi
                    dy = (y - py + np.pi) % (2 * np.pi) - np.pi
                    dist = np.hypot(dx, dy) / radius
                    height += 0.62 * np.exp(-(((dist - 1) / 0.16) ** 2)) - 0.5 * np.exp(-(dist**4))
            tone += 0.31 * height
        elif kind == "leaf":
            veins = np.maximum(0, np.cos(6 * y + 3 * np.abs(np.sin(x))) - 0.85) * 5
            height += 0.32 * veins
            tone += 0.27 * veins
        elif kind == "glaze":
            specks = np.maximum(0, np.cos(39 * x + phases[2]) * np.cos(37 * y) - 0.76)
            tone -= 0.85 * specks
            rough -= 0.04 * grain
        elif kind in ("seam", "window", "engraving"):
            lane = np.minimum(np.abs(np.sin(3 * x)), np.abs(np.sin(2 * y)))
            if kind == "window":
                glow = ((np.cos(5 * x) > 0.05) & (np.abs(np.sin(y)) < 0.51)).astype(float)
            elif kind == "seam":
                glow = np.exp(-((lane / 0.13) ** 2))
            height = -0.7 * np.exp(-((lane / 0.16) ** 2))
            tone += 0.55 * height
        elif kind == "smooth":
            height *= 0
            rough = np.full_like(x, spec["roughness"])
        rgb = np.frombuffer(bytes.fromhex(spec["color"]), dtype=np.uint8) / 255.0
        albedo = np.clip(rgb[None, None, :] * tone[..., None], 0, 1)
        normal = np.stack(
            (
                np.roll(height, 1, 1) - np.roll(height, -1, 1),
                np.roll(height, -1, 0) - np.roll(height, 1, 0),
                np.full_like(x, 2),
            ),
            axis=2,
        )
        normal /= np.linalg.norm(normal, axis=2, keepdims=True)
        orm = np.stack((np.ones_like(x), np.clip(rough, 0, 1), np.full_like(x, spec["metallic"])), axis=2)
        maps = {"color": albedo, "orm": orm, "normal": normal * 0.5 + 0.5}
        if spec.get("emission"):
            maps["emission"] = glow[..., None] * rgb
        for suffix, pixels in maps.items():
            Image.fromarray(np.uint8(np.rint(np.clip(pixels, 0, 1) * 255))).save(
                directory / f"{name}-{suffix}.png"
            )
