"""Find a photo edge along a guide line with subpixel precision and compare it with registered masks."""

import argparse
import csv
import json
import math
from pathlib import Path
import tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageOps
from scipy import ndimage
from plan_fields import plan_fields, rename_fields
from studio import digest, new_path


def track(lum, guide, range_px, step, polarity):
    lengths = np.hypot(*np.diff(guide, axis=0).T)
    if len(guide) < 2 or np.any(lengths < 1e-6):
        raise ValueError("The guide needs at least two distinct consecutive points.")
    arc = np.r_[0, np.cumsum(lengths)]
    along = np.linspace(0, arc[-1], max(2, int(np.ceil(arc[-1] / step)) + 1))
    center = np.column_stack([np.interp(along, arc, guide[:, axis]) for axis in (0, 1)])
    tangent = np.gradient(center, axis=0)
    tangent /= np.maximum(1e-10, np.linalg.norm(tangent, axis=1)[:, None])
    normal = tangent[:, ::-1].copy()
    normal[:, 0] *= -1
    offsets = np.arange(-range_px, range_px + 0.1, 0.25)
    locations = center[:, None, :] + normal[:, None, :] * offsets[None, :, None]
    smooth = ndimage.gaussian_filter(lum, 0.9)
    yy, xx = np.gradient(smooth)
    coords = [locations[:, :, 1], locations[:, :, 0]]
    grad = (
        ndimage.map_coordinates(xx, coords, order=1, mode="nearest") * normal[:, 0, None]
        + ndimage.map_coordinates(yy, coords, order=1, mode="nearest") * normal[:, 1, None]
    )
    strength = abs(grad) if polarity == "beide" else grad * (1 if polarity == "hell" else -1)
    # Smooth neighbouring displacements. Prefer the guide when edges are of equal strength.
    value = strength - 0.3 * abs(offsets)
    costs = 1.5 * abs(offsets[:, None] - offsets)
    score = value[0]
    parents = []
    for row in value[1:]:
        candidates = score[:, None] - costs
        indices = candidates.argmax(axis=0)
        parents.append(indices)
        score = row + candidates[indices, np.arange(len(offsets))]
    seq = [int(score.argmax())]
    for parent in reversed(parents):
        seq.append(int(parent[seq[-1]]))
    seq = seq[::-1]
    idx = np.arange(len(seq))
    result = locations[idx, seq]
    if np.any(result < 0) or np.any(result[:, 0] >= lum.shape[1]) or np.any(result[:, 1] >= lum.shape[0]):
        raise ValueError("Edge outside the photo.")
    return result, strength[idx, seq]


def measure(mask, points, size, channel):
    with Image.open(mask) as im:
        im = ImageOps.exif_transpose(im)
        factor = im.width / size[0]
        if abs(im.height / size[1] - factor) > 1e-6:
            raise ValueError("Use the same crop and aspect ratio for the mask.")
        has_alpha = "A" in im.getbands() or "transparency" in im.info
        if channel == "alpha":
            if not has_alpha:
                raise ValueError(f"Missing alpha channel: {mask}")
            plane = im.convert("RGBA").getchannel("A")
        elif channel in (None, "hell", "dunkel"):
            if has_alpha and channel is None and im.convert("RGBA").getchannel("A").getextrema()[0] < 255:
                raise ValueError(f"Transparent mask: set kanal to alpha, hell or dunkel: {mask}")
            plane = im.convert("L")
        else:
            raise ValueError("Select a mask channel: alpha, hell or dunkel.")
        inside = np.asarray(plane) >= 128
        if channel == "dunkel":
            inside = ~inside
    if not inside.any() or inside.all():
        raise ValueError("The mask contains no object boundary.")
    # Distances to the half-pixel contour, positive outside the projected mesh.
    field = np.where(
        inside, 0.5 - ndimage.distance_transform_edt(inside), ndimage.distance_transform_edt(~inside) - 0.5
    )
    return (
        ndimage.map_coordinates(
            field,
            [(points[:, 1] + 0.5) * factor - 0.5, (points[:, 0] + 0.5) * factor - 0.5],
            order=1,
            mode="nearest",
        )
        / factor
    )


