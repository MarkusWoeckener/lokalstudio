"""Freeze evaluated geometry at one frame and instance it with per-shot levels of detail."""

import argparse, json, tempfile
from pathlib import Path
from studio import new_path, run_blender
from filmjournal import digest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    s = p.add_subparsers(dest="action", required=True)
    for action in ["backen", "einsetzen"]:
        c = s.add_parser(action)
        c.add_argument("szene", type=Path)
        c.add_argument("plan", type=Path)
        c.add_argument("ausgabe")
        if action == "einsetzen":
            c.add_argument("--cache", required=True, type=Path)
    a = p.parse_args()
    tar = new_path(a.ausgabe)
    extra = []
    if a.action == "einsetzen":
        ca = a.cache.resolve(strict=True)
        expected = json.loads((ca / "cache.json").read_text("utf8"))["sha256"]
        if digest(ca / "baustein.blend") != expected:
            raise ValueError("Cache contents have changed.")
        extra = [ca]
    with tempfile.TemporaryDirectory(dir=tar.parent) as temp:
        stage = Path(temp) / "produkt"
        stage.mkdir()
        run_blender(
            "szenencache_blender.py", [a.action, a.plan.resolve(strict=True), stage, *extra], a.szene
        )
        if a.action == "backen":
            src = digest(a.szene)
            data = dict(quelle_sha256=src, sha256=digest(stage / "baustein.blend"))
            (stage / "cache.json").write_text(json.dumps(data), "utf8")
        stage.rename(tar)


if __name__ == "__main__":
    main()
