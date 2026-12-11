"""Measure render variants, repeated frames and bisected object groups in a Blender scene."""

import argparse
from pathlib import Path
import tempfile
from studio import new_path, run_blender


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("szene", metavar="scene", type=Path)
    p.add_argument("plan", type=Path)
    p.add_argument("ausgabe", metavar="output")
    a = p.parse_args()
    dest = new_path(a.ausgabe)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp) / "vergleich"
        stage.mkdir()
        run_blender("scene_test_blender.py", [a.plan.resolve(strict=True), stage], a.szene)
        stage.rename(dest)


if __name__ == "__main__":
    main()
