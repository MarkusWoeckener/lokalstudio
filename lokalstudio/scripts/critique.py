"""Compare regions in identically framed renders. Requires Pillow."""
from cli_help import ArgumentParser
import argparse

import hashlib
import io
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageOps, ImageStat
from image_region import pixel_extent


def nonnegative(value):
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise argparse.ArgumentTypeError("Specify a finite, nonnegative number.")
    return number


def load_image(path, expected):
    source = path.read_bytes()
    checksum = hashlib.sha256(source).hexdigest()
    if expected is not None and expected.lower() != checksum:
        raise ValueError(f"The supplied SHA-256 checksum does not match {path}.")
    with Image.open(io.BytesIO(source)) as image:
        if image.mode not in ("RGB", "RGBA", "L", "LA"):
            raise ValueError(f"{path}: Expected an 8-bit RGB or grayscale image.")
        if image.info.get("transparency") is not None or (
            "A" in image.getbands() and image.getchannel("A").getextrema()[0] < 255
        ):
            raise ValueError(f"{path}: Composite transparency onto the same background first.")
        return ImageOps.exif_transpose(image).convert("RGB"), checksum


def regions(specs, width, height):
    if not specs:
        rows = ("top", "middle", "bottom")
        columns = ("left", "center", "right")
        if width < 6 or height < 6:
            raise ValueError("The 3×3 grid requires at least 6×6 pixels.")
        return [
            (f"{row} {column}", (x*width//3, y*height//3, (x+1)*width//3, (y+1)*height//3))
            for y, row in enumerate(rows) for x, column in enumerate(columns)
        ]

    result = {}
    for spec in specs:
        try:
            name, coordinates = spec.rsplit(":", 1)
            x, y, w, h = map(int, coordinates.split(","))
        except ValueError:
            raise ValueError(f"Invalid region {spec!r}. Expected NAME:X,Y,WIDTH,HEIGHT.") from None
        name = name.strip()
        if not name or name in result:
            raise ValueError(f"Provide a unique, nonempty region name: {spec!r}")
        result[name] = pixel_extent((width, height), (x, y, w, h), minimum=2)
    return list(result.items())


def measures(rgb):
    gray = rgb.convert("L")
    stats = ImageStat.Stat(gray)
    width, height = gray.size
    horizontal = ImageChops.difference(gray.crop((1, 0, width, height)), gray.crop((0, 0, width-1, height)))
    vertical = ImageChops.difference(gray.crop((0, 1, width, height)), gray.crop((0, 0, width, height-1)))
    neighbors = (width-1)*height + (height-1)*width
    edges = (ImageStat.Stat(horizontal).sum[0] + ImageStat.Stat(vertical).sum[0]) / neighbors
    histogram = gray.histogram()
    return {
        "brightness": stats.mean[0],
        "contrast": stats.stddev[0],
        "edges": edges,
        "dark_pct": 100*sum(histogram[:5])/(width*height),
        "light_pct": 100*sum(histogram[251:])/(width*height),
    }


def compare_region(name, box, reference, candidate, args):
    left, right = reference.crop(box), candidate.crop(box)
    before, after = measures(left), measures(right)
    rgb_error = sum(ImageStat.Stat(ImageChops.difference(left, right)).mean) / 3
    findings = []

    def delta(key, limit, role, title, absolute=False):
        change = after[key] - before[key]
        if (abs(change) if absolute else change) > limit:
            findings.append({
                "role": role, "measure": key, "title": title, "reference": before[key],
                "candidate": after[key], "change": change, "threshold": limit,
            })

    delta("brightness", args.brightness, "Composition", "Mean brightness", True)
    delta("contrast", args.contrast, "Composition", "Brightness contrast", True)
    edge_limit = max(args.edge_floor, before["edges"]*args.edge_percent/100)
    delta("edges", edge_limit, "Realism and detail", "Local edge strength", True)
    delta("dark_pct", args.clipping, "Technical", "Increase in very dark pixels (percentage points)")
    delta("light_pct", args.clipping, "Technical", "Increase in very bright pixels (percentage points)")
    if rgb_error > args.difference:
        findings.append({
            "role": "Technical", "measure": "rgb_mae", "title": "Mean absolute RGB difference",
            "reference": 0, "candidate": rgb_error, "change": rgb_error, "threshold": args.difference,
        })
    return {"region": name, "box_xyxy": box, "reference": before, "candidate": after,
            "rgb_mae": rgb_error, "findings": findings}


def as_text(report):
    regions_with_findings = [item for item in report["regions"] if item["findings"]]
    lines = [
        f"Image review – {report['finding_count']} measurements outside tolerance in {len(regions_with_findings)} "
        f"of {len(report['regions'])} regions checked.",
        f"Reference: {report['reference']}", f"Candidate: {report['candidate']}",
        f"Image size: {report['size'][0]} × {report['size'][1]} pixels.",
    ]
    for region in regions_with_findings:
        x, y, right, bottom = region["box_xyxy"]
        lines.append(f"\n{region['region']} (left {x}, top {y}, {right-x} × {bottom-y} pixels)")
        for finding in region["findings"]:
            lines.append(f"- {finding['role']} – {finding['title']}: {finding['reference']:.2f} → "
                         f"{finding['candidate']:.2f}, change {finding['change']:+.2f}, "
                         f"tolerance {finding['threshold']:.2f}.")
    if not regions_with_findings:
        lines.append("All measurements in the selected regions are within tolerance.")
    lines += ["", "The measurements describe differences from the reference. Noise, texture and movement "
              "also affect edge strength. Assess composition, material plausibility and historical "
              "accuracy against the intended subject."]
    return "\n".join(lines) + "\n"


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path, help="Reference image")
    parser.add_argument("candidate", type=Path, help="Candidate image")
    parser.add_argument("--region", action="append", default=[], metavar="NAME:X,Y,WIDTH,HEIGHT",
                        help="Pixel origin and size from the top left. Right and bottom edges are exclusive.")
    parser.add_argument("--report", type=Path, help="Save the text report as UTF-8")
    parser.add_argument("--json", type=Path, help="Save all measurements and thresholds as JSON")
    parser.add_argument("--reference-sha256", "--referenz-sha256", dest="referenz_sha256", help="Expected checksum of the reference")
    parser.add_argument("--candidate-sha256", "--kandidat-sha256", dest="kandidat_sha256", help="Expected checksum of the candidate")
    for name, default, help_text in (
        ("brightness", 12, "Mean brightness in levels"),
        ("contrast", 8, "Brightness standard deviation in levels"),
        ("edge-percent", 35, "Edge strength as a percentage of the reference"),
        ("edge-floor", 0.8, "Minimum edge-strength tolerance in levels"),
        ("difference", 12, "Mean absolute RGB difference in levels"),
        ("clipping", 3, "Increase in very bright or dark pixels in percentage points"),
    ):
        parser.add_argument("--"+name, default=default, type=nonnegative, help=f"{help_text} (default: {default})")
    args = parser.parse_args()
    try:
        targets = [path.resolve() for path in (args.report, args.json) if path]
        if len(set(targets)) != len(targets) or set(targets) & {args.reference.resolve(), args.candidate.resolve()}:
            raise ValueError("Choose distinct report paths separate from the input images.")
        reference, reference_sha = load_image(args.reference, args.referenz_sha256)
        candidate, candidate_sha = load_image(args.candidate, args.kandidat_sha256)
        if reference.size != candidate.size:
            raise ValueError(f"Image dimensions differ: {reference.size} and {candidate.size}.")
        checked = [compare_region(name, box, reference, candidate, args)
                   for name, box in regions(args.region, *reference.size)]
        count = sum(len(item["findings"]) for item in checked)
        limits = {key: getattr(args, key) for key in
                  ("brightness", "contrast", "edge_percent", "edge_floor", "difference", "clipping")}
        report = {"reference": str(args.reference), "candidate": str(args.candidate), "size": reference.size,
                  "reference_sha256": reference_sha, "candidate_sha256": candidate_sha,
                  "thresholds": limits, "regions": checked, "finding_count": count}
        output = as_text(report)
        if args.report:
            args.report.write_text(output, encoding="utf-8")
        if args.json:
            args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(output, end="")
    except (ValueError, OSError) as error:
        parser.exit(2, f"Image review: {error}\n")
    return int(count > 0)


if __name__ == "__main__":
    # Textberichte funktionieren auch bei Umleitung in älteren Windows-Konsolen.
    sys.stdout.reconfigure(errors="replace")
    raise SystemExit(main())
