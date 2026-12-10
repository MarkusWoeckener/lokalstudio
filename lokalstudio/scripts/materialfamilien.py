"""Build the shared Blender material library or assign its materials to named meshes."""

from cli_help import ArgumentParser
from pathlib import Path
import tempfile
from studio import new_path, run_blender
from materialfamilien_karten import generate
from material_library import WEB, catalog


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("list", aliases=["liste"]).set_defaults(action="list")
    for action, legacy in (("maps", "karten"), ("sample", "muster"), ("assign", "zuweisen")):
        p = commands.add_parser(action, aliases=[legacy])
        p.set_defaults(action=action)
        if action == "assign":
            p.add_argument("szene", metavar="scene", type=Path)
            p.add_argument("plan", type=Path)
        p.add_argument("ausgabe", metavar="output")
    a = parser.parse_args()
    palette = catalog()
    if a.action == "list":
        print("\n".join(palette))
        return
    dest = new_path(a.ausgabe)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp) / "materials"
        stage.mkdir()
        if a.action == "maps":
            generate(palette, stage)
        else:
            flags = [a.action, stage, WEB]
            if a.action == "assign":
                flags.append(a.plan.resolve(strict=True))
            run_blender("materialfamilien_blender.py", flags, getattr(a, "szene", None))
        stage.rename(dest)


if __name__ == "__main__":
    main()
