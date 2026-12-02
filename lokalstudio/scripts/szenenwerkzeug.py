"""Bake a Blender world sky, check motion before rendering or build mechanisms."""

import argparse
import json
from pathlib import Path
import tempfile
from studio import new_path, run_blender


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    subs = cli.add_subparsers(dest="cmd", required=True)
    sky = subs.add_parser("himmel")
    sky.add_argument("szene", type=Path)
    sky.add_argument("ausgabe")
    sky.add_argument("--breite", type=int, default=1024)
    sky.add_argument("--bild", type=int)
    move = subs.add_parser("bewegung")
    move.add_argument("szene", type=Path)
    move.add_argument("plan", type=Path)
    move.add_argument("ausgabe")
    world = subs.add_parser("mechanik")
    world.add_argument("plan", type=Path)
    world.add_argument("ausgabe")
    a = cli.parse_args()
    if a.cmd == "himmel" and (a.breite < 16 or a.breite % 2):
        cli.error("Choose an even panorama width of at least 16.")
    target = new_path(a.ausgabe)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        dest = Path(tmp) / "ergebnis"
        dest.mkdir()
        options = [a.cmd, dest]
        if a.cmd == "himmel":
            options.extend([a.breite, a.bild if a.bild is not None else "aktuell"])
        else:
            options.append(a.plan.resolve(strict=True))
        run_blender("szenenwerkzeug_blender.py", options, getattr(a, "szene", None))
        dest.rename(target)
    if a.cmd == "bewegung" and not json.loads((target / "bewegung.json").read_text("utf8"))["bestanden"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
