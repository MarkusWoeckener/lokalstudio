"""Fit existing meshes to registered views or fit a separately supplied garment."""

from plan_fields import plan_fields
import argparse
import json
from pathlib import Path
import tempfile

from studio import new_path, run_blender
from filmjournal import digest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("szene", metavar="scene", type=Path)
    p.add_argument("rezept", metavar="recipe", type=Path)
    p.add_argument("ausgabe", metavar="output")
    args = p.parse_args()
    target = new_path(args.ausgabe)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp) / "passform"
        stage.mkdir()
        run_blender("passform_blender.py", [args.rezept.resolve(strict=True), stage], args.szene)
        result = json.loads((stage / "bericht.json").read_text("utf8"))
        recipe = plan_fields(json.loads(args.rezept.read_text("utf-8-sig")), 'fit')
        sources = {"szene": args.szene, "rezept": args.rezept}
        sources.update({name: args.rezept.parent / rel for name, rel in recipe.get("kameras", {}).items()})
        cloth = recipe.get("kleidung", {}).get("datei")
        if cloth:
            sources["kleidung"] = args.rezept.parent / cloth
        result["quellen_sha256"] = {name: digest(path) for name, path in sources.items()}
        (stage / "bericht.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8"
        )
        stage.rename(target)
    print("Passed" if result["bestanden"] else "Limit exceeded")
    return 0 if result["bestanden"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