def main(*, english=False):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("foto", metavar="photo", type=Path)
    cli.add_argument("plan", type=Path)
    cli.add_argument("ziel", metavar="destination")
    a = cli.parse_args()
    plan = plan_fields(json.loads(a.plan.read_text("utf-8-sig")), 'contour')
    plan = rename_fields(plan, {
        "points_px": "punkte_px", "masks": "masken", "search_radius_px": "suchradius_px",
        "spacing_px": "abstand_px", "direction": "richtung", "photo_sha256": "foto_sha256",
    })
    if "richtung" in plan:
        direction = plan["richtung"]
        plan["richtung"] = {"both":"beide", "light":"hell", "dark":"dunkel"}.get(direction, direction)
    target = new_path(a.ziel)
    foto_hash = digest(a.foto)
    if "foto_sha256" in plan and foto_hash != plan["foto_sha256"]:
        raise ValueError("Photo checksum does not match the plan.")
    with Image.open(a.foto) as source:
        im = ImageOps.exif_transpose(source).convert("RGB")
    guide = np.array(plan["punkte_px"], dtype=float)
    radius = plan.get("suchradius_px", 4)
    step = plan.get("abstand_px", 1)
    if (
        guide.ndim != 2
        or guide.shape[1] != 2
        or not np.isfinite(guide).all()
        or np.any(guide < 0)
        or np.any(guide[:, 0] >= im.width)
        or np.any(guide[:, 1] >= im.height)
    ):
        raise ValueError("Invalid guide line in photo pixel coordinates.")
    if (
        not 0 < radius <= 32
        or not math.isfinite(step) or step <= 0
        or plan.get("richtung", "beide") not in ("beide", "hell", "dunkel")
    ):
        raise ValueError("Invalid search radius, edge direction or sample spacing.")
    pts, strength = track(
        np.asarray(im.convert("L"), float), guide, radius, step, plan.get("richtung", "beide")
    )
    cutoff = plan.get("min_gradient", 3)
    if not math.isfinite(cutoff) or cutoff <= 0:
        raise ValueError("min_gradient must be positive and finite.")
    ok = strength >= cutoff
    samples = {"x_foto_px": pts[:, 0], "y_foto_px": pts[:, 1], "gradient": strength, "gueltig": ok}
    report = {}
    sources = {}
    criteria = plan.get("abnahme", {})
    for name, spec in plan.get("masken", {}).items():
        if name in samples:
            raise ValueError("Mask name conflicts with a measurement column.")
        if isinstance(spec, str):
            spec = {"datei": spec}
        spec = rename_fields(spec, {"file": "datei", "channel": "kanal"})
        if "kanal" in spec:
            spec["kanal"] = {"light":"hell", "dark":"dunkel"}.get(spec["kanal"], spec["kanal"])
        path = a.plan.parent / spec["datei"]
        sha = digest(path)
        if "sha256" in spec and spec["sha256"] != sha:
            raise ValueError(f"Mask file changed: {name}")
        sources[name] = dict(datei=str(path.resolve()), sha256=sha, kanal=spec.get("kanal"))
        d = measure(path, pts, im.size, spec.get("kanal"))
        samples[name] = d
        report[name] = (
            dict(
                median_px=float(np.median(abs(d[ok]))),
                p95_px=float(np.percentile(abs(d[ok]), 95)),
                max_px=float(max(abs(d[ok]))),
                median_signiert_px=float(np.median(d[ok])),
            )
            if ok.any()
            else None
        )
    coverage = float(ok.mean())
    findings = []
    if not ok.any():
        findings.append("No measurable photo edge.")
    if "abnahme" in plan:
        if not isinstance(criteria, dict) or set(criteria) - {"min_anteil", "masken"} or not criteria:
            raise ValueError("For acceptance, specify min_anteil or named mask limits, or both.")
        min_coverage = criteria.get("min_anteil", 1)
        if not 0 < min_coverage <= 1:
            raise ValueError("min_anteil must be greater than 0 and at most 1.")
        if coverage < min_coverage:
            findings.append(f"Insufficient contour coverage: {coverage:.1%}, required {min_coverage:.1%}.")
        for name, limits in criteria.get("masken", {}).items():
            if name not in report or not limits or set(limits) - {"median_px", "p95_px", "max_px"}:
                raise ValueError("Unknown acceptance mask or distance limit.")
            for metric, limit in limits.items():
                if not math.isfinite(limit) or limit < 0:
                    raise ValueError("Distance limits must be finite and nonnegative.")
                if report[name] is not None and report[name][metric] > limit:
                    findings.append(f"{name}: {metric} = {report[name][metric]:.2f} > {limit:.2f}")
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        dest = Path(tmp) / "kante"
        dest.mkdir()
        draw = ImageDraw.Draw(im)
        draw.line([tuple(p) for p in guide], fill="cyan", width=1)
        for (x, y), keep in zip(pts, ok):
            draw.point((round(x), round(y)), fill="orange" if keep else "red")
        im.save(dest / "kontrolle.png")
        with (dest / "punkte.csv").open("w", newline="", encoding="utf8") as f:
            wr = csv.writer(f)
            wr.writerow(samples)
            wr.writerows(zip(*samples.values()))
        (dest / "findings.json").write_text(
            json.dumps(dict(gueltig=int(ok.sum()), schwach=int((~ok).sum()), anteil=coverage,
                            maske_quellen=sources, foto_sha256=foto_hash, plan_sha256=digest(a.plan),
                            bildgroesse_px=im.size, masken=report, abnahme=criteria or None, befunde=findings,
                            bestanden=not findings if criteria else None), indent=2, ensure_ascii=False),
            "utf8",
        )
        if english:
            summary = {name: rename_fields(row, {"median_signiert_px": "signed_median_px"}) if row else None
                       for name, row in report.items()}
            (dest / "measurements.json").write_text(json.dumps({
                "valid_points": int(ok.sum()), "total_points": len(ok), "masks": summary,
                "findings": findings,
            }, indent=2), "utf8")
        dest.rename(target)
    print(f"{int(ok.sum())}/{len(ok)} valid contour points." + (" " + " ".join(findings) if findings else ""))
    return 2 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
