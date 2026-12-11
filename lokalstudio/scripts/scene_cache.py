"""Freeze evaluated geometry at one frame and instance it with per-shot levels of detail."""

from cli_help import ArgumentParser
import json, tempfile
from pathlib import Path
from studio import legacy_name, new_path, run_blender
from film_journal import digest


def main():
    p = ArgumentParser(description=__doc__)
    s = p.add_subparsers(dest="action", required=True)
    for name, action in (("bake", "backen"), ("apply", "einsetzen")):
        c = s.add_parser(name, aliases=[action])
        c.set_defaults(action=action)
        c.add_argument("szene", metavar="scene", type=Path)
        c.add_argument("plan", type=Path)
        c.add_argument("ausgabe", metavar="output")
        if action == "einsetzen":
            c.add_argument("--cache", required=True, type=Path)
    a = p.parse_args()
    tar = new_path(a.ausgabe)
    extra = []
    if a.action == "einsetzen":
        ca = a.cache.resolve(strict=True)
        expected = json.loads((ca / "cache.json").read_text("utf8"))["sha256"]
        if digest(legacy_name(ca / "blocks.blend", "baustein.blend")) != expected:
            raise ValueError("Cache contents have changed.")
        extra = [ca]
    with tempfile.TemporaryDirectory(dir=tar.parent) as temp:
        stage = Path(temp) / "produkt"
        stage.mkdir()
        run_blender(
            "scene_cache_blender.py", [a.action, a.plan.resolve(strict=True), stage, *extra], a.szene
        )
        if a.action == "backen":
            src = digest(a.szene)
            data = dict(quelle_sha256=src, sha256=digest(stage / "blocks.blend"))
            (stage / "cache.json").write_text(json.dumps(data), "utf8")
        stage.rename(tar)


if __name__ == "__main__":
    main()
