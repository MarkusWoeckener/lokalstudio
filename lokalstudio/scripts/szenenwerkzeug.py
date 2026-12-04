"""Bake a Blender world sky, check motion before rendering or build mechanisms."""

from cli_help import ArgumentParser
import json
from pathlib import Path
import tempfile
from studio import new_path, run_blender


def main():
    cli = ArgumentParser(description=__doc__)
    subs = cli.add_subparsers(dest="cmd", required=True)
    sky = subs.add_parser("sky", aliases=["himmel"])
    sky.set_defaults(cmd="himmel")
    sky.add_argument("szene", metavar="scene", type=Path)
    sky.add_argument("ausgabe", metavar="output")
    sky.add_argument("--width", "--breite", dest="breite", type=int, default=1024)
    sky.add_argument("--frame", "--bild", dest="bild", type=int)
    move = subs.add_parser("motion", aliases=["bewegung"])
    move.set_defaults(cmd="bewegung")
    move.add_argument("szene", metavar="scene", type=Path)
    move.add_argument("plan", type=Path)
    move.add_argument("ausgabe", metavar="output")
    world = subs.add_parser("mechanism", aliases=["mechanik"])
    world.set_defaults(cmd="mechanik")
    world.add_argument("plan", type=Path)
    world.add_argument("ausgabe", metavar="output")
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
