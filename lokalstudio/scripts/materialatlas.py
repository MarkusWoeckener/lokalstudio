"""Build a six-tile panel library and a textured Blender/glTF comparison card."""

import argparse
import json
from pathlib import Path
import tempfile
import numpy as np
from PIL import Image
from studio import new_path, run_blender

NAMES = ["gravur", "stoff", "krater", "fensterband", "leuchtfuge", "abrieb"]


def generate(args, out):
    n = 128
    pad = 16
    size = n + 2 * pad
    y, x = np.mgrid[:n, :n] / n
    rand = np.random.default_rng(args.seed)
    colors = []
    rough = []
    glow = []
    results = []
    for i, name in enumerate(NAMES):
        dust = rand.normal(0, 0.025, (n, n))
        if name == "gravur":
            height = 0.8 - 0.62 * (abs(np.sin(15 * (x + y * 0.3))) < 0.12)
        elif name == "stoff":
            height = 0.54 + 0.23 * np.sin(2 * np.pi * 16 * x) * np.cos(2 * np.pi * 16 * y)
        elif name == "krater":
            height = np.full_like(x, 0.6)
            for j in range(12):
                cx, cy = rand.random(2)
                r = rand.uniform(0.04, 0.18)
                d = np.hypot(x - cx, y - cy) / r
                height += 0.24 * np.exp(-(((d - 1) / 0.16) ** 2)) - 0.34 * np.exp(-((d / 0.81) ** 4))
        elif name == "fensterband":
            height = 0.18 + 0.78 * ((x * 6 % 1 > 0.22) & (y > 0.32) & (y < 0.68))
        elif name == "leuchtfuge":
            height = 0.16 + 0.84 * ((abs(y - 0.49) < 0.035) | (abs(x - 0.78) < 0.018))
        else:
            height = 0.55 + 0.36 * (np.sin(22 * x + 7 * y + 3 * np.sin(12 * y)) > 0.75)
        base = np.array(
            [
                [0.88, 0.65, 0.31],
                [0.76, 0.24, 0.18],
                [0.57, 0.60, 0.64],
                [0.82, 0.91, 1],
                [0.99, 0.48, 0.18],
                [0.53, 0.69, 0.56],
            ]
        )[i]
        color = np.uint8(255 * np.clip((height + dust)[:, :, None] * base, 0, 1))
        r = np.uint8(255 * np.clip(0.84 - 0.50 * height + dust, 0, 1))
        em = (
            color * (height > 0.8)[:, :, None]
            if name in ("fensterband", "leuchtfuge")
            else np.zeros_like(color)
        )
        colors.append(color)
        rough.append(np.repeat(r[:, :, None], 3, axis=2))
        glow.append(em)
    uv = []
    for name, tiles in [("farbe", colors), ("rauheit", rough), ("emission", glow)]:
        sheet = np.concatenate(
            [
                np.concatenate(
                    [np.pad(t, ((pad, pad), (pad, pad), (0, 0)), mode="edge") for t in tiles[j : j + 3]],
                    axis=1,
                )
                for j in (0, 3)
            ],
            axis=0,
        )
        Image.fromarray(sheet).save(out / (name + ".png"))
        for factor in (2, 4, 8):
            m = np.array(
                Image.fromarray(sheet).resize(
                    (3 * size // factor, 2 * size // factor), Image.Resampling.BOX
                )
            )
            worst = 0
            for i, t in enumerate(tiles):
                alone = Image.fromarray(np.pad(t, ((pad, pad), (pad, pad), (0, 0)), mode="edge")).resize(
                    (size // factor, size // factor), Image.Resampling.BOX
                )
                yy = i // 3 * size // factor
                xx = i % 3 * size // factor
                worst = max(
                    worst,
                    int(
                        np.abs(
                            np.array(alone).astype(int)
                            - m[yy : yy + size // factor, xx : xx + size // factor].astype(int)
                        ).max()
                    ),
                )
            results.append(dict(karte=name, mip_faktor=factor, max_bytefehler=worst))
    for i, k in enumerate(NAMES):
        l = (i % 3 * size + pad + 0.5) / (3 * size)
        t = (i // 3 * size + pad + 0.5) / (2 * size)
        uv.append(dict(name=k, uv=[l, 1 - t - (n - 1) / (2 * size), l + (n - 1) / (3 * size), 1 - t]))
    (out / "atlas.json").write_text(
        json.dumps(dict(felder=uv, rand_px=pad, tests=results), indent=2), "utf8"
    )
    run_blender("materialkarte_blender.py", [out])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ausgabe", metavar="output")
    p.add_argument("--seed", type=int, default=137)
    a = p.parse_args()
    target = new_path(a.ausgabe)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp) / "atlas"
        stage.mkdir()
        generate(a, stage)
        stage.rename(target)


if __name__ == "__main__":
    main()
