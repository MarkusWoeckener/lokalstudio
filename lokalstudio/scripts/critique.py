"""Vergleicht gleich gerahmte Renderbilder regional. Benötigt nur Pillow."""

import argparse
import hashlib
import io
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageOps, ImageStat


def nonnegative(value):
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise argparse.ArgumentTypeError("Endliche, nichtnegative Zahl erwartet.")
    return number


def load_image(path, expected):
    source = path.read_bytes()
    checksum = hashlib.sha256(source).hexdigest()
    if expected is not None and expected.lower() != checksum:
        raise ValueError(f"Die angegebene SHA-256-Prüfsumme passt nicht zu {path}.")
    with Image.open(io.BytesIO(source)) as image:
        if image.mode not in ("RGB", "RGBA", "L", "LA"):
            raise ValueError(f"{path}: 8-Bit-RGB- oder Graustufenbild erwartet.")
        if image.info.get("transparency") is not None or (
            "A" in image.getbands() and image.getchannel("A").getextrema()[0] < 255
        ):
            raise ValueError(f"{path}: Transparenz zuerst auf denselben Hintergrund legen.")
        return ImageOps.exif_transpose(image).convert("RGB"), checksum


def regions(specs, width, height):
    if not specs:
        rows = ("oben", "mittig", "unten")
        columns = ("links", "zentral", "rechts")
        if width < 6 or height < 6:
            raise ValueError("Das 3×3-Raster erfordert mindestens 6×6 Pixel.")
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
            raise ValueError(f"Ungültige Region {spec!r}. Erwartet NAME:X,Y,BREITE,HOEHE.") from None
        name = name.strip()
        if not name or name in result:
            raise ValueError(f"Eindeutigen, nichtleeren Regionsnamen angeben: {spec!r}")
        if x < 0 or y < 0 or w < 2 or h < 2 or x+w > width or y+h > height:
            raise ValueError(f"Region {spec!r} muss mindestens 2×2 Pixel umfassen und im Bild liegen.")
        result[name] = (x, y, x+w, y+h)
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

    delta("brightness", args.brightness, "Gestaltung", "Mittlere Bildhelligkeit", True)
    delta("contrast", args.contrast, "Gestaltung", "Helligkeitskontrast", True)
    edge_limit = max(args.edge_floor, before["edges"]*args.edge_percent/100)
    delta("edges", edge_limit, "Realismus und Detail", "Lokale Kantenstärke", True)
    delta("dark_pct", args.clipping, "Technik", "Zunahme sehr dunkler Bildpunkte (Prozentpunkte)")
    delta("light_pct", args.clipping, "Technik", "Zunahme sehr heller Bildpunkte (Prozentpunkte)")
    if rgb_error > args.difference:
        findings.append({
            "role": "Technik", "measure": "rgb_mae", "title": "Mittlere absolute RGB-Differenz",
            "reference": 0, "candidate": rgb_error, "change": rgb_error, "threshold": args.difference,
        })
    return {"region": name, "box_xyxy": box, "reference": before, "candidate": after,
            "rgb_mae": rgb_error, "findings": findings}


def as_text(report):
    regions_with_findings = [item for item in report["regions"] if item["findings"]]
    lines = [
        f"Bildkritik – {report['finding_count']} Messabweichungen in {len(regions_with_findings)} "
        f"von {len(report['regions'])} geprüften Regionen.",
        f"Referenz: {report['reference']}", f"Kandidat: {report['candidate']}",
        f"Bildgröße: {report['size'][0]} × {report['size'][1]} Pixel.",
    ]
    for region in regions_with_findings:
        x, y, right, bottom = region["box_xyxy"]
        lines.append(f"\n{region['region']} (links {x}, oben {y}, {right-x} × {bottom-y} Pixel)")
        for finding in region["findings"]:
            lines.append(f"- {finding['role']} – {finding['title']}: {finding['reference']:.2f} → "
                         f"{finding['candidate']:.2f}, Änderung {finding['change']:+.2f}, "
                         f"Toleranz {finding['threshold']:.2f}.")
    if not regions_with_findings:
        lines.append("Alle Messwerte der geprüften Regionen liegen innerhalb der Vergleichstoleranzen.")
    lines += ["", "Einordnung: Die Zahlen beschreiben Unterschiede zur Referenz. Kantenstärke reagiert "
              "auch auf Rauschen, Textur und Bewegung. Bildgestaltung, Materialplausibilität und historische "
              "Richtigkeit benötigen eine Beurteilung am vorgesehenen Motiv."]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path, help="Referenzbild")
    parser.add_argument("candidate", type=Path, help="Kandidatenbild")
    parser.add_argument("--region", action="append", default=[], metavar="NAME:X,Y,BREITE,HOEHE")
    parser.add_argument("--report", type=Path, help="Textbericht als UTF-8 speichern")
    parser.add_argument("--json", type=Path, help="Alle Messwerte und Schwellen als JSON speichern")
    parser.add_argument("--referenz-sha256", help="Erwartete Prüfsumme der Referenz")
    parser.add_argument("--kandidat-sha256", help="Erwartete Prüfsumme des Kandidaten")
    for name, default, help_text in (
        ("brightness", 12, "Mittlere Helligkeit, Stufen"),
        ("contrast", 8, "Helligkeitsstreuung, Stufen"),
        ("edge-percent", 35, "Kantenstärke, Prozent der Referenz"),
        ("edge-floor", 0.8, "Mindesttoleranz der Kantenstärke, Stufen"),
        ("difference", 12, "Mittlere absolute RGB-Differenz, Stufen"),
        ("clipping", 3, "Zunahme sehr heller/dunkler Bildpunkte, Prozentpunkte"),
    ):
        parser.add_argument("--"+name, default=default, type=nonnegative, help=f"{help_text} (Standard {default})")
    args = parser.parse_args()
    try:
        targets = [path.resolve() for path in (args.report, args.json) if path]
        if len(set(targets)) != len(targets) or set(targets) & {args.reference.resolve(), args.candidate.resolve()}:
            raise ValueError("Berichtsdateien brauchen eigene Pfade, getrennt von den Eingabebildern.")
        reference, reference_sha = load_image(args.reference, args.referenz_sha256)
        candidate, candidate_sha = load_image(args.candidate, args.kandidat_sha256)
        if reference.size != candidate.size:
            raise ValueError(f"Abmessungen unterscheiden sich: {reference.size} und {candidate.size}.")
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
        parser.exit(2, f"Bildkritik: {error}\n")
    return int(count > 0)


if __name__ == "__main__":
    # Textberichte funktionieren auch bei Umleitung in älteren Windows-Konsolen.
    sys.stdout.reconfigure(errors="replace")
    raise SystemExit(main())
