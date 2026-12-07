"""Check measurement points and limits in engine captures."""

from plan_fields import plan_fields
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from PIL import Image

from studio import ffmpeg, new_path


def load_frames(plan, base, staging):
    frames = {}
    videos = defaultdict(list)
    hashes = {}
    sources = {}
    for name, item in plan["bilder"].items():
        path = (base / item["datei"]).resolve(strict=True)
        if path not in hashes:
            with path.open("rb") as stream:
                hashes[path] = hashlib.file_digest(stream, "sha256").hexdigest()
        if "sha256" in item and item["sha256"].lower() != hashes[path]:
            raise ValueError("Source revision differs from the recipe: " + str(path))
        sources[name] = {**item, "sha256": hashes[path]}
        if "frame" in item:
            idx = item["frame"]
            if type(idx) is not int or idx < 0:
                raise ValueError("Frame must be a zero-based, nonnegative integer.")
            videos[path].append((name, idx))
        else:
            with Image.open(path) as im:
                frames[name] = np.asarray(im.convert("RGB"))
    for i, (path, entries) in enumerate(videos.items()):
        folder = staging / str(i)
        folder.mkdir()
        indices = sorted({idx for _, idx in entries})
        expr = "+".join(f"eq(n\\,{idx})" for idx in indices)
        subprocess.run(
            [
                ffmpeg(),
                "-nostdin",
                "-v",
                "error",
                "-xerror",
                "-protocol_whitelist",
                "file,pipe",
                "-i",
                str(path),
                "-map",
                "0:v:0",
                "-an",
                "-vf",
                "select=" + expr,
                "-fps_mode",
                "passthrough",
                "-frames:v",
                str(len(indices)),
                str(folder / "%08d.png"),
            ],
            check=True,
        )
        images = sorted(folder.glob("*.png"))
        if len(images) != len(indices):
            raise ValueError("Selected frame missing from " + path.name)
        decoded = {}
        for idx, file in zip(indices, images):
            with Image.open(file) as im:
                decoded[idx] = np.asarray(im.convert("RGB"))
        frames.update({name: decoded[idx] for name, idx in entries})
    return frames, sources


def crop(image, rule):
    h, w = image.shape[:2]
    if "punkt_xy" in rule:
        x, y = rule["punkt_xy"]
        radius = rule.get("radius_px", 0)
        if type(radius) is not int or radius < 0:
            raise ValueError("Invalid point radius.")
        rect = [x - radius, y - radius, x + radius + 1, y + radius + 1]
    else:
        rect = rule.get("box_xyxy", [0, 0, w, h])
    x, y, right, bottom = rect
    if not all(type(v) is int for v in rect) or not (0 <= x < right <= w and 0 <= y < bottom <= h):
        raise ValueError("Measurement region outside the image: " + str(rect))
    return image[y:bottom, x:right].astype(np.float32)


def color_mask(image, rule):
    lower, upper = [np.asarray(rule[k], dtype=float) for k in ("rgb_min", "rgb_max")]
    if (
        lower.shape != (3,)
        or upper.shape != (3,)
        or not np.all((0 <= lower) & (lower <= upper) & (upper <= 255))
    ):
        raise ValueError("Invalid RGB limits.")
    return np.all((image >= lower) & (image <= upper), axis=2)


def measure(frames, rule):
    kind = rule["messung"]
    image = frames[rule["bild"]]
    a = crop(image, rule)
    if kind == "helligkeit":
        return float(np.mean(a @ [0.2126, 0.7152, 0.0722]))
    if kind == "farbanteil":
        return float(color_mask(a, rule).mean())
    other = frames[rule["vergleich"]]
    if image.shape != other.shape:
        raise ValueError("Comparison images must have identical dimensions.")
    b = crop(other, rule)
    if kind == "rgb_mae":
        return float(np.abs(a - b).mean())
    if kind == "aenderungsanteil":
        threshold = float(rule["kanalschwelle"])
        if not 0 <= threshold <= 255:
            raise ValueError("Channel threshold outside 0–255.")
        return float((np.max(np.abs(b - a), axis=2) > threshold).mean())
    if kind not in ("bewegung_x", "bewegung_y"):
        raise ValueError("Unknown measurement: " + str(kind))
    centers = []
    for data in (a, b):
        y, x = np.nonzero(color_mask(data, rule))
        minimum = rule.get("min_pixel", 1)
        if type(minimum) is not int or minimum < 1:
            raise ValueError("min_pixel must be positive.")
        if len(x) < minimum:
            return None
        centers.append(float(np.median(x if kind == "bewegung_x" else y)))
    return centers[1] - centers[0]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("rezept", metavar="recipe", type=Path)
    p.add_argument("bericht", metavar="report")
    args = p.parse_args()
    out = new_path(args.bericht)
    recipe = plan_fields(json.loads(args.rezept.read_text("utf-8-sig")), 'capture')
    if not recipe["regeln"]:
        p.error("Provide at least one rule.")
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        frames, sources = load_frames(recipe, args.rezept.resolve().parent, Path(tmp))
    results = []
    for rule in recipe["regeln"]:
        low, high = rule["bereich"]
        if not np.isfinite([low, high]).all() or low > high:
            p.error("Invalid acceptance range.")
        value = measure(frames, rule)
        results.append(
            {
                "name": rule["name"],
                "messung": rule["messung"],
                "wert": value,
                "soll": [low, high],
                "bestanden": bool(value is not None and low <= value <= high),
            }
        )
    passed = all(r["bestanden"] for r in results)
    report = {"bestanden": passed, "regeln": results, "bilder": sources}
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    for r in results:
        print(f"{r['name']}: {r['wert']} | {r['soll']} | {'OK' if r['bestanden'] else 'FAIL'}")
    return 0 if passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
